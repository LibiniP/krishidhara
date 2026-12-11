"""Schedule optimizer: turns "irrigate 40 mm" into "irrigate at 6 AM for 45 minutes".

It looks at the next 48 hours of forecast (Open-Meteo) and scores every start time:
  - early morning is best, evening is second best
  - midday heat (evaporation) and strong wind (spray drift) are penalised
  - a window with rain, or rain right after it, is avoided because the water is wasted
  - sooner is slightly better than later, so a thirsty field is not left waiting
How long to run depends on the farmer's irrigation method (mm of water delivered per hour).
"""
import math
from datetime import datetime, timedelta

import requests

FORECAST_URL = "https://api.open-meteo.com/v1/forecast"

# Typical water delivered per hour. Drip is slow, a flood or pump system is fast.
METHODS = {"drip": 4.0, "sprinkler": 12.0, "flood": 40.0}
MAX_SESSION_MIN = 180   # long jobs are split into several sessions
MAX_SESSIONS = 4
MIN_GAP_HOURS = 3       # rest between two sessions so the soil can absorb the water


def fetch_hourly(lat: float, lon: float, hours: int = 48) -> dict:
    """Next `hours` hours from Open-Meteo, in the field's own local time."""
    r = requests.get(
        FORECAST_URL,
        params={
            "latitude": lat, "longitude": lon, "timezone": "auto", "forecast_hours": hours,
            "hourly": "temperature_2m,precipitation,precipitation_probability,wind_speed_10m",
        },
        timeout=12,
    )
    r.raise_for_status()
    j = r.json()
    h = j["hourly"]
    rows = []
    for i, stamp in enumerate(h["time"]):
        rows.append({
            "time": datetime.fromisoformat(stamp),
            "temp": h["temperature_2m"][i],
            "rain_mm": h["precipitation"][i] or 0.0,
            "rain_prob": h["precipitation_probability"][i] or 0,
            "wind": h["wind_speed_10m"][i] or 0.0,
        })
    now_local = datetime.utcnow() + timedelta(seconds=j.get("utc_offset_seconds", 0))
    return {"hours": rows, "now": now_local}


def _time_of_day_cost(hour: int) -> float:
    if 5 <= hour <= 8:
        return 0.0
    if hour in (4, 9):
        return 1.0
    if 17 <= hour <= 19:
        return 2.0
    if hour == 20:
        return 3.0
    if hour in (10, 11, 15, 16):
        return 5.0
    if 12 <= hour <= 14:
        return 9.0
    return 6.0  # night: not practical for the farmer


def _hour_cost(h: dict) -> float:
    c = _time_of_day_cost(h["time"].hour)
    t = h["temp"] if h["temp"] is not None else 28
    c += 6 if t > 35 else 3 if t > 32 else 1 if t > 30 else 0
    c += 4 if h["wind"] > 25 else 1 if h["wind"] > 15 else 0
    return c


def _is_rainy(h: dict) -> bool:
    return h["rain_prob"] >= 50 or h["rain_mm"] >= 0.5


def _window_cost(rows: list[dict], i: int, n: int, hours_from_now: float):
    """Cost of running for n whole hours starting at rows[i]. None if the window is not allowed."""
    window = rows[i:i + n]
    if len(window) < n:
        return None
    if any(_is_rainy(h) for h in window):
        return None  # watering in the rain wastes water
    cost = sum(_hour_cost(h) for h in window) / n
    after = rows[i + n:i + n + 3]
    if sum(h["rain_mm"] for h in after) >= 1.5 or any(h["rain_prob"] >= 60 for h in after):
        cost += 20  # rain right after the session would wash the water away
    return cost + 0.15 * hours_from_now


