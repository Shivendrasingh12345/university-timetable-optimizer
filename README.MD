# 🎓 University Timetable Optimizer (UniOptima)
> **SC05 M2 Capstone Project** &bull; Automated Multi-Objective Combinatorial Optimization for Academic Scheduling

UniOptima is an automated University Timetable Optimization system that solves high-dimensional academic scheduling problems using a **multi-objective Genetic Algorithm** (M2) and **Greedy Baseline Heuristic**. It enforces strict hard physical constraints while optimizing six soft quality objectives simultaneously.

---

## 🌟 M2 Key Features

- **Multi-Objective Hard Constraints (7):** Room conflicts, faculty conflicts, cohort conflicts, lab room matching, capacity compliance, faculty availability, and weekly workload limits.
- **Multi-Objective Soft Optimization (6):** Cohort idle gap minimization, faculty idle gap minimization, faculty workload balancing across days, appropriate room capacity allocation, course distribution across the week, and timeslot utilization balance.
- **Smooth Penalty Fitness Formula:** `1000 / (1 + penalty/250)` — maintains selection pressure at all constraint levels, never zero-clamping.
- **Conflict-Guided GA Mutation:** Targeted repair-oriented mutation samples `k` candidate genes and picks the lowest-conflict assignment, ensuring 100% feasible populations.
- **Three Dataset Sizes:** Small (16 courses, ~45 sessions), Medium (32 courses, ~88 sessions), Large (60 courses, ~165 sessions).
- **243 Hyperparameter Experiments:** 81 GA configurations × 3 datasets, with reproducible fixed-seed results.
- **Product V2 Frontend:** Perspective views (Master/Faculty/Room/Cohort), conflict detection panel, objective breakdown bars, experiment analytics table, dataset switcher, and CSV upload.
- **FastAPI Python Backend:** Clean, modular REST API with Pydantic v2 validation, CORS support, and OpenAPI documentation.
- **Deployment Ready:** Dockerfile + render.yaml for containerized cloud deployment.

---

## 📂 Project Structure

```text
university-timetable-optimizer/
├── README.MD                       # Project documentation
├── Dockerfile                      # Container build
├── render.yaml                     # Render.com deployment config
├── pyrightconfig.json              # Pyright static analysis config
├── .gitignore
├── config/                         # Project configuration
│   ├── requirements.txt            # Python dependencies
│   └── pytest.ini                  # Test runner config
├── archive/                        # Legacy files
├── backend/                        # FastAPI Backend
│   └── app/
│       ├── main.py                 # App entry point
│       ├── models/timetable_models.py    # Domain models
│       ├── schemas/timetable_schemas.py  # API schemas
│       ├── routes/timetable_routes.py    # All API endpoints
│       ├── services/
│       │   ├── fitness.py              # Multi-objective evaluation (M2)
│       │   ├── genetic_algorithm.py    # Conflict-guided GA (M2)
│       │   └── baseline_scheduler.py   # Greedy heuristic (M1)
│       ├── validators/constraint_validator.py  # Constraint checking
│       ├── database/data_loader.py     # Multi-dataset CSV loader
│       └── tests/                      # Pytest test suite
│           ├── test_baseline.py
│           ├── test_genetic.py
│           ├── test_constraints.py
│           ├── test_api.py
│           └── test_m2_features.py     # M2-specific tests
├── frontend/                       # Product V2 Web UI
│   ├── index.html                  # Main dashboard
│   ├── css/style.css               # Responsive styling
│   ├── js/app.js                   # Application logic
│   └── assets/logo.svg
├── data/                           # CSV Datasets
│   ├── courses.csv / rooms.csv / faculty.csv / cohorts.csv / timeslots.csv
│   ├── small/                      # Small dataset (16 courses)
│   ├── medium/                     # Medium dataset (32 courses)
│   └── large/                      # Large dataset (60 courses)
├── experiments/                    # GA Experiment Results
│   ├── small_dataset_results.csv   # 81 configs × small
│   ├── medium_dataset_results.csv  # 81 configs × medium
│   ├── large_dataset_results.csv   # 81 configs × large
│   └── ga_comparison.csv           # Baseline vs Best GA summary
├── results/charts/                 # Performance Charts
│   ├── convergence_comparison.png
│   ├── ga_parameter_impact.png
│   ├── dataset_scaling_comparison.png
│   └── runtime_vs_fitness_tradeoff.png
├── scripts/                        # Utility Scripts
│   ├── generate_datasets.py        # Create small/medium/large datasets
│   └── run_experiments.py          # Full 243-run experiment suite
├── docs/                           # M1 & M2 Documentation
│   ├── m2_implementation.md        # Architecture + implementation details
│   ├── experiment_report.md        # Experiment analysis + findings
│   ├── final_report.md             # Complete M2 summary
│   ├── step1-test-cases.md         # Step 1 test cases & validation results
│   ├── evidence/step1/             # Step 1 validation evidence
│   ├── baseline-pseudocode.md
│   ├── genetic-algorithm.md
│   └── STEP-1.md
└── evidence/                       # M2 Evidence
    ├── screenshots/
    ├── test_results/
    └── api_tests/
```

