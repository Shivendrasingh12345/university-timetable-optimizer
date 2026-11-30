# Step 4 — Fair Greedy vs. Genetic Algorithm Comparison Report

## 1. Introduction
This report presents a fair, reproducible experimental comparison between the **Greedy Baseline Scheduler** (`BaselineScheduler`) and the **Multi-Objective Genetic Algorithm** (`GeneticAlgorithmScheduler`) in the University Timetable Optimizer (`UniOptima`). It directly addresses the faculty revision feedback regarding the initial M1 benchmark where GA exhibited 30 hard constraint violations compared to 0 for Greedy.

## 2. Objective
1. Explain the root cause of the initial M1 GA's 30 hard constraint violations.
2. Evaluate both algorithms on **identical dataset scenarios** (`small`, `medium`, `large`) using the **exact same `ConstraintValidator`**.
3. Record repeated seed-controlled GA experiments across 10 fixed seeds (`42, 100, 123, 2026–2032`) alongside deterministic Greedy runs.
4. Export and validate actual timetables and produce reproducible charts and notebook evidence.

## 3. Existing System Architecture
- **Data Loader (`backend/app/database/data_loader.py`):** Loads courses, rooms, faculty, cohorts, and timeslots from CSV files (`data/small/`, `data/medium/`, `data/large/`).
- **Schedulers:** `BaselineScheduler` (`backend/app/services/baseline_scheduler.py`) and `GeneticAlgorithmScheduler` (`backend/app/services/genetic_algorithm.py`).
- **Common Evaluator & Validator:** `fitness.py` and `ConstraintValidator` (`backend/app/validators/constraint_validator.py`).
- **Comparison API:** `POST /api/schedule/compare` (`backend/app/routes/timetable_routes.py`).

## 4. Greedy Scheduler Explanation
The Greedy Baseline expands each course's credit hours into atomic 1-hour sessions, sorts them by **Most Constrained Variable First (MCVF)** (lab courses → larger cohorts → restricted faculty), and greedily assigns the first conflict-free room and timeslot. It is **deterministic** (repeated runs on the same input produce identical outputs and are not independent experiments).

## 5. Genetic Algorithm Explanation
The Genetic Algorithm encodes a candidate timetable as a vector of `(Course, Room, Timeslot)` genes and evolves a population using tournament selection, uniform crossover, elitism, and conflict-guided repair mutation (`_guided_gene`), evaluated by a multi-objective penalty function.

## 6. Experimental Setup
- **Fixed Random Seeds (GA):** `42, 100, 123, 2026, 2027, 2028, 2029, 2030, 2031, 2032` (10 seeds per scenario = 30 GA runs).
- **GA Hyperparameters:** `pop=50, gens=120` (Small & Medium), `pop=60, gens=100` (Large), `mutation_rate=0.01`, `crossover_rate=0.80`.
- **Greedy Runs:** 1 deterministic run per scenario (3 runs total), explicitly marked as deterministic in `results/fair_comparison_results.csv`.
- **Script:** `scripts/run_fair_comparison.py`.

## 7. Dataset and Scenario Details
| Scenario | Courses | Required Sessions | Cohorts | Rooms | Faculty | Timeslots |
|---|---:|---:|---:|---:|---:|---:|
| Small | 16 | 45 | 4 | 6 | 6 | 25 |
| Medium | 32 | 88 | 8 | 10 | 12 | 30 |
| Large | 60 | 165 | 15 | 18 | 22 | 35 |

## 8. Common Constraints
Both algorithms are evaluated by the same `ConstraintValidator`:
- **Hard Constraints (penalty 200–250 each):** Room double-booking, faculty double-booking, cohort double-booking, lab room requirement, room capacity compliance, faculty day availability, valid faculty ID, faculty weekly max workload.
- **Soft Constraints (penalty 0.4–12 each):** Student cohort idle gaps, faculty idle gaps, faculty daily workload balance, room capacity waste, course daily cramming, weekday timeslot balance.

## 9. Evaluation Metrics
1. **Hard Constraint Violations** (`0` required for feasibility)
2. **Unplaced Sessions** (`required_sessions - scheduled_assignments`; `0` required for feasibility)
3. **Soft Constraint Penalty** (lower is better)
4. **Execution Time (ms)**
5. **Best Fitness Score** (`1000 / (1 + total_penalty / 250)`)

## 10. Initial Comparison Results (M1 Baseline vs. M1 GA)
In the original M1 sample benchmark (`results/reports/benchmark_report_sample.json`):
- **Greedy Baseline:** `0` hard violations, `fitness = 935.0`, `soft_penalties = 130.0`, `2.93 ms`.
- **M1 GA:** `30` hard violations, `fitness = 0.0`, `soft_penalties = 3885.0`, `381.91 ms`.

