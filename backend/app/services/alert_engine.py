"""The alert engine: rule-based checks + an ML check, all driven by per-field thresholds.

`evaluate()` is a pure function (no database, no network) so it is easy to test.
It returns a list of Candidate alerts. Saving, cooldowns and delivery happen in alert_runner.py.

Rule-based:  drought_risk, over_watering, sensor_failure (stale / flat-line / jump / out-of-range)
ML-driven:   ml_water_stress - the trained irrigation model's probability that the field needs water
"""
from dataclasses import dataclass, field as dc_field
from datetime import datetime, timezone
from typing import Optional

from app.services.alert_texts import render

SEVERITY_ORDER = {"info": 0, "warning": 1, "critical": 2}


@dataclass
class Candidate:
    kind: str
    severity: str
    source: str                       # "rule" | "ml"
    value: Optional[float]
    threshold: Optional[float]
    texts: dict                       # {lang: {"title", "message"}}
    extra: dict = dc_field(default_factory=dict)


@dataclass
class Context:
    """Everything the engine needs to know about one field right now."""
    field_name: str
    has_sensors: bool = False
    moisture: Optional[float] = None            # latest soil-moisture %, from a sensor or (fallback) modelled data
    moisture_is_sensor: bool = False
    last_reading_at: Optional[datetime] = None  # newest reading of ANY sensor on the field
    recent_moisture: list = dc_field(default_factory=list)   # newest first, sensor values only
    rain_past_24h: Optional[float] = None
    rain_next_24h: Optional[float] = None
    ml_probability: Optional[float] = None      # P(irrigation needed) from the model
    ml_amount_mm: Optional[float] = None
    crop: str = ""
    stage: str = ""
    sensor_ids: list = dc_field(default_factory=list)   # names of the sensors on this field
    last_value: Optional[float] = None                   # value of the newest reading
    air_temperature: Optional[float] = None
    now: datetime = dc_field(default_factory=lambda: datetime.now(timezone.utc))


def _base(ctx: Context) -> dict:
    return {"field_name": ctx.field_name, "crop": ctx.crop, "stage": ctx.stage}


def _sensor_checks(ctx: Context, s) -> list:
    out = []
    if not ctx.has_sensors:
        return out
    # 1. stale: no reading at all for too long (also covers a sensor that was never heard from)
    if ctx.last_reading_at is None:
        hours = None
    else:
        last = ctx.last_reading_at if ctx.last_reading_at.tzinfo else ctx.last_reading_at.replace(tzinfo=timezone.utc)
        hours = (ctx.now - last).total_seconds() / 3600
    if hours is None or hours >= s.sensor_stale_hours:
        h = hours if hours is not None else s.sensor_stale_hours
        extra = {**_base(ctx), "reason_key": "stale" if hours is not None else "never", "hours": h,
                 "limit_hours": s.sensor_stale_hours, "last_reading_at": ctx.last_reading_at,
                 "last_value": ctx.last_value, "sensors": ctx.sensor_ids}
        out.append(Candidate("sensor_failure", "critical", "rule", h, s.sensor_stale_hours,
                             render("sensor_failure", ctx.field_name, extra), extra))
        return out  # nothing else is meaningful if the data is stale
    vals = ctx.recent_moisture
    # 2. impossible value
    if vals and (vals[0] < 0 or vals[0] > 100):
        extra = {**_base(ctx), "reason_key": "range", "value": vals[0], "sensors": ctx.sensor_ids, "last_reading_at": ctx.last_reading_at}
        out.append(Candidate("sensor_failure", "critical", "rule", vals[0], None,
                             render("sensor_failure", ctx.field_name, extra), extra))
        return out
    # 3. flat-line: 6 identical readings in a row (a real soil probe always wiggles a little)
    if len(vals) >= 6 and len(set(round(v, 2) for v in vals[:6])) == 1:
        extra = {**_base(ctx), "reason_key": "flatline", "value": vals[0], "sensors": ctx.sensor_ids, "last_reading_at": ctx.last_reading_at}
        out.append(Candidate("sensor_failure", "warning", "rule", vals[0], None,
                             render("sensor_failure", ctx.field_name, extra), extra))
        return out
    # 4. jump: more than 40 points between two consecutive readings
    if len(vals) >= 2 and abs(vals[0] - vals[1]) > 40:
        extra = {**_base(ctx), "reason_key": "jump", "value": vals[0], "prev": vals[1], "sensors": ctx.sensor_ids, "last_reading_at": ctx.last_reading_at}
        out.append(Candidate("sensor_failure", "warning", "rule", vals[0], None,
                             render("sensor_failure", ctx.field_name, extra), extra))
    return out


def evaluate(ctx: Context, s) -> list:
    """`s` is an AlertSettings row (or anything with the same attributes)."""
    cands = _sensor_checks(ctx, s)
    sensor_bad = any(c.kind == "sensor_failure" and c.severity == "critical" for c in cands)

    rain_next = ctx.rain_next_24h if ctx.rain_next_24h is not None else 0.0
    rain_past = ctx.rain_past_24h if ctx.rain_past_24h is not None else 0.0

    # A broken sensor's value must not trigger drought / over-watering alerts.
    if ctx.moisture is not None and not sensor_bad:
        m = ctx.moisture
        # ---- rule: drought risk ----
        if m < s.drought_moisture_pct and rain_next < s.drought_rain_mm:
            very_dry = m < s.drought_moisture_pct * 0.6
            facts = {**_base(ctx), "value": m, "threshold": s.drought_moisture_pct, "moisture": m,
                     "limit": s.drought_moisture_pct, "rain": rain_next, "rain_next": rain_next,
                     "rain_limit": s.drought_rain_mm, "from_sensor": ctx.moisture_is_sensor}
            cands.append(Candidate("drought_risk", "critical" if very_dry else "warning", "rule", m,
                                   s.drought_moisture_pct, render("drought_risk", ctx.field_name, facts), facts))
        # ---- rule: over-watering ----
        if m > s.overwater_moisture_pct:
            wet_weather = (rain_past + rain_next) >= s.overwater_rain_mm
            sev = "critical" if (wet_weather or m >= 95) else "warning"
            facts = {**_base(ctx), "value": m, "threshold": s.overwater_moisture_pct, "moisture": m,
                     "limit": s.overwater_moisture_pct, "rain_past": rain_past, "rain_next": rain_next,
                     "rain_total": rain_past + rain_next, "from_sensor": ctx.moisture_is_sensor}
            cands.append(Candidate("over_watering", sev, "rule", m, s.overwater_moisture_pct,
                                   render("over_watering", ctx.field_name, facts), facts))

    # ---- ML: water stress ----
    # Skipped when the sensor is broken (the model would be fed a wrong moisture value) and when rain is coming.
    if ctx.ml_probability is not None and not sensor_bad:
        if ctx.ml_probability >= s.ml_probability and rain_next < s.drought_rain_mm:
            sev = "critical" if ctx.ml_probability >= 0.95 else "warning"
            facts = {**_base(ctx), "pct": ctx.ml_probability * 100, "probability": ctx.ml_probability,
                     "prob_limit": s.ml_probability, "amount_mm": ctx.ml_amount_mm, "moisture": ctx.moisture,
                     "rain_next": rain_next, "rain_past": rain_past, "air_temperature": ctx.air_temperature}
            cands.append(Candidate("ml_water_stress", sev, "ml", ctx.ml_probability, s.ml_probability,
                                   render("ml_water_stress", ctx.field_name, facts), facts))
    return cands
