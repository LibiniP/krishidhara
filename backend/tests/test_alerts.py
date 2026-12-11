"""Tests for the alert engine, delivery channels, API and reports. Run:  pytest -q   (from backend/)"""
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app import alert_models, config, models  # noqa: F401
from app.database import Base, SessionLocal, engine, get_db
from app.dependencies import get_current_farmer
from app.routes import alerts as alerts_route, reports as reports_route
from app.services import alert_engine, alert_runner, field_context, notifier
from app.services.alert_engine import Context

NOW = datetime(2026, 12, 5, 10, 0, tzinfo=timezone.utc)


def S(**kw):
    base = dict(drought_moisture_pct=25, drought_rain_mm=5, overwater_moisture_pct=85, overwater_rain_mm=20,
                ml_probability=0.85, sensor_stale_hours=6, cooldown_minutes=360)
    base.update(kw)
    return SimpleNamespace(**base)


def ctx(**kw):
    base = dict(field_name="FieldA", has_sensors=True, moisture=50, moisture_is_sensor=True,
                last_reading_at=NOW - timedelta(minutes=10), recent_moisture=[50, 51, 49, 52, 50, 48],
                rain_past_24h=0, rain_next_24h=0, now=NOW)
    base.update(kw)
    return Context(**base)


def kinds(cands):
    return sorted(c.kind for c in cands)


# ---------------- rules ----------------
def test_healthy_field_no_alerts():
    assert alert_engine.evaluate(ctx(), S()) == []


def test_drought_risk_and_severity():
    c = alert_engine.evaluate(ctx(moisture=20, recent_moisture=[20, 22, 23, 24, 25, 26]), S())
    assert kinds(c) == ["drought_risk"] and c[0].severity == "warning"
    c = alert_engine.evaluate(ctx(moisture=10, recent_moisture=[10, 12, 13, 14, 15, 16]), S())
    assert c[0].severity == "critical"          # below 60% of the threshold


def test_drought_suppressed_when_rain_coming():
    assert alert_engine.evaluate(ctx(moisture=20, recent_moisture=[20, 22, 23, 24, 25, 26], rain_next_24h=12), S()) == []


def test_threshold_is_per_field():
    c = ctx(moisture=30, recent_moisture=[30, 31, 32, 33, 34, 35])
    assert alert_engine.evaluate(c, S(drought_moisture_pct=25)) == []
    assert kinds(alert_engine.evaluate(c, S(drought_moisture_pct=40))) == ["drought_risk"]


def test_over_watering():
    c = alert_engine.evaluate(ctx(moisture=90, recent_moisture=[90, 89, 91, 90, 88, 90]), S())
    assert kinds(c) == ["over_watering"] and c[0].severity == "warning"
    c = alert_engine.evaluate(ctx(moisture=90, recent_moisture=[90, 89, 91, 90, 88, 90], rain_next_24h=25), S())
    assert c[0].severity == "critical"          # waterlogging risk


def test_sensor_stale():
    c = alert_engine.evaluate(ctx(last_reading_at=NOW - timedelta(hours=9)), S())
    assert kinds(c) == ["sensor_failure"] and c[0].severity == "critical"


def test_sensor_never_reported():
    assert kinds(alert_engine.evaluate(ctx(last_reading_at=None, moisture=None, recent_moisture=[]), S())) == ["sensor_failure"]


def test_no_sensors_no_sensor_alert():
    assert alert_engine.evaluate(ctx(has_sensors=False, last_reading_at=None), S()) == []


def test_flatline_and_jump_and_range():
    c = alert_engine.evaluate(ctx(recent_moisture=[47.0] * 6, moisture=47.0), S())
    assert kinds(c) == ["sensor_failure"] and c[0].extra["reason_key"] == "flatline"
    c = alert_engine.evaluate(ctx(recent_moisture=[90, 20, 21, 22, 20, 21], moisture=90), S())
    assert any(x.extra.get("reason_key") == "jump" for x in c)
    c = alert_engine.evaluate(ctx(recent_moisture=[140, 50, 51, 50, 49, 50], moisture=140), S())
    assert c[0].extra["reason_key"] == "range"


def test_broken_sensor_does_not_cause_drought_alert():
    c = alert_engine.evaluate(ctx(last_reading_at=NOW - timedelta(hours=9), moisture=5, ml_probability=0.99), S())
    assert kinds(c) == ["sensor_failure"]


# ---------------- ML ----------------
def test_ml_alert_threshold_and_rain():
    c = alert_engine.evaluate(ctx(ml_probability=0.9, ml_amount_mm=18), S())
    assert kinds(c) == ["ml_water_stress"] and c[0].source == "ml" and c[0].severity == "warning"
    assert "18 mm" in c[0].texts["en"]["message"]
    assert alert_engine.evaluate(ctx(ml_probability=0.97), S())[0].severity == "critical"
    assert alert_engine.evaluate(ctx(ml_probability=0.80), S()) == []                    # below threshold
    assert alert_engine.evaluate(ctx(ml_probability=0.97, rain_next_24h=15), S()) == []  # rain coming


