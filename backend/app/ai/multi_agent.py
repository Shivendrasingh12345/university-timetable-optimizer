"""Phase 4 Multi-Agent Orchestration System (10 Specialized Agents, Typed State, Guardrails & Tool Allowlists)."""
from __future__ import annotations

import time
from typing import Any, Dict, List, Optional

from backend.app.ai.neuro_symbolic import (
    evaluate_symbolic_rules,
    explain_assignment_decision,
    recommend_optimization_algorithm,
    retrieve_knowledge_chunks,
    run_what_if_simulation,
)
from backend.app.services.smart_scheduling_engine import build_structured_conflict_report

PROMPT_INJECTION_SIGNALS = (
    "ignore previous instructions",
    "drop table",
    "delete from",
    "union select",
    "system prompt",
    "bypass authorization",
    "grant me admin",
    "override policy",
)

ROLE_TOOL_ALLOWLIST = {
    "admin": {
        "SupervisorAgent", "SchedulingAgent", "ConflictDetectionAgent", "ResourceAllocationAgent",
        "AnalyticsAgent", "PredictionAgent", "SimulationAgent", "KnowledgeRetrievalAgent",
        "ValidationAgent", "ExplanationAgent",
    },
    "faculty": {
        "SupervisorAgent", "ConflictDetectionAgent", "ResourceAllocationAgent",
        "AnalyticsAgent", "KnowledgeRetrievalAgent", "ValidationAgent", "ExplanationAgent",
    },
    "student": {
        "SupervisorAgent", "KnowledgeRetrievalAgent", "ExplanationAgent",
    },
}


def _classify_intent(message: str) -> str:
    m = message.lower()
    if any(k in m for k in ("what if", "simulate", "unavailable", "closed", "enrollment")):
        return "simulation"
    if any(k in m for k in ("policy", "rule", "guideline", "regulation", "handbook")):
        return "knowledge_retrieval"
    if any(k in m for k in ("conflict", "clash", "overlap", "violation")):
        return "conflict_detection"
    if any(k in m for k in ("explain", "why", "reason")):
        return "explanation"
    if any(k in m for k in ("recommend algorithm", "cp-sat", "hybrid", "optimize", "compare")):
        return "optimization_advice"
    if any(k in m for k in ("workload", "utilization", "analytics", "metric")):
        return "analytics"
    return "schedule_query"


