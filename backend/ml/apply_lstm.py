"""Adds the LSTM to your train_model.py (3 small edits). Safe to run twice; keeps a copy as train_model.py.before_lstm.

Run from the folder that holds train_model.py:    python apply_lstm.py
If a line it expects is not found it changes nothing and tells you which one."""
import shutil
import sys
from pathlib import Path

path = Path("train_model.py")
s = path.read_text(encoding="utf-8")
if "lstm_model" in s:
    print("train_model.py already has the LSTM - nothing to do.")
    sys.exit(0)

A = "# ----------------------------------------------------------------------------\n# Model comparison file"
B = '(ROOT / "models").mkdir(exist_ok=True)\n(ROOT / "models/model_comparison.json").write_text'
C = '    print(f"\\nOpen the MLflow dashboard with:'

for name, marker in (("comparison section", A), ("comparison file write", B), ("MLflow dashboard hint", C)):
    if s.count(marker) != 1:
        print(f"Not changed. I could not find the {name} line exactly once:\n{marker[:80]}")
        sys.exit(1)

lstm_block = '''# ----------------------------------------------------------------------------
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


'''
s = s.replace(A, lstm_block + A)
s = s.replace(B, '''if lstm:
    comparison["models"].append({"key": "lstm", "name": "LSTM (last 5 readings)", **lstm["scores"], "selected": False})
''' + B)
s = s.replace(C, '''    if lstm:
        track("lstm_classifier", lstm["params"], lstm["scores"], files=[LSTM_FILE])

''' + C)
shutil.copy(path, "train_model.py.before_lstm")
path.write_text(s, encoding="utf-8")
print("Done. Now run:  python train_model.py")