def test_translations_exist():
    c = alert_engine.evaluate(ctx(moisture=10, recent_moisture=[10, 11, 12, 13, 14, 15]), S())[0]
    # only English is written by hand; hi/kn start as English and are replaced by Sarvam later
    assert set(c.texts) == {"en", "hi", "kn"} and c.texts["hi"]["title"] == c.texts["en"]["title"] == "Drought risk: " + c.texts["en"]["title"].split(": ")[1]


def test_real_model_runs(tmp_path):
    """The shipped joblib model loads and gives a sensible probability through field_context."""
    f = SimpleNamespace(crop_type="Rice", growth_stage="Flowering", soil_type="Sandy", area=2.0)
    w = dict(air_temperature=36, air_humidity=30, wind_speed=3, soil_temperature=32, rain_past_24h=0,
             rain_next_24h=0, et0_mm=6, forecast_temperature=38, hour=11)
    dry, wet = Context(field_name="x", moisture=12), Context(field_name="x", moisture=80)
    field_context._ml(dry, f, w)
    field_context._ml(wet, f, w)
    assert dry.ml_probability is not None and dry.ml_probability > wet.ml_probability


# ---------------- DB fixtures ----------------
@pytest.fixture()
def db():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    s = SessionLocal()
    farmer = models.Farmer(name="Ravi", phone="9876543210", email="r@x.com")
    s.add(farmer)
    s.flush()
    farm = models.Farm(name="Farm", location="Belagavi", farmer_id=farmer.id)
    s.add(farm)
    s.flush()
    fld = models.Field(name="FieldA", location="Belagavi", latitude=15.8, longitude=74.5, area=2, crop_type="Rice",
                       growth_stage="Flowering", soil_type="Loamy", farm_id=farm.id)
    s.add(fld)
    s.flush()
    sen = models.Sensor(sensor_id="S1", sensor_type="soil_moisture", field_id=fld.id)
    s.add(sen)
    s.commit()
    yield s
    s.close()


def add_readings(db, values, last_age_hours=0.1):
    sen = db.query(models.Sensor).first()
    for i, v in enumerate(values):  # values newest first
        db.add(models.SensorReading(sensor_id=sen.id, reading_value=v, unit="%",
                                    recorded_at=datetime.now(timezone.utc) - timedelta(hours=last_age_hours + i * 0.5)))
    db.commit()


WEATHER = dict(air_temperature=35, air_humidity=30, wind_speed=2, soil_temperature=30, rain_past_24h=0, rain_next_24h=0,
               et0_mm=5, forecast_temperature=37, hour=11)


def test_context_reads_sensor_data(db):
    add_readings(db, [22, 24, 26, 28, 30, 31])
    f = db.query(models.Field).first()
    c = field_context.build(db, f, weather=WEATHER, use_network=False)
    assert c.moisture == 22 and c.moisture_is_sensor and c.has_sensors and len(c.recent_moisture) == 6
    assert c.ml_probability is not None


def quiet_sensor_limit(db, f, **kw):
    """Long stale limit so a test that jumps ahead in time is not about the sensor going silent."""
    s = alert_runner.get_settings(db, f.id, create=True)
    s.sensor_stale_hours = 500
    s.ml_probability = 0.99          # keep the ML alert out of tests about the drought rule
    for k, v in kw.items():
        setattr(s, k, v)
    db.commit()
    return s


def run(db, f, farmer, now=None, send=False):
    return alert_runner.check_field_detailed(db, f, farmer, ctx=field_context.build(db, f, weather=WEATHER, use_network=False),
                                             now=now, send=send)


def test_no_duplicate_alert_and_escalation_updates_same_alert(db):
    add_readings(db, [20, 22, 24, 26, 28, 30])
    f, farmer = db.query(models.Field).first(), db.query(models.Farmer).first()
    quiet_sensor_limit(db, f)
    assert [a.kind for a in run(db, f, farmer)["created"]] == ["drought_risk"]
    again = run(db, f, farmer)
    assert again["created"] == [] and again["escalated"] == []           # same problem: nothing new
    add_readings(db, [5, 6], last_age_hours=0.0)                          # much worse -> warning becomes critical
    esc = run(db, f, farmer)
    assert [a.severity for a in esc["escalated"]] == ["critical"] and esc["created"] == []
    assert db.query(alert_models.Alert).filter_by(kind="drought_risk").count() == 1


