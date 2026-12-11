"""Alert wording. Only English is written here; Hindi and Kannada are produced by Sarvam AI (see translate_with_sarvam)."""

from datetime import timedelta, timezone

from app import config

# "message" = what is wrong (uses the real numbers). "action" = what the farmer should do.
TEXTS = {
    "drought_risk": {
        "en": ("Drought risk: {field}", "Soil moisture has dropped to {value:.0f}%, below your limit of {threshold:.0f}%. Only {rain:.0f} mm rain is expected in the next 24 hours."),
    },
    "over_watering": {
        "en": ("Over-watering: {field}", "Soil moisture is {value:.0f}%, above your limit of {threshold:.0f}%."),
    },
    "sensor_failure": {
        "en": ("Sensor problem: {field}", "{reason}"),
    },
    "ml_water_stress": {
        "en": ("Crop water stress predicted: {field}", "The AI model is {pct:.0f}% sure this field needs water now{amount}."),
    },
}

ACTIONS = {
    "drought_risk": {
        "en": "Your crop may face water stress. Please inspect the field and consider irrigation.",
    },
    "over_watering": {
        "en": "Please stop irrigation and check that water can drain from the field.",
    },
    "sensor_failure": {
        "en": "Please check the sensor's power supply, connection and network availability.",
    },
    "ml_water_stress": {
        "en": "Please inspect the field and consider irrigation.",
    },
}

SENSOR_REASONS = {
    "stale": {
        "en": "No sensor reading has been received for {dur}. The last reading was recorded at {last_at}.",
    },
    "never": {
        "en": "This field's sensor has not sent any reading yet.",
    },
    "flatline": {
        "en": "The sensor has sent the same value ({value:.1f}) many times in a row.",
    },
    "jump": {
        "en": "The reading jumped from {prev:.0f}% to {value:.0f}% in one step, which is not realistic.",
    },
    "range": {
        "en": "The reading ({value:.0f}) is outside the possible 0-100% range.",
    },
}

LANGS = ("en", "hi", "kn")

AMOUNT_TEXT = {"en": " (about {mm:.0f} mm)"}
UNITS = {"en": ("hours", "days")}


def local_time(dt) -> str:
    """e.g. '8:30 AM, 4 Dec' in the configured local time (default India, +05:30)."""
    if dt is None:
        return ""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    d = dt.astimezone(timezone(timedelta(minutes=config.REPORT_UTC_OFFSET_MINUTES)))
    return f"{d.hour % 12 or 12}:{d.minute:02d} {'AM' if d.hour < 12 else 'PM'}, {d.day} {d:%b}"


def duration(hours: float, lg: str = "en") -> str:
    h_word, d_word = UNITS.get(lg, UNITS["en"])
    return f"{hours / 24:.0f} {d_word}" if hours >= 48 else f"{hours:.0f} {h_word}"


def render(kind: str, field: str, extra: dict) -> dict:
    """Return {lang: {"title","message","action"}}. Only English is written by hand; hi/kn start as the English
    text and translate_with_sarvam() replaces them with Sarvam's translation."""
    ctx = dict(extra, field=field)
    if kind == "sensor_failure":
        ctx["dur"] = duration(extra.get("hours") or 0)
        ctx["last_at"] = local_time(extra.get("last_reading_at"))
        ctx["reason"] = SENSOR_REASONS[extra["reason_key"]]["en"].format(**ctx)
    if kind == "ml_water_stress":
        mm = extra.get("amount_mm")
        ctx["amount"] = (AMOUNT_TEXT["en"].format(mm=mm) if mm else "")
    title, msg = TEXTS[kind]["en"]
    en = {"title": title.format(**ctx), "message": msg.format(**ctx), "action": ACTIONS[kind]["en"]}
    return {lg: dict(en) for lg in LANGS}


def evidence_en(kind: str, f: dict) -> list:
    """The facts behind an alert as short English lines (used in emails; the app builds its own translated lines)."""
    L = []
    if kind == "sensor_failure":
        if f.get("last_reading_at") is not None:
            L.append(f"Last reading received: {local_time(f['last_reading_at'])}"
                     + (f" (value {f['last_value']:.1f})" if f.get("last_value") is not None else ""))
        if f.get("hours") is not None and f.get("reason_key") == "stale":
            L.append(f"Silent for: {duration(f['hours'])} (alert limit: {f.get('limit_hours', 0):.0f} hours)")
        if f.get("sensors"):
            L.append("Sensor(s) on this field: " + ", ".join(f["sensors"]))
    elif kind in ("drought_risk", "over_watering"):
        L.append(f"Soil moisture now: {f['moisture']:.0f}% (your limit: {f['limit']:.0f}%)")
        if kind == "drought_risk":
            L.append(f"Rain expected in the next 24 hours: {f['rain_next']:.1f} mm (alert applies below {f['rain_limit']:.0f} mm)")
        else:
            L.append(f"Rain in the past 24 hours: {f['rain_past']:.1f} mm; next 24 hours: {f['rain_next']:.1f} mm")
    elif kind == "ml_water_stress":
        L.append(f"AI model confidence that water is needed: {f['probability'] * 100:.0f}% (your limit: {f['prob_limit'] * 100:.0f}%)")
        if f.get("amount_mm"):
            L.append(f"Suggested irrigation: about {f['amount_mm']:.0f} mm")
        if f.get("moisture") is not None:
            L.append(f"Soil moisture used: {f['moisture']:.0f}%")
        L.append(f"Rain expected in the next 24 hours: {f.get('rain_next') or 0:.1f} mm")
        if f.get("air_temperature") is not None:
            L.append(f"Air temperature: {f['air_temperature']:.0f} °C")
    return L


# ---------------------------------------------------------------------------
# Sarvam AI translation (the ONLY source of Hindi and Kannada)
# ---------------------------------------------------------------------------
from app.services import sarvam_client

SARVAM_CODES = {"hi": "hi-IN", "kn": "kn-IN"}


def translate_with_sarvam(texts: dict) -> dict:
    """Fill texts["hi"] and texts["kn"] by translating the English title, message and action with Sarvam AI.
    If Sarvam cannot do it (no key, network, error) that language keeps the English text and is marked
    by="english", so the farmer still gets a correct message. texts[lang]["by"] is "sarvam" or "english"."""
    en = texts["en"]
    for lg in SARVAM_CODES:
        title = sarvam_client.translate(en["title"], lg)
        msg = sarvam_client.translate(en["message"], lg)
        act = sarvam_client.translate(en["action"], lg) if en.get("action") else ""
        if title and msg:
            texts[lg] = {"title": title, "message": msg, "action": act or en.get("action", ""), "by": "sarvam"}
        else:
            texts[lg] = {**en, "by": "english"}
    return texts
