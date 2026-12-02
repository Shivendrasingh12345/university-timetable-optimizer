# API Documentation — University Timetable Optimizer

Interactive API explorers are served automatically by FastAPI:
- **Swagger UI:** `/docs`
- **ReDoc:** `/redoc`
- **OpenAPI 3.1 Schema:** `/openapi.json`

---

## 1. Health & Service Info

| Method | Endpoint | Status Codes | Description |
|---|---|---|---|
| `GET` | `/health` | `200` | Application health & readiness probe (used by Docker & Render) |
| `GET` | `/api/health` | `200` | API health check |
| `GET` | `/` | `200` | Root service links (`/docs`, `/redoc`, `/health`, `/static/index.html`) |

**Example Response (`200 OK`):**
```json
{
  "status": "healthy",
  "service": "University Timetable Optimizer API",
  "version": "2.0.0",
  "environment": "production"
}
```

---

## 2. Dataset Management

| Method | Endpoint | Status Codes | Description |
|---|---|---|---|
| `GET` | `/api/datasets` | `200` | List available datasets (`default`, `small`, `medium`, `large`, `custom`) |
| `GET` | `/api/data?dataset=<name>` | `200`, `404` | Retrieve dataset records + validation status |
| `POST` | `/api/datasets/select` | `200`, `400`, `404` | Switch active dataset |
| `POST` | `/api/datasets/upload` | `200`, `400` | Upload & validate 5 CSV files (`multipart/form-data`) |
| `POST` | `/api/datasets/upload-json` | `200`, `400` | Upload & validate 5 CSV strings via JSON |

---

## 3. Scheduling & Optimization

| Method | Endpoint | Status Codes | Description |
|---|---|---|---|
| `POST` | `/api/schedule/baseline` | `200`, `400`, `404` | Run Greedy Baseline Heuristic scheduler |
| `POST` | `/api/schedule/genetic` | `200`, `400`, `404`, `422` | Run Multi-Objective GA (`tournament`/`roulette`, `enable_repair`, returns `repair_stats`) |
| `POST` | `/api/schedule/compare` | `200`, `400`, `404` | Side-by-side Greedy vs GA comparison |
| `POST` | `/api/schedule/experiments` | `200`, `400`, `404`, `422` | Seed-controlled repeated GA experiments (mean/best/worst/std, feasibility rate) |
| `GET` | `/api/schedule/results` | `200` | Retrieve latest optimization metrics, repair stats, and convergence history |
| `GET` | `/api/schedule/violations` | `200` | Retrieve latest hard and soft constraint violations |
| `POST` | `/api/validate` | `200`, `422` | Validate custom assignment list against all constraints |

**Example Request (`POST /api/schedule/genetic`):**
```json
{
  "dataset_name": "small",
  "population_size": 50,
  "generations": 100,
  "mutation_rate": 0.05,
  "crossover_rate": 0.80,
  "elitism_count": 2,
  "selection_strategy": "tournament",
  "enable_repair": true,
  "seed": 42
}
```

---

## 4. Timetable Retrieval & Exports

| Method | Endpoint | Status Codes | Description |
|---|---|---|---|
| `GET` | `/api/timetable` | `200`, `400` | Filtered timetable (`faculty_id`, `room_id`, `course_id`, `cohort_id`, `day`) |
| `GET` | `/api/dashboard/stats` | `200`, `404` | Live dashboard KPI overview |
| `GET` | `/api/export/csv` | `200`, `400` | Download filtered timetable CSV |
| `GET` | `/api/export/pdf` | `200`, `400` | Download printable landscape timetable PDF |

---

## 5. Advanced Analytics & Analytics Exports

| Method | Endpoint | Status Codes | Description |
|---|---|---|---|
| `GET` | `/api/analytics` | `200`, `400` | Unified analytics payload (6 KPIs, faculty, rooms, conflicts, optimization, unscheduled) |
| `GET` | `/api/analytics/overview` | `200`, `400` | 6 KPI summary groups |
| `GET` | `/api/analytics/faculty-workload` | `200`, `400` | Faculty workload metrics & configurable status |
| `GET` | `/api/analytics/room-utilization` | `200`, `400` | Room utilization ranking & slot breakdown |
| `GET` | `/api/analytics/conflicts` | `200`, `400` | Hard conflict categories & detailed table |
| `GET` | `/api/analytics/optimization-performance` | `200`, `400` | Optimization performance & convergence |
| `GET` | `/api/analytics/unscheduled-classes` | `200`, `400` | Unscheduled course diagnostics |
| `GET` | `/api/analytics/greedy-vs-ga` | `200`, `400` | Saved Greedy vs GA benchmark summary |
| `GET` | `/api/analytics/export/pdf` | `200`, `400` | Download multi-section Analytics PDF report |
| `GET` | `/api/analytics/export/csv/{report_type}` | `200`, `400` | Download CSV for `faculty-workload`, `room-utilization`, `conflicts`, `unscheduled-classes`, or `optimization-comparison` |

---

## 6. Error Handling

- **`400 Bad Request`:** Invalid filter IDs (`faculty_id`, `room_id`, `course_id`, `cohort_id`, `day`), invalid CSV upload, or unsupported `report_type`.
- **`404 Not Found`:** Requested dataset key does not exist.
- **`422 Unprocessable Entity`:** Pydantic schema validation failure (e.g., out-of-range GA hyperparameters).
- **`500 Internal Server Error`:** Safe JSON error message without exposing internal stack traces.
