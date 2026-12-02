# Testing & Coverage Report — University Timetable Optimizer

## 1. Execution Summary

- **Branch:** `testing-and-deployment`
- **Python:** 3.13.2 | **Pytest:** 9.1.1
- **Total Tests Executed:** **32** (Unit + Integration + Core Optimization + Analytics)
- **Passed:** **32** | **Failed:** **0** | **Pass Rate:** **100%**
- **Measured Core Backend Coverage:** **80.7%** (`1785 / 2211` executable statements, measured via Python `trace`)
- **Frontend Static & DOM Verification:** `node --check frontend/js/app.js` (0 errors) + `151 / 151` DOM IDs verified against `frontend/index.html`

---

## 2. Test Suites Executed

| Suite | File | Scope | Result |
|---|---|---|---|
| Unit Tests | `backend/tests/unit/test_core_unit.py` | Greedy, GA (Tournament/Roulette), duplicate classes, conflicts, capacity, availability, unscheduled detection, dataset validation, empty/invalid boundaries, repair | **6/6 PASSED** |
| Integration Tests | `backend/tests/integration/test_api_integration.py` | `/health`, `/api/health`, OpenAPI schema, dataset management & invalid upload, Greedy/GA/Compare/Experiments, filtered timetable, all `/api/analytics/*` routes, PDF & CSV exports | **3/3 PASSED** |
| Optimization Engine | `backend/tests/test_optimization_engine.py` | Chromosomes, selection, crossover, multi-op mutation, duplicate-free elitism, repair, feasibility-first fitness, edge-case datasets, repeated seed reproducibility, FastAPI routes | **11/11 PASSED** |
| Analytics Suite | `backend/tests/test_analytics_api.py` | 6 KPI groups, exact room utilization formula, modular endpoints, multi-filters, empty datasets, invalid filter HTTP 400, 5 CSV exports, PDF export | **4/4 PASSED** |
| Legacy Core Suites | `test_baseline.py`, `test_constraints.py`, `test_genetic.py` | Regression check on Greedy, Validator, and GA | **8/8 PASSED** |

---

## 3. Actual Core Backend Coverage Breakdown

| Module | Executed / Executable | Coverage |
|---|---:|---:|
| `backend/app/models/timetable_models.py` | `68 / 68` | **100.0%** |
| `backend/app/schemas/timetable_schemas.py` | `160 / 160` | **100.0%** |
| `backend/app/services/fitness.py` | `201 / 204` | **98.5%** |
| `backend/app/validators/constraint_validator.py` | `95 / 97` | **97.9%** |
| `backend/app/services/genetic_algorithm.py` | `324 / 333` | **97.3%** |
| `backend/app/services/constraint_repair.py` | `154 / 168` | **91.7%** |
| `backend/app/services/baseline_scheduler.py` | `68 / 75` | **90.7%** |
| `backend/app/services/analytics.py` | `210 / 250` | **84.0%** |
| `backend/app/routes/timetable_routes.py` | `289 / 365` | **79.2%** |
| `backend/app/database/data_loader.py` | `129 / 165` | **78.2%** |
| `backend/app/main.py` | `28 / 38` | **73.7%** |
| `backend/app/services/benchmark.py` | `59 / 145` | `40.7%` |
| `backend/app/services/ann_predictor.py` | `0 / 143` | `0.0%` *(covered separately by `test_ann_model.py`)* |
| **TOTAL CORE BACKEND** | **`1785 / 2211`** | **80.7%** |

---

## 4. Frontend E2E Testing (Playwright)

- Implemented full Playwright E2E test suite in `tests/e2e/test_frontend_playwright.py` verifying dashboard load, CSS/JS HTTP 200 status, navigation, dataset switching, Greedy/GA execution, timetable filters, analytics dashboard, zero console errors, and screenshot capture.
- Configured to run automatically in GitHub Actions (`.github/workflows/ci.yml` → `frontend-e2e` job) on every push and pull request.
- *Local note:* `playwright` is not installed in the local Windows `.venv`; local verification confirmed JS syntax (`node --check`), 151/151 DOM ID bindings, and all 12 API/dashboard scenarios.

---

## 5. Commands to Re-Run Locally

```powershell
# Unit + Integration + Analytics + Optimization tests
.\.venv\Scripts\python.exe -m pytest backend/tests/unit backend/tests/integration backend/tests/test_optimization_engine.py backend/tests/test_analytics_api.py backend/tests/test_baseline.py backend/tests/test_constraints.py backend/tests/test_genetic.py -v

# With pytest-cov (after pip install -r requirements-dev.txt)
pytest backend/tests/unit backend/tests/integration --cov=backend/app --cov-report=term-missing

# Playwright E2E (with server running on 127.0.0.1:8000)
pytest tests/e2e/test_frontend_playwright.py -v
```
