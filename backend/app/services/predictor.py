"""Loads the trained irrigation model and turns a field's situation into advice."""
from pathlib import Path
import joblib, pandas as pd
from app.services.irrigation_common import FEATURES

_MODEL = None
MODEL_PATH = Path(__file__).resolve().parent.parent / "ml_models" / "irrigation_model.joblib"


def _model():
    global _MODEL
    if _MODEL is None:
        _MODEL = joblib.load(MODEL_PATH)
    return _MODEL


# "Typical" conditions used to explain a decision. For each input we ask:
# how would the model's answer change if this one input were typical instead of what it is now?
EXPLAIN_REFERENCE = {
    "soil_moisture": 40.0,
    "forecast_rainfall_mm": 0.0,
    "rainfall_mm": 0.0,
    "et0_mm": 4.0,
    "air_temperature": 30.0,
    "air_humidity": 65.0,
}
EXPLAIN_KEY = {
    "soil_moisture": ("soil_moisture", "%"),
    "forecast_rainfall_mm": ("forecast_rain", "mm"),
    "rainfall_mm": ("recent_rain", "mm"),
    "et0_mm": ("et0", "mm"),
    "air_temperature": ("air_temp", "°C"),
    "air_humidity": ("humidity", "%"),
}


def explain(inputs: dict, prob: float, top: int = 4) -> list[dict]:
    """Which inputs pushed this decision, and in which direction?

    effect > 0  : this input pushed the model towards "irrigate"
    effect < 0  : this input pushed it towards "wait"
    The size is how many probability points the answer moves if the input were typical.
    """
    m = _model()
    rows, names = [], []
    for feature, reference in EXPLAIN_REFERENCE.items():
        if inputs.get(feature) is None or abs(float(inputs[feature]) - reference) < 1e-9:
            continue
        changed = dict(inputs)
        changed[feature] = reference
        rows.append(changed)
        names.append(feature)
    if not rows:
        return []
    probs = m["classifier"].predict_proba(pd.DataFrame(rows)[FEATURES])[:, 1]
    out = []
    for feature, p_ref in zip(names, probs):
        effect = prob - float(p_ref)
        if abs(effect) < 0.02:  # ignore inputs that barely matter
            continue
        key, unit = EXPLAIN_KEY[feature]
        out.append({
            "key": key,
            "value": round(float(inputs[feature]), 1),
            "unit": unit,
            "effect": round(effect, 3),
            "direction": "irrigate" if effect > 0 else "wait",
        })
    out.sort(key=lambda f: -abs(f["effect"]))
    return out[:top]


def predict_irrigation(inputs: dict) -> dict:
    m = _model()
    row = pd.DataFrame([inputs])[FEATURES]
    prob = float(m["classifier"].predict_proba(row)[0, 1])
    needed = prob >= 0.5
    amount = float(max(0.0, m["regressor"].predict(row)[0])) if needed else 0.0
    if not needed and inputs["forecast_rainfall_mm"] >= 5:
        why = f"Soil is adequate and {inputs['forecast_rainfall_mm']:.0f} mm rain is forecast."
    elif not needed:
        why = f"Soil moisture ({inputs['soil_moisture']:.0f}%) is above the level this {inputs['crop_type']} needs at {inputs['growth_stage']}."
    else:
        why = f"Soil moisture ({inputs['soil_moisture']:.0f}%) is low for {inputs['crop_type']} at {inputs['growth_stage']} and no heavy rain is forecast."
    return {"irrigation_required": needed, "confidence": round(prob if needed else 1 - prob, 3),
            "recommended_amount_mm": round(amount, 1), "recommended_litres_per_acre": round(amount * 4046.86),
            "reason": why, "factors": explain(inputs, prob)}