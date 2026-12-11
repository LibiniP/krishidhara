"""Collects the live facts about a field (sensor readings + weather + ML model output) into a Context."""
from datetime import datetime, timezone

from pathlib import Path

import joblib
import pandas as pd
import requests
from sqlalchemy.orm import Session

from app.models import Field, ModelledSoilMoistureReading, Sensor, SensorReading
from app.services.alert_engine import Context
from app.services.irrigation_common import FEATURES

FORECAST_URL = "https://api.open-meteo.com/v1/forecast"


def fetch_weather(lat: float, lon: float) -> dict | None:
    """Current weather + rain totals. Returns None if Open-Meteo cannot be reached."""
    try:
        r = requests.get(FORECAST_URL, params={
            "latitude": lat, "longitude": lon, "timezone": "auto", "past_days": 1, "forecast_days": 2,
            "current": "temperature_2m,relative_humidity_2m,wind_speed_10m",
            "hourly": "precipitation,et0_fao_evapotranspiration,soil_temperature_6cm,temperature_2m",
        }, timeout=15)
        r.raise_for_status()
        j = r.json()
        cur, h = j["current"], j["hourly"]
        # "current" time index inside the hourly arrays
        times = h["time"]
        now_prefix = cur["time"][:13]
        idx = next((i for i, t in enumerate(times) if t.startswith(now_prefix)), 24)
        prec = [p or 0.0 for p in h["precipitation"]]
        et0 = [e or 0.0 for e in h["et0_fao_evapotranspiration"]]
        return {
            "air_temperature": cur["temperature_2m"], "air_humidity": cur["relative_humidity_2m"],
            "wind_speed": cur["wind_speed_10m"] / 3.6,   # km/h -> m/s
            "soil_temperature": (h["soil_temperature_6cm"][idx] or cur["temperature_2m"]),
            "rain_past_24h": sum(prec[max(0, idx - 24):idx]),
            "rain_next_24h": sum(prec[idx:idx + 24]),
            "et0_mm": sum(et0[max(0, idx - 24):idx]),
            "forecast_temperature": max(h["temperature_2m"][idx:idx + 24] or [cur["temperature_2m"]]),
            "hour": int(cur["time"][11:13]),
        }
    except Exception:
        return None


def _soil_readings(db: Session, field_id: int):
    return (db.query(SensorReading).join(Sensor, SensorReading.sensor_id == Sensor.id)
            .filter(Sensor.field_id == field_id, Sensor.sensor_type == "soil_moisture")
            .order_by(SensorReading.recorded_at.desc()).limit(12).all())


def build(db: Session, field: Field, weather: dict | None = None, use_network: bool = True) -> Context:
    ctx = Context(field_name=field.name, crop=field.crop_type or "", stage=field.growth_stage or "")
    sensors = db.query(Sensor).filter(Sensor.field_id == field.id).all()
    ctx.sensor_ids = [x.sensor_id for x in sensors if x.sensor_id]
    ctx.has_sensors = len(sensors) > 0

    newest = (db.query(SensorReading).join(Sensor, SensorReading.sensor_id == Sensor.id)
              .filter(Sensor.field_id == field.id).order_by(SensorReading.recorded_at.desc()).first())
    ctx.last_reading_at = newest.recorded_at if newest else None
    if newest is not None:
        v = newest.reading_value if newest.reading_value is not None else newest.soil_moisture
        ctx.last_value = float(v) if v is not None else None

    rows = _soil_readings(db, field.id)
    vals = []
    for r in rows:
        v = r.reading_value if r.reading_value is not None else r.soil_moisture
        if v is not None:
            vals.append(float(v))
    ctx.recent_moisture = vals
    if vals:
        ctx.moisture, ctx.moisture_is_sensor = vals[0], True
    else:
        # No sensor: fall back to Open-Meteo modelled soil moisture (m3/m3 -> rough %).
        m = (db.query(ModelledSoilMoistureReading).filter(ModelledSoilMoistureReading.field_id == field.id)
             .order_by(ModelledSoilMoistureReading.forecast_for.desc()).first())
        if m is not None and m.unit and "m" in m.unit:
            ctx.moisture = round(float(m.reading_value) * 100, 1)

    if weather is None and use_network and field.latitude is not None and field.longitude is not None:
        weather = fetch_weather(field.latitude, field.longitude)
    if weather:
        ctx.rain_past_24h = weather["rain_past_24h"]
        ctx.rain_next_24h = weather["rain_next_24h"]
        ctx.air_temperature = weather.get("air_temperature")
        _ml(ctx, field, weather)
    return ctx


_MODEL = None
MODEL_PATH = Path(__file__).resolve().parent.parent / "ml_models" / "irrigation_model.joblib"


def _load_model():
    global _MODEL
    if _MODEL is None:
        _MODEL = joblib.load(MODEL_PATH)
    return _MODEL


def _ml(ctx: Context, field: Field, w: dict) -> None:
    """Ask the trained model whether this field needs water. Silent if the model file is missing."""
    if ctx.moisture is None:
        return
    try:
        m = _load_model()
        row = {
            "crop_type": field.crop_type, "growth_stage": field.growth_stage, "soil_type": field.soil_type,
            "field_area_acres": field.area, "soil_moisture": ctx.moisture,
            "soil_temperature": w["soil_temperature"], "air_temperature": w["air_temperature"],
            "air_humidity": w["air_humidity"], "rainfall_mm": w["rain_past_24h"],
            "forecast_rainfall_mm": w["rain_next_24h"], "wind_speed": w["wind_speed"],
            "forecast_temperature": w["forecast_temperature"], "et0_mm": w["et0_mm"], "hour": w["hour"],
        }
        df = pd.DataFrame([row])[FEATURES]
        ctx.ml_probability = float(m["classifier"].predict_proba(df)[0, 1])
        ctx.ml_amount_mm = float(max(0.0, m["regressor"].predict(df)[0]))
    except Exception:
        ctx.ml_probability = None
