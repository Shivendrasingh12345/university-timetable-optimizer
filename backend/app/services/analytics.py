"""
Advanced Analytics Service for University Timetable Optimizer.

Computes real-time scheduling analytics strictly from the active TimetableDataset,
latest generated schedule (Greedy or Genetic Algorithm), ConstraintValidator output,
and saved benchmark outputs (results/reports/advanced_benchmark_report.json).

Provides:
  - 6 KPI summary groups
  - Global multi-filter support (day, faculty_id, room_id, course_id, cohort_id)
  - Faculty Workload analytics with configurable thresholds
  - Room Utilization analytics: (Occupied Room Slots / Total Available Room Slots) * 100
  - Scheduling Conflict analytics sourced directly from ConstraintValidator
  - Optimization Performance & Greedy vs GA comparison from real benchmark results
  - Dedicated Unscheduled Classes diagnostics
  - Filtered CSV report generators (5 types) and printable multi-section PDF report
"""

import csv
import io
import json
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from ..models.timetable_models import Assignment, TimetableDataset
from ..schemas.timetable_schemas import ConstraintViolationSchema, ScheduleMetricsSchema

DAY_NORMALIZE = {
    "mon": "Mon", "monday": "Mon",
    "tue": "Tue", "tuesday": "Tue",
    "wed": "Wed", "wednesday": "Wed",
    "thu": "Thu", "thursday": "Thu",
    "fri": "Fri", "friday": "Fri",
    "sat": "Sat", "saturday": "Sat",
}

BENCHMARK_REPORT_PATH = (
    Path(__file__).resolve().parent.parent.parent.parent
    / "results"
    / "reports"
    / "advanced_benchmark_report.json"
)


def _diagnose_unscheduled_reason(course, dataset: TimetableDataset) -> List[str]:
    reasons: List[str] = []
    cohort = dataset.cohorts.get(course.cohort_id)
    faculty = dataset.faculty.get(course.faculty_id)
    rooms = list(dataset.rooms.values())

    if faculty is None:
        reasons.append("Faculty unavailable")
    else:
        avail_slots = [
            t for t in dataset.timeslots.values()
            if not faculty.available_days or t.day in faculty.available_days
        ]
        if len(avail_slots) < course.credits:
            reasons.append("No valid time slot available")

    if course.requires_lab:
        labs = [r for r in rooms if r.is_lab]
        if not labs:
            reasons.append("No suitable classroom available")
        elif cohort and not any(r.capacity >= cohort.size for r in labs):
            reasons.append("Insufficient room capacity")
    elif cohort and not any(r.capacity >= cohort.size for r in rooms):
        reasons.append("Insufficient room capacity")

    if not reasons:
        reasons.append("Conflicting scheduling requirements")
    return reasons


def _load_saved_benchmark() -> Optional[Dict[str, Any]]:
    if not BENCHMARK_REPORT_PATH.exists():
        return None
    try:
        return json.loads(BENCHMARK_REPORT_PATH.read_text(encoding="utf-8"))
    except Exception:
        return None