def test_reminders_follow_severity_interval_and_stop_when_resolved(db, monkeypatch):
    sent = []
    monkeypatch.setattr(notifier, "send_push", lambda *a, **k: [("skipped", "no_device|x", None)])
    monkeypatch.setattr(notifier, "send_sms", lambda to, t: (sent.append(t) or ("sent", "ok|x")))
    f, farmer = db.query(models.Field).first(), db.query(models.Farmer).first()
    quiet_sensor_limit(db, f, sms_enabled=True, sms_min_severity="warning")
    add_readings(db, [20, 22, 24, 26, 28, 30])                            # warning -> 12 h reminders
    t0 = datetime.now(timezone.utc)
    assert run(db, f, farmer, t0, send=True)["created"] and len(sent) == 1
    assert run(db, f, farmer, t0 + timedelta(hours=11), send=True)["reminded"] == [] and len(sent) == 1
    r = run(db, f, farmer, t0 + timedelta(hours=12.1), send=True)
    assert len(r["reminded"]) == 1 and len(sent) == 2 and sent[1].startswith("REMINDER")
    assert r["reminded"][0].reminder_count == 1
    # the farmer sees it, but it is NOT fixed: acknowledging does not resolve or stop reminders
    a = db.query(alert_models.Alert).one()
    a.acknowledged_at = t0
    db.commit()
    assert a.resolved_at is None
    assert len(run(db, f, farmer, t0 + timedelta(hours=25), send=True)["reminded"]) == 1
    # soil gets wet again -> resolved, no more reminders
    add_readings(db, [60, 61, 62], last_age_hours=-1)                     # newer than the old ones
    r = run(db, f, farmer, t0 + timedelta(hours=26), send=True)
    assert len(r["resolved"]) == 1 and db.query(alert_models.Alert).one().resolved_at is not None
    assert run(db, f, farmer, t0 + timedelta(hours=60), send=True)["reminded"] == []
    # if the problem comes back it is a NEW alert
    add_readings(db, [10, 11, 12], last_age_hours=-2)
    assert len(run(db, f, farmer, t0 + timedelta(hours=61))["created"]) == 1


def test_critical_reminder_interval_is_shorter(db):
    add_readings(db, [5, 6, 7, 8, 9, 10])
    f, farmer = db.query(models.Field).first(), db.query(models.Farmer).first()
    quiet_sensor_limit(db, f)
    t0 = datetime.now(timezone.utc)
    run(db, f, farmer, t0, send=True)
    assert run(db, f, farmer, t0 + timedelta(hours=5), send=True)["reminded"] == []
    assert len(run(db, f, farmer, t0 + timedelta(hours=6.1), send=True)["reminded"]) == 1


def test_unmeasurable_problem_is_not_called_resolved(db):
    add_readings(db, [5, 6, 7, 8, 9, 10], last_age_hours=0.1)
    f, farmer = db.query(models.Field).first(), db.query(models.Farmer).first()
    run(db, f, farmer)
    # sensor goes silent: drought alert must stay open, a sensor alert appears
    far = datetime.now(timezone.utc) + timedelta(hours=30)
    r = run(db, f, farmer, far)
    assert [a.kind for a in r["created"]] == ["sensor_failure"] and r["resolved"] == []


def test_stale_sensor_alert_carries_evidence(db):
    add_readings(db, [40, 41, 42], last_age_hours=10)
    f, farmer = db.query(models.Field).first(), db.query(models.Farmer).first()
    a = run(db, f, farmer)["created"][0]
    assert a.kind == "sensor_failure"
    facts = alert_runner.load_facts(a)
    assert facts["reason_key"] == "stale" and facts["sensors"] == ["S1"] and facts["limit_hours"] == 6
    assert 9.9 < facts["hours"] < 11 and facts["last_value"] == 40
    assert "10 hours" in a.message and "last reading was recorded at" in a.message
    d = alerts_route._alert_dict(a, db)
    assert d["state"] == "notified" or d["state"] == "new"


def test_failed_sms_is_retried_but_accepted_one_never_resent(db, monkeypatch):
    calls = []
    results = iter([("failed", "error|Twilio 500"), ("sent", "ok|accepted")])
    monkeypatch.setattr(notifier, "send_push", lambda *a, **k: [("skipped", "no_device|x", None)])
    monkeypatch.setattr(notifier, "send_sms", lambda to, t: (calls.append(t) or next(results)))
    monkeypatch.setattr(alert_runner, "RETRY_AFTER_MINUTES", 0)
    f, farmer = db.query(models.Field).first(), db.query(models.Farmer).first()
    quiet_sensor_limit(db, f, sms_enabled=True, sms_min_severity="warning")
    add_readings(db, [20, 22, 24, 26, 28, 30])
    t0 = datetime.now(timezone.utc)
    run(db, f, farmer, t0, send=True)
    assert len(calls) == 1
    r = run(db, f, farmer, t0 + timedelta(minutes=30), send=True)
    assert len(r["retried"]) == 1 and len(calls) == 2
    run(db, f, farmer, t0 + timedelta(minutes=60), send=True)
    assert len(calls) == 2                                                # accepted -> not sent again
    st = [n.status for n in db.query(alert_models.NotificationLog).filter_by(channel="sms").order_by(alert_models.NotificationLog.id)]
    assert st == ["failed", "sent"]


def test_sms_and_email_content_uses_real_values(db):
    from app.services import notify_content
    add_readings(db, [12, 13, 14, 15, 16, 17])
    f, farmer = db.query(models.Field).first(), db.query(models.Farmer).first()
    a = run(db, f, farmer)["created"][0]
    import json
    texts = json.loads(a.detail_json)["texts"]
    sms = notify_content.sms_text(a, texts, "en", "Rice")
    assert "KrishiDhara Alert" in sms and "FieldA" in sms and "(Rice)" in sms and "12%" in sms and "25%" in sms
    assert "irrigation" in sms and sms.rstrip().endswith("- KrishiDhara")
    subj, plain, html = notify_content.email_content(a, texts, alert_runner.load_facts(a), f.name, "Rice", "Flowering", 0, "x")
    assert subj.startswith("[") and "FieldA" in subj
    assert "Rule-based" in plain and "Configured threshold: 25%" in plain and "Measured value: 12%" in plain
    assert "<table" in html and "Recommended action" in html


