# Google OR-Tools CP-SAT & Hybrid Optimization — UniOptima AI (Phase 4)

## Implementation (`backend/app/algorithms/cpsat_hybrid.py`)
- **Solver**: Google OR-Tools `cp_model.CpModel` + `cp_model.CpSolver` (`ortools 9.15.6755`).
- **Decision Variables**: Boolean `x[session_idx, room_idx, slot_idx]` created only for capacity-compatible and lab-compatible rooms.
- **Hard Constraints**:
  - Every required weekly session scheduled exactly once (`AddExactlyOne`).
  - No classroom, faculty, or student cohort double-booking (`AddAtMostOne`).
  - Lunch break (`13:00–14:00`) and academic holiday exclusion.
  - Mandatory locked assignment preservation (`x == 1`).
- **Hybrid Strategy (`Greedy + CP-SAT`)**: Accepts `solution_hint` via `model.AddHint(...)` to warm-start CP-SAT.
- **Multi-Objective Pareto Alternatives (`generate_pareto_alternatives`)**: Generates 4 feasible trade-off schedules (`student_friendly`, `faculty_friendly`, `resource_efficient`, `balanced`).
- **Independent Verification**: Every CP-SAT output is independently verified by `evaluate_advanced_constraints()` and reports exact solver status (`OPTIMAL`, `FEASIBLE`, `INFEASIBLE`, `UNKNOWN`).
