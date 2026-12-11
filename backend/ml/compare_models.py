"""Draws the model comparison as a bar graph and saves it as an image.

Run it on its own:   python ml\\compare_models.py
It is also called at the end of train_model.py, so the picture is always up to date.
Output: reports/model_comparison.png (next to the data folder).
"""
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
ROOT = next((p for p in (HERE, HERE.parent) if (p / "data").exists()), HERE)

METRICS = [("accuracy", "Accuracy", "#25603a"), ("f1", "F1 score", "#c9951f"), ("roc_auc", "ROC-AUC", "#2f66a8")]


def find_json() -> Path:
    for p in (ROOT / "models/model_comparison.json", HERE.parent / "app/ml_models/model_comparison.json"):
        if p.exists():
            return p
    raise SystemExit("model_comparison.json not found. Run python ml\\train_model.py first.")


def make_chart(data: dict, out: Path) -> Path:
    models = data["models"]
    n = len(models)
    width = 0.24
    fig, ax = plt.subplots(figsize=(10, 6), dpi=150)
    low, high = 0.85, 1.0

    for k, (key, label, color) in enumerate(METRICS):
        xs = [i + (k - 1) * width for i in range(n)]
        vals = [m[key] for m in models]
        bars = ax.bar(xs, vals, width=width * 0.92, color=color, label=label, zorder=3)
        for b, v in zip(bars, vals):
            ax.text(b.get_x() + b.get_width() / 2, v + 0.002, f"{v * 100:.1f}", ha="center", va="bottom",
                    fontsize=9, color="#222")

    ax.set_ylim(low, high + 0.012)
    ax.set_yticks([0.85, 0.90, 0.95, 1.0])
    ax.set_yticklabels(["85%", "90%", "95%", "100%"])
    ax.set_xticks(range(n))
    ax.set_xticklabels([m["name"].replace(" (", "\n(") + ("\n(selected)" if m.get("selected") else "")
                        for m in models], fontsize=11)
    for tick, m in zip(ax.get_xticklabels(), models):
        if m.get("selected"):
            tick.set_fontweight("bold")
            tick.set_color("#25603a")
    ax.grid(axis="y", color="#e3e8e2", zorder=0)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.legend(frameon=False, ncol=3, loc="upper center", bbox_to_anchor=(0.5, 1.0), fontsize=10)
    ax.set_ylabel("Score (higher is better)")
    ax.set_title("Irrigation model comparison: irrigate or wait", fontsize=14, fontweight="bold", loc="left", pad=28)

    a = data["amount_model"]
    foot = (f"Same data for every model: trained on {data['train_rows']:,} records, tested on {data['test_rows']:,} newer records "
            f"({data['split']}).\nThe y-axis starts at 85% so small differences are visible.  "
            f"Water amount model: average error {a['mae_mm']:.2f} mm per irrigation.")
    fig.text(0.01, 0.01, foot, fontsize=8.5, color="#555", ha="left", va="bottom")
    fig.tight_layout(rect=(0, 0.07, 1, 1))
    out.parent.mkdir(exist_ok=True)
    fig.savefig(out)
    plt.close(fig)
    return out


if __name__ == "__main__":
    src = Path(sys.argv[1]) if len(sys.argv) > 1 else find_json()
    print("Saved", make_chart(json.loads(src.read_text()), ROOT / "reports/model_comparison.png"))