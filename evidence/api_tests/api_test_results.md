# API Test Results — M2

## Test Environment
- Server: uvicorn, http://127.0.0.1:8000
- Date: November 2026
- Dataset: Small (default)

## Health Check

**GET /api/health**
```json
{"status": "ok", "version": "2.0.0"}
```
✅ PASS

## List Datasets

**GET /api/datasets**
```json
{
  "available": ["small", "medium", "large"],
  "active": "small",
  "count": 3
}
```
✅ PASS

## Get Dataset

**GET /api/data?dataset=small**
```json
{
  "courses": [...],
  "rooms": [...],
  "faculty": [...],
  "cohorts": [...],
  "timeslots": [...],
  "is_valid": true,
  "validation_errors": []
}
```
✅ PASS

## Run Greedy Baseline

**POST /api/schedule/baseline**
Request:
```json
{"sort_strategy": "degree"}
```
Response (sample):
```json
{
  "assignments": [...],
  "metrics": {
    "fitness_score": 297.62,
    "hard_violations_count": 0,
    "soft_violations_count": 15,
    "execution_time_ms": 45.3
  }
}
```
✅ PASS — 0 hard violations, feasible timetable generated

## Run Genetic Algorithm

**POST /api/schedule/genetic**
Request:
```json
{
  "population_size": 50,
  "generations": 100,
  "mutation_rate": 0.01,
  "crossover_rate": 0.90,
  "seed": 42
}
```
Response (sample):
```json
{
  "assignments": [...],
  "metrics": {
    "fitness_score": 806.45,
    "hard_violations_count": 0,
    "soft_violations_count": 4,
    "soft_penalties_score": 128.0,
    "objective_breakdown": {
      "hard_penalty": 0,
      "soft_penalty": 128.0,
      "cohort_gaps": 24.0,
      "faculty_gaps": 16.0,
      "faculty_workload_balance": 48.0,
      "room_capacity_allocation": 40.0
    }
  }
}
```
✅ PASS — Fitness 806.45 vs Baseline 297.62 (+171% improvement)

## Validate Dataset

**POST /api/validate?dataset=small**
Response:
```json
{
  "conflict_free": true,
  "hard_violations": 0,
  "soft_violations": 0,
  "violations": []
}
```
✅ PASS

## Export CSV

**GET /api/export/csv**
- Returns `timetable_small_<timestamp>.csv`
- 45 rows (one per session)
- Columns: assignment_id, course_id, course_name, cohort_id, faculty_id, room_id, timeslot_id, day, start_time, end_time

✅ PASS

## Get Experiments

**GET /api/experiments**
- Returns parsed `ga_comparison.csv`
- 9 rows (3 datasets × 3 methods: Baseline, Best GA, Mean GA)

✅ PASS

## Summary

| Endpoint | Status |
|---|---|
| GET /api/health | ✅ |
| GET /api/datasets | ✅ |
| GET /api/data | ✅ |
| POST /api/schedule/baseline | ✅ |
| POST /api/schedule/genetic | ✅ |
| POST /api/validate | ✅ |
| GET /api/export/csv | ✅ |
| GET /api/experiments | ✅ |

**All 8 tested endpoints returned correct responses.**
