"""Phase 5 Core Services: Exam Seating Allocation, Invigilator Allocation, RFC-5545 ICS Calendar Export & SaaS Entitlements."""
from __future__ import annotations

from collections import deque
from typing import Any, Dict, List, Optional

# ---------------------------------------------------------------------------
# 1. SaaS Subscription Entitlements (Server-Side Enforced)
# ---------------------------------------------------------------------------
PLAN_ENTITLEMENTS: Dict[str, Dict[str, Any]] = {
    "free": {
        "name": "Free Plan",
        "max_courses": 25,
        "max_users": 100,
        "features": {"basic_scheduling", "csv_export", "ics_export"},
    },
    "professional": {
        "name": "Professional Plan",
        "max_courses": 250,
        "max_users": 2500,
        "features": {
            "basic_scheduling", "csv_export", "ics_export",
            "cp_sat", "exam_management", "attendance", "resource_booking", "analytics",
        },
    },
    "enterprise": {
        "name": "Enterprise Plan",
        "max_courses": 5000,
        "max_users": 50000,
        "features": {
            "basic_scheduling", "csv_export", "ics_export",
            "cp_sat", "exam_management", "attendance", "resource_booking", "analytics",
            "multi_campus", "multi_agent_ai", "what_if_simulator", "erp_integrations",
        },
    },
}


def has_entitlement(plan_code: str, feature: str) -> bool:
    plan = PLAN_ENTITLEMENTS.get(plan_code, PLAN_ENTITLEMENTS["free"])
    return feature in plan["features"]


# ---------------------------------------------------------------------------
# 2. Automated Examination Seating Allocation (Subject-Interleaved)
# ---------------------------------------------------------------------------
def generate_seating_plan(
    room_code: str,
    rows: int,
    cols: int,
    students_by_course: Dict[str, List[str]],
    unavailable_seats: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Allocate students to room seats (R1-C1 .. Rm-Cn), interleaving subjects to avoid adjacent same-subject seating."""
    blocked = set(unavailable_seats or [])
    all_seats = [
        f"R{r}-C{c}"
        for r in range(1, rows + 1)
        for c in range(1, cols + 1)
        if f"R{r}-C{c}" not in blocked
    ]
    total_students = sum(len(v) for v in students_by_course.values())
    if total_students > len(all_seats):
        return {
            "feasible": False,
            "room_code": room_code,
            "available_seats": len(all_seats),
            "required_seats": total_students,
            "reason": f"Insufficient seating capacity: {total_students} students exceed {len(all_seats)} usable seats in {room_code}.",
            "allocations": [],
        }

    # Round-robin interleave queues by course so adjacent seats differ in subject when multiple courses exist
    queues = deque(
        (course, deque(rolls))
        for course, rolls in sorted(students_by_course.items(), key=lambda kv: len(kv[1]), reverse=True)
        if rolls
    )
    interleaved: List[tuple[str, str]] = []
    while queues:
        course, q = queues.popleft()
        interleaved.append((course, q.popleft()))
        if q:
            queues.append((course, q))

    allocations = []
    for seat_label, (course_code, roll) in zip(all_seats, interleaved):
        allocations.append({
            "room_code": room_code,
            "seat_label": seat_label,
            "roll_number": roll,
            "course_code": course_code,
        })

    return {
        "feasible": True,
        "room_code": room_code,
        "available_seats": len(all_seats),
        "allocated_count": len(allocations),
        "occupancy_percent": round((len(allocations) / max(len(all_seats), 1)) * 100, 1),
        "allocations": allocations,
    }


# ---------------------------------------------------------------------------
# 3. Fair Invigilator Allocation Engine
# ---------------------------------------------------------------------------
def allocate_invigilators(
    room_codes: List[str],
    available_faculty: List[Dict[str, Any]],
    existing_duty_counts: Optional[Dict[str, int]] = None,
) -> Dict[str, Any]:
    """Assign one invigilator per exam room fairly, prioritizing lowest existing duty count."""
    duty_counts = dict(existing_duty_counts or {})
    sorted_fac = sorted(
        available_faculty,
        key=lambda f: (duty_counts.get(str(f["faculty_code"]), 0), str(f["faculty_code"])),
    )
    if len(sorted_fac) < len(room_codes):
        return {
            "feasible": False,
            "reason": f"Need {len(room_codes)} invigilator(s), but only {len(sorted_fac)} available.",
            "assignments": [],
        }

    assignments = []
    for room, fac in zip(room_codes, sorted_fac):
        fc = str(fac["faculty_code"])
        assignments.append({
            "room_code": room,
            "faculty_code": fc,
            "faculty_name": fac.get("name", fc),
            "prior_duties": duty_counts.get(fc, 0),
        })
    return {"feasible": True, "assignments": assignments}


# ---------------------------------------------------------------------------
# 4. Standard RFC-5545 ICS Calendar Export
# ---------------------------------------------------------------------------
DAY_TO_RRULE = {
    "Monday": "MO",
    "Tuesday": "TU",
    "Wednesday": "WE",
    "Thursday": "TH",
    "Friday": "FR",
    "Saturday": "SA",
}


def build_ics_calendar(
    calendar_name: str,
    assignments: List[Dict[str, Any]],
    base_date: str = "20260112",
) -> str:
    """Generate a standards-compliant RFC-5545 .ics calendar string for timetable assignments."""
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//UniOptima AI//Academic Scheduler//EN",
        f"X-WR-CALNAME:{calendar_name}",
    ]
    for idx, a in enumerate(assignments, start=1):
        st = str(a.get("start_time", "09:00")).replace(":", "") + "00"
        et = str(a.get("end_time", "10:00")).replace(":", "") + "00"
        byday = DAY_TO_RRULE.get(str(a.get("day", "Monday")), "MO")
        summary = f"{a.get('course_code', '')} - {a.get('course_name', '')}".strip(" -")
        location = str(a.get("room_code", ""))
        lines.extend([
            "BEGIN:VEVENT",
            f"UID:unioptima-{idx}-{a.get('course_code', 'cls')}@unioptima.ai",
            f"DTSTART:{base_date}T{st}",
            f"DTEND:{base_date}T{et}",
            f"RRULE:FREQ=WEEKLY;BYDAY={byday};COUNT=16",
            f"SUMMARY:{summary}",
            f"LOCATION:{location}",
            f"DESCRIPTION:Faculty: {a.get('faculty_code', '')} | Section: {a.get('cohort_code', '')}",
            "END:VEVENT",
        ])
    lines.append("END:VCALENDAR")
    return "\r\n".join(lines) + "\r\n"
