"""Google OR-Tools CP-SAT, Hybrid (Greedy+CP-SAT), and Multi-Objective Timetable Optimization Engine."""
from __future__ import annotations

import time
from collections import defaultdict
from typing import Any, Dict, List, Optional, Tuple

from ortools.sat.python import cp_model

from backend.app.validators.advanced_constraints import evaluate_advanced_constraints

STATUS_NAMES = {
    cp_model.OPTIMAL: "OPTIMAL",
    cp_model.FEASIBLE: "FEASIBLE",
    cp_model.INFEASIBLE: "INFEASIBLE",
    cp_model.MODEL_INVALID: "MODEL_INVALID",
    cp_model.UNKNOWN: "UNKNOWN",
}


def solve_with_cpsat(
    courses: List[Dict[str, Any]],
    rooms: List[Dict[str, Any]],
    slots: List[Dict[str, Any]],
    cohorts: Optional[Dict[str, int]] = None,
    locked_assignments: Optional[List[Dict[str, Any]]] = None,
    holidays: Optional[List[str]] = None,
    objective_profile: str = "balanced",  # balanced | student_friendly | faculty_friendly | resource_efficient
    time_limit_seconds: float = 10.0,
    solution_hint: Optional[List[Dict[str, Any]]] = None,
    seed: int = 42,
) -> Dict[str, Any]:
    """Solve university timetabling using Google OR-Tools CP-SAT with hard & soft constraints.

    Returns accurate solver status (OPTIMAL/FEASIBLE/INFEASIBLE/UNKNOWN), assignments,
    independent constraint validation, and measured execution time.
    """
    t0 = time.perf_counter()
    cohorts = cohorts or {}
    locked_assignments = locked_assignments or []
    holiday_set = set(holidays or [])

    # Filter out lunch breaks and holidays from usable slots
    usable_slots = [
        s for s in slots
        if not s.get("is_lunch_break", False)
        and s.get("day") not in holiday_set
        and not (s.get("start_time") == "13:00" and s.get("end_time") == "14:00")
    ]

    model = cp_model.CpModel()

    # Expand courses into individual weekly sessions
    sessions: List[Dict[str, Any]] = []
    for c in courses:
        count = int(c.get("weekly_sessions") or c.get("sessions_per_week") or 1)
        for idx in range(count):
            sessions.append({
                "session_idx": len(sessions),
                "course_code": str(c.get("course_code") or c.get("course_id") or c.get("code")),
                "course_name": str(c.get("course_name") or c.get("name") or ""),
                "faculty_code": str(c.get("faculty_code") or c.get("faculty_id") or "TBA"),
                "cohort_code": str(c.get("cohort_code") or c.get("cohort_id") or "GEN"),
                "requires_lab": bool(c.get("requires_lab", False)),
                "cohort_size": int(cohorts.get(str(c.get("cohort_code") or c.get("cohort_id") or ""), c.get("cohort_size", 30))),
                "session_num": idx + 1,
            })

    if not sessions or not rooms or not usable_slots:
        return {
            "algorithm": "cp_sat",
            "objective_profile": objective_profile,
            "solver_status": "INFEASIBLE",
            "is_feasible": False,
            "execution_time_sec": round(time.perf_counter() - t0, 4),
            "assignments": [],
            "hard_violations": len(sessions),
            "diagnostics": "Insufficient sessions, classrooms, or usable time slots to build CP-SAT model.",
        }

    # Decision variables: x[s_idx, r_idx, t_idx] = 1 iff session s is in room r at slot t
    x: Dict[Tuple[int, int, int], cp_model.IntVar] = {}
    for s in sessions:
        si = s["session_idx"]
        for ri, r in enumerate(rooms):
            # Hard: room type (lab) & capacity
            if s["requires_lab"] and not r.get("is_lab", False):
                continue
            if int(r.get("capacity", 0)) < s["cohort_size"]:
                continue
            for ti, _t in enumerate(usable_slots):
                x[(si, ri, ti)] = model.NewBoolVar(f"x_{si}_{ri}_{ti}")

    # Hard 1: Every required session must be scheduled exactly once
    for s in sessions:
        si = s["session_idx"]
        vars_for_s = [v for (k_s, _r, _t), v in x.items() if k_s == si]
        if not vars_for_s:
            return {
                "algorithm": "cp_sat",
                "objective_profile": objective_profile,
                "solver_status": "INFEASIBLE",
                "is_feasible": False,
                "execution_time_sec": round(time.perf_counter() - t0, 4),
                "assignments": [],
                "hard_violations": 1,
                "diagnostics": f"No eligible classroom (capacity/lab) exists for course {s['course_code']}.",
            }
        model.AddExactlyOne(vars_for_s)

    # Hard 2: No room double-booking
    for ri in range(len(rooms)):
        for ti in range(len(usable_slots)):
            vars_rt = [v for (_s, k_r, k_t), v in x.items() if k_r == ri and k_t == ti]
            if len(vars_rt) > 1:
                model.AddAtMostOne(vars_rt)

    # Hard 3: No faculty double-booking
    fac_sessions: Dict[str, List[int]] = defaultdict(list)
    coh_sessions: Dict[str, List[int]] = defaultdict(list)
    for s in sessions:
        fac_sessions[s["faculty_code"]].append(s["session_idx"])
        coh_sessions[s["cohort_code"]].append(s["session_idx"])

    for fac, s_indices in fac_sessions.items():
        for ti in range(len(usable_slots)):
            vars_ft = [v for (k_s, _r, k_t), v in x.items() if k_s in s_indices and k_t == ti]
            if len(vars_ft) > 1:
                model.AddAtMostOne(vars_ft)

    # Hard 4: No student cohort double-booking
    for coh, s_indices in coh_sessions.items():
        for ti in range(len(usable_slots)):
            vars_ct = [v for (k_s, _r, k_t), v in x.items() if k_s in s_indices and k_t == ti]
            if len(vars_ct) > 1:
                model.AddAtMostOne(vars_ct)

    # Hard 5: Respect locked assignments
    for lock in locked_assignments:
        lc = str(lock.get("course_code") or "")
        ld = str(lock.get("day") or "")
        ls = str(lock.get("start_time") or "")
        lr = str(lock.get("room_code") or "")
        matched_s = next((s["session_idx"] for s in sessions if s["course_code"] == lc), None)
        matched_r = next((ri for ri, r in enumerate(rooms) if str(r.get("room_code") or r.get("code")) == lr), None)
        matched_t = next((ti for ti, t in enumerate(usable_slots) if t.get("day") == ld and t.get("start_time") == ls), None)
        if matched_s is not None and matched_r is not None and matched_t is not None and (matched_s, matched_r, matched_t) in x:
            model.Add(x[(matched_s, matched_r, matched_t)] == 1)

    # Optional Solution Hint (for Greedy + CP-SAT Hybrid)
    if solution_hint:
        for h in solution_hint:
            hc = str(h.get("course_code") or h.get("course_id") or "")
            hd = str(h.get("day") or "")
            hs = str(h.get("start_time") or "")
            hr = str(h.get("room_code") or h.get("room_id") or "")
            ms = next((s["session_idx"] for s in sessions if s["course_code"] == hc), None)
            mr = next((ri for ri, r in enumerate(rooms) if str(r.get("room_code") or r.get("code")) == hr), None)
            mt = next((ti for ti, t in enumerate(usable_slots) if t.get("day") == hd and t.get("start_time") == hs), None)
            if ms is not None and mr is not None and mt is not None and (ms, mr, mt) in x:
                model.AddHint(x[(ms, mr, mt)], 1)

    # Soft Objective: Multi-objective weighted minimization
    penalty_terms = []
    for (si, ri, ti), var in x.items():
        slot = usable_slots[ti]
        room = rooms[ri]
        s = sessions[si]
        hour = int(str(slot.get("start_time", "09:00")).split(":")[0])
        spare_seats = max(0, int(room.get("capacity", 60)) - s["cohort_size"])

        if objective_profile == "student_friendly":
            # Prefer earlier, compact daytime slots
            cost = max(0, hour - 9) * 10 + spare_seats // 10
        elif objective_profile == "faculty_friendly":
            # Prefer mid-day slots (10:00-15:00), penalize 08:00/16:00+
            cost = (15 if hour < 10 or hour >= 16 else 2) + spare_seats // 15
        elif objective_profile == "resource_efficient":
            # Minimize wasted room capacity
            cost = spare_seats * 3 + max(0, hour - 9)
        else:
            # Balanced
            cost = max(0, hour - 9) * 5 + spare_seats

        if cost > 0:
            penalty_terms.append(cost * var)

    if penalty_terms:
        model.Minimize(sum(penalty_terms))

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = max(0.5, float(time_limit_seconds))
    solver.parameters.random_seed = int(seed)
    solver.parameters.num_search_workers = 4

    status_code = solver.Solve(model)
    status_str = STATUS_NAMES.get(status_code, "UNKNOWN")
    elapsed = round(time.perf_counter() - t0, 4)

    assignments: List[Dict[str, Any]] = []
    if status_code in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        for (si, ri, ti), var in x.items():
            if solver.Value(var) == 1:
                s = sessions[si]
                r = rooms[ri]
                t = usable_slots[ti]
                assignments.append({
                    "course_code": s["course_code"],
                    "course_name": s["course_name"],
                    "faculty_code": s["faculty_code"],
                    "room_code": str(r.get("room_code") or r.get("code")),
                    "cohort_code": s["cohort_code"],
                    "day": t["day"],
                    "start_time": t["start_time"],
                    "end_time": t["end_time"],
                    "requires_lab": s["requires_lab"],
                })

    # Independent deterministic validation
    validation = evaluate_advanced_constraints(assignments, holidays=holiday_set)
    soft_penalty = round(float(solver.ObjectiveValue()), 2) if status_code in (cp_model.OPTIMAL, cp_model.FEASIBLE) else 0.0
    fitness = round(max(0.0, 1000.0 - validation["hard_violation_count"] * 200.0 - soft_penalty * 0.1), 2) if assignments else 0.0

    return {
        "algorithm": "greedy_plus_cpsat" if solution_hint else "cp_sat",
        "objective_profile": objective_profile,
        "solver_status": status_str,
        "is_feasible": status_code in (cp_model.OPTIMAL, cp_model.FEASIBLE) and validation["is_feasible"],
        "execution_time_sec": elapsed,
        "fitness_score": fitness,
        "hard_violations": validation["hard_violation_count"],
        "soft_penalties": soft_penalty,
        "scheduled_sessions": len(assignments),
        "required_sessions": len(sessions),
        "assignments": assignments,
        "validation": validation,
    }


