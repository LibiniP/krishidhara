"""Build the combined, simulated irrigation dataset.

Real inputs (used as-is for the physical drivers):
  * open-meteo_Belagavi_Karnataka.csv  -> hourly weather, ET0, soil temp, soil moisture (2015-2025)
Real inputs (used for calibration / provenance):
  * sm_<State>_<year>.csv              -> district soil-moisture % ranges (sensor-range check)
  * CSISA irrigation trial             -> irrigation timing (1st irrigation ~day 22 after sowing)
  * irrigation_prediction_dataset_sample.csv -> column schema + categories (matches the app's sensors)
Simulated part: crop / growth stage / soil type per field and the irrigation decision, produced
from agronomic rules (crop x stage trigger as a fraction of field capacity, skipped if rain is
forecast), with 5% farmer-behaviour noise. LABELS ARE SIMULATED - say so in the report.
"""
import sys
from pathlib import Path
import numpy as np
import pandas as pd
from common import *

RNG = np.random.default_rng(42)


def load_weather(path):
    w = pd.read_csv(path, skiprows=3)
    w.columns = ["time", "air_temperature", "air_humidity", "rain", "precip", "wind_kmh",
                 "soil_temperature", "sm_0_7", "sm_7_28", "et0", "radiation"]
    w["time"] = pd.to_datetime(w["time"])
    w = w.set_index("time").sort_index()
    w["rain24_past"] = w["rain"].rolling(24, min_periods=1).sum()
    w["rain24_next"] = w["rain"][::-1].rolling(24, min_periods=1).sum()[::-1].shift(-1)
    w["tmax_next"] = w["air_temperature"][::-1].rolling(24, min_periods=1).max()[::-1].shift(-1)
    w["et0_past"] = w["et0"].rolling(24, min_periods=1).sum()
    return w.dropna()


def sensor_range_check(data_dir):
    """Real district soil-moisture files: confirm our simulated sensor range is realistic."""
    vals = []
    for f in Path(data_dir).glob("*sm_*.csv"):
        s = pd.read_csv(f)
        vals.append(s[s.columns[-1]].astype(float))
    return pd.concat(vals).describe(percentiles=[.05, .95]) if vals else None


def build(weather_csv, fields_per_crop=10, days_per_field=200, out="data/combined_irrigation_dataset.csv"):
    w = load_weather(weather_csv)
    snaps = w[w.index.hour.isin([6, 8, 14, 17])]
    rows = []
    for fid in range(1, fields_per_crop * len(CROPS) + 1):
        crop, soil = CROPS[(fid - 1) % len(CROPS)], RNG.choice(SOILS)   # every PWA crop gets equal coverage
        area = round(float(RNG.uniform(0.5, 5)), 2)
        for ts in RNG.choice(snaps.index.values, days_per_field, replace=False):
            r = snaps.loc[ts]
            stage = RNG.choice(STAGES, p=[.1, .15, .3, .2, .15, .1])
            # Sensor soil moisture (%): model VWC rescaled to the soil's capacity, plus sensor noise
            sm = np.clip(r.sm_7_28 / 0.35 * SENSOR_AT_FC + RNG.normal(0, 1.5), 3, 100)
            trigger = (CROP_TRIGGER[crop] + STAGE_ADJ[stage] + SOIL_ADJ[soil]) * SENSOR_AT_FC
            heavy_rain_coming = r.rain24_next >= 5
            hot_dry = r.et0_past > 5.5   # high demand tightens the trigger
            thr = trigger * (1.08 if hot_dry else 1.0)
            need = (sm < thr) and not heavy_rain_coming
            if RNG.random() < 0.05:      # farmer variability
                need = not need
            target = 0.95 * SENSOR_AT_FC
            amt = max(0.0, (target - sm) / 100 * ROOT_DEPTH_MM[stage] * 0.5 + r.et0_past) if need else 0.0
            rows.append(dict(field_id=fid, timestamp=pd.Timestamp(ts), crop_type=crop, growth_stage=stage,
                soil_type=soil, field_area_acres=area, soil_moisture=round(sm, 1),
                soil_temperature=r.soil_temperature, air_temperature=r.air_temperature,
                air_humidity=r.air_humidity, rainfall_mm=round(r.rain24_past, 1),
                forecast_rainfall_mm=round(r.rain24_next, 1), wind_speed=round(r.wind_kmh / 3.6, 1),
                forecast_temperature=r.tmax_next, et0_mm=round(r.et0_past, 2), hour=pd.Timestamp(ts).hour,
                irrigation_required=int(need), irrigation_amount_mm=round(min(amt, 60), 1)))
    df = pd.DataFrame(rows).sort_values("timestamp").reset_index(drop=True)
    df.insert(0, "record_id", range(1, len(df) + 1))
    Path(out).parent.mkdir(exist_ok=True)
    df.to_csv(out, index=False)
    return df


if __name__ == "__main__":
    d = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("data/raw")
    df = build(next(d.glob("*open-meteo*Belagavi*.csv")), out=str(Path(__file__).parent.parent / "data/combined_irrigation_dataset.csv"))
    print(df.shape, "irrigation_required rate:", round(df.irrigation_required.mean(), 3))
    print(sensor_range_check(d))
