from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_farmer

from app.models import (
    Farmer,
    Farm,
    Field,
    ModelledSoilMoistureReading
)

from app.services.soil_moisture_ingestion import (
    ingest_field_soil_moisture
)


router = APIRouter(
    prefix="/soil-moisture",
    tags=["Modelled Soil Moisture"]
)


def verify_field_ownership(
    field_id: int,
    farmer: Farmer,
    db: Session
):
    field = db.query(Field).join(
        Farm,
        Field.farm_id == Farm.id
    ).filter(
        Field.id == field_id,
        Farm.farmer_id == farmer.id
    ).first()

    if not field:
        raise HTTPException(
            status_code=404,
            detail="Field not found."
        )

    return field


@router.post("/sync/{field_id}")
def sync_field_soil_moisture(
    field_id: int,
    db: Session = Depends(get_db),
    farmer: Farmer = Depends(get_current_farmer)
):
    field = verify_field_ownership(
        field_id,
        farmer,
        db
    )

    try:
        return {
            "message": "Soil-moisture ingestion completed.",
            **ingest_field_soil_moisture(db, field)
        }

    except Exception as error:
        db.rollback()

        raise HTTPException(
            status_code=502,
            detail=str(error)
        )


@router.get("/{field_id}")
def get_soil_moisture_history(
    field_id: int,
    days: int = Query(default=1, ge=1, le=30),
    depth: str = Query(default="9-27 cm"),
    db: Session = Depends(get_db),
    farmer: Farmer = Depends(get_current_farmer)
):
    verify_field_ownership(
        field_id,
        farmer,
        db
    )

    valid_depths = [
        "0-1 cm",
        "3-9 cm",
        "9-27 cm",
        "27-81 cm"
    ]

    if depth not in valid_depths:
        raise HTTPException(
            status_code=400,
            detail="Invalid soil depth."
        )

    now = datetime.now(timezone.utc)
    start_time = now - timedelta(days=days)

    readings = db.query(
        ModelledSoilMoistureReading
    ).filter(
        ModelledSoilMoistureReading.field_id == field_id,
        ModelledSoilMoistureReading.depth_range == depth,
        ModelledSoilMoistureReading.forecast_for >= start_time,
        ModelledSoilMoistureReading.forecast_for <= now + timedelta(days=7)
    ).order_by(
        ModelledSoilMoistureReading.forecast_for.asc()
    ).all()

    return {
        "field_id": field_id,
        "depth_range": depth,
        "days": days,
        "source": "Open-Meteo",
        "measurement_type": "Modelled soil moisture (VWC)",
        "unit": "m³/m³",
        "display_unit": "%",
        "readings": [
            {
                "timestamp": reading.forecast_for,
                "value": reading.reading_value,
                "percentage": round(
                    reading.reading_value * 100,
                    2
                ),
                "unit": reading.unit,
                "data_kind": reading.data_kind
            }
            for reading in readings
        ]
    }


@router.get("/{field_id}/24h")
def get_24_hour_data(
    field_id: int,
    db: Session = Depends(get_db),
    farmer: Farmer = Depends(get_current_farmer)
):
    return get_soil_moisture_history(
        field_id=field_id,
        days=1,
        depth="9-27 cm",
        db=db,
        farmer=farmer
    )


@router.get("/{field_id}/7d")
def get_7_day_data(
    field_id: int,
    db: Session = Depends(get_db),
    farmer: Farmer = Depends(get_current_farmer)
):
    return get_soil_moisture_history(
        field_id=field_id,
        days=7,
        depth="9-27 cm",
        db=db,
        farmer=farmer
    )


@router.get("/{field_id}/30d")
def get_30_day_data(
    field_id: int,
    db: Session = Depends(get_db),
    farmer: Farmer = Depends(get_current_farmer)
):
    return get_soil_moisture_history(
        field_id=field_id,
        days=30,
        depth="9-27 cm",
        db=db,
        farmer=farmer
    )