def test_missing_phone_and_email_are_skipped_with_reason(monkeypatch):
    for k, v in dict(TWILIO_ACCOUNT_SID="ACx", TWILIO_AUTH_TOKEN="t", TWILIO_FROM_NUMBER="+1555",
                     SENDGRID_API_KEY="k", SENDGRID_FROM_EMAIL="a@b.in").items():
        monkeypatch.setattr(config, k, v)
    assert notifier.send_sms("", "x")[1].startswith("no_phone|")
    assert notifier.send_email(None, "s", "b")[1].startswith("no_email|")


def test_existing_database_gets_new_columns():
    from sqlalchemy import create_engine, inspect, text
    from app.db_migrate import ensure_alert_columns
    e = create_engine("sqlite://")
    with e.begin() as c:
        c.execute(text("CREATE TABLE alerts (id INTEGER PRIMARY KEY, field_id INT)"))
        c.execute(text("CREATE TABLE alert_settings (id INTEGER PRIMARY KEY, field_id INT)"))
        c.execute(text("INSERT INTO alerts (id, field_id) VALUES (1, 1)"))
    added = ensure_alert_columns(e)
    assert "alerts.resolved_at" in added and "alert_settings.warning_reminder_hours" in added
    assert ensure_alert_columns(e) == []                                  # second run changes nothing
    assert {"resolved_at", "reminder_count"} <= {c["name"] for c in inspect(e).get_columns("alerts")}


# ---------------- delivery ----------------
def test_phone_normalising():
    assert notifier.normalize_phone("98765 43210") == "+919876543210"
    assert notifier.normalize_phone("+14155550123") == "+14155550123"
    assert notifier.normalize_phone("123") is None


def test_skipped_without_keys(monkeypatch):
    for k in ("TWILIO_ACCOUNT_SID", "SENDGRID_API_KEY", "VAPID_PRIVATE_KEY"):
        monkeypatch.setattr(config, k, "")
    assert notifier.send_sms("9876543210", "x")[0] == "skipped"
    assert notifier.send_email("a@b.com", "s", "b")[0] == "skipped"
    assert notifier.send_push([], "t", "b")[0][0] == "skipped"


def test_twilio_and_sendgrid_requests(monkeypatch):
    calls = []

    def fake_post(url, **kw):
        calls.append((url, kw))
        return SimpleNamespace(status_code=201 if "twilio" in url else 202, text="")

    monkeypatch.setattr(notifier.requests, "post", fake_post)
    for k, v in dict(TWILIO_ACCOUNT_SID="ACx", TWILIO_AUTH_TOKEN="tok", TWILIO_FROM_NUMBER="+15550001111",
                     SENDGRID_API_KEY="SG.k", SENDGRID_FROM_EMAIL="alerts@farm.in").items():
        monkeypatch.setattr(config, k, v)
    assert notifier.send_sms("9876543210", "hello")[0] == "sent"
    url, kw = calls[0]
    assert url.endswith("/Accounts/ACx/Messages.json") and kw["auth"] == ("ACx", "tok")
    assert kw["data"]["To"] == "+919876543210" and kw["data"]["From"] == "+15550001111"
    assert notifier.send_email("boss@farm.in", "Subj", "Body")[0] == "sent"
    url, kw = calls[1]
    assert url == "https://api.sendgrid.com/v3/mail/send" and kw["headers"]["Authorization"] == "Bearer SG.k"
    assert kw["json"]["personalizations"][0]["to"][0]["email"] == "boss@farm.in"
    assert notifier.send_email("", "s", "b")[0] == "skipped"


def test_twilio_failure_is_reported(monkeypatch):
    monkeypatch.setattr(notifier.requests, "post", lambda *a, **k: SimpleNamespace(status_code=401, text="bad auth"))
    for k, v in dict(TWILIO_ACCOUNT_SID="ACx", TWILIO_AUTH_TOKEN="tok", TWILIO_FROM_NUMBER="+1555").items():
        monkeypatch.setattr(config, k, v)
    st, d = notifier.send_sms("9876543210", "x")
    assert st == "failed" and "401" in d


def test_vapid_generator_keys_are_accepted_by_pywebpush():
    import subprocess, sys, pathlib
    from py_vapid import Vapid
    out = subprocess.run([sys.executable, str(pathlib.Path(__file__).parent.parent / "scripts" / "generate_vapid.py")],
                         capture_output=True, text=True, check=True).stdout
    priv = dict(l.split("=", 1) for l in out.strip().splitlines())["VAPID_PRIVATE_KEY"]
    v = Vapid.from_string(priv)
    assert v.sign({"sub": "mailto:a@b.com", "aud": "https://fcm.googleapis.com"})["Authorization"].startswith("vapid")


