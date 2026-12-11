import requests

from datetime import datetime, timezone
from fastapi import HTTPException


BASE_URL = "https://api.open-meteo.com/v1/forecast"

SOIL_MOISTURE_FIELDS = {
    "soil_moisture_0_to_1cm": "0-1 cm",
    "soil_moisture_3_to_9cm": "3-9 cm",
    "soil_moisture_9_to_27cm": "9-27 cm",
    "soil_moisture_27_to_81cm": "27-81 cm",
}


def fetch_soil_moisture(latitude: float, longitude: float):
    """
    Fetch modelled soil-moisture estimates from Open-Meteo.
    Values are volumetric water content in m³/m³.
    """

    params = {
        "latitude": latitude,
        "longitude": longitude,
        "hourly": ",".join(SOIL_MOISTURE_FIELDS.keys()),
        "timezone": "UTC",
        "forecast_days": 7
    }

    try:
        response = requests.get(
            BASE_URL,
            params=params,
            timeout=30
        )

        response.raise_for_status()
        data = response.json()

    except requests.RequestException as error:
        raise HTTPException(
            status_code=502,
            detail=f"Open-Meteo request failed: {str(error)}"
        )

    hourly = data.get("hourly")

    if not hourly or "time" not in hourly:
        raise HTTPException(
            status_code=502,
            detail="Invalid response received from Open-Meteo."
        )

    timestamps = hourly["time"]

    results = []

    for index, timestamp in enumerate(timestamps):

        for api_field, depth_range in SOIL_MOISTURE_FIELDS.items():

            values = hourly.get(api_field)

            if not values or index >= len(values):
                continue

            value = values[index]

            if value is None:
                continue

            try:
                value = float(value)
            except (ValueError, TypeError):
                continue

            # Volumetric water content is expected between 0 and 1.
            if not 0 <= value <= 1:
                continue

            # Open-Meteo timestamps are UTC because timezone=UTC.
            forecast_for = datetime.fromisoformat(
                timestamp
            ).replace(tzinfo=timezone.utc)

            results.append({
                "depth_range": depth_range,
                "reading_value": value,
                "unit": "m³/m³",
                "forecast_for": forecast_for,
                "data_kind": "forecast"
            })

    return results