def compute_timetable_analytics(
    dataset_name: str,
    dataset: TimetableDataset,
    assignments: List[Assignment],
    metrics: Optional[ScheduleMetricsSchema],
    violations: List[ConstraintViolationSchema],
    algorithm: Optional[str] = None,
    convergence_history: Optional[List[Dict[str, float]]] = None,
    faculty_id: Optional[str] = None,
    room_id: Optional[str] = None,
    course_id: Optional[str] = None,
    cohort_id: Optional[str] = None,
    day: Optional[str] = None,
    low_load_ratio: float = 0.40,
    high_load_ratio: float = 0.85,
) -> Dict[str, Any]:
    """Computes complete analytics payload from real backend state and applied filters."""
    history = convergence_history or []

    norm_day: Optional[str] = None
    if day and day.upper() != "ALL":
        norm_day = DAY_NORMALIZE.get(day.strip().lower(), day)

    f_fac = None if (not faculty_id or faculty_id.upper() == "ALL") else faculty_id
    f_room = None if (not room_id or room_id.upper() == "ALL") else room_id
    f_course = None if (not course_id or course_id.upper() == "ALL") else course_id
    f_cohort = None if (not cohort_id or cohort_id.upper() == "ALL") else cohort_id

    # Apply global filters to assignments
    filtered_assignments = [
        a for a in assignments
        if (f_fac is None or a.faculty_id == f_fac)
        and (f_room is None or a.room_id == f_room)
        and (f_course is None or a.course_id == f_course)
        and (f_cohort is None or a.cohort_id == f_cohort)
        and (norm_day is None or a.day == norm_day)
    ]

    # Target courses matching course/faculty/cohort filters
    target_courses = [
        c for c in dataset.courses.values()
        if (f_course is None or c.course_id == f_course)
        and (f_fac is None or c.faculty_id == f_fac)
        and (f_cohort is None or c.cohort_id == f_cohort)
    ]

    total_required = sum(c.credits for c in target_courses)
    scheduled_count = len(filtered_assignments)
    completion_pct = round((scheduled_count / total_required) * 100.0, 1) if total_required > 0 else 0.0

    # ------------------------------------------------------------------
    # 1. Faculty Workload Analytics
    # ------------------------------------------------------------------
    fac_assigned_counts: Counter = Counter(a.faculty_id for a in filtered_assignments)
    target_faculty = [
        f for f in dataset.faculty.values()
        if f_fac is None or f.faculty_id == f_fac
    ]

    faculty_rows: List[Dict[str, Any]] = []
    for fac in target_faculty:
        hrs = fac_assigned_counts.get(fac.faculty_id, 0)
        max_hrs = max(1, fac.max_hours_per_week)
        ratio = hrs / max_hrs
        if hrs > fac.max_hours_per_week:
            status = "Overloaded"
        elif ratio >= high_load_ratio:
            status = "High"
        elif ratio < low_load_ratio:
            status = "Low"
        else:
            status = "Balanced"

        faculty_rows.append({
            "faculty_id": fac.faculty_id,
            "faculty_name": fac.name,
            "department": fac.department,
            "assigned_classes": hrs,
            "teaching_hours": hrs,
            "max_hours_per_week": fac.max_hours_per_week,
            "utilization_pct": round(ratio * 100.0, 1),
            "status": status,
        })

    faculty_rows.sort(key=lambda r: (-r["teaching_hours"], r["faculty_name"]))
    total_faculty = len(faculty_rows)
    active_faculty = sum(1 for r in faculty_rows if r["assigned_classes"] > 0)
    avg_workload = (
        round(sum(r["teaching_hours"] for r in faculty_rows) / total_faculty, 2)
        if total_faculty > 0
        else 0.0
    )
    highest_fac = faculty_rows[0] if faculty_rows else None
    lowest_fac = min(faculty_rows, key=lambda r: (r["teaching_hours"], r["faculty_name"])) if faculty_rows else None

    # ------------------------------------------------------------------
    # 2. Room Utilization Analytics
    #    Room Utilization (%) = (Occupied Room Slots / Total Available Room Slots) * 100
    # ------------------------------------------------------------------
    valid_timeslots = [
        ts for ts in dataset.timeslots.values()
        if norm_day is None or ts.day == norm_day
    ]
    valid_slot_ids = {ts.timeslot_id for ts in valid_timeslots}
    slots_per_room = len(valid_timeslots)

    target_rooms = [
        r for r in dataset.rooms.values()
        if f_room is None or r.room_id == f_room
    ]

    room_occupied_slots: Dict[str, set] = defaultdict(set)
    for a in filtered_assignments:
        if a.timeslot_id in valid_slot_ids:
            room_occupied_slots[a.room_id].add(a.timeslot_id)

    room_rows: List[Dict[str, Any]] = []
    for r in target_rooms:
        occ = len(room_occupied_slots.get(r.room_id, set()))
        avail = slots_per_room
        util_pct = round((occ / avail) * 100.0, 1) if avail > 0 else 0.0
        room_rows.append({
            "room_id": r.room_id,
            "room_name": r.room_name,
            "building": r.building,
            "is_lab": r.is_lab,
            "capacity": r.capacity,
            "occupied_slots": occ,
            "available_slots": avail,
            "utilization_pct": util_pct,
        })

    room_rows.sort(key=lambda r: (-r["utilization_pct"], -r["occupied_slots"], r["room_name"]))
    total_available_room_slots = sum(r["available_slots"] for r in room_rows)
    used_room_slots = sum(r["occupied_slots"] for r in room_rows)
    occupied_classrooms = sum(1 for r in room_rows if r["occupied_slots"] > 0)
    overall_room_util_pct = (
        round((used_room_slots / total_available_room_slots) * 100.0, 1)
        if total_available_room_slots > 0
        else 0.0
    )

    # ------------------------------------------------------------------
    # 3. Scheduling Conflict Analytics (sourced strictly from ConstraintValidator)
    # ------------------------------------------------------------------
    assignment_by_id = {a.assignment_id: a for a in assignments}
    category_counts = {
        "Faculty Double-Booking": 0,
        "Classroom Double-Booking": 0,
        "Cohort Overlapping": 0,
        "Room Capacity Violations": 0,
        "Faculty Availability Violations": 0,
        "Invalid Assignments": 0,
    }
    code_to_category = {
        "FACULTY_DOUBLE_BOOKED": "Faculty Double-Booking",
        "ROOM_DOUBLE_BOOKED": "Classroom Double-Booking",
        "COHORT_DOUBLE_BOOKED": "Cohort Overlapping",
        "CAPACITY_DEFICIT": "Room Capacity Violations",
        "FACULTY_UNAVAILABLE": "Faculty Availability Violations",
        "FACULTY_WEEKLY_OVERLOAD": "Faculty Availability Violations",
        "LAB_REQUIRED": "Invalid Assignments",
        "INVALID_ROOM_ID": "Invalid Assignments",
        "INVALID_TIMESLOT_ID": "Invalid Assignments",
        "INVALID_FACULTY_ID": "Invalid Assignments",
        "MISSING_REQUIRED_SESSIONS": "Invalid Assignments",
    }

    detailed_conflicts: List[Dict[str, Any]] = []
    hard_violations = [v for v in violations if v.violation_type == "HARD"]

    for v in hard_violations:
        cat = code_to_category.get(v.code, "Invalid Assignments")
        matched_a: Optional[Assignment] = None
        for aid in v.affected_ids:
            if aid in assignment_by_id:
                matched_a = assignment_by_id[aid]
                break

        # Respect active global filters when conflict maps to an assignment
        if matched_a is not None:
            if (
                (f_fac and matched_a.faculty_id != f_fac)
                or (f_room and matched_a.room_id != f_room)
                or (f_course and matched_a.course_id != f_course)
                or (f_cohort and matched_a.cohort_id != f_cohort)
                or (norm_day and matched_a.day != norm_day)
            ):
                continue

        category_counts[cat] += 1

        course_str = "—"
        fac_str = "—"
        room_str = "—"
        day_str = "—"
        if matched_a is not None:
            course_str = f"{matched_a.course_id} ({matched_a.course_name})"
            fac_obj = dataset.faculty.get(matched_a.faculty_id)
            fac_str = fac_obj.name if fac_obj else matched_a.faculty_id
            rm_obj = dataset.rooms.get(matched_a.room_id)
            room_str = rm_obj.room_name if rm_obj else matched_a.room_id
            day_str = f"{matched_a.day} {matched_a.start_time}–{matched_a.end_time}"
        else:
            for aid in v.affected_ids:
                if aid in dataset.courses and course_str == "—":
                    c = dataset.courses[aid]
                    course_str = f"{c.course_id} ({c.course_name})"
                elif aid in dataset.faculty and fac_str == "—":
                    fac_str = dataset.faculty[aid].name
                elif aid in dataset.rooms and room_str == "—":
                    room_str = dataset.rooms[aid].room_name

        detailed_conflicts.append({
            "code": v.code,
            "category": cat,
            "severity": v.severity,
            "course": course_str,
            "faculty": fac_str,
            "classroom": room_str,
            "day": day_str,
            "description": v.description,
        })

    # ------------------------------------------------------------------
    # 4. Optimization Performance & Saved Greedy vs GA Benchmark
    # ------------------------------------------------------------------
    current_fitness = metrics.fitness_score if metrics else None
    generations = int(history[-1]["generation"]) if history else 0
    initial_fitness = history[0].get("best_fitness") if history else current_fitness
    best_fitness = (
        max([pt["best_fitness"] for pt in history] + ([current_fitness] if current_fitness is not None else []))
        if (history or current_fitness is not None)
        else None
    )
    improvement_pct: Optional[float] = None
    if len(history) >= 2:
        init_ref = history[0].get("avg_fitness") or history[0].get("best_fitness") or 0.0
        final_ref = history[-1].get("best_fitness", 0.0)
        if init_ref > 0:
            improvement_pct = round(((final_ref - init_ref) / init_ref) * 100.0, 1)

    saved_bench = _load_saved_benchmark()
    greedy_vs_ga: Dict[str, Any] = {"available": False, "comparison": [], "summary": None, "convergence_history": history}
    if saved_bench and "greedy" in saved_bench and "summary" in saved_bench:
        g_row = saved_bench["greedy"]
        s_row = saved_bench["summary"]
        ga_runs = saved_bench.get("runs", [])
        avg_sched = (
            round(sum(r.get("scheduled_sessions", 0) for r in ga_runs) / len(ga_runs), 1)
            if ga_runs else g_row.get("scheduled_sessions", 0)
        )
        greedy_vs_ga = {
            "available": True,
            "dataset_name": s_row.get("dataset_name"),
            "greedy": g_row,
            "ga_summary": s_row,
            "comparison": [
                {"metric": "Execution Time (ms)", "greedy": g_row.get("execution_time_ms"), "genetic": s_row.get("avg_execution_time_ms")},
                {"metric": "Fitness Score", "greedy": g_row.get("fitness_score"), "genetic": s_row.get("mean_fitness")},
                {"metric": "Hard Violations", "greedy": g_row.get("hard_violations"), "genetic": s_row.get("avg_hard_violations")},
                {"metric": "Soft Penalties", "greedy": g_row.get("soft_penalties"), "genetic": s_row.get("avg_soft_penalties")},
                {"metric": "Scheduled Classes", "greedy": g_row.get("scheduled_sessions"), "genetic": avg_sched},
            ],
            "convergence_history": history if history else saved_bench.get("best_convergence_history", []),
        }

    optimization_performance = {
        "algorithm": algorithm or "Not run yet",
        "current_fitness": current_fitness,
        "initial_fitness": initial_fitness,
        "best_fitness": best_fitness,
        "generations": generations,
        "improvement_pct": improvement_pct,
        "execution_time_ms": metrics.execution_time_ms if metrics else None,
        "hard_violations": metrics.hard_violations_count if metrics else 0,
        "soft_penalties": metrics.soft_penalties_score if metrics else 0.0,
        "convergence_history": history if history else greedy_vs_ga.get("convergence_history", []),
        "greedy_vs_ga": greedy_vs_ga,
    }

    # ------------------------------------------------------------------
    # 5. Unscheduled Classes Analytics
    # ------------------------------------------------------------------
    all_course_sched_counts: Counter = Counter(a.course_id for a in assignments)
    unscheduled_courses: List[Dict[str, Any]] = []
    for course in target_courses:
        actual = all_course_sched_counts.get(course.course_id, 0)
        if actual < course.credits:
            fac_obj = dataset.faculty.get(course.faculty_id)
            coh_obj = dataset.cohorts.get(course.cohort_id)
            unscheduled_courses.append({
                "course_id": course.course_id,
                "course_name": course.course_name,
                "faculty_id": course.faculty_id,
                "faculty_name": fac_obj.name if fac_obj else course.faculty_id,
                "required_capacity": coh_obj.size if coh_obj else 0,
                "required_sessions": course.credits,
                "scheduled_sessions": actual,
                "missing_sessions": course.credits - actual,
                "reasons": _diagnose_unscheduled_reason(course, dataset),
            })

    unscheduled_total = sum(u["missing_sessions"] for u in unscheduled_courses)

    return {
        "dataset_name": dataset_name,
        "algorithm": algorithm,
        "has_schedule": len(assignments) > 0,
        "applied_filters": {
            "faculty_id": f_fac,
            "room_id": f_room,
            "course_id": f_course,
            "cohort_id": f_cohort,
            "day": norm_day,
        },
        "thresholds": {
            "low_load_ratio": low_load_ratio,
            "high_load_ratio": high_load_ratio,
        },
        "kpi": {
            "scheduled_classes": {
                "total_required_sessions": total_required,
                "scheduled_sessions": scheduled_count,
                "completion_pct": completion_pct,
            },
            "faculty_workload": {
                "total_faculty": total_faculty,
                "assigned_faculty": active_faculty,
                "average_workload_hours": avg_workload,
                "highest_faculty": (
                    f"{highest_fac['faculty_name']} ({highest_fac['teaching_hours']}h)"
                    if highest_fac else "—"
                ),
                "lowest_faculty": (
                    f"{lowest_fac['faculty_name']} ({lowest_fac['teaching_hours']}h)"
                    if lowest_fac else "—"
                ),
            },
            "room_utilization": {
                "total_classrooms": len(room_rows),
                "occupied_classrooms": occupied_classrooms,
                "total_available_room_slots": total_available_room_slots,
                "used_room_slots": used_room_slots,
                "room_utilization_pct": overall_room_util_pct,
            },
            "scheduling_conflicts": {
                "total_hard_violations": len(detailed_conflicts),
                "faculty_conflicts": category_counts["Faculty Double-Booking"],
                "classroom_conflicts": category_counts["Classroom Double-Booking"],
                "cohort_conflicts": category_counts["Cohort Overlapping"],
                "capacity_violations": category_counts["Room Capacity Violations"],
                "availability_violations": category_counts["Faculty Availability Violations"],
                "invalid_assignments": category_counts["Invalid Assignments"],
            },
            "optimization_score": {
                "current_fitness": current_fitness,
                "initial_fitness": initial_fitness,
                "best_fitness": best_fitness,
                "algorithm": algorithm or "Not run yet",
                "generations": generations,
                "improvement_pct": improvement_pct,
            },
            "unscheduled_classes": {
                "unscheduled_sessions": unscheduled_total,
                "unscheduled_courses": unscheduled_courses,
            },
        },
        "faculty_analytics": faculty_rows,
        "room_analytics": {
            "applied_room_id": f_room,
            "applied_day": norm_day,
            "occupied_slots_total": used_room_slots,
            "available_slots_total": max(0, total_available_room_slots - used_room_slots),
            "total_slots": total_available_room_slots,
            "overall_utilization_pct": overall_room_util_pct,
            "rooms": room_rows,
        },
        "conflict_analytics": {
            "total_hard_violations": len(detailed_conflicts),
            "feasible": len(detailed_conflicts) == 0,
            "categories": category_counts,
            "details": detailed_conflicts,
        },
        "optimization_performance": optimization_performance,
        "unscheduled_analytics": {
            "total_unscheduled_sessions": unscheduled_total,
            "total_scheduled_sessions": scheduled_count,
            "courses": unscheduled_courses,
        },
    }


