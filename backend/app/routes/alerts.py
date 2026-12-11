"""Alert API: list/acknowledge alerts, per-field thresholds, push subscription, test sends."""
import json
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field as PField, model_validator
from sqlalchemy.orm import Session
from datetime import datetime, timezone

from app import config
from app.alert_models import Alert, AlertSettings, NotificationLog, PushSubscription
from app.database import get_db
from app.dependencies import get_current_farmer
from app.models import Farm, Field
from app.services import alert_runner, alert_texts, notifier, notify_content

router = APIRouter(prefix="/alerts", tags=["Alerts"])

Sev = Literal["info", "warning", "critical"]


def _own_field(db: Session, field_id: int, farmer) -> Field:
    f = (db.query(Field).join(Farm, Field.farm_id == Farm.id)
         .filter(Field.id == field_id, Farm.farmer_id == farmer.id).first())
    if not f:
        raise HTTPException(404, "Field not found.")
    return f


# ---------------- thresholds ----------------
class SettingsIn(BaseModel):
    drought_moisture_pct: float = PField(25, ge=0, le=100)
    drought_rain_mm: float = PField(5, ge=0, le=200)
    overwater_moisture_pct: float = PField(85, ge=0, le=100)
    overwater_rain_mm: float = PField(20, ge=0, le=500)
    ml_probability: float = PField(0.85, ge=0.5, le=0.99)
    sensor_stale_hours: float = PField(6, ge=0.5, le=168)
    cooldown_minutes: int = PField(360, ge=5, le=4320)   # old setting, kept so existing clients still work
    critical_reminder_hours: float = PField(6, ge=1, le=168)
    warning_reminder_hours: float = PField(12, ge=1, le=168)
    push_enabled: bool = True
    sms_enabled: bool = True
    email_enabled: bool = True
    sms_min_severity: Sev = "critical"
    email_min_severity: Sev = "warning"
    sms_phone: Optional[str] = PField(None, max_length=20)
    supervisor_email: Optional[str] = PField(None, max_length=255)
    language: Literal["en", "hi", "kn"] = "en"
    sms_template: Optional[str] = None
    email_subject_template: Optional[str] = None
    email_intro: Optional[str] = None
    email_signature: Optional[str] = None

    @model_validator(mode="after")
    def _check(self):
        for name in notify_content.LIMITS:
            err = notify_content.check_template(getattr(self, name), name)
            if err:
                raise ValueError(f"{name}: {err}")
        if self.drought_moisture_pct >= self.overwater_moisture_pct:
            raise ValueError("The 'too dry' level must be lower than the 'too wet' level.")
        if self.sms_phone and not notifier.normalize_phone(self.sms_phone):
            raise ValueError("SMS phone number is not valid.")
        if self.supervisor_email and ("@" not in self.supervisor_email or "." not in self.supervisor_email.split("@")[-1]):
            raise ValueError("Supervisor email is not valid.")
        return self


def _settings_dict(s: AlertSettings) -> dict:
    return {c.name: getattr(s, c.name) for c in AlertSettings.__table__.columns if c.name not in ("id", "field_id")}


@router.get("/settings/{field_id}")
def get_settings(field_id: int, db: Session = Depends(get_db), farmer=Depends(get_current_farmer)):
    _own_field(db, field_id, farmer)
    return {"field_id": field_id, **_settings_dict(alert_runner.get_settings(db, field_id)),
            "channels_available": {"push": bool(config.VAPID_PRIVATE_KEY and config.VAPID_PUBLIC_KEY),
                                   "sms": bool(config.TWILIO_ACCOUNT_SID and config.TWILIO_AUTH_TOKEN and config.TWILIO_FROM_NUMBER),
                                   "email": bool(config.SENDGRID_API_KEY and config.SENDGRID_FROM_EMAIL)}}


@router.put("/settings/{field_id}")
def put_settings(field_id: int, body: SettingsIn, db: Session = Depends(get_db), farmer=Depends(get_current_farmer)):
    _own_field(db, field_id, farmer)
    s = alert_runner.get_settings(db, field_id, create=True)
    for k, v in body.model_dump().items():
        setattr(s, k, (v.strip() or None) if k in ("sms_phone", "supervisor_email", *notify_content.LIMITS) and isinstance(v, str) else v)
    db.commit()
    return {"field_id": field_id, **_settings_dict(s)}


# ---------------- alerts ----------------
def _state(a: Alert) -> str:
    """new -> notified -> acknowledged -> resolved. Acknowledged is NOT resolved."""
    if a.resolved_at:
        return "resolved"
    if a.acknowledged_at:
        return "acknowledged"
    return "notified" if a.last_notified_at else "new"


_LEGACY = (("VAPID keys not set", "no_keys"), ("keys not set", "no_keys"), ("no browser has turned on", "no_device"),
           ("phone number is not valid", "bad_phone"), ("no supervisor email", "no_email"), ("disabled", "off"),
           ("minimum severity", "below_min"), ("accepted", "ok"), ("delivered to push", "ok"))