---

## 🚀 How to Run

### 1. Prerequisites

- Python 3.10+ (tested on Python 3.13)
- Modern web browser (Chrome, Edge, Firefox)

### 2. Install Dependencies

```bash
pip install -r config/requirements.txt
```

Or using the venv:
```bash
python -m venv .venv
.\.venv\Scripts\activate   # Windows
pip install -r config/requirements.txt
```

### 3. Start the Backend Server

```bash
python -m uvicorn backend.app.main:app --reload --host 127.0.0.1 --port 8000
```

- **API Base URL:** `http://127.0.0.1:8000`
- **OpenAPI Docs:** `http://127.0.0.1:8000/docs`
- **Health Check:** `http://127.0.0.1:8000/api/health`

### 4. Open the Frontend

Navigate to: `http://127.0.0.1:8000/static/index.html`

### 5. Run Tests

```bash
python -m pytest -c config/pytest.ini -v
```

### 6. Generate Datasets

```bash
python -m scripts.generate_datasets
```

### 7. Run GA Experiments (all 243 configs, ~15–30 min)

```bash
python -m scripts.run_experiments
```

### Docker & Docker Compose

```bash
# Quick start with Docker Compose (recommended)
cp .env.example .env
docker compose up --build

# Or build & run standalone container
docker build -t university-timetable-optimizer .
docker run -p 8000:8000 university-timetable-optimizer
```

### CI/CD, Testing & Deployment Documentation

- **Testing & Coverage Report (32/32 passing, 80.7% core coverage):** [docs/TESTING_REPORT.md](docs/TESTING_REPORT.md)
- **Production Deployment Guide (Docker + Render Free Tier):** [docs/DEPLOYMENT_GUIDE.md](docs/DEPLOYMENT_GUIDE.md)
- **Full REST API Documentation (`/docs`, `/redoc`, `/health`):** [docs/API_DOCUMENTATION.md](docs/API_DOCUMENTATION.md)
- **GitHub Actions Workflows:**
  - `.github/workflows/ci.yml` — Runs Ruff lint, `pip-audit`, unit & integration tests, coverage reports, Playwright E2E frontend tests, and Docker build + `/health` check on every push and PR.
  - `.github/workflows/deploy.yml` — Runs pre-deployment tests and triggers Render production deployment via `RENDER_DEPLOY_HOOK_URL` secret on merge to `main`.

---

## ⚡ API Endpoints

### Dataset Endpoints

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/health` | Health check |
| `GET` | `/api/datasets` | List all available datasets |
| `POST` | `/api/datasets/select` | Switch active dataset |
| `POST` | `/api/datasets/upload` | Upload custom CSV files |
| `GET` | `/api/data?dataset=<name>` | Get dataset with validation |

### Schedule Endpoints

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/api/schedule/baseline` | Run Greedy Baseline scheduler |
| `POST` | `/api/schedule/genetic` | Run GA optimizer (supports `selection_strategy`: `tournament`/`roulette`, `enable_repair`, and returns `repair_stats`) |
| `POST` | `/api/schedule/compare` | Compare baseline vs GA side-by-side |
| `POST` | `/api/schedule/experiments` | Run seed-controlled repeated GA experiments (mean/best/worst/std fitness, feasibility rate) |
| `GET` | `/api/schedule/results` | Retrieve latest optimization metrics, repair stats, and convergence history |
| `GET` | `/api/schedule/violations` | Retrieve latest constraint violations split by HARD and SOFT |
| `POST` | `/api/validate` | Validate dataset constraints |

