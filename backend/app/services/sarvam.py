"""
Sarvam AI helpers: text translation and text-to-speech.

Docs:
  https://docs.sarvam.ai/api-reference/text/translate-text
  https://docs.sarvam.ai/api-reference/text-to-speech/convert

The API key is read from SARVAM_API_KEY (backend/.env). It never reaches the browser.
"""
import re
from functools import lru_cache

import requests

from app.config import SARVAM_API_KEY

TRANSLATE_URL = "https://api.sarvam.ai/translate"
TTS_URL = "https://api.sarvam.ai/text-to-speech"

# Names used by the frontend language selector -> Sarvam language codes.
LANGUAGE_CODES = {
    "English": "en-IN",
    "Hindi": "hi-IN",
    "Kannada": "kn-IN",
}

TRANSLATE_MODEL = "mayura:v1"      # supports Hindi + Kannada
TRANSLATE_LIMIT = 1000             # characters per request for mayura:v1
TTS_MODEL = "bulbul:v3"
TTS_LIMIT = 2500                   # characters per request for bulbul:v3
TIMEOUT_SECONDS = 20


class SarvamError(Exception):
    """Raised when Sarvam is not configured or returns an error."""

    def __init__(self, message: str, status_code: int = 502):
        super().__init__(message)
        self.status_code = status_code


def _headers() -> dict:
    if not SARVAM_API_KEY:
        raise SarvamError(
            "SARVAM_API_KEY is not set. Add it to backend/.env and restart the server.",
            status_code=503,
        )
    return {"api-subscription-key": SARVAM_API_KEY, "Content-Type": "application/json"}


def language_code(name: str) -> str:
    try:
        return LANGUAGE_CODES[name]
    except KeyError:
        raise SarvamError(f"Unsupported language: {name}", status_code=422)


def _error_text(response: requests.Response) -> str:
    try:
        body = response.json()
        err = body.get("error", body)
        return err.get("message") or str(err)
    except Exception:
        return f"Sarvam returned HTTP {response.status_code}."


def _chunks(text: str, limit: int) -> list[str]:
    """Split on sentence ends so each piece stays under the API limit."""
    if len(text) <= limit:
        return [text]
    sentences = re.split(r"(?<=[.!?।])\s+", text)
    out, current = [], ""
    for sentence in sentences:
        if len(sentence) > limit:  # a single very long sentence: hard split
            if current:
                out.append(current)
                current = ""
            out.extend(sentence[i:i + limit] for i in range(0, len(sentence), limit))
        elif len(current) + len(sentence) + 1 > limit:
            out.append(current)
            current = sentence
        else:
            current = f"{current} {sentence}".strip()
    if current:
        out.append(current)
    return out


@lru_cache(maxsize=2048)
def _translate_one(text: str, target_code: str) -> str:
    try:
        response = requests.post(
            TRANSLATE_URL,
            headers=_headers(),
            json={
                "input": text,
                "source_language_code": "en-IN",
                "target_language_code": target_code,
                "model": TRANSLATE_MODEL,
                "mode": "formal",
            },
            timeout=TIMEOUT_SECONDS,
        )
    except requests.RequestException:
        raise SarvamError("Could not reach Sarvam AI. Check the internet connection.")
    if response.status_code != 200:
        raise SarvamError(_error_text(response), status_code=502 if response.status_code >= 500 else 400)
    return response.json()["translated_text"]


def translate(text: str, language: str) -> str:
    """Translate English text into `language` (English returns the text unchanged)."""
    text = (text or "").strip()
    code = language_code(language)
    if not text or code == "en-IN":
        return text
    return " ".join(_translate_one(piece, code) for piece in _chunks(text, TRANSLATE_LIMIT))


def translate_many(texts: list[str], language: str) -> list[str]:
    return [translate(text, language) for text in texts]


def speak(text: str, language: str) -> str:
    """Return base64-encoded MP3 audio of `text` read aloud in `language`."""
    text = (text or "").strip()
    if not text:
        raise SarvamError("Nothing to read aloud.", status_code=422)
    code = language_code(language)
    text = text[:TTS_LIMIT]
    try:
        response = requests.post(
            TTS_URL,
            headers=_headers(),
            json={
                "text": text,
                "language_code": code,
                "model": TTS_MODEL,
                "output_audio_codec": "mp3",
            },
            timeout=TIMEOUT_SECONDS * 2,
        )
    except requests.RequestException:
        raise SarvamError("Could not reach Sarvam AI. Check the internet connection.")
    if response.status_code != 200:
        raise SarvamError(_error_text(response), status_code=502 if response.status_code >= 500 else 400)
    audios = response.json().get("audios") or []
    if not audios:
        raise SarvamError("Sarvam returned no audio.")
    return audios[0]