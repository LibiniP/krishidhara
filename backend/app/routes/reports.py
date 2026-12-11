"""Downloadable field report: /reports/{field_id}?format=pdf|csv&days=30"""
import re
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_farmer
from app.models import Farm, Field
from app.services import reports

router = APIRouter(prefix="/reports", tags=["Reports"])


@router.get("/{field_id}")
def field_report(field_id: int, format: Literal["pdf", "csv"] = "pdf", days: int = Query(30, ge=1, le=365),
                 db: Session = Depends(get_db), farmer=Depends(get_current_farmer)):
    field = (db.query(Field).join(Farm, Field.farm_id == Farm.id)
             .filter(Field.id == field_id, Farm.farmer_id == farmer.id).first())
    if not field:
        raise HTTPException(404, "Field not found.")
    data = reports.collect(db, field, days)
    safe = re.sub(r"[^A-Za-z0-9_-]+", "_", field.name).strip("_") or "field"
    if format == "csv":
        body, mime = reports.build_csv(field, data), "text/csv; charset=utf-8"
    else:
        body, mime = reports.build_pdf(field, farmer.name, data), "application/pdf"
    return Response(content=body, media_type=mime,
                    headers={"Content-Disposition": f'attachment; filename="krishidhara_{safe}_{days}d.{format}"'})
