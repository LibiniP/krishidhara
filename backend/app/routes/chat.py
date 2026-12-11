"""Ask KrishiDhara: a decision-support chatbot.

Gemini understands the question and words the reply. The facts come from Open-Meteo
(weather), the Random Forest model (irrigation) and PostgreSQL (the farmer's fields).
"""
import difflib
import json
import re
from datetime import date, datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field as PField
from sqlalchemy.orm import Session

from app.advice_models import AdviceLog
from app.database import get_db
from app.dependencies import get_current_farmer
from app.models import Farm, Field
from app.routes.predict import PredictOverrides, predict_for_field
from app.services import chat_tools, faq, gemini, sarvam
from app.services.predictor import predict_irrigation
from app.services.soil_moisture_ingestion import get_coordinates

class _Done(Exception):
    """Internal: the weather facts are ready."""


router = APIRouter(prefix="/chat", tags=["Ask KrishiDhara"])

LanguageName = Literal["English", "Hindi", "Kannada"]


class Turn(BaseModel):
    role: Literal["user", "bot"]
    text: str = PField(max_length=1000)


class ChatIn(BaseModel):
    message: str = PField(min_length=1, max_length=500)
    language: LanguageName = "English"
    history: list[Turn] = PField(default_factory=list, max_length=12)
    # Set when the farmer is answering "Did you irrigate?" for a recommendation we just gave.
    pending_advice_id: int | None = None
    answer: Literal["yes", "no"] | None = None


KEYWORDS = {
    "why": ("why", "reason", "क्यों", "ಏಕೆ", "ಯಾಕೆ"),
    "weather": ("rain", "weather", "forecast", "tomorrow", "temperature", "बारिश", "मौसम", "ಮಳೆ", "ಹವಾಮಾನ"),
    "irrigate": ("irrigat", "water my", "should i water", "should i do it", "सिंचाई", "पानी दू", "ನೀರು", "ನೀರಾವರಿ"),
}


