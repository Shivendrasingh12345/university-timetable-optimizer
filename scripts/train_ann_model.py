"""
Step 3: Train & Evaluate the Timetable ANN Quality Predictor.

Generates a diverse dataset of schedules across Small, Medium, and Large
datasets (Greedy Baseline, GA with varying generations/seeds, and random
perturbed schedules), trains TimetableANNPredictor, evaluates MAE/RMSE/R^2,
and saves the model, metrics CSV, and training/prediction charts.
"""

import csv
import random
import sys
from pathlib import Path
from typing import List, Tuple

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from backend.app.database.data_loader import DataLoader
from backend.app.models.timetable_models import Assignment, TimetableDataset
from backend.app.services.ann_predictor import TimetableANNPredictor, extract_schedule_features
from backend.app.services.baseline_scheduler import BaselineScheduler
from backend.app.services.fitness import evaluate_detailed_fitness
from backend.app.services.genetic_algorithm import GeneticAlgorithmScheduler

RESULTS_DIR = ROOT / "results"
MODELS_DIR = RESULTS_DIR / "models"
CHARTS_DIR = RESULTS_DIR / "charts"


def _perturb_assignments(assignments: List[Assignment], dataset: TimetableDataset, rate: float, rng: random.Random) -> List[Assignment]:
    room_ids = list(dataset.rooms.keys())
    slot_ids = list(dataset.timeslots.keys())
    out = []
    for a in assignments:
        r_id = rng.choice(room_ids) if rng.random() < rate else a.room_id
        s_id = rng.choice(slot_ids) if rng.random() < rate else a.timeslot_id
        rm = dataset.rooms[r_id]
        ts = dataset.timeslots[s_id]
        out.append(Assignment(
            assignment_id=a.assignment_id,
            course_id=a.course_id,
            course_name=a.course_name,
            cohort_id=a.cohort_id,
            faculty_id=a.faculty_id,
            room_id=r_id,
            timeslot_id=s_id,
            day=ts.day,
            start_time=ts.start_time,
            end_time=ts.end_time,
            requires_lab=a.requires_lab,
            is_lab_room=rm.is_lab,
        ))
    return out


def build_training_samples() -> Tuple[np.ndarray, np.ndarray]:
    rng = random.Random(42)
    X_list = []
    y_list = []

    for ds_name in ("small", "medium", "large"):
        ds = DataLoader(dataset_name=ds_name).load_dataset()

        # 1. Greedy baseline + perturbations
        base_res = BaselineScheduler(ds).schedule(sort_strategy="degree")
        X_list.append(extract_schedule_features(base_res.assignments, ds))
        y_list.append(base_res.metrics.fitness_score)

        for rate in (0.05, 0.10, 0.20, 0.35, 0.50):
            for _ in range(3):
                pert = _perturb_assignments(base_res.assignments, ds, rate, rng)
                fit = evaluate_detailed_fitness(pert, ds).fitness_score
                X_list.append(extract_schedule_features(pert, ds))
                y_list.append(fit)

        # 2. GA runs with different seeds & generation budgets
        for seed in (42, 100, 123, 2026, 2027):
            for gens in (10, 30, 80):
                ga_res = GeneticAlgorithmScheduler(
                    dataset=ds,
                    population_size=25,
                    generations=gens,
                    mutation_rate=0.02,
                    crossover_rate=0.80,
                    seed=seed,
                ).schedule()
                X_list.append(extract_schedule_features(ga_res.assignments, ds))
                y_list.append(ga_res.metrics.fitness_score)

    return np.vstack(X_list), np.array(y_list, dtype=np.float64)


def compute_metrics(y_true: np.ndarray, y_pred: np.ndarray):
    mae = float(np.mean(np.abs(y_true - y_pred)))
    rmse = float(np.sqrt(np.mean((y_true - y_pred) ** 2)))
    ss_res = float(np.sum((y_true - y_pred) ** 2))
    ss_tot = float(np.sum((y_true - np.mean(y_true)) ** 2))
    r2 = 1.0 - (ss_res / ss_tot) if ss_tot > 1e-8 else 0.0
    return round(mae, 2), round(rmse, 2), round(r2, 4)


def main():
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    CHARTS_DIR.mkdir(parents=True, exist_ok=True)

    print("Generating schedule samples for ANN training...", flush=True)
    X, y = build_training_samples()
    print(f"Dataset shape: X={X.shape}, y={y.shape}, fitness range=[{y.min():.2f}, {y.max():.2f}]", flush=True)

    # Train/Test split (80/20)
    rng = np.random.default_rng(42)
    idx = rng.permutation(len(y))
    split = int(0.8 * len(y))
    train_idx, test_idx = idx[:split], idx[split:]

    X_train, y_train = X[train_idx], y[train_idx]
    X_test, y_test = X[test_idx], y[test_idx]

    model = TimetableANNPredictor(lr=0.01, l2_reg=1e-4, seed=42)
    losses = model.fit(X_train, y_train, epochs=350, batch_size=16)

    y_train_pred = model.predict(X_train)
    y_test_pred = model.predict(X_test)

    tr_mae, tr_rmse, tr_r2 = compute_metrics(y_train, y_train_pred)
    te_mae, te_rmse, te_r2 = compute_metrics(y_test, y_test_pred)
    print(f"Train -> MAE={tr_mae}, RMSE={tr_rmse}, R2={tr_r2}", flush=True)
    print(f"Test  -> MAE={te_mae}, RMSE={te_rmse}, R2={te_r2}", flush=True)

    model_path = MODELS_DIR / "timetable_ann_model.npz"
    model.save(model_path)
    print(f"Saved model to {model_path}", flush=True)

    # Save metrics CSV
    metrics_csv = RESULTS_DIR / "ann_evaluation_metrics.csv"
    with open(metrics_csv, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["split", "samples", "mae", "rmse", "r2_score"])
        writer.writeheader()
        writer.writerow({"split": "train", "samples": len(y_train), "mae": tr_mae, "rmse": tr_rmse, "r2_score": tr_r2})
        writer.writerow({"split": "test", "samples": len(y_test), "mae": te_mae, "rmse": te_rmse, "r2_score": te_r2})

    # Plot training loss & predicted vs actual
    plt.style.use("dark_background")
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 5), dpi=150)

    ax1.plot(losses, color="#6366F1", linewidth=2)
    ax1.set_title("ANN Training Loss (MSE)", fontsize=12, fontweight="bold")
    ax1.set_xlabel("Epoch")
    ax1.set_ylabel("Mean Squared Error")
    ax1.grid(alpha=0.2)

    ax2.scatter(y_test, y_test_pred, color="#10B981", alpha=0.85, s=50, label=f"Test (R²={te_r2})")
    lims = [0, 1000]
    ax2.plot(lims, lims, "r--", linewidth=1.5, label="Ideal y = x")
    ax2.set_title("ANN Predicted vs Actual Fitness (Test Split)", fontsize=12, fontweight="bold")
    ax2.set_xlabel("Actual Fitness Score")
    ax2.set_ylabel("Predicted Fitness Score")
    ax2.set_xlim(lims)
    ax2.set_ylim(lims)
    ax2.grid(alpha=0.2)
    ax2.legend()

    fig.tight_layout()
    fig.savefig(CHARTS_DIR / "ann_training_and_predictions.png", dpi=150)
    plt.close(fig)
    print("Saved ann_training_and_predictions.png", flush=True)


if __name__ == "__main__":
    main()
