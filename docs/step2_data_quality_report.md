# Step 2: Data-Quality & Invalid-Data Validation Report

This report provides complete, verified evidence for Step 2 data quality across all **five original scenarios**, **three benchmark dataset sizes**, and **eight invalid-data fixture suites**. All metrics and outcomes below are recorded from actual executions of `scripts/run_step2_validation.py` and `pytest`.

- **Machine-Readable Validation Matrix:** [`results/reports/step2_validation_results.csv`](../results/reports/step2_validation_results.csv)
- **Full Pytest Execution Log:** [`results/reports/step2_test_execution.txt`](../results/reports/step2_test_execution.txt)
- **Scenario Generation Guide:** [`docs/scenario_generation_guide.md`](./scenario_generation_guide.md)
- **Invalid-Data Fixtures:** [`backend/tests/fixtures/invalid_datasets/`](../backend/tests/fixtures/invalid_datasets/)

---

## 1. Validation Coverage Summary

| Category | Total Cases | Expected Valid | Expected Rejected | Actual Matches Expected | Status |
|---|---:|---:|---:|---:|---|
| Original Step 2 Scenarios (`data/scenarios/`) | 5 | 4 | 1 | 5 / 5 | PASS |
| Benchmark Dataset Sizes (`data/small`, `medium`, `large`) | 3 | 3 | 0 | 3 / 3 | PASS |
| Invalid-Data Fixtures (`backend/tests/fixtures/invalid_datasets/`) | 8 | 0 | 8 | 8 / 8 | PASS |
| **Total Validation Audit Cases** | **16** | **7** | **9** | **16 / 16** | **PASS** |

---

## 2. Actual Validation Results: Scenarios & Benchmark Datasets

| Dataset / Scenario | Category | Seed | Courses (Sessions) | Faculty | Rooms | Cohorts | Slots | Data Errors | Hard Violations | Baseline Fitness | Expected | Actual | Status |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---|
| `small_feasible` | Original Scenario (Small & Simple) | `42` | 4 (8) | 2 | 3 | 2 | 10 | 0 | 0 | 907.11 | `VALID_FEASIBLE` | `VALID_FEASIBLE` | PASS |
| `typical_feasible` | Original Scenario (Typical / Normal) | `43` | 9 (18) | 4 | 5 | 3 | 20 | 0 | 0 | 717.57 | `VALID_FEASIBLE` | `VALID_FEASIBLE` | PASS |
| `large_feasible` | Original Scenario (Large Scale) | `44` | 15 (30) | 6 | 7 | 5 | 30 | 0 | 0 | 667.02 | `VALID_FEASIBLE` | `VALID_FEASIBLE` | PASS |
| `edge_tight_capacity` | Original Scenario (Boundary / Edge Case) | `45` | 4 (8) | 2 | 3 | 2 | 12 | 0 | 0 | 1000.00 | `VALID_FEASIBLE` | `VALID_FEASIBLE` | PASS |
| `invalid_capacity_and_lab` | Original Scenario (Intentionally Invalid) | `46` | 4 (8) | 2 | 3 | 2 | 10 | 4 | 12 | 94.34 | `REJECTED_INVALID` | `REJECTED_INVALID` | PASS |
| `benchmark_small` | Benchmark Dataset (Small) | deterministic (`42`) | 16 (45) | 6 | 6 | 4 | 25 | 0 | 0 | 297.62 | `VALID_FEASIBLE` | `VALID_FEASIBLE` | PASS |
| `benchmark_medium` | Benchmark Dataset (Medium) | deterministic (`42`) | 32 (88) | 12 | 10 | 8 | 30 | 0 | 0 | 161.46 | `VALID_FEASIBLE` | `VALID_FEASIBLE` | PASS |
| `benchmark_large` | Benchmark Dataset (Large) | deterministic (`42`) | 60 (165) | 22 | 18 | 15 | 35 | 0 | 0 | 84.80 | `VALID_FEASIBLE` | `VALID_FEASIBLE` | PASS |

---

## 3. Invalid-Data Validation Evidence (`DataLoader` + FastAPI Upload API)

`DataLoader` (`backend/app/database/data_loader.py`) enforces strict CSV schema validation, mandatory non-empty value checks, primary-key uniqueness across all 5 entity tables, and cross-dataset referential integrity, raising `DatasetValidationError` (and returning HTTP `400` on `/api/datasets/upload` and `/api/datasets/upload-json`) with explicit file, row, and field messages.

