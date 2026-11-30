# M2 Implementation — University Timetable Optimizer

## Overview

Milestone 2 extends the M1 Greedy Scheduler with a **multi-objective Genetic Algorithm**, a full GA hyperparameter experiment suite, and a redesigned Product V2 frontend dashboard.

---

## M2 Task 1: Multi-Objective Constraint Optimization

### Architecture Changes

The fitness evaluation pipeline was completely restructured to separate **hard constraints** (physical feasibility) from **soft constraints** (quality preferences), using penalty-based scoring with an asymmetric penalty scale to ensure feasible schedules always dominate infeasible ones.

```
fitness.py
├── FitnessWeights         — Configurable penalty weights dataclass
├── evaluate_hard_constraints()  — 7 hard constraint checks
├── evaluate_soft_constraints()  — 6 quality objective checks
├── penalty_to_fitness()   — Smooth 0–1000 conversion
├── evaluate_detailed_fitness()  — Full FitnessBreakdown result
└── evaluate_schedule_fitness()  — Backward-compatible API
```

### Hard Constraints (High Penalty ≥ 200)

| Constraint | Penalty Weight | Description |
|---|---|---|
| Room conflict | 250 | Two sessions in same room at same time |
| Faculty conflict | 250 | Same faculty member in two rooms at once |
| Cohort conflict | 250 | Same student group in two classes at once |
| Lab mismatch | 200 | Lab course assigned to non-lab room |
| Capacity deficit | 200 | Room too small for student cohort |
| Faculty unavailable | 200 | Scheduled on day faculty cannot teach |
| Faculty overload | 200 | Weekly hours exceed faculty maximum |

### Soft Constraints (Quality Objectives, Low Penalty)

| Objective | Penalty Weight | Description |
|---|---|---|
| Cohort gap minimization | 12/hour | Idle periods in a cohort's day schedule |
| Faculty gap minimization | 8/hour | Idle periods in a faculty member's day |
| Faculty workload balance | 8–12 | Teaching hours distributed evenly across days |
| Room capacity fit | 0.4/seat | Excessive unused seats (above 5-seat buffer) |
| Course distribution | 10 | Same course scheduled twice on the same day |
| Timeslot utilization | 4 | Imbalanced session distribution across weekdays |

### Fitness Score Formula

$$\text{fitness} = \frac{1000}{1 + \text{total\_penalty} / 250}$$

This smooth, strictly decreasing function ensures:
- A conflict-free schedule scores **1000** (maximum)
- Selection pressure is maintained even on large penalty values (no zero-clamping)
- Hard constraint violations dominate soft violations in relative importance (10× higher penalty weights)

### Improved Genetic Algorithm

**File:** `backend/app/services/genetic_algorithm.py`

Key improvements in M2:

1. **Conflict-Guided Mutation** (`_guided_gene()`): When a gene is selected for mutation, the algorithm samples `k` candidate room/timeslot combinations and picks the one with the lowest conflict cost (conflict-aware repair rather than pure random mutation). This targets constraint violations directly.

2. **Precomputed Course Feasibility**: For each course, valid rooms (by lab type and capacity) and valid timeslots (by faculty availability) are pre-sorted at initialization, reducing wasted evaluations.

3. **Seed Reproducibility**: Accepts a `seed` parameter so experiments are deterministic and reproducible.

4. **Richer Convergence History**: Each generation records `best_fitness`, `avg_fitness`, `hard_violations`, `soft_violations`, and `soft_penalties` for analysis.

5. **Tournament Selection + Uniform Crossover + Adaptive Mutation**: Combines proven evolutionary operators with the new guided repair mutation.

---

## M2 Task 2: GA Experiment Suite

### Experiment Design

**81 configurations** covering all parameter combinations:

- Population sizes: `[20, 50, 100]`
- Generations: `[50, 100, 200]`
- Mutation rates: `[0.01, 0.05, 0.10]`
- Crossover rates: `[0.70, 0.80, 0.90]`

**3 datasets:** Small, Medium, Large → **243 total runs**, each with fixed seed=42.

### Dataset Characteristics

| Dataset | Courses | Sessions | Cohorts | Rooms | Faculty | Timeslots |
|---|---|---|---|---|---|---|
| Small | 16 | ~45 | 4 | 6 | 6 | 25 |
| Medium | 32 | ~88 | 8 | 10 | 12 | 30 |
| Large | 60 | ~165 | 15 | 18 | 22 | 35 |

### Measured Metrics

- Execution time (ms)
- Final fitness score (0–1000)
- Hard constraint violations
- Soft constraint violations
- Soft penalty score
- Room utilization %
- Initial best fitness (generation 0)
- Fitness gain over baseline
- Generation at 95% convergence

### Output Files

```
experiments/
  small_dataset_results.csv    — 81 rows for small dataset
  medium_dataset_results.csv   — 81 rows for medium dataset
  large_dataset_results.csv    — 81 rows for large dataset
  ga_comparison.csv            — Baseline vs Best GA vs Mean GA per dataset

results/charts/
  convergence_comparison.png   — Mean fitness vs generations across datasets
  ga_parameter_impact.png      — 2×2 sensitivity grid for all 4 parameters
  dataset_scaling_comparison.png — Baseline vs GA fitness and soft penalty bars
  runtime_vs_fitness_tradeoff.png — Scatter plot of time vs fitness for all 243 runs
```

### Key Findings

