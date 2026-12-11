from datetime import datetime
from typing import Literal

# The eight crop categories the irrigation model was trained on (2,000 records each).
_CROPS = ["Cotton", "Fruits", "Sugarcane", "Wheat", "Rice", "Other", "Maize", "Vegetables"]


def _crop_any_case(value):
    """'rice', 'RICE' and ' Rice ' are all accepted and stored as 'Rice'."""
    if isinstance(value, str):
        for crop in _CROPS:
            if crop.lower() == value.strip().lower():
                return crop
    return value

from typing import Annotated
from pydantic import BeforeValidator
from pydantic import (
    BaseModel,
    Field,
    ConfigDict,
    EmailStr,
    model_validator
)


SensorType = Literal[
    "soil_moisture",
    "air_temperature",
    "air_humidity",
    "soil_temperature",
    "rainfall",
    "soil_ph"
]


GrowthStage = Literal[
    "Germination",
    "Seedling",
    "Vegetative",
    "Flowering",
    "Fruiting",
    "Maturity"
]


# -------------------------
# FARMER AUTHENTICATION
# -------------------------

CropType = Annotated[Literal[*_CROPS], BeforeValidator(_crop_any_case)]

class FarmerRegister(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    phone: str = Field(min_length=7, max_length=20)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class FarmerLogin(BaseModel):
    email: EmailStr
    password: str


class FarmerInfo(BaseModel):
    id: int
    name: str
    phone: str
    email: EmailStr

    model_config = ConfigDict(from_attributes=True)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str
    farmer: FarmerInfo


# -------------------------
# COORDINATE VALIDATION
# -------------------------

def validate_field_coordinates(latitude, longitude):
    if (latitude is None) != (longitude is None):
        raise ValueError(
            "Provide both latitude and longitude, or leave both empty."
        )

    return latitude, longitude


# -------------------------
# ORIGINAL FIELD REGISTRATION
# -------------------------

class FieldCreate(BaseModel):
    farm_name: str = Field(min_length=1, max_length=100)
    farm_location: str = Field(min_length=1, max_length=200)

    field_name: str = Field(min_length=1, max_length=100)
    field_location: str = Field(min_length=1, max_length=200)
    field_area: float = Field(gt=0)

    # Optional coordinates for Open-Meteo integration.
    latitude: float | None = Field(
        default=None,
        ge=-90,
        le=90
    )

    longitude: float | None = Field(
        default=None,
        ge=-180,
        le=180
    )

    crop_type: CropType
    growth_stage: GrowthStage
    soil_type: str

    sensor_id: str = Field(min_length=1, max_length=100)
    sensor_type: SensorType = "soil_moisture"

    @model_validator(mode="after")
    def validate_coordinates(self):
        validate_field_coordinates(
            self.latitude,
            self.longitude
        )
        return self


# -------------------------
# ADDITIONAL FIELD
# -------------------------

class AdditionalFieldCreate(BaseModel):
    field_name: str = Field(min_length=1, max_length=100)
    field_location: str = Field(min_length=1, max_length=200)
    field_area: float = Field(gt=0)

    latitude: float | None = Field(
        default=None,
        ge=-90,
        le=90
    )

    longitude: float | None = Field(
        default=None,
        ge=-180,
        le=180
    )

    crop_type: CropType
    growth_stage: GrowthStage
    soil_type: str

    @model_validator(mode="after")
    def validate_coordinates(self):
        validate_field_coordinates(
            self.latitude,
            self.longitude
        )
        return self


# -------------------------
# EDIT FIELD AREA
# -------------------------

class FieldAreaUpdate(BaseModel):
    area: float = Field(gt=0)


# -------------------------
# UPDATE GROWTH STAGE
# -------------------------

class GrowthStageUpdate(BaseModel):
    growth_stage: GrowthStage


class GrowthStageHistoryInfo(BaseModel):
    id: int
    field_id: int
    previous_stage: str
    new_stage: str
    changed_at: datetime

    model_config = ConfigDict(from_attributes=True)


# -------------------------
# SENSOR INFORMATION
# -------------------------

class AdditionalSensorCreate(BaseModel):
    sensor_id: str = Field(min_length=1, max_length=100)
    sensor_type: SensorType = "soil_moisture"


class SensorInfo(BaseModel):
    id: int
    sensor_id: str
    sensor_type: SensorType = "soil_moisture"

    model_config = ConfigDict(from_attributes=True)


# -------------------------
# FIELD INFORMATION
# -------------------------

class FieldInfo(BaseModel):
    id: int
    name: str
    location: str

    latitude: float | None = None
    longitude: float | None = None

    area: float
    crop_type: str
    growth_stage: str
    soil_type: str

    sensors: list[SensorInfo]

    model_config = ConfigDict(from_attributes=True)


class FieldListItem(BaseModel):
    id: int
    farm_id: int
    name: str

    farm_name: str
    farmer_name: str
    farm_location: str

    location: str
    latitude: float | None = None
    longitude: float | None = None

    area: float
    crop_type: str
    growth_stage: str
    soil_type: str

    sensors: list[SensorInfo]

    model_config = ConfigDict(from_attributes=True)


# -------------------------
# SENSOR READINGS
# -------------------------

class ReadingCreate(BaseModel):
    sensor_id: str
    value: float | None = None
    soil_moisture: float | None = None
    recorded_at: datetime

    @model_validator(mode="after")
    def validate_reading_value(self):
        if self.value is None and self.soil_moisture is None:
            raise ValueError(
                "Provide a reading value using 'value'."
            )

        if self.value is not None and self.soil_moisture is not None:
            raise ValueError(
                "Provide either 'value' or 'soil_moisture', not both."
            )

        return self

    @property
    def actual_value(self) -> float:
        if self.value is not None:
            return self.value

        return self.soil_moisture


class ReadingInfo(BaseModel):
    id: int
    sensor_id: str
    sensor_type: SensorType
    field_name: str
    farm_name: str
    value: float
    unit: str
    recorded_at: datetime