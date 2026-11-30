# Step 5 — Product V1 Documentation (UniOptima)

## Overview
Product V1 delivers an interactive web interface for the **University Timetable Optimizer** built purely with **HTML5, CSS3, and Vanilla JavaScript** (no React/Angular/Vue), connected directly to the existing **Python FastAPI** backend and real scheduling algorithms (`BaselineScheduler` and `GeneticAlgorithmScheduler`).

## Interface Sections

### A. Dashboard
- Displays project title, description, and overview of both scheduling algorithms (Greedy Baseline vs. Multi-Objective GA).
- Provides clear 3-step usage instructions and live backend connectivity status.
- Displays live dataset statistics (Active Dataset, Courses, Required Sessions, Cohorts, Faculty, Rooms, Timeslots).
- Simple 3-tab navigation: **Timetable Studio**, **Benchmark & Experiments**, and **Dataset & Validation**.

### B. Input & Dataset Management
- Switch between built-in CSV datasets (`default`, `small`, `medium`, `large`) via `POST /api/datasets/select`.
- Inspect all 5 input tables (Courses, Faculty, Rooms, Cohorts, Timeslots) in the **Dataset & Validation** tab.
- Upload custom CSV files via `POST /api/datasets/upload`.
- Configure supported GA hyperparameters: Population Size, Generations, Mutation Rate, Crossover Rate, and Random Seed.

### C. Algorithm Selection & Comparison
- **Generate Timetable (Greedy Baseline):** Calls `POST /api/schedule/baseline`.
- **Optimize Timetable (Genetic Algorithm):** Calls `POST /api/schedule/genetic`.
- **Compare Both Algorithms:** Calls `POST /api/schedule/compare` to benchmark Greedy vs. GA side-by-side on the active dataset.

### D. Results & Export
- **Timetable Views:** Master grid plus Faculty-wise, Room-wise, and Cohort-wise perspectives.
- **Metrics & Quality:** Fitness score, hard/soft constraint violation counts, execution time (ms), room utilization %, and soft objective breakdown bars.
- **Conflict Detection:** Inline violation list from the common `ConstraintValidator` with conflict-free status indicator.
- **CSV Export:** One-click download via `GET /api/export/csv`.

## Running Locally

```bash
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --reload --host 127.0.0.1 --port 8000
```

Then open: `http://127.0.0.1:8000/static/index.html` (OpenAPI docs at `http://127.0.0.1:8000/docs`).
