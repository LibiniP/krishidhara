from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.dependencies import get_current_farmer
from app.services import sarvam

router = APIRouter(prefix="/language", tags=["Language (Sarvam AI)"])

LanguageName = Literal["English", "Hindi", "Kannada"]


class TranslateRequest(BaseModel):
    texts: list[str] = Field(min_length=1, max_length=40)
    target_language: LanguageName


class SpeakRequest(BaseModel):
    text: str = Field(min_length=1, max_length=2500)
    language: LanguageName


@router.get("/status")
def status():
    """Lets the frontend know whether Sarvam is configured, without exposing the key."""
    return {"sarvam_configured": bool(sarvam.SARVAM_API_KEY),
            "languages": list(sarvam.LANGUAGE_CODES)}


@router.post("/translate")
def translate(data: TranslateRequest, farmer=Depends(get_current_farmer)):
    try:
        return {"language": data.target_language,
                "translations": sarvam.translate_many(data.texts, data.target_language)}
    except sarvam.SarvamError as e:
        raise HTTPException(status_code=e.status_code, detail=str(e))


@router.post("/speak")
def speak(data: SpeakRequest, farmer=Depends(get_current_farmer)):
    try:
        return {"mime_type": "audio/mpeg", "audio_base64": sarvam.speak(data.text, data.language)}
    except sarvam.SarvamError as e:
        raise HTTPException(status_code=e.status_code, detail=str(e))