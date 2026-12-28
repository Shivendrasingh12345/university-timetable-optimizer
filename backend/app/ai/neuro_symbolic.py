"""Neuro-Symbolic Rule Engine, Explainable AI (XAI), What-If Simulator, Knowledge GraphRAG & Adaptive Algorithm Recommender."""
from __future__ import annotations

import re
from collections import Counter
from typing import Any, Dict, List, Optional

from backend.app.services.smart_scheduling_engine import generate_rescheduling_proposals
from backend.app.validators.advanced_constraints import evaluate_advanced_constraints

# ---------------------------------------------------------------------------
# 1. Symbolic Policy Rule Engine (Neuro-Symbolic Layer)
# ---------------------------------------------------------------------------
SYMBOLIC_RULES = [
    {"rule_id": "RULE-LAB-001", "type": "hard", "statement": "IF a course requires laboratory equipment, THEN only compatible laboratories are eligible."},
    {"rule_id": "RULE-WORKLOAD-002", "type": "hard", "statement": "IF faculty weekly teaching hours exceed the mandatory limit, THEN additional assignments are prohibited."},
    {"rule_id": "RULE-ROOM-003", "type": "hard", "statement": "IF a classroom is unavailable or double-booked, THEN assignments in that room/interval are invalid."},
    {"rule_id": "RULE-LOCK-004", "type": "hard", "statement": "IF an assignment is locked, THEN automated optimization cannot modify its locked fields."},
    {"rule_id": "RULE-LUNCH-005", "type": "hard", "statement": "IF a time slot overlaps 13:00–14:00 lunch break, THEN regular classes are prohibited."},
]


def evaluate_symbolic_rules(assignments: List[Dict[str, Any]], faculty_limits: Optional[Dict[str, float]] = None) -> Dict[str, Any]:
    """Evaluate deterministic symbolic policy rules and return structured rule IDs + pass/fail status."""
    val = evaluate_advanced_constraints(assignments, faculty_limits=faculty_limits)
    triggered: List[Dict[str, Any]] = []
    for v in val["hard_violations"]:
        vt = v["type"]
        rule_id = (
            "RULE-WORKLOAD-002" if vt == "faculty_workload_exceeded"
            else "RULE-ROOM-003" if vt == "classroom_overlap"
            else "RULE-LOCK-004" if vt == "locked_assignment_modified"
            else "RULE-LUNCH-005" if vt == "lunch_break_violation"
            else "RULE-LAB-001" if vt == "equipment_mismatch"
            else "RULE-CONFLICT-000"
        )
        triggered.append({"rule_id": rule_id, "violation_type": vt, "detail": v["detail"]})
    return {
        "rules_checked": len(SYMBOLIC_RULES),
        "all_hard_rules_satisfied": len(triggered) == 0,
        "triggered_rules": triggered,
        "policy_catalog": SYMBOLIC_RULES,
    }