- **Low mutation rate (0.01) with 200 generations** consistently produces the best fitness across Small (`961.54`), Medium (`854.99`), and Large (`412.54`) datasets
- **Higher population sizes (`pop=100`)** improve quality on the Medium and Large datasets where the search space is significantly larger
- **100.0% of Small and Medium runs (162/162) and 93.8% of Large runs (76/81)** achieved `hard_violations = 0`, confirming the guided mutation repair mechanism is effective
- The GA achieves **+223% to +429% improvement** in fitness score over the Greedy Baseline across all dataset sizes
- On large datasets, the baseline still achieves 0 hard violations (Greedy Scheduler is robust), but GA reduces soft penalties from `2698.0` down to `356.0` (-86.8%)

---

## M2 Task 3: Product V2 Frontend

### New Features

#### Dataset Switcher
- Dropdown to switch between Small, Medium, and Large datasets
- Custom CSV upload form for user datasets
- Displays dataset statistics (courses, sessions, faculty, rooms)

#### Perspective Views
- **Master View**: Full timetable grid (all sessions)
- **Faculty View**: Sessions grouped by faculty member
- **Room View**: Sessions grouped by room
- **Cohort View**: Sessions grouped by student cohort

#### Conflict Detection Panel
- Inline display of all constraint violations
- Color-coded by severity (hard = red, soft = amber)
- Summary counts: total violations, hard violations, soft violations

#### Objective Breakdown Bars
- Visual bar chart for each soft objective penalty
- Shows relative contribution of each quality dimension to the total fitness score

#### Experiment Analytics Table
- Loads `experiments/ga_comparison.csv` via `/api/experiments`
- Displays best configuration per dataset
- Color-highlights the winning configuration

#### CSV Export
- One-click download of the current timetable as a CSV file
- Filename includes the dataset name and timestamp

### API Endpoints Added/Updated

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/datasets` | List all available datasets |
| POST | `/api/datasets/select` | Switch active dataset |
| POST | `/api/datasets/upload` | Upload custom CSV files |
| GET | `/api/data?dataset=<name>` | Get dataset with validation |
| GET | `/api/experiments` | Load experiment CSV results |
| POST | `/api/schedule/genetic` | Run GA with seed + dataset_name |
| POST | `/api/validate?dataset=<name>` | Validate dataset constraints |
| GET | `/api/export/csv` | Download timetable CSV |

---

## M2 Task 4: Testing

### Test File

`backend/tests/test_m2_features.py` — 5 new M2-specific tests:

1. `test_hard_vs_soft_penalty_separation` — Verifies hard penalties are ≥10× soft penalty weights
2. `test_soft_objectives_faculty_balance_and_capacity` — Validates soft constraint scoring logic
3. `test_ga_seed_reproducibility_and_quality` — Confirms two GA runs with same seed produce identical results
4. `test_benchmark_datasets_validate` — Checks all 3 datasets load without validation errors
5. `test_api_m2_datasets_and_validation` — Tests the new API endpoints via TestClient

### Running Tests

```bash
# From project root
.\.venv\Scripts\python.exe -m pytest -c config/pytest.ini -v -k "not api"

# Full suite (including API tests - may need longer timeout)
.\.venv\Scripts\python.exe -m pytest -c config/pytest.ini -v
```

---

## Deployment

### Local Development

```bash
# Install dependencies
.\.venv\Scripts\pip.exe install -r config/requirements.txt

# Start backend server
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --reload --host 127.0.0.1 --port 8000
```

Then open: `http://127.0.0.1:8000/static/index.html`

### Docker

```bash
docker build -t university-timetable-optimizer .
docker run -p 8000:8000 university-timetable-optimizer
```

### Render.com (Cloud)

The included `render.yaml` configures a free-tier web service. Push to GitHub and connect at [render.com](https://render.com).

---

## File Change Summary

### Modified Files

| File | Change |
|---|---|
| `backend/app/services/fitness.py` | Complete rewrite — multi-objective evaluation |
| `backend/app/services/genetic_algorithm.py` | Enhanced — conflict-guided mutation, seed support |
| `backend/app/validators/constraint_validator.py` | Rewritten — detailed violation objects |
| `backend/app/routes/timetable_routes.py` | Rewritten — new API endpoints, session state |
| `backend/app/models/timetable_models.py` | Extended — added M2 metrics fields |
| `backend/app/schemas/timetable_schemas.py` | Extended — M2 schema fields |
| `backend/app/database/data_loader.py` | Extended — multi-dataset, CSV upload |
| `frontend/index.html` | Complete rewrite — Product V2 dashboard |
| `frontend/js/app.js` | Complete rewrite — perspective views, experiments |
| `frontend/css/style.css` | Extended — V2 component styles |

### New Files

| File | Purpose |
|---|---|
| `scripts/generate_datasets.py` | Generates Small/Medium/Large datasets |
| `scripts/run_experiments.py` | Full 243-run experiment suite |
| `data/small/` | Small dataset CSVs |
| `data/medium/` | Medium dataset CSVs |
| `data/large/` | Large dataset CSVs |
| `experiments/*.csv` | Experiment results |
| `results/charts/*.png` | Performance charts |
| `backend/tests/test_m2_features.py` | M2 tests |
| `Dockerfile` | Container build |
| `render.yaml` | Render.com deployment config |
| `docs/m2_implementation.md` | This file |
| `docs/experiment_report.md` | Experiment analysis |
| `docs/final_report.md` | Complete M2 summary |
| `evidence/` | Evidence structure |
