import requests

from datetime import datetime, timezone
from sqlalchemy.orm import Session

from app.models import (
    Farm,
    Field,
    ModelledSoilMoistureReading
)

from app.services.open_meteo import fetch_soil_moisture


GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"


def get_coordinates(location: str):
    """Resolve a farm location into latitude and longitude."""

    response = requests.get(
        GEOCODING_URL,
        params={
            "name": location,
            "count": 1,
            "language": "en",
            "format": "json"
        },
        timeout=20
    )

    response.raise_for_status()

    data = response.json()
    results = data.get("results", [])

    if not results:
        raise ValueError(
            f"Could not find coordinates for location: {location}"
        )

    return (
        float(results[0]["latitude"]),
        float(results[0]["longitude"])
    )


def ingest_field_soil_moisture(
    db: Session,
    field: Field
):
    """
    Fetch and store Open-Meteo estimates for one field.
    """

    farm = db.query(Farm).filter(
        Farm.id == field.farm_id
    ).first()

    if not farm:
        raise ValueError("Farm associated with field was not found.")

    latitude, longitude = get_coordinates(farm.location)

    readings = fetch_soil_moisture(
        latitude,
        longitude
    )

    inserted = 0
    updated = 0

    try:
        for item in readings:

            existing = db.query(
                ModelledSoilMoistureReading
            ).filter(
                ModelledSoilMoistureReading.field_id == field.id,
                ModelledSoilMoistureReading.source == "OPEN_METEO",
                ModelledSoilMoistureReading.depth_range == item["depth_range"],
                ModelledSoilMoistureReading.forecast_for == item["forecast_for"]
            ).first()

            if existing:
                existing.reading_value = item["reading_value"]
                existing.unit = item["unit"]
                existing.fetched_at = datetime.now(timezone.utc)
                existing.data_kind = item["data_kind"]
                updated += 1

            else:
                record = ModelledSoilMoistureReading(
                    field_id=field.id,
                    source="OPEN_METEO",
                    depth_range=item["depth_range"],
                    reading_value=item["reading_value"],
                    unit=item["unit"],
                    forecast_for=item["forecast_for"],
                    fetched_at=datetime.now(timezone.utc),
                    data_kind=item["data_kind"]
                )

                db.add(record)
                inserted += 1

        db.commit()

    except Exception:
        db.rollback()
        raise

    return {
        "field_id": field.id,
        "inserted": inserted,
        "updated": updated,
        "latitude": latitude,
        "longitude": longitude
    }


def ingest_all_fields(db: Session):
    """Fetch estimates for all registered fields."""

    fields = db.query(Field).all()

    results = []

    for field in fields:
        try:
            result = ingest_field_soil_moisture(db, field)
            results.append({
                "status": "success",
                **result
            })

        except Exception as error:
            db.rollback()

            results.append({
                "status": "failed",
                "field_id": field.id,
                "error": str(error)
            })

    return results