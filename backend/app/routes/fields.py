
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models import (
    Farmer,
    Farm,
    Field,
    Sensor,
    GrowthStageHistory
)
from app.schemas import (
    FieldCreate,
    FieldInfo,
    FieldListItem,
    AdditionalFieldCreate,
    AdditionalSensorCreate,
    SensorInfo,
    FieldAreaUpdate,
    GrowthStageUpdate,
    GrowthStageHistoryInfo
)
from app.dependencies import get_current_farmer


router = APIRouter(prefix="/fields", tags=["Fields"])


# --------------------------------
# HELPER: VERIFY FIELD OWNERSHIP
# --------------------------------

def get_farmer_field(
    field_id: int,
    farmer_id: int,
    db: Session
):
    field = db.query(Field).join(
        Farm,
        Field.farm_id == Farm.id
    ).filter(
        Field.id == field_id,
        Farm.farmer_id == farmer_id
    ).first()

    if not field:
        raise HTTPException(
            status_code=404,
            detail="Field not found."
        )

    return field


# --------------------------------
# ORIGINAL FIELD REGISTRATION
# --------------------------------

@router.post("/register", response_model=FieldInfo)
def register_field(
    data: FieldCreate,
    db: Session = Depends(get_db),
    farmer: Farmer = Depends(get_current_farmer)
):
    try:
        farm = db.query(Farm).filter(
            Farm.farmer_id == farmer.id,
            Farm.name == data.farm_name
        ).first()

        if not farm:
            farm = Farm(
                name=data.farm_name,
                location=data.farm_location,
                farmer_id=farmer.id
            )
            db.add(farm)
            db.flush()
        else:
            farm.location = data.farm_location

        existing_sensor = db.query(Sensor).filter(
            Sensor.sensor_id == data.sensor_id
        ).first()

        if existing_sensor:
            raise HTTPException(
                status_code=409,
                detail="This Sensor ID is already registered."
            )

        field = Field(
            name=data.field_name,
            location=data.field_location,
            latitude=data.latitude,
            longitude=data.longitude,
            area=data.field_area,
            crop_type=data.crop_type,
            growth_stage=data.growth_stage,
            soil_type=data.soil_type,
            farm_id=farm.id
        )

        db.add(field)
        db.flush()

        sensor = Sensor(
            sensor_id=data.sensor_id,
            sensor_type=data.sensor_type,
            field_id=field.id
        )

        db.add(sensor)
        db.commit()

        return db.query(Field).options(
            joinedload(Field.sensors)
        ).filter(
            Field.id == field.id
        ).first()

    except Exception:
        db.rollback()
        raise


# --------------------------------
# ADD ANOTHER FIELD TO EXISTING FARM
# --------------------------------

@router.post("/{farm_id}/add", response_model=FieldInfo)
def add_field(
    farm_id: int,
    data: AdditionalFieldCreate,
    db: Session = Depends(get_db),
    farmer: Farmer = Depends(get_current_farmer)
):
    farm = db.query(Farm).filter(
        Farm.id == farm_id,
        Farm.farmer_id == farmer.id
    ).first()

    if not farm:
        raise HTTPException(
            status_code=404,
            detail="Farm not found."
        )

    field = Field(
        name=data.field_name,
        location=data.field_location,
        latitude=data.latitude,
        longitude=data.longitude,
        area=data.field_area,
        crop_type=data.crop_type,
        growth_stage=data.growth_stage,
        soil_type=data.soil_type,
        farm_id=farm.id
    )

    db.add(field)
    db.commit()
    db.refresh(field)

    return db.query(Field).options(
        joinedload(Field.sensors)
    ).filter(
        Field.id == field.id
    ).first()


# --------------------------------
# ADD ANOTHER SENSOR TO EXISTING FIELD
# --------------------------------

