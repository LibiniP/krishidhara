"""Glue: evaluate a field, save new alerts (respecting cooldowns), deliver them, log the result."""
import json
import threading
from datetime import datetime, timedelta, timezone

from sqlalchemy import event, select
from sqlalchemy.orm import Session, object_session

from app import config
from app.alert_models import Alert, AlertSettings, NotificationLog, PushSubscription
from app.models import Farm, Farmer, Field, Sensor, SensorReading
from app.services import alert_engine, alert_texts, field_context, notifier, notify_content
from app.services.alert_engine import SEVERITY_ORDER


def get_settings(db: Session, field_id: int, create: bool = False) -> AlertSettings:
    s = db.query(AlertSettings).filter(AlertSettings.field_id == field_id).first()
    if s is None:
        s = AlertSettings(field_id=field_id)
        # Column defaults are applied on insert; mirror them so an unsaved object is usable too.
        for col in AlertSettings.__table__.columns:
            if col.default is not None and getattr(s, col.name) is None:
                setattr(s, col.name, col.default.arg)
        if create:
            db.add(s)
            db.commit()
            db.refresh(s)
    return s


# "Irrigation is needed" alerts always go out on every channel that is switched on, whatever the minimum severity
# (the minimum only filters the other problems). This is the alert the farmer must not miss.
IRRIGATION_KINDS = ("drought_risk", "ml_water_stress")

MAX_ATTEMPTS = 3            # a failed SMS/email is tried again on later checks, at most this many times in total
RETRY_AFTER_MINUTES = 10    # ...and not sooner than this after the previous attempt


def _log(db, alert_id, channel, status, detail):
    """`detail` is "code|plain English reason". The code lets the app show a translated explanation."""
    db.add(NotificationLog(alert_id=alert_id, channel=channel, status=status, detail=(detail or "")[:300]))


def _aware(dt):
    return dt if dt is None or dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def _jsonable(d: dict) -> dict:
    return {k: (v.isoformat() if isinstance(v, datetime) else v) for k, v in d.items()}


def load_facts(alert: Alert) -> dict:
    f = dict(json.loads(alert.detail_json or "{}").get("facts", {}))
    if isinstance(f.get("last_reading_at"), str):
        try:
            f["last_reading_at"] = datetime.fromisoformat(f["last_reading_at"])
        except ValueError:
            f["last_reading_at"] = None
    return f


def _send_channel(db: Session, alert: Alert, field: Field, farmer: Farmer, s: AlertSettings, channel: str, reminder: int = 0) -> None:
    """Send on ONE channel (if the field's settings allow it) and record exactly what happened."""
    d = json.loads(alert.detail_json or "{}")
    texts, facts = d.get("texts", {}), load_facts(alert)
    lang = s.language if s.language in ("en", "hi", "kn") else "en"
    rank = SEVERITY_ORDER[alert.severity]
    crop = field.crop_type or ""

    if channel == "push":
        if not s.push_enabled:
            return _log(db, alert.id, "push", "skipped", "off|turned off for this field")
        title, body = notify_content.push_text(alert, texts, lang, reminder)
        subs = db.query(PushSubscription).filter(PushSubscription.farmer_id == farmer.id).all()
        for status, detail, dead in notifier.send_push(subs, title, body, "/"):
            _log(db, alert.id, "push", status, detail)
            if dead:
                db.query(PushSubscription).filter(PushSubscription.endpoint == dead).delete()
    elif channel == "sms":
        if not s.sms_enabled:
            return _log(db, alert.id, "sms", "skipped", "off|turned off for this field")
        if alert.kind not in IRRIGATION_KINDS and rank < SEVERITY_ORDER[s.sms_min_severity]:
            return _log(db, alert.id, "sms", "skipped", f"below_min|below the minimum severity chosen for SMS ({s.sms_min_severity})")
        status, detail = notifier.send_sms(s.sms_phone or farmer.phone, notify_content.sms_text(
            alert, texts, lang, crop, reminder, s.sms_template, field.name, field.growth_stage or "", facts, alert_texts.local_time(alert.created_at)))
        _log(db, alert.id, "sms", status, detail)
    elif channel == "email":
        if not s.email_enabled:
            return _log(db, alert.id, "email", "skipped", "off|turned off for this field")
        if alert.kind not in IRRIGATION_KINDS and rank < SEVERITY_ORDER[s.email_min_severity]:
            return _log(db, alert.id, "email", "skipped", f"below_min|below the minimum severity chosen for email ({s.email_min_severity})")
        subject, plain, html = notify_content.email_content(
            alert, texts, facts, field.name, crop, field.growth_stage or "", reminder, alert_texts.local_time(alert.created_at),
            s.email_subject_template, s.email_intro, s.email_signature)
        status, detail = notifier.send_email(s.supervisor_email or farmer.email, subject, plain, html)
        _log(db, alert.id, "email", status, detail)