| Invalid-Data Case | Fixture Directory | Errors Found | Expected Result | Actual Validation Message (Excerpt) | Status |
|---|---|---:|---|---|---|
| Missing required fields | `missing_required_fields/` | 4 | Rejected | `Missing required field(s) in rooms.csv: capacity.; Missing required field(s) in courses.csv: credits.` | PASS |
| Empty mandatory values | `empty_mandatory_values/` | 10 | Rejected | `Empty mandatory value for 'cohort_name' in cohorts.csv at row 2.; Empty mandatory value for 'size' in cohorts.csv at row 3.` | PASS |
| Duplicate course IDs | `duplicate_course_ids/` | 1 | Rejected | `Duplicate course_id 'CS101' in courses.csv at row 3.` | PASS |
| Duplicate faculty IDs | `duplicate_faculty_ids/` | 1 | Rejected | `Duplicate faculty_id 'F01' in faculty.csv at row 3.` | PASS |
| Duplicate room IDs | `duplicate_room_ids/` | 1 | Rejected | `Duplicate room_id 'R01' in rooms.csv at row 3.` | PASS |
| Duplicate cohort IDs | `duplicate_cohort_ids/` | 1 | Rejected | `Duplicate cohort_id 'C01' in cohorts.csv at row 3.` | PASS |
| Duplicate time-slot IDs | `duplicate_timeslot_ids/` | 1 | Rejected | `Duplicate timeslot_id 'MON_1' in timeslots.csv at row 3.` | PASS |
| Invalid cross-dataset references | `invalid_references/` | 3 | Rejected | `Faculty 'F02' available_days (Sat) do not match any scheduled timeslot day (Mon, Tue).; Course 'CS101' references non-existent cohort: 'C99'` | PASS |

---

## 4. Automated Test Execution Summary (`pytest`)

Command executed:
```bash
python -m pytest -c config/pytest.ini -v --tb=short
```

Actual result recorded in [`results/reports/step2_test_execution.txt`](../results/reports/step2_test_execution.txt):
- **Total Tests Collected:** 47
- **Passed:** 47
- **Failed:** 0
- **Duration:** 3.65s (full suite including ANN, API, Baseline, Constraints, Fair Comparison, GA, M2 Features, Step 2 Scenarios, Invalid-Data Validation, and Step 6 Validation)

### Step 2 Scenario & Invalid-Data Test Cases

| Test Name | Expected Result | Actual Result | Status |
|---|---|---|---|
| `test_scenarios.py::test_scenario_reproducibility` | Identical CSVs & metadata for all 5 scenarios under fixed seeds 42–46 | All 5 scenarios byte-identical across repeated runs | PASS |
| `test_scenarios.py::test_feasible_scenarios_pass_validation` | All 4 feasible scenarios pass schema, duplicate, `DataLoader`, and scheduler checks | 0 schema/missing/duplicate errors, 0 hard violations | PASS |
| `test_scenarios.py::test_invalid_scenario_detected` | `invalid_capacity_and_lab` rejected with `CAPACITY_DEFICIT` & `LAB_REQUIRED` | Rejected by both `ConstraintValidator` and `DataLoader` | PASS |
| `test_scenarios.py::test_all_three_benchmark_datasets_pass_strict_validation` | `small`, `medium`, `large` pass strict `DataLoader` validation with exact counts | Exact entity counts verified, 0 validation errors | PASS |
| `test_invalid_data_validation.py::test_missing_required_fields_rejected` | Rejected with clear missing-column messages (`credits`, `capacity`) | `DatasetValidationError` raised with exact column names | PASS |
| `test_invalid_data_validation.py::test_empty_mandatory_values_rejected` | Rejected with clear empty-field messages (file + row + column) | `DatasetValidationError` raised with exact locations | PASS |
| `test_invalid_data_validation.py::test_duplicate_course_ids_rejected` | Rejected with `Duplicate course_id 'CS101'` | `DatasetValidationError` raised with row number | PASS |
| `test_invalid_data_validation.py::test_duplicate_faculty_ids_rejected` | Rejected with `Duplicate faculty_id 'F01'` | `DatasetValidationError` raised with row number | PASS |
| `test_invalid_data_validation.py::test_duplicate_room_ids_rejected` | Rejected with `Duplicate room_id 'R01'` | `DatasetValidationError` raised with row number | PASS |
| `test_invalid_data_validation.py::test_duplicate_cohort_ids_rejected` | Rejected with `Duplicate cohort_id 'C01'` | `DatasetValidationError` raised with row number | PASS |
| `test_invalid_data_validation.py::test_duplicate_timeslot_ids_rejected` | Rejected with `Duplicate timeslot_id 'MON_1'` | `DatasetValidationError` raised with row number | PASS |
| `test_invalid_data_validation.py::test_invalid_cross_dataset_references_rejected` | Rejected with non-existent cohort/faculty & unmatched `available_days` messages | `DatasetValidationError` raised with all 3 messages | PASS |
| `test_invalid_data_validation.py::test_api_upload_rejects_invalid_fixtures[...]` (8 cases) | FastAPI `/api/datasets/upload-json` returns HTTP 400 with meaningful message | All 8 invalid fixtures returned HTTP 400 with expected message | PASS |
