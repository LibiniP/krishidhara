
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models import (
    Farmer,
    Sensor,
    SensorReading,
    Field,
    Farm
)
from app.schemas import ReadingCreate
from app.dependencies import get_current_farmer


router = APIRouter(
    prefix="/readings",
    tags=["Sensor Readings"]
)


# --------------------------------
# SENSOR VALIDATION RULES
# --------------------------------

SENSOR_RULES = {
    "soil_moisture": {
        "unit": "%",
        "minimum": 0,
        "maximum": 100
    },
    "air_temperature": {
        "unit": "°C",
        "minimum": -50,
        "maximum": 80
    },
    "air_humidity": {
        "unit": "%",
        "minimum": 0,
        "maximum": 100
    },
    "soil_temperature": {
        "unit": "°C",
        "minimum": -20,
        "maximum": 80
    },
    "rainfall": {
        "unit": "mm",
        "minimum": 0,
        "maximum": 1000
    },
    "soil_ph": {
        "unit": "pH",
        "minimum": 0,
        "maximum": 14
    }
}


# --------------------------------
# ADD A SENSOR READING
# --------------------------------

@router.post("/")
def add_reading(
    data: ReadingCreate,
    db: Session = Depends(get_db),
    farmer: Farmer = Depends(get_current_farmer)
):
    # Verify that the sensor belongs to the logged-in farmer.
    sensor = db.query(Sensor).join(
        Field,
        Sensor.field_id == Field.id
    ).join(
        Farm,
        Field.farm_id == Farm.id
    ).filter(
        Sensor.sensor_id == data.sensor_id,
        Farm.farmer_id == farmer.id
    ).first()

    if not sensor:
        raise HTTPException(
            status_code=404,
            detail="Sensor not found in your registered farms."
        )

    sensor_type = sensor.sensor_type

    if sensor_type not in SENSOR_RULES:
        raise HTTPException(
            status_code=400,
            detail="Unsupported sensor type."
        )

    value = data.actual_value
    rules = SENSOR_RULES[sensor_type]

    if not rules["minimum"] <= value <= rules["maximum"]:
        raise HTTPException(
            status_code=422,
            detail=(
                f"Value for {sensor_type} must be between "
                f"{rules['minimum']} and {rules['maximum']} "
                f"{rules['unit']}."
            )
        )

    reading = SensorReading(
        sensor_id=sensor.id,
        reading_value=value,
        unit=rules["unit"],
        soil_moisture=(
            value if sensor_type == "soil_moisture" else None
        ),
        recorded_at=data.recorded_at
    )

    db.add(reading)
    db.commit()
    db.refresh(reading)

    return {
        "message": "Sensor reading saved successfully",
        "reading_id": reading.id,
        "sensor_type": sensor_type,
        "value": value,
        "unit": rules["unit"]
    }


# --------------------------------
# GET ALL SENSOR READINGS
# --------------------------------

@router.get("/")
def get_readings(
    db: Session = Depends(get_db),
    farmer: Farmer = Depends(get_current_farmer)
):
    readings = db.query(SensorReading).join(
        Sensor,
        SensorReading.sensor_id == Sensor.id
    ).join(
        Field,
        Sensor.field_id == Field.id
    ).join(
        Farm,
        Field.farm_id == Farm.id
    ).options(
        joinedload(SensorReading.sensor)
        .joinedload(Sensor.field)
        .joinedload(Field.farm)
    ).filter(
        Farm.farmer_id == farmer.id
    ).order_by(
        SensorReading.recorded_at.desc()
    ).all()

    result = []

    for reading in readings:
        sensor = reading.sensor
        field = sensor.field
        farm = field.farm
        sensor_type = sensor.sensor_type

        # Support both current and legacy readings.
        value = (
            reading.reading_value
            if reading.reading_value is not None
            else reading.soil_moisture
        )

        unit = (
            reading.unit
            or SENSOR_RULES.get(sensor_type, {}).get("unit", "")
        )

        result.append({
            "id": reading.id,

            "sensor_id": sensor.sensor_id,
            "sensor_type": sensor_type,

            # Field and farm identification.
            "field_id": field.id,
            "field_name": field.name,
            "farm_id": farm.id,
            "farm_name": farm.name,

            "value": value,
            "unit": unit,

            # Retained for existing frontend compatibility.
            "soil_moisture": (
                value if sensor_type == "soil_moisture" else None
            ),

            "recorded_at": reading.recorded_at
        })

    return result
