"""Real data for the chatbot: Open-Meteo forecast, field lookup."""
import requests

FORECAST_URL = "https://api.open-meteo.com/v1/forecast"

WEATHER_CODES = {
    0: "clear sky", 1: "mostly clear", 2: "partly cloudy", 3: "overcast", 45: "fog", 48: "fog",
    51: "light drizzle", 53: "drizzle", 55: "heavy drizzle", 61: "light rain", 63: "rain",
    65: "heavy rain", 80: "rain showers", 81: "rain showers", 82: "heavy rain showers",
    95: "thunderstorm", 96: "thunderstorm with hail", 99: "thunderstorm with hail",
}


def forecast(lat: float, lon: float) -> dict:
    """Today and tomorrow from Open-Meteo, plus the rain expected in the next 24 hours."""
    r = requests.get(
        FORECAST_URL,
        params={
            "latitude": lat, "longitude": lon, "timezone": "auto", "forecast_days": 3,
            "daily": "weather_code,temperature_2m_max,temperature_2m_min,"
                     "precipitation_sum,precipitation_probability_max",
            "hourly": "temperature_2m,precipitation,precipitation_probability,weather_code",
            "forecast_hours": 72,
        },
        timeout=12,
    )
    r.raise_for_status()
    j = r.json()
    d = j["daily"]

    def day(i):
        code = d["weather_code"][i]
        return {
            "date": d["time"][i],
            "summary": WEATHER_CODES.get(code, "mixed weather"),
            "temp_max_c": d["temperature_2m_max"][i],
            "temp_min_c": d["temperature_2m_min"][i],
            "rain_mm": d["precipitation_sum"][i],
            "rain_chance_percent": d["precipitation_probability_max"][i],
        }

    h = j.get("hourly", {})
    next24 = sum(x or 0 for x in h.get("precipitation", [])[:24])
    return {"source": "Open-Meteo", "today": day(0), "tomorrow": day(1),
            "rain_next_24h_mm": round(next24, 1),
            "_dates": d["time"], "_hourly": h}


def at_hour(fc: dict, day_offset: int, hour: int) -> dict | None:
    """Forecast for one hour, e.g. tomorrow 21:00. None if it is outside the forecast."""
    dates, h = fc.get("_dates", []), fc.get("_hourly", {})
    if not (0 <= day_offset < len(dates)):
        return None
    stamp = f"{dates[day_offset]}T{hour:02d}:00"
    try:
        i = h["time"].index(stamp)
    except (KeyError, ValueError):
        return None
    return {
        "time": stamp.replace("T", " "),
        "summary": WEATHER_CODES.get(h["weather_code"][i], "mixed weather"),
        "temperature_c": h["temperature_2m"][i],
        "rain_mm": h["precipitation"][i],
        "rain_chance_percent": h["precipitation_probability"][i],
    }


def period(lat: float, lon: float, start_offset: int, num_days: int) -> dict:
    """Weather for a stretch of days from Open-Meteo, e.g. last 7 days, next 10 days, last month.

    start_offset: 0 = today, -7 = a week ago, 1 = tomorrow.
    Open-Meteo gives up to 92 past days and 16 days ahead. Anything beyond is not invented.
    """
    if start_offset > 15:
        return {"source": "Open-Meteo", "note": "Open-Meteo forecasts only reach 16 days ahead, so that date is too far away."}
    num_days = max(1, min(int(num_days), 31))
    start = max(-92, min(int(start_offset), 15))
    end = min(start + num_days - 1, 15)  # last day index, relative to today
    notes = []
    if start != start_offset or end != start_offset + num_days - 1:
        notes.append("Open-Meteo covers 92 days back and 16 days ahead, so the answer was limited to that range.")

    r = requests.get(
        FORECAST_URL,
        params={
            "latitude": lat, "longitude": lon, "timezone": "auto",
            "past_days": max(0, -start), "forecast_days": max(1, end + 1),
            "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_sum",
        },
        timeout=15,
    )
    r.raise_for_status()
    d = r.json()["daily"]
    first_today = max(0, -start)  # index of today in the returned arrays
    lo = first_today + start
    rows = []
    for i in range(lo, min(first_today + end + 1, len(d["time"]))):
        rows.append({"date": d["time"][i], "rain_mm": d["precipitation_sum"][i] or 0.0,
                     "temp_max_c": d["temperature_2m_max"][i], "temp_min_c": d["temperature_2m_min"][i],
                     "summary": WEATHER_CODES.get(d["weather_code"][i], "mixed weather")})
    if not rows:
        return {"source": "Open-Meteo", "note": "No data for that period."}

    rain = [x["rain_mm"] for x in rows]
    out = {
        "source": "Open-Meteo",
        "from": rows[0]["date"], "to": rows[-1]["date"], "days": len(rows),
        "total_rain_mm": round(sum(rain), 1),
        "rainy_days_over_1mm": sum(1 for v in rain if v >= 1),
        "avg_max_temp_c": round(sum(x["temp_max_c"] for x in rows) / len(rows), 1),
        "avg_min_temp_c": round(sum(x["temp_min_c"] for x in rows) / len(rows), 1),
        "hottest_day": max(rows, key=lambda x: x["temp_max_c"])["date"],
        "wettest_days": [{"date": x["date"], "rain_mm": x["rain_mm"]}
                         for x in sorted(rows, key=lambda x: -x["rain_mm"])[:3] if x["rain_mm"] > 0],
        "is_past": end < 0, "includes_forecast": end >= 0,
    }
    if len(rows) <= 7:
        out["daily"] = rows
    if notes:
        out["note"] = " ".join(notes)
    return out