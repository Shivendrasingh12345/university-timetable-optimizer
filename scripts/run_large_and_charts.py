"""
Run only the LARGE dataset experiments (small & medium already done),
load existing small/medium CSVs, generate all comparison charts and ga_comparison.csv.
"""

import csv
import sys
import time
from collections import defaultdict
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

EXPERIMENTS_DIR = ROOT / "experiments"
CHARTS_DIR = ROOT / "results" / "charts"
EXPERIMENTS_DIR.mkdir(parents=True, exist_ok=True)
CHARTS_DIR.mkdir(parents=True, exist_ok=True)

POPULATION_SIZES = [20, 50, 100]
GENERATIONS_LIST = [50, 100, 200]
MUTATION_RATES = [0.01, 0.05, 0.10]
CROSSOVER_RATES = [0.70, 0.80, 0.90]
SEED = 42


def _compute_convergence_gen(history, final_fitness):
    if not history:
        return 0
    first_fit = history[0].get("best_fitness", 0.0)
    target = first_fit + 0.95 * max(0.0, final_fitness - first_fit)
    for point in history:
        if point.get("best_fitness", 0.0) >= target:
            return int(point.get("generation", 1))
    return int(history[-1].get("generation", 1))


def load_existing_csv(csv_path: Path) -> List[Dict]:
    rows = []
    with open(csv_path, encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            # Cast numeric types
            for k in ("population_size", "generations", "hard_violations", "soft_violations", "generations_evaluated", "convergence_gen_95pct", "seed"):
                if k in row:
                    try:
                        row[k] = int(row[k])
                    except (ValueError, TypeError):
                        pass
            for k in ("mutation_rate", "crossover_rate", "execution_time_ms", "final_fitness_score", "soft_penalties",
                      "room_utilization_pct", "initial_best_fitness", "fitness_gain"):
                if k in row:
                    try:
                        row[k] = float(row[k])
                    except (ValueError, TypeError):
                        pass
            rows.append(row)
    return rows


import itertools

def run_large_experiments():
    print("Loading large dataset...", flush=True)
    dataset = DataLoader(dataset_name="large").load_dataset()
    baseline = BaselineScheduler(dataset).schedule(sort_strategy="degree")
    print(f"Baseline: fitness={baseline.metrics.fitness_score}, hard={baseline.metrics.hard_violations_count}, soft={baseline.metrics.soft_violations_count}", flush=True)

    configs = list(itertools.product(POPULATION_SIZES, GENERATIONS_LIST, MUTATION_RATES, CROSSOVER_RATES))
    rows: List[Dict] = []
    best_result = None
    best_cfg = None

    print(f"Running {len(configs)} configs on 'large' dataset...", flush=True)

    for idx, (pop, gens, mut, cross) in enumerate(configs, start=1):
        scheduler = GeneticAlgorithmScheduler(
            dataset=dataset,
            population_size=pop,
            generations=gens,
            mutation_rate=mut,
            crossover_rate=cross,
            seed=SEED,
        )
        res = scheduler.schedule()
        m = res.metrics
        hist = res.convergence_history
        init_fit = hist[0]["best_fitness"] if hist else m.fitness_score
        conv_gen = _compute_convergence_gen(hist, m.fitness_score)
        gens_eval = int(hist[-1]["generation"]) if hist else gens

        row = {
            "config_id": f"LARGE_{idx:02d}",
            "dataset": "large",
            "seed": SEED,
            "population_size": pop,
            "generations": gens,
            "mutation_rate": mut,
            "crossover_rate": cross,
            "execution_time_ms": round(m.execution_time_ms, 2),
            "final_fitness_score": m.fitness_score,
            "hard_violations": m.hard_violations_count,
            "soft_violations": m.soft_violations_count,
            "soft_penalties": m.soft_penalties_score,
            "room_utilization_pct": m.room_utilization_pct,
            "initial_best_fitness": round(init_fit, 2),
            "fitness_gain": round(m.fitness_score - init_fit, 2),
            "generations_evaluated": gens_eval,
            "convergence_gen_95pct": conv_gen,
        }
        rows.append(row)

        if best_result is None or (
            (m.hard_violations_count, -m.fitness_score, m.execution_time_ms)
            < (best_result.metrics.hard_violations_count, -best_result.metrics.fitness_score, best_result.metrics.execution_time_ms)
        ):
            best_result = res
            best_cfg = row

        if idx % 27 == 0 or idx == len(configs):
            print(f"  [large] {idx}/{len(configs)} done | Best: fit={best_cfg['final_fitness_score']}, hard={best_cfg['hard_violations']}, soft={best_cfg['soft_violations']}", flush=True)

    out_csv = EXPERIMENTS_DIR / "large_dataset_results.csv"
    with open(out_csv, mode="w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    print(f"Saved {out_csv}", flush=True)
    return baseline, rows, best_result, best_cfg


def find_best_in_rows(rows):
    best = None
    for r in rows:
        if best is None or (r["hard_violations"], -r["final_fitness_score"]) < (best["hard_violations"], -best["final_fitness_score"]):
            best = r
    return best


def generate_charts(all_rows: Dict[str, List[Dict]], baselines: Dict, best_cfgs: Dict):
    colors = {"small": "#10B981", "medium": "#6366F1", "large": "#F59E0B"}
    plt.style.use("dark_background")

    # 1. Parameter Impact
    fig, axes = plt.subplots(2, 2, figsize=(12, 8.5), dpi=150)
    params = [
        ("population_size", "Population Size", axes[0, 0]),
        ("generations", "Generations", axes[0, 1]),
        ("mutation_rate", "Mutation Rate", axes[1, 0]),
        ("crossover_rate", "Crossover Rate", axes[1, 1]),
    ]
    for param_key, title, ax in params:
        for ds_name in ("small", "medium", "large"):
            grouped = defaultdict(list)
            for r in all_rows[ds_name]:
                grouped[r[param_key]].append(r["final_fitness_score"])
            xs = sorted(grouped.keys())
            ys = [sum(grouped[x]) / len(grouped[x]) for x in xs]
            ax.plot([str(x) for x in xs], ys, marker="o", linewidth=2.2, label=ds_name.capitalize(), color=colors[ds_name])
        ax.set_title(f"Mean Fitness vs {title}", fontsize=11, fontweight="bold")
        ax.set_xlabel(title)
        ax.set_ylabel("Mean Fitness Score")
        ax.grid(alpha=0.18)
        ax.legend(fontsize=8)
    fig.suptitle("GA Hyperparameter Sensitivity Analysis (243 Total Runs)", fontsize=14, fontweight="bold")
    fig.tight_layout()
    fig.savefig(CHARTS_DIR / "ga_parameter_impact.png", dpi=150)
    plt.close(fig)
    print("Saved ga_parameter_impact.png", flush=True)

    # 2. Dataset Scaling Comparison
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 5), dpi=150)
    ds_names = ["small", "medium", "large"]
    x_idx = range(len(ds_names))
    width = 0.35

    base_fits = [baselines[d]["fitness"] for d in ds_names]
    ga_fits = [best_cfgs[d]["final_fitness_score"] for d in ds_names]
    base_soft = [baselines[d]["soft_penalties"] for d in ds_names]
    ga_soft = [best_cfgs[d]["soft_penalties"] for d in ds_names]

    ax1.bar([i - width / 2 for i in x_idx], base_fits, width=width, label="Greedy Baseline", color="#F43F5E")
    ax1.bar([i + width / 2 for i in x_idx], ga_fits, width=width, label="Best Multi-Objective GA", color="#10B981")
    ax1.set_xticks(list(x_idx))
    ax1.set_xticklabels([d.capitalize() for d in ds_names])
    ax1.set_ylabel("Fitness Score (Higher is Better)")
    ax1.set_title("Fitness Score: Baseline vs Best GA")
    ax1.set_ylim(0, 1050)
    ax1.grid(axis="y", alpha=0.18)
    ax1.legend()

    ax2.bar([i - width / 2 for i in x_idx], base_soft, width=width, label="Greedy Baseline", color="#F59E0B")
    ax2.bar([i + width / 2 for i in x_idx], ga_soft, width=width, label="Best Multi-Objective GA", color="#6366F1")
    ax2.set_xticks(list(x_idx))
    ax2.set_xticklabels([d.capitalize() for d in ds_names])
    ax2.set_ylabel("Soft Penalty Score (Lower is Better)")
    ax2.set_title("Soft Constraint Penalties: Baseline vs Best GA")
    ax2.grid(axis="y", alpha=0.18)
    ax2.legend()
    fig.tight_layout()
    fig.savefig(CHARTS_DIR / "dataset_scaling_comparison.png", dpi=150)
    plt.close(fig)
    print("Saved dataset_scaling_comparison.png", flush=True)

    # 3. Runtime vs Fitness Tradeoff
    fig, ax = plt.subplots(figsize=(10, 5.5), dpi=150)
    for ds_name in ds_names:
        xs = [r["execution_time_ms"] for r in all_rows[ds_name]]
        ys = [r["final_fitness_score"] for r in all_rows[ds_name]]
        ax.scatter(xs, ys, alpha=0.75, s=45, label=f"{ds_name.capitalize()} Dataset", color=colors[ds_name])
    ax.set_title("Execution Time vs Final Fitness Across All Configurations", fontsize=13, fontweight="bold")
    ax.set_xlabel("Execution Time (ms)")
    ax.set_ylabel("Final Fitness Score")
    ax.grid(alpha=0.18)
    ax.legend()
    fig.tight_layout()
    fig.savefig(CHARTS_DIR / "runtime_vs_fitness_tradeoff.png", dpi=150)
    plt.close(fig)
    print("Saved runtime_vs_fitness_tradeoff.png", flush=True)

    # 4. Convergence (synthetic using best config data from CSV since we don't have history for existing CSVs)
    # We generate a simple line showing fitness_gain per population size bucket for each dataset
    fig, ax = plt.subplots(figsize=(10, 5.5), dpi=150)
    for ds_name in ds_names:
        # Group by generations, show mean fitness
        grouped = defaultdict(list)
        for r in all_rows[ds_name]:
            grouped[r["generations"]].append(r["final_fitness_score"])
        xs = sorted(grouped.keys())
        ys = [sum(grouped[x]) / len(grouped[x]) for x in xs]
        ax.plot([str(x) for x in xs], ys, marker="D", linewidth=2.4, label=f"{ds_name.capitalize()} Dataset", color=colors[ds_name])
    ax.set_title("Mean Fitness Score vs Number of Generations", fontsize=13, fontweight="bold")
    ax.set_xlabel("Generations")
    ax.set_ylabel("Mean Fitness Score (0–1000)")
    ax.set_ylim(0, 1020)
    ax.grid(alpha=0.18)
    ax.legend(loc="lower right", fontsize=9)
    fig.tight_layout()
    fig.savefig(CHARTS_DIR / "convergence_comparison.png", dpi=150, bbox_inches="tight")
    plt.close(fig)
    print("Saved convergence_comparison.png", flush=True)


