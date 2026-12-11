
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from contextlib import asynccontextmanager
import asyncio

from app.database import SessionLocal
from app.services.soil_moisture_ingestion import ingest_all_fields
from app.database import Base, engine
from app import models
from app.routes import fields, readings, auth, weather, soil_moisture, predict, language, advice, chat, monitoring, model_info, alerts, reports, sarvam_api
from app import alert_models  # noqa: F401  (registers the alert tables)
from app import config
from app.services import alert_runner


# Create database tables if they do not already exist.
Base.metadata.create_all(bind=engine)

try:
    from app.db_migrate import ensure_alert_columns
    ensure_alert_columns(engine)
    from app.db_migrate import ensure_timescale
    print("TimescaleDB:", ensure_timescale(engine))
except Exception as e:
    print("alert column check failed:", e)


# Initialize FastAPI application.
app = FastAPI(
    title="KrishiDhara API",
    description="AI-Powered Smart Irrigation System API",
    version="1.0.0",
)


# -------------------------
# CORS CONFIGURATION
# -------------------------

app.add_middleware(
    CORSMiddleware,
    allow_origins=config.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["Content-Disposition"],   # lets the browser read the report file name
)


# -------------------------
# BASIC ROUTES
# -------------------------

@app.get("/")
def home():
    return {
        "message": "Welcome to KrishiDhara API"
    }


@app.get("/health")
def health():
    return {
        "status": "healthy"
    }


# -------------------------
# APPLICATION ROUTERS
# -------------------------

app.include_router(auth.router)
app.include_router(fields.router)
app.include_router(readings.router)
app.include_router(weather.router)
app.include_router(soil_moisture.router)
app.include_router(predict.router)
app.include_router(language.router)
app.include_router(advice.router)
app.include_router(chat.router)
app.include_router(monitoring.router)
app.include_router(model_info.router)
app.include_router(alerts.router)
app.include_router(reports.router)
app.include_router(sarvam_api.router)