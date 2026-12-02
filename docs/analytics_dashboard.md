# Advanced Analytics Dashboard Documentation

This document describes the architecture, formulas, API endpoints, visualizations, export system, and testing instructions for the **Advanced Analytics Dashboard** in the University Timetable Optimizer.

---

## 1. Analytics Architecture

All analytics calculations execute server-side in `backend/app/services/analytics.py` (`compute_timetable_analytics`) directly from:
- The active `TimetableDataset` (courses, faculty, rooms, cohorts, timeslots)
- The latest generated schedule (`latest_schedule` from Greedy or Genetic Algorithm)
- Authoritative hard/soft violations produced by `ConstraintValidator`
- Saved benchmark outputs in `results/reports/advanced_benchmark_report.json`

The frontend (`frontend/index.html`, `frontend/css/style.css`, `frontend/js/app.js`) renders interactive **Chart.js** visualizations and tables without duplicating calculation logic or using hardcoded metrics.

---

## 2. KPI Calculation Formulas

- **Scheduling Completion (%):**
  $$\text{Completion (\%)} = \frac{\text{Scheduled Sessions}}{\text{Total Required Sessions}} \times 100$$

- **Faculty Workload Classification (Configurable Thresholds):**
  Let $h$ be assigned teaching hours and $M$ be `max_hours_per_week`, with configurable ratios `low_load_ratio = 0.40` and `high_load_ratio = 0.85`:
  - `Overloaded`: $h > M$
  - `High`: $0.85 M \le h \le M$
  - `Balanced`: $0.40 M \le h < 0.85 M$
  - `Low`: $h < 0.40 M$

- **Room Utilization (%):**
  $$\text{Room Utilization (\%)} = \frac{\text{Occupied Room Slots}}{\text{Total Available Room Slots}} \times 100$$
  Where $\text{Total Available Room Slots} = |\text{Filtered Rooms}| \times |\text{Filtered Valid Timeslots}|$.

- **Optimization Improvement (%):**
  $$\text{Improvement (\%)} = \frac{\text{Final Best Fitness} - \text{Initial Generation Fitness}}{\text{Initial Generation Fitness}} \times 100$$

---

## 3. Conflict Classification (ConstraintValidator Source of Truth)

All hard violations come strictly from `ConstraintValidator` and are grouped into 6 categories:
1. **Faculty Double-Booking** (`FACULTY_DOUBLE_BOOKED`)
2. **Classroom Double-Booking** (`ROOM_DOUBLE_BOOKED`)
3. **Cohort Overlapping** (`COHORT_DOUBLE_BOOKED`)
4. **Room Capacity Violations** (`CAPACITY_DEFICIT`)
5. **Faculty Availability Violations** (`FACULTY_UNAVAILABLE`, `FACULTY_WEEKLY_OVERLOAD`)
6. **Invalid Assignments** (`LAB_REQUIRED`, `INVALID_ROOM_ID`, `INVALID_TIMESLOT_ID`, `INVALID_FACULTY_ID`, `MISSING_REQUIRED_SESSIONS`)

---

## 4. Backend API Endpoints

All endpoints accept optional query filters (`dataset`, `faculty_id`, `room_id`, `course_id`, `cohort_id`, `day`) and return HTTP `400` on invalid filter values:

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/analytics` | Unified analytics payload (all 6 KPIs, faculty, rooms, conflicts, optimization, unscheduled) |
| `GET` | `/api/analytics/overview` | 6 KPI summary groups |
| `GET` | `/api/analytics/faculty-workload` | Faculty workload breakdown & configurable status classification |
| `GET` | `/api/analytics/room-utilization` | Classroom utilization ranking & occupied/available slot counts |
| `GET` | `/api/analytics/conflicts` | Hard conflict category counts & detailed conflict rows |
| `GET` | `/api/analytics/optimization-performance` | Active optimization score, runtime, convergence history, & Greedy vs GA comparison |
| `GET` | `/api/analytics/unscheduled-classes` | Unscheduled courses & diagnosed failure reasons |
| `GET` | `/api/analytics/greedy-vs-ga` | Saved Greedy vs Genetic Algorithm benchmark summary |
| `GET` | `/api/analytics/export/pdf` | Printable 2-page A4 Analytics PDF report (respecting active filters) |
| `GET` | `/api/analytics/export/csv/{report_type}` | Filtered CSV download for `faculty-workload`, `room-utilization`, `conflicts`, `unscheduled-classes`, or `optimization-comparison` |

---

## 5. Visualizations & Exports

- **Charts:** Uses **Chart.js 4** (with HTML5 Canvas fallback if offline) for responsive tooltips and legends across:
  - Faculty Workload Bar Chart
  - Room Utilization Bar Chart & Occupied vs Available Doughnut Chart
  - Scheduling Conflicts Distribution Chart
  - Greedy vs GA Comparison Bar Chart & GA Convergence Line Chart
  - Scheduled vs Unscheduled Sessions Doughnut Chart
- **Exports:** Users can download a full **PDF Analytics Report** or choose any of the **5 separate CSV reports** from the Analytics toolbar.

---

## 6. Testing Instructions

```powershell
cd university-timetable-optimizer
.\.venv\Scripts\python.exe -m pytest backend/tests/test_analytics_api.py backend/tests/test_optimization_engine.py -v
```
