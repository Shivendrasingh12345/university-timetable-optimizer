"""
Benchmark & Repeated-Experiment Module for University Timetable Optimization.

Provides:
- Fair single-run Greedy vs Genetic Algorithm comparison using identical datasets
  and time.perf_counter() runtime measurement.
- Seed-controlled repeated GA experiments computing mean, best, worst, std dev,
  average runtime, average hard violations, and feasibility rate.
- Publication-ready Matplotlib chart generation from actual measured outputs.
"""

import csv
import json
import statistics
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

from ..models.timetable_models import ScheduleResult, TimetableDataset
from .baseline_scheduler import BaselineScheduler
from .fitness import DEFAULT_WEIGHTS, FitnessWeights
from .genetic_algorithm import GeneticAlgorithmScheduler


@dataclass
class BenchmarkConfig:
    dataset_name: str = "default"
    population_size: int = 50
    generations: int = 100
    mutation_rate: float = 0.05
    crossover_rate: float = 0.80
    elitism_count: int = 2
    tournament_size: int = 4
    selection_strategy: str = "tournament"
    enable_repair: bool = True
    num_runs: int = 5
    base_seed: int = 42
    seeds: Optional[List[int]] = None

    def resolved_seeds(self) -> List[int]:
        if self.seeds:
            return list(self.seeds)
        return [self.base_seed + i for i in range(max(1, self.num_runs))]


def _extract_algorithm_row(result: ScheduleResult, measured_ms: float) -> Dict[str, Any]:
    m = result.metrics
    unscheduled = max(0, m.total_required_sessions - m.total_assignments)
    fac_balance_penalty = m.objective_breakdown.get("faculty_workload_balance", 0.0)
    return {
        "algorithm": result.algorithm,
        "execution_time_ms": round(measured_ms, 2),
        "fitness_score": m.fitness_score,
        "hard_violations": m.hard_violations_count,
        "soft_penalties": m.soft_penalties_score,
        "scheduled_sessions": m.total_assignments,
        "unscheduled_sessions": unscheduled,
        "room_utilization_pct": m.room_utilization_pct,
        "faculty_workload_balance_penalty": fac_balance_penalty,
        "feasible": m.hard_violations_count == 0,
    }


def run_greedy_vs_ga_comparison(
    dataset: TimetableDataset,
    config: BenchmarkConfig,
    weights: FitnessWeights = DEFAULT_WEIGHTS,
) -> Dict[str, Any]:
    """
    Runs Greedy Baseline and Genetic Algorithm on the exact same dataset
    and returns measured comparison metrics, schedules, and repair stats.
    """
    t0 = time.perf_counter()
    greedy_result = BaselineScheduler(dataset).schedule(sort_strategy="degree")
    greedy_ms = (time.perf_counter() - t0) * 1000.0

    seed = config.resolved_seeds()[0]
    t1 = time.perf_counter()
    ga_scheduler = GeneticAlgorithmScheduler(
        dataset=dataset,
        population_size=config.population_size,
        generations=config.generations,
        mutation_rate=config.mutation_rate,
        crossover_rate=config.crossover_rate,
        tournament_size=config.tournament_size,
        elitism_count=config.elitism_count,
        seed=seed,
        weights=weights,
        selection_strategy=config.selection_strategy,
        enable_repair=config.enable_repair,
    )
    ga_result = ga_scheduler.schedule()
    ga_ms = (time.perf_counter() - t1) * 1000.0

    greedy_row = _extract_algorithm_row(greedy_result, greedy_ms)
    ga_row = _extract_algorithm_row(ga_result, ga_ms)

    comparison_table = [
        {"metric": "Execution Time (ms)", "greedy": greedy_row["execution_time_ms"], "genetic": ga_row["execution_time_ms"]},
        {"metric": "Fitness Score", "greedy": greedy_row["fitness_score"], "genetic": ga_row["fitness_score"]},
        {"metric": "Hard Violations", "greedy": greedy_row["hard_violations"], "genetic": ga_row["hard_violations"]},
        {"metric": "Soft Penalties", "greedy": greedy_row["soft_penalties"], "genetic": ga_row["soft_penalties"]},
        {"metric": "Scheduled Sessions", "greedy": greedy_row["scheduled_sessions"], "genetic": ga_row["scheduled_sessions"]},
        {"metric": "Unscheduled Sessions", "greedy": greedy_row["unscheduled_sessions"], "genetic": ga_row["unscheduled_sessions"]},
        {"metric": "Room Utilization (%)", "greedy": greedy_row["room_utilization_pct"], "genetic": ga_row["room_utilization_pct"]},
        {"metric": "Faculty Workload Balance Penalty", "greedy": greedy_row["faculty_workload_balance_penalty"], "genetic": ga_row["faculty_workload_balance_penalty"]},
    ]

    return {
        "dataset_name": config.dataset_name,
        "config": asdict(config),
        "greedy": greedy_row,
        "genetic": ga_row,
        "repair_stats": ga_scheduler.last_repair_stats.to_dict(),
        "comparison_table": comparison_table,
        "greedy_result": greedy_result,
        "ga_result": ga_result,
    }