def generate_pareto_alternatives(
    courses: List[Dict[str, Any]],
    rooms: List[Dict[str, Any]],
    slots: List[Dict[str, Any]],
    cohorts: Optional[Dict[str, int]] = None,
    time_limit_seconds: float = 5.0,
) -> Dict[str, Any]:
    """Generate multiple feasible trade-off schedules (Student-Friendly, Faculty-Friendly, Resource-Efficient, Balanced)."""
    profiles = ["student_friendly", "faculty_friendly", "resource_efficient", "balanced"]
    alternatives = []
    for prof in profiles:
        res = solve_with_cpsat(
            courses=courses,
            rooms=rooms,
            slots=slots,
            cohorts=cohorts,
            objective_profile=prof,
            time_limit_seconds=time_limit_seconds,
        )
        alternatives.append({
            "profile": prof,
            "solver_status": res["solver_status"],
            "is_feasible": res["is_feasible"],
            "fitness_score": res["fitness_score"],
            "hard_violations": res["hard_violations"],
            "soft_penalties": res["soft_penalties"],
            "execution_time_sec": res["execution_time_sec"],
            "scheduled_sessions": res["scheduled_sessions"],
            "assignments": res["assignments"],
        })
    return {
        "alternatives": alternatives,
        "feasible_count": sum(1 for a in alternatives if a["is_feasible"]),
    }
