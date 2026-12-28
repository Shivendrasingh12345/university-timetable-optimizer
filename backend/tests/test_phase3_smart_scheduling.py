"""Phase 3 Smart Scheduling & Dynamic Timetable Management automated test suite."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from backend.app.core.config import settings
from backend.app.database.db_importer import seed_default_data
from backend.app.database.session import SessionLocal, init_db
from backend.app.main import app
from backend.app.models.db_models import ClassroomRecord, FacultyRecord
from backend.app.security.auth import reset_rate_limits


@pytest.fixture(scope="module")
def client():
    init_db()
    db = SessionLocal()
    try:
        seed = seed_default_data(db)
        uni_id = seed["university_id"]
        # Seed 2 faculty & 2 classrooms for substitute & room-unavailability tests
        for code, name, dept in [("F1", "Dr. Rajesh Sharma", "CSE"), ("F2", "Dr. Priya Nair", "CSE")]:
            if not db.query(FacultyRecord).filter(FacultyRecord.university_id == uni_id, FacultyRecord.faculty_code == code).first():
                db.add(FacultyRecord(university_id=uni_id, faculty_code=code, name=name, department_name=dept, max_hours_per_week=18.0))
        for rcode, rname, cap in [("R101", "Lecture Hall 101", 60), ("R102", "Lecture Hall 102", 60)]:
            if not db.query(ClassroomRecord).filter(ClassroomRecord.university_id == uni_id, ClassroomRecord.room_code == rcode).first():
                db.add(ClassroomRecord(university_id=uni_id, room_code=rcode, room_name=rname, capacity=cap, building="Block A"))
        db.commit()
    finally:
        db.close()

    with TestClient(app) as c:
        yield c


def _login(client: TestClient, email: str, password: str) -> str:
    reset_rate_limits()
    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    return res.json()["access_token"]


def _hdr(tok: str) -> dict:
    return {"Authorization": f"Bearer {tok}"}


def _create_draft_timetable(client: TestClient, admin_tok: str) -> dict:
    res = client.post(
        "/api/v1/timetables",
        headers=_hdr(admin_tok),
        json={
            "name": "Phase 3 Test Draft",
            "algorithm": "ga",
            "fitness_score": 950.0,
            "assignments": [
                {"course_code": "CS101", "course_name": "Data Structures", "faculty_code": "F1", "room_code": "R101", "cohort_code": "CS-3A", "day": "Monday", "start_time": "09:00", "end_time": "10:00"},
                {"course_code": "CS102", "course_name": "Algorithms", "faculty_code": "F2", "room_code": "R102", "cohort_code": "CS-3B", "day": "Monday", "start_time": "10:00", "end_time": "11:00"},
            ],
        },
    )
    assert res.status_code == 201, res.text
    return res.json()


def test_edit_assignment_conflict_rejection_optimistic_lock_and_undo_redo(client: TestClient):
    admin_tok = _login(client, "admin@galgotias.edu.in", settings.DEFAULT_ADMIN_PASSWORD)
    tt = _create_draft_timetable(client, admin_tok)
    tt_id = tt["id"]
    a1_id = tt["assignments"][0]["id"]

    # Optimistic locking mismatch rejected (409)
    stale = client.patch(
        f"/api/v1/scheduling/timetables/{tt_id}/assignments/{a1_id}",
        headers=_hdr(admin_tok),
        json={"day": "Tuesday", "expected_version": 999},
    )
    assert stale.status_code == 409

    # Moving into lunch break (13:00-14:00) rejected (409)
    lunch = client.patch(
        f"/api/v1/scheduling/timetables/{tt_id}/assignments/{a1_id}",
        headers=_hdr(admin_tok),
        json={"day": "Monday", "start_time": "13:00", "end_time": "14:00"},
    )
    assert lunch.status_code == 409

    # Valid move succeeds
    ok = client.patch(
        f"/api/v1/scheduling/timetables/{tt_id}/assignments/{a1_id}",
        headers=_hdr(admin_tok),
        json={"day": "Wednesday", "start_time": "11:00", "end_time": "12:00", "expected_version": 1},
    )
    assert ok.status_code == 200

    # Undo & Redo
    u = client.post(f"/api/v1/scheduling/timetables/{tt_id}/undo", headers=_hdr(admin_tok))
    assert u.status_code == 200
    assert u.json()["restored"]["day"] == "Monday"

    r = client.post(f"/api/v1/scheduling/timetables/{tt_id}/redo", headers=_hdr(admin_tok))
    assert r.status_code == 200
    assert r.json()["applied"]["day"] == "Wednesday"


def test_timetable_locking_prevents_modification_and_preserves_in_incremental_opt(client: TestClient):
    admin_tok = _login(client, "admin@galgotias.edu.in", settings.DEFAULT_ADMIN_PASSWORD)
    tt = _create_draft_timetable(client, admin_tok)
    tt_id = tt["id"]
    a1_id = tt["assignments"][0]["id"]

    # Lock assignment 1
    lk = client.post(
        "/api/v1/scheduling/locks",
        headers=_hdr(admin_tok),
        json={"timetable_id": tt_id, "lock_type": "assignment", "target_id": str(a1_id), "reason": "Dean lecture"},
    )
    assert lk.status_code == 201
    lock_id = lk.json()["id"]

    # Editing locked assignment must be rejected (409)
    denied = client.patch(
        f"/api/v1/scheduling/timetables/{tt_id}/assignments/{a1_id}",
        headers=_hdr(admin_tok),
        json={"day": "Thursday"},
    )
    assert denied.status_code == 409

    # Incremental optimization preserves locked assignment
    inc = client.post(
        "/api/v1/scheduling/optimize/incremental",
        headers=_hdr(admin_tok),
        json={"timetable_id": tt_id, "target_day": "Monday"},
    )
    assert inc.status_code == 200
    assert inc.json()["preserved_count"] >= 1

    # Unlock works
    unlk = client.delete(f"/api/v1/scheduling/locks/{lock_id}", headers=_hdr(admin_tok))
    assert unlk.status_code == 200


def test_faculty_leave_substitute_recommendation_and_notification(client: TestClient):
    faculty_tok = _login(client, "faculty@galgotias.edu.in", "Faculty@12345")
    admin_tok = _login(client, "admin@galgotias.edu.in", settings.DEFAULT_ADMIN_PASSWORD)
    tt = _create_draft_timetable(client, admin_tok)
    tt_id = tt["id"]
    a1_id = tt["assignments"][0]["id"]

    # Faculty submits leave
    lv = client.post(
        "/api/v1/scheduling/leaves",
        headers=_hdr(faculty_tok),
        json={"leave_date": "2026-03-16", "day_of_week": "Monday", "is_full_day": True, "reason": "Conference"},
    )
    assert lv.status_code == 201
    leave_id = lv.json()["id"]

    # Admin gets substitute faculty recommendation for F1's Monday 09:00 class (F2 is free!)
    subs = client.get(
        f"/api/v1/scheduling/substitutes/recommend?timetable_id={tt_id}&assignment_id={a1_id}",
        headers=_hdr(admin_tok),
    )
    assert subs.status_code == 200
    assert any(s["faculty_code"] == "F2" for s in subs.json()["recommendations"])

    # Admin approves leave -> triggers proposal & sends notification to faculty
    dec = client.patch(
        f"/api/v1/scheduling/leaves/{leave_id}/decision",
        headers=_hdr(admin_tok),
        json={"decision": "approved", "review_note": "Approved", "timetable_id": tt_id},
    )
    assert dec.status_code == 200
    assert dec.json()["status"] == "approved"
    assert dec.json()["resolution_status"] == "proposed"

    # Faculty receives notification
    notifs = client.get("/api/v1/scheduling/notifications", headers=_hdr(faculty_tok))
    assert notifs.status_code == 200
    assert notifs.json()["unread_count"] >= 1


def test_room_unavailability_rescheduling_proposal_and_approval(client: TestClient):
    admin_tok = _login(client, "admin@galgotias.edu.in", settings.DEFAULT_ADMIN_PASSWORD)
    tt = _create_draft_timetable(client, admin_tok)
    tt_id = tt["id"]

    # Mark R101 under maintenance on Monday
    ru = client.post(
        "/api/v1/scheduling/resources/unavailability",
        headers=_hdr(admin_tok),
        json={"room_code": "R101", "status": "under_maintenance", "day_of_week": "Monday", "start_time": "08:00", "end_time": "17:00"},
    )
    assert ru.status_code == 201

    # Structured conflict report detects room_unavailable and blocks publishing
    cnf = client.get(f"/api/v1/scheduling/conflicts/{tt_id}", headers=_hdr(admin_tok))
    assert cnf.status_code == 200
    assert cnf.json()["hard_violations"] >= 1
    assert cnf.json()["can_publish"] is False

    # Analyze disruption & generate proposal
    an = client.post(
        "/api/v1/scheduling/reschedule/analyze",
        headers=_hdr(admin_tok),
        json={"timetable_id": tt_id, "disruption_type": "room_unavailable", "target_ref": "R101", "day_of_week": "Monday"},
    )
    assert an.status_code == 201
    assert an.json()["affected_count"] == 1
    proposal_id = an.json()["proposals"][0]["proposal_id"]

    # Approve & apply proposal -> creates v2
    app_res = client.post(f"/api/v1/scheduling/reschedule/proposals/{proposal_id}/approve", headers=_hdr(admin_tok))
    assert app_res.status_code == 200
    assert app_res.json()["current_version"] == 2


def test_calendar_templates_and_recommendations(client: TestClient):
    admin_tok = _login(client, "admin@galgotias.edu.in", settings.DEFAULT_ADMIN_PASSWORD)
    tt = _create_draft_timetable(client, admin_tok)

    ev = client.post(
        "/api/v1/scheduling/calendar/events",
        headers=_hdr(admin_tok),
        json={"title": "Foundation Day", "event_type": "holiday", "event_date": "2026-04-10", "day_of_week": "Friday", "blocks_classes": True},
    )
    assert ev.status_code == 201

    tpl = client.post(
        "/api/v1/scheduling/templates",
        headers=_hdr(admin_tok),
        json={"name": "Standard 5-Day Week", "template_type": "standard_weekly"},
    )
    assert tpl.status_code == 201

    recs = client.get(f"/api/v1/scheduling/recommendations/{tt['id']}", headers=_hdr(admin_tok))
    assert recs.status_code == 200
    assert "recommendations" in recs.json()
