"""Phase 5 University Management, Exams, Attendance, Resource Bookings, Announcements, ICS Export & Multi-Tenant SaaS APIs (/api/v1/campus)."""
from __future__ import annotations

from typing import Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.app.database.session import get_db
from backend.app.models.db_models import (
    AcademicProgram,
    AnnouncementRecord,
    AttendanceRecord,
    AttendanceSession,
    CampusRecord,
    ExamAssignment,
    ExamSession,
    FacultyRecord,
    InvigilatorAssignment,
    ResourceBooking,
    StudentSeatAllocation,
    SubscriptionRecord,
    SupportTicket,
    TimetableRecord,
    University,
    User,
)
from backend.app.security.auth import (
    get_current_user,
    record_audit_log,
    require_roles,
)
from backend.app.services.phase5_services import (
    PLAN_ENTITLEMENTS,
    allocate_invigilators,
    build_ics_calendar,
    generate_seating_plan,
    has_entitlement,
)
from backend.app.validators.advanced_constraints import intervals_overlap

router = APIRouter(prefix="/api/v1/campus", tags=["Phase 5 University Management & SaaS"])


def _get_university_plan(db: Session, university_id: int) -> str:
    sub = db.query(SubscriptionRecord).filter(SubscriptionRecord.university_id == university_id).first()
    return sub.plan_code if sub else "enterprise"


# ---------------------------------------------------------------------------
# 1. Super Admin Portal (Platform-Level SaaS Management)
# ---------------------------------------------------------------------------
@router.get("/superadmin/overview")
def superadmin_overview(
    user: User = Depends(require_roles("super_admin")),
    db: Session = Depends(get_db),
):
    return {
        "registered_universities": db.query(University).count(),
        "registered_users": db.query(User).count(),
        "timetables_generated": db.query(TimetableRecord).count(),
        "open_support_tickets": db.query(SupportTicket).filter(SupportTicket.status == "open").count(),
    }


class UniversityCreateRequest(BaseModel):
    code: str = Field(..., min_length=2, max_length=32)
    name: str = Field(..., min_length=2, max_length=200)
    plan_code: str = "professional"


@router.post("/superadmin/universities", status_code=status.HTTP_201_CREATED)
def onboard_university(
    payload: UniversityCreateRequest,
    user: User = Depends(require_roles("super_admin")),
    db: Session = Depends(get_db),
):
    if db.query(University).filter(University.code == payload.code).first():
        raise HTTPException(status_code=409, detail=f"University code '{payload.code}' already exists.")
    uni = University(code=payload.code, name=payload.name)
    db.add(uni)
    db.flush()
    plan = PLAN_ENTITLEMENTS.get(payload.plan_code, PLAN_ENTITLEMENTS["professional"])
    db.add(
        SubscriptionRecord(
            university_id=uni.id,
            plan_code=payload.plan_code if payload.plan_code in PLAN_ENTITLEMENTS else "professional",
            status="active",
            max_courses=plan["max_courses"],
            max_users=plan["max_users"],
        )
    )
    record_audit_log(db, "superadmin.university_onboard", "university", str(uni.id), user=user, university_id=uni.id)
    db.commit()
    db.refresh(uni)
    return {"id": uni.id, "code": uni.code, "name": uni.name, "plan_code": payload.plan_code}


# ---------------------------------------------------------------------------
# 2. Academic Structure (Campuses & Programs)
# ---------------------------------------------------------------------------
class CampusCreate(BaseModel):
    code: str
    name: str
    location: str = ""


@router.post("/campuses", status_code=status.HTTP_201_CREATED)
def create_campus(
    payload: CampusCreate,
    user: User = Depends(require_roles("admin", "super_admin")),
    db: Session = Depends(get_db),
):
    c = CampusRecord(university_id=user.university_id, **payload.model_dump())
    db.add(c)
    db.commit()
    db.refresh(c)
    return {"id": c.id, "code": c.code, "name": c.name, "location": c.location}