def deliver(db: Session, alert: Alert, field: Field, farmer: Farmer, s: AlertSettings, reminder: int = 0, now=None) -> None:
    """One notification round: every channel the field's settings allow. Failures are logged as failed, never as sent."""
    for ch in ("push", "sms", "email"):
        _send_channel(db, alert, field, farmer, s, ch, reminder)
    alert.last_notified_at = now or datetime.now(timezone.utc)
    db.commit()


def retry_failed(db: Session, alert: Alert, field: Field, farmer: Farmer, s: AlertSettings, now: datetime) -> list:
    """Re-send ONLY an SMS/email whose last attempt failed (up to MAX_ATTEMPTS). A message that was accepted is never re-sent.
    Push is not retried: its usual failure is a browser that unsubscribed, and those are removed automatically."""
    done = []
    for ch in ("sms", "email"):
        logs = (db.query(NotificationLog).filter(NotificationLog.alert_id == alert.id, NotificationLog.channel == ch)
                .order_by(NotificationLog.id.desc()).all())
        if not logs or logs[0].status != "failed" or (logs[0].detail or "").startswith("bad_phone"):
            continue
        fails = 0
        for lg in logs:
            if lg.status != "failed":
                break
            fails += 1
        last = _aware(logs[0].created_at)
        if fails >= MAX_ATTEMPTS or (last and (now - last) < timedelta(minutes=RETRY_AFTER_MINUTES)):
            continue
        _send_channel(db, alert, field, farmer, s, ch, alert.reminder_count)
        done.append(ch)
    if done:
        db.commit()
    return done


def reminder_hours(s: AlertSettings, severity: str) -> float:
    return float(s.critical_reminder_hours if severity == "critical" else s.warning_reminder_hours)


def _apply(a: Alert, c, now) -> None:
    """Copy the engine's newest findings onto an existing alert."""
    en = c.texts["en"]
    a.severity, a.source, a.title, a.message, a.value, a.threshold = c.severity, c.source, en["title"], en["message"], c.value, c.threshold
    a.detail_json = json.dumps({"texts": c.texts, "facts": _jsonable(c.extra)})