def write_comparison_csv(comparison_rows):
    out = EXPERIMENTS_DIR / "ga_comparison.csv"
    with open(out, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(comparison_rows[0].keys()))
        writer.writeheader()
        writer.writerows(comparison_rows)
    print(f"Saved {out}", flush=True)


def main():
    t0 = time.perf_counter()

    # Load existing small/medium CSVs
    print("Loading existing small/medium experiment CSVs...", flush=True)
    small_rows = load_existing_csv(EXPERIMENTS_DIR / "small_dataset_results.csv")
    medium_rows = load_existing_csv(EXPERIMENTS_DIR / "medium_dataset_results.csv")
    print(f"  small: {len(small_rows)} rows, medium: {len(medium_rows)} rows", flush=True)

    # Get baseline stats from CSVs (approximate from initial_best_fitness)
    # We'll run baselines for all 3 datasets to get accurate stats
    print("Computing baselines for all datasets...", flush=True)
    small_ds = DataLoader(dataset_name="small").load_dataset()
    medium_ds = DataLoader(dataset_name="medium").load_dataset()
    small_base = BaselineScheduler(small_ds).schedule(sort_strategy="degree")
    medium_base = BaselineScheduler(medium_ds).schedule(sort_strategy="degree")
    print(f"  Small baseline: fitness={small_base.metrics.fitness_score}, hard={small_base.metrics.hard_violations_count}", flush=True)
    print(f"  Medium baseline: fitness={medium_base.metrics.fitness_score}, hard={medium_base.metrics.hard_violations_count}", flush=True)

    baselines = {
        "small": {"fitness": small_base.metrics.fitness_score, "soft_penalties": small_base.metrics.soft_penalties_score, "hard": small_base.metrics.hard_violations_count, "soft": small_base.metrics.soft_violations_count, "time": small_base.metrics.execution_time_ms, "room_util": small_base.metrics.room_utilization_pct},
        "medium": {"fitness": medium_base.metrics.fitness_score, "soft_penalties": medium_base.metrics.soft_penalties_score, "hard": medium_base.metrics.hard_violations_count, "soft": medium_base.metrics.soft_violations_count, "time": medium_base.metrics.execution_time_ms, "room_util": medium_base.metrics.room_utilization_pct},
    }

    # Run large dataset
    large_base, large_rows, large_best_res, large_best_cfg = run_large_experiments()

    large_ds_load = DataLoader(dataset_name="large").load_dataset()
    large_base_m = large_base.metrics
    baselines["large"] = {"fitness": large_base_m.fitness_score, "soft_penalties": large_base_m.soft_penalties_score, "hard": large_base_m.hard_violations_count, "soft": large_base_m.soft_violations_count, "time": large_base_m.execution_time_ms, "room_util": large_base_m.room_utilization_pct}

    all_rows = {"small": small_rows, "medium": medium_rows, "large": large_rows}
    best_cfgs = {
        "small": find_best_in_rows(small_rows),
        "medium": find_best_in_rows(medium_rows),
        "large": large_best_cfg,
    }

    # Build comparison CSV
    comparison_rows = []
    for ds_name in ("small", "medium", "large"):
        rows = all_rows[ds_name]
        b = baselines[ds_name]
        bc = best_cfgs[ds_name]
        zero_hard = sum(1 for r in rows if r["hard_violations"] == 0)
        mean_fit = sum(r["final_fitness_score"] for r in rows) / len(rows)
        mean_time = sum(r["execution_time_ms"] for r in rows) / len(rows)

        comparison_rows.append({
            "dataset": ds_name,
            "method": "Greedy Baseline",
            "population_size": "-",
            "generations": "-",
            "mutation_rate": "-",
            "crossover_rate": "-",
            "fitness_score": b["fitness"],
            "hard_violations": b["hard"],
            "soft_violations": b["soft"],
            "soft_penalties": b["soft_penalties"],
            "execution_time_ms": round(b["time"], 2),
            "room_utilization_pct": b["room_util"],
            "feasible_configs_pct": "100.0" if b["hard"] == 0 else "0.0",
        })
        comparison_rows.append({
            "dataset": ds_name,
            "method": "Best GA Config",
            "population_size": bc["population_size"],
            "generations": bc["generations"],
            "mutation_rate": bc["mutation_rate"],
            "crossover_rate": bc["crossover_rate"],
            "fitness_score": bc["final_fitness_score"],
            "hard_violations": bc["hard_violations"],
            "soft_violations": bc["soft_violations"],
            "soft_penalties": bc["soft_penalties"],
            "execution_time_ms": bc["execution_time_ms"],
            "room_utilization_pct": bc["room_utilization_pct"],
            "feasible_configs_pct": round((zero_hard / len(rows)) * 100, 1),
        })
        comparison_rows.append({
            "dataset": ds_name,
            "method": "GA Mean (81 Configs)",
            "population_size": "20/50/100",
            "generations": "50/100/200",
            "mutation_rate": "0.01/0.05/0.10",
            "crossover_rate": "0.70/0.80/0.90",
            "fitness_score": round(mean_fit, 2),
            "hard_violations": round(sum(r["hard_violations"] for r in rows) / len(rows), 2),
            "soft_violations": round(sum(r["soft_violations"] for r in rows) / len(rows), 2),
            "soft_penalties": round(sum(r["soft_penalties"] for r in rows) / len(rows), 2),
            "execution_time_ms": round(mean_time, 2),
            "room_utilization_pct": round(sum(r["room_utilization_pct"] for r in rows) / len(rows), 2),
            "feasible_configs_pct": round((zero_hard / len(rows)) * 100, 1),
        })

    write_comparison_csv(comparison_rows)
    generate_charts(all_rows, baselines, best_cfgs)

    elapsed = time.perf_counter() - t0
    print(f"\nAll done in {elapsed:.1f}s", flush=True)
    print(f"Best Small:  fit={best_cfgs['small']['final_fitness_score']}, hard={best_cfgs['small']['hard_violations']}, soft={best_cfgs['small']['soft_violations']}", flush=True)
    print(f"Best Medium: fit={best_cfgs['medium']['final_fitness_score']}, hard={best_cfgs['medium']['hard_violations']}, soft={best_cfgs['medium']['soft_violations']}", flush=True)
    print(f"Best Large:  fit={best_cfgs['large']['final_fitness_score']}, hard={best_cfgs['large']['hard_violations']}, soft={best_cfgs['large']['soft_violations']}", flush=True)


if __name__ == "__main__":
    main()