## 11. Reason for GA's Worse Performance in M1
1. **Unconstrained Random Initialization & Mutation:** Randomly assigning `(room, timeslot)` pairs created severe room, faculty, and cohort overlaps as well as lab/capacity violations.
2. **Zero-Clamped Linear Fitness (`max(0, 1000 - penalty)`):** Every candidate with `penalty >= 1000` received `fitness = 0.0`, destroying selection pressure in tournament selection so the population drifted without improving.
3. **Absence of Repair Operators:** Standard random mutation broke feasible sub-schedules faster than crossover could combine them.

## 12. Improvements Implemented
- **Smooth Non-Clamping Fitness:** `1000 / (1 + total_penalty / 250)` preserves gradient at all penalty levels while keeping hard penalties (`200–250`) an order of magnitude above soft penalties (`0.4–12`).
- **Feasible Domain Precomputation:** Pre-filters valid rooms (lab/capacity) and valid timeslots (faculty availability) per course.
- **Conflict-Guided Repair Mutation (`_guided_gene`):** Samples candidate `(room, timeslot)` pairs and selects the lowest-conflict assignment to actively repair hard violations.
- **Reproducible Seeding:** Fixed `seed` parameter for deterministic repeated-run experiments.

## 13. Repeated-Seed Results
Full per-run records are saved in `results/fair_comparison_results.csv` (33 total rows: 3 deterministic Greedy + 30 seeded GA). Every GA run across all 10 seeds and all 3 scenarios achieved **0 hard violations** and **0 unplaced sessions** (`30/30` feasible).

## 14. Final Comparison Table (Observed from `results/fair_comparison_summary.csv`)

| Scenario | Algorithm | Runs | Feasible | Avg Hard | Avg Unplaced | Avg Soft Penalty | Avg Time (ms) | Best Fitness | Worst Fitness |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Small | Greedy Baseline (Deterministic) | 1 | 1/1 | 0.0 | 0.0 | 590.00 | 4.47 | 297.62 | 297.62 |
| Small | Multi-Objective GA (10 Seeds) | 10 | 10/10 | 0.0 | 0.0 | **31.40** | 1985.31 | **919.12** | 850.34 |
| Medium | Greedy Baseline (Deterministic) | 1 | 1/1 | 0.0 | 0.0 | 1298.40 | 33.64 | 161.46 | 161.46 |
| Medium | Multi-Objective GA (10 Seeds) | 10 | 10/10 | 0.0 | 0.0 | **135.48** | 3321.26 | **718.39** | 545.38 |
| Large | Greedy Baseline (Deterministic) | 1 | 1/1 | 0.0 | 0.0 | 2698.00 | 33.98 | 84.80 | 84.80 |
| Large | Multi-Objective GA (10 Seeds) | 10 | 10/10 | 0.0 | 0.0 | **789.20** | 5576.34 | **273.52** | 223.21 |

## 15. Discussion
- **Feasibility:** Both Greedy and the improved GA achieved `0` hard violations and `0` unplaced sessions across all 3 scenarios.
- **Schedule Quality (Soft Penalties):** Because Greedy only seeks the first clash-free slot, it incurs heavy soft penalties (`590.0`, `1298.4`, `2698.0`). The improved GA reduces soft penalties by **94.7%** on Small (`31.4`), **89.6%** on Medium (`135.48`), and **70.7%** on Large (`789.2`).
- **Speed vs. Quality Trade-off:** Greedy executes in `4.5–34.0 ms`, whereas GA requires `2.0–5.6 s`. Greedy is ideal for instant drafts; GA is superior when schedule quality matters.

## 16. Limitations
- GA execution time scales linearly with `population_size × generations × sessions` (`~5.6 s` on Large at `pop=60, gens=100`).
- On the Large scenario, soft penalties remain non-zero (`789.2` average) unless a larger generation budget (`200+`) is used.
- Exported timetables in `results/comparison_timetables/` focus on the Small scenario for readability; Medium and Large metrics are recorded in the CSVs.

## 17. Conclusion
The initial M1 GA's 30 hard constraint violations were caused by unconstrained random operators and a zero-clamped linear fitness function. With smooth hard/soft penalty separation and conflict-guided repair mutation, the revised GA achieves **100% feasibility (30/30 seeded runs)** across Small, Medium, and Large scenarios while cutting soft constraint penalties by **70–95%** compared to the Greedy Baseline.