@router.get("/campuses")
def list_campuses(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    items = db.query(CampusRecord).filter(CampusRecord.university_id == user.university_id).all()
    return {"items": [{"id": c.id, "code": c.code, "name": c.name, "location": c.location} for c in items]}


class ProgramCreate(BaseModel):
    code: str
    name: str
    degree_level: str = "UG"
    department_code: str = "CSE"


@router.post("/programs", status_code=status.HTTP_201_CREATED)
def create_program(
    payload: ProgramCreate,
    user: User = Depends(require_roles("admin", "super_admin")),
    db: Session = Depends(get_db),
):
    p = AcademicProgram(university_id=user.university_id, **payload.model_dump())
    db.add(p)
    db.commit()
    db.refresh(p)
    return {"id": p.id, "code": p.code, "name": p.name, "degree_level": p.degree_level}


@router.get("/programs")
def list_programs(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    items = db.query(AcademicProgram).filter(AcademicProgram.university_id == user.university_id).all()
    return {"items": [{"id": p.id, "code": p.code, "name": p.name, "degree_level": p.degree_level, "department_code": p.department_code} for p in items]}


# ---------------------------------------------------------------------------
# 3. Examination Scheduling, Seating Allocation & Invigilator Allocation
# ---------------------------------------------------------------------------
class ExamSessionCreate(BaseModel):
    name: str
    exam_type: str = "end_semester"
    exam_date: str
    start_time: str
    end_time: str


@router.post("/exams/sessions", status_code=status.HTTP_201_CREATED)
def create_exam_session(
    payload: ExamSessionCreate,
    user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    plan = _get_university_plan(db, user.university_id)
    if not has_entitlement(plan, "exam_management"):
        raise HTTPException(status_code=403, detail="Examination management requires Professional or Enterprise plan.")
    ex = ExamSession(university_id=user.university_id, created_by_user_id=user.id, **payload.model_dump())
    db.add(ex)
    db.commit()
    db.refresh(ex)
    return {"id": ex.id, "name": ex.name, "exam_date": ex.exam_date, "status": ex.status}


@router.get("/exams/sessions")
def list_exam_sessions(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    items = db.query(ExamSession).filter(ExamSession.university_id == user.university_id).order_by(ExamSession.exam_date).all()
    return {"items": [{"id": e.id, "name": e.name, "exam_type": e.exam_type, "exam_date": e.exam_date, "start_time": e.start_time, "end_time": e.end_time, "status": e.status} for e in items]}


class SeatingGenerateRequest(BaseModel):
    exam_session_id: int
    room_code: str
    rows: int = Field(..., ge=1, le=50)
    cols: int = Field(..., ge=1, le=50)
    students_by_course: Dict[str, List[str]]
    unavailable_seats: List[str] = Field(default_factory=list)


@router.post("/exams/seating/generate")
def generate_exam_seating(
    payload: SeatingGenerateRequest,
    user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    ex = db.query(ExamSession).filter(ExamSession.id == payload.exam_session_id, ExamSession.university_id == user.university_id).first()
    if not ex:
        raise HTTPException(status_code=404, detail="Exam session not found.")
    plan = generate_seating_plan(payload.room_code, payload.rows, payload.cols, payload.students_by_course, payload.unavailable_seats)
    if not plan["feasible"]:
        raise HTTPException(status_code=409, detail=plan["reason"])

    db.query(StudentSeatAllocation).filter(
        StudentSeatAllocation.exam_session_id == ex.id,
        StudentSeatAllocation.room_code == payload.room_code,
    ).delete()
    for a in plan["allocations"]:
        db.add(
            StudentSeatAllocation(
                university_id=user.university_id,
                exam_session_id=ex.id,
                room_code=a["room_code"],
                seat_label=a["seat_label"],
                roll_number=a["roll_number"],
                course_code=a["course_code"],
            )
        )
    db.commit()
    return plan


class InvigilatorAllocateRequest(BaseModel):
    exam_session_id: int
    room_codes: List[str]


@router.post("/exams/invigilators/allocate")
def allocate_exam_invigilators(
    payload: InvigilatorAllocateRequest,
    user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    ex = db.query(ExamSession).filter(ExamSession.id == payload.exam_session_id, ExamSession.university_id == user.university_id).first()
    if not ex:
        raise HTTPException(status_code=404, detail="Exam session not found.")
    fac_records = db.query(FacultyRecord).filter(FacultyRecord.university_id == user.university_id).all()
    fac_list = [{"faculty_code": f.faculty_code, "name": f.name} for f in fac_records]
    res = allocate_invigilators(payload.room_codes, fac_list)
    if not res["feasible"]:
        raise HTTPException(status_code=409, detail=res["reason"])

    for a in res["assignments"]:
        db.add(
            InvigilatorAssignment(
                university_id=user.university_id,
                exam_session_id=ex.id,
                room_code=a["room_code"],
                faculty_code=a["faculty_code"],
            )
        )
    db.commit()
    return res


# ---------------------------------------------------------------------------
# 4. Attendance Management (Cancelled Classes Excluded from Absences)
# ---------------------------------------------------------------------------
class AttendanceSubmitRequest(BaseModel):
    course_code: str
    cohort_code: str
    session_date: str
    is_cancelled: bool = False
    records: List[Dict[str, str]] = Field(default_factory=list)  # [{"roll_number": "S01", "status": "present"}]


@router.post("/attendance/sessions", status_code=status.HTTP_201_CREATED)
def submit_attendance(
    payload: AttendanceSubmitRequest,
    user: User = Depends(require_roles("admin", "faculty")),
    db: Session = Depends(get_db),
):
    sess = AttendanceSession(
        university_id=user.university_id,
        course_code=payload.course_code,
        cohort_code=payload.cohort_code,
        faculty_code=user.faculty_code or "ADMIN",
        session_date=payload.session_date,
        is_cancelled=payload.is_cancelled,
    )
    db.add(sess)
    db.flush()
    if not payload.is_cancelled:
        for r in payload.records:
            db.add(
                AttendanceRecord(
                    university_id=user.university_id,
                    attendance_session_id=sess.id,
                    roll_number=r["roll_number"],
                    status=r.get("status", "present"),
                )
            )
    db.commit()
    return {"session_id": sess.id, "is_cancelled": sess.is_cancelled, "recorded_count": 0 if sess.is_cancelled else len(payload.records)}


@router.get("/attendance/summary/{roll_number}")
def get_student_attendance_summary(
    roll_number: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    # Join with non-cancelled sessions only
    rows = (
        db.query(AttendanceRecord, AttendanceSession)
        .join(AttendanceSession, AttendanceRecord.attendance_session_id == AttendanceSession.id)
        .filter(
            AttendanceRecord.university_id == user.university_id,
            AttendanceRecord.roll_number == roll_number,
            AttendanceSession.is_cancelled == False,  # noqa: E712
        )
        .all()
    )
    total = len(rows)
    attended = sum(1 for rec, _s in rows if rec.status in ("present", "late", "excused"))
    pct = round((attended / total) * 100, 1) if total > 0 else 100.0
    return {"roll_number": roll_number, "conducted_sessions": total, "attended_sessions": attended, "attendance_percentage": pct}


# ---------------------------------------------------------------------------
# 5. Classroom & Resource Booking (Double-Booking Prevention)
# ---------------------------------------------------------------------------
class BookingCreateRequest(BaseModel):
    room_code: str
    booking_date: str
    start_time: str
    end_time: str
    purpose: str = ""


@router.post("/bookings", status_code=status.HTTP_201_CREATED)
def request_resource_booking(
    payload: BookingCreateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    # Check against existing approved bookings for overlap
    existing = (
        db.query(ResourceBooking)
        .filter(
            ResourceBooking.university_id == user.university_id,
            ResourceBooking.room_code == payload.room_code,
            ResourceBooking.booking_date == payload.booking_date,
            ResourceBooking.status == "approved",
        )
        .all()
    )
    for b in existing:
        if intervals_overlap(payload.start_time, payload.end_time, b.start_time, b.end_time):
            raise HTTPException(
                status_code=409,
                detail=f"Room {payload.room_code} is already booked on {payload.booking_date} ({b.start_time}-{b.end_time}).",
            )
    booking = ResourceBooking(
        university_id=user.university_id,
        requested_by_user_id=user.id,
        status="pending",
        **payload.model_dump(),
    )
    db.add(booking)
    db.commit()
    db.refresh(booking)
    return {"id": booking.id, "room_code": booking.room_code, "status": booking.status}


@router.patch("/bookings/{booking_id}/decision")
def decide_booking(
    booking_id: int,
    decision: str,
    user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    b = db.query(ResourceBooking).filter(ResourceBooking.id == booking_id, ResourceBooking.university_id == user.university_id).first()
    if not b:
        raise HTTPException(status_code=404, detail="Booking not found.")
    if decision not in ("approved", "rejected"):
        raise HTTPException(status_code=400, detail="Decision must be 'approved' or 'rejected'.")
    if decision == "approved":
        others = (
            db.query(ResourceBooking)
            .filter(
                ResourceBooking.university_id == user.university_id,
                ResourceBooking.room_code == b.room_code,
                ResourceBooking.booking_date == b.booking_date,
                ResourceBooking.status == "approved",
                ResourceBooking.id != b.id,
            )
            .all()
        )
        for o in others:
            if intervals_overlap(b.start_time, b.end_time, o.start_time, o.end_time):
                raise HTTPException(status_code=409, detail="Cannot approve: conflicts with an already approved booking.")
    b.status = decision
    b.approved_by_user_id = user.id
    db.commit()
    return {"id": b.id, "status": b.status}


@router.get("/bookings")
def list_bookings(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    items = db.query(ResourceBooking).filter(ResourceBooking.university_id == user.university_id).order_by(ResourceBooking.created_at.desc()).all()
    return {"items": [{"id": b.id, "room_code": b.room_code, "booking_date": b.booking_date, "start_time": b.start_time, "end_time": b.end_time, "purpose": b.purpose, "status": b.status} for b in items]}


# ---------------------------------------------------------------------------
# 6. Announcements, ICS Calendar Export, Subscriptions & Support Tickets
# ---------------------------------------------------------------------------
class AnnouncementCreate(BaseModel):
    title: str
    body: str
    audience: str = "all"
    target_code: Optional[str] = None


@router.post("/announcements", status_code=status.HTTP_201_CREATED)
def create_announcement(
    payload: AnnouncementCreate,
    user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    a = AnnouncementRecord(university_id=user.university_id, created_by_user_id=user.id, **payload.model_dump())
    db.add(a)
    db.commit()
    db.refresh(a)
    return {"id": a.id, "title": a.title, "audience": a.audience}


@router.get("/announcements")
def list_announcements(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    items = db.query(AnnouncementRecord).filter(AnnouncementRecord.university_id == user.university_id).order_by(AnnouncementRecord.created_at.desc()).all()
    return {"items": [{"id": a.id, "title": a.title, "body": a.body, "audience": a.audience, "created_at": a.created_at.isoformat() if a.created_at else None} for a in items]}


@router.get("/calendar/export.ics")
def export_ics_calendar(
    timetable_id: Optional[int] = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(TimetableRecord).filter(TimetableRecord.university_id == user.university_id)
    if timetable_id:
        q = q.filter(TimetableRecord.id == timetable_id)
    tt = q.order_by(TimetableRecord.created_at.desc()).first()
    assignments = [
        {
            "course_code": a.course_code,
            "course_name": a.course_name,
            "faculty_code": a.faculty_code,
            "room_code": a.room_code,
            "cohort_code": a.cohort_code,
            "day": a.day,
            "start_time": a.start_time,
            "end_time": a.end_time,
        }
        for a in (tt.assignments if tt else [])
    ]
    ics = build_ics_calendar(tt.name if tt else "UniOptima Timetable", assignments)
    return Response(content=ics, media_type="text/calendar", headers={"Content-Disposition": "attachment; filename=unioptima_timetable.ics"})


@router.get("/subscription")
def get_subscription(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    plan_code = _get_university_plan(db, user.university_id)
    plan = PLAN_ENTITLEMENTS.get(plan_code, PLAN_ENTITLEMENTS["enterprise"])
    return {
        "university_id": user.university_id,
        "plan_code": plan_code,
        "plan_name": plan["name"],
        "max_courses": plan["max_courses"],
        "max_users": plan["max_users"],
        "features": sorted(plan["features"]),
    }


class TicketCreate(BaseModel):
    subject: str
    description: str
    category: str = "general"
    priority: str = "normal"


@router.post("/support/tickets", status_code=status.HTTP_201_CREATED)
def create_support_ticket(
    payload: TicketCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    t = SupportTicket(university_id=user.university_id, created_by_user_id=user.id, **payload.model_dump())
    db.add(t)
    db.commit()
    db.refresh(t)
    return {"id": t.id, "subject": t.subject, "status": t.status}


@router.get("/support/tickets")
def list_support_tickets(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    items = db.query(SupportTicket).filter(SupportTicket.university_id == user.university_id).order_by(SupportTicket.created_at.desc()).all()
    return {"items": [{"id": t.id, "subject": t.subject, "category": t.category, "priority": t.priority, "status": t.status} for t in items]}
