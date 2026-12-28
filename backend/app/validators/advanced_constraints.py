"""Advanced scheduling constraint checks: overlapping intervals, duration-based workload, lunch/holidays, consecutive classes, locked assignments."""
from __future__ import annotations

from collections import defaultdict
from typing import Any, Dict, List, Optional, Set, Tuple


def _to_minutes(hhmm: str) -> int:
    parts = hhmm.strip().split(":")
    return int(parts[0]) * 60 + int(parts[1])


def intervals_overlap(start_a: str, end_a: str, start_b: str, end_b: str) -> bool:
    """Return True if two [start, end) time intervals overlap."""
    sa, ea = _to_minutes(start_a), _to_minutes(end_a)
    sb, eb = _to_minutes(start_b), _to_minutes(end_b)
    return sa < eb and sb < ea


def evaluate_advanced_constraints(
    assignments: List[Dict[str, Any]],
    faculty_limits: Optional[Dict[str, float]] = None,
    faculty_max_consecutive: Optional[Dict[str, int]] = None,
    lunch_window: Tuple[str, str] = ("13:00", "14:00"),
    holidays: Optional[Set[str]] = None,
    locked_assignments: Optional[List[Dict[str, Any]]] = None,
    room_equipment: Optional[Dict[str, Set[str]]] = None,
    course_required_equipment: Optional[Dict[str, Set[str]]] = None,
) -> Dict[str, Any]:
    """Evaluate production-grade hard & soft constraints on a list of timetable assignments.

    Returns structured violations, duration-based faculty workload hours, and feasibility summary.
    """
    faculty_limits = faculty_limits or {}
    faculty_max_consecutive = faculty_max_consecutive or {}
    holidays = holidays or set()
    locked_assignments = locked_assignments or []
    room_equipment = room_equipment or {}
    course_required_equipment = course_required_equipment or {}

    hard_violations: List[Dict[str, Any]] = []
    soft_warnings: List[Dict[str, Any]] = []

    # Group by day for interval overlap checks
    by_day: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    faculty_hours: Dict[str, float] = defaultdict(float)

    for a in assignments:
        day = str(a.get("day", ""))
        st = str(a.get("start_time", "09:00"))
        et = str(a.get("end_time", "10:00"))
        fac = str(a.get("faculty_id") or a.get("faculty_code") or "")
        room = str(a.get("room_id") or a.get("room_code") or "")
        course = str(a.get("course_id") or a.get("course_code") or "")

        # 1. Holiday check
        if day in holidays:
            hard_violations.append({
                "type": "holiday_violation",
                "course": course,
                "day": day,
                "detail": f"Course {course} is scheduled on university holiday '{day}'.",
            })

        # 2. Lunch break check
        if lunch_window and intervals_overlap(st, et, lunch_window[0], lunch_window[1]):
            hard_violations.append({
                "type": "lunch_break_violation",
                "course": course,
                "day": day,
                "time": f"{st}-{et}",
                "detail": f"Course {course} ({st}-{et}) overlaps with lunch break ({lunch_window[0]}-{lunch_window[1]}).",
            })

        # 3. Equipment requirement check
        req_eq = course_required_equipment.get(course)
        if req_eq:
            avail_eq = room_equipment.get(room, set())
            missing = req_eq - avail_eq
            if missing:
                hard_violations.append({
                    "type": "equipment_mismatch",
                    "course": course,
                    "room": room,
                    "detail": f"Room {room} is missing required equipment {sorted(missing)} for {course}.",
                })

        # 4. Duration-based faculty workload accumulation
        dur_hours = max(0.0, (_to_minutes(et) - _to_minutes(st)) / 60.0)
        if fac:
            faculty_hours[fac] += dur_hours

        by_day[day].append(a)

    # 5. Pairwise overlapping time interval checks (faculty, room, cohort)
    for day, day_items in by_day.items():
        n = len(day_items)
        for i in range(n):
            a = day_items[i]
            sa, ea = str(a.get("start_time", "09:00")), str(a.get("end_time", "10:00"))
            for j in range(i + 1, n):
                b = day_items[j]
                sb, eb = str(b.get("start_time", "09:00")), str(b.get("end_time", "10:00"))
                if not intervals_overlap(sa, ea, sb, eb):
                    continue
                fa = str(a.get("faculty_id") or a.get("faculty_code") or "")
                fb = str(b.get("faculty_id") or b.get("faculty_code") or "")
                ra = str(a.get("room_id") or a.get("room_code") or "")
                rb = str(b.get("room_id") or b.get("room_code") or "")
                ca = str(a.get("cohort_id") or a.get("cohort_code") or "")
                cb = str(b.get("cohort_id") or b.get("cohort_code") or "")

                if fa and fa == fb:
                    hard_violations.append({
                        "type": "faculty_overlap",
                        "faculty": fa,
                        "day": day,
                        "detail": f"Faculty {fa} has overlapping classes on {day}: {sa}-{ea} and {sb}-{eb}.",
                    })
                if ra and ra == rb:
                    hard_violations.append({
                        "type": "classroom_overlap",
                        "room": ra,
                        "day": day,
                        "detail": f"Classroom {ra} is double-booked on {day}: {sa}-{ea} and {sb}-{eb}.",
                    })
                if ca and ca == cb:
                    hard_violations.append({
                        "type": "cohort_overlap",
                        "cohort": ca,
                        "day": day,
                        "detail": f"Cohort {ca} has overlapping classes on {day}: {sa}-{ea} and {sb}-{eb}.",
                    })

        # 6. Max consecutive classes per faculty on this day
        fac_day_slots: Dict[str, List[Tuple[int, int]]] = defaultdict(list)
        for a in day_items:
            fac = str(a.get("faculty_id") or a.get("faculty_code") or "")
            if fac:
                fac_day_slots[fac].append((_to_minutes(str(a["start_time"])), _to_minutes(str(a["end_time"]))))
        for fac, slots in fac_day_slots.items():
            slots.sort()
            max_allowed = faculty_max_consecutive.get(fac, 3)
            streak = 1
            for k in range(1, len(slots)):
                if slots[k][0] == slots[k - 1][1]:
                    streak += 1
                    if streak > max_allowed:
                        soft_warnings.append({
                            "type": "max_consecutive_exceeded",
                            "faculty": fac,
                            "day": day,
                            "detail": f"Faculty {fac} has {streak} consecutive classes on {day} (limit {max_allowed}).",
                        })
                else:
                    streak = 1

    # 7. Duration-based faculty max workload check
    for fac, hours in faculty_hours.items():
        limit = faculty_limits.get(fac)
        if limit is not None and hours > limit:
            hard_violations.append({
                "type": "faculty_workload_exceeded",
                "faculty": fac,
                "hours": round(hours, 2),
                "limit": limit,
                "detail": f"Faculty {fac} assigned {round(hours, 2)} hrs/week (limit: {limit} hrs/week).",
            })

    # 8. Locked assignment preservation check
    actual_keys = {
        (
            str(a.get("course_id") or a.get("course_code") or ""),
            str(a.get("day") or ""),
            str(a.get("start_time") or ""),
            str(a.get("room_id") or a.get("room_code") or ""),
        )
        for a in assignments
    }
    for locked in locked_assignments:
        key = (
            str(locked.get("course_id") or locked.get("course_code") or ""),
            str(locked.get("day") or ""),
            str(locked.get("start_time") or ""),
            str(locked.get("room_id") or locked.get("room_code") or ""),
        )
        if key not in actual_keys:
            hard_violations.append({
                "type": "locked_assignment_modified",
                "course": key[0],
                "detail": f"Locked assignment {key[0]} on {key[1]} at {key[2]} in {key[3]} was moved or removed.",
            })

    is_feasible = len(hard_violations) == 0
    return {
        "is_feasible": is_feasible,
        "hard_violation_count": len(hard_violations),
        "soft_warning_count": len(soft_warnings),
        "hard_violations": hard_violations,
        "soft_warnings": soft_warnings,
        "faculty_workload_hours": {k: round(v, 2) for k, v in faculty_hours.items()},
        "explanation": (
            "All advanced scheduling constraints satisfied."
            if is_feasible
            else f"Schedule is infeasible with {len(hard_violations)} hard constraint violation(s)."
        ),
    }