def test_push_calls_pywebpush_and_prunes_dead(monkeypatch):
    import pywebpush
    monkeypatch.setattr(config, "VAPID_PRIVATE_KEY", "priv")
    monkeypatch.setattr(config, "VAPID_PUBLIC_KEY", "pub")
    seen = []

    def fake(subscription_info, data, vapid_private_key, vapid_claims, timeout):
        seen.append((subscription_info, data))
        if "dead" in subscription_info["endpoint"]:
            raise pywebpush.WebPushException("gone", response=SimpleNamespace(status_code=410))

    monkeypatch.setattr(pywebpush, "webpush", fake)
    subs = [SimpleNamespace(endpoint="https://push/ok", p256dh="k", auth="a"),
            SimpleNamespace(endpoint="https://push/dead", p256dh="k", auth="a")]
    res = notifier.send_push(subs, "T", "B")
    assert res[0][0] == "sent" and res[1][0] == "failed" and res[1][2] == "https://push/dead"
    assert '"title": "T"' in seen[0][1]


def test_deliver_respects_channel_settings_and_severity(db, monkeypatch):
    sent = []
    monkeypatch.setattr(notifier, "send_sms", lambda to, t: (sent.append(("sms", to, t)) or ("sent", "ok")))
    monkeypatch.setattr(notifier, "send_email", lambda to, s, b, h=None: (sent.append(("email", to, s)) or ("sent", "ok")))
    monkeypatch.setattr(notifier, "send_push", lambda subs, t, b, u="/": [("skipped", "none", None)])
    f, farmer = db.query(models.Field).first(), db.query(models.Farmer).first()
    s = alert_runner.get_settings(db, f.id, create=True)
    s.sms_enabled = s.email_enabled = True
    s.supervisor_email, s.language = "boss@farm.in", "hi"
    db.commit()
    add_readings(db, [20, 22, 24, 26, 28, 30])          # warning-level drought
    alert_runner.check_field(db, f, farmer, ctx=field_context.build(db, f, weather=WEATHER, use_network=False))
    # Drought and ML water-stress mean "irrigation is needed": they go out whatever the minimum severity is.
    for a in db.query(alert_models.Alert):
        log = {n.channel: n.status for n in db.query(alert_models.NotificationLog).filter_by(alert_id=a.id)}
        assert log["email"] == "sent" and log["sms"] == "sent"
    drought = db.query(alert_models.Alert).filter_by(kind="drought_risk").one()
    assert drought.severity == "warning"
    assert any(x[0] == "email" and x[2].startswith("[WARNING]") for x in sent)


def test_sms_uses_chosen_language(db, monkeypatch):
    from app.services import sarvam_client
    monkeypatch.setattr(sarvam_client, "translate", lambda text, lang: f"{lang.upper()}~{text}")   # stands in for Sarvam
    sent = []
    monkeypatch.setattr(notifier, "send_sms", lambda to, t: (sent.append((to, t)) or ("sent", "ok")))
    monkeypatch.setattr(notifier, "send_push", lambda *a, **k: [("skipped", "x", None)])
    f, farmer = db.query(models.Field).first(), db.query(models.Farmer).first()
    s = alert_runner.get_settings(db, f.id, create=True)
    s.sms_enabled, s.language, s.sms_phone = True, "kn", "9000000001"
    db.commit()
    add_readings(db, [5, 6, 7, 8, 9, 10])
    alert_runner.check_field(db, f, farmer, ctx=field_context.build(db, f, weather=WEATHER, use_network=False))
    assert sent and sent[0][0] == "9000000001" and "KN~Drought risk" in sent[0][1]


# ---------------- API ----------------
@pytest.fixture()
def client(db):
    app = FastAPI()
    app.include_router(alerts_route.router)
    app.include_router(reports_route.router)
    from app.routes import sarvam_api
    app.include_router(sarvam_api.router)
    farmer = db.query(models.Farmer).first()

    def _db():
        s = SessionLocal()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = _db
    app.dependency_overrides[get_current_farmer] = lambda: farmer
    return TestClient(app)


def test_api_settings_roundtrip_and_validation(client, db):
    fid = db.query(models.Field).first().id
    g = client.get(f"/alerts/settings/{fid}").json()
    assert g["drought_moisture_pct"] == 25 and g["channels_available"]["sms"] is False
    r = client.put(f"/alerts/settings/{fid}", json={"drought_moisture_pct": 30, "overwater_moisture_pct": 80, "sms_enabled": True,
                                                    "sms_phone": "9876501234", "language": "hi"})
    assert r.status_code == 200 and r.json()["drought_moisture_pct"] == 30
    assert client.get(f"/alerts/settings/{fid}").json()["language"] == "hi"
    assert client.put(f"/alerts/settings/{fid}", json={"drought_moisture_pct": 90, "overwater_moisture_pct": 80}).status_code == 422
    assert client.put(f"/alerts/settings/{fid}", json={"sms_phone": "12"}).status_code == 422
    assert client.put(f"/alerts/settings/{fid}", json={"supervisor_email": "nope"}).status_code == 422
    assert client.get("/alerts/settings/9999").status_code == 404


