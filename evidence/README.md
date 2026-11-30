# Evidence Folder — University Timetable Optimizer (M2)

This folder contains evidence for the completed M2 development stage.

## Structure

```
evidence/
├── screenshots/          — Application screenshots (collected during demo)
├── test_results/         — pytest output and test reports
└── api_tests/            — API endpoint test results
```

## Screenshots

Screenshots are taken from the running application at `http://127.0.0.1:8000/static/index.html`.

Expected screenshots to capture:
1. Dashboard main view (Product V2)
2. Generated timetable (Master View)
3. Faculty-wise timetable view
4. Room-wise timetable view
5. Cohort-wise timetable view
6. Conflict detection panel (with violations shown)
7. Conflict-free status indicator
8. Objective breakdown bars
9. GA experiment results table
10. Dataset switcher dropdown
11. CSV upload form
12. Fitness score display

## Test Results

Run tests with:
```bash
.\.venv\Scripts\python.exe -m pytest -c config/pytest.ini -v 2>&1 | Tee-Object evidence\test_results\pytest_output.txt
```

## API Tests

The backend API can be tested at:
- `http://127.0.0.1:8000/docs` — Swagger UI (auto-generated)
- `http://127.0.0.1:8000/api/health` — Health check
- `http://127.0.0.1:8000/api/datasets` — List datasets

Key API test commands:
```bash
curl http://127.0.0.1:8000/api/health
curl http://127.0.0.1:8000/api/datasets
curl -X POST http://127.0.0.1:8000/api/schedule/baseline -H "Content-Type: application/json" -d "{\"sort_strategy\": \"degree\"}"
curl -X POST http://127.0.0.1:8000/api/schedule/genetic -H "Content-Type: application/json" -d "{\"population_size\": 50, \"generations\": 100, \"seed\": 42}"
```
