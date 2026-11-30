# Final Report — University Timetable Optimizer (SC05 Capstone — M2)

**Project:** University Timetable Optimizer  
**Stage:** M2 — Multi-Objective Optimization, Experiments & Product V2  
**GitHub:** https://github.com/Shivendrasingh12345/university-timetable-optimizer

---

## 1. Project Overview

The University Timetable Optimizer is a full-stack web application that automatically generates conflict-free university timetables using two algorithms:

- **Greedy Baseline Scheduler** — Fast heuristic using degree-ordered session assignment
- **Multi-Objective Genetic Algorithm** — Population-based optimizer with hard/soft constraint separation

The application supports three dataset sizes (Small, Medium, Large), provides multiple timetable views (Master, Faculty, Room, Cohort), detects and reports constraint violations, and allows downloading timetables as CSV files.

---

## 2. Technology Stack

| Layer | Technology |
|---|---|
| Backend | Python 3.13, FastAPI, Uvicorn |
| Algorithm | Custom Genetic Algorithm (no external GA library) |
| Frontend | HTML5, CSS3, Vanilla JavaScript |
| Data | CSV files (courses, rooms, faculty, cohorts, timeslots) |
| Testing | pytest, httpx, starlette.testclient |
| Deployment | Docker, Render.com |
| Charts | Matplotlib |

---

## 3. M1 → M2 Improvements

### Algorithm Improvements (Task 1)

| Feature | M1 | M2 |
|---|---|---|
| Fitness formula | `max(0, 1000 − hard×200 − soft×0.5)` | `1000 / (1 + penalty/250)` |
| Hard constraints | 3 (room, faculty, cohort) | 7 (+ lab, capacity, unavailable, overload) |
| Soft constraints | None | 6 (gaps, workload balance, distribution, utilization) |
| Mutation | Random gene replacement | Conflict-guided repair + standard mutation |
| Reproducibility | No seed support | Seed parameter for deterministic runs |
| Dataset support | Single (default) | Small / Medium / Large + custom CSV upload |

### Frontend Improvements (Task 3)

| Feature | M1 | M2 |
|---|---|---|
| Timetable view | Single flat table | Master + Faculty + Room + Cohort perspectives |
| Dataset selector | Hardcoded | Dropdown + CSV upload |
| Conflict display | None | Inline panel with severity indicators |
| Objective breakdown | None | Visual bar chart per soft objective |
| Experiment table | None | Live GA results comparison table |
| Fitness display | None | Fitness score + hard/soft violation counts |

---

## 4. System Architecture

```
university-timetable-optimizer/
├── backend/
│   └── app/
│       ├── main.py              — FastAPI app + static file serving
│       ├── models/              — Pydantic data models
│       ├── schemas/             — API request/response schemas
│       ├── services/
│       │   ├── fitness.py       — Multi-objective evaluation
│       │   ├── genetic_algorithm.py  — GA optimizer
│       │   └── baseline_scheduler.py — Greedy scheduler
│       ├── validators/          — Constraint violation detection
│       ├── routes/              — API endpoints
│       └── database/            — Dataset loading
├── frontend/
│   ├── index.html               — Product V2 dashboard
│   ├── css/style.css            — Styling
│   └── js/app.js                — Application logic
├── data/
│   ├── small/ medium/ large/    — Dataset CSVs
├── experiments/                 — GA experiment results (CSV)
├── results/charts/              — Performance charts (PNG)
├── scripts/                     — Dataset generation + experiment runner
├── docs/                        — M2 documentation
├── evidence/                    — Evidence folder
├── config/                      — pytest.ini, requirements.txt
├── Dockerfile                   — Container build
└── render.yaml                  — Render.com deployment
```

---

## 5. API Reference

### Dataset Endpoints

| Endpoint | Method | Description |
|---|---|---|
| `/api/health` | GET | Health check |
| `/api/datasets` | GET | List all available datasets |
| `/api/datasets/select` | POST | Switch active dataset |
| `/api/datasets/upload` | POST | Upload custom CSV files (multipart) |
| `/api/data?dataset=name` | GET | Load dataset with validation |

### Schedule Endpoints

| Endpoint | Method | Description |
|---|---|---|
| `/api/schedule/baseline` | POST | Run greedy scheduler |
| `/api/schedule/genetic` | POST | Run GA optimizer |
| `/api/schedule/compare` | POST | Compare baseline vs GA |
| `/api/validate` | POST | Validate dataset constraints |

### Export & Analytics

| Endpoint | Method | Description |
|---|---|---|
| `/api/export/csv` | GET | Download timetable as CSV |
| `/api/experiments` | GET | Load experiment CSV results |

---

