"""
Reproducible M2 GA Hyperparameter Experiment Suite.

Evaluates all 81 combinations of:
- population_size: [20, 50, 100]
- generations: [50, 100, 200]
- mutation_rate: [0.01, 0.05, 0.10]
- crossover_rate: [0.70, 0.80, 0.90]

across Small, Medium, and Large datasets using a fixed random seed (42),
saving CSV results under experiments/ and comparison plots under results/charts/.
"""

import csv
import itertools
import time
from collections import defaultdict
from pathlib import Path
from typing import Dict, List

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from backend.app.database.data_loader import DataLoader
from backend.app.services.baseline_scheduler import BaselineScheduler
from backend.app.services.genetic_algorithm import GeneticAlgorithmScheduler


ROOT = Path(__file__).resolve().parent.parent
EXPERIMENTS_DIR = ROOT / "experiments"
CHARTS_DIR = ROOT / "results" / "charts"

POPULATION_SIZES = [20, 50, 100]
GENERATIONS_LIST = [50, 100, 200]
MUTATION_RATES = [0.01, 0.05, 0.10]
CROSSOVER_RATES = [0.70, 0.80, 0.90]
SEED = 42


def _compute_convergence_gen(history: List[Dict[str, float]], final_fitness: float) -> int:
    if not history:
        return 0
    first_fit = history[0].get("best_fitness", 0.0)
    target = first_fit + 0.95 * max(0.0, final_fitness - first_fit)
    for point in history:
        if point.get("best_fitness", 0.0) >= target:
            return int(point.get("generation", 1))
    return int(history[-1].get("generation", 1))


def run_dataset_experiments(dataset_name: str):
    dataset = DataLoader(dataset_name=dataset_name).load_dataset()
    baseline = BaselineScheduler(dataset).schedule(sort_strategy="degree")

    configs = list(itertools.product(POPULATION_SIZES, GENERATIONS_LIST, MUTATION_RATES, CROSSOVER_RATES))
    rows: List[Dict] = []
    best_result = None
    best_cfg = None

    print(f"\n=== Running {len(configs)} GA configs on '{dataset_name}' dataset (Baseline fitness={baseline.metrics.fitness_score}, hard={baseline.metrics.hard_violations_count}, soft={baseline.metrics.soft_violations_count}) ===", flush=True)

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
            "config_id": f"{dataset_name.upper()}_{idx:02d}",
            "dataset": dataset_name,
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
            print(f"  [{dataset_name}] {idx}/{len(configs)} done | Best so far: fit={best_cfg['final_fitness_score']}, hard={best_cfg['hard_violations']}, soft={best_cfg['soft_violations']}", flush=True)

    out_csv = EXPERIMENTS_DIR / f"{dataset_name}_dataset_results.csv"
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    with open(out_csv, mode="w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    return baseline, rows, best_result, best_cfg


def write_comparison_csv(summaries: List[Dict]):
    out_csv = EXPERIMENTS_DIR / "ga_comparison.csv"
    with open(out_csv, mode="w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(summaries[0].keys()))
        writer.writeheader()
        writer.writerows(summaries)


def generate_charts(all_rows: Dict[str, List[Dict]], baselines: Dict[str, object], best_results: Dict[str, object]):
    CHARTS_DIR.mkdir(parents=True, exist_ok=True)
    plt.style.use("dark_background")

    # 1. Convergence Comparison Chart (Small, Medium, Large Best GA)
    fig, ax = plt.subplots(figsize=(10, 5.5), dpi=150)
    colors = {"small": "#10B981", "medium": "#6366F1", "large": "#F59E0B"}
    for ds_name in ("small", "medium", "large"):
        res = best_results[ds_name]
        gens = [p["generation"] for p in res.convergence_history]
        fits = [p["best_fitness"] for p in res.convergence_history]
        ax.plot(gens, fits, label=f"{ds_name.capitalize()} Dataset (Best GA: {res.metrics.fitness_score})", color=colors[ds_name], linewidth=2.4)
        base_fit = baselines[ds_name].metrics.fitness_score
        ax.axhline(y=base_fit, color=colors[ds_name], linestyle="--", alpha=0.45, linewidth=1.2, label=f"{ds_name.capitalize()} Baseline ({base_fit})")

    ax.set_title("M2 Multi-Objective GA Convergence Across Dataset Sizes", fontsize=13, fontweight="bold", pad=12)
    ax.set_xlabel("Generation", fontsize=11)
    ax.set_ylabel("Best Fitness Score (0 - 1000)", fontsize=11)
    ax.set_ylim(0, 1020)
    ax.grid(alpha=0.18)
    ax.legend(loc="lower right", fontsize=9)
    fig.tight_layout()
    fig.savefig(CHARTS_DIR / "convergence_comparison.png", dpi=150)
    plt.close(fig)

    # 2. Parameter Impact 2x2 Grid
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

    # 3. Dataset Scaling Comparison (Baseline vs Best GA Fitness & Soft Penalties)
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 5), dpi=150)
    ds_names = ["small", "medium", "large"]
    x_idx = range(len(ds_names))
    width = 0.35

    base_fits = [baselines[d].metrics.fitness_score for d in ds_names]
    ga_fits = [best_results[d].metrics.fitness_score for d in ds_names]
    base_soft = [baselines[d].metrics.soft_penalties_score for d in ds_names]
    ga_soft = [best_results[d].metrics.soft_penalties_score for d in ds_names]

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

    # 4. Execution Time vs Final Fitness Trade-off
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