def _split(detail: str):
    """New rows are "code|text". Rows saved by the older version have only text, so guess the code from it."""
    code, _, text = (detail or "").partition("|")
    if text:
        return code, text
    low = (detail or "").lower()
    for needle, c in _LEGACY:
        if needle.lower() in low:
            return c, detail
    return "", detail or ""


def _alert_dict(a: Alert, db: Session, with_log: bool = True) -> dict:
    d = json.loads(a.detail_json or "{}")
    out = {"id": a.id, "field_id": a.field_id, "kind": a.kind, "severity": a.severity, "source": a.source,
           "title": a.title, "message": a.message, "texts": d.get("texts", {}), "facts": d.get("facts", {}),
           "value": a.value, "threshold": a.threshold, "created_at": a.created_at,
           "acknowledged_at": a.acknowledged_at, "resolved_at": a.resolved_at, "last_notified_at": a.last_notified_at,
           "last_checked_at": a.last_checked_at, "reminder_count": a.reminder_count or 0, "state": _state(a)}
    if with_log:
        # Newest attempt per channel first; "history" has every attempt.
        rows = db.query(NotificationLog).filter(NotificationLog.alert_id == a.id).order_by(NotificationLog.id).all()
        out["delivery"] = [{"channel": n.channel, "status": n.status, "code": _split(n.detail)[0],
                            "detail": _split(n.detail)[1], "at": n.created_at} for n in rows]
    return out


@router.get("/")
def list_alerts(field_id: Optional[int] = None, only_open: bool = False, limit: int = 30,
                db: Session = Depends(get_db), farmer=Depends(get_current_farmer)):
    q = db.query(Alert).filter(Alert.farmer_id == farmer.id)
    if field_id:
        q = q.filter(Alert.field_id == field_id)
    if only_open:
        q = q.filter(Alert.acknowledged_at.is_(None), Alert.resolved_at.is_(None))
    rows = q.order_by(Alert.created_at.desc(), Alert.id.desc()).limit(min(max(limit, 1), 100)).all()
    return [_alert_dict(a, db) for a in rows]


# ---------------- message wording (templates) ----------------
@router.get("/template-info")
def template_info(farmer=Depends(get_current_farmer)):
    """The words a template may use, and the standard wording that applies when a template is left empty."""
    return {"variables": notify_content.VARIABLES, "limits": notify_content.LIMITS,
            "defaults": {"sms_template": notify_content.DEFAULT_SMS, "email_subject_template": notify_content.DEFAULT_SUBJECT,
                         "email_intro": notify_content.DEFAULT_INTRO, "email_signature": notify_content.DEFAULT_SIGNATURE}}


class PreviewIn(BaseModel):
    sms_template: Optional[str] = None
    email_subject_template: Optional[str] = None
    email_intro: Optional[str] = None
    email_signature: Optional[str] = None
    language: Literal["en", "hi", "kn"] = "en"

    @model_validator(mode="after")
    def _check(self):
        for name in notify_content.LIMITS:
            err = notify_content.check_template(getattr(self, name), name)
            if err:
                raise ValueError(f"{name}: {err}")
        return self


@router.post("/preview/{field_id}")
def preview(field_id: int, body: PreviewIn, db: Session = Depends(get_db), farmer=Depends(get_current_farmer)):
    """Shows what the SMS and email would look like with the wording typed so far (not saved), using SAMPLE numbers."""
    field = _own_field(db, field_id, farmer)
    s = alert_runner.get_settings(db, field_id)
    return _sample_messages(field, s, body.language, body)


def _sample_messages(field, s, lang, tpl) -> dict:
    al, texts, facts = notify_content.sample_alert(field.name, s, lang)
    when = alert_texts.local_time(al.created_at)
    sms = notify_content.sms_text(al, texts, lang, field.crop_type or "", 0, tpl.sms_template or None,
                                  field.name, field.growth_stage or "", facts, when)
    subj, plain, html = notify_content.email_content(
        al, texts, facts, field.name, field.crop_type or "", field.growth_stage or "", 0, when,
        tpl.email_subject_template or None, tpl.email_intro or None, tpl.email_signature or None)
    return {"sms": sms, "email_subject": subj, "email_text": plain, "email_html": html}


_AUTO_CHECK_GAP_SECONDS = 60
_last_auto_check: dict = {}


