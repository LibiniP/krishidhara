
import os
import json
from urllib.parse import urlencode
from urllib.request import urlopen
from urllib.error import HTTPError, URLError

from dotenv import load_dotenv
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Farm
from app.dependencies import get_current_farmer

load_dotenv()

router = APIRouter(
    prefix="/weather",
    tags=["Weather"]
)

API_KEY = os.getenv("WEATHER_API_KEY") or os.getenv("OPENWEATHER_API_KEY")

BASE_URL = "https://api.openweathermap.org"


def fetch_weather_data(endpoint: str, params: dict):
    """Make a request to the OpenWeatherMap API."""

    url = f"{BASE_URL}{endpoint}?{urlencode(params)}"

    try:
        with urlopen(url, timeout=15) as response:
            return json.loads(response.read().decode("utf-8"))

    except HTTPError as error:
        if error.code == 401:
            raise HTTPException(
                status_code=502,
                detail="OpenWeatherMap API key is invalid or not activated yet."
            )

        if error.code == 404:
            raise HTTPException(
                status_code=404,
                detail="Weather location could not be found."
            )

        raise HTTPException(
            status_code=502,
            detail=f"Weather provider returned error {error.code}."
        )

    except URLError:
        raise HTTPException(
            status_code=503,
            detail="Unable to connect to the weather service."
        )


@router.get("/{farm_id}")
def get_farm_weather(
    farm_id: int,
    db: Session = Depends(get_db),
    farmer=Depends(get_current_farmer)
):
    """Get current weather and five-day forecast for a farmer's farm."""

    if not API_KEY:
        raise HTTPException(
            status_code=500,
            detail="OPENWEATHER_API_KEY is missing from .env."
        )

    # Verify that this farm belongs to the logged-in farmer.
    farm = db.query(Farm).filter(
        Farm.id == farm_id,
        Farm.farmer_id == farmer.id
    ).first()

    if not farm:
        raise HTTPException(
            status_code=404,
            detail="Farm not found."
        )

    # Convert farm location into geographic coordinates.
    location_data = fetch_weather_data(
        "/geo/1.0/direct",
        {
            "q": farm.location,
            "limit": 1,
            "appid": API_KEY
        }
    )

    if not location_data:
        raise HTTPException(
            status_code=404,
            detail="Could not find coordinates for this farm location."
        )

    latitude = location_data[0]["lat"]
    longitude = location_data[0]["lon"]

    # Fetch current weather.
    current = fetch_weather_data(
        "/data/2.5/weather",
        {
            "lat": latitude,
            "lon": longitude,
            "appid": API_KEY,
            "units": "metric"
        }
    )

    # Fetch five-day forecast (three-hour intervals).
    forecast = fetch_weather_data(
        "/data/2.5/forecast",
        {
            "lat": latitude,
            "lon": longitude,
            "appid": API_KEY,
            "units": "metric"
        }
    )

    current_weather = {
        "temperature": current["main"]["temp"],
        "feels_like": current["main"]["feels_like"],
        "humidity": current["main"]["humidity"],
        "condition": current["weather"][0]["description"],
        "wind_speed": current["wind"]["speed"],
        "rainfall_mm": current.get("rain", {}).get("1h", 0)
    }

    forecast_list = []

    for item in forecast.get("list", []):
        forecast_list.append({
            "datetime": item["dt_txt"],
            "temperature": item["main"]["temp"],
            "humidity": item["main"]["humidity"],
            "condition": item["weather"][0]["description"],
            "rain_probability": round(item.get("pop", 0) * 100, 1),
            "rainfall_mm_3h": item.get("rain", {}).get("3h", 0)
        })

    return {
        "farm_id": farm.id,
        "farm_name": farm.name,
        "farm_location": farm.location,
        "coordinates": {
            "latitude": latitude,
            "longitude": longitude
        },
        "current_weather": current_weather,
        "forecast": forecast_list
    }