def run_repeated_ga_experiments(
    dataset: TimetableDataset,
    config: BenchmarkConfig,
    weights: FitnessWeights = DEFAULT_WEIGHTS,
) -> Dict[str, Any]:
    """
    Runs Greedy once (deterministic) and Genetic Algorithm across multiple fixed seeds.
    Computes mean/best/worst/std fitness, avg execution time, avg hard violations,
    and feasibility rate from real measured executions.
    """
    seeds = config.resolved_seeds()

    t0 = time.perf_counter()
    greedy_result = BaselineScheduler(dataset).schedule(sort_strategy="degree")
    greedy_ms = (time.perf_counter() - t0) * 1000.0
    greedy_row = _extract_algorithm_row(greedy_result, greedy_ms)

    runs: List[Dict[str, Any]] = []
    best_result: Optional[ScheduleResult] = None
    best_seed: Optional[int] = None
    best_repair_stats: Dict[str, Any] = {}

    for run_idx, seed in enumerate(seeds, start=1):
        ts = time.perf_counter()
        scheduler = GeneticAlgorithmScheduler(
            dataset=dataset,
            population_size=config.population_size,
            generations=config.generations,
            mutation_rate=config.mutation_rate,
            crossover_rate=config.crossover_rate,
            tournament_size=config.tournament_size,
            elitism_count=config.elitism_count,
            seed=seed,
            weights=weights,
            selection_strategy=config.selection_strategy,
            enable_repair=config.enable_repair,
        )
        res = scheduler.schedule()
        elapsed_ms = (time.perf_counter() - ts) * 1000.0
        row = _extract_algorithm_row(res, elapsed_ms)
        row["run"] = run_idx
        row["seed"] = seed
        row["repair_stats"] = scheduler.last_repair_stats.to_dict()
        runs.append(row)

        if best_result is None or res.metrics.fitness_score > best_result.metrics.fitness_score:
            best_result = res
            best_seed = seed
            best_repair_stats = scheduler.last_repair_stats.to_dict()

    fitness_vals = [r["fitness_score"] for r in runs]
    time_vals = [r["execution_time_ms"] for r in runs]
    hard_vals = [r["hard_violations"] for r in runs]
    soft_vals = [r["soft_penalties"] for r in runs]
    feasible_runs = sum(1 for r in runs if r["feasible"])

    summary = {
        "dataset_name": config.dataset_name,
        "num_runs": len(runs),
        "seeds": seeds,
        "selection_strategy": config.selection_strategy,
        "mean_fitness": round(statistics.mean(fitness_vals), 2),
        "best_fitness": round(max(fitness_vals), 2),
        "worst_fitness": round(min(fitness_vals), 2),
        "std_fitness": round(statistics.stdev(fitness_vals), 2) if len(fitness_vals) > 1 else 0.0,
        "avg_execution_time_ms": round(statistics.mean(time_vals), 2),
        "avg_hard_violations": round(statistics.mean(hard_vals), 2),
        "avg_soft_penalties": round(statistics.mean(soft_vals), 2),
        "feasibility_rate_pct": round((feasible_runs / len(runs)) * 100.0, 1),
        "best_run_seed": best_seed,
        "greedy_fitness": greedy_row["fitness_score"],
        "greedy_hard_violations": greedy_row["hard_violations"],
        "greedy_soft_penalties": greedy_row["soft_penalties"],
        "greedy_execution_time_ms": greedy_row["execution_time_ms"],
        "fitness_gain_over_greedy": round(statistics.mean(fitness_vals) - greedy_row["fitness_score"], 2),
    }

    return {
        "config": asdict(config),
        "greedy": greedy_row,
        "runs": runs,
        "summary": summary,
        "best_repair_stats": best_repair_stats,
        "best_convergence_history": best_result.convergence_history if best_result else [],
        "best_result": best_result,
        "greedy_result": greedy_result,
    }


