"""Sarvam AI endpoints added for voice questions and for translating the app's own text.

  POST /voice/transcribe  - a recorded question (audio) -> text
  POST /i18n/batch        - English interface sentences -> Hindi/Kannada (each is translated once, then kept in the database)
"""
import hashlib
from concurrent.futures import ThreadPoolExecutor
from typing import Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app import config
from app.alert_models import TranslationCache
from app.database import get_db
from app.dependencies import get_current_farmer
from app.services import sarvam_client

router = APIRouter(tags=["Sarvam"])

MAX_AUDIO_BYTES = 5 * 1024 * 1024       # about a minute of speech
MAX_TEXTS, MAX_TEXT_LEN = 80, 400


@router.post("/voice/transcribe")
async def transcribe(file: UploadFile = File(...), language: Literal["en", "hi", "kn", "unknown"] = Form("unknown"),
                     farmer=Depends(get_current_farmer)):
    audio = await file.read()
    if len(audio) > MAX_AUDIO_BYTES:
        raise HTTPException(413, "The recording is too long. Please ask a shorter question.")
    return sarvam_client.transcribe(audio, file.filename or "voice.webm", file.content_type or "audio/webm", language)


class BatchIn(BaseModel):
    language: Literal["hi", "kn"]
    texts: list[str] = Field(..., max_length=MAX_TEXTS)


def _h(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


@router.post("/i18n/batch")
def translate_batch(body: BatchIn, db: Session = Depends(get_db)):
    """Open (no login) because the sign-in page is translated too, so it is limited in size.
    Returns {"translations": [str|null, ...], "pending": n}. null = Sarvam could not translate it (the app shows English)."""
    for t in body.texts:
        if len(t) > MAX_TEXT_LEN:
            raise HTTPException(422, f"Each text may have at most {MAX_TEXT_LEN} characters.")
    hashes = [_h(t) for t in body.texts]
    rows = (db.query(TranslationCache).filter(TranslationCache.lang == body.language,
                                              TranslationCache.source_hash.in_(set(hashes))).all()) if hashes else []
    have = {r.source_hash: r.translated for r in rows}

    missing = sorted({t for t, h in zip(body.texts, hashes) if h not in have and t.strip()})
    if missing and config.SARVAM_API_KEY:
        with ThreadPoolExecutor(max_workers=8) as pool:
            done = list(pool.map(lambda t: sarvam_client.translate(t, body.language), missing))
        for text, out in zip(missing, done):
            if out:
                have[_h(text)] = out
                db.add(TranslationCache(lang=body.language, source_hash=_h(text), source_text=text, translated=out))
        db.commit()

    result = [have.get(h) if t.strip() else t for t, h in zip(body.texts, hashes)]
    return {"translations": result, "pending": sum(1 for r in result if r is None)}