def main():
    t0 = time.perf_counter()
    all_rows = {}
    baselines = {}
    best_results = {}
    comparison_rows = []

    for ds_name in ("small", "medium", "large"):
        baseline, rows, best_res, best_cfg = run_dataset_experiments(ds_name)
        all_rows[ds_name] = rows
        baselines[ds_name] = baseline
        best_results[ds_name] = best_res

        mean_fit = sum(r["final_fitness_score"] for r in rows) / len(rows)
        mean_time = sum(r["execution_time_ms"] for r in rows) / len(rows)
        zero_hard_count = sum(1 for r in rows if r["hard_violations"] == 0)

        comparison_rows.append({
            "dataset": ds_name,
            "method": "Greedy Baseline",
            "population_size": "-",
            "generations": "-",
            "mutation_rate": "-",
            "crossover_rate": "-",
            "fitness_score": baseline.metrics.fitness_score,
            "hard_violations": baseline.metrics.hard_violations_count,
            "soft_violations": baseline.metrics.soft_violations_count,
            "soft_penalties": baseline.metrics.soft_penalties_score,
            "execution_time_ms": baseline.metrics.execution_time_ms,
            "room_utilization_pct": baseline.metrics.room_utilization_pct,
            "feasible_configs_pct": "100.0" if baseline.metrics.hard_violations_count == 0 else "0.0",
        })

        comparison_rows.append({
            "dataset": ds_name,
            "method": "Best GA Config",
            "population_size": best_cfg["population_size"],
            "generations": best_cfg["generations"],
            "mutation_rate": best_cfg["mutation_rate"],
            "crossover_rate": best_cfg["crossover_rate"],
            "fitness_score": best_cfg["final_fitness_score"],
            "hard_violations": best_cfg["hard_violations"],
            "soft_violations": best_cfg["soft_violations"],
            "soft_penalties": best_cfg["soft_penalties"],
            "execution_time_ms": best_cfg["execution_time_ms"],
            "room_utilization_pct": best_cfg["room_utilization_pct"],
            "feasible_configs_pct": round((zero_hard_count / len(rows)) * 100, 1),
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
            "feasible_configs_pct": round((zero_hard_count / len(rows)) * 100, 1),
        })

    write_comparison_csv(comparison_rows)
    generate_charts(all_rows, baselines, best_results)
    elapsed = time.perf_counter() - t0
    print(f"\nCompleted all 243 GA experiments and generated charts in {elapsed:.1f}s.", flush=True)


if __name__ == "__main__":
    main()
