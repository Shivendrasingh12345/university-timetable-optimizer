"""
Step 4: Fair Greedy vs. Multi-Objective GA Comparison with Repeated-Seed Experiments.

Evaluates BaselineScheduler (Greedy) and GeneticAlgorithmScheduler (GA) on
identical dataset scenarios (small, medium, large) using the exact same
ConstraintValidator, across 10 fixed random seeds for GA.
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
SCENARIOS = ["small", "medium", "large"]

RESULTS_DIR = ROOT / "results"
TIMETABLES_DIR = RESULTS_DIR / "comparison_timetables"
GRAPHS_DIR = RESULTS_DIR / "comparison_graphs"


def export_timetable_csv(assignments, dataset, out_path: Path):
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=["Course ID", "Course Name", "Faculty", "Cohort", "Room", "Day", "Time Slot"],
        )
        writer.writeheader()
        for a in sorted(assignments, key=lambda x: (x.day, x.start_time, x.cohort_id)):
            fac = dataset.faculty.get(a.faculty_id)
            fac_str = f"{fac.name} ({a.faculty_id})" if fac else a.faculty_id
            writer.writerow({
                "Course ID": a.course_id,
                "Course Name": a.course_name,
                "Faculty": fac_str,
                "Cohort": a.cohort_id,
                "Room": a.room_id,
                "Day": a.day,
                "Time Slot": f"{a.start_time}-{a.end_time}",
            })


def evaluate_schedule(assignments, dataset, exec_time_ms: float):
    validator = ConstraintValidator(dataset)
    violations, metrics = validator.validate(assignments, exec_time_ms)
    required = sum(c.credits for c in dataset.courses.values())
    unplaced = max(0, required - len(assignments))
    feasible = (metrics.hard_violations_count == 0) and (unplaced == 0)
    return violations, metrics, unplaced, feasible


def main():
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    TIMETABLES_DIR.mkdir(parents=True, exist_ok=True)
    GRAPHS_DIR.mkdir(parents=True, exist_ok=True)

    all_rows: List[Dict] = []
    summary_rows: List[Dict] = []
    violation_report_lines: List[str] = [
        "Step 4 Fair Comparison — Common Constraint Validator Report",
        "===========================================================",
        "",
    ]

    convergence_traces: Dict[str, List[Dict]] = {}
    small_ga_rows: List[Dict] = []

    for scenario in SCENARIOS:
        dataset = DataLoader(dataset_name=scenario).load_dataset()

        # 1. Deterministic Greedy Baseline
        greedy_res = BaselineScheduler(dataset).schedule(sort_strategy="degree")
        g_viol, g_metrics, g_unplaced, g_feasible = evaluate_schedule(
            greedy_res.assignments, dataset, greedy_res.metrics.execution_time_ms
        )
        greedy_row = {
            "random_seed": "deterministic",
            "scenario_id": scenario,
            "algorithm": "Greedy Baseline",
            "hard_violations": g_metrics.hard_violations_count,
            "unplaced_sessions": g_unplaced,
            "soft_penalty": g_metrics.soft_penalties_score,
            "soft_violations": g_metrics.soft_violations_count,
            "best_fitness": g_metrics.fitness_score,
            "execution_time_ms": round(g_metrics.execution_time_ms, 2),
            "feasible": g_feasible,
            "notes": "Deterministic heuristic (repeated identical runs are not independent experiments)",
        }
        all_rows.append(greedy_row)

        summary_rows.append({
            "scenario_id": scenario,
            "algorithm": "Greedy Baseline (Deterministic)",
            "total_runs": 1,
            "feasible_runs": 1 if g_feasible else 0,
            "infeasible_runs": 0 if g_feasible else 1,
            "avg_hard_violations": float(g_metrics.hard_violations_count),
            "avg_unplaced_sessions": float(g_unplaced),
            "avg_soft_penalty": g_metrics.soft_penalties_score,
            "avg_execution_time_ms": round(g_metrics.execution_time_ms, 2),
            "best_fitness": g_metrics.fitness_score,
            "worst_fitness": g_metrics.fitness_score,
        })

        # 2. Multi-Objective GA across 10 fixed seeds
        ga_pop = 50 if scenario != "large" else 60
        ga_gens = 120 if scenario != "large" else 100
        scenario_ga_rows: List[Dict] = []
        best_overall_res = None
        best_overall_seed = None
        best_feasible_res = None
        best_feasible_seed = None

        for seed in SEEDS:
            ga = GeneticAlgorithmScheduler(
                dataset=dataset,
                population_size=ga_pop,
                generations=ga_gens,
                mutation_rate=0.01,
                crossover_rate=0.80,
                seed=seed,
            )
            res = ga.schedule()
            viol, metrics, unplaced, feasible = evaluate_schedule(
                res.assignments, dataset, res.metrics.execution_time_ms
            )
            row = {
                "random_seed": str(seed),
                "scenario_id": scenario,
                "algorithm": "Multi-Objective GA",
                "hard_violations": metrics.hard_violations_count,
                "unplaced_sessions": unplaced,
                "soft_penalty": metrics.soft_penalties_score,
                "soft_violations": metrics.soft_violations_count,
                "best_fitness": metrics.fitness_score,
                "execution_time_ms": round(metrics.execution_time_ms, 2),
                "feasible": feasible,
                "notes": f"pop={ga_pop}, gens={ga_gens}, mut=0.01, cross=0.80",
            }
            all_rows.append(row)
            scenario_ga_rows.append(row)

            if seed == 42:
                convergence_traces[scenario] = res.convergence_history

            if best_overall_res is None or (metrics.hard_violations_count, unplaced, -metrics.fitness_score) < (
                best_overall_res[1].hard_violations_count, best_overall_res[2], -best_overall_res[1].fitness_score
            ):
                best_overall_res = (res, metrics, unplaced, feasible, viol)
                best_overall_seed = seed

            if feasible and (best_feasible_res is None or metrics.fitness_score > best_feasible_res[1].fitness_score):
                best_feasible_res = (res, metrics, unplaced, feasible, viol)
                best_feasible_seed = seed

        if scenario == "small":
            small_ga_rows = scenario_ga_rows
            export_timetable_csv(greedy_res.assignments, dataset, TIMETABLES_DIR / "greedy_timetable.csv")
            if best_overall_res is not None:
                export_timetable_csv(best_overall_res[0].assignments, dataset, TIMETABLES_DIR / "best_overall_ga_timetable.csv")
            if best_feasible_res is not None:
                export_timetable_csv(best_feasible_res[0].assignments, dataset, TIMETABLES_DIR / "best_feasible_ga_timetable.csv")

            # Add detailed violation breakdown for exported small timetables
            for label, viols, m, unp, feas in [
                ("Greedy Timetable (small)", g_viol, g_metrics, g_unplaced, g_feasible),
                (f"Best Overall GA Timetable (small, seed={best_overall_seed})", best_overall_res[4], best_overall_res[1], best_overall_res[2], best_overall_res[3]),
                (f"Best Feasible GA Timetable (small, seed={best_feasible_seed})", best_feasible_res[4], best_feasible_res[1], best_feasible_res[2], best_feasible_res[3]),
            ]:
                status = "FEASIBLE" if feas else "INFEASIBLE"
                violation_report_lines.append(f"[{status}] {label}")
                violation_report_lines.append(
                    f"  Hard Violations: {m.hard_violations_count} | Unplaced: {unp} | Soft Violations: {m.soft_violations_count} | Soft Penalty: {m.soft_penalties_score} | Fitness: {m.fitness_score}"
                )
                counts = Counter((v.violation_type, v.code) for v in viols)
                if counts:
                    for (vt, code), cnt in sorted(counts.items()):
                        violation_report_lines.append(f"    - {vt} / {code}: {cnt}")
                else:
                    violation_report_lines.append("    - No constraint violations detected.")
                violation_report_lines.append("")

        feas_cnt = sum(1 for r in scenario_ga_rows if r["feasible"])
        summary_rows.append({
            "scenario_id": scenario,
            "algorithm": "Multi-Objective GA (10 Seeds)",
            "total_runs": len(scenario_ga_rows),
            "feasible_runs": feas_cnt,
            "infeasible_runs": len(scenario_ga_rows) - feas_cnt,
            "avg_hard_violations": round(sum(r["hard_violations"] for r in scenario_ga_rows) / len(scenario_ga_rows), 2),
            "avg_unplaced_sessions": round(sum(r["unplaced_sessions"] for r in scenario_ga_rows) / len(scenario_ga_rows), 2),
            "avg_soft_penalty": round(sum(r["soft_penalty"] for r in scenario_ga_rows) / len(scenario_ga_rows), 2),
            "avg_execution_time_ms": round(sum(r["execution_time_ms"] for r in scenario_ga_rows) / len(scenario_ga_rows), 2),
            "best_fitness": max(r["best_fitness"] for r in scenario_ga_rows),
            "worst_fitness": min(r["best_fitness"] for r in scenario_ga_rows),
        })
        print(f"[{scenario}] Greedy fit={g_metrics.fitness_score} (hard={g_metrics.hard_violations_count}) | GA mean fit={round(sum(r['best_fitness'] for r in scenario_ga_rows)/len(scenario_ga_rows), 2)} (feasible={feas_cnt}/10)", flush=True)

    # Save CSVs
    with open(RESULTS_DIR / "fair_comparison_results.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(all_rows[0].keys()))
        writer.writeheader()
        writer.writerows(all_rows)

    with open(RESULTS_DIR / "fair_comparison_summary.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(summary_rows[0].keys()))
        writer.writeheader()
        writer.writerows(summary_rows)

    (TIMETABLES_DIR / "violation_reports.txt").write_text("\n".join(violation_report_lines), encoding="utf-8")

    # Generate all 6 required graphs
    plt.style.use("dark_background")
    x = list(range(len(SCENARIOS)))
    width = 0.35

    greedy_by_s = {r["scenario_id"]: r for r in summary_rows if "Greedy" in r["algorithm"]}
    ga_by_s = {r["scenario_id"]: r for r in summary_rows if "GA" in r["algorithm"]}

    def bar_pair(metric_key, ylabel, title, filename):
        fig, ax = plt.subplots(figsize=(8, 4.8), dpi=150)
        g_vals = [greedy_by_s[s][metric_key] for s in SCENARIOS]
        ga_vals = [ga_by_s[s][metric_key] for s in SCENARIOS]
        ax.bar([i - width / 2 for i in x], g_vals, width=width, label="Greedy Baseline", color="#F43F5E")
        ax.bar([i + width / 2 for i in x], ga_vals, width=width, label="Multi-Objective GA (Mean)", color="#10B981")
        ax.set_xticks(x)
        ax.set_xticklabels([s.capitalize() for s in SCENARIOS])
        ax.set_ylabel(ylabel)
        ax.set_title(title, fontsize=12, fontweight="bold")
        ax.grid(axis="y", alpha=0.2)
        ax.legend()
        fig.tight_layout()
        fig.savefig(GRAPHS_DIR / filename, dpi=150)
        plt.close(fig)

    bar_pair("avg_hard_violations", "Average Hard Violations", "Hard Violations: Greedy vs GA", "hard_violations_comparison.png")
    bar_pair("avg_unplaced_sessions", "Average Unplaced Sessions", "Unplaced Sessions: Greedy vs GA", "unplaced_sessions_comparison.png")
    bar_pair("avg_soft_penalty", "Average Soft Penalty (Lower is Better)", "Soft Penalty Comparison: Greedy vs GA", "soft_penalty_comparison.png")
    bar_pair("avg_execution_time_ms", "Execution Time (ms)", "Execution Time Comparison: Greedy vs GA", "execution_time_comparison.png")

    # 5. GA Performance across seeds (Small)
    fig, ax = plt.subplots(figsize=(10, 4.8), dpi=150)
    ax.bar([r["random_seed"] for r in small_ga_rows], [r["best_fitness"] for r in small_ga_rows], color="#6366F1", label="GA Fitness (Small)")
    ax.axhline(greedy_by_s["small"]["best_fitness"], color="#F43F5E", linestyle="--", linewidth=2, label=f"Greedy Baseline ({greedy_by_s['small']['best_fitness']})")
    ax.set_title("GA Performance Across 10 Fixed Random Seeds (Small Scenario)", fontsize=12, fontweight="bold")
    ax.set_xlabel("Random Seed")
    ax.set_ylabel("Fitness Score (0 - 1000)")
    ax.set_ylim(0, 1050)
    ax.grid(axis="y", alpha=0.2)
    ax.legend()
    fig.tight_layout()
    fig.savefig(GRAPHS_DIR / "ga_performance_across_seeds.png", dpi=150)
    plt.close(fig)

    # 6. GA Convergence Graph (seed=42 across scenarios)
    fig, ax = plt.subplots(figsize=(10, 4.8), dpi=150)
    colors = {"small": "#10B981", "medium": "#6366F1", "large": "#F59E0B"}
    for s in SCENARIOS:
        hist = convergence_traces.get(s, [])
        ax.plot([p["generation"] for p in hist], [p["best_fitness"] for p in hist], label=f"{s.capitalize()} (seed=42)", color=colors[s], linewidth=2.2)
    ax.set_title("GA Convergence Graph Across Dataset Scenarios (Seed = 42)", fontsize=12, fontweight="bold")
    ax.set_xlabel("Generation")
    ax.set_ylabel("Best Fitness Score")
    ax.set_ylim(0, 1020)
    ax.grid(alpha=0.2)
    ax.legend()
    fig.tight_layout()
    fig.savefig(GRAPHS_DIR / "ga_convergence_graph.png", dpi=150)
    plt.close(fig)

    print("Saved fair_comparison_results.csv, fair_comparison_summary.csv, timetables, and 6 graphs.", flush=True)


if __name__ == "__main__":
    main()