def test_api_check_ack_list_push(client, db, monkeypatch):
    fid = db.query(models.Field).first().id
    monkeypatch.setattr(field_context, "fetch_weather", lambda lat, lon: WEATHER)
    add_readings(db, [10, 12, 14, 15, 16, 18])
    new = client.post(f"/alerts/check/{fid}").json()["new_alerts"]
    assert {a["kind"] for a in new} >= {"drought_risk"}
    assert all(set(a["texts"]) == {"en", "hi", "kn"} and a["delivery"] for a in new)
    lst = client.get("/alerts/?only_open=true").json()
    assert len(lst) == len(new)
    assert client.post(f"/alerts/{lst[0]['id']}/ack").json()["acknowledged_at"]
    assert len(client.get("/alerts/?only_open=true").json()) == len(new) - 1
    sub = {"endpoint": "https://fcm.googleapis.com/x", "keys": {"p256dh": "AAA", "auth": "BBB"}}
    assert client.post("/alerts/push/subscribe", json=sub).json()["subscribed"]
    assert client.post("/alerts/push/subscribe", json=sub).status_code == 200      # idempotent
    assert db.query(alert_models.PushSubscription).count() == 1
    client.post("/alerts/push/unsubscribe", json=sub)
    db.expire_all()
    assert db.query(alert_models.PushSubscription).count() == 0
    assert client.post(f"/alerts/test/{fid}/sms").json()["status"] == "skipped"


def test_api_other_farmers_field_is_hidden(client, db):
    other = models.Farmer(name="Other", phone="9000000009")
    db.add(other); db.flush()
    farm = models.Farm(name="F2", location="X", farmer_id=other.id); db.add(farm); db.flush()
    fld = models.Field(name="Theirs", location="X", area=1, crop_type="Rice", growth_stage="Seedling", soil_type="Clay", farm_id=farm.id)
    db.add(fld); db.commit()
    assert client.get(f"/alerts/settings/{fld.id}").status_code == 404
    assert client.get(f"/reports/{fld.id}?format=csv").status_code == 404


def test_reports_csv_and_pdf(client, db, monkeypatch):
    fid = db.query(models.Field).first().id
    monkeypatch.setattr(field_context, "fetch_weather", lambda lat, lon: WEATHER)
    add_readings(db, [10, 12, 14, 15, 16, 18, 40, 45])
    client.post(f"/alerts/check/{fid}")
    c = client.get(f"/reports/{fid}?format=csv&days=7")
    assert c.status_code == 200 and "attachment" in c.headers["content-disposition"]
    text = c.content.decode("utf-8-sig")
    lines = text.strip().splitlines()
    assert lines[0].startswith("record_type,time,field") and sum(l.startswith("reading") for l in lines) == 8
    assert any(l.startswith("alert,") and "drought_risk" in l for l in lines)
    p = client.get(f"/reports/{fid}?format=pdf&days=7")
    assert p.status_code == 200 and p.content[:4] == b"%PDF" and len(p.content) > 2000
    assert client.get(f"/reports/{fid}?format=exe").status_code == 422


# ---------------- Sarvam translation ----------------
def test_sarvam_translation_used_and_english_when_it_fails(monkeypatch):
    from app.services import alert_texts, sarvam_client
    sarvam_client._cache.clear()
    c = alert_engine.evaluate(ctx(moisture=10, recent_moisture=[10, 11, 12, 13, 14, 15]), S())[0]
    # no key -> English text, never hand-written Hindi/Kannada
    monkeypatch.setattr(config, "SARVAM_API_KEY", "")
    out = alert_texts.translate_with_sarvam(dict(c.texts))
    assert out["hi"]["title"] == c.texts["en"]["title"] and out["hi"]["by"] == "english"
    # with key -> Sarvam text, correct request
    calls = []

    def fake_post(url, headers, json, timeout):
        calls.append((url, headers, json))
        return SimpleNamespace(status_code=200, json=lambda: {"translated_text": f"[{json['target_language_code']}] {json['input'][:12]}"})

    monkeypatch.setattr(sarvam_client.requests, "post", fake_post)
    monkeypatch.setattr(config, "SARVAM_API_KEY", "key123")
    out = alert_texts.translate_with_sarvam(dict(c.texts))
    assert out["kn"]["by"] == "sarvam" and out["kn"]["title"].startswith("[kn-IN]")
    url, headers, body = calls[0]
    assert url == "https://api.sarvam.ai/translate" and headers["api-subscription-key"] == "key123"
    assert body["source_language_code"] == "en-IN" and body["model"] == "mayura:v1"
    n = len(calls)
    alert_texts.translate_with_sarvam(dict(c.texts))
    assert len(calls) == n                                   # cached, no repeat calls
    sarvam_client._cache.clear()
    monkeypatch.setattr(sarvam_client.requests, "post", lambda *a, **k: SimpleNamespace(status_code=429, json=lambda: {}))
    assert alert_texts.translate_with_sarvam(dict(c.texts))["hi"]["by"] == "english"


def test_translation_that_loses_a_placeholder_is_rejected(monkeypatch):
    from app.services import sarvam_client
    sarvam_client._cache.clear()
    monkeypatch.setattr(config, "SARVAM_API_KEY", "k")
    monkeypatch.setattr(sarvam_client.requests, "post", lambda *a, **k: SimpleNamespace(status_code=200, json=lambda: {"translated_text": "kept 5"}))
    assert sarvam_client.translate("You followed {n} pieces of advice.", "hi") is None
    monkeypatch.setattr(sarvam_client.requests, "post", lambda *a, **k: SimpleNamespace(status_code=200, json=lambda: {"translated_text": "x {n} y"}))
    assert sarvam_client.translate("You followed {n} pieces of advice.", "hi") == "x {n} y"


