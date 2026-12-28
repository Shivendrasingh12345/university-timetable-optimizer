# Examination Management, Seating & Invigilator Allocation — UniOptima AI (Phase 5)

## Examination Modules (`backend/app/services/phase5_services.py` & `/api/v1/campus/exams/*`)
- **Exam Sessions**: Supports `mid_semester`, `end_semester`, `practical`, and `supplementary` sessions with Draft → Approved → Published workflow.
- **Subject-Interleaved Seating Allocation (`generate_seating_plan`)**:
  - Generates row/column seat labels (`R1-C1` .. `Rm-Cn`), excludes `unavailable_seats`, checks total capacity (returns HTTP `409` if infeasible), and round-robin interleaves subjects so adjacent seats do not share the same course when multiple courses are seated.
- **Fair Invigilator Allocation (`allocate_invigilators`)**:
  - Assigns available faculty to exam rooms prioritized by lowest prior invigilation duty count; returns HTTP `409` if insufficient invigilators are available.
