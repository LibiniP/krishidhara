"""Live ET0 and soil temperature from Open-Meteo (free, no API key)."""
from datetime import datetime, timezone
import requests

URL = "https://api.open-meteo.com/v1/forecast"


def get_live_conditions(latitude: float, longitude: float):
    """Return {'et0_mm': past-24h ET0, 'soil_temperature': current 0-7 cm temp} or None on any failure."""
    try:
        r = requests.get(URL, params={
            "latitude": latitude, "longitude": longitude,
            "hourly": "et0_fao_evapotranspiration,soil_temperature_0_to_7cm",
            "past_days": 1, "forecast_days": 1, "timezone": "UTC"}, timeout=8)
        r.raise_for_status()
        h = r.json()["hourly"]
        now = datetime.now(timezone.utc).replace(tzinfo=None, minute=0, second=0, microsecond=0)
        times = [datetime.fromisoformat(t) for t in h["time"]]
        idx = max(i for i, t in enumerate(times) if t <= now)
        window = [v for v in h["et0_fao_evapotranspiration"][max(0, idx - 23): idx + 1] if v is not None]
        soil_t = h["soil_temperature_0_to_7cm"][idx]
        if not window:
            return None
        return {"et0_mm": round(sum(window), 2),
                "soil_temperature": float(soil_t) if soil_t is not None else None}
    except Exception:
        return None
