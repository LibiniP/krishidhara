"""Google Gemini: understands the farmer's question and writes the conversational answer.

Gemini never produces weather numbers or irrigation quantities itself. Those come from
Open-Meteo and the Random Forest model, and Gemini only words them simply.
"""
import json
import logging
import time

import requests

from app.config import GEMINI_API_KEY, GEMINI_MODEL

URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"


log = logging.getLogger("uvicorn.error")


class GeminiError(Exception):
    pass


def configured() -> bool:
    return bool(GEMINI_API_KEY)


def _call(system: str, contents: list[dict], json_mode: bool = False, max_tokens: int = 900) -> str:
    if not GEMINI_API_KEY:
        raise GeminiError("GEMINI_API_KEY is not set in backend/.env")
    body = {
        "systemInstruction": {"parts": [{"text": system}]},
        "contents": contents,
        "generationConfig": {"temperature": 0.3, "maxOutputTokens": max_tokens},
    }
    if json_mode:
        body["generationConfig"]["responseMimeType"] = "application/json"
    # Gemini 2.5 "thinking" tokens count against maxOutputTokens and cut answers short.
    # Short chat answers do not need thinking, so switch it off on the flash models.

    # If one model is out of free quota (429) or unknown (404), try the next one.
    models = [GEMINI_MODEL] + [m for m in ("gemini-2.5-flash-lite", "gemini-2.0-flash") if m != GEMINI_MODEL]
    last = "Gemini gave no answer."
    for model in models:
        cfg = dict(body["generationConfig"])
        if "flash" not in model:
            cfg.pop("thinkingConfig", None)
        elif "2.5" in model:
            cfg["thinkingConfig"] = {"thinkingBudget": 0}
        else:
            cfg.pop("thinkingConfig", None)
        payload = {**body, "generationConfig": cfg}
        for attempt in range(2):
            try:
                r = requests.post(
                    URL.format(model=model),
                    headers={"x-goog-api-key": GEMINI_API_KEY, "Content-Type": "application/json"},
                    json=payload,
                    timeout=25,
                )
            except requests.RequestException:
                last = "Could not reach Gemini."
                break
            if r.status_code != 200:
                try:
                    detail = r.json().get("error", {}).get("message", "")[:160]
                except ValueError:
                    detail = ""
                last = f"{model}: Gemini returned {r.status_code}: {detail}"
                log.warning("Ask KrishiDhara: %s", last)
                if r.status_code in (500, 503) and attempt == 0:
                    time.sleep(3)
                    continue
                break  # 429 / 404 / other: go to the next model
            try:
                parts = r.json()["candidates"][0]["content"]["parts"]
                text = "".join(p.get("text", "") for p in parts).strip()
            except (KeyError, IndexError, ValueError):
                text = ""
            if text:
                return text
            last = f"{model}: Gemini gave an empty answer."
            break
    raise GeminiError(last)


def _history(history: list[dict], message: str) -> list[dict]:
    contents = [
        {"role": "user" if h["role"] == "user" else "model", "parts": [{"text": h["text"]}]}
        for h in history[-6:]
    ]
    contents.append({"role": "user", "parts": [{"text": message}]})
    return contents


ROUTER_SYSTEM = """You route a farmer's question for an irrigation app. Reply with JSON only:
{"intent": one of "weather", "irrigate", "why", "general",
 "field_name": the farmer's field name if they mention one, else null,
 "day_offset": for weather, 0 = today, 1 = tomorrow, negative = past (last week = -7, last month = -30; default 0),
 "num_days": for weather, how many days the question covers (a week = 7, a month = 30, default 1),
 "hour": for weather, the hour of day 0-23 if they ask about a specific time (9 pm = 21), else null}
- weather: asks about rain, temperature or the forecast (today, tomorrow, coming days)
- irrigate: asks whether to water / irrigate their field now, or how much
- why: asks why irrigation was or was not recommended
- general: anything else about farming (what is drip irrigation, saving water, crops...)
The question may be in English, Hindi or Kannada."""


def route(message: str, history: list[dict], field_names: list[str]) -> dict:
    from datetime import date
    system = ROUTER_SYSTEM + f"\nToday's date is {date.today().isoformat()}. For a named date, day_offset = days from today." \
        + f"\nThe farmer's fields: {json.dumps(field_names)}"
    raw = _call(system, _history(history, message), json_mode=True, max_tokens=300)
    data = json.loads(raw)
    if data.get("intent") not in ("weather", "irrigate", "why", "general"):
        data["intent"] = "general"
    return data


ANSWER_SYSTEM = """You are "Ask KrishiDhara", a farming assistant inside an irrigation app used by Indian farmers.
Write the answer in simple English with short sentences and everyday words (it will be translated).
Rules:
- You are a decision-support assistant. The farmer's own experience matters. Never give orders.
- FACTS below come from Open-Meteo and the irrigation model. Use only the numbers in FACTS.
  Never mention the word FACTS or show raw data. Never invent a weather forecast, a rainfall amount, a soil value or a water quantity.
- If the FACTS say the model recommends watering or waiting, repeat that. Never contradict or change it.
- If FACTS contain a note about limits (for example the forecast only reaches 16 days), tell the farmer plainly.
- If FACTS say information is missing, ask the farmer one short clarifying question.
- For general farming questions (no FACTS), give practical, widely accepted guidance. If you are not sure, say so.
  Do not give exact water amounts, fertiliser doses or pesticide advice for a specific field.
- Do not start with a greeting unless the farmer just greeted you. Never end mid-sentence.
- If the farmer says they already irrigated and heavy rain is forecast, do not tell them to undo it. Share the real forecast and suggest they check drainage and hold further watering, as their own judgement allows.
- Keep the answer under 90 words. No markdown, no bullet symbols."""


def answer(message: str, history: list[dict], facts: dict | None) -> str:
    system = ANSWER_SYSTEM
    if facts:
        system += "\n\nFACTS:\n" + json.dumps(facts, ensure_ascii=False)
    else:
        system += "\n\nFACTS: none. This is a general question."
    return _call(system, _history(history, message), max_tokens=900)