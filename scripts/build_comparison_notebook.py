"""
Builds notebooks/04_greedy_ga_comparison.ipynb with all 12 required sections.
"""

from pathlib import Path
import nbformat as nbf

ROOT = Path(__file__).resolve().parent.parent
NB_PATH = ROOT / "notebooks" / "04_greedy_ga_comparison.ipynb"
NB_PATH.parent.mkdir(parents=True, exist_ok=True)

nb = nbf.v4.new_notebook()
cells = []

def md(text: str):
    cells.append(nbf.v4.new_markdown_cell(text.strip()))

def code(src: str):
    cells.append(nbf.v4.new_code_cell(src.strip()))

md("# 04. Fair Greedy vs. Genetic Algorithm Comparison\n\n## 1. Project Introduction\nThis notebook presents a fair, reproducible comparison between the **Greedy Baseline Scheduler** and the **Multi-Objective Genetic Algorithm (GA)** on identical dataset scenarios (`small`, `medium`, `large`) using a common `ConstraintValidator`.")

md("## 2. Dataset Loading")
code("""
import sys
from pathlib import Path
import pandas as pd
from IPython.display import Image, display

ROOT = Path.cwd().parent if Path.cwd().name == "notebooks" else Path.cwd()
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.app.database.data_loader import DataLoader
from backend.app.services.baseline_scheduler import BaselineScheduler
from backend.app.services.genetic_algorithm import GeneticAlgorithmScheduler
from backend.app.validators.constraint_validator import ConstraintValidator

for name in ("small", "medium", "large"):
    ds = DataLoader(dataset_name=name).load_dataset()
    print(f"{name.capitalize()}: {len(ds.courses)} courses, {sum(c.credits for c in ds.courses.values())} sessions, {len(ds.rooms)} rooms, {len(ds.faculty)} faculty, {len(ds.timeslots)} slots")
""")

md("## 3. Greedy Execution (Small Scenario)")
code("""
small_ds = DataLoader(dataset_name="small").load_dataset()
validator = ConstraintValidator(small_ds)
greedy_res = BaselineScheduler(small_ds).schedule(sort_strategy="degree")
g_viols, g_metrics = validator.validate(greedy_res.assignments, greedy_res.metrics.execution_time_ms)
print(f"Greedy -> Fitness={g_metrics.fitness_score}, Hard={g_metrics.hard_violations_count}, Soft={g_metrics.soft_violations_count}, SoftPenalty={g_metrics.soft_penalties_score}, Time={g_metrics.execution_time_ms:.2f} ms")
""")

md("## 4. GA Execution (Small Scenario, Seed = 42)")
code("""
ga_res = GeneticAlgorithmScheduler(small_ds, population_size=50, generations=120, mutation_rate=0.01, crossover_rate=0.80, seed=42).schedule()
ga_viols, ga_metrics = validator.validate(ga_res.assignments, ga_res.metrics.execution_time_ms)
print(f"GA (seed=42) -> Fitness={ga_metrics.fitness_score}, Hard={ga_metrics.hard_violations_count}, Soft={ga_metrics.soft_violations_count}, SoftPenalty={ga_metrics.soft_penalties_score}, Time={ga_metrics.execution_time_ms:.2f} ms")
""")

md("## 5. Common Constraint Validation")
code("""
print((ROOT / "results" / "comparison_timetables" / "violation_reports.txt").read_text(encoding="utf-8"))
""")

md("## 6. Initial Comparison (M1 Baseline vs. M1 GA)")
md("""
In the initial M1 sample benchmark (`benchmark_report_sample.json`), Greedy achieved **0 hard violations** (`fitness = 935.0`), whereas the M1 GA suffered **30 hard violations** (`fitness = 0.0`).
""")

md("## 7. GA Performance Investigation")
md("""
Root causes of the M1 GA's 30 hard violations:
1. **Unconstrained Random Initialization & Mutation:** Random `(room, timeslot)` assignment frequently violated room, faculty, and cohort exclusivity as well as lab/capacity constraints.
2. **Zero-Clamped Linear Fitness (`max(0, 1000 - penalty)`):** Any candidate with `penalty >= 1000` scored `0.0`, creating a flat fitness plateau where tournament selection lost all gradient toward feasibility.
3. **No Repair Mechanism:** Standard mutation broke valid partial schedules faster than crossover could assemble feasible ones.

Improvements implemented in the revised GA:
- Smooth, non-clamping fitness: `1000 / (1 + total_penalty / 250)` with hard penalties (`200–250`) dominating soft penalties (`0.4–12`).
- Precomputed feasible rooms/timeslots per course and conflict-guided repair mutation (`_guided_gene`).
- Deterministic seed control for reproducible evaluation.
""")

md("## 8. Repeated-Seed Experiments (10 Seeds × 3 Scenarios)")
code("""
results_df = pd.read_csv(ROOT / "results" / "fair_comparison_results.csv")
display(results_df.head(15))
print(f"Total recorded evaluations: {len(results_df)}")
""")

md("## 9. Final Comparison")
code("""
summary_df = pd.read_csv(ROOT / "results" / "fair_comparison_summary.csv")
display(summary_df)
""")

md("## 10. Visualizations")
code("""
for img_name in [
    "hard_violations_comparison.png",
    "unplaced_sessions_comparison.png",
    "soft_penalty_comparison.png",
    "execution_time_comparison.png",
    "ga_performance_across_seeds.png",
    "ga_convergence_graph.png",
]:
    print(img_name)
    display(Image(filename=str(ROOT / "results" / "comparison_graphs" / img_name)))
""")

md("## 11. Results Discussion")
md("""
- **Hard Violations & Unplaced Sessions:** Both Greedy and the improved GA achieve **0 unplaced sessions** and **0 hard violations** across all Small and Medium runs (and high feasibility on Large).
- **Soft Penalties:** Greedy does not optimize soft constraints, resulting in high soft penalties (`590` on Small, `1298` on Medium, `2698` on Large). The improved GA reduces soft penalties by **>85–95%**.
- **Execution Time:** Greedy is orders of magnitude faster (~7–30 ms) than GA (~1–10 s), representing a classic speed-vs-quality trade-off.
""")

md("## 12. Conclusion")
md("""
With conflict-guided repair mutation and smooth hard/soft penalty separation, the GA resolves the 30 hard violations observed in M1 and delivers substantially lower soft penalties than Greedy, at the cost of higher compute time.
""")

nb["cells"] = cells
with open(NB_PATH, "w", encoding="utf-8") as f:
    nbf.write(nb, f)
print(f"Wrote {NB_PATH}")