def check_field_detailed(db: Session, field: Field, farmer: Farmer, ctx=None, now: datetime | None = None, send: bool = True) -> dict:
    """Evaluate one field and keep its alerts up to date. Runs on 'Check now' and when a soil-moisture reading is saved.

      new problem            -> one new alert + notification
      same problem continues -> NO new alert; a reminder only when the reminder interval has passed
      problem gets worse     -> same alert is raised to the new severity + notification straight away
      problem has gone       -> the alert is marked resolved (no more reminders)
    """
    now = now or datetime.now(timezone.utc)
    s = get_settings(db, field.id)
    ctx = ctx or field_context.build(db, field)
    ctx.now = now
    cands = {c.kind: c for c in alert_engine.evaluate(ctx, s)}
    out = {"created": [], "escalated": [], "reminded": [], "resolved": [], "retried": []}

    current: dict = {}
    for a in (db.query(Alert).filter(Alert.field_id == field.id, Alert.resolved_at.is_(None))
              .order_by(Alert.created_at.desc(), Alert.id.desc()).all()):
        if a.kind in current:          # older duplicate of the same problem: close it
            a.resolved_at = now
        else:
            current[a.kind] = a

    for kind, c in cands.items():
        a = current.get(kind)
        if a is None:
            c.texts = alert_texts.translate_with_sarvam(c.texts)   # Hindi/Kannada via Sarvam, hand-written fallback
            en = c.texts["en"]
            a = Alert(field_id=field.id, farmer_id=farmer.id, kind=c.kind, severity=c.severity, source=c.source,
                      title=en["title"], message=en["message"], value=c.value, threshold=c.threshold,
                      detail_json=json.dumps({"texts": c.texts, "facts": _jsonable(c.extra)}),
                      created_at=now, last_checked_at=now, reminder_count=0)
            db.add(a)
            db.commit()
            db.refresh(a)
            out["created"].append(a)
            if send:
                deliver(db, a, field, farmer, s, now=now)
            continue

        a.last_checked_at = now
        if SEVERITY_ORDER[c.severity] > SEVERITY_ORDER[a.severity]:          # got worse
            c.texts = alert_texts.translate_with_sarvam(c.texts)
            _apply(a, c, now)
            a.acknowledged_at = None                                          # needs a fresh look
            db.commit()
            out["escalated"].append(a)
            if send:
                deliver(db, a, field, farmer, s, reminder=a.reminder_count, now=now)
            continue

        due = now - _aware(a.last_notified_at or a.created_at) >= timedelta(hours=reminder_hours(s, a.severity))
        if send and due:                                                       # still unresolved, reminder time
            c.texts = alert_texts.translate_with_sarvam(c.texts)
            _apply(a, c, now)
            a.reminder_count += 1
            db.commit()
            out["reminded"].append(a)
            deliver(db, a, field, farmer, s, reminder=a.reminder_count, now=now)
            continue

        # Quiet refresh: keep the evidence current, send nothing.
        d = json.loads(a.detail_json or "{}")
        d["facts"] = _jsonable(c.extra)
        a.detail_json = json.dumps(d)
        a.value, a.threshold = c.value, c.threshold
        if SEVERITY_ORDER[c.severity] < SEVERITY_ORDER[a.severity]:
            a.severity = c.severity
        db.commit()
        if send and retry_failed(db, a, field, farmer, s, now):
            out["retried"].append(a)

    sensor_bad = any(c.kind == "sensor_failure" and c.severity == "critical" for c in cands.values())
    for kind, a in current.items():
        if kind in cands:
            continue
        # Do not call a problem solved just because we cannot measure it right now.
        if kind in ("drought_risk", "over_watering", "ml_water_stress") and sensor_bad:
            continue
        if kind in ("drought_risk", "over_watering") and ctx.moisture is None:
            continue
        if kind == "ml_water_stress" and ctx.ml_probability is None:
            continue
        a.resolved_at, a.last_checked_at = now, now
        out["resolved"].append(a)
    db.commit()
    return out


def check_field(db: Session, field: Field, farmer: Farmer, ctx=None, now: datetime | None = None, send: bool = True) -> list:
    """Same as check_field_detailed, returning only the NEW alerts."""
    return check_field_detailed(db, field, farmer, ctx, now, send)["created"]


# ---------------------------------------------------------------------------
# Real-time trigger: when a soil-moisture reading is saved, check that field at once.
# (Silence from a dead sensor cannot trigger anything, so that is still caught by the timed check.)
# ---------------------------------------------------------------------------
def _check_field_by_id(field_id: int) -> None:
    from app.database import SessionLocal
    db = SessionLocal()
    try:
        row = (db.query(Field, Farmer).join(Farm, Field.farm_id == Farm.id)
               .join(Farmer, Farm.farmer_id == Farmer.id).filter(Field.id == field_id).first())
        if row:
            check_field(db, row[0], row[1])
    except Exception as e:  # never break saving a reading
        print("alert check after reading failed:", e)
    finally:
        db.close()


def _spawn(field_id: int) -> None:
    """Runs the check in the background so saving the reading is not slowed down."""
    threading.Thread(target=_check_field_by_id, args=(field_id,), daemon=True).start()


@event.listens_for(SensorReading, "after_insert")
def _reading_inserted(mapper, connection, target):
    row = connection.execute(select(Sensor.field_id, Sensor.sensor_type).where(Sensor.id == target.sensor_id)).first()
    session = object_session(target)
    if row and session is not None and row[1] == "soil_moisture":
        session.info.setdefault("alert_fields", set()).add(row[0])


@event.listens_for(Session, "after_commit")
def _after_commit(session):
    fields = session.info.pop("alert_fields", None)
    if fields and config.ALERT_ON_READING:
        for fid in fields:
            _spawn(fid)


@event.listens_for(Session, "after_rollback")
def _after_rollback(session):
    session.info.pop("alert_fields", None)
