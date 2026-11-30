"""
Faculty Revision: Seed-Controlled Repeated GA Experiments & Timetable Export.

Runs GeneticAlgorithmScheduler across 10 fixed random seeds:
[42, 100, 123, 2026, 2027, 2028, 2029, 2030, 2031, 2032]
Compares against Greedy BaselineScheduler, validates every generated timetable
with ConstraintValidator, saves CSV results, timetables, and charts.
"""

import csv
import sys
from collections import Counter
from pathlib import Path
from typing import Dict, List

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from backend.app.database.data_loader import DataLoader
from backend.app.services.baseline_scheduler import BaselineScheduler
from backend.app.services.genetic_algorithm import GeneticAlgorithmScheduler
from backend.app.validators.constraint_validator import ConstraintValidator

SEEDS = [42, 100, 123, 2026, 2027, 2028, 2029, 2030, 2031, 2032]
RESULTS_DIR = ROOT / "results"
TIMETABLES_DIR = RESULTS_DIR / "timetables"
CHARTS_DIR = RESULTS_DIR / "charts"


def save_timetable_csv(assignments, dataset, out_path: Path):
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=["Course ID", "Course Name", "Faculty", "Cohort", "Room", "Day", "Time Slot"],
        )
        writer.writeheader()
        for a in sorted(assignments, key=lambda x: (x.day, x.start_time, x.cohort_id)):
            fac = dataset.faculty.get(a.faculty_id)
            fac_label = f"{fac.name} ({a.faculty_id})" if fac else a.faculty_id
            writer.writerow({
                "Course ID": a.course_id,
                "Course Name": a.course_name,
                "Faculty": fac_label,
                "Cohort": a.cohort_id,
                "Room": a.room_id,
                "Day": a.day,
                "Time Slot": f"{a.start_time}-{a.end_time}",
            })


