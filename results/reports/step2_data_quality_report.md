# Step 2 Data-Quality & Scenario Coverage Report

- **Total Scenarios Generated:** 5
- **Feasible Scenarios:** 4
- **Invalid Scenarios:** 1
- **Base Random Seed:** 42

## Scenario Summary

| Scenario | Category | Expected Feasible | Actual Feasible | Missing | Duplicates | Hard Violations | Fitness | Violation Codes |
|---|---|---|---|---|---|---|---|---|
| `small_feasible` | Small & Simple | True | True | 0 | 0 | 0 | 907.11 | `NONE` |
| `typical_feasible` | Typical / Normal | True | True | 0 | 0 | 0 | 717.57 | `NONE` |
| `large_feasible` | Large Scale | True | True | 0 | 0 | 0 | 667.02 | `NONE` |
| `edge_tight_capacity` | Boundary / Edge Case | True | True | 0 | 0 | 0 | 1000.0 | `NONE` |
| `invalid_capacity_and_lab` | Intentionally Invalid | False | False | 0 | 0 | 12 | 94.34 | `CAPACITY_DEFICIT;LAB_REQUIRED` |

## Dataset Sizes

| Scenario | Cohorts | Courses | Faculty | Rooms | Timeslots | Assignments |
|---|---|---|---|---|---|---|
| `small_feasible` | 2 | 4 | 2 | 3 | 10 | 8 |
| `typical_feasible` | 3 | 9 | 4 | 5 | 20 | 18 |
| `large_feasible` | 5 | 15 | 6 | 7 | 30 | 30 |
| `edge_tight_capacity` | 2 | 4 | 2 | 3 | 12 | 8 |
| `invalid_capacity_and_lab` | 2 | 4 | 2 | 3 | 10 | 8 |
