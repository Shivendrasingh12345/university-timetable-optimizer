# Step 2: Data-Quality, Scenario Generation & Invalid-Data Validation Report

This report documents all **five original Step 2 scenarios** (`data/scenarios/`), **three benchmark dataset sizes** (`data/small/`, `data/medium/`, `data/large/`), their fixed random seeds, exact reproduction commands, and actual invalid-data rejection test results.

---

## 1. Five Original Step 2 Scenarios (`data/scenarios/`)

Generated reproducibly via `backend/app/services/scenario_generator.py` using fixed seeds (`base_seed + index`, default `base_seed = 42`):

| Scenario | Category | Seed | Courses (Sessions) | Faculty | Rooms | Cohorts | Timeslots | Expected Feasible | Actual Feasible | Data Errors | Hard Violations | Violation Codes |
|---|---|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---|
| `small_feasible` | Small & Simple | 42 | 4 (8) | 2 | 3 | 2 | 10 | True | True | 0 | 0 | `NONE` |
| `typical_feasible` | Typical / Normal | 43 | 9 (18) | 4 | 5 | 3 | 20 | True | True | 0 | 0 | `NONE` |
| `large_feasible` | Large Scale | 44 | 15 (30) | 6 | 7 | 5 | 30 | True | True | 0 | 0 | `NONE` |
| `edge_tight_capacity` | Boundary / Edge Case | 45 | 4 (8) | 2 | 3 | 2 | 12 | True | True | 0 | 0 | `NONE` |
| `invalid_capacity_and_lab` | Intentionally Invalid | 46 | 4 (8) | 2 | 3 | 2 | 10 | False | False | 4 | 12 | `CAPACITY_DEFICIT;LAB_REQUIRED` |

### Reproduction Commands (Original Scenarios)

```bash
# Reproduce all 5 scenarios (seeds 42-46)
python -m backend.app.services.scenario_generator --seed 42

# Reproduce individual scenarios
python -m backend.app.services.scenario_generator --scenario small_feasible --seed 42
python -m backend.app.services.scenario_generator --scenario typical_feasible --seed 43
python -m backend.app.services.scenario_generator --scenario large_feasible --seed 44
python -m backend.app.services.scenario_generator --scenario edge_tight_capacity --seed 45
python -m backend.app.services.scenario_generator --scenario invalid_capacity_and_lab --seed 46
```

---

## 2. Three Benchmark Dataset Sizes (`data/small/`, `data/medium/`, `data/large/`)

Generated deterministically via `scripts/generate_datasets.py`:

| Benchmark Size | Purpose | Seed | Courses (Sessions) | Faculty | Rooms | Cohorts | Timeslots | Data Errors | Expected & Actual |
|---|---|---|---:|---:|---:|---:|---:|---:|---|
| `small` | Canonical small benchmark (mirrors `data/*.csv`) | deterministic (`42`) | 16 (45) | 6 | 6 | 4 | 25 | 0 | `VALID_FEASIBLE` (PASS) |
| `medium` | Mid-size multi-department engineering benchmark | deterministic (`42`) | 32 (88) | 12 | 10 | 8 | 30 | 0 | `VALID_FEASIBLE` (PASS) |
| `large` | Large-scale 6-department university benchmark | deterministic (`42`) | 60 (165) | 22 | 18 | 15 | 35 | 0 | `VALID_FEASIBLE` (PASS) |

### Reproduction Commands (Benchmark Datasets)

```bash
python -m scripts.generate_datasets --dataset all --seed 42
python -m scripts.generate_datasets --dataset small --seed 42
python -m scripts.generate_datasets --dataset medium --seed 42
python -m scripts.generate_datasets --dataset large --seed 42
```

---

## 3. Invalid-Data Rejection Evidence (`backend/tests/test_scenarios.py`)

Verified via `DataLoader.validate_directory()`, `DataLoader.load_dataset(strict=True)` (`DatasetValidationError`), and FastAPI `POST /api/datasets/upload-json` (HTTP `400`):

| Invalid Case | Validation Rule Tested | Expected Result | Actual Result & Message Excerpt | Status |
|---|---|---|---|---|
| `missing_required_fields` | Missing `credits` in `courses.csv` & `capacity` in `rooms.csv` | Rejected (HTTP 400 + `DatasetValidationError`) | `Missing required field(s) in courses.csv: credits` / `rooms.csv: capacity` | PASS |
| `empty_mandatory_values` | Blank `cohort_name`, `size`, `course_name`, `credits`, `available_days` | Rejected (HTTP 400 + `DatasetValidationError`) | `Empty mandatory value for 'cohort_name' in cohorts.csv at row 2.` | PASS |
| `duplicate_course_ids` | Duplicate `course_id` `CS101` | Rejected (HTTP 400 + `DatasetValidationError`) | `Duplicate course_id 'CS101' in courses.csv at row 3.` | PASS |
| `duplicate_faculty_ids` | Duplicate `faculty_id` `F01` | Rejected (HTTP 400 + `DatasetValidationError`) | `Duplicate faculty_id 'F01' in faculty.csv at row 3.` | PASS |
| `duplicate_room_ids` | Duplicate `room_id` `R01` | Rejected (HTTP 400 + `DatasetValidationError`) | `Duplicate room_id 'R01' in rooms.csv at row 3.` | PASS |
| `duplicate_cohort_ids` | Duplicate `cohort_id` `C01` | Rejected (HTTP 400 + `DatasetValidationError`) | `Duplicate cohort_id 'C01' in cohorts.csv at row 3.` | PASS |
| `duplicate_timeslot_ids` | Duplicate `timeslot_id` `MON_1` | Rejected (HTTP 400 + `DatasetValidationError`) | `Duplicate timeslot_id 'MON_1' in timeslots.csv at row 3.` | PASS |
| `invalid_references` | Non-existent `cohort_id` `C99`, `faculty_id` `F99`, unmatched `available_days` | Rejected (HTTP 400 + `DatasetValidationError`) | `Course 'CS101' references non-existent cohort: 'C99'` | PASS |

---

## 4. Actual Pytest Execution Summary

```bash
python -m pytest backend/tests -v --tb=short
# Result: 73 passed, 0 failed in 9.29s (includes 12/12 Step 2 tests in backend/tests/test_scenarios.py)

python -m pytest tests/e2e/test_frontend_playwright.py -v --tb=short
# Result: 1 passed, 0 failed in 8.36s (includes live invalid-CSV upload rejection in browser UI)
```