def test_ui_batch_translates_once_then_serves_from_database(client, monkeypatch):
    from app.services import sarvam_client
    sarvam_client._cache.clear()
    monkeypatch.setattr(config, "SARVAM_API_KEY", "k")
    n = []

    def fake_post(url, headers, json, timeout):
        n.append(json["input"])
        return SimpleNamespace(status_code=200, json=lambda: {"translated_text": "T:" + json["input"]})

    monkeypatch.setattr(sarvam_client.requests, "post", fake_post)
    r = client.post("/i18n/batch", json={"language": "hi", "texts": ["Home", "Fields", "Home", ""]})
    assert r.status_code == 200 and r.json()["translations"] == ["T:Home", "T:Fields", "T:Home", ""] and r.json()["pending"] == 0
    assert sorted(n) == ["Fields", "Home"]                    # duplicates sent once
    sarvam_client._cache.clear()
    r = client.post("/i18n/batch", json={"language": "hi", "texts": ["Home", "Fields"]})
    assert r.json()["translations"] == ["T:Home", "T:Fields"] and len(n) == 2   # second time: database, no Sarvam call
    assert client.post("/i18n/batch", json={"language": "kn", "texts": ["x" * 401]}).status_code == 422
    monkeypatch.setattr(config, "SARVAM_API_KEY", "")
    r = client.post("/i18n/batch", json={"language": "kn", "texts": ["Home"]})
    assert r.json() == {"translations": [None], "pending": 1}  # no key: client keeps English


def test_voice_transcribe(client, monkeypatch):
    from app.services import sarvam_client
    monkeypatch.setattr(config, "SARVAM_API_KEY", "k")
    seen = {}

    def fake_post(url, headers, files, data, timeout):
        seen.update(url=url, data=data, name=files["file"][0])
        return SimpleNamespace(status_code=200, json=lambda: {"transcript": "kitna paani chahiye", "language_code": "hi-IN"}, text="")

    monkeypatch.setattr(sarvam_client.requests, "post", fake_post)
    r = client.post("/voice/transcribe", files={"file": ("q.webm", b"abc", "audio/webm;codecs=opus")}, data={"language": "unknown"})
    assert r.status_code == 200 and r.json() == {"text": "kitna paani chahiye", "language": "hi"}
    assert seen["url"].endswith("/speech-to-text") and seen["data"]["model"] == "saarika:v2.5" and seen["data"]["language_code"] == "unknown"
    monkeypatch.setattr(sarvam_client.requests, "post", lambda *a, **k: SimpleNamespace(status_code=200, json=lambda: {"transcript": ""}, text=""))
    assert client.post("/voice/transcribe", files={"file": ("q.webm", b"abc", "audio/webm")}).json() == {"error": "nothing_heard"}


def test_report_followed_count_and_local_time(db):
    from app.advice_models import AdviceLog
    from app.services import reports
    f = db.query(models.Field).first()
    farmer = db.query(models.Farmer).first()
    for req, fb in [(False, "skipped"), (True, "irrigated"), (False, None), (True, "skipped")]:
        db.add(AdviceLog(farmer_id=farmer.id, field_id=f.id, irrigation_required=req, confidence=0.9, feedback=fb))
    db.commit()
    sm = reports.collect(db, f, 30)["summary"]
    assert (sm["advice_followed"], sm["advice_answered"], sm["advice_given"]) == (2, 3, 4)
    assert reports._fmt(datetime(2026, 12, 6, 11, 45, tzinfo=timezone.utc)) == "2026-12-06 17:15"
    assert reports._fmt(datetime(2026, 12, 6, 11, 45)) == "2026-12-06 17:15"   # naive treated as UTC


def test_saving_a_reading_triggers_a_check(db, monkeypatch):
    spawned = []
    monkeypatch.setattr(config, "ALERT_ON_READING", True)
    monkeypatch.setattr(alert_runner, "_spawn", lambda fid: spawned.append(fid))
    f = db.query(models.Field).first()
    add_readings(db, [30])                                  # soil-moisture sensor -> triggers
    assert spawned == [f.id]
    other = models.Sensor(sensor_id="T1", sensor_type="air_temperature", field_id=f.id)
    db.add(other); db.commit()
    db.add(models.SensorReading(sensor_id=other.id, reading_value=30, unit="C", recorded_at=datetime.now(timezone.utc)))
    db.commit()
    assert spawned == [f.id]                                # other sensor types do not trigger
    monkeypatch.setattr(config, "ALERT_ON_READING", False)
    add_readings(db, [31])
    assert spawned == [f.id]                                # switched off by setting


def test_trigger_creates_alert_in_background_check(db, monkeypatch):
    """The background function itself: reading saved -> alert row appears."""
    monkeypatch.setattr(field_context, "fetch_weather", lambda lat, lon: WEATHER)
    monkeypatch.setattr(notifier, "send_push", lambda *a, **k: [("skipped", "none", None)])
    add_readings(db, [8, 9, 10, 11, 12, 13])
    f = db.query(models.Field).first()
    alert_runner._check_field_by_id(f.id)
    db.expire_all()
    assert db.query(alert_models.Alert).filter_by(kind="drought_risk").count() == 1


