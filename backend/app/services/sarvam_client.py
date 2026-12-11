"""Sarvam AI calls used by the new voice and translation features.

  translate(text, "hi"|"kn")  - English -> Hindi/Kannada (cached in memory)
  transcribe(audio_bytes, ...) - speech -> text (voice questions)

Every function returns None / an error dict instead of raising, so the app keeps working when Sarvam is down.
There is NO hand-written Hindi or Kannada anywhere: if Sarvam cannot translate, the English text is used.
"""
import re

import requests

from app import config

BASE = "https://api.sarvam.ai"
LANG_CODES = {"hi": "hi-IN", "kn": "kn-IN", "en": "en-IN"}
_cache: dict = {}
_PLACEHOLDER = re.compile(r"\{[a-zA-Z_]+\}")


def placeholders(text: str) -> list:
    return sorted(_PLACEHOLDER.findall(text or ""))


def translate(text: str, lang: str):
    """One English text -> `lang`. None when Sarvam is not set up, fails, or breaks a {placeholder}."""
    text = (text or "").strip()
    if not text or lang not in ("hi", "kn"):
        return None
    if not config.SARVAM_API_KEY:
        return None
    key = (text, lang)
    if key in _cache:
        return _cache[key]
    try:
        r = requests.post(
            f"{BASE}/translate",
            headers={"api-subscription-key": config.SARVAM_API_KEY, "Content-Type": "application/json"},
            json={"input": text[:1000], "source_language_code": "en-IN", "target_language_code": LANG_CODES[lang],
                  "model": "mayura:v1", "mode": "formal", "numerals_format": "international"},
            timeout=20)
        if r.status_code != 200:
            return None
        out = (r.json().get("translated_text") or "").strip()
    except Exception:
        return None
    if not out or placeholders(out) != placeholders(text):    # a lost {n} would show as broken text
        return None
    _cache[key] = out
    return out


def transcribe(audio: bytes, filename: str = "voice.webm", content_type: str = "audio/webm", language: str = "unknown") -> dict:
    """Speech to text. language: hi | kn | en | unknown (Sarvam detects it). Returns {"text", "language"} or {"error"}."""
    if not config.SARVAM_API_KEY:
        return {"error": "no_keys"}
    if not audio:
        return {"error": "empty"}
    code = LANG_CODES.get(language, "unknown")
    try:
        r = requests.post(
            f"{BASE}/speech-to-text",
            headers={"api-subscription-key": config.SARVAM_API_KEY},
            files={"file": (filename, audio, content_type.split(";")[0] or "audio/webm")},
            data={"model": "saarika:v2.5", "language_code": code},
            timeout=60)
        if r.status_code != 200:
            return {"error": "error", "detail": f"Sarvam {r.status_code}: {r.text[:150]}"}
        j = r.json()
        text = (j.get("transcript") or "").strip()
        if not text:
            return {"error": "nothing_heard"}
        lc = (j.get("language_code") or code or "").split("-")[0]
        return {"text": text, "language": lc if lc in ("hi", "kn", "en") else ""}
    except Exception as e:
        return {"error": "error", "detail": str(e)[:150]}
