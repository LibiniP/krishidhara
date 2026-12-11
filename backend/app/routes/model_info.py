"""Model comparison for the dashboard: which models were trained and how they scored.

Reads ml_models/model_comparison.json, written by ml/train_model.py every time the model is trained.
"""
import json
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException

from app.dependencies import get_current_farmer

router = APIRouter(prefix="/model", tags=["Model information"])

FILE = Path(__file__).resolve().parent.parent / "ml_models" / "model_comparison.json"


@router.get("/comparison")
def model_comparison(farmer=Depends(get_current_farmer)):
    if not FILE.exists():
        raise HTTPException(404, "No model comparison file yet. Run ml/train_model.py and copy "
                                 "models/model_comparison.json to app/ml_models/.")
    return json.loads(FILE.read_text())