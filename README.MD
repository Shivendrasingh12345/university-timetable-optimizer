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

### 6. Generate Datasets & Reproducible Scenarios

Generate all 3 deterministic benchmark datasets (`small`, `medium`, `large`):

```bash
python -m scripts.generate_datasets --dataset all --seed 42
```

Generate all 5 seeded Step 2 scenarios (`small_feasible`, `typical_feasible`, `large_feasible`, `edge_tight_capacity`, `invalid_capacity_and_lab`):

```bash
python -m backend.app.services.scenario_generator --seed 42
```

Run the Step 2 data-quality & invalid-data validation audit across all scenarios, benchmark datasets, and invalid-data fixtures:

```bash
python -m scripts.run_step2_validation
```

### 7. Run GA Experiments (all 243 configs, ~15–30 min)

```bash
python -m scripts.run_experiments
```

### Docker

```bash
docker build -t university-timetable-optimizer .
docker run -p 8000:8000 university-timetable-optimizer
```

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
| `POST` | `/api/schedule/genetic` | Run GA optimizer |
| `POST` | `/api/schedule/compare` | Compare baseline vs GA |
| `POST` | `/api/validate` | Validate dataset constraints |

### Export & Analytics

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/export/csv` | Download timetable as CSV |
| `GET` | `/api/experiments` | Load GA experiment results |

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

## 📊 Step 2: Scenario Generation, Validation & Data-Quality Evidence

- **Scenario Generation Guide:** [`docs/scenario_generation_guide.md`](docs/scenario_generation_guide.md) — full documentation of all 5 original scenarios, 3 benchmark dataset sizes, fixed random seeds, input constraints, and exact reproduction commands.
- **Data-Quality & Invalid-Data Report:** [`docs/step2_data_quality_report.md`](docs/step2_data_quality_report.md) — verified validation coverage across all scenarios, benchmark datasets, and 8 invalid-data fixtures.
- **Validation Results Matrix (CSV):** [`results/reports/step2_validation_results.csv`](results/reports/step2_validation_results.csv)
- **Pytest Execution Evidence:** [`results/reports/step2_test_execution.txt`](results/reports/step2_test_execution.txt)
- **Invalid-Data Test Fixtures:** [`backend/tests/fixtures/invalid_datasets/`](backend/tests/fixtures/invalid_datasets/)
- **Data-Inspection Notebook:** [`docs/step2_data_inspection.ipynb`](docs/step2_data_inspection.ipynb)

### Step 2 Reproduction & Validation Commands

```bash
# Generate all 5 seeded scenarios (seeds 42-46)
python -m backend.app.services.scenario_generator --seed 42

# Generate all 3 deterministic benchmark datasets (small, medium, large)
python -m scripts.generate_datasets --dataset all --seed 42

# Run Step 2 validation audit (generates results/reports/step2_validation_results.csv)
python -m scripts.run_step2_validation

# Run complete automated pytest suite (47 tests)
python -m pytest -c config/pytest.ini -v --tb=short
```

---

## 📄 License

Academic Capstone Project &bull; SC05 Milestone 2