def save_benchmark_outputs(
    experiment_output: Dict[str, Any],
    output_root: Path,
) -> Dict[str, str]:
    """
    Saves actual benchmark report JSON, best timetable CSV, and Matplotlib charts
    from real measured experiment results.
    """
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    charts_dir = output_root / "results" / "charts"
    reports_dir = output_root / "results" / "reports"
    timetables_dir = output_root / "results" / "timetables"
    for d in (charts_dir, reports_dir, timetables_dir):
        d.mkdir(parents=True, exist_ok=True)

    summary = experiment_output["summary"]
    greedy = experiment_output["greedy"]
    runs = experiment_output["runs"]
    history = experiment_output["best_convergence_history"]
    best_result: Optional[ScheduleResult] = experiment_output.get("best_result")

    # 1. Save JSON report (serializable subset)
    report_path = reports_dir / "advanced_benchmark_report.json"
    serializable = {
        "config": experiment_output["config"],
        "greedy": greedy,
        "runs": runs,
        "summary": summary,
        "best_repair_stats": experiment_output["best_repair_stats"],
        "best_convergence_history": history,
    }
    report_path.write_text(json.dumps(serializable, indent=2), encoding="utf-8")

    # 2. Save best generated timetable CSV
    timetable_path = timetables_dir / "advanced_best_ga_timetable.csv"
    if best_result is not None:
        with open(timetable_path, mode="w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow([
                "Assignment ID", "Course ID", "Course Name", "Cohort ID",
                "Faculty ID", "Room ID", "Timeslot ID", "Day", "Start Time", "End Time", "Lab Required"
            ])
            for a in best_result.assignments:
                writer.writerow([
                    a.assignment_id, a.course_id, a.course_name, a.cohort_id,
                    a.faculty_id, a.room_id, a.timeslot_id, a.day, a.start_time, a.end_time, a.requires_lab
                ])

    # 3. Chart 1: 4-Panel Greedy vs GA Comparison (Fitness, Runtime, Hard, Soft)
    chart1_path = charts_dir / "advanced_greedy_vs_ga_comparison.png"
    fig, axes = plt.subplots(2, 2, figsize=(10.5, 7.2))
    fig.suptitle(
        f"Greedy vs Genetic Algorithm ({summary['dataset_name'].title()} Dataset, {summary['num_runs']} GA Runs)",
        fontsize=13, fontweight="bold", color="#1E3A8A",
    )

    panels = [
        (axes[0, 0], "Fitness Score (Higher is Better)", [greedy["fitness_score"], summary["mean_fitness"]], ["#64748B", "#1E3A8A"]),
        (axes[0, 1], "Execution Time (ms)", [greedy["execution_time_ms"], summary["avg_execution_time_ms"]], ["#64748B", "#2563EB"]),
        (axes[1, 0], "Hard Constraint Violations", [greedy["hard_violations"], summary["avg_hard_violations"]], ["#DC2626", "#16A34A"]),
        (axes[1, 1], "Soft Constraint Penalties (Lower is Better)", [greedy["soft_penalties"], summary["avg_soft_penalties"]], ["#D97706", "#0D9488"]),
    ]
    for ax, title, vals, colors in panels:
        bars = ax.bar(["Greedy", "GA (Mean)"], vals, color=colors, width=0.5)
        ax.set_title(title, fontsize=10, fontweight="bold")
        ax.grid(axis="y", linestyle="--", alpha=0.4)
        for bar, val in zip(bars, vals):
            ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + max(vals + [1]) * 0.02, f"{val:.2f}", ha="center", va="bottom", fontsize=9)
    plt.tight_layout(rect=[0, 0, 1, 0.94])
    fig.savefig(chart1_path, dpi=140)
    plt.close(fig)

    # 4. Chart 2: GA Generational Convergence (Best vs Population Avg)
    chart2_path = charts_dir / "advanced_ga_convergence.png"
    fig, ax = plt.subplots(figsize=(9.0, 4.8))
    if history:
        gens = [pt["generation"] for pt in history]
        best_f = [pt["best_fitness"] for pt in history]
        avg_f = [pt["avg_fitness"] for pt in history]
        ax.plot(gens, best_f, label="Best Fitness", color="#1E3A8A", linewidth=2.4)
        ax.plot(gens, avg_f, label="Population Average", color="#94A3B8", linestyle="--", linewidth=1.8)
    ax.set_title(f"GA Fitness Improvement & Population Convergence (Best Seed = {summary['best_run_seed']})", fontsize=11, fontweight="bold")
    ax.set_xlabel("Generation")
    ax.set_ylabel("Fitness Score (0–1000)")
    ax.grid(True, linestyle="--", alpha=0.4)
    ax.legend()
    plt.tight_layout()
    fig.savefig(chart2_path, dpi=140)
    plt.close(fig)

    # 5. Chart 3: Repeated Runs Fitness & Feasibility Rate
    chart3_path = charts_dir / "advanced_repeated_runs.png"
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.5, 4.5))
    seed_labels = [f"Seed {r['seed']}" for r in runs]
    run_fits = [r["fitness_score"] for r in runs]
    bar_colors = ["#1E3A8A" if r["feasible"] else "#DC2626" for r in runs]
    ax1.bar(seed_labels, run_fits, color=bar_colors)
    ax1.axhline(greedy["fitness_score"], color="#64748B", linestyle="--", label=f"Greedy ({greedy['fitness_score']})")
    ax1.set_title("GA Fitness Across Seeds (Blue = Feasible)", fontsize=10, fontweight="bold")
    ax1.set_ylabel("Fitness Score")
    ax1.legend()
    ax1.grid(axis="y", linestyle="--", alpha=0.4)

    feas_pct = summary["feasibility_rate_pct"]
    ax2.bar(["Feasible Runs", "Infeasible Runs"], [feas_pct, round(100.0 - feas_pct, 1)], color=["#16A34A", "#DC2626"], width=0.5)
    ax2.set_ylim(0, 110)
    ax2.set_title(f"Feasibility Rate ({feas_pct}% across {summary['num_runs']} runs)", fontsize=10, fontweight="bold")
    ax2.set_ylabel("Percentage (%)")
    ax2.grid(axis="y", linestyle="--", alpha=0.4)
    plt.tight_layout()
    fig.savefig(chart3_path, dpi=140)
    plt.close(fig)

    return {
        "report_json": str(report_path),
        "best_timetable_csv": str(timetable_path),
        "comparison_chart": str(chart1_path),
        "convergence_chart": str(chart2_path),
        "repeated_runs_chart": str(chart3_path),
    }
