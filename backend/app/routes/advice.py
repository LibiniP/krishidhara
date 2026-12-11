"""Advice history and farmer feedback ("I irrigated" / "I skipped")."""
from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.advice_models import AdviceLog
from app.database import get_db
from app.dependencies import get_current_farmer
from app.models import Field

router = APIRouter(prefix="/advice", tags=["Advice history"])


class FeedbackIn(BaseModel):
    feedback: Literal["irrigated", "skipped"] | None = None  # null clears the answer


def _followed(row: AdviceLog) -> bool | None:
    """Did the farmer do what the model advised? None while unanswered."""
    if row.feedback is None:
        return None
    return (row.feedback == "irrigated") == bool(row.irrigation_required)


def _item(row: AdviceLog, field_name: str) -> dict:
    return {
        "id": row.id,
        "field_id": row.field_id,
        "field_name": field_name,
        "created_at": row.created_at.isoformat() if row.created_at else None,
        "irrigation_required": bool(row.irrigation_required),
        "confidence": row.confidence,
        "recommended_amount_mm": row.recommended_amount_mm,
        "reason": row.reason,
        "soil_moisture": row.soil_moisture,
        "feedback": row.feedback,
        "followed": _followed(row),
    }


@router.get("/history")
def history(field_id: int | None = None, limit: int = Query(15, ge=1, le=100),
            db: Session = Depends(get_db), farmer=Depends(get_current_farmer)):
    base = db.query(AdviceLog).filter(AdviceLog.farmer_id == farmer.id)
    if field_id is not None:
        base = base.filter(AdviceLog.field_id == field_id)

    everything = base.all()
    answered = [r for r in everything if r.feedback is not None]
    summary = {
        "total": len(everything),
        "answered": len(answered),
        "followed": sum(1 for r in answered if _followed(r)),
    }

    rows = (
        base.add_entity(Field).join(Field, AdviceLog.field_id == Field.id)
        .order_by(AdviceLog.created_at.desc(), AdviceLog.id.desc()).limit(limit).all()
    )
    return {"summary": summary, "items": [_item(log, field.name) for log, field in rows]}


@router.post("/{advice_id}/feedback")
def save_feedback(advice_id: int, data: FeedbackIn,
                  db: Session = Depends(get_db), farmer=Depends(get_current_farmer)):
    row = db.query(AdviceLog).filter(AdviceLog.id == advice_id, AdviceLog.farmer_id == farmer.id).first()
    if not row:
        raise HTTPException(404, "Advice not found.")
    row.feedback = data.feedback
    row.feedback_at = datetime.now(timezone.utc) if data.feedback else None
    db.commit()
    field = db.query(Field).filter(Field.id == row.field_id).first()
    return _item(row, field.name if field else "")