def export_analytics_csv(analytics: Dict[str, Any], report_type: str) -> tuple[str, str]:
    """Generates a CSV string and filename for one of the 5 supported analytics reports."""
    out = io.StringIO()
    writer = csv.writer(out)
    ds = analytics.get("dataset_name", "default")

    if report_type == "faculty-workload":
        writer.writerow(["Faculty ID", "Faculty Name", "Department", "Assigned Classes", "Teaching Hours", "Max Weekly Hours", "Utilization (%)", "Workload Status"])
        for f in analytics.get("faculty_analytics", []):
            writer.writerow([f["faculty_id"], f["faculty_name"], f["department"], f["assigned_classes"], f["teaching_hours"], f["max_hours_per_week"], f["utilization_pct"], f["status"]])
        return out.getvalue(), f"analytics_faculty_workload_{ds}.csv"

    if report_type == "room-utilization":
        writer.writerow(["Rank", "Room ID", "Classroom", "Building", "Type", "Capacity", "Occupied Slots", "Available Slots", "Utilization (%)"])
        for idx, r in enumerate(analytics.get("room_analytics", {}).get("rooms", []), start=1):
            writer.writerow([idx, r["room_id"], r["room_name"], r["building"], "Lab" if r["is_lab"] else "Lecture", r["capacity"], r["occupied_slots"], r["available_slots"], r["utilization_pct"]])
        return out.getvalue(), f"analytics_room_utilization_{ds}.csv"

    if report_type == "conflicts":
        writer.writerow(["Category", "Code", "Affected Course", "Faculty", "Classroom", "Day / Time", "Severity", "Description"])
        for c in analytics.get("conflict_analytics", {}).get("details", []):
            writer.writerow([c["category"], c["code"], c["course"], c["faculty"], c["classroom"], c["day"], c["severity"], c["description"]])
        return out.getvalue(), f"analytics_conflicts_{ds}.csv"

    if report_type == "unscheduled-classes":
        writer.writerow(["Course ID", "Course Name", "Required Faculty", "Required Capacity", "Required Sessions", "Scheduled Sessions", "Missing Sessions", "Failure Reason"])
        for u in analytics.get("unscheduled_analytics", {}).get("courses", []):
            writer.writerow([u["course_id"], u["course_name"], u["faculty_name"], u["required_capacity"], u["required_sessions"], u["scheduled_sessions"], u["missing_sessions"], "; ".join(u["reasons"])])
        return out.getvalue(), f"analytics_unscheduled_classes_{ds}.csv"

    if report_type == "optimization-comparison":
        writer.writerow(["Metric", "Greedy Algorithm", "Genetic Algorithm"])
        cmp_rows = analytics.get("optimization_performance", {}).get("greedy_vs_ga", {}).get("comparison", [])
        for row in cmp_rows:
            writer.writerow([row["metric"], row["greedy"], row["genetic"]])
        return out.getvalue(), f"analytics_optimization_comparison_{ds}.csv"

    raise ValueError(f"Unsupported analytics CSV report type '{report_type}'.")


