"""
Comprehensive automated tests for the upgraded AI Timetable Assistant:
- 52-query multilingual, abbreviation, typo, multi-turn, authorization & out-of-scope benchmark
- Per-user session isolation (no memory leakage between users)
- Confirm/Cancel rescheduling workflow with constraint revalidation & role enforcement
- Developer diagnostics structure & secret safety
"""

import pytest
from fastapi import HTTPException

from backend.app.routes.timetable_routes import (
    AssistantChatRequest,
    AssistantConfirmRequest,
    assistant_chat_endpoint,
    assistant_confirm_endpoint,
    assistant_reset_endpoint,
    run_baseline_schedule,
)
from backend.app.schemas.timetable_schemas import BaselineRequest
from backend.tests.benchmark_ai_assistant import run_benchmark


def test_52_query_accuracy_benchmark():
    summary = run_benchmark("PYTEST_AFTER")
    assert summary["total_queries"] >= 50
    assert summary["intent_accuracy_pct"] == 100.0
    assert summary["function_selection_accuracy_pct"] == 100.0
    assert summary["factual_response_accuracy_pct"] == 100.0
    assert summary["unauthorized_modifications"] == 0
    assert summary["invalid_recommendations"] == 0


def test_session_isolation_between_users():
    run_baseline_schedule(BaselineRequest(sort_strategy="degree", dataset_name="small"))
    assistant_reset_endpoint("user_alpha")
    assistant_reset_endpoint("user_beta")

    # User Alpha asks about F01 on Monday
    r1 = assistant_chat_endpoint(
        AssistantChatRequest(message="Show my Monday timetable", dataset_name="small", session_id="user_alpha", user_role="faculty", user_faculty_id="F01")
    )
    assert r1["intent"] == "faculty_schedule"

    # User Beta (different session, no prior context) asks "Move my first lecture to Wednesday" -> must NOT inherit Alpha's context
    r_beta = assistant_chat_endpoint(
        AssistantChatRequest(message="Move my first lecture to Wednesday", dataset_name="small", session_id="user_beta", user_role="faculty", user_faculty_id="F02")
    )
    assert r_beta["intent"] == "clarify"


def test_rescheduling_confirm_cancel_and_student_authorization():
    run_baseline_schedule(BaselineRequest(sort_strategy="degree", dataset_name="small"))
    assistant_reset_endpoint("admin_confirm_sess")

    # Propose rescheduling CS201
    prop_resp = assistant_chat_endpoint(
        AssistantChatRequest(message="Suggest a free slot to reschedule CS201", dataset_name="small", session_id="admin_confirm_sess", user_role="admin")
    )
    assert prop_resp["intent"] == "recommend_reschedule"
    assert prop_resp["pending_action"] is not None
    proposal_id = prop_resp["pending_action"]["proposal_id"]

    # Student attempting to confirm -> HTTP 403
    with pytest.raises(HTTPException) as exc:
        assistant_confirm_endpoint(
            AssistantConfirmRequest(session_id="admin_confirm_sess", proposal_id=proposal_id, action="confirm", user_role="student")
        )
    assert exc.value.status_code == 403

    # Admin confirms -> revalidates and applies with 0 hard conflicts
    conf = assistant_confirm_endpoint(
        AssistantConfirmRequest(session_id="admin_confirm_sess", proposal_id=proposal_id, action="confirm", user_role="admin")
    )
    assert conf["success"] is True
    assert conf["modified"] is True
    assert conf["hard_violations"] == 0

    # Cancel flow
    prop2 = assistant_chat_endpoint(
        AssistantChatRequest(message="Move CS201 to Thursday", dataset_name="small", session_id="admin_confirm_sess", user_role="admin")
    )
    if prop2["pending_action"]:
        cancel_res = assistant_confirm_endpoint(
            AssistantConfirmRequest(session_id="admin_confirm_sess", proposal_id=prop2["pending_action"]["proposal_id"], action="cancel", user_role="admin")
        )
        assert cancel_res["modified"] is False


def test_diagnostics_structure_and_no_secret_leakage():
    run_baseline_schedule(BaselineRequest(sort_strategy="degree", dataset_name="small"))
    resp = assistant_chat_endpoint(
        AssistantChatRequest(message="Who has the highest faculty workload?", dataset_name="small", session_id="diag_sess", user_role="admin")
    )
    diag = resp["diagnostics"]
    for key in (
        "detected_intent",
        "extracted_entities",
        "selected_function",
        "db_summary",
        "ai_provider_status",
        "response_time_ms",
        "constraint_validation",
        "fallback_reason",
    ):
        assert key in diag
    assert "api_key" not in str(diag).lower() or "missing_api_key" in str(diag).lower()
