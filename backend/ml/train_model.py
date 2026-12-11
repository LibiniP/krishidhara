"""Train irrigation models: classifier (irrigate or not) + regressor (how many mm)."""
import json
from pathlib import Path
import joblib, numpy as np, pandas as pd
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier, HistGradientBoostingClassifier, HistGradientBoostingRegressor
from sklearn.inspection import permutation_importance
from sklearn.metrics import (accuracy_score, f1_score, roc_auc_score, confusion_matrix,
                             mean_absolute_error, r2_score, ConfusionMatrixDisplay)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OrdinalEncoder
from sklearn.linear_model import LogisticRegression
from common import *

# The project folder is whichever one holds data/combined_irrigation_dataset.csv,
# whether this script sits next to the data folder or one level below it.
_HERE = Path(__file__).resolve().parent
ROOT = next((p for p in (_HERE, _HERE.parent) if (p / "data/combined_irrigation_dataset.csv").exists()), _HERE)
df = pd.read_csv(ROOT / "data/combined_irrigation_dataset.csv", parse_dates=["timestamp"])

# Time-based split: train on 2015-2022, test on 2023-2025 (unseen years, no leakage)
train, test = df[df.timestamp.dt.year <= 2022], df[df.timestamp.dt.year > 2022]
print(f"train={len(train)} test={len(test)}")

def prep():
    return ColumnTransformer([("c", OrdinalEncoder(handle_unknown="use_encoded_value", unknown_value=-1), CAT)],
                             remainder="passthrough")

cat_mask = [True] * len(CAT) + [False] * len(NUM)
clf = Pipeline([("p", prep()), ("m", HistGradientBoostingClassifier(
    max_iter=300, learning_rate=0.06, categorical_features=cat_mask, random_state=42))])
clf.fit(train[FEATURES], train.irrigation_required)

p = clf.predict_proba(test[FEATURES])[:, 1]; yhat = (p >= .5).astype(int)
# Compare with Random Forest (the idea doc asks for multiple models)
rf = Pipeline([('p', prep()), ('m', RandomForestClassifier(n_estimators=300, min_samples_leaf=2, n_jobs=-1, random_state=42))]).fit(train[FEATURES], train.irrigation_required)
rf_acc = accuracy_score(test.irrigation_required, rf.predict(test[FEATURES]))
# Baselines for context
base = Pipeline([("p", prep()), ("m", LogisticRegression(max_iter=2000))]).fit(
    train[FEATURES].assign(**{c: 0 for c in []}), train.irrigation_required)
pred_base = base.predict(test[FEATURES])

irr = train[train.irrigation_required == 1]
reg = Pipeline([("p", prep()), ("m", HistGradientBoostingRegressor(
    max_iter=300, learning_rate=0.06, categorical_features=cat_mask, random_state=42))])
reg.fit(irr[FEATURES], irr.irrigation_amount_mm)
tirr = test[test.irrigation_required == 1]

metrics = {
    "train_rows": len(train), "test_rows": len(test),
    "classifier": {"accuracy": accuracy_score(test.irrigation_required, yhat),
                   "f1": f1_score(test.irrigation_required, yhat),
                   "roc_auc": roc_auc_score(test.irrigation_required, p),
                   "random_forest_accuracy": rf_acc, "baseline_logreg_accuracy": accuracy_score(test.irrigation_required, pred_base),
                   "majority_class_accuracy": max(test.irrigation_required.mean(), 1 - test.irrigation_required.mean())},
    "amount_regressor": {"mae_mm": mean_absolute_error(tirr.irrigation_amount_mm, reg.predict(tirr[FEATURES])),
                         "r2": r2_score(tirr.irrigation_amount_mm, reg.predict(tirr[FEATURES]))},
}
metrics = json.loads(json.dumps(metrics, default=float))

