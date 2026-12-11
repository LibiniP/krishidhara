
from sqlalchemy import (
    Column,
    Integer,
    String,
    Float,
    DateTime,
    ForeignKey,
    UniqueConstraint,
    func
)
from sqlalchemy.orm import relationship

from app.database import Base


class Farmer(Base):
    __tablename__ = "farmers"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    phone = Column(String(20), nullable=False, unique=True)

    email = Column(String(255), unique=True, nullable=True)
    hashed_password = Column(String(255), nullable=True)

    farms = relationship(
        "Farm",
        back_populates="farmer",
        cascade="all, delete-orphan"
    )


class Farm(Base):
    __tablename__ = "farms"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    location = Column(String(200), nullable=False)

    farmer_id = Column(
        Integer,
        ForeignKey("farmers.id"),
        nullable=False
    )

    farmer = relationship("Farmer", back_populates="farms")

    fields = relationship(
        "Field",
        back_populates="farm",
        cascade="all, delete-orphan"
    )


class Field(Base):
    __tablename__ = "fields"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    location = Column(String(200), nullable=False)

    # Field coordinates for location-specific weather
    # and modelled soil-moisture estimates.
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)

    area = Column(Float, nullable=False)

    crop_type = Column(String(100), nullable=False)
    growth_stage = Column(String(100), nullable=False)
    soil_type = Column(String(100), nullable=False)

    farm_id = Column(
        Integer,
        ForeignKey("farms.id"),
        nullable=False
    )

    farm = relationship("Farm", back_populates="fields")

    sensors = relationship(
        "Sensor",
        back_populates="field",
        cascade="all, delete-orphan"
    )

    growth_stage_history = relationship(
        "GrowthStageHistory",
        back_populates="field",
        cascade="all, delete-orphan",
        order_by="GrowthStageHistory.changed_at.desc()"
    )


class GrowthStageHistory(Base):
    __tablename__ = "growth_stage_history"

    id = Column(Integer, primary_key=True, index=True)

    field_id = Column(
        Integer,
        ForeignKey("fields.id"),
        nullable=False,
        index=True
    )

    previous_stage = Column(String(100), nullable=False)
    new_stage = Column(String(100), nullable=False)

    changed_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now()
    )

    field = relationship(
        "Field",
        back_populates="growth_stage_history"
    )


class Sensor(Base):
    __tablename__ = "sensors"

    id = Column(Integer, primary_key=True, index=True)

    sensor_id = Column(
        String(100),
        unique=True,
        nullable=False,
        index=True
    )

    sensor_type = Column(
        String(50),
        nullable=False,
        default="soil_moisture",
        server_default="soil_moisture"
    )

    field_id = Column(
        Integer,
        ForeignKey("fields.id"),
        nullable=False
    )

    field = relationship("Field", back_populates="sensors")

    readings = relationship(
        "SensorReading",
        back_populates="sensor",
        cascade="all, delete-orphan"
    )


class SensorReading(Base):
    __tablename__ = "sensor_readings"

    id = Column(Integer, primary_key=True, index=True)

    sensor_id = Column(
        Integer,
        ForeignKey("sensors.id"),
        nullable=False
    )

    reading_value = Column(Float, nullable=True)
    unit = Column(String(20), nullable=True)

    # Legacy column retained for existing soil-moisture records.
    soil_moisture = Column(Float, nullable=True)

    recorded_at = Column(
        DateTime(timezone=True),
        nullable=False
    )

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now()
    )

    sensor = relationship("Sensor", back_populates="readings")


class ModelledSoilMoistureReading(Base):
    __tablename__ = "modelled_soil_moisture_readings"

    id = Column(Integer, primary_key=True, index=True)

    field_id = Column(
        Integer,
        ForeignKey("fields.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    source = Column(
        String(50),
        nullable=False,
        default="OPEN_METEO"
    )

    depth_range = Column(
        String(30),
        nullable=False
    )

    reading_value = Column(Float, nullable=False)

    unit = Column(
        String(20),
        nullable=False,
        default="m³/m³"
    )

    # The time the estimate applies to.
    forecast_for = Column(
        DateTime(timezone=True),
        nullable=False
    )

    # The time our application fetched and stored it.
    fetched_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now()
    )

    data_kind = Column(
        String(20),
        nullable=False,
        default="forecast"
    )

    field = relationship("Field")

    __table_args__ = (
        UniqueConstraint(
            "field_id",
            "source",
            "depth_range",
            "forecast_for",
            name="uq_modelled_soil_moisture"
        ),
    )
