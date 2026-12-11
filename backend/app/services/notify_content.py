"""SMS and email wording for one alert, built from its real stored facts, through editable templates.

A template is plain text with {placeholders}. The farmer/supervisor can change the wording per field (alert settings);
if nothing is saved the standard wording below is used. {message} and {action} are already in the chosen language
(English, Hindi or Kannada), so a custom template stays correct in every language.
"""
import re
from html import escape
from types import SimpleNamespace

from app.services import alert_texts

# ---- the standard wording ----
DEFAULT_SMS = "KrishiDhara Alert - {title} ({crop})\n\n{message}\n\n{action}\n\n- KrishiDhara"
DEFAULT_SUBJECT = "[{severity}] {title}"
DEFAULT_INTRO = ""
DEFAULT_SIGNATURE = "Sent by KrishiDhara"

LIMITS = {"sms_template": 400, "email_subject_template": 150, "email_intro": 600, "email_signature": 200}

# placeholder -> short explanation (shown in the app next to the template boxes)
VARIABLES = {
    "field": "field name", "crop": "crop", "stage": "growth stage", "severity": "Warning or Critical",
    "title": "alert title", "message": "what is wrong (with the real numbers)", "action": "what the farmer should do",
    "value": "measured value", "limit": "your configured limit", "rain": "rain expected in the next 24 hours",
    "time": "date and time", "source": "rule-based or AI model",
}

SEVERITY_WORD = {
    "critical": {"en": "CRITICAL", "hi": "गंभीर", "kn": "ಗಂಭೀರ"},
    "warning": {"en": "WARNING", "hi": "चेतावनी", "kn": "ಎಚ್ಚರಿಕೆ"},
    "info": {"en": "INFO", "hi": "सूचना", "kn": "ಮಾಹಿತಿ"},
}
SOURCE_WORD = {"rule": {"en": "Rule-based check", "hi": "नियम आधारित जांच", "kn": "ನಿಯಮ ಆಧಾರಿತ ಪರಿಶೀಲನೆ"},
               "ml": {"en": "AI model prediction", "hi": "AI मॉडल अनुमान", "kn": "AI ಮಾದರಿ ಅಂದಾಜು"}}
SOURCE = {"rule": "Rule-based check", "ml": "ML-based prediction (irrigation model)"}
SEV_COLOR = {"critical": "#b3261e", "warning": "#b26a00", "info": "#1565c0"}

_TOKEN = re.compile(r"\{(\w+)\}")


def check_template(text, name: str):
    """Returns an error message for a bad template, or None. Empty means 'use the standard wording'."""
    if not text:
        return None
    if len(text) > LIMITS[name]:
        return f"This text is too long (at most {LIMITS[name]} characters)."
    bad = sorted({m for m in _TOKEN.findall(text) if m not in VARIABLES})
    if bad:
        return "Unknown word(s) " + ", ".join("{" + b + "}" for b in bad) + ". Allowed: " + ", ".join("{" + v + "}" for v in VARIABLES) + "."
    return None


def fill(template: str, values: dict) -> str:
    out = _TOKEN.sub(lambda m: str(values.get(m.group(1), m.group(0))), template)
    out = out.replace(" ()", "").replace("()", "")           # no crop -> no empty brackets
    return re.sub(r"\n{3,}", "\n\n", out).strip()


def _numbers(kind: str, f: dict) -> tuple:
    """(value, limit, rain) as short text, from the stored facts of the alert."""
    rain = f"{f['rain_next']:.0f} mm" if f.get("rain_next") is not None else ""
    if kind in ("drought_risk", "over_watering") and f.get("moisture") is not None:
        return f"{f['moisture']:.0f}%", f"{f.get('limit', 0):.0f}%", rain
    if kind == "ml_water_stress" and f.get("probability") is not None:
        return f"{f['probability'] * 100:.0f}%", f"{f.get('prob_limit', 0) * 100:.0f}%", rain
    if kind == "sensor_failure" and f.get("hours") is not None:
        return alert_texts.duration(f["hours"]), alert_texts.duration(f.get("limit_hours") or 0), rain
    return "", "", rain


def variables(alert, texts: dict, lang: str, field_name: str, crop: str, stage: str, facts: dict, when: str) -> dict:
    t = texts.get(lang) or texts.get("en") or {}
    value, limit, rain = _numbers(alert.kind, facts or {})
    return {"field": field_name, "crop": crop or "", "stage": stage or "",
            "severity": SEVERITY_WORD.get(alert.severity, SEVERITY_WORD["warning"])[lang],
            "title": t.get("title") or alert.title, "message": t.get("message") or alert.message,
            "action": t.get("action", ""), "value": value, "limit": limit, "rain": rain, "time": when,
            "source": SOURCE_WORD.get(alert.source, SOURCE_WORD["rule"])[lang]}