def _tags(window: list[dict]) -> list[str]:
    tags = []
    hr = window[0]["time"].hour
    if 4 <= hr <= 9:
        tags.append("early_morning")
    elif 16 <= hr <= 20:
        tags.append("evening")
    if max((h["temp"] or 0) for h in window) <= 30:
        tags.append("cool")
    if all(h["rain_prob"] < 30 and h["rain_mm"] < 0.2 for h in window):
        tags.append("dry")
    if max(h["wind"] for h in window) <= 15:
        tags.append("calm")
    return tags


def plan_schedule(amount_mm: float, forecast: dict | None, method: str = "sprinkler",
                  rate_mm_per_hour: float | None = None) -> dict:
    rate = rate_mm_per_hour or METHODS.get(method, METHODS["sprinkler"])
    total_min = max(10, int(round(amount_mm / rate * 60 / 5.0)) * 5)
    n_sessions = min(MAX_SESSIONS, max(1, math.ceil(total_min / MAX_SESSION_MIN)))
    per_min = max(10, int(round(total_min / n_sessions / 5.0)) * 5)
    per_mm = round(amount_mm / n_sessions, 1)
    out = {"irrigate": True, "method": method, "rate_mm_per_hour": rate,
           "total_minutes": per_min * n_sessions, "sessions": [], "notes": [], "forecast_used": forecast is not None}

    # No forecast: fall back to the simple rule "early morning".
    if forecast is None:
        now = datetime.utcnow() + timedelta(hours=5, minutes=30)
        start = now.replace(hour=6, minute=0, second=0, microsecond=0)
        if now.hour >= 8:
            start += timedelta(days=1)
        out["today"] = now.date().isoformat()
        out["notes"].append("no_forecast")
        for k in range(n_sessions):
            s = start + timedelta(hours=k * (math.ceil(per_min / 60) + MIN_GAP_HOURS))
            out["sessions"].append({"start": s.isoformat(timespec="minutes"),
                                    "end": (s + timedelta(minutes=per_min)).isoformat(timespec="minutes"),
                                    "duration_min": per_min, "amount_mm": per_mm, "tags": ["early_morning"]})
        return out

    rows, now = forecast["hours"], forecast["now"]
    out["today"] = now.date().isoformat()
    first_ok = (now.replace(minute=0, second=0, microsecond=0) + timedelta(hours=1))
    n_hours = max(1, math.ceil(per_min / 60))
    taken: list[tuple[int, int]] = []  # (first index, last index) of chosen sessions

    for _ in range(n_sessions):
        best = None
        for i, h in enumerate(rows):
            if h["time"] < first_ok:
                continue
            if any(not (i + n_hours + MIN_GAP_HOURS <= a or i >= b + 1 + MIN_GAP_HOURS) for a, b in taken):
                continue
            c = _window_cost(rows, i, n_hours, (h["time"] - now).total_seconds() / 3600)
            if c is not None and (best is None or c < best[0]):
                best = (c, i)
        if best is None:
            break
        i = best[1]
        taken.append((i, i + n_hours - 1))
        start = rows[i]["time"]
        out["sessions"].append({"start": start.isoformat(timespec="minutes"),
                                "end": (start + timedelta(minutes=per_min)).isoformat(timespec="minutes"),
                                "duration_min": per_min, "amount_mm": per_mm, "tags": _tags(rows[i:i + n_hours])})

    out["sessions"].sort(key=lambda s: s["start"])
    if not out["sessions"]:
        out["notes"].append("rain_all_window")   # rain in every possible window: check again later
    elif len(out["sessions"]) < n_sessions:
        out["notes"].append("partial")            # only some sessions fit in the next 48 hours
    out["total_minutes"] = per_min * len(out["sessions"])
    return out


def schedule_for(lat: float | None, lon: float | None, amount_mm: float,
                 method: str = "sprinkler") -> dict:
    forecast = None
    if lat is not None and lon is not None:
        try:
            forecast = fetch_hourly(lat, lon)
        except Exception:
            forecast = None
    return plan_schedule(amount_mm, forecast, method)