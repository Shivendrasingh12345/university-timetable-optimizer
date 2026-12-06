# Step 2: Scenario & Benchmark Dataset Generation Guide

This guide documents all **five original Step 2 scenarios** (`data/scenarios/`) and **three benchmark dataset sizes** (`data/small/`, `data/medium/`, `data/large/`), including their purpose, entity counts, generation methodology, fixed random seeds, input constraints, expected validation outcomes, and exact reproduction commands.

---

## 1. Input CSV Schema & Constraints

Every scenario and benchmark dataset consists of five UTF-8 CSV files validated strictly by `DataLoader` (`backend/app/database/data_loader.py`):

| File | Required Columns | Key Integrity Constraints |
|---|---|---|
| `cohorts.csv` | `cohort_id`, `cohort_name`, `size`, `department` | Unique non-empty `cohort_id`; non-empty `cohort_name` and `department`; integer `size > 0` |
| `rooms.csv` | `room_id`, `room_name`, `capacity`, `is_lab`, `building` | Unique non-empty `room_id`; non-empty `room_name` and `building`; integer `capacity > 0`; boolean `is_lab` (`true`/`false`) |
| `faculty.csv` | `faculty_id`, `name`, `department`, `max_hours_per_week`, `available_days` | Unique non-empty `faculty_id`; non-empty `name` and `department`; integer `max_hours_per_week > 0`; semicolon-separated `available_days` overlapping scheduled timeslot days |
| `timeslots.csv` | `timeslot_id`, `day`, `start_time`, `end_time`, `slot_index` | Unique non-empty `timeslot_id`; non-empty `day`; `start_time < end_time`; integer `slot_index` |
| `courses.csv` | `course_id`, `course_name`, `cohort_id`, `faculty_id`, `credits`, `requires_lab` | Unique non-empty `course_id`; non-empty `course_name`; integer `credits > 0`; boolean `requires_lab`; `cohort_id` must exist in `cohorts.csv`; `faculty_id` must exist in `faculty.csv`; at least one room must satisfy `capacity >= cohort.size` and lab requirement; total assigned faculty credits `<= max_hours_per_week`; total sessions `<= len(rooms) * len(timeslots)` |

---

## 2. Five Original Step 2 Scenarios (`data/scenarios/`)

Generated programmatically by `backend/app/services/scenario_generator.py` using Python's `random.Random(seed)` with fixed per-scenario seeds (`base_seed + index`, default `base_seed = 42`). Each scenario writes its 5 CSV files plus a `metadata.json` manifest recording its exact seed.

### Summary Table

| Scenario Name | Purpose / Category | Courses (Sessions) | Faculty | Rooms | Cohorts | Time Slots | Generation Method | Random Seed | Input Constraints | Expected Validation Result |
|---|---|---:|---:|---:|---:|---:|---|---|---|---|
| `small_feasible` | **Small & Simple** — Baseline sanity check for scheduling and constraint checks | 4 (8) | 2 | 3 (2 halls, 1 lab) | 2 | 10 (2 days × 5) | Seeded `ScenarioSpec` generator (`scenario_generator.py`) | `42` | Cohort size 35–45, room capacity 50–65, 2 credits/course, 1 lab/cohort, max 18 hrs/wk | `VALID_FEASIBLE` (0 data errors, 0 hard violations) |
| `typical_feasible` | **Typical / Normal** — Standard single-department weekly load | 9 (18) | 4 | 5 (4 halls, 1 lab) | 3 | 20 (4 days × 5) | Seeded `ScenarioSpec` generator (`scenario_generator.py`) | `43` | Cohort size 45–60, room capacity 60–80, 2 credits/course, 1 lab/cohort, max 18 hrs/wk | `VALID_FEASIBLE` (0 data errors, 0 hard violations) |
| `large_feasible` | **Large Scale** — Higher contention across 5 cohorts and full 5-day week | 15 (30) | 6 | 7 (6 halls, 1 lab) | 5 | 30 (5 days × 6) | Seeded `ScenarioSpec` generator (`scenario_generator.py`) | `44` | Cohort size 40–65, room capacity 65–90, 2 credits/course, 1 lab/cohort, max 18 hrs/wk | `VALID_FEASIBLE` (0 data errors, 0 hard violations) |
| `edge_tight_capacity` | **Boundary / Edge Case** — Zero capacity slack (`cohort.size == room.capacity == 50`) | 4 (8) | 2 | 3 (2 halls, 1 lab) | 2 | 12 (3 days × 4) | Seeded `ScenarioSpec` generator (`scenario_generator.py`) | `45` | Cohort size fixed at 50, room capacity fixed at 50, 2 credits/course, 1 lab/cohort | `VALID_FEASIBLE` (0 data errors, 0 hard violations) |
| `invalid_capacity_and_lab` | **Intentionally Invalid** — Negative feasibility test verifying capacity and lab rejection | 4 (8) | 2 | 3 (0 labs) | 2 | 10 (2 days × 5) | Seeded `ScenarioSpec` generator with `force_invalid="capacity_and_lab"` | `46` | Cohort size 90 exceeds all room capacities (35–40); 2 courses require labs while `include_labs=False` | `REJECTED_INVALID` (4 data-loader errors; 12 hard violations: `CAPACITY_DEFICIT`, `LAB_REQUIRED`) |