# Sanity check on the user's provided sample file (20 rows)
samp = pd.read_csv(ROOT / "data/irrigation_prediction_dataset_sample.csv")
samp["hour"] = pd.to_datetime(samp.timestamp).dt.hour
samp["et0_mm"] = 3.5
samp["crop_type"] = samp.crop_type.replace({"Tomato": "Vegetables"})
samp["soil_type"] = samp.soil_type.replace({"Black": "Black Soil", "Red": "Red Soil", "Alluvial": "Other"})
samp["wind_speed"] = samp["wind_speed"]
metrics["provided_sample_accuracy"] = float(accuracy_score(samp.irrigation_required, clf.predict(samp[FEATURES])))
print(json.dumps(metrics, indent=2))

(ROOT / "models").mkdir(exist_ok=True); (ROOT / "reports").mkdir(exist_ok=True)
joblib.dump({"classifier": clf, "regressor": reg, "features": FEATURES}, ROOT / "models/irrigation_model.joblib")
(ROOT / "reports/metrics.json").write_text(json.dumps(metrics, indent=2))

# Charts
imp = permutation_importance(clf, test[FEATURES], test.irrigation_required, n_repeats=5, random_state=0, scoring="roc_auc")
o = np.argsort(imp.importances_mean)
fig, ax = plt.subplots(1, 2, figsize=(12, 4.5))
ax[0].barh(np.array(FEATURES)[o], imp.importances_mean[o], color="#2e7d32"); ax[0].set_title("Feature importance (drop in AUC)")
ConfusionMatrixDisplay(confusion_matrix(test.irrigation_required, yhat), display_labels=["No irrigation", "Irrigate"]).plot(ax=ax[1], colorbar=False, cmap="Greens")
ax[1].set_title("Test confusion matrix (2023-25)")
plt.tight_layout(); plt.savefig(ROOT / "reports/model_report.png", dpi=150)


# ----------------------------------------------------------------------------
# LSTM (sequence model). Optional: needs TensorFlow (pip install tensorflow). It is compared and tracked, not served.
# ----------------------------------------------------------------------------
lstm = None
try:
    from lstm_model import train_lstm
    lstm = train_lstm(df, FEATURES, CAT, NUM)
    (ROOT / "models").mkdir(exist_ok=True)
    LSTM_FILE = ROOT / "models/lstm_model.keras"
    lstm["model"].save(LSTM_FILE)
    print("LSTM scores:", {k: round(v, 4) for k, v in lstm["scores"].items()})
except Exception as _e:  # TensorFlow missing or training failed: the other models are unaffected
    print("LSTM skipped:", str(_e)[:120])


# ----------------------------------------------------------------------------
# Model comparison file: the dashboard's "Model comparison" card reads this.
# Copy it next to the model file used by the app (backend/app/ml_models/).
# ----------------------------------------------------------------------------
from datetime import datetime as _dt


def _cmp_scores(model):
    proba = model.predict_proba(test[FEATURES])[:, 1]
    pred = (proba >= .5).astype(int)
    y = test.irrigation_required
    return {"accuracy": float(accuracy_score(y, pred)), "f1": float(f1_score(y, pred)),
            "roc_auc": float(roc_auc_score(y, proba))}


comparison = {
    "trained_at": _dt.now().strftime("%Y-%m-%d %H:%M"),
    "train_rows": int(len(train)), "test_rows": int(len(test)),
    "split": "Train on 2015-2022, test on 2023-2025",
    "models": [
        {"key": "gradient_boosting", "name": "Gradient Boosting", **_cmp_scores(clf), "selected": True},
        {"key": "random_forest", "name": "Random Forest", **_cmp_scores(rf), "selected": False},
        {"key": "logistic_regression", "name": "Logistic Regression (baseline)", **_cmp_scores(base), "selected": False},
    ],
    "amount_model": {"name": "Gradient Boosting (water amount)", "mae_mm": float(metrics["amount_regressor"]["mae_mm"]),
                     "r2": float(metrics["amount_regressor"]["r2"])},
}
if lstm:
    comparison["models"].append({"key": "lstm", "name": "LSTM (last 5 readings)", **lstm["scores"], "selected": False})
(ROOT / "models").mkdir(exist_ok=True)
(ROOT / "models/model_comparison.json").write_text(json.dumps(comparison, indent=2))
print("\nSaved models/model_comparison.json")
try:
    from compare_models import make_chart
    print("Saved bar graph:", make_chart(comparison, ROOT / "reports/model_comparison.png"))