def sms_text(alert, texts: dict, lang: str, crop: str, reminder: int = 0, template=None,
             field_name: str = "", stage: str = "", facts=None, when: str = "") -> str:
    v = variables(alert, texts, lang, field_name, crop, stage, facts or {}, when)
    body = fill(template or DEFAULT_SMS, v)
    return ("REMINDER: " if reminder else "") + body


def push_text(alert, texts: dict, lang: str, reminder: int = 0) -> tuple:
    t = texts.get(lang) or texts.get("en") or {}
    title = ("Reminder: " if reminder else "") + (t.get("title") or alert.title)
    return title, ((t.get("message") or alert.message) + " " + t.get("action", "")).strip()


def email_content(alert, texts: dict, facts: dict, field_name: str, crop: str, stage: str, reminder: int, when: str,
                  subject_template=None, intro=None, signature=None) -> tuple:
    """Returns (subject, plain_text, html). Emails are English; the wording around the details can be customised."""
    v = variables(alert, texts, "en", field_name, crop, stage, facts, when)
    subject = fill(subject_template or DEFAULT_SUBJECT, v) + (f" (reminder {reminder})" if reminder else "")
    intro = fill(intro or DEFAULT_INTRO, v)
    signature = fill(signature or DEFAULT_SIGNATURE, v)
    evidence = alert_texts.evidence_en(alert.kind, facts)
    sev = alert.severity.upper()
    rows = [("Field", field_name), ("Crop", crop + (f" ({stage})" if stage else "")), ("Severity", sev),
            ("Detected", when), ("Alert source", SOURCE.get(alert.source, alert.source))]
    if v["value"]:
        rows.append(("Measured value" if alert.kind != "sensor_failure" else "Sensor silent for", v["value"]))
        if v["limit"]:
            rows.append(("Configured threshold", v["limit"]))
    if v["rain"] and alert.kind in ("drought_risk", "ml_water_stress", "over_watering"):
        rows.append(("Rain expected (next 24 h)", v["rain"]))
    plain = "\n".join(([intro, ""] if intro else []) + [v["title"], f"Severity: {sev}", ""] + [f"{k}: {x}" for k, x in rows] +
                      ["", "What was detected:", v["message"], "", "Evidence:"] + [f"- {e}" for e in evidence] +
                      ["", "Recommended action:", v["action"], "", signature])
    color = SEV_COLOR.get(alert.severity, "#333")
    tr = "".join(f"<tr><td style='padding:4px 12px 4px 0;color:#666'>{escape(k)}</td><td style='padding:4px 0'><b>{escape(str(x))}</b></td></tr>" for k, x in rows)
    li = "".join(f"<li>{escape(e)}</li>" for e in evidence)
    intro_html = f"<p style='margin:0 0 12px'>{escape(intro).replace(chr(10), '<br>')}</p>" if intro else ""
    html = (f"<div style='font-family:Arial,sans-serif;max-width:560px;margin:auto;border:1px solid #ddd;border-radius:8px;overflow:hidden'>"
            f"<div style='background:{color};color:#fff;padding:14px 18px'><div style='font-size:12px;letter-spacing:1px'>{escape(sev)} ALERT</div>"
            f"<div style='font-size:18px;font-weight:bold'>{escape(v['title'])}</div></div>"
            f"<div style='padding:16px 18px;color:#222;font-size:14px'>{intro_html}<table style='border-collapse:collapse'>{tr}</table>"
            f"<h4 style='margin:16px 0 4px'>What was detected</h4><p style='margin:0'>{escape(v['message'])}</p>"
            f"<h4 style='margin:16px 0 4px'>Evidence</h4><ul style='margin:0;padding-left:18px'>{li}</ul>"
            f"<h4 style='margin:16px 0 4px'>Recommended action</h4><p style='margin:0'>{escape(v['action'])}</p>"
            f"<p style='color:#888;font-size:12px;margin-top:20px'>{escape(signature).replace(chr(10), '<br>')}</p></div></div>")
    return subject, plain, html


def sample_alert(field_name: str, s, lang: str = "en"):
    """A clearly-marked example alert (sample numbers) used for the preview and the 'Send test' buttons."""
    from datetime import datetime, timezone
    limit = s.drought_moisture_pct
    facts = {"field_name": field_name, "value": max(limit - 12, 3), "threshold": limit, "moisture": max(limit - 12, 3),
             "limit": limit, "rain": 2.0, "rain_next": 2.0, "rain_limit": s.drought_rain_mm, "from_sensor": True}
    texts = alert_texts.render("drought_risk", field_name, facts)
    al = SimpleNamespace(kind="drought_risk", severity="critical", source="rule", title=texts["en"]["title"],
                         message=texts["en"]["message"], value=facts["value"], threshold=limit,
                         created_at=datetime.now(timezone.utc))
    return al, texts, facts