### Exact Commands to Reproduce Each Original Scenario

Generate all 5 scenarios (seeds `42`–`46`) and refresh `results/reports/step2_data_quality_report.md` and `results/reports/step2_scenario_summary.csv`:

```bash
python -m backend.app.services.scenario_generator --seed 42
```

Reproduce any single scenario individually with its exact seed:

```bash
# 1. small_feasible (seed 42)
python -m backend.app.services.scenario_generator --scenario small_feasible --seed 42

# 2. typical_feasible (seed 43)
python -m backend.app.services.scenario_generator --scenario typical_feasible --seed 43

# 3. large_feasible (seed 44)
python -m backend.app.services.scenario_generator --scenario large_feasible --seed 44

# 4. edge_tight_capacity (seed 45)
python -m backend.app.services.scenario_generator --scenario edge_tight_capacity --seed 45

# 5. invalid_capacity_and_lab (seed 46)
python -m backend.app.services.scenario_generator --scenario invalid_capacity_and_lab --seed 46
```

---

## 3. Three Benchmark Dataset Sizes (`data/small/`, `data/medium/`, `data/large/`)

Generated deterministically by `scripts/generate_datasets.py` to support multi-scale benchmarking of the Greedy Baseline, Multi-Objective Genetic Algorithm, and seeded evaluation experiments.

### Summary Table

| Benchmark Size | Purpose / Category | Courses (Sessions) | Faculty | Rooms | Cohorts | Time Slots | Generation Method | Random Seed | Input Constraints | Expected Validation Result |
|---|---|---:|---:|---:|---:|---:|---|---|---|---|
| `small` | **Small Benchmark** — Mirrors canonical root dataset (`data/*.csv`) for rapid testing and baseline calibration | 16 (45) | 6 | 6 (4 classrooms/halls, 2 labs) | 4 | 25 (5 days × 5) | Deterministic copy from `data/*.csv` (`build_small_dataset`) | Deterministic (`--seed 42`) | Multi-department cohorts (40–60), 2–3 credit lectures & labs, faculty availability & max weekly hours respected | `VALID_FEASIBLE` (0 data errors, 0 hard violations) |
| `medium` | **Medium Benchmark** — Mid-size engineering school across 4 departments (CSE, IT, ECE, ME) | 32 (88) | 12 | 10 (7 classrooms/halls, 3 labs) | 8 | 30 (5 days × 6) | Deterministic canonical builder (`build_medium_dataset`) | Deterministic (`--seed 42`) | Cohort sizes 45–60, room capacities 50–70, faculty max 12–14 hrs/wk (some 4-day availability), 4 courses/cohort (3 lectures + 1 lab) | `VALID_FEASIBLE` (0 data errors, 0 hard violations) |
| `large` | **Large Benchmark** — High-dimensional multi-department university schedule (CSE, AI, IT, ECE, ME, CE) | 60 (165) | 22 | 18 (12 classrooms/halls, 6 labs) | 15 | 35 (5 days × 7) | Deterministic canonical builder (`build_large_dataset`) | Deterministic (`--seed 42`) | Cohort sizes 45–65, room capacities 50–80, faculty max 16 hrs/wk (Mon–Fri), 4 courses/cohort (165 total sessions) | `VALID_FEASIBLE` (0 data errors, 0 hard violations) |

### Exact Commands to Reproduce Each Benchmark Dataset

Generate all 3 benchmark datasets and validate them:

```bash
python -m scripts.generate_datasets --dataset all --seed 42
```

Reproduce any single benchmark dataset individually:

```bash
# 1. Small benchmark dataset
python -m scripts.generate_datasets --dataset small --seed 42

# 2. Medium benchmark dataset
python -m scripts.generate_datasets --dataset medium --seed 42

# 3. Large benchmark dataset
python -m scripts.generate_datasets --dataset large --seed 42
```

---

## 4. Reproducibility & Validation Verification Commands

Run the full Step 2 validation audit across all 5 original scenarios, 3 benchmark datasets, and 8 invalid-data fixtures (writes `results/reports/step2_validation_results.csv`):

```bash
python -m scripts.run_step2_validation
```

Run the complete automated pytest suite (including reproducibility and invalid-data tests):

```bash
python -m pytest -c config/pytest.ini -v
```
