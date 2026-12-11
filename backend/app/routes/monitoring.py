"""Real data for the Interactive Monitoring section."""
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_farmer
from app.models import Farm, Field
from app.services import monitoring
from app.services.soil_moisture_ingestion import get_coordinates

router = APIRouter(prefix="/monitoring", tags=["Monitoring"])


@router.get("/{field_id}")
def field_monitoring(field_id: int, period: Literal["24h", "7d", "30d"] = "24h",
                     db: Session = Depends(get_db), farmer=Depends(get_current_farmer)):
    field = (db.query(Field).join(Farm, Field.farm_id == Farm.id)
             .filter(Field.id == field_id, Farm.farmer_id == farmer.id).first())
    if not field:
        raise HTTPException(404, "Field not found.")
    lat, lon = field.latitude, field.longitude
    if lat is None or lon is None:
        try:
            lat, lon = get_coordinates(field.farm.location)
        except Exception:
            lat = lon = None
    return monitoring.build(db, field, lat, lon, period)