def test_irrigation_needed_goes_by_sms_and_email_even_below_minimum_severity(db, monkeypatch):
    sms, mail = [], []
    monkeypatch.setattr(notifier, "send_push", lambda *a, **k: [("skipped", "no_device|x", None)])
    monkeypatch.setattr(notifier, "send_sms", lambda to, t: (sms.append(t) or ("sent", "ok|x")))
    monkeypatch.setattr(notifier, "send_email", lambda to, s, b, h=None: (mail.append((to, s)) or ("sent", "ok|x")))
    f, farmer = db.query(models.Field).first(), db.query(models.Farmer).first()
    farmer.email = "farmer@example.com"
    # the minimum severity is "critical" for both, but this is only a WARNING-level drought
    quiet_sensor_limit(db, f, sms_enabled=True, email_enabled=True, sms_min_severity="critical", email_min_severity="critical")
    add_readings(db, [20, 22, 24, 26, 28, 30])
    r = run(db, f, farmer, send=True)
    assert [a.severity for a in r["created"]] == ["warning"]
    assert len(sms) == 1 and mail == [("farmer@example.com", mail[0][1])]     # no supervisor email -> farmer's email


def test_other_problems_still_follow_the_minimum_severity(db, monkeypatch):
    sms = []
    monkeypatch.setattr(notifier, "send_push", lambda *a, **k: [("skipped", "no_device|x", None)])
    monkeypatch.setattr(notifier, "send_sms", lambda to, t: (sms.append(t) or ("sent", "ok|x")))
    f, farmer = db.query(models.Field).first(), db.query(models.Farmer).first()
    quiet_sensor_limit(db, f, sms_enabled=True, sms_min_severity="critical")
    add_readings(db, [86, 87, 88, 89, 90, 91])               # too wet, no heavy rain = warning
    r = run(db, f, farmer, send=True)
    assert [(a.kind, a.severity) for a in r["created"]] == [("over_watering", "warning")] and sms == []


def test_check_all_route_checks_each_field_and_skips_a_recent_repeat(db, monkeypatch):
    f, farmer = db.query(models.Field).first(), db.query(models.Farmer).first()
    monkeypatch.setattr(field_context, "fetch_weather", lambda *a, **k: None)
    monkeypatch.setattr(alerts_route, "_last_auto_check", {})
    first = alerts_route.check_all(db=db, farmer=farmer)
    assert first["checked"] == 1 and first["skipped"] == 0
    assert alerts_route.check_all(db=db, farmer=farmer)["skipped"] == 1


def test_custom_sms_and_email_templates_are_used(db, monkeypatch):
    sms, mail = [], []
    monkeypatch.setattr(notifier, "send_push", lambda *a, **k: [("skipped", "no_device|x", None)])
    monkeypatch.setattr(notifier, "send_sms", lambda to, t: (sms.append(t) or ("sent", "ok|x")))
    monkeypatch.setattr(notifier, "send_email", lambda to, s, b, h=None: (mail.append((s, b, h)) or ("sent", "ok|x")))
    f, farmer = db.query(models.Field).first(), db.query(models.Farmer).first()
    quiet_sensor_limit(db, f, sms_enabled=True, email_enabled=True, supervisor_email="boss@farm.in",
                       sms_template="Namaste! {field} ({crop}): moisture {value}, limit {limit}, rain {rain}. {action} -Team",
                       email_subject_template="{severity} in {field}", email_intro="Dear supervisor,",
                       email_signature="Regards,\nKrishiDhara team")
    add_readings(db, [12, 13, 14, 15, 16, 17])
    run(db, f, farmer, send=True)
    assert sms[0].startswith("Namaste! FieldA (Rice): moisture 12%, limit 25%, rain 0 mm.") and sms[0].endswith("-Team")
    subj, plain, html = mail[0]
    assert subj == "CRITICAL in FieldA" and plain.startswith("Dear supervisor,") and "Regards,\nKrishiDhara team" in plain
    assert "Dear supervisor," in html and "KrishiDhara team" in html


def test_templates_are_checked_and_standard_wording_is_the_fallback():
    from app.services import notify_content as nc
    assert nc.check_template("Hello {field} {nonsense}", "sms_template").startswith("Unknown word")
    assert nc.check_template("x" * 401, "sms_template") and nc.check_template("", "sms_template") is None
    with pytest.raises(Exception):
        alerts_route.SettingsIn(sms_template="{oops}")
    ok = alerts_route.SettingsIn(sms_template="{title}: {message}")
    assert ok.sms_template == "{title}: {message}"


def test_preview_shows_real_field_name_with_sample_numbers(db):
    f = db.query(models.Field).first()
    p = alerts_route.preview(f.id, alerts_route.PreviewIn(language="hi"), db=db, farmer=db.query(models.Farmer).first())
    assert "FieldA" in p["sms"] and "KrishiDhara" in p["sms"] and "(Rice)" in p["sms"]
    assert p["email_subject"].startswith("[CRITICAL]") and "<table" in p["email_html"]
    print(p["sms"]); print(p["email_text"])

