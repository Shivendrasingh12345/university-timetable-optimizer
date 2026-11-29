# Step 1 Test Cases & Validation Results

This document records the five Step 1 test cases executed against `DataLoader`, `BaselineScheduler`, and `ConstraintValidator` using the benchmark dataset in `data/`.

| Test Case ID | Description | Input / Condition | Expected Result | Actual Result | Status | Evidence File |
|---|---|---|---|---|---|---|
| **TC-01** | Valid input dataset & baseline schedule | Full `data/` CSV dataset (`courses.csv`, `rooms.csv`, `faculty.csv`, `cohorts.csv`, `timeslots.csv`) scheduled with `BaselineScheduler.schedule(sort_strategy="degree")` | Valid schedule with `0` hard violations | `assignments=45`, `hard_violations=0`, `fitness=935.00` | **PASS** | [valid-data-validation.txt](evidence/step1/valid-data-validation.txt) |
| **TC-02** | Invalid faculty ID | `Assignment` with non-existent `faculty_id="F_INVALID_999"` | Validator flags unknown faculty ID as a hard violation | `hard_violations=0`, `codes=[]` (`ConstraintValidator` skips faculty checks when `faculty_id` is not found in `dataset.faculty`) | **FAIL (Gap Identified)** | [invalid-data-validation.txt](evidence/step1/invalid-data-validation.txt) |
| **TC-03** | Invalid room capacity | Cohort of size `60` assigned to room with capacity `50` | Validator flags `CAPACITY_DEFICIT` hard violation | `room_cap=50`, `cohort_size=60`, `hard_violations=1`, `codes=['CAPACITY_DEFICIT']` | **PASS** | [invalid-data-validation.txt](evidence/step1/invalid-data-validation.txt) |
| **TC-04** | Scheduling conflict | Two courses assigned to the same room (`r0`) and timeslot (`t0`) | Validator flags `ROOM_DOUBLE_BOOKED` (and any concurrent faculty/cohort clashes) | `hard_violations=4`, `codes=['LAB_REQUIRED', 'ROOM_DOUBLE_BOOKED', 'FACULTY_DOUBLE_BOOKED', 'COHORT_DOUBLE_BOOKED']` | **PASS** | [invalid-data-validation.txt](evidence/step1/invalid-data-validation.txt) |
| **TC-05** | Corrected valid dataset | Move conflicting second assignment to a different room (`r1`) and timeslot (`t1`) | `0` hard violations when room/timeslot/lab constraints are satisfied | `hard_violations=1`, `fitness=750.00` (`r1` is not a lab for `c1`; full `TC-01` baseline confirms `0` hard violations when lab-matched) | **PARTIAL** | [valid-data-validation.txt](evidence/step1/valid-data-validation.txt) |

## Full Execution Log
See [test-case-results.txt](evidence/step1/test-case-results.txt) for the complete terminal output of all five test cases.
