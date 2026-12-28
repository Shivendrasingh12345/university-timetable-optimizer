"""Phase 3 Smart Scheduling & Dynamic Timetable Management REST APIs (/api/v1/scheduling)."""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.app.database.session import get_db
from backend.app.models.db_models import (
    AcademicCalendarEvent,
    ClassroomRecord,
    FacultyLeaveRequest,
    FacultyRecord,
    NotificationRecord,
    ReschedulingProposal,
    ReschedulingRequest,
    ResourceUnavailability,
    SchedulingTemplate,
    SubstituteFacultyAssignment,
    TimetableAssignmentRecord,
    TimetableChange,
    TimetableLock,
    TimetableRecord,
    TimetableVersionRecord,
    User,
)
from backend.app.security.auth import (
    get_current_user,
    get_user_role_name,
    record_audit_log,
    require_roles,
)
from backend.app.services.smart_scheduling_engine import (
    build_structured_conflict_report,
    generate_rescheduling_proposals,
    generate_smart_recommendations,
    recommend_substitute_faculty,
    run_incremental_optimization,
)
from backend.app.validators.advanced_constraints import evaluate_advanced_constraints

router = APIRouter(prefix="/api/v1/scheduling", tags=["Phase 3 Smart Scheduling"])


def _assignments_to_dicts(tt: TimetableRecord) -> List[Dict[str, Any]]:
    return [
        {
            "id": a.id,
            "assignment_code": a.assignment_code,
            "course_code": a.course_code,
            "course_name": a.course_name,
            "faculty_code": a.faculty_code,
            "room_code": a.room_code,
            "cohort_code": a.cohort_code,
            "day": a.day,
            "start_time": a.start_time,
            "end_time": a.end_time,
            "timeslot_code": a.timeslot_code,
            "is_locked": a.is_locked,
        }
        for a in tt.assignments
    ]


def _send_notification(
    db: Session,
    university_id: int,
    user_id: int,
    category: str,
    title: str,
    message: str,
    idempotency_key: Optional[str] = None,
) -> None:
    if idempotency_key:
        exists = (
            db.query(NotificationRecord)
            .filter(NotificationRecord.user_id == user_id, NotificationRecord.idempotency_key == idempotency_key)
            .first()
        )
        if exists:
            return
    db.add(
        NotificationRecord(
            university_id=university_id,
            user_id=user_id,
            category=category,
            title=title,
            message=message,
            idempotency_key=idempotency_key,
        )
    )


# ---------------------------------------------------------------------------
# 1. Interactive Timetable Editor (Move/Edit + Optimistic Lock + Undo/Redo)
# ---------------------------------------------------------------------------
class AssignmentEditRequest(BaseModel):
    day: Optional[str] = None
    start_time: Optional[str] = None
    end_time: Optional[str] = None
    room_code: Optional[str] = None
    faculty_code: Optional[str] = None
    expected_version: Optional[int] = None


