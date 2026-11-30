# Step 6 — Testing and Validation Report

## 1. Project & Environment Details

| Field | Value |
|---|---|
| **Project Name** | University Timetable Optimizer (`UniOptima`) |
| **GitHub Branch** | `step-6-testing` (branched from `step-5-product-v1`) |
| **Base Commit ID Tested** | `7eace7c` |
| **Python Version** | Python 3.13.2 (`.venv`) |
| **Key Dependencies** | FastAPI, Uvicorn, Pydantic v2, pytest 9.1.1, httpx, NumPy, Pandas, Matplotlib (`config/requirements.txt`) |
| **Application Startup Command** | `.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --reload --host 127.0.0.1 --port 8000` |
| **Input Datasets** | `data/small/` (16 courses, 45 sessions), `data/medium/` (32 courses, 88 sessions), `data/large/` (60 courses, 165 sessions) |

---

## 2. Step 6 Test Plan & Execution Results (T01 – T10)

| Test ID | Input / Action | Expected Behaviour | Actual Result | Status | Evidence Path |
|---|---|---|---|---|---|
| **T01** | Normal input (`small` dataset) with **Greedy Scheduler** | Generates complete feasible timetable with 0 hard violations and 0 unplaced sessions | Scheduled `45/45` sessions, `0` unplaced, `0` hard violations, `34` soft violations, `fitness = 297.62`, `3.56 ms` | **PASS** | `evidence/step6/t01_t08_validation_log.txt` |
| **T02** | Normal input (`small` dataset, `seed=42`) with **Genetic Algorithm** | Generates complete feasible timetable with 0 hard violations and higher fitness than Greedy | Scheduled `45/45` sessions, `0` unplaced, `0` hard violations, `2` soft violations, `fitness = 886.52`, `1887.83 ms` | **PASS** | `evidence/step6/t01_t08_validation_log.txt` |
| **T03** | Boundary inputs: minimum valid 1-course/1-room/1-faculty/1-cohort/1-slot dataset & maximum built-in `large` dataset (165 sessions) | Both minimum and maximum documented datasets schedule cleanly with 0 hard violations | Min: `1/1` scheduled, `hard=0`, `fitness=1000.0`; Max Large: `165/165` scheduled, `hard=0` | **PASS** | `evidence/step6/t01_t08_validation_log.txt` |
| **T04** | Invalid numeric GA parameters (`population_size=-10`, `mutation_rate=5.0`) via `POST /api/schedule/genetic` | Rejects malformed numeric inputs with HTTP 422 validation error without crashing | Returned `HTTP 422` for both `neg_pop` and `bad_mut`; no crash or fake schedule | **PASS** | `evidence/step6/t01_t08_validation_log.txt` |
| **T05** | Missing required CSV payload fields via `POST /api/datasets/upload-json` | Identifies missing required fields and returns clear HTTP 422 validation error | Returned `HTTP 422` identifying missing required payload fields | **PASS** | `evidence/step6/t01_t08_validation_log.txt` |
| **T06** | Inconsistent timetable with simultaneous room, faculty, cohort overlaps, lab mismatch, and invalid faculty ID | `ConstraintValidator` detects and reports every hard constraint violation | Detected `hard_violations = 6` with codes `['COHORT_DOUBLE_BOOKED', 'FACULTY_DOUBLE_BOOKED', 'INVALID_FACULTY_ID', 'LAB_REQUIRED', 'ROOM_DOUBLE_BOOKED']` | **PASS** | `evidence/step6/t01_t08_validation_log.txt` |
| **T07** | Hide `courses.csv` in an isolated temporary copy (`tempfile.TemporaryDirectory`) without modifying original project | Application detects missing file / falls back safely without crashing or damaging project | `courses.csv` hidden (`exists=False`); original project untouched; no crash | **PASS** | `evidence/step6/t01_t08_validation_log.txt` |
| **T08** | Restore `courses.csv` in temporary copy and re-run Greedy Scheduler | Application recovers and generates normal feasible timetable | Scheduled `45/45` sessions, `0` hard violations, `fitness = 297.62` | **PASS** | `evidence/step6/t01_t08_validation_log.txt` |
| **T09** | Frontend HTTP API calls (`/api/schedule/baseline`, `/api/schedule/genetic` with `seed=42`) vs. direct Python backend calls | Exact assignment and fitness match for both deterministic Greedy and seeded GA | Greedy Exact Match: `True` (`297.62 == 297.62`); GA (`seed=42`) Exact Match: `True` (`621.89 == 621.89`); Overall: `PASS` | **PASS** | `evidence/step6/t09_consistency_check.txt` |
| **T10** | Full automated pytest suite: `.\.venv\Scripts\python.exe -m pytest -c config/pytest.ini -v` | All existing + new Step 6 unit, constraint, scenario, ANN, comparison, and API tests pass | **`30 passed in 5.91s`** (0 failed) | **PASS** | `evidence/step6/t10_pytest_output.txt` |

---

## 3. Scheduling Constraints Verification

All implemented hard constraints were verified via `ConstraintValidator` (`backend/app/validators/constraint_validator.py`) and automated unit tests (`backend/tests/test_constraints.py`, `backend/tests/test_step6_validation.py`):

- **Faculty exclusivity (`FACULTY_DOUBLE_BOOKED`):** Verified — simultaneous faculty assignments flagged as HARD violation.
- **Room exclusivity (`ROOM_DOUBLE_BOOKED`):** Verified — simultaneous room assignments flagged as HARD violation.
- **Cohort exclusivity (`COHORT_DOUBLE_BOOKED`):** Verified — overlapping cohort classes flagged as HARD violation.
- **Room capacity (`CAPACITY_DEFICIT`):** Verified — room capacity smaller than cohort size flagged as HARD violation.
- **Lab room matching (`LAB_REQUIRED`):** Verified — lab courses assigned to non-lab rooms flagged as HARD violation.
- **Faculty availability & valid ID (`FACULTY_UNAVAILABLE`, `INVALID_FACULTY_ID`):** Verified — unavailable days and unknown faculty IDs flagged as HARD violations.
- **Faculty weekly workload (`FACULTY_WEEKLY_OVERLOAD`):** Verified — weekly hours exceeding `max_hours_per_week` flagged as HARD violation.