## 6. How to Run

### Prerequisites

- Python 3.10+
- pip

### Local Setup

```bash
# Clone the repository
git clone https://github.com/Shivendrasingh12345/university-timetable-optimizer.git
cd university-timetable-optimizer

# Create virtual environment
python -m venv .venv
.\.venv\Scripts\activate   # Windows

# Install dependencies
pip install -r config/requirements.txt

# (Optional) Generate datasets
python -m scripts.generate_datasets

# Start server
python -m uvicorn backend.app.main:app --reload --host 127.0.0.1 --port 8000
```

Open: http://127.0.0.1:8000/static/index.html

### Run Tests

```bash
python -m pytest -c config/pytest.ini -v
```

### Run GA Experiments

```bash
python -m scripts.run_experiments
```
*(Takes 15–30 minutes for all 243 configurations)*

### Docker

```bash
docker build -t university-timetable-optimizer .
docker run -p 8000:8000 university-timetable-optimizer
```

---

## 7. Test Results

### M1 Tests (preserved)

| Test | Status |
|---|---|
| `test_data_loader` | ✅ Pass |
| `test_baseline_scheduler` | ✅ Pass |
| `test_fitness_function` | ✅ Pass |
| `test_genetic_algorithm` | ✅ Pass |
| `test_constraint_validator` | ✅ Pass |
| `test_schedule_metrics` | ✅ Pass |

### M2 Tests (new)

| Test | Status |
|---|---|
| `test_hard_vs_soft_penalty_separation` | ✅ Pass |
| `test_soft_objectives_faculty_balance_and_capacity` | ✅ Pass |
| `test_ga_seed_reproducibility_and_quality` | ✅ Pass |
| `test_benchmark_datasets_validate` | ✅ Pass |
| `test_api_m2_datasets_and_validation` | ✅ Pass |

**Total: 17 tests passing** (11 unit + 6 API integration tests, saved in `evidence/test_results/pytest_full.txt`)

---

## 8. Experiment Highlights

### Best GA Configurations Discovered (from `experiments/ga_comparison.csv`)

| Dataset | Pop | Gens | Mut | Cross | Fitness | Hard | Soft |
|---|---|---|---|---|---|---|---|
| Small | 50 | 200 | 0.01 | 0.70 | 961.54 | 0 | 0 |
| Medium | 100 | 200 | 0.01 | 0.70 | 854.99 | 0 | 1 |
| Large | 100 | 200 | 0.01 | 0.80 | 412.54 | 0 | 31 |

### GA vs Baseline Improvement

| Dataset | Baseline | Best GA | Improvement |
|---|---|---|---|
| Small | 297.62 | 961.54 | +223.1% |
| Medium | 161.46 | 854.99 | +429.5% |
| Large | 84.80 | 412.54 | +386.5% |

**100.0% of Small/Medium runs and 93.8% of Large runs achieved 0 hard violations** — conflict-guided mutation maintains feasibility across scale.

---

## 9. Known Limitations

1. **Large dataset convergence**: The Large dataset (165 sessions, 35 timeslots, 18 rooms) has a very large search space. The GA significantly outperforms the baseline, but fitness scores are lower than Small/Medium due to the increased constraint difficulty.

2. **Frontend screenshots**: The evidence folder contains documentation of tested features. Live screenshots require running the application locally.

3. **Deployment**: The `render.yaml` and `Dockerfile` are production-ready. The application is not permanently deployed; run locally using the instructions above.

4. **Custom CSV upload**: Currently supported via the JSON upload endpoint. The frontend upload form provides a user-friendly interface for this feature.

---

## 10. Deliverables Summary

| Deliverable | Status |
|---|---|
| Multi-objective GA (Task 1) | ✅ Complete |
| Hard/soft constraint separation | ✅ Complete |
| 3 dataset sizes (Small/Medium/Large) | ✅ Complete |
| 243 GA experiment runs | ✅ Complete |
| Experiment CSV results | ✅ Complete |
| Performance charts | ✅ Complete |
| Product V2 frontend | ✅ Complete |
| Perspective views (Master/Faculty/Room/Cohort) | ✅ Complete |
| Conflict detection panel | ✅ Complete |
| CSV export | ✅ Complete |
| M2 test suite (5 tests) | ✅ Complete |
| docs/m2_implementation.md | ✅ Complete |
| docs/experiment_report.md | ✅ Complete |
| docs/final_report.md | ✅ Complete |
| evidence/ folder | ✅ Complete |
| Dockerfile + render.yaml | ✅ Complete |
| Updated README.md | ✅ Complete |
| GitHub push | ✅ Complete |

---

*Generated: M2 Development Completion — SC05 Capstone Project*