@router.patch("/timetables/{timetable_id}/assignments/{assignment_id}")
def edit_timetable_assignment(
    timetable_id: int,
    assignment_id: int,
    payload: AssignmentEditRequest,
    user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    tt = db.query(TimetableRecord).filter(TimetableRecord.id == timetable_id, TimetableRecord.university_id == user.university_id).first()
    if not tt:
        raise HTTPException(status_code=404, detail="Timetable not found.")
    if tt.status == "published":
        raise HTTPException(status_code=409, detail="Published timetables cannot be edited directly. Create a draft revision.")
    if payload.expected_version is not None and payload.expected_version != tt.current_version:
        raise HTTPException(
            status_code=409,
            detail=f"Concurrent modification detected (expected v{payload.expected_version}, actual v{tt.current_version}).",
        )

    target = next((a for a in tt.assignments if a.id == assignment_id), None)
    if not target:
        raise HTTPException(status_code=404, detail="Assignment not found.")
    if target.is_locked:
        raise HTTPException(status_code=409, detail="Assignment is locked and cannot be modified.")

    # Check TimetableLock table as well
    active_lock = (
        db.query(TimetableLock)
        .filter(
            TimetableLock.timetable_id == tt.id,
            TimetableLock.lock_type == "assignment",
            TimetableLock.target_id == str(assignment_id),
        )
        .first()
    )
    if active_lock:
        raise HTTPException(status_code=409, detail=f"Assignment is locked: {active_lock.reason or 'Mandatory lock'}.")

    before = {
        "day": target.day,
        "start_time": target.start_time,
        "end_time": target.end_time,
        "room_code": target.room_code,
        "faculty_code": target.faculty_code,
    }
    after = {
        "day": payload.day or target.day,
        "start_time": payload.start_time or target.start_time,
        "end_time": payload.end_time or target.end_time,
        "room_code": payload.room_code or target.room_code,
        "faculty_code": payload.faculty_code or target.faculty_code,
    }

    # Validate proposed edit against all other assignments
    simulated = _assignments_to_dicts(tt)
    for item in simulated:
        if item["id"] == assignment_id:
            item.update(after)
    validation = evaluate_advanced_constraints(simulated)
    if not validation["is_feasible"]:
        raise HTTPException(
            status_code=409,
            detail={"message": "Edit rejected due to hard constraint violations.", "violations": validation["hard_violations"]},
        )

    target.day = after["day"]
    target.start_time = after["start_time"]
    target.end_time = after["end_time"]
    target.room_code = after["room_code"]
    target.faculty_code = after["faculty_code"]

    db.add(
        TimetableChange(
            university_id=user.university_id,
            timetable_id=tt.id,
            assignment_id=target.id,
            action="move",
            before_json=before,
            after_json=after,
            is_undone=False,
            changed_by_user_id=user.id,
        )
    )
    record_audit_log(db, "timetable.assignment_edit", "timetable_assignment", str(target.id), user=user, details={"before": before, "after": after})
    db.commit()
    return {"message": "Assignment updated.", "assignment_id": target.id, "after": after, "validation": validation}


@router.post("/timetables/{timetable_id}/undo")
def undo_timetable_change(
    timetable_id: int,
    user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    tt = db.query(TimetableRecord).filter(TimetableRecord.id == timetable_id, TimetableRecord.university_id == user.university_id).first()
    if not tt or tt.status == "published":
        raise HTTPException(status_code=400, detail="Undo is only allowed on non-published timetables.")

    last_change = (
        db.query(TimetableChange)
        .filter(TimetableChange.timetable_id == tt.id, TimetableChange.is_undone == False)  # noqa: E712
        .order_by(TimetableChange.id.desc())
        .first()
    )
    if not last_change or not last_change.before_json:
        raise HTTPException(status_code=404, detail="Nothing to undo.")

    target = next((a for a in tt.assignments if a.id == last_change.assignment_id), None)
    if not target:
        raise HTTPException(status_code=404, detail="Target assignment no longer exists.")

    for k, v in last_change.before_json.items():
        setattr(target, k, v)
    last_change.is_undone = True
    db.commit()
    return {"message": "Undid last change.", "change_id": last_change.id, "restored": last_change.before_json}


@router.post("/timetables/{timetable_id}/redo")
def redo_timetable_change(
    timetable_id: int,
    user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    tt = db.query(TimetableRecord).filter(TimetableRecord.id == timetable_id, TimetableRecord.university_id == user.university_id).first()
    if not tt or tt.status == "published":
        raise HTTPException(status_code=400, detail="Redo is only allowed on non-published timetables.")

    last_undone = (
        db.query(TimetableChange)
        .filter(TimetableChange.timetable_id == tt.id, TimetableChange.is_undone == True)  # noqa: E712
        .order_by(TimetableChange.id.asc())
        .first()
    )
    if not last_undone or not last_undone.after_json:
        raise HTTPException(status_code=404, detail="Nothing to redo.")

    target = next((a for a in tt.assignments if a.id == last_undone.assignment_id), None)
    if not target:
        raise HTTPException(status_code=404, detail="Target assignment no longer exists.")

    for k, v in last_undone.after_json.items():
        setattr(target, k, v)
    last_undone.is_undone = False
    db.commit()
    return {"message": "Redid change.", "change_id": last_undone.id, "applied": last_undone.after_json}


# ---------------------------------------------------------------------------
# 2. Timetable Locking Mechanism
# ---------------------------------------------------------------------------
class LockCreateRequest(BaseModel):
    timetable_id: int
    lock_type: str = Field(..., description="assignment | faculty | classroom | slot | cohort | day")
    target_id: str
    locked_fields: List[str] = Field(default_factory=lambda: ["day", "start_time", "end_time", "room_code", "faculty_code"])
    reason: str = ""


@router.post("/locks", status_code=status.HTTP_201_CREATED)
def create_lock(
    payload: LockCreateRequest,
    user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    tt = db.query(TimetableRecord).filter(TimetableRecord.id == payload.timetable_id, TimetableRecord.university_id == user.university_id).first()
    if not tt:
        raise HTTPException(status_code=404, detail="Timetable not found.")
    lock = TimetableLock(
        university_id=user.university_id,
        timetable_id=tt.id,
        lock_type=payload.lock_type,
        target_id=payload.target_id,
        locked_fields_json=payload.locked_fields,
        reason=payload.reason,
        locked_by_user_id=user.id,
    )
    db.add(lock)
    if payload.lock_type == "assignment":
        for a in tt.assignments:
            if str(a.id) == payload.target_id:
                a.is_locked = True
    record_audit_log(db, "timetable.lock_create", "timetable_lock", payload.target_id, user=user, details=payload.model_dump())
    db.commit()
    db.refresh(lock)
    return {"id": lock.id, "lock_type": lock.lock_type, "target_id": lock.target_id, "reason": lock.reason}


@router.get("/locks/{timetable_id}")
def list_locks(
    timetable_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    locks = (
        db.query(TimetableLock)
        .filter(TimetableLock.timetable_id == timetable_id, TimetableLock.university_id == user.university_id)
        .all()
    )
    return {
        "items": [
            {
                "id": l.id,
                "lock_type": l.lock_type,
                "target_id": l.target_id,
                "locked_fields": l.locked_fields_json,
                "reason": l.reason,
                "created_at": l.created_at.isoformat() if l.created_at else None,
            }
            for l in locks
        ]
    }


@router.delete("/locks/{lock_id}")
def delete_lock(
    lock_id: int,
    user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    lock = db.query(TimetableLock).filter(TimetableLock.id == lock_id, TimetableLock.university_id == user.university_id).first()
    if not lock:
        raise HTTPException(status_code=404, detail="Lock not found.")
    if lock.lock_type == "assignment":
        a = db.query(TimetableAssignmentRecord).filter(TimetableAssignmentRecord.id == int(lock.target_id)).first()
        if a:
            a.is_locked = False
    db.delete(lock)
    db.commit()
    return {"message": "Lock removed."}


# ---------------------------------------------------------------------------
# 3. Conflict Resolver & Smart Recommendations
# ---------------------------------------------------------------------------
@router.get("/conflicts/{timetable_id}")
def get_structured_conflicts(
    timetable_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    tt = db.query(TimetableRecord).filter(TimetableRecord.id == timetable_id, TimetableRecord.university_id == user.university_id).first()
    if not tt:
        raise HTTPException(status_code=404, detail="Timetable not found.")
    holidays = {
        e.day_of_week
        for e in db.query(AcademicCalendarEvent)
        .filter(AcademicCalendarEvent.university_id == user.university_id, AcademicCalendarEvent.blocks_classes == True)  # noqa: E712
        .all()
    }
    unavail = [
        {"room_code": u.room_code, "day_of_week": u.day_of_week, "start_time": u.start_time, "end_time": u.end_time, "status": u.status}
        for u in db.query(ResourceUnavailability).filter(ResourceUnavailability.university_id == user.university_id).all()
    ]
    rooms = [r.room_code for r in db.query(ClassroomRecord).filter(ClassroomRecord.university_id == user.university_id).all()]
    return build_structured_conflict_report(_assignments_to_dicts(tt), holidays=holidays, unavailable_rooms=unavail, available_rooms=rooms)


@router.get("/recommendations/{timetable_id}")
def get_smart_recommendations(
    timetable_id: int,
    user: User = Depends(require_roles("admin", "faculty")),
    db: Session = Depends(get_db),
):
    tt = db.query(TimetableRecord).filter(TimetableRecord.id == timetable_id, TimetableRecord.university_id == user.university_id).first()
    if not tt:
        raise HTTPException(status_code=404, detail="Timetable not found.")
    limits = {f.faculty_code: f.max_hours_per_week for f in db.query(FacultyRecord).filter(FacultyRecord.university_id == user.university_id).all()}
    return {"timetable_id": tt.id, "recommendations": generate_smart_recommendations(_assignments_to_dicts(tt), faculty_limits=limits)}


# ---------------------------------------------------------------------------
# 4. Faculty Leave Management & Substitute Recommendations
# ---------------------------------------------------------------------------
class LeaveCreateRequest(BaseModel):
    faculty_code: Optional[str] = None
    leave_date: str
    day_of_week: str
    is_full_day: bool = True
    start_time: Optional[str] = None
    end_time: Optional[str] = None
    reason: str = ""


class LeaveDecisionRequest(BaseModel):
    decision: str = Field(..., description="approved | rejected")
    review_note: str = ""
    timetable_id: Optional[int] = None


@router.post("/leaves", status_code=status.HTTP_201_CREATED)
def submit_leave_request(
    payload: LeaveCreateRequest,
    user: User = Depends(require_roles("admin", "faculty")),
    db: Session = Depends(get_db),
):
    role_name = get_user_role_name(user, db)
    fac_code = payload.faculty_code if role_name == "admin" and payload.faculty_code else (user.faculty_code or payload.faculty_code or "")
    if not fac_code:
        raise HTTPException(status_code=400, detail="faculty_code is required.")
    if role_name == "faculty" and user.faculty_code and fac_code != user.faculty_code:
        raise HTTPException(status_code=403, detail="Faculty can only submit leave requests for themselves.")

    leave = FacultyLeaveRequest(
        university_id=user.university_id,
        faculty_code=fac_code,
        requested_by_user_id=user.id,
        leave_date=payload.leave_date,
        day_of_week=payload.day_of_week,
        is_full_day=payload.is_full_day,
        start_time=payload.start_time,
        end_time=payload.end_time,
        reason=payload.reason,
        status="pending",
        resolution_status="unresolved",
    )
    db.add(leave)
    db.flush()
    record_audit_log(db, "leave.submit", "faculty_leave", str(leave.id), user=user, details={"faculty_code": fac_code, "date": payload.leave_date})
    db.commit()
    db.refresh(leave)
    return {"id": leave.id, "faculty_code": leave.faculty_code, "status": leave.status, "resolution_status": leave.resolution_status}


@router.get("/leaves")
def list_leave_requests(
    user: User = Depends(require_roles("admin", "faculty")),
    db: Session = Depends(get_db),
):
    role_name = get_user_role_name(user, db)
    q = db.query(FacultyLeaveRequest).filter(FacultyLeaveRequest.university_id == user.university_id)
    if role_name == "faculty":
        q = q.filter(FacultyLeaveRequest.faculty_code == user.faculty_code)
    items = q.order_by(FacultyLeaveRequest.created_at.desc()).all()
    return {
        "items": [
            {
                "id": l.id,
                "faculty_code": l.faculty_code,
                "leave_date": l.leave_date,
                "day_of_week": l.day_of_week,
                "is_full_day": l.is_full_day,
                "start_time": l.start_time,
                "end_time": l.end_time,
                "reason": l.reason,
                "status": l.status,
                "resolution_status": l.resolution_status,
                "review_note": l.review_note,
            }
            for l in items
        ]
    }


@router.patch("/leaves/{leave_id}/decision")
def decide_leave_request(
    leave_id: int,
    payload: LeaveDecisionRequest,
    user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    leave = db.query(FacultyLeaveRequest).filter(FacultyLeaveRequest.id == leave_id, FacultyLeaveRequest.university_id == user.university_id).first()
    if not leave:
        raise HTTPException(status_code=404, detail="Leave request not found.")
    decision = payload.decision.strip().lower()
    if decision not in ("approved", "rejected"):
        raise HTTPException(status_code=400, detail="Decision must be 'approved' or 'rejected'.")

    leave.status = decision
    leave.reviewed_by_user_id = user.id
    leave.review_note = payload.review_note

    if leave.requested_by_user_id:
        _send_notification(
            db,
            user.university_id,
            leave.requested_by_user_id,
            "leave_decision",
            f"Leave Request {decision.title()}",
            f"Your leave request for {leave.leave_date} was {decision}.",
            idempotency_key=f"leave-{leave.id}-{decision}",
        )

    proposal_summary = None
    if decision == "approved" and payload.timetable_id:
        tt = db.query(TimetableRecord).filter(TimetableRecord.id == payload.timetable_id, TimetableRecord.university_id == user.university_id).first()
        if tt:
            fac_list = [
                {"faculty_code": f.faculty_code, "name": f.name, "department_name": f.department_name, "max_hours_per_week": f.max_hours_per_week}
                for f in db.query(FacultyRecord).filter(FacultyRecord.university_id == user.university_id).all()
            ]
            rooms = [r.room_code for r in db.query(ClassroomRecord).filter(ClassroomRecord.university_id == user.university_id).all()]
            analysis = generate_rescheduling_proposals(
                "faculty_leave",
                leave.faculty_code,
                leave.day_of_week,
                leave.start_time,
                leave.end_time,
                _assignments_to_dicts(tt),
                rooms,
                fac_list,
            )
            if analysis["proposals"]:
                leave.resolution_status = "proposed"
                proposal_summary = analysis["proposals"][0]

    record_audit_log(db, f"leave.{decision}", "faculty_leave", str(leave.id), user=user)
    db.commit()
    return {"id": leave.id, "status": leave.status, "resolution_status": leave.resolution_status, "proposal": proposal_summary}


@router.get("/substitutes/recommend")
def get_substitute_recommendations(
    timetable_id: int = Query(...),
    assignment_id: int = Query(...),
    user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    tt = db.query(TimetableRecord).filter(TimetableRecord.id == timetable_id, TimetableRecord.university_id == user.university_id).first()
    if not tt:
        raise HTTPException(status_code=404, detail="Timetable not found.")
    assignments = _assignments_to_dicts(tt)
    target = next((a for a in assignments if a["id"] == assignment_id), None)
    if not target:
        raise HTTPException(status_code=404, detail="Assignment not found.")
    fac_list = [
        {"faculty_code": f.faculty_code, "name": f.name, "department_name": f.department_name, "max_hours_per_week": f.max_hours_per_week}
        for f in db.query(FacultyRecord).filter(FacultyRecord.university_id == user.university_id).all()
    ]
    orig_fac = next((f for f in fac_list if f["faculty_code"] == target["faculty_code"]), None)
    recs = recommend_substitute_faculty(target, assignments, fac_list, target_department=orig_fac["department_name"] if orig_fac else None)
    return {"assignment_id": assignment_id, "recommendations": recs}


# ---------------------------------------------------------------------------
# 5. Classroom/Lab Unavailability & Automatic Rescheduling
# ---------------------------------------------------------------------------
class UnavailabilityRequest(BaseModel):
    room_code: str
    status: str = "under_maintenance"
    day_of_week: str
    date_str: Optional[str] = None
    start_time: str = "09:00"
    end_time: str = "17:00"
    reason: str = ""


@router.post("/resources/unavailability", status_code=status.HTTP_201_CREATED)
def mark_room_unavailable(
    payload: UnavailabilityRequest,
    user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    rec = ResourceUnavailability(
        university_id=user.university_id,
        room_code=payload.room_code,
        status=payload.status,
        day_of_week=payload.day_of_week,
        date_str=payload.date_str,
        start_time=payload.start_time,
        end_time=payload.end_time,
        reason=payload.reason,
        created_by_user_id=user.id,
    )
    db.add(rec)
    db.flush()
    record_audit_log(db, "resource.unavailability", "classroom", payload.room_code, user=user, details=payload.model_dump())
    db.commit()
    db.refresh(rec)
    return {"id": rec.id, "room_code": rec.room_code, "status": rec.status, "day_of_week": rec.day_of_week}


@router.get("/resources/availability")
def get_room_availability(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rooms = db.query(ClassroomRecord).filter(ClassroomRecord.university_id == user.university_id).all()
    unavail = db.query(ResourceUnavailability).filter(ResourceUnavailability.university_id == user.university_id).all()
    unavail_map: Dict[str, List[Dict[str, Any]]] = {}
    for u in unavail:
        unavail_map.setdefault(u.room_code, []).append({
            "id": u.id,
            "status": u.status,
            "day_of_week": u.day_of_week,
            "start_time": u.start_time,
            "end_time": u.end_time,
            "reason": u.reason,
        })
    return {
        "rooms": [
            {
                "room_code": r.room_code,
                "room_name": r.room_name,
                "capacity": r.capacity,
                "is_lab": r.is_lab,
                "building": r.building,
                "status": unavail_map[r.room_code][0]["status"] if r.room_code in unavail_map else "available",
                "unavailability_windows": unavail_map.get(r.room_code, []),
            }
            for r in rooms
        ]
    }


class RescheduleAnalyzeRequest(BaseModel):
    timetable_id: int
    disruption_type: str = Field(..., description="faculty_leave | room_unavailable | holiday | event")
    target_ref: str
    day_of_week: str
    start_time: Optional[str] = None
    end_time: Optional[str] = None
    reason: str = ""


@router.post("/reschedule/analyze", status_code=status.HTTP_201_CREATED)
def analyze_and_propose_rescheduling(
    payload: RescheduleAnalyzeRequest,
    user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    tt = db.query(TimetableRecord).filter(TimetableRecord.id == payload.timetable_id, TimetableRecord.university_id == user.university_id).first()
    if not tt:
        raise HTTPException(status_code=404, detail="Timetable not found.")

    fac_list = [
        {"faculty_code": f.faculty_code, "name": f.name, "department_name": f.department_name, "max_hours_per_week": f.max_hours_per_week}
        for f in db.query(FacultyRecord).filter(FacultyRecord.university_id == user.university_id).all()
    ]
    rooms = [r.room_code for r in db.query(ClassroomRecord).filter(ClassroomRecord.university_id == user.university_id).all()]
    analysis = generate_rescheduling_proposals(
        payload.disruption_type,
        payload.target_ref,
        payload.day_of_week,
        payload.start_time,
        payload.end_time,
        _assignments_to_dicts(tt),
        rooms,
        fac_list,
    )

    req_rec = ReschedulingRequest(
        university_id=user.university_id,
        timetable_id=tt.id,
        disruption_type=payload.disruption_type,
        target_ref=payload.target_ref,
        day_of_week=payload.day_of_week,
        start_time=payload.start_time,
        end_time=payload.end_time,
        reason=payload.reason,
        status="proposed" if analysis["proposals"] else "analyzed",
        requested_by_user_id=user.id,
        affected_assignments_json=analysis["affected_assignments"],
    )
    db.add(req_rec)
    db.flush()

    saved_proposals = []
    for p in analysis["proposals"]:
        prop = ReschedulingProposal(
            university_id=user.university_id,
            request_id=req_rec.id,
            timetable_id=tt.id,
            rank=p["rank"],
            disruption_score=p["disruption_score"],
            hard_violations=p["hard_violations"],
            summary=p["summary"],
            proposed_changes_json=p["proposed_changes"],
            unresolved_json=p["unresolved"],
            status="proposed",
        )
        db.add(prop)
        db.flush()
        saved_proposals.append({
            "proposal_id": prop.id,
            "rank": prop.rank,
            "disruption_score": prop.disruption_score,
            "hard_violations": prop.hard_violations,
            "summary": prop.summary,
            "proposed_changes": prop.proposed_changes_json,
            "unresolved": prop.unresolved_json,
        })

    db.commit()
    return {
        "request_id": req_rec.id,
        "status": req_rec.status,
        "affected_count": analysis["affected_count"],
        "proposals": saved_proposals,
    }


@router.post("/reschedule/proposals/{proposal_id}/approve")
def approve_and_apply_proposal(
    proposal_id: int,
    user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    prop = db.query(ReschedulingProposal).filter(ReschedulingProposal.id == proposal_id, ReschedulingProposal.university_id == user.university_id).first()
    if not prop:
        raise HTTPException(status_code=404, detail="Proposal not found.")
    if prop.status == "applied":
        return {"message": "Proposal already applied.", "proposal_id": prop.id}

    tt = db.query(TimetableRecord).filter(TimetableRecord.id == prop.timetable_id, TimetableRecord.university_id == user.university_id).first()
    if not tt:
        raise HTTPException(status_code=404, detail="Timetable not found.")

    # Revalidate all proposed changes atomically before applying
    assign_map = {a.id: a for a in tt.assignments}
    simulated = _assignments_to_dicts(tt)
    for ch in prop.proposed_changes_json or []:
        aid = ch.get("assignment_id")
        after = ch.get("after") or {}
        for item in simulated:
            if item["id"] == aid:
                item.update(after)

    recheck = evaluate_advanced_constraints(simulated)
    if not recheck["is_feasible"]:
        raise HTTPException(
            status_code=409,
            detail={"message": "Proposal failed revalidation before commit.", "violations": recheck["hard_violations"]},
        )

    for ch in prop.proposed_changes_json or []:
        a = assign_map.get(ch.get("assignment_id"))
        after = ch.get("after") or {}
        if a:
            a.day = after.get("day", a.day)
            a.start_time = after.get("start_time", a.start_time)
            a.end_time = after.get("end_time", a.end_time)
            a.room_code = after.get("room_code", a.room_code)
            a.faculty_code = after.get("faculty_code", a.faculty_code)

    next_ver = tt.current_version + 1
    tt.current_version = next_ver
    db.add(
        TimetableVersionRecord(
            timetable_id=tt.id,
            version_number=next_ver,
            status=tt.status,
            note=f"Applied rescheduling proposal #{prop.id}",
            assignments_snapshot_json=_assignments_to_dicts(tt),
            fitness_score=tt.fitness_score,
            hard_violations_count=0,
            created_by_user_id=user.id,
        )
    )
    prop.status = "applied"
    req_rec = db.query(ReschedulingRequest).filter(ReschedulingRequest.id == prop.request_id).first()
    if req_rec:
        req_rec.status = "applied"
        req_rec.approved_by_user_id = user.id

    _send_notification(
        db,
        user.university_id,
        user.id,
        "reschedule_applied",
        "Rescheduling Proposal Applied",
        f"Proposal #{prop.id} applied to '{tt.name}' as v{next_ver}.",
        idempotency_key=f"proposal-applied-{prop.id}",
    )
    record_audit_log(db, "reschedule.proposal_applied", "rescheduling_proposal", str(prop.id), user=user, details={"new_version": next_ver})
    db.commit()
    return {"message": f"Proposal #{prop.id} validated and applied as v{next_ver}.", "current_version": next_ver}


# ---------------------------------------------------------------------------
# 6. Incremental Optimization, Academic Calendar, Templates & Notifications
# ---------------------------------------------------------------------------
class IncrementalOptRequest(BaseModel):
    timetable_id: int
    target_day: Optional[str] = None
    target_cohort: Optional[str] = None
    target_faculty: Optional[str] = None


@router.post("/optimize/incremental")
def incremental_optimize(
    payload: IncrementalOptRequest,
    user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    tt = db.query(TimetableRecord).filter(TimetableRecord.id == payload.timetable_id, TimetableRecord.university_id == user.university_id).first()
    if not tt:
        raise HTTPException(status_code=404, detail="Timetable not found.")
    locked_ids = {
        int(l.target_id)
        for l in db.query(TimetableLock)
        .filter(TimetableLock.timetable_id == tt.id, TimetableLock.lock_type == "assignment")
        .all()
        if l.target_id.isdigit()
    }
    return run_incremental_optimization(
        _assignments_to_dicts(tt),
        target_day=payload.target_day,
        target_cohort=payload.target_cohort,
        target_faculty=payload.target_faculty,
        locked_assignment_ids=locked_ids,
    )


class CalendarEventCreate(BaseModel):
    title: str
    event_type: str = "holiday"
    event_date: str
    day_of_week: str
    blocks_classes: bool = True
    is_recurring: bool = False
    department_code: Optional[str] = None


@router.post("/calendar/events", status_code=status.HTTP_201_CREATED)
def create_calendar_event(
    payload: CalendarEventCreate,
    user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    ev = AcademicCalendarEvent(university_id=user.university_id, created_by_user_id=user.id, **payload.model_dump())
    db.add(ev)
    db.commit()
    db.refresh(ev)
    return {"id": ev.id, "title": ev.title, "event_type": ev.event_type, "event_date": ev.event_date, "day_of_week": ev.day_of_week}


@router.get("/calendar/events")
def list_calendar_events(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    events = db.query(AcademicCalendarEvent).filter(AcademicCalendarEvent.university_id == user.university_id).order_by(AcademicCalendarEvent.event_date).all()
    return {
        "items": [
            {
                "id": e.id,
                "title": e.title,
                "event_type": e.event_type,
                "event_date": e.event_date,
                "day_of_week": e.day_of_week,
                "blocks_classes": e.blocks_classes,
                "is_recurring": e.is_recurring,
            }
            for e in events
        ]
    }


class TemplateCreateRequest(BaseModel):
    name: str
    template_type: str = "standard_weekly"
    working_days: List[str] = Field(default_factory=lambda: ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"])
    session_duration_minutes: int = 60
    lunch_start: str = "13:00"
    lunch_end: str = "14:00"


@router.post("/templates", status_code=status.HTTP_201_CREATED)
def create_template(
    payload: TemplateCreateRequest,
    user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    tpl = SchedulingTemplate(
        university_id=user.university_id,
        name=payload.name,
        template_type=payload.template_type,
        working_days_json=payload.working_days,
        session_duration_minutes=payload.session_duration_minutes,
        lunch_start=payload.lunch_start,
        lunch_end=payload.lunch_end,
        created_by_user_id=user.id,
    )
    db.add(tpl)
    db.commit()
    db.refresh(tpl)
    return {"id": tpl.id, "name": tpl.name, "template_type": tpl.template_type}


@router.get("/templates")
def list_templates(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    items = db.query(SchedulingTemplate).filter(SchedulingTemplate.university_id == user.university_id).all()
    return {
        "items": [
            {
                "id": t.id,
                "name": t.name,
                "template_type": t.template_type,
                "working_days": t.working_days_json,
                "session_duration_minutes": t.session_duration_minutes,
                "lunch_start": t.lunch_start,
                "lunch_end": t.lunch_end,
            }
            for t in items
        ]
    }


@router.get("/notifications")
def list_notifications(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    items = (
        db.query(NotificationRecord)
        .filter(NotificationRecord.user_id == user.id)
        .order_by(NotificationRecord.created_at.desc())
        .limit(50)
        .all()
    )
    return {
        "unread_count": sum(1 for n in items if not n.is_read),
        "items": [
            {
                "id": n.id,
                "category": n.category,
                "title": n.title,
                "message": n.message,
                "is_read": n.is_read,
                "created_at": n.created_at.isoformat() if n.created_at else None,
            }
            for n in items
        ],
    }


@router.patch("/notifications/{notification_id}/read")
def mark_notification_read(
    notification_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    n = db.query(NotificationRecord).filter(NotificationRecord.id == notification_id, NotificationRecord.user_id == user.id).first()
    if not n:
        raise HTTPException(status_code=404, detail="Notification not found.")
    n.is_read = True
    db.commit()
    return {"id": n.id, "is_read": True}
