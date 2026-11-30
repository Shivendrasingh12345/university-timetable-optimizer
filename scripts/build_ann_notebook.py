"""
Builds notebooks/04_ann_model_evaluation.ipynb for Step 3 ANN evaluation.
"""

from pathlib import Path
import nbformat as nbf

ROOT = Path(__file__).resolve().parent.parent
NB_PATH = ROOT / "notebooks" / "04_ann_model_evaluation.ipynb"
NB_PATH.parent.mkdir(parents=True, exist_ok=True)

nb = nbf.v4.new_notebook()
cells = []

def md(text: str):
    cells.append(nbf.v4.new_markdown_cell(text.strip()))

def code(src: str):
    cells.append(nbf.v4.new_code_cell(src.strip()))

md("""
# 04. Step 3 — ANN Timetable Quality Predictor Evaluation

This notebook evaluates the pure-NumPy **Multi-Layer Perceptron (ANN)** trained to predict timetable fitness scores (`0–1000`) from 10 structural and constraint-derived schedule features.
""")

md("## 1. Load Trained ANN Model & Evaluation Metrics")
code("""
import sys
from pathlib import Path
import pandas as pd
from IPython.display import Image, display

ROOT = Path.cwd().parent if Path.cwd().name == "notebooks" else Path.cwd()
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.app.database.data_loader import DataLoader
from backend.app.services.ann_predictor import FEATURE_NAMES, TimetableANNPredictor, extract_schedule_features
from backend.app.services.baseline_scheduler import BaselineScheduler
from backend.app.services.genetic_algorithm import GeneticAlgorithmScheduler

model = TimetableANNPredictor.load(ROOT / "results" / "models" / "timetable_ann_model.npz")
metrics_df = pd.read_csv(ROOT / "results" / "ann_evaluation_metrics.csv")
display(metrics_df)
""")

md("## 2. Live Predictions vs. Actual Fitness (Greedy vs. GA)")
code("""
rows = []
for ds_name in ("small", "medium", "large"):
    ds = DataLoader(dataset_name=ds_name).load_dataset()
    base = BaselineScheduler(ds).schedule()
    ga = GeneticAlgorithmScheduler(ds, population_size=30, generations=60, mutation_rate=0.01, seed=42).schedule()

    for label, res in [("Greedy Baseline", base), ("Multi-Objective GA", ga)]:
        feats = extract_schedule_features(res.assignments, ds)
        pred = float(model.predict(feats)[0])
        actual = res.metrics.fitness_score
        rows.append({
            "Dataset": ds_name,
            "Scheduler": label,
            "Actual Fitness": actual,
            "ANN Predicted Fitness": round(pred, 2),
            "Abs Error": round(abs(actual - pred), 2),
        })

display(pd.DataFrame(rows))
""")

md("## 3. Training Loss & Predicted vs. Actual Scatter Plot")
code("""
display(Image(filename=str(ROOT / "results" / "charts" / "ann_training_and_predictions.png")))
""")

nb["cells"] = cells
with open(NB_PATH, "w", encoding="utf-8") as f:
    nbf.write(nb, f)
print(f"Wrote {NB_PATH}")
