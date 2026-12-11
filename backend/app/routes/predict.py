import json
from datetime import datetime
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field as PField
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_farmer
from app.models import Farm, Field, Sensor, SensorReading
from app.advice_models import AdviceLog
from app.services.predictor import predict_irrigation
from app.services.scheduler import schedule_for
from app.services.open_meteo_live import get_live_conditions
from app.services.soil_moisture_ingestion import get_coordinates

router = APIRouter(prefix="/predict", tags=["Irrigation Prediction"])


class PredictOverrides(BaseModel):
    soil_moisture: float | None = PField(default=None, ge=0, le=100)
    soil_temperature: float | None = None
    air_temperature: float | None = None
    air_humidity: float | None = PField(default=None, ge=0, le=100)
    rainfall_mm: float = 0.0
    forecast_rainfall_mm: float = 0.0
    wind_speed: float = 2.5
    forecast_temperature: float | None = None
    et0_mm: float | None = None
    # How the farmer waters. It decides how many minutes the schedule runs.
    irrigation_method: Literal["drip", "sprinkler", "flood"] = "sprinkler"


def _latest(db, field_id, sensor_type):
    r = db.query(SensorReading).join(Sensor, SensorReading.sensor_id == Sensor.id).filter(
        Sensor.field_id == field_id, Sensor.sensor_type == sensor_type
    ).order_by(SensorReading.recorded_at.desc()).first()
    return None if r is None else (r.reading_value if r.reading_value is not None else r.soil_moisture)


@router.post("/{field_id}")
def predict_for_field(field_id: int, data: PredictOverrides = PredictOverrides(),
                      db: Session = Depends(get_db), farmer=Depends(get_current_farmer)):
    field = db.query(Field).join(Farm, Field.farm_id == Farm.id).filter(
        Field.id == field_id, Farm.farmer_id == farmer.id).first()
    if not field:
        raise HTTPException(404, "Field not found.")

    # Sensor values win over defaults; explicit request values win over sensors.
    def pick(name, sensor_type, default):
        v = getattr(data, name)
        if v is not None:
            return v
        s = _latest(db, field.id, sensor_type)
        return s if s is not None else default

    # Live ET0 + soil temperature from Open-Meteo (field GPS, else geocoded farm location)
    live = None
    lat = lon = None
    try:
        if field.latitude is not None and field.longitude is not None:
            lat, lon = field.latitude, field.longitude
        else:
            lat, lon = get_coordinates(field.farm.location)
        live = get_live_conditions(lat, lon)
    except Exception:
        live = None

    sm = pick("soil_moisture", "soil_moisture", None)
    if sm is None:
        raise HTTPException(422, "No soil-moisture reading yet. Add a reading or pass soil_moisture.")
    air_t = pick("air_temperature", "air_temperature", 30.0)
    inputs = dict(
        crop_type=field.crop_type, growth_stage=field.growth_stage, soil_type=field.soil_type,
        field_area_acres=field.area, soil_moisture=sm,
        soil_temperature=pick("soil_temperature", "soil_temperature",
                              live["soil_temperature"] if live and live["soil_temperature"] is not None else air_t - 2),
        air_temperature=air_t, air_humidity=pick("air_humidity", "air_humidity", 65),
        rainfall_mm=data.rainfall_mm, forecast_rainfall_mm=data.forecast_rainfall_mm,
        wind_speed=data.wind_speed, forecast_temperature=data.forecast_temperature or air_t + 1,
        et0_mm=data.et0_mm if data.et0_mm is not None else (live["et0_mm"] if live else 3.5), hour=datetime.now().hour)
    try:
        result = predict_irrigation(inputs)
    except Exception as e:
        raise HTTPException(500, f"Prediction failed: {e}")
    # Remember this advice so the farmer can see a history and say what they did.
    advice_id = None
    try:
        log = AdviceLog(
            farmer_id=farmer.id, field_id=field.id,
            irrigation_required=bool(result["irrigation_required"]),
            confidence=result["confidence"], recommended_amount_mm=result["recommended_amount_mm"],
            reason=result["reason"], soil_moisture=sm,
            inputs_json=json.dumps(inputs, default=str))
        db.add(log)
        db.commit()
        advice_id = log.id
    except Exception:
        db.rollback()  # never block the advice because the history could not be saved

    # When to water: best time slots in the next 48 hours (cool, dry, calm; early morning first).
    schedule = None
    if result["irrigation_required"]:
        try:
            schedule = schedule_for(lat, lon, result["recommended_amount_mm"], data.irrigation_method)
        except Exception:
            schedule = None

    return {"advice_id": advice_id, "schedule": schedule, "field_id": field.id, "field_name": field.name, "inputs_used": inputs,
            "et0_source": "Open-Meteo (live)" if live and data.et0_mm is None else ("request" if data.et0_mm is not None else "default 3.5 mm"),
            **result}