@router.post("/{field_id}/sensors", response_model=SensorInfo)
def add_sensor(
    field_id: int,
    data: AdditionalSensorCreate,
    db: Session = Depends(get_db),
    farmer: Farmer = Depends(get_current_farmer)
):
    field = get_farmer_field(field_id, farmer.id, db)

    existing_sensor = db.query(Sensor).filter(
        Sensor.sensor_id == data.sensor_id
    ).first()

    if existing_sensor:
        raise HTTPException(
            status_code=409,
            detail="This Sensor ID is already registered."
        )

    sensor = Sensor(
        sensor_id=data.sensor_id,
        sensor_type=data.sensor_type,
        field_id=field.id
    )

    db.add(sensor)
    db.commit()
    db.refresh(sensor)

    return sensor


# --------------------------------
# EDIT FIELD AREA
# --------------------------------

@router.patch("/{field_id}/area", response_model=FieldInfo)
def update_field_area(
    field_id: int,
    data: FieldAreaUpdate,
    db: Session = Depends(get_db),
    farmer: Farmer = Depends(get_current_farmer)
):
    field = get_farmer_field(field_id, farmer.id, db)

    field.area = data.area

    db.commit()
    db.refresh(field)

    return db.query(Field).options(
        joinedload(Field.sensors)
    ).filter(
        Field.id == field.id
    ).first()


# --------------------------------
# UPDATE FIELD GROWTH STAGE
# --------------------------------

@router.patch(
    "/{field_id}/growth-stage",
    response_model=FieldInfo
)
def update_growth_stage(
    field_id: int,
    data: GrowthStageUpdate,
    db: Session = Depends(get_db),
    farmer: Farmer = Depends(get_current_farmer)
):
    field = get_farmer_field(field_id, farmer.id, db)

    previous_stage = field.growth_stage
    new_stage = data.growth_stage

    if previous_stage == new_stage:
        raise HTTPException(
            status_code=400,
            detail="This field is already at the selected growth stage."
        )

    try:
        history = GrowthStageHistory(
            field_id=field.id,
            previous_stage=previous_stage,
            new_stage=new_stage
        )

        field.growth_stage = new_stage

        db.add(history)
        db.commit()
        db.refresh(field)

        return db.query(Field).options(
            joinedload(Field.sensors)
        ).filter(
            Field.id == field.id
        ).first()

    except Exception:
        db.rollback()
        raise


# --------------------------------
# GET GROWTH-STAGE HISTORY
# --------------------------------

@router.get(
    "/{field_id}/growth-stage/history",
    response_model=list[GrowthStageHistoryInfo]
)
def get_growth_stage_history(
    field_id: int,
    db: Session = Depends(get_db),
    farmer: Farmer = Depends(get_current_farmer)
):
    get_farmer_field(field_id, farmer.id, db)

    return db.query(GrowthStageHistory).filter(
        GrowthStageHistory.field_id == field_id
    ).order_by(
        GrowthStageHistory.changed_at.desc()
    ).all()


# --------------------------------
# GET ALL FIELDS BELONGING TO FARMER
# --------------------------------

@router.get("/", response_model=list[FieldListItem])
def get_fields(
    db: Session = Depends(get_db),
    farmer: Farmer = Depends(get_current_farmer)
):
    fields = db.query(Field).join(
        Farm,
        Field.farm_id == Farm.id
    ).options(
        joinedload(Field.farm).joinedload(Farm.farmer),
        joinedload(Field.sensors)
    ).filter(
        Farm.farmer_id == farmer.id
    ).order_by(
        Field.id.desc()
    ).all()

    return [
        {
            "id": field.id,
            "farm_id": field.farm_id,
            "name": field.name,
            "farm_name": field.farm.name,
            "farmer_name": field.farm.farmer.name,
            "farm_location": field.farm.location,
            "location": field.location,

            # NEW: Field coordinates
            "latitude": field.latitude,
            "longitude": field.longitude,

            "area": field.area,
            "crop_type": field.crop_type,
            "growth_stage": field.growth_stage,
            "soil_type": field.soil_type,
            "sensors": field.sensors
        }
        for field in fields
    ]