_MONTHS = {m: i + 1 for i, m in enumerate(
    ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"])}


def _date_offset(text: str) -> int | None:
    """Days from today for a date like '5 January', 'January 5' or '2027-01-05'."""
    low = text.lower()
    today = date.today()
    d = None
    m = re.search(r"(\d{4})-(\d{2})-(\d{2})", low)
    if m:
        d = (int(m.group(1)), int(m.group(2)), int(m.group(3)))
    else:
        names = "|".join(_MONTHS)
        m = re.search(rf"(\d{{1,2}})(?:st|nd|rd|th)?\s*(?:of\s+)?({names})", low) or None
        if m:
            d = (None, _MONTHS[m.group(2)], int(m.group(1)))
        else:
            m = re.search(rf"({names})\s+(\d{{1,2}})", low)
            if m:
                d = (None, _MONTHS[m.group(1)], int(m.group(2)))
    if not d:
        return None
    try:
        year = d[0] or today.year
        target = date(year, d[1], d[2])
        if d[0] is None and target < today:
            target = date(year + 1, d[1], d[2])
    except ValueError:
        return None
    return (target - today).days


_FUZZY = {"weather": "weather", "forecast": "weather", "rain": "weather", "tomorrow": "weather",
          "temperature": "weather", "irrigate": "irrigate", "irrigation": "irrigate"}


def _keyword_intent(text: str) -> str:
    low = text.lower()
    if faq.lookup(text) and not re.search(r"should i|my field|recommend|\bfield\b|rain|weather|forecast|tomorrow|\bwhy\b", low):
        return "general"  # a plain farming question such as "what is drip irrigation?"
    if any(k in low for k in KEYWORDS["irrigate"]) and any(k in low for k in KEYWORDS["weather"]) \
            and not any(k in low for k in KEYWORDS["why"]):
        return "irrigate"  # "it will rain but my field is irrigated, should I water?" needs the model
    for intent in ("why", "weather", "irrigate"):
        if any(k in low for k in KEYWORDS[intent]):
            return intent
    if faq.lookup(text):
        return "general"
    for word in re.findall(r"[a-z]{5,}", low):  # tolerate typos such as "waether"
        if word in ("water", "watering", "weather"):
            continue
        hit = difflib.get_close_matches(word, list(_FUZZY), n=1, cutoff=0.82)
        if hit:
            return _FUZZY[hit[0]]
    return "general"


def _keyword_when(text: str) -> dict:
    """Day and length of the period, read from plain words (used when Gemini is unavailable)."""
    low = text.lower()
    out: dict = {}
    if "tomorrow" in low:
        out["day_offset"] = 1
    named = _date_offset(text)
    if named is not None:
        out["day_offset"] = named
    if "month" in low:
        out["num_days"] = 30
    elif "week" in low:
        out["num_days"] = 7
    if re.search(r"\b(last|past|previous|yesterday)\b", low):
        out["day_offset"] = -out.get("num_days", 1) if "yesterday" not in low else -1
    return out


def _moisture_from(text: str, history: list[dict]) -> float | None:
    """A soil-moisture value the farmer typed, e.g. "28%" or just "28" after we asked for it."""
    asked = bool(history) and history[-1]["role"] == "bot" and "soil-moisture" in history[-1]["text"].lower()
    m = re.search(r"(\d{1,3}(?:\.\d+)?)\s*%", text) or (re.fullmatch(r"\s*(\d{1,3}(?:\.\d+)?)\s*", text) if asked else None)
    if m and 0 <= float(m.group(1)) <= 100:
        return float(m.group(1))
    return None


YES = re.compile(r"^\s*(y|yes|yeah|yep|yup|ya|haan|han|haa|ha|हाँ|हां|जी हाँ|जी हां|ಹೌದು|ಹೌದ)[\s.!]*$", re.I)
NO = re.compile(r"^\s*(n|no|nope|nah|nahi|nahin|नहीं|नही|ना|ಇಲ್ಲ|ಇಲ್ಲಾ)[\s.!]*$", re.I)


def _yes_no(text: str) -> str | None:
    if YES.match(text):
        return "yes"
    if NO.match(text):
        return "no"
    return None


def _norm(name: str) -> str:
    """'Field C', 'field-c' and 'FieldC' all become 'fieldc'."""
    return re.sub(r"[^\w]", "", name, flags=re.UNICODE).lower()


def _pick_field(fields: list[Field], name: str | None, text: str) -> Field | None:
    low = _norm(text)
    if name:
        for f in fields:
            if _norm(f.name) == _norm(name):
                return f
    hits = [f for f in fields if _norm(f.name) and _norm(f.name) in low]
    if hits:
        return max(hits, key=lambda f: len(_norm(f.name)))
    return fields[0] if len(fields) == 1 else None


def _coords(field: Field) -> tuple[float, float]:
    if field.latitude is not None and field.longitude is not None:
        return field.latitude, field.longitude
    return get_coordinates(field.farm.location)


def _plain_facts_reply(facts: dict) -> str:
    """Used only if Gemini is unavailable: a plain sentence built from the real facts."""
    if facts.get("ask"):
        return facts["ask"]
    if "model_recommendation" in facts:
        m = facts["model_recommendation"]
        rain = facts.get("rain_next_24h_mm") or 0
        note = f" Rain forecast in the next 24 hours: {rain} mm." if rain >= 1 else ""
        if m["irrigation_required"]:
            when = ""
            if m.get("suggested_schedule"):
                first = m["suggested_schedule"][0]
                when = f" Best time: {first['start']} for {first['minutes']} minutes."
            return f"The model recommends irrigating {facts['field']}: about {m['water_mm']} mm. {m['reason']}{note}{when}"
        return f"The model recommends waiting for {facts['field']}. {m['reason']}{note}"
    if "period" in facts and "total_rain_mm" in facts["period"]:
        p = facts["period"]
        return (f"{p['from']} to {p['to']}: total rain {p['total_rain_mm']} mm on {p['rainy_days_over_1mm']} rainy days; "
                f"average temperature {p['avg_min_temp_c']}-{p['avg_max_temp_c']} °C.")
    if "requested_hour" in facts and "time" in facts["requested_hour"]:
        h = facts["requested_hour"]
        return (f"At {h['time']}: {h['summary']}, {h['temperature_c']} °C, "
                f"rain {h['rain_mm']} mm (chance {h['rain_chance_percent']}%).")
    if "forecast" in facts:
        day = facts.get("asked_day", "tomorrow")
        t = facts["forecast"][day]
        return (f"{day.capitalize()}: {t['summary']}, {t['temp_min_c']}-{t['temp_max_c']} °C, "
                f"rain {t['rain_mm']} mm (chance {t['rain_chance_percent']}%).")
    return ""


@router.post("")
def ask(data: ChatIn, db: Session = Depends(get_db), farmer=Depends(get_current_farmer)):
    fields = (db.query(Field).join(Farm, Field.farm_id == Farm.id)
              .filter(Farm.farmer_id == farmer.id).order_by(Field.id).all())
    history = [h.model_dump() for h in data.history]

    # Farmer answering "Did you irrigate?": save it so it shows in the advice history too.
    choice = data.answer or (_yes_no(data.message) if data.pending_advice_id else None)
    if data.pending_advice_id and choice:
        row = (db.query(AdviceLog).filter(AdviceLog.id == data.pending_advice_id, AdviceLog.farmer_id == farmer.id).first())
        if row:
            row.feedback = "irrigated" if choice == "yes" else "skipped"
            row.feedback_at = datetime.now(timezone.utc)
            db.commit()
            matches = (choice == "yes") == bool(row.irrigation_required)
            english = (
                ("Thank you. I saved that you irrigated." if choice == "yes" else "Thank you. I saved that you did not irrigate.")
                + " It now shows in your advice history. "
                + ("That matches what the model advised." if matches else
                   "That is different from what the model advised, which is fine. You know your field best.")
            )
            reply, translated = english, data.language == "English"
            if data.language != "English":
                try:
                    reply, translated = sarvam.translate(english, data.language), True
                except Exception:
                    pass
            return {"reply": reply, "reply_english": english, "intent": "feedback", "field_id": row.field_id,
                    "translated": translated, "gemini_configured": gemini.configured(), "gemini_error": None,
                    "advice_id": row.id, "ask_feedback": False, "feedback_saved": True}

    # 1. Understand the question
    gemini_error = None
    advice_id = None
    quick = _keyword_intent(data.message)
    if quick == "general" and data.message.isascii() and not history:
        routed = {"intent": "general", "field_name": None}  # saves one Gemini call (free tier is rate limited)
    else:
        try:
            routed = gemini.route(data.message, history, [f.name for f in fields])
        except Exception as e:
            gemini_error = str(e)
            routed = {"intent": quick, "field_name": None, **_keyword_when(data.message)}
            # The farmer may be answering "Which field do you mean?": go back to their earlier question.
            if history and history[-1]["role"] == "bot" and "which field" in history[-1]["text"].lower():
                earlier = next((h["text"] for h in reversed(history) if h["role"] == "user"), "")
                routed["intent"] = _keyword_intent(earlier)
                routed.update(_keyword_when(earlier))
    intent = routed["intent"]
    moisture = _moisture_from(data.message, history)
    if moisture is not None and history and "soil-moisture" in history[-1]["text"].lower():
        intent = "irrigate"  # the farmer is answering our question
        if not routed.get("field_name"):  # keep the field we were talking about
            for h in reversed(history):
                hit = next((f.name for f in fields if _norm(f.name) and _norm(f.name) in _norm(h["text"])), None)
                if hit:
                    routed["field_name"] = hit
                    break

    if intent in ("irrigate", "why") and not routed.get("field_name"):
        for h in reversed(history):  # keep talking about the field the farmer named earlier
            if h["role"] != "user":
                continue
            hit = next((f.name for f in fields if _norm(f.name) and _norm(f.name) in _norm(h["text"])), None)
            if hit:
                routed["field_name"] = hit
                break

    # 2. Gather real facts (never invented)
    facts: dict | None = None
    field_id = None
    if intent != "general":
        if not fields:
            facts = {"ask": "No field is registered yet. Please add a field first, then ask again."}
        else:
            field = _pick_field(fields, routed.get("field_name"), data.message)
            if field is None and intent == "weather":
                field = fields[0]  # the forecast depends on the farm's location, so any field will do
            if field is None:
                names = ", ".join(f.name for f in fields)
                facts = {"ask": f"Which field do you mean? Your fields are: {names}."}
            else:
                field_id = field.id
                facts = {"field": field.name, "crop": field.crop_type}
                try:
                    if intent == "weather":
                        days = routed.get("num_days") if isinstance(routed.get("num_days"), int) else 1
                        off = routed.get("day_offset") if isinstance(routed.get("day_offset"), int) else 0
                        if off > 15:
                            facts["ask"] = ("Open-Meteo forecasts only reach 16 days ahead, so I cannot tell the "
                                            "weather for that date yet. Please ask again closer to the date.")
                            raise _Done
                        if days > 1 or off not in (0, 1):
                            facts["period"] = chat_tools.period(*_coords(field), off, days)
                            raise _Done
                        fc = chat_tools.forecast(*_coords(field))
                        facts["forecast"] = {k: v for k, v in fc.items() if not k.startswith("_")}
                        facts["asked_day"] = "tomorrow" if routed.get("day_offset") == 1 else "today"
                        hour = routed.get("hour")
                        if isinstance(hour, int) and 0 <= hour <= 23:
                            offset = routed.get("day_offset") if isinstance(routed.get("day_offset"), int) else 0
                            facts["requested_hour"] = chat_tools.at_hour(fc, offset, hour) or {
                                "note": "That time is outside the 3-day forecast."}
                    elif intent == "irrigate":
                        rain = 0.0
                        try:
                            rain = chat_tools.forecast(*_coords(field))["rain_next_24h_mm"]
                            facts["rain_next_24h_mm"] = rain
                        except Exception:
                            facts["note"] = "Forecast was not available, so rain was assumed to be 0."
                        res = predict_for_field(field.id, PredictOverrides(forecast_rainfall_mm=rain, soil_moisture=moisture), db, farmer)
                        advice_id = res.get("advice_id")
                        facts["model_recommendation"] = {
                            "irrigation_required": res["irrigation_required"],
                            "water_mm": res["recommended_amount_mm"],
                            "litres_per_acre": res["recommended_litres_per_acre"],
                            "confidence_percent": round(res["confidence"] * 100),
                            "reason": res["reason"],
                            "main_factors": [f"{f['key']} pushed towards {f['direction']}" for f in res.get("factors", [])],
                        }
                        sch = res.get("schedule")
                        if sch and sch.get("sessions"):
                            facts["model_recommendation"]["suggested_schedule"] = [
                                {"start": x["start"].replace("T", " "), "minutes": x["duration_min"], "mm": x["amount_mm"]}
                                for x in sch["sessions"]]
                            facts["model_recommendation"]["schedule_assumption"] = (
                                f"{sch['method']} watering at about {sch['rate_mm_per_hour']} mm per hour")
                        elif sch and "rain_all_window" in sch.get("notes", []):
                            facts["model_recommendation"]["schedule_note"] = (
                                "Rain is expected in every suitable time in the next 48 hours, so check again later.")
                    else:  # why
                        last = (db.query(AdviceLog).filter(AdviceLog.farmer_id == farmer.id, AdviceLog.field_id == field.id)
                                .order_by(AdviceLog.id.desc()).first())
                        if last is None or not last.inputs_json:
                            facts["ask"] = ("There is no earlier recommendation for this field. "
                                            "Ask 'Should I irrigate my field?' first.")
                        else:
                            res = predict_irrigation(json.loads(last.inputs_json))
                            facts["model_recommendation"] = {
                                "irrigation_required": res["irrigation_required"],
                                "water_mm": res["recommended_amount_mm"],
                                "confidence_percent": round(res["confidence"] * 100),
                                "reason": res["reason"],
                                "main_factors": [f"{f['key']} = {f['value']}{f['unit']} pushed towards {f['direction']}"
                                                 for f in res.get("factors", [])],
                                "inputs": {k: last_v for k, last_v in json.loads(last.inputs_json).items()
                                           if k in ("soil_moisture", "forecast_rainfall_mm", "air_temperature", "air_humidity", "et0_mm")},
                            }
                except _Done:
                    pass
                except HTTPException as e:
                    if e.status_code == 422:
                        facts = {"field": field.name,
                                 "ask": "There is no soil-moisture reading for this field yet. "
                                        "What is the current soil moisture in percent?"}
                    else:
                        facts = {"field": field.name, "ask": "I could not check this field right now. Please try again."}
                except Exception:
                    facts = {"field": field.name, "ask": "I could not get that information right now. Please try again."}

    # 3. Word the answer (Gemini), keep the facts exact
    try:
        english = gemini.answer(data.message, history, facts)
        if english.lstrip().upper().startswith("FACTS"):  # echoed the raw data: use the plain version
            english = _plain_facts_reply(facts or {}) or english.split("\n", 1)[-1]
    except Exception as e:
        gemini_error = str(e)
        english = _plain_facts_reply(facts or {}) or (facts is None and faq.lookup(data.message)) or (
            "I cannot answer that right now. You can still ask about the weather, "
            "or whether you should irrigate your field.")

    ask_feedback = advice_id is not None and bool(facts and "model_recommendation" in facts)
    if ask_feedback:
        english = english.rstrip() + " Did you irrigate your field? Please answer yes or no."

    # 4. Selected language (Sarvam AI)
    reply, translated = english, data.language == "English"
    if data.language != "English":
        try:
            reply, translated = sarvam.translate(english, data.language), True
        except Exception:
            reply, translated = english, False

    return {"reply": reply, "reply_english": english, "intent": intent,
            "field_id": field_id, "translated": translated,
            "gemini_configured": gemini.configured(), "gemini_error": gemini_error,
            "advice_id": advice_id, "ask_feedback": ask_feedback, "feedback_saved": False}