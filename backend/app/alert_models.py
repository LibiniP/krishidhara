"""Database tables for the alert engine and notification delivery.

New tables only, so Base.metadata.create_all() creates them automatically.
Imported in main.py so SQLAlchemy knows about them.
"""
from sqlalchemy import Boolean, Column, DateTime, Float, ForeignKey, Integer, String, Text, func

from app.database import Base


class AlertSettings(Base):
    """Per-field thresholds and notification choices (one row per field)."""
    __tablename__ = "alert_settings"

    id = Column(Integer, primary_key=True)
    field_id = Column(Integer, ForeignKey("fields.id", ondelete="CASCADE"), nullable=False, unique=True, index=True)

    # --- thresholds ---
    drought_moisture_pct = Column(Float, nullable=False, default=25.0)   # soil moisture below this = dry
    drought_rain_mm = Column(Float, nullable=False, default=5.0)         # ...and less rain than this expected in 24 h
    overwater_moisture_pct = Column(Float, nullable=False, default=85.0)  # soil moisture above this = too wet
    overwater_rain_mm = Column(Float, nullable=False, default=20.0)      # heavy rain (past + next 24 h) raises severity
    ml_probability = Column(Float, nullable=False, default=0.85)         # model "needs water" probability that triggers an alert
    sensor_stale_hours = Column(Float, nullable=False, default=6.0)      # no reading for this long = sensor failure
    cooldown_minutes = Column(Integer, nullable=False, default=360)      # (old setting, kept for compatibility; reminders below replace it)
    critical_reminder_hours = Column(Float, nullable=False, default=6.0)   # remind again after this long while a critical problem is unresolved
    warning_reminder_hours = Column(Float, nullable=False, default=12.0)   # ...and this long for a warning

    # --- channels ---
    push_enabled = Column(Boolean, nullable=False, default=True)
    sms_enabled = Column(Boolean, nullable=False, default=True)
    email_enabled = Column(Boolean, nullable=False, default=True)
    sms_min_severity = Column(String(10), nullable=False, default="critical")
    email_min_severity = Column(String(10), nullable=False, default="warning")
    sms_phone = Column(String(20), nullable=True)          # blank = use the farmer's registered phone
    supervisor_email = Column(String(255), nullable=True)
    sms_template = Column(Text, nullable=True)             # blank = standard SMS wording
    email_subject_template = Column(Text, nullable=True)
    email_intro = Column(Text, nullable=True)
    email_signature = Column(Text, nullable=True)
    language = Column(String(2), nullable=False, default="en")   # en | hi | kn  (language of SMS/push text)


class Alert(Base):
    __tablename__ = "alerts"

    id = Column(Integer, primary_key=True)
    field_id = Column(Integer, ForeignKey("fields.id", ondelete="CASCADE"), nullable=False, index=True)
    farmer_id = Column(Integer, ForeignKey("farmers.id", ondelete="CASCADE"), nullable=False, index=True)
    kind = Column(String(30), nullable=False)        # drought_risk | over_watering | sensor_failure | ml_water_stress
    severity = Column(String(10), nullable=False)    # info | warning | critical
    source = Column(String(10), nullable=False)      # rule | ml
    title = Column(String(200), nullable=False)
    message = Column(Text, nullable=False)
    value = Column(Float, nullable=True)             # the measured value that triggered it
    threshold = Column(Float, nullable=True)         # the threshold it crossed
    detail_json = Column(Text, nullable=True)        # translated texts + extra facts
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now(), index=True)
    acknowledged_at = Column(DateTime(timezone=True), nullable=True)   # farmer has SEEN it (does not mean it is fixed)
    resolved_at = Column(DateTime(timezone=True), nullable=True)       # the problem is no longer present
    last_notified_at = Column(DateTime(timezone=True), nullable=True)  # last time a notification round was attempted
    last_checked_at = Column(DateTime(timezone=True), nullable=True)   # last time the engine re-checked this problem
    reminder_count = Column(Integer, nullable=False, default=0)


class NotificationLog(Base):
    """One row per delivery attempt, so the farmer can see what really got sent."""
    __tablename__ = "notification_log"

    id = Column(Integer, primary_key=True)
    alert_id = Column(Integer, ForeignKey("alerts.id", ondelete="CASCADE"), nullable=False, index=True)
    channel = Column(String(10), nullable=False)     # push | sms | email
    status = Column(String(10), nullable=False)      # sent | failed | skipped
    detail = Column(String(300), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())


class PushSubscription(Base):
    __tablename__ = "push_subscriptions"

    id = Column(Integer, primary_key=True)
    farmer_id = Column(Integer, ForeignKey("farmers.id", ondelete="CASCADE"), nullable=False, index=True)
    endpoint = Column(Text, nullable=False, unique=True)
    p256dh = Column(String(200), nullable=False)
    auth = Column(String(100), nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())


class TranslationCache(Base):
    """A UI sentence that Sarvam AI has translated once, kept so it never has to be translated again."""
    __tablename__ = "translation_cache"

    id = Column(Integer, primary_key=True)
    lang = Column(String(2), nullable=False, index=True)          # hi | kn
    source_hash = Column(String(64), nullable=False, index=True)  # sha256 of the English text
    source_text = Column(Text, nullable=False)
    translated = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