> See [docs/optimization_engine.md](docs/optimization_engine.md) for the full technical specification of the feasibility-first fitness formula, multi-operator GA, constraint repair engine, and repeated experiment results.

### Export & Analytics

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/dashboard/stats` | Live dashboard overview metrics (courses, faculty, rooms, scheduled/unscheduled classes, conflicts, room utilization, faculty workload) |
| `GET` | `/api/analytics` | Full Advanced Analytics payload (6 KPIs, faculty workload, room utilization, conflicts, optimization performance, unscheduled classes) with global multi-filters |
| `GET` | `/api/analytics/ann-prediction` | Predict schedule fitness (0–1000) using pretrained NumPy MLP (`results/models/timetable_ann_model.npz`) |
| `GET` | `/api/analytics/export/pdf` | Download multi-section printable Analytics PDF report |
| `GET` | `/api/analytics/export/csv/{report_type}` | Download filtered CSV (`faculty-workload`, `room-utilization`, `conflicts`, `unscheduled-classes`, `optimization-comparison`) |
| `POST` | `/api/assistant/chat` | Conversational AI Timetable Assistant (multilingual English/Hindi/Hinglish, grounded in live schedule & validator) |
| `POST` | `/api/assistant/confirm` | Revalidate and apply (or cancel) a proposed timetable rescheduling change |
| `POST` | `/api/assistant/reset` | Reset conversation memory for the active user session |
| `GET` | `/api/timetable` | Retrieve enriched timetable with optional `faculty_id`, `room_id`, `course_id`, `cohort_id`, and `day` filters |
| `GET` | `/api/export/csv` | Download currently filtered (or full) timetable as structured CSV |
| `GET` | `/api/export/pdf` | Download currently filtered (or full) timetable as a printable landscape PDF |
| `GET` | `/api/experiments` | Load saved GA experiment results (`experiments/ga_comparison.csv` & per-dataset results) |

---

## 🖥️ UniOptima 4-Section Web Interface

The frontend (`frontend/index.html`, `frontend/css/style.css`, `frontend/js/app.js`) is organized into **four clean, responsive sections** accessible directly from the root URL (`/` redirects to `/static/index.html`):

1. **Timetable Studio (Default Homepage):** Clean dataset summary strip, 4 live status cards (`Hard Conflicts`, `Fitness Score`, `Scheduled Classes`, `Execution Time`), Greedy & GA scheduling buttons, collapsed `Advanced GA Settings` drawer, interactive Monday–Saturday timetable (`Master`, `Faculty-wise`, `Classroom-wise`, `Cohort-wise`), 5 dynamic filters, course category legend, read-only class detail modal, and filtered PDF/CSV exports.
2. **AI Assistant:** Full-page grounded conversational assistant powered by `backend/app/services/ai_assistant.py` (`/api/assistant/chat`, `/api/assistant/confirm`, `/api/assistant/reset`) supporting English, Hindi, and Hinglish schedule queries, free room lookup, workload/conflict checks, and constraint-validated rescheduling with explicit Confirm/Cancel actions.
3. **Analytics & Visualization:** Interactive Chart.js graphs backed by real API & experiment data — Greedy vs. GA comparison, GA fitness convergence, hard constraint violations, soft penalties multi-objective breakdown, room utilization (bar + doughnut), faculty workload, dataset-size scaling & execution time (`Small / Medium / Large`), unscheduled classes diagnostics, **Pretrained ANN Timetable Quality Predictor** (`results/models/timetable_ann_model.npz`), and PDF/CSV analytics report exports.
4. **Dataset & Validation:** Switch built-in benchmark datasets (`Default`, `Small`, `Medium`, `Large`), upload custom 5-CSV datasets with strict Step 2 schema, empty-value, duplicate-ID, and cross-reference validation feedback, and preview all 5 loaded tables.

### Verified E2E Screenshots (`evidence/screenshots/`)

- `e2e_01_timetable_studio.png` — Timetable Studio homepage (compact summary, 4 live KPIs, interactive weekly grid)
- `e2e_02_ai_assistant.png` — AI Timetable Assistant live grounded conversation & diagnostics
- `e2e_03_analytics_dashboard.png` — Analytics & Visualization (Chart.js graphs, ANN predictor, dataset-size scaling)
- `e2e_04_dataset_validation.png` — Dataset & Validation with live invalid-CSV rejection feedback

### Testing & Verification Commands

```bash
# Run complete backend unit, integration, AI Assistant, Analytics, ANN & Step 2 suite (73 tests)
python -m pytest backend/tests -v --tb=short