except Exception as _e:  # the chart is a nice-to-have; never stop training for it
    print("Could not draw the comparison graph:", _e)


# ----------------------------------------------------------------------------
# MLflow experiment tracking
# Every training run is recorded (settings, scores, files) so versions can be compared,
# for example after new seasonal data is added. If MLflow is not installed, training still works.
# View the runs with:  mlflow ui --backend-store-uri sqlite:///<path printed below>
# ----------------------------------------------------------------------------
try:
    import hashlib
    import mlflow
except ImportError:
    print("\nMLflow is not installed, so runs were not tracked. Install it with: pip install mlflow")
else:
    DB = ROOT / "mlflow.db"
    mlflow.set_tracking_uri(f"sqlite:///{DB.as_posix()}")
    EXPERIMENT = "irrigation-scheduling"
    if mlflow.get_experiment_by_name(EXPERIMENT) is None:
        mlflow.create_experiment(EXPERIMENT, artifact_location=(ROOT / "mlartifacts").as_uri())
    mlflow.set_experiment(EXPERIMENT)

    data_file = ROOT / "data/combined_irrigation_dataset.csv"
    data_version = hashlib.md5(data_file.read_bytes()).hexdigest()[:10]  # changes when the data changes
    common_params = {"dataset": data_file.name, "data_version": data_version, "train_rows": len(train),
                     "test_rows": len(test), "split": "train 2015-2022 / test 2023-2025",
                     "n_features": len(FEATURES)}

    def previous_best(run_name, metric):
        """Best earlier value of `metric` for this model, so progress is easy to see."""
        try:
            runs = mlflow.search_runs(experiment_names=[EXPERIMENT],
                                      filter_string=f"tags.mlflow.runName = '{run_name}'")
            col = f"metrics.{metric}"
            return float(runs[col].max()) if len(runs) and col in runs and runs[col].notna().any() else None
        except Exception:
            return None

    def scores(model):
        proba = model.predict_proba(test[FEATURES])[:, 1]
        pred = (proba >= .5).astype(int)
        y = test.irrigation_required
        return {"accuracy": accuracy_score(y, pred), "f1": f1_score(y, pred), "roc_auc": roc_auc_score(y, proba)}

    def track(run_name, params, metric_values, files=(), stage="candidate"):
        before = previous_best(run_name, next(iter(metric_values)))
        with mlflow.start_run(run_name=run_name):
            mlflow.set_tag("stage", stage)
            mlflow.log_params({**common_params, **params})
            mlflow.log_metrics({k: float(v) for k, v in metric_values.items()})
            for f in files:
                if Path(f).exists():
                    mlflow.log_artifact(str(f))
        first, now = next(iter(metric_values.items()))
        note = "first run" if before is None else f"previous best {before:.4f}"
        print(f"  MLflow: {run_name:<28} {first} = {now:.4f}  ({note})")

    print("\nTracking this training run in MLflow...")
    track("gradient_boosting_classifier",
          {"model": "HistGradientBoostingClassifier", "max_iter": 300, "learning_rate": 0.06},
          scores(clf),
          files=[ROOT / "models/irrigation_model.joblib", ROOT / "reports/metrics.json", ROOT / "reports/model_report.png"],
          stage="production")
    track("random_forest_classifier",
          {"model": "RandomForestClassifier", "n_estimators": 300, "min_samples_leaf": 2}, scores(rf))
    track("logistic_regression_baseline",
          {"model": "LogisticRegression", "max_iter": 2000}, scores(base))
    track("gradient_boosting_regressor",
          {"model": "HistGradientBoostingRegressor", "max_iter": 300, "learning_rate": 0.06, "target": "irrigation_amount_mm"},
          {"mae_mm": metrics["amount_regressor"]["mae_mm"], "r2": metrics["amount_regressor"]["r2"]})

    if lstm:
        track("lstm_classifier", lstm["params"], lstm["scores"], files=[LSTM_FILE])

    print(f"\nOpen the MLflow dashboard with:\n  mlflow ui --backend-store-uri sqlite:///{DB.as_posix()}\nthen go to http://127.0.0.1:5000")