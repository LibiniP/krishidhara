"""Real data for the Interactive Monitoring charts.

Air temperature, humidity and rainfall come from Open-Meteo for the field's location.
Soil moisture comes from the farmer's own sensor readings when there are enough of them,
otherwise from the Open-Meteo modelled values saved in PostgreSQL, otherwise straight from Open-Meteo.
"""
from datetime import datetime, timedelta, timezone

import requests

from app.models import ModelledSoilMoistureReading, Sensor, SensorReading

FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
PERIODS = {"24h": 1, "7d": 7, "30d": 30}


def fetch_history(lat: float, lon: float, days: int) -> dict:
    r = requests.get(
        FORECAST_URL,
        params={
            "latitude": lat, "longitude": lon, "timezone": "auto",
            "past_days": days, "forecast_days": 1,
            "hourly": "temperature_2m,relative_humidity_2m,precipitation,soil_moisture_9_to_27cm",
        },
        timeout=15,
    )
    r.raise_for_status()
    j = r.json()
    h = j["hourly"]
    return {"offset": j.get("utc_offset_seconds", 0),
            "rows": [{"t": datetime.fromisoformat(t),
                      "temperature": h["temperature_2m"][i],
                      "humidity": h["relative_humidity_2m"][i],
                      "rainfall": h["precipitation"][i],
                      "moisture": (h["soil_moisture_9_to_27cm"][i] * 100
                                   if h["soil_moisture_9_to_27cm"][i] is not None else None)}
                     for i, t in enumerate(h["time"])]}


def make_bins(period: str, now_local: datetime):
    """Returns (kind, [bin start, ...]) in the field's local time."""
    if period == "24h":
        first = now_local.replace(minute=0, second=0, microsecond=0) - timedelta(hours=23)
        return "3h", [first + timedelta(hours=3 * i) for i in range(8)]
    n = PERIODS[period]
    today = now_local.replace(hour=0, minute=0, second=0, microsecond=0)
    return "day", [today - timedelta(days=n - 1 - i) for i in range(n)]


def _bin_index(t: datetime, kind: str, bins: list[datetime]) -> int | None:
    step = timedelta(hours=3) if kind == "3h" else timedelta(days=1)
    if t < bins[0] or t >= bins[-1] + step:
        return None
    return int((t - bins[0]) / step)


def bucket(points: list[tuple[datetime, float | None]], kind: str, bins: list[datetime], how: str):
    groups: list[list[float]] = [[] for _ in bins]
    for t, v in points:
        if v is None:
            continue
        i = _bin_index(t, kind, bins)
        if i is not None:
            groups[i].append(float(v))
    out = []
    for g in groups:
        if not g:
            out.append(None)
        else:
            out.append(round(sum(g) if how == "sum" else sum(g) / len(g), 1))
    return out


def _local(dt: datetime, offset: int) -> datetime:
    if dt.tzinfo is not None:
        dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt + timedelta(seconds=offset)


def build(db, field, lat, lon, period: str) -> dict:
    days = PERIODS[period]
    weather = None
    try:
        if lat is not None and lon is not None:
            weather = fetch_history(lat, lon, days)
    except Exception:
        weather = None

    offset = weather["offset"] if weather else 19800  # India (UTC+5:30) if the weather call failed
    now_local = datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(seconds=offset)
    kind, bins = make_bins(period, now_local)
    start_local = bins[0]
    start_utc = start_local - timedelta(seconds=offset)

    def past(rows):  # only hours that have already happened
        return [r for r in rows if r["t"] <= now_local]

    series: dict = {}
    rows = past(weather["rows"]) if weather else []
    for key, how, unit in (("temperature", "mean", "°C"), ("humidity", "mean", "%"), ("rainfall", "sum", "mm")):
        vals = bucket([(r["t"], r[key]) for r in rows], kind, bins, how) if weather else [None] * len(bins)
        series[key] = {"values": vals, "unit": unit, "source": "Open-Meteo" if weather else None}

    # Soil moisture: farmer's sensor -> modelled values in the database -> Open-Meteo
    sensor_rows = (db.query(SensorReading).join(Sensor, SensorReading.sensor_id == Sensor.id)
                   .filter(Sensor.field_id == field.id, Sensor.sensor_type == "soil_moisture",
                           SensorReading.recorded_at >= start_utc - timedelta(days=1)).all())
    sensor_pts = [(_local(r.recorded_at, offset),
                   r.reading_value if r.reading_value is not None else r.soil_moisture) for r in sensor_rows]
    sensor_vals = bucket(sensor_pts, kind, bins, "mean")

    modelled_rows = (db.query(ModelledSoilMoistureReading)
                     .filter(ModelledSoilMoistureReading.field_id == field.id,
                             ModelledSoilMoistureReading.depth_range == "9-27 cm",
                             ModelledSoilMoistureReading.forecast_for >= start_utc - timedelta(days=1)).all())
    modelled_pts = [(_local(r.forecast_for, offset), r.reading_value * 100) for r in modelled_rows
                    if _local(r.forecast_for, offset) <= now_local]
    modelled_vals = bucket(modelled_pts, kind, bins, "mean")
    live_vals = bucket([(r["t"], r["moisture"]) for r in rows], kind, bins, "mean") if weather else [None] * len(bins)

    def count(v):
        return sum(1 for x in v if x is not None)

    if count(sensor_vals) >= 2:
        m = {"values": sensor_vals, "source": "Your sensor"}
    elif count(modelled_vals) >= 2:
        m = {"values": modelled_vals, "source": "Open-Meteo (saved)"}
    elif count(live_vals) >= 1:
        m = {"values": live_vals, "source": "Open-Meteo"}
    else:
        m = {"values": [None] * len(bins), "source": None}
    series["soil_moisture"] = {**m, "unit": "%"}

    return {"field_id": field.id, "field_name": field.name, "period": period, "bucket": kind,
            "labels": [b.isoformat(timespec="minutes") for b in bins],
            "series": series, "weather_available": weather is not None}