def main():
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    TIMETABLES_DIR.mkdir(parents=True, exist_ok=True)
    CHARTS_DIR.mkdir(parents=True, exist_ok=True)

    dataset = DataLoader().load_dataset()
    validator = ConstraintValidator(dataset)

    # 1. Greedy Baseline
    greedy_res = BaselineScheduler(dataset).schedule(sort_strategy="degree")
    greedy_violations, greedy_metrics = validator.validate(greedy_res.assignments, greedy_res.metrics.execution_time_ms)
    greedy_feasible = greedy_metrics.hard_violations_count == 0
    save_timetable_csv(greedy_res.assignments, dataset, TIMETABLES_DIR / "greedy_timetable.csv")

    # 2. Seeded GA runs
    rows: List[Dict] = []
    best_ga_res = None
    best_ga_seed = None
    best_feasible_res = None
    best_feasible_seed = None

    for seed in SEEDS:
        ga = GeneticAlgorithmScheduler(
            dataset=dataset,
            population_size=50,
            generations=150,
            mutation_rate=0.01,
            crossover_rate=0.80,
            seed=seed,
        )
        res = ga.schedule()
        violations, metrics = validator.validate(res.assignments, res.metrics.execution_time_ms)
        feasible = metrics.hard_violations_count == 0
        gens_eval = int(res.convergence_history[-1]["generation"]) if res.convergence_history else 150

        rows.append({
            "seed": seed,
            "algorithm": "Multi-Objective GA",
            "best_fitness": metrics.fitness_score,
            "hard_violations": metrics.hard_violations_count,
            "soft_violations": metrics.soft_violations_count,
            "generations": gens_eval,
            "execution_time_ms": round(metrics.execution_time_ms, 2),
            "feasible": feasible,
        })

        if best_ga_res is None or (metrics.hard_violations_count, -metrics.fitness_score) < (
            best_ga_res.metrics.hard_violations_count, -best_ga_res.metrics.fitness_score
        ):
            best_ga_res = res
            best_ga_seed = seed

        if feasible and (
            best_feasible_res is None or metrics.fitness_score > best_feasible_res.metrics.fitness_score
        ):
            best_feasible_res = res
            best_feasible_seed = seed

    # Save seeded_experiment_results.csv
    results_csv = RESULTS_DIR / "seeded_experiment_results.csv"
    with open(results_csv, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    # Save seeded_experiment_summary.csv
    feasible_runs = sum(1 for r in rows if r["feasible"])
    failed_runs = len(rows) - feasible_runs
    best_row = max(rows, key=lambda r: (r["feasible"], r["best_fitness"]))
    summary = [{
        "total_runs": len(rows),
        "successful_feasible_runs": feasible_runs,
        "failed_runs": failed_runs,
        "best_seed": best_row["seed"],
        "best_fitness": best_row["best_fitness"],
        "avg_fitness": round(sum(r["best_fitness"] for r in rows) / len(rows), 2),
        "avg_hard_violations": round(sum(r["hard_violations"] for r in rows) / len(rows), 2),
        "avg_soft_violations": round(sum(r["soft_violations"] for r in rows) / len(rows), 2),
        "avg_execution_time_ms": round(sum(r["execution_time_ms"] for r in rows) / len(rows), 2),
    }]
    summary_csv = RESULTS_DIR / "seeded_experiment_summary.csv"
    with open(summary_csv, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(summary[0].keys()))
        writer.writeheader()
        writer.writerows(summary)

    # Save timetables
    if best_ga_res is not None:
        save_timetable_csv(best_ga_res.assignments, dataset, TIMETABLES_DIR / "best_ga_timetable.csv")
    if best_feasible_res is not None:
        save_timetable_csv(best_feasible_res.assignments, dataset, TIMETABLES_DIR / "best_feasible_ga_timetable.csv")

    # Save validation summary
    val_lines = [
        "Timetable Validation Summary",
        "============================",
        f"Greedy Baseline: feasible={greedy_feasible}, fitness={greedy_metrics.fitness_score}, hard={greedy_metrics.hard_violations_count}, soft={greedy_metrics.soft_violations_count}",
        f"Best GA (seed={best_ga_seed}): feasible={best_ga_res.metrics.hard_violations_count == 0}, fitness={best_ga_res.metrics.fitness_score}, hard={best_ga_res.metrics.hard_violations_count}, soft={best_ga_res.metrics.soft_violations_count}",
    ]
    if best_feasible_res is not None:
        val_lines.append(
            f"Best Feasible GA (seed={best_feasible_seed}): feasible=True, fitness={best_feasible_res.metrics.fitness_score}, hard=0, soft={best_feasible_res.metrics.soft_violations_count}"
        )
    (TIMETABLES_DIR / "validation_summary.txt").write_text("\n".join(val_lines) + "\n", encoding="utf-8")

    # Charts
    plt.style.use("dark_background")
    fig, ax = plt.subplots(figsize=(10, 5), dpi=150)
    seed_labels = [str(r["seed"]) for r in rows]
    fits = [r["best_fitness"] for r in rows]
    ax.bar(seed_labels, fits, color="#10B981", label="GA Best Fitness")
    ax.axhline(y=greedy_metrics.fitness_score, color="#F43F5E", linestyle="--", linewidth=2, label=f"Greedy Baseline ({greedy_metrics.fitness_score})")
    ax.set_title("Seed-Controlled GA Fitness Across 10 Random Seeds", fontsize=13, fontweight="bold")
    ax.set_xlabel("Random Seed")
    ax.set_ylabel("Fitness Score (0 - 1000)")
    ax.set_ylim(0, 1050)
    ax.grid(axis="y", alpha=0.2)
    ax.legend()
    fig.tight_layout()
    fig.savefig(CHARTS_DIR / "seeded_fitness_comparison.png", dpi=150)
    plt.close(fig)

    print("Seeded experiments complete:", summary[0])


if __name__ == "__main__":
    main()