# ---------------------------------------------------------------------------
# 2. Explainable AI (XAI) — Evidence-Backed Scheduling Explanations
# ---------------------------------------------------------------------------
def explain_assignment_decision(
    target: Dict[str, Any],
    all_assignments: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Generate a deterministic, evidence-backed explanation for why an assignment is scheduled where it is."""
    others = [a for a in all_assignments if a.get("id") != target.get("id")]
    check = evaluate_advanced_constraints(others + [target])
    evidence = [
        f"Faculty {target.get('faculty_code')} has no overlapping session on {target.get('day')} {target.get('start_time')}–{target.get('end_time')}.",
        f"Classroom {target.get('room_code')} is conflict-free during this interval.",
        f"Student section {target.get('cohort_code')} has no overlapping class.",
        "Assignment respects the mandatory 13:00–14:00 lunch break policy (RULE-LUNCH-005).",
    ]
    if not check["is_feasible"]:
        evidence = [v["detail"] for v in check["hard_violations"]]

    return {
        "course_code": target.get("course_code"),
        "scheduled_slot": f"{target.get('day')} {target.get('start_time')}–{target.get('end_time')}",
        "room_code": target.get("room_code"),
        "faculty_code": target.get("faculty_code"),
        "is_valid": check["is_feasible"],
        "rule_ids_evaluated": [r["rule_id"] for r in SYMBOLIC_RULES],
        "human_readable_explanation": (
            f"{target.get('course_code')} is scheduled on {target.get('day')} at {target.get('start_time')}–{target.get('end_time')} "
            f"in {target.get('room_code')} with {target.get('faculty_code')} because all mandatory hard constraints are satisfied."
            if check["is_feasible"]
            else f"{target.get('course_code')} currently violates {check['hard_violation_count']} hard constraint(s)."
        ),
        "supporting_evidence": evidence,
    }


# ---------------------------------------------------------------------------
# 3. Isolated What-If Simulator (Never Modifies Published Data)
# ---------------------------------------------------------------------------
def run_what_if_simulation(
    scenario_type: str,
    parameters: Dict[str, Any],
    baseline_assignments: List[Dict[str, Any]],
    available_rooms: List[str],
    faculty_records: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Run an isolated hypothetical what-if scenario without mutating any persisted timetable."""
    baseline_eval = evaluate_advanced_constraints(baseline_assignments)

    if scenario_type == "faculty_unavailable":
        target_fac = str(parameters.get("faculty_code", "F1"))
        day = str(parameters.get("day", "Monday"))
        sim = generate_rescheduling_proposals("faculty_leave", target_fac, day, None, None, baseline_assignments, available_rooms, faculty_records)
    elif scenario_type == "rooms_closed":
        target_room = str(parameters.get("room_code", "R101"))
        day = str(parameters.get("day", "Monday"))
        sim = generate_rescheduling_proposals("room_unavailable", target_room, day, None, None, baseline_assignments, available_rooms, faculty_records)
    elif scenario_type == "holiday_added":
        day = str(parameters.get("day", "Saturday"))
        sim = generate_rescheduling_proposals("holiday", day, day, None, None, baseline_assignments, available_rooms, faculty_records)
    elif scenario_type == "enrollment_increase":
        pct = float(parameters.get("increase_percent", 20))
        affected = [a for a in baseline_assignments]
        return {
            "is_hypothetical_estimate": True,
            "scenario_type": scenario_type,
            "parameters": parameters,
            "baseline_hard_violations": baseline_eval["hard_violation_count"],
            "affected_classes_count": len(affected),
            "summary": f"Hypothetical +{pct:.0f}% enrollment increase requires capacity review across {len(affected)} scheduled session(s).",
            "proposals": [],
        }
    else:
        sim = {"affected_count": 0, "affected_assignments": [], "proposals": []}

    top = sim["proposals"][0] if sim.get("proposals") else None
    return {
        "is_hypothetical_estimate": True,
        "scenario_type": scenario_type,
        "parameters": parameters,
        "baseline_hard_violations": baseline_eval["hard_violation_count"],
        "affected_classes_count": sim.get("affected_count", 0),
        "scenario_feasible": (top["hard_violations"] == 0) if top else True,
        "disruption_score": top["disruption_score"] if top else 0.0,
        "summary": top["summary"] if top else "No classes affected by this hypothetical scenario.",
        "proposals": sim.get("proposals", []),
    }


# ---------------------------------------------------------------------------
# 4. Authorized Knowledge GraphRAG (Semantic Document Retrieval + Citations)
# ---------------------------------------------------------------------------
def _tokenize(text: str) -> Counter:
    return Counter(re.findall(r"[a-z0-9]+", text.lower()))


def retrieve_knowledge_chunks(
    query: str,
    documents: List[Dict[str, Any]],
    top_k: int = 3,
) -> List[Dict[str, Any]]:
    """Rank authorized university policy/document chunks by lexical overlap and return with source citations."""
    q_tokens = _tokenize(query)
    if not q_tokens:
        return []
    scored = []
    for doc in documents:
        content = f"{doc.get('title', '')} {doc.get('content', '')}"
        d_tokens = _tokenize(content)
        overlap = sum((q_tokens & d_tokens).values())
        if overlap > 0:
            score = round(overlap / max(sum(q_tokens.values()), 1), 3)
            scored.append({
                "document_id": doc.get("id"),
                "title": doc.get("title"),
                "category": doc.get("category", "policy"),
                "relevance_score": score,
                "excerpt": str(doc.get("content", ""))[:320],
            })
    scored.sort(key=lambda x: x["relevance_score"], reverse=True)
    return scored[:top_k]


# ---------------------------------------------------------------------------
# 5. Adaptive Optimization Algorithm Recommender
# ---------------------------------------------------------------------------
def recommend_optimization_algorithm(
    num_courses: int,
    num_rooms: int,
    num_locked: int = 0,
    max_runtime_sec: float = 10.0,
) -> Dict[str, Any]:
    """Transparent rule-based algorithm recommender based on dataset size, locks, and time budget."""
    if max_runtime_sec < 1.0:
        algo = "greedy"
        reason = "Sub-second runtime budget favors the deterministic Greedy Baseline Heuristic."
    elif num_courses <= 40 or num_locked > 0:
        algo = "cp_sat"
        reason = "CP-SAT guarantees exact hard-constraint satisfaction and mandatory lock preservation for small-to-medium datasets."
    elif num_courses <= 120:
        algo = "greedy_plus_cpsat"
        reason = "Hybrid Greedy + CP-SAT uses a fast feasible hint to accelerate exact constraint programming."
    else:
        algo = "ga"
        reason = "Multi-Objective Genetic Algorithm scales smoothly for large university datasets (>120 courses)."

    return {
        "recommended_algorithm": algo,
        "reason": reason,
        "suggested_config": {
            "time_limit_seconds": min(max_runtime_sec, 15.0),
            "population_size": 40 if num_courses > 50 else 25,
            "generations": 60 if num_courses > 50 else 40,
            "mutation_rate": 0.15,
            "crossover_rate": 0.8,
        },
    }