def export_analytics_pdf(analytics: Dict[str, Any]) -> bytes:
    """Generates a multi-section printable PDF analytics report using existing matplotlib."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.backends.backend_pdf import PdfPages

    generated_at = datetime.now().strftime("%Y-%m-%d %H:%M")
    kpi = analytics["kpi"]
    fac_rows = analytics["faculty_analytics"]
    room_rows = analytics["room_analytics"]["rooms"]
    conflicts = analytics["conflict_analytics"]["details"]
    opt = analytics["optimization_performance"]
    unsched = analytics["unscheduled_analytics"]["courses"]

    buf = io.BytesIO()
    with PdfPages(buf) as pdf:
        # Page 1: Executive Summary + Faculty & Room Tables
        fig = plt.figure(figsize=(8.27, 11.69))  # A4 Portrait
        fig.text(0.06, 0.95, "Galgotias University — Timetable Analytics Report", fontsize=15, fontweight="bold", color="#1E3A8A")
        fig.text(0.06, 0.925, f"Dataset: {analytics['dataset_name']}  |  Algorithm: {analytics.get('algorithm') or 'N/A'}  |  Generated: {generated_at}", fontsize=8.5, color="#64748B")

        summary_lines = [
            f"Scheduled Classes: {kpi['scheduled_classes']['scheduled_sessions']} / {kpi['scheduled_classes']['total_required_sessions']} ({kpi['scheduled_classes']['completion_pct']}%)",
            f"Faculty Workload: {kpi['faculty_workload']['assigned_faculty']} / {kpi['faculty_workload']['total_faculty']} active | Avg: {kpi['faculty_workload']['average_workload_hours']} hrs/wk",
            f"Room Utilization: {kpi['room_utilization']['room_utilization_pct']}% ({kpi['room_utilization']['used_room_slots']} / {kpi['room_utilization']['total_available_room_slots']} room slots)",
            f"Scheduling Conflicts: {kpi['scheduling_conflicts']['total_hard_violations']} hard violation(s)",
            f"Optimization Score: {kpi['optimization_score']['current_fitness']} / 1000 (Best: {kpi['optimization_score']['best_fitness']})",
            f"Unscheduled Sessions: {kpi['unscheduled_classes']['unscheduled_sessions']}",
        ]
        fig.text(0.06, 0.89, "Executive Summary", fontsize=11, fontweight="bold", color="#0F172A")
        y = 0.865
        for line in summary_lines:
            fig.text(0.07, y, f"• {line}", fontsize=9, color="#334155")
            y -= 0.022

        # Faculty Workload Table
        ax1 = fig.add_axes([0.06, 0.45, 0.88, 0.26])
        ax1.axis("off")
        ax1.set_title("Faculty Workload Summary", loc="left", fontsize=10.5, fontweight="bold", color="#1E3A8A")
        f_data = [[f["faculty_name"][:22], str(f["assigned_classes"]), f"{f['teaching_hours']}h / {f['max_hours_per_week']}h", f["status"]] for f in fac_rows[:12]] or [["No faculty data", "-", "-", "-"]]
        t1 = ax1.table(cellText=f_data, colLabels=["Faculty", "Classes", "Hours / Limit", "Status"], loc="upper center", cellLoc="left")
        t1.auto_set_font_size(False)
        t1.set_fontsize(8)

        # Room Utilization Table
        ax2 = fig.add_axes([0.06, 0.10, 0.88, 0.28])
        ax2.axis("off")
        ax2.set_title("Room Utilization Ranking", loc="left", fontsize=10.5, fontweight="bold", color="#1E3A8A")
        r_data = [[f"{r['room_name'][:20]} ({r['room_id']})", str(r["capacity"]), f"{r['occupied_slots']}/{r['available_slots']}", f"{r['utilization_pct']}%"] for r in room_rows[:12]] or [["No rooms", "-", "-", "-"]]
        t2 = ax2.table(cellText=r_data, colLabels=["Classroom", "Cap", "Used/Avail", "Util %"], loc="upper center", cellLoc="left")
        t2.auto_set_font_size(False)
        t2.set_fontsize(8)

        pdf.savefig(fig)
        plt.close(fig)

        # Page 2: Optimization Comparison, Conflicts & Unscheduled Classes
        fig2 = plt.figure(figsize=(8.27, 11.69))
        fig2.text(0.06, 0.95, "Optimization Performance, Conflicts & Unscheduled Classes", fontsize=13.5, fontweight="bold", color="#1E3A8A")
        fig2.text(0.06, 0.925, f"Generated: {generated_at}", fontsize=8.5, color="#64748B")

        ax3 = fig2.add_axes([0.06, 0.65, 0.88, 0.22])
        ax3.axis("off")
        ax3.set_title("Greedy vs Genetic Algorithm Comparison", loc="left", fontsize=10.5, fontweight="bold", color="#1E3A8A")
        cmp_rows = opt.get("greedy_vs_ga", {}).get("comparison", [])
        c_data = [[r["metric"], str(r["greedy"]), str(r["genetic"])] for r in cmp_rows] or [["No saved benchmark yet", "-", "-"]]
        t3 = ax3.table(cellText=c_data, colLabels=["Metric", "Greedy", "Genetic Algorithm"], loc="upper center", cellLoc="left")
        t3.auto_set_font_size(False)
        t3.set_fontsize(8.5)

        ax4 = fig2.add_axes([0.06, 0.36, 0.88, 0.22])
        ax4.axis("off")
        ax4.set_title(f"Scheduling Conflicts ({len(conflicts)} Hard Violations)", loc="left", fontsize=10.5, fontweight="bold", color="#1E3A8A")
        cf_data = [[c["category"][:22], c["course"][:20], c["faculty"][:16], c["day"][:12]] for c in conflicts[:10]] or [["Feasible — 0 hard violations", "-", "-", "-"]]
        t4 = ax4.table(cellText=cf_data, colLabels=["Category", "Course", "Faculty", "Day/Time"], loc="upper center", cellLoc="left")
        t4.auto_set_font_size(False)
        t4.set_fontsize(8)

        ax5 = fig2.add_axes([0.06, 0.08, 0.88, 0.22])
        ax5.axis("off")
        ax5.set_title(f"Unscheduled Classes ({len(unsched)} Courses)", loc="left", fontsize=10.5, fontweight="bold", color="#1E3A8A")
        u_data = [[u["course_id"], u["course_name"][:22], str(u["missing_sessions"]), "; ".join(u["reasons"])[:28]] for u in unsched[:10]] or [["All required sessions scheduled", "-", "0", "-"]]
        t5 = ax5.table(cellText=u_data, colLabels=["Course", "Name", "Missing", "Reason"], loc="upper center", cellLoc="left")
        t5.auto_set_font_size(False)
        t5.set_fontsize(8)

        pdf.savefig(fig2)
        plt.close(fig2)

    return buf.getvalue()
