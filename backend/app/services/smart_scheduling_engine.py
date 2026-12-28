"""Phase 3 Smart Scheduling Engine: Conflict Resolver, Automatic Rescheduler, Substitute Recommender, Incremental Optimizer & Recommendations."""
from __future__ import annotations

from collections import defaultdict
from typing import Any, Dict, List, Optional, Set, Tuple

from backend.app.validators.advanced_constraints import (
    evaluate_advanced_constraints,
    intervals_overlap,
)

DEFAULT_SLOTS: List[Tuple[str, str, str]] = [
    (day, st, et)
    for day in ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday")
    for st, et in (
        ("09:00", "10:00"),
        ("10:00", "11:00"),
        ("11:00", "12:00"),
        ("12:00", "13:00"),
        ("14:00", "15:00"),
        ("15:00", "16:00"),
    )
]


def _to_minutes(hhmm: str) -> int:
    h, m = hhmm.strip().split(":")
    return int(h) * 60 + int(m)


def build_structured_conflict_report(
    assignments: List[Dict[str, Any]],
    faculty_limits: Optional[Dict[str, float]] = None,
    holidays: Optional[Set[str]] = None,
    unavailable_rooms: Optional[List[Dict[str, Any]]] = None,
    available_rooms: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Produce a structured conflict report with conflict IDs, severities, and deterministic suggested resolutions."""
    base = evaluate_advanced_constraints(
        assignments=assignments,
        faculty_limits=faculty_limits,
        holidays=holidays,
    )
    unavailable_rooms = unavailable_rooms or []
    available_rooms = available_rooms or sorted({str(a.get("room_code") or a.get("room_id") or "R101") for a in assignments})

    conflicts: List[Dict[str, Any]] = []
    cid = 1

    # Add room unavailability violations
    for a in assignments:
        rc = str(a.get("room_code") or a.get("room_id") or "")
        day = str(a.get("day") or "")
        st = str(a.get("start_time") or "09:00")
        et = str(a.get("end_time") or "10:00")
        for u in unavailable_rooms:
            if u.get("room_code") == rc and u.get("day_of_week") == day:
                if intervals_overlap(st, et, u.get("start_time", "00:00"), u.get("end_time", "23:59")):
                    conflicts.append({
                        "conflict_id": f"CNF-{cid:03d}",
                        "category": "room_unavailable",
                        "severity": "hard",
                        "affected_classes": [a.get("course_code") or a.get("course_id")],
                        "affected_faculty": [a.get("faculty_code") or a.get("faculty_id")],
                        "affected_cohorts": [a.get("cohort_code") or a.get("cohort_id")],
                        "affected_rooms": [rc],
                        "explanation": f"Room {rc} is marked '{u.get('status', 'unavailable')}' on {day} ({u.get('start_time')}-{u.get('end_time')}).",
                        "suggested_resolutions": [
                            f"Reassign to an alternative available room on {day} {st}-{et}",
                            f"Reschedule {a.get('course_code') or a.get('course_id')} to another open time slot",
                        ],
                    })
                    cid += 1

    for v in base["hard_violations"]:
        conflicts.append({
            "conflict_id": f"CNF-{cid:03d}",
            "category": v["type"],
            "severity": "hard",
            "affected_classes": [v.get("course")] if v.get("course") else [],
            "affected_faculty": [v.get("faculty")] if v.get("faculty") else [],
            "affected_cohorts": [v.get("cohort")] if v.get("cohort") else [],
            "affected_rooms": [v.get("room")] if v.get("room") else [],
            "explanation": v["detail"],
            "suggested_resolutions": _suggest_for_violation(v, available_rooms),
        })
        cid += 1

    for w in base["soft_warnings"]:
        conflicts.append({
            "conflict_id": f"CNF-{cid:03d}",
            "category": w["type"],
            "severity": "soft",
            "affected_classes": [],
            "affected_faculty": [w.get("faculty")] if w.get("faculty") else [],
            "affected_cohorts": [],
            "affected_rooms": [],
            "explanation": w["detail"],
            "suggested_resolutions": ["Spread consecutive sessions across other open slots on the same week."],
        })
        cid += 1

    hard_count = sum(1 for c in conflicts if c["severity"] == "hard")
    soft_count = sum(1 for c in conflicts if c["severity"] == "soft")
    return {
        "total_conflicts": len(conflicts),
        "hard_violations": hard_count,
        "soft_penalties": soft_count,
        "can_publish": hard_count == 0,
        "conflicts": conflicts,
        "faculty_workload_hours": base["faculty_workload_hours"],
    }


def _suggest_for_violation(v: Dict[str, Any], rooms: List[str]) -> List[str]:
    vtype = v.get("type", "")
    if vtype == "faculty_overlap":
        return ["Move one conflicting lecture to an open time slot", "Assign a qualified substitute faculty member"]
    if vtype == "classroom_overlap":
        alt = [r for r in rooms if r != v.get("room")][:2]
        return [f"Reassign to alternative classroom ({', '.join(alt) or 'available room'})", "Move to a non-overlapping time slot"]
    if vtype == "cohort_overlap":
        return ["Move one session to a non-overlapping slot for the student section"]
    if vtype == "lunch_break_violation":
        return ["Shift class outside the 13:00–14:00 lunch break window"]
    if vtype == "holiday_violation":
        return ["Reschedule class to a working day"]
    return ["Adjust time slot or resource assignment to satisfy constraints"]


def recommend_substitute_faculty(
    target_assignment: Dict[str, Any],
    all_assignments: List[Dict[str, Any]],
    faculty_records: List[Dict[str, Any]],
    target_department: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Rank qualified, conflict-free substitute faculty with transparent suitability scoring."""
    day = str(target_assignment.get("day", ""))
    st = str(target_assignment.get("start_time", "09:00"))
    et = str(target_assignment.get("end_time", "10:00"))
    orig_fac = str(target_assignment.get("faculty_code") or target_assignment.get("faculty_id") or "")
    session_hours = max(0.5, (_to_minutes(et) - _to_minutes(st)) / 60.0)

    # Calculate current weekly hours & busy intervals per faculty
    busy_on_day: Dict[str, List[Tuple[str, str]]] = defaultdict(list)
    weekly_hours: Dict[str, float] = defaultdict(float)
    for a in all_assignments:
        fc = str(a.get("faculty_code") or a.get("faculty_id") or "")
        a_st, a_et = str(a.get("start_time", "09:00")), str(a.get("end_time", "10:00"))
        weekly_hours[fc] += max(0.0, (_to_minutes(a_et) - _to_minutes(a_st)) / 60.0)
        if str(a.get("day", "")) == day:
            busy_on_day[fc].append((a_st, a_et))

    candidates: List[Dict[str, Any]] = []
    for fac in faculty_records:
        fc = str(fac.get("faculty_code") or fac.get("code") or "")
        if not fc or fc == orig_fac:
            continue
        # Hard check 1: No overlapping class at that time
        if any(intervals_overlap(st, et, b_st, b_et) for b_st, b_et in busy_on_day[fc]):
            continue
        # Hard check 2: Must not exceed max weekly workload
        curr_h = round(weekly_hours[fc], 2)
        max_h = float(fac.get("max_hours_per_week") or 18.0)
        if curr_h + session_hours > max_h:
            continue

        # Transparent scoring (0-100)
        dept_match = bool(target_department and fac.get("department_name") == target_department)
        headroom_ratio = max(0.0, (max_h - (curr_h + session_hours)) / max(max_h, 1.0))
        score = round((55.0 if dept_match else 35.0) + headroom_ratio * 45.0, 1)

        reasons = ["Available during requested slot"]
        if dept_match:
            reasons.append(f"Same department ({target_department})")
        reasons.append(f"Workload {curr_h + session_hours:.1f}/{max_h:.1f} hrs/wk")

        candidates.append({
            "faculty_code": fc,
            "faculty_name": fac.get("name", fc),
            "department": fac.get("department_name", "General"),
            "current_workload_hours": curr_h,
            "additional_hours": session_hours,
            "max_hours_per_week": max_h,
            "suitability_score": score,
            "explanation": "; ".join(reasons),
        })

    candidates.sort(key=lambda c: c["suitability_score"], reverse=True)
    return candidates


def generate_rescheduling_proposals(
    disruption_type: str,
    target_ref: str,
    day: str,
    start_time: Optional[str],
    end_time: Optional[str],
    assignments: List[Dict[str, Any]],
    available_rooms: List[str],
    faculty_records: List[Dict[str, Any]],
    candidate_slots: Optional[List[Tuple[str, str, str]]] = None,
) -> Dict[str, Any]:
    """Identify affected sessions and generate ranked minimal-disruption valid alternatives."""
    st_win = start_time or "00:00"
    et_win = end_time or "23:59"
    slots = candidate_slots or DEFAULT_SLOTS

    affected: List[Dict[str, Any]] = []
    unaffected: List[Dict[str, Any]] = []

    for a in assignments:
        a_day = str(a.get("day", ""))
        a_st = str(a.get("start_time", "09:00"))
        a_et = str(a.get("end_time", "10:00"))
        in_window = a_day == day and intervals_overlap(a_st, a_et, st_win, et_win)

        is_hit = False
        if disruption_type == "faculty_leave" and in_window and str(a.get("faculty_code")) == target_ref:
            is_hit = True
        elif disruption_type == "room_unavailable" and in_window and str(a.get("room_code")) == target_ref:
            is_hit = True
        elif disruption_type in ("holiday", "event") and in_window:
            is_hit = True

        if is_hit:
            affected.append(a)
        else:
            unaffected.append(a)

    if not affected:
        return {
            "affected_count": 0,
            "affected_assignments": [],
            "proposals": [],
            "message": "No scheduled classes are affected by this disruption.",
        }

    # Proposal 1: Minimal-disruption (substitute faculty or alternate room at same slot if possible, else open slot)
    proposed_changes: List[Dict[str, Any]] = []
    unresolved: List[Dict[str, Any]] = []
    working_schedule = list(unaffected)
    disruption_score = 0.0

    for a in affected:
        if a.get("is_locked"):
            unresolved.append({
                "assignment_id": a.get("id"),
                "course_code": a.get("course_code"),
                "reason": "Assignment is locked and cannot be moved automatically.",
            })
            working_schedule.append(a)
            continue

        resolved_entry = None

        # Strategy A: For faculty_leave, try substitute faculty at the exact same time & room (lowest disruption = 1.0)
        if disruption_type == "faculty_leave":
            subs = recommend_substitute_faculty(a, working_schedule, faculty_records)
            if subs:
                best_sub = subs[0]
                candidate = dict(a, faculty_code=best_sub["faculty_code"])
                if evaluate_advanced_constraints(working_schedule + [candidate])["is_feasible"]:
                    resolved_entry = candidate
                    disruption_score += 1.0
                    proposed_changes.append({
                        "assignment_id": a.get("id"),
                        "course_code": a.get("course_code"),
                        "change_type": "substitute_faculty",
                        "before": {"day": a["day"], "start_time": a["start_time"], "end_time": a["end_time"], "room_code": a["room_code"], "faculty_code": a["faculty_code"]},
                        "after": {"day": candidate["day"], "start_time": candidate["start_time"], "end_time": candidate["end_time"], "room_code": candidate["room_code"], "faculty_code": candidate["faculty_code"]},
                        "reason": f"Assigned substitute {best_sub['faculty_name']} (score {best_sub['suitability_score']})",
                    })

        # Strategy B: For room_unavailable, try another available room at the exact same slot (disruption = 1.5)
        if resolved_entry is None and disruption_type == "room_unavailable":
            for r in available_rooms:
                if r == target_ref:
                    continue
                candidate = dict(a, room_code=r)
                if evaluate_advanced_constraints(working_schedule + [candidate])["is_feasible"]:
                    resolved_entry = candidate
                    disruption_score += 1.5
                    proposed_changes.append({
                        "assignment_id": a.get("id"),
                        "course_code": a.get("course_code"),
                        "change_type": "room_reassignment",
                        "before": {"day": a["day"], "start_time": a["start_time"], "end_time": a["end_time"], "room_code": a["room_code"], "faculty_code": a["faculty_code"]},
                        "after": {"day": candidate["day"], "start_time": candidate["start_time"], "end_time": candidate["end_time"], "room_code": candidate["room_code"], "faculty_code": candidate["faculty_code"]},
                        "reason": f"Moved to available classroom {r} at the same time slot",
                    })
                    break

        # Strategy C: Move to an open non-conflicting time slot (disruption = 2.5)
        if resolved_entry is None:
            for s_day, s_st, s_et in slots:
                if disruption_type in ("holiday", "event") and s_day == day:
                    continue
                if disruption_type == "faculty_leave" and s_day == day and intervals_overlap(s_st, s_et, st_win, et_win):
                    continue
                candidate = dict(a, day=s_day, start_time=s_st, end_time=s_et)
                if evaluate_advanced_constraints(working_schedule + [candidate])["is_feasible"]:
                    resolved_entry = candidate
                    disruption_score += 2.5
                    proposed_changes.append({
                        "assignment_id": a.get("id"),
                        "course_code": a.get("course_code"),
                        "change_type": "time_slot_move",
                        "before": {"day": a["day"], "start_time": a["start_time"], "end_time": a["end_time"], "room_code": a["room_code"], "faculty_code": a["faculty_code"]},
                        "after": {"day": candidate["day"], "start_time": candidate["start_time"], "end_time": candidate["end_time"], "room_code": candidate["room_code"], "faculty_code": candidate["faculty_code"]},
                        "reason": f"Rescheduled to conflict-free slot {s_day} {s_st}-{s_et}",
                    })
                    break

        if resolved_entry is not None:
            working_schedule.append(resolved_entry)
        else:
            unresolved.append({
                "assignment_id": a.get("id"),
                "course_code": a.get("course_code"),
                "reason": "No conflict-free alternative slot, room, or substitute faculty found.",
            })
            working_schedule.append(a)

    return {
        "affected_count": len(affected),
        "affected_assignments": affected,
        "proposals": [
            {
                "rank": 1,
                "disruption_score": round(disruption_score, 2),
                "hard_violations": len(unresolved),
                "summary": f"Resolved {len(proposed_changes)}/{len(affected)} affected session(s) with disruption score {disruption_score:.1f}.",
                "proposed_changes": proposed_changes,
                "unresolved": unresolved,
            }
        ],
    }


def run_incremental_optimization(
    assignments: List[Dict[str, Any]],
    target_day: Optional[str] = None,
    target_cohort: Optional[str] = None,
    target_faculty: Optional[str] = None,
    locked_assignment_ids: Optional[Set[int]] = None,
) -> Dict[str, Any]:
    """Partially optimize only the scoped subset while preserving unaffected and locked assignments."""
    locked_ids = locked_assignment_ids or set()
    fixed: List[Dict[str, Any]] = []
    mutable: List[Dict[str, Any]] = []

    for a in assignments:
        in_scope = True
        if target_day and a.get("day") != target_day:
            in_scope = False
        if target_cohort and a.get("cohort_code") != target_cohort:
            in_scope = False
        if target_faculty and a.get("faculty_code") != target_faculty:
            in_scope = False

        if not in_scope or a.get("is_locked") or (a.get("id") in locked_ids):
            fixed.append(a)
        else:
            mutable.append(a)

    # Repair any conflicts inside mutable while keeping fixed untouched
    working = list(fixed)
    moved_count = 0
    optimized_mutable: List[Dict[str, Any]] = []

    for a in mutable:
        if evaluate_advanced_constraints(working + [a])["is_feasible"]:
            working.append(a)
            optimized_mutable.append(a)
            continue

        placed = None
        for s_day, s_st, s_et in DEFAULT_SLOTS:
            cand = dict(a, day=s_day, start_time=s_st, end_time=s_et)
            if evaluate_advanced_constraints(working + [cand])["is_feasible"]:
                placed = cand
                moved_count += 1
                break
        if placed is not None:
            working.append(placed)
            optimized_mutable.append(placed)
        else:
            working.append(a)
            optimized_mutable.append(a)

    final_eval = evaluate_advanced_constraints(working)
    return {
        "preserved_count": len(fixed),
        "scoped_count": len(mutable),
        "moved_count": moved_count,
        "disruption_score": round(moved_count * 2.0, 2),
        "is_feasible": final_eval["is_feasible"],
        "hard_violations": final_eval["hard_violation_count"],
        "assignments": working,
    }


def generate_smart_recommendations(
    assignments: List[Dict[str, Any]],
    faculty_limits: Optional[Dict[str, float]] = None,
) -> List[Dict[str, Any]]:
    """Generate actionable, deterministic scheduling recommendations from real timetable data."""
    eval_res = evaluate_advanced_constraints(assignments, faculty_limits=faculty_limits)
    recs: List[Dict[str, Any]] = []

    # 1. Overloaded faculty
    for fac, hrs in eval_res["faculty_workload_hours"].items():
        limit = (faculty_limits or {}).get(fac, 18.0)
        if hrs > limit:
            recs.append({
                "category": "faculty_workload",
                "problem": f"Faculty {fac} is assigned {hrs} hrs/week (exceeds {limit} hrs/week limit).",
                "proposed_action": f"Reassign 1–2 sessions from {fac} to a lower-workload qualified faculty member.",
                "estimated_improvement": f"Estimated reduction of {round(hrs - limit, 1)} excess hours/week.",
                "measured_status": "Actual measured workload from saved timetable",
                "affected_resources": [fac],
                "validation_status": "requires_approval",
            })

    # 2. Consecutive lecture warnings
    for w in eval_res["soft_warnings"]:
        recs.append({
            "category": "consecutive_classes",
            "problem": w["detail"],
            "proposed_action": f"Shift one session for {w.get('faculty')} on {w.get('day')} to an open slot.",
            "estimated_improvement": "Estimated reduction in faculty fatigue and soft penalty.",
            "measured_status": "Detected by live constraint validator",
            "affected_resources": [w.get("faculty")],
            "validation_status": "requires_approval",
        })

    # 3. Day distribution imbalance
    day_counts: Dict[str, int] = defaultdict(int)
    for a in assignments:
        day_counts[str(a.get("day", ""))] += 1
    if day_counts:
        busiest_day, max_c = max(day_counts.items(), key=lambda kv: kv[1])
        quietest_day, min_c = min(day_counts.items(), key=lambda kv: kv[1])
        if max_c - min_c >= 4:
            recs.append({
                "category": "day_balance",
                "problem": f"Schedule imbalance: {busiest_day} has {max_c} classes vs {quietest_day} with {min_c}.",
                "proposed_action": f"Move 1–2 non-locked classes from {busiest_day} to {quietest_day}.",
                "estimated_improvement": "Estimated improvement in weekly room utilization balance.",
                "measured_status": "Actual measured class count per day",
                "affected_resources": [busiest_day, quietest_day],
                "validation_status": "requires_approval",
            })

    return recs
