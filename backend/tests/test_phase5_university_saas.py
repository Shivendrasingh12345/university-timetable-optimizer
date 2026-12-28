"""Phase 5 University Management, Multi-Tenant SaaS, Exams, Seating, Invigilators, Attendance, Bookings & ICS tests."""
from __future__ import annotations

import uuid
import pytest
from fastapi.testclient import TestClient

from backend.app.core.config import settings
from backend.app.database.db_importer import seed_default_data
from backend.app.database.session import SessionLocal, init_db
from backend.app.main import app
from backend.app.models.db_models import FacultyRecord
from backend.app.security.auth import reset_rate_limits


@pytest.fixture(scope="module")
def client():
    init_db()
    db = SessionLocal()
    try:
        seed = seed_default_data(db)
        uni_id = seed["university_id"]
        for code, name in [("F1", "Dr. Rajesh Sharma"), ("F2", "Dr. Priya Nair")]:
            if not db.query(FacultyRecord).filter(FacultyRecord.university_id == uni_id, FacultyRecord.faculty_code == code).first():
                db.add(FacultyRecord(university_id=uni_id, faculty_code=code, name=name))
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


def test_superadmin_onboarding_and_rbac_enforcement(client: TestClient):
    sa_tok = _login(client, "superadmin@unioptima.ai", "SuperAdmin@2026!")
    admin_tok = _login(client, "admin@galgotias.edu.in", settings.DEFAULT_ADMIN_PASSWORD)

    # Regular university admin cannot access Super Admin portal (403)
    assert client.get("/api/v1/campus/superadmin/overview", headers=_hdr(admin_tok)).status_code == 403

    # Super Admin can view overview & onboard a new university
    ov = client.get("/api/v1/campus/superadmin/overview", headers=_hdr(sa_tok))
    assert ov.status_code == 200
    assert ov.json()["registered_universities"] >= 1

    code = f"UNI{uuid.uuid4().hex[:5].upper()}"
    ob = client.post(
        "/api/v1/campus/superadmin/universities",
        headers=_hdr(sa_tok),
        json={"code": code, "name": f"Demo University {code}", "plan_code": "professional"},
    )
    assert ob.status_code == 201
    assert ob.json()["plan_code"] == "professional"


def test_exam_seating_interleaving_capacity_and_invigilators(client: TestClient):
    admin_tok = _login(client, "admin@galgotias.edu.in", settings.DEFAULT_ADMIN_PASSWORD)

    ex = client.post(
        "/api/v1/campus/exams/sessions",
        headers=_hdr(admin_tok),
        json={"name": "End-Sem May 2026", "exam_type": "end_semester", "exam_date": "2026-05-15", "start_time": "09:30", "end_time": "12:30"},
    )
    assert ex.status_code == 201
    ex_id = ex.json()["id"]

    # Valid seating plan with 2 subjects interleaved in 2x3 = 6 seats
    seat = client.post(
        "/api/v1/campus/exams/seating/generate",
        headers=_hdr(admin_tok),
        json={
            "exam_session_id": ex_id,
            "room_code": "R101",
            "rows": 2,
            "cols": 3,
            "students_by_course": {"CS101": ["S1", "S2", "S3"], "CS102": ["S4", "S5", "S6"]},
        },
    )
    assert seat.status_code == 200
    allocs = seat.json()["allocations"]
    assert len(allocs) == 6
    # Adjacent seats have different courses due to round-robin interleaving
    assert allocs[0]["course_code"] != allocs[1]["course_code"]

    # Capacity overflow rejected with 409
    overflow = client.post(
        "/api/v1/campus/exams/seating/generate",
        headers=_hdr(admin_tok),
        json={
            "exam_session_id": ex_id,
            "room_code": "R101",
            "rows": 1,
            "cols": 2,
            "students_by_course": {"CS101": ["S1", "S2", "S3"]},
        },
    )
    assert overflow.status_code == 409

    # Fair invigilator allocation
    inv = client.post(
        "/api/v1/campus/exams/invigilators/allocate",
        headers=_hdr(admin_tok),
        json={"exam_session_id": ex_id, "room_codes": ["R101", "R102"]},
    )
    assert inv.status_code == 200
    assert len(inv.json()["assignments"]) == 2


def test_attendance_excludes_cancelled_sessions(client: TestClient):
    fac_tok = _login(client, "faculty@galgotias.edu.in", "Faculty@12345")
    roll = f"ROLL-{uuid.uuid4().hex[:6].upper()}"

    # 1 conducted session (present)
    s1 = client.post(
        "/api/v1/campus/attendance/sessions",
        headers=_hdr(fac_tok),
        json={"course_code": "CS101", "cohort_code": "CS-3A", "session_date": "2026-03-10", "is_cancelled": False, "records": [{"roll_number": roll, "status": "present"}]},
    )
    assert s1.status_code == 201

    # 1 cancelled session (must NOT count as absence)
    s2 = client.post(
        "/api/v1/campus/attendance/sessions",
        headers=_hdr(fac_tok),
        json={"course_code": "CS101", "cohort_code": "CS-3A", "session_date": "2026-03-11", "is_cancelled": True, "records": [{"roll_number": roll, "status": "absent"}]},
    )
    assert s2.status_code == 201

    summ = client.get(f"/api/v1/campus/attendance/summary/{roll}", headers=_hdr(fac_tok))
    assert summ.status_code == 200
    assert summ.json()["conducted_sessions"] == 1
    assert summ.json()["attendance_percentage"] == 100.0


def test_resource_booking_double_booking_prevention_and_ics_export(client: TestClient):
    admin_tok = _login(client, "admin@galgotias.edu.in", settings.DEFAULT_ADMIN_PASSWORD)
    bdate = f"2026-06-{uuid.uuid4().int % 20 + 10}"

    # First booking + approval
    b1 = client.post(
        "/api/v1/campus/bookings",
        headers=_hdr(admin_tok),
        json={"room_code": "AUD-1", "booking_date": bdate, "start_time": "10:00", "end_time": "12:00", "purpose": "Keynote"},
    )
    assert b1.status_code == 201
    bid = b1.json()["id"]
    assert client.patch(f"/api/v1/campus/bookings/{bid}/decision?decision=approved", headers=_hdr(admin_tok)).status_code == 200

    # Overlapping booking rejected with 409
    b2 = client.post(
        "/api/v1/campus/bookings",
        headers=_hdr(admin_tok),
        json={"room_code": "AUD-1", "booking_date": bdate, "start_time": "11:00", "end_time": "13:00", "purpose": "Conflict"},
    )
    assert b2.status_code == 409

    # RFC-5545 ICS calendar export
    ics = client.get("/api/v1/campus/calendar/export.ics", headers=_hdr(admin_tok))
    assert ics.status_code == 200
    assert "BEGIN:VCALENDAR" in ics.text
    assert "END:VCALENDAR" in ics.text