# Run Playwright End-to-End frontend verification (with server running on 127.0.0.1:8000)
python -m pytest tests/e2e/test_frontend_playwright.py -v --tb=short
```

---

## 🧪 Algorithms

### Greedy Baseline (M1)

- Expands courses into atomic 1-hour sessions
- Sorts by **Most Constrained Variable First (MCVF)**: lab courses → large cohorts → restricted faculty
- Greedy conflict-free assignment in $O(N \log N + N \times K \times M)$ time

### Multi-Objective Genetic Algorithm (M2)

**Chromosome:** Vector of `(Course, Room, Timeslot)` genes

**Operators:**
- **Selection:** Tournament selection (`k=4`) for diversity
- **Crossover:** Uniform crossover with configurable rate
- **Mutation:** Conflict-guided repair (65%) + standard random (35%) — samples `k=5` candidates and picks lowest-conflict assignment
- **Elitism:** Top 2 individuals preserved each generation

**Fitness Formula:**
$$\text{fitness} = \frac{1000}{1 + \text{total\_penalty} / 250}$$

Where `total_penalty = hard_penalty + soft_penalty` and hard weights are 10–30× higher than soft weights.

**Results vs Greedy Baseline:**

| Dataset | Baseline Fitness | Best GA Fitness | Improvement |
|---|---|---|---|
| Small | 297.62 | 961.54 | +223.1% |
| Medium | 161.46 | 854.99 | +429.5% |
| Large | 84.80 | 412.54 | +386.5% |

**100.0% of Small/Medium runs and 93.8% of Large runs achieved 0 hard violations** (conflict-guided mutation ensures feasibility).

---

## 📊 Experiment Highlights

**Best GA Configurations:**
- **Small:** `pop=50, gens=200, mut=0.01, cross=0.70` (Fitness `961.54`, `0` hard, `0` soft)
- **Medium:** `pop=100, gens=200, mut=0.01, cross=0.70` (Fitness `854.99`, `0` hard, `1` soft)
- **Large:** `pop=100, gens=200, mut=0.01, cross=0.80` (Fitness `412.54`, `0` hard, `31` soft)

**Key Findings:**
- Low mutation rate (`0.01`) consistently outperforms higher mutation rates across all dataset sizes when paired with conflict-guided repair
- Higher generations (`200`) and larger populations (`50–100`) are impactful for Medium and Large datasets
- The smooth fitness formula prevents convergence stagnation across all configurations

---

## 📊 Step 2: Reproducible Scenarios & Data-Quality Validation

- **Scenario Generator & Validator:** `backend/app/services/scenario_generator.py` (5 seeded scenarios: `small_feasible`, `typical_feasible`, `large_feasible`, `edge_tight_capacity`, `invalid_capacity_and_lab`)
  ```bash
  python -m backend.app.services.scenario_generator --seed 42
  ```
- **Benchmark Dataset Generator:** `scripts/generate_datasets.py` (`small`, `medium`, `large`)
  ```bash
  python -m scripts.generate_datasets --dataset all --seed 42
  ```
- **Data-Quality & Invalid-Data Report:** [`results/reports/step2_data_quality_report.md`](results/reports/step2_data_quality_report.md) and [`results/reports/step2_scenario_summary.csv`](results/reports/step2_scenario_summary.csv)
- **Step 2 Automated Tests (Reproducibility + Missing-Field, Empty-Value, Duplicate-ID & Cross-Reference Rejection):**
  ```bash
  python -m pytest backend/tests/test_scenarios.py -v
  ```

---

## 🌐 Deployment

- **Public Render URL (configured in `render.yaml`):** `https://university-timetable-optimizer.onrender.com` (`/` redirects directly to `/static/index.html`, `/health` for health checks, `/docs` for OpenAPI).
- **CI/CD Workflows:** `.github/workflows/ci.yml` (Lint, Unit, Integration, Coverage, Playwright E2E, Docker Build) and `.github/workflows/deploy.yml` (Render CD gated on CI success on `main`).

---

## 📄 License

Academic Capstone Project &bull; SC05 Final Submission (Galgotias University)