@router.post("/check-all")
def check_all(db: Session = Depends(get_db), farmer=Depends(get_current_farmer)):
    """Check every field of this farmer. The app calls this when it is opened or refreshed and when a tab is switched.
    A field checked less than a minute ago is skipped, so quick tab changes do not repeat the work. Notifications are
    still protected by the alert lifecycle (no duplicates, reminders only when due)."""
    now = datetime.now(timezone.utc)
    fields = db.query(Field).join(Farm, Field.farm_id == Farm.id).filter(Farm.farmer_id == farmer.id).all()
    summary = {"checked": 0, "skipped": 0, "new": 0, "escalated": 0, "reminded": 0, "resolved": 0}
    for f in fields:
        last = _last_auto_check.get(f.id)
        if last and (now - last).total_seconds() < _AUTO_CHECK_GAP_SECONDS:
            summary["skipped"] += 1
            continue
        _last_auto_check[f.id] = now
        try:
            r = alert_runner.check_field_detailed(db, f, farmer)
        except Exception as e:                      # one broken field must not stop the others
            db.rollback()
            print("auto check failed for field", f.id, e)
            continue
        summary["checked"] += 1
        summary["new"] += len(r["created"])
        summary["escalated"] += len(r["escalated"])
        summary["reminded"] += len(r["reminded"])
        summary["resolved"] += len(r["resolved"])
    return summary


@router.post("/check/{field_id}")
def check_now(field_id: int, db: Session = Depends(get_db), farmer=Depends(get_current_farmer)):
    """Run the engine on one field right now (the dashboard's 'Check now' button)."""
    field = _own_field(db, field_id, farmer)
    r = alert_runner.check_field_detailed(db, field, farmer)
    return {"new_alerts": [_alert_dict(a, db) for a in r["created"]],
            "escalated": [_alert_dict(a, db) for a in r["escalated"]],
            "reminded": len(r["reminded"]), "resolved": len(r["resolved"]), "retried": len(r["retried"])}


@router.post("/{alert_id}/ack")
def acknowledge(alert_id: int, db: Session = Depends(get_db), farmer=Depends(get_current_farmer)):
    a = db.query(Alert).filter(Alert.id == alert_id, Alert.farmer_id == farmer.id).first()
    if not a:
        raise HTTPException(404, "Alert not found.")
    a.acknowledged_at = datetime.now(timezone.utc)
    db.commit()
    return _alert_dict(a, db)


# ---------------- Web Push subscription ----------------
class PushKeys(BaseModel):
    p256dh: str
    auth: str


class PushSub(BaseModel):
    endpoint: str
    keys: PushKeys


@router.get("/push/public-key")
def public_key():
    return {"public_key": config.VAPID_PUBLIC_KEY or None}


@router.post("/push/subscribe")
def subscribe(sub: PushSub, db: Session = Depends(get_db), farmer=Depends(get_current_farmer)):
    row = db.query(PushSubscription).filter(PushSubscription.endpoint == sub.endpoint).first()
    if row:
        row.farmer_id, row.p256dh, row.auth = farmer.id, sub.keys.p256dh, sub.keys.auth
    else:
        db.add(PushSubscription(farmer_id=farmer.id, endpoint=sub.endpoint, p256dh=sub.keys.p256dh, auth=sub.keys.auth))
    db.commit()
    return {"subscribed": True}


@router.post("/push/unsubscribe")
def unsubscribe(sub: PushSub, db: Session = Depends(get_db), farmer=Depends(get_current_farmer)):
    db.query(PushSubscription).filter(PushSubscription.endpoint == sub.endpoint,
                                      PushSubscription.farmer_id == farmer.id).delete()
    db.commit()
    return {"subscribed": False}


# ---------------- test sends ----------------
@router.post("/test/{field_id}/{channel}")
def send_test(field_id: int, channel: Literal["push", "sms", "email"], db: Session = Depends(get_db),
              farmer=Depends(get_current_farmer)):
    """Sends a harmless test message so the farmer can confirm each channel works."""
    field = _own_field(db, field_id, farmer)
    s = alert_runner.get_settings(db, field_id)
    sample = _sample_messages(field, s, s.language, s)          # the real templates, with sample numbers
    title, text = f"Test: {field.name}", "This is a test alert from KrishiDhara. Your alerts are working."
    if channel == "push":
        subs = db.query(PushSubscription).filter(PushSubscription.farmer_id == farmer.id).all()
        res = notifier.send_push(subs, title, text)
        sent = sum(1 for r in res if r[0] == "sent")
        why = "; ".join(sorted({r[1].partition("|")[2] for r in res if r[0] != "sent"}))   # the real reason, not only a count
        return {"status": "sent" if sent else res[0][0] if res[0][0] == "skipped" else "failed",
                "detail": f"{sent} of {len(res)} device(s)" + (f" - {why}" if why else "")}
    if channel == "sms":
        st, d = notifier.send_sms(s.sms_phone or farmer.phone, "TEST (sample numbers)\n" + sample["sms"])
    else:
        st, d = notifier.send_email(s.supervisor_email or farmer.email, "[TEST] " + sample["email_subject"],
                                    "This is a TEST with sample numbers.\n\n" + sample["email_text"], sample["email_html"])
    return {"status": st, "detail": d.partition("|")[2] or d, "code": d.partition("|")[0] if "|" in d else ""}