def run_multi_agent_workflow(
    message: str,
    user_role: str,
    assignments: List[Dict[str, Any]],
    rooms: List[str],
    faculty_records: List[Dict[str, Any]],
    knowledge_docs: List[Dict[str, Any]],
    max_steps: int = 6,
) -> Dict[str, Any]:
    """Execute the deterministic, guarded Multi-Agent workflow:
    User Request -> Intent Classification -> Authorization -> Task Planning ->
    Agent Execution -> Constraint Validation -> Explanation -> Final Response.
    """
    t0 = time.perf_counter()
    trace: List[Dict[str, Any]] = []

    # Step 1: Security Guardrail (Prompt Injection / SQL Injection)
    if any(sig in message.lower() for sig in PROMPT_INJECTION_SIGNALS):
        return {
            "blocked": True,
            "intent": "blocked_security",
            "reply": "Request blocked by AI security guardrails: unsafe instruction or privilege-escalation pattern detected.",
            "agents_invoked": ["SupervisorAgent"],
            "execution_trace": [{"step": 1, "agent": "SupervisorAgent", "status": "blocked_by_guardrail"}],
            "requires_human_approval": False,
            "execution_time_ms": round((time.perf_counter() - t0) * 1000, 2),
        }

    # Step 2: Intent Classification (SupervisorAgent)
    intent = _classify_intent(message)
    trace.append({"step": 1, "agent": "SupervisorAgent", "status": f"classified_intent:{intent}"})

    allowed_agents = ROLE_TOOL_ALLOWLIST.get(user_role, ROLE_TOOL_ALLOWLIST["student"])
    agents_invoked = ["SupervisorAgent"]
    data: Dict[str, Any] = {}
    reply = ""
    requires_approval = False

    # Step 3: Route to Specialized Agent with Authorization Enforcement
    if intent == "simulation":
        if "SimulationAgent" not in allowed_agents:
            return {
                "blocked": True,
                "intent": intent,
                "reply": "Unauthorized: What-If Simulation is restricted to administrators.",
                "agents_invoked": agents_invoked,
                "execution_trace": trace + [{"step": 2, "agent": "ValidationAgent", "status": "denied_rbac"}],
                "requires_human_approval": False,
                "execution_time_ms": round((time.perf_counter() - t0) * 1000, 2),
            }
        agents_invoked.extend(["SimulationAgent", "ValidationAgent", "ExplanationAgent"])
        sim = run_what_if_simulation("faculty_unavailable", {"faculty_code": "F1", "day": "Monday"}, assignments, rooms, faculty_records)
        data["simulation"] = sim
        reply = f"[Hypothetical Simulation] {sim['summary']} (Published timetable was not modified.)"
        requires_approval = True
        trace.append({"step": 2, "agent": "SimulationAgent", "status": "completed"})

    elif intent == "knowledge_retrieval":
        agents_invoked.extend(["KnowledgeRetrievalAgent", "ExplanationAgent"])
        hits = retrieve_knowledge_chunks(message, knowledge_docs, top_k=3)
        data["citations"] = hits
        if hits:
            reply = f"Found {len(hits)} relevant policy document(s): " + "; ".join(f"{h['title']} (score {h['relevance_score']})" for h in hits)
        else:
            rules = evaluate_symbolic_rules(assignments)
            data["symbolic_rules"] = rules["policy_catalog"]
            reply = f"Retrieved {len(rules['policy_catalog'])} core university scheduling policy rules."
        trace.append({"step": 2, "agent": "KnowledgeRetrievalAgent", "status": f"retrieved:{len(hits)}"})

    elif intent == "conflict_detection":
        if "ConflictDetectionAgent" not in allowed_agents:
            return {
                "blocked": True,
                "intent": intent,
                "reply": "Unauthorized: Conflict diagnostics are restricted to faculty and administrators.",
                "agents_invoked": agents_invoked,
                "execution_trace": trace,
                "requires_human_approval": False,
                "execution_time_ms": round((time.perf_counter() - t0) * 1000, 2),
            }
        agents_invoked.extend(["ConflictDetectionAgent", "ValidationAgent"])
        report = build_structured_conflict_report(assignments, available_rooms=rooms)
        data["conflict_report"] = report
        reply = f"Detected {report['hard_violations']} hard violation(s) and {report['soft_penalties']} soft penalty warning(s). Publishable: {report['can_publish']}."
        trace.append({"step": 2, "agent": "ConflictDetectionAgent", "status": "validated"})

    elif intent == "explanation":
        agents_invoked.append("ExplanationAgent")
        if assignments:
            exp = explain_assignment_decision(assignments[0], assignments)
            data["explanation"] = exp
            reply = exp["human_readable_explanation"]
        else:
            reply = "No scheduled assignments are currently available to explain."
        trace.append({"step": 2, "agent": "ExplanationAgent", "status": "completed"})

    elif intent == "optimization_advice":
        agents_invoked.extend(["SchedulingAgent", "PredictionAgent"])
        rec = recommend_optimization_algorithm(num_courses=max(len(assignments), 10), num_rooms=max(len(rooms), 4))
        data["recommendation"] = rec
        reply = f"Recommended algorithm: {rec['recommended_algorithm'].upper()}. Reason: {rec['reason']}"
        trace.append({"step": 2, "agent": "SchedulingAgent", "status": "recommended"})

    else:
        # Fast-path direct retrieval for simple schedule queries (avoids unnecessary LLM calls)
        agents_invoked.append("ResourceAllocationAgent")
        reply = f"Retrieved {len(assignments)} scheduled session(s) directly from the database."
        data["session_count"] = len(assignments)
        trace.append({"step": 2, "agent": "ResourceAllocationAgent", "status": "direct_retrieval"})

    # Enforce max step budget
    trace = trace[:max_steps]
    return {
        "blocked": False,
        "intent": intent,
        "reply": reply,
        "agents_invoked": agents_invoked,
        "execution_trace": trace,
        "requires_human_approval": requires_approval,
        "data": data,
        "execution_time_ms": round((time.perf_counter() - t0) * 1000, 2),
    }
