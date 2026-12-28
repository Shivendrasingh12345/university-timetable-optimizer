"""Versioned production API routes (/api/v1): persistence, lifecycle, versioning, jobs, academic CRUD, imports, audit logs."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.app.database.db_importer import commit_validated_rows, validate_and_preview_upload
from backend.app.database.session import SessionLocal, get_db
from backend.app.models.db_models import (
    AcademicSemester,
    AuditLog,
    Classroom,
    Cohort,
    Course,
    Faculty,
    FacultyAvailability,
    OptimizationJob,
    TimeSlot,
    Timetable,
    TimetableAssignment,
    TimetableVersion,
    User,
)
from backend.app.security.auth import (
    get_current_user,
    get_user_role_name,
    record_audit_log,
    require_roles,
)

router = APIRouter(prefix="/api/v1", tags=["Production API v1"])

_JOB_EXECUTOR = ThreadPoolExecutor(max_workers=2, thread_name_prefix="unioptima-opt")

# Valid lifecycle transitions: Draft -> Under Review -> Approved -> Published -> Archived
LIFECYCLE_TRANSITIONS = {
    "draft": {"under_review", "archived"},
    "under_review": {"draft", "approved", "archived"},
    "approved": {"published", "under_review", "archived"},
    "published": {"archived"},
    "archived": {"draft"},
}


# ---------------------------------------------------------------------------
# Pydantic Schemas
# ---------------------------------------------------------------------------
class CourseCreate(BaseModel):
    code: str = Field(..., min_length=1, max_length=64)
    name: str = Field(..., min_length=1, max_length=255)
    credits: int = Field(default=3, ge=1, le=10)
    weekly_sessions: int = Field(default=3, ge=1, le=15)
    session_duration_minutes: int = Field(default=60, ge=30, le=240)
    room_type: str = Field(default="lecture")
    requires_consecutive_slots: bool = Field(default=False)


class FacultyCreate(BaseModel):
    code: str = Field(..., min_length=1, max_length=64)
    name: str = Field(..., min_length=1, max_length=255)
    email: Optional[str] = None
    max_hours_per_week: float = Field(default=18.0, gt=0, le=60)
    max_consecutive_classes: int = Field(default=3, ge=1, le=8)


class ClassroomCreate(BaseModel):
    code: str = Field(..., min_length=1, max_length=64)
    name: str = Field(..., min_length=1, max_length=255)
    room_type: str = Field(default="lecture")
    capacity: int = Field(..., gt=0, le=2000)
    building: str = Field(default="Main Block")


class CohortCreate(BaseModel):
    code: str = Field(..., min_length=1, max_length=64)
    name: str = Field(..., min_length=1, max_length=255)
    student_count: int = Field(..., gt=0, le=2000)


class AvailabilityEntry(BaseModel):
    day: str
    start_time: str
    end_time: str
    is_available: bool = True


class TimetableSaveRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=255)
    algorithm: str = Field(default="greedy")
    fitness_score: float = Field(default=0.0)
    hard_violations: int = Field(default=0)
    soft_penalties: float = Field(default=0.0)
    optimization_params: Dict[str, Any] = Field(default_factory=dict)
    assignments: List[Dict[str, Any]] = Field(default_factory=list)
    change_summary: str = Field(default="Initial saved timetable")


class StatusTransitionRequest(BaseModel):
    status: str = Field(..., description="One of: draft, under_review, approved, published, archived")


class VersionCreateRequest(BaseModel):
    change_summary: str = Field(default="Manual snapshot")
    assignments: Optional[List[Dict[str, Any]]] = None
    fitness_score: Optional[float] = None
    hard_violations: Optional[int] = None


class OptimizationJobRequest(BaseModel):
    algorithm: str = Field(default="ga", description="'greedy' or 'ga'")
    dataset_name: Optional[str] = None
    timetable_name: str = Field(default="Optimized Timetable")
    population_size: int = Field(default=30, ge=10, le=200)
    generations: int = Field(default=40, ge=5, le=500)
    mutation_rate: float = Field(default=0.15, ge=0.0, le=1.0)
    crossover_rate: float = Field(default=0.8, ge=0.0, le=1.0)
    seed: int = Field(default=42)


# ---------------------------------------------------------------------------
# Academic CRUD (Paginated, University-Scoped, Admin-Protected Writes)
# ---------------------------------------------------------------------------
@router.get("/courses")
def list_courses(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=200),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(Course).filter(Course.university_id == user.university_id)
    total = q.count()
    items = q.order_by(Course.course_code).offset((page - 1) * page_size).limit(page_size).all()
    return {
        "page": page,
        "page_size": page_size,
        "total": total,
        "items": [
            {
                "id": c.id,
                "code": c.course_code,
                "name": c.course_name,
                "credits": c.credits,
                "weekly_sessions": c.weekly_sessions,
                "session_duration_minutes": c.session_duration_minutes,
                "requires_lab": c.requires_lab,
                "consecutive_sessions": c.consecutive_sessions,
            }
            for c in items
        ],
    }


@router.post("/courses", status_code=status.HTTP_201_CREATED)
def create_course(
    payload: CourseCreate,
    user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    if db.query(Course).filter(Course.university_id == user.university_id, Course.course_code == payload.code).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Course '{payload.code}' already exists.")
    course = Course(
        university_id=user.university_id,
        course_code=payload.code,
        course_name=payload.name,
        cohort_code="GENERAL",
        faculty_code="TBA",
        credits=payload.credits,
        weekly_sessions=payload.weekly_sessions,
        session_duration_minutes=payload.session_duration_minutes,
        requires_lab=payload.room_type.lower() == "lab",
        consecutive_sessions=2 if payload.requires_consecutive_slots else 1,
    )
    db.add(course)
    db.flush()
    record_audit_log(db, "course.create", "course", str(course.id), user=user, details={"code": course.course_code})
    db.commit()
    db.refresh(course)
    return {"id": course.id, "code": course.course_code, "name": course.course_name}


@router.delete("/courses/{course_id}")
def delete_course(
    course_id: int,
    user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    course = db.query(Course).filter(Course.id == course_id, Course.university_id == user.university_id).first()
    if not course:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Course not found.")
    db.delete(course)
    record_audit_log(db, "course.delete", "course", str(course_id), user=user)
    db.commit()
    return {"message": "Course deleted."}


@router.get("/faculty")
def list_faculty(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=200),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(Faculty).filter(Faculty.university_id == user.university_id)
    total = q.count()
    items = q.order_by(Faculty.code).offset((page - 1) * page_size).limit(page_size).all()
    return {
        "page": page,
        "page_size": page_size,
        "total": total,
        "items": [
            {
                "id": f.id,
                "code": f.code,
                "name": f.name,
                "email": f.email,
                "max_hours_per_week": f.max_hours_per_week,
                "max_consecutive_classes": f.max_consecutive_classes,
            }
            for f in items
        ],
    }


@router.post("/faculty", status_code=status.HTTP_201_CREATED)
def create_faculty(
    payload: FacultyCreate,
    user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    if db.query(Faculty).filter(Faculty.university_id == user.university_id, Faculty.code == payload.code).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Faculty '{payload.code}' already exists.")
    fac = Faculty(university_id=user.university_id, **payload.model_dump())
    db.add(fac)
    db.flush()
    record_audit_log(db, "faculty.create", "faculty", str(fac.id), user=user, details={"code": fac.code})
    db.commit()
    db.refresh(fac)
    return {"id": fac.id, "code": fac.code, "name": fac.name}


@router.get("/classrooms")
def list_classrooms(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=200),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(Classroom).filter(Classroom.university_id == user.university_id)
    total = q.count()
    items = q.order_by(Classroom.code).offset((page - 1) * page_size).limit(page_size).all()
    return {
        "page": page,
        "page_size": page_size,
        "total": total,
        "items": [
            {
                "id": r.id,
                "code": r.code,
                "name": r.name,
                "room_type": r.room_type,
                "capacity": r.capacity,
                "building": r.building,
            }
            for r in items
        ],
    }


@router.post("/classrooms", status_code=status.HTTP_201_CREATED)
def create_classroom(
    payload: ClassroomCreate,
    user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    if db.query(Classroom).filter(Classroom.university_id == user.university_id, Classroom.code == payload.code).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Classroom '{payload.code}' already exists.")
    room = Classroom(university_id=user.university_id, **payload.model_dump())
    db.add(room)
    db.flush()
    record_audit_log(db, "classroom.create", "classroom", str(room.id), user=user, details={"code": room.code})
    db.commit()
    db.refresh(room)
    return {"id": room.id, "code": room.code, "name": room.name, "capacity": room.capacity}


@router.get("/cohorts")
def list_cohorts(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=200),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(Cohort).filter(Cohort.university_id == user.university_id)
    total = q.count()
    items = q.order_by(Cohort.code).offset((page - 1) * page_size).limit(page_size).all()
    return {
        "page": page,
        "page_size": page_size,
        "total": total,
        "items": [{"id": c.id, "code": c.code, "name": c.name, "student_count": c.student_count} for c in items],
    }


@router.post("/cohorts", status_code=status.HTTP_201_CREATED)
def create_cohort(
    payload: CohortCreate,
    user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    if db.query(Cohort).filter(Cohort.university_id == user.university_id, Cohort.code == payload.code).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Cohort '{payload.code}' already exists.")
    cohort = Cohort(university_id=user.university_id, **payload.model_dump())
    db.add(cohort)
    db.flush()
    record_audit_log(db, "cohort.create", "cohort", str(cohort.id), user=user, details={"code": cohort.code})
    db.commit()
    db.refresh(cohort)
    return {"id": cohort.id, "code": cohort.code, "name": cohort.name, "student_count": cohort.student_count}


@router.put("/faculty/{faculty_code}/availability")
def update_faculty_availability(
    faculty_code: str,
    entries: List[AvailabilityEntry],
    user: User = Depends(require_roles("admin", "faculty")),
    db: Session = Depends(get_db),
):
    """Faculty can update their own availability; admins can update any faculty in their university."""
    role_name = get_user_role_name(user, db)
    if role_name == "faculty" and user.faculty_code != faculty_code:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Faculty members can only update their own availability.",
        )
    fac = db.query(Faculty).filter(Faculty.university_id == user.university_id, Faculty.code == faculty_code).first()
    if not fac:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Faculty member not found.")

    db.query(FacultyAvailability).filter(FacultyAvailability.faculty_id == fac.id).delete()
    for e in entries:
        db.add(FacultyAvailability(
            faculty_id=fac.id,
            day=e.day,
            start_time=e.start_time,
            end_time=e.end_time,
            is_available=e.is_available,
        ))
    record_audit_log(db, "faculty.availability_update", "faculty", str(fac.id), user=user, details={"count": len(entries)})
    db.commit()
    return {"message": "Faculty availability updated.", "faculty_code": faculty_code, "entries": len(entries)}


# ---------------------------------------------------------------------------
# Validated CSV & Excel (.xlsx) Import (Admin-Only)
# ---------------------------------------------------------------------------
@router.post("/imports/{entity_type}/preview")
async def preview_import(
    entity_type: str,
    file: UploadFile = File(...),
    user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    """Validate an uploaded CSV or Excel (.xlsx) file and return preview + errors without saving."""
    content = await file.read()
    if len(content) > 5 * 1024 * 1024:
        raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail="File exceeds 5 MB limit.")
    try:
        result = validate_and_preview_upload(entity_type, file.filename or "upload.csv", content, db, user.university_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    result.pop("valid_rows", None)
    return result


@router.post("/imports/{entity_type}/commit")
async def commit_import(
    entity_type: str,
    file: UploadFile = File(...),
    user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    """Validate and persist an uploaded CSV or Excel (.xlsx) file into the database."""
    content = await file.read()
    if len(content) > 5 * 1024 * 1024:
        raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail="File exceeds 5 MB limit.")
    try:
        result = validate_and_preview_upload(entity_type, file.filename or "upload.csv", content, db, user.university_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    if result["error_count"] > 0 and result["valid_count"] == 0:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={"message": "Import failed validation.", "errors": result["errors"]},
        )

    saved = commit_validated_rows(entity_type, result["valid_rows"], db, user.university_id)
    record_audit_log(
        db,
        action="import.commit",
        entity_type=entity_type,
        user=user,
        details={"filename": file.filename, "saved": saved, "errors": result["error_count"]},
    )
    db.commit()
    return {
        "message": f"Imported {saved} {entity_type} record(s).",
        "saved": saved,
        "error_count": result["error_count"],
        "errors": result["errors"],
    }


# ---------------------------------------------------------------------------
# Persistent Timetables, Lifecycle & Version Control
# ---------------------------------------------------------------------------
def _serialize_timetable(tt: Timetable, include_assignments: bool = False) -> Dict[str, Any]:
    data = {
        "id": tt.id,
        "university_id": tt.university_id,
        "semester_id": tt.semester_id,
        "name": tt.name,
        "status": tt.status,
        "algorithm": tt.algorithm,
        "fitness_score": tt.fitness_score,
        "hard_violations": tt.hard_violations_count,
        "soft_penalties": tt.soft_penalties_score,
        "current_version": tt.current_version,
        "optimization_params": tt.parameters_json or {},
        "created_by": tt.created_by_user_id,
        "created_at": tt.created_at.isoformat() if tt.created_at else None,
        "updated_at": tt.updated_at.isoformat() if tt.updated_at else None,
    }
    if include_assignments:
        data["assignments"] = [
            {
                "id": a.id,
                "course_code": a.course_code,
                "course_name": a.course_name,
                "faculty_code": a.faculty_code,
                "room_code": a.room_code,
                "cohort_code": a.cohort_code,
                "day": a.day,
                "start_time": a.start_time,
                "end_time": a.end_time,
                "slot_code": a.timeslot_code,
                "is_locked": a.is_locked,
            }
            for a in tt.assignments
        ]
    return data


@router.get("/timetables")
def list_timetables(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List saved timetables for the user's university. Students only see published timetables."""
    role_name = get_user_role_name(user, db)
    q = db.query(Timetable).filter(Timetable.university_id == user.university_id)
    if role_name == "student":
        q = q.filter(Timetable.status == "published")
    total = q.count()
    items = q.order_by(Timetable.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return {
        "page": page,
        "page_size": page_size,
        "total": total,
        "items": [_serialize_timetable(t, include_assignments=False) for t in items],
    }


@router.post("/timetables", status_code=status.HTTP_201_CREATED)
def save_timetable(
    payload: TimetableSaveRequest,
    user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    """Permanently save a timetable and create Version 1."""
    sem = db.query(AcademicSemester).filter(AcademicSemester.university_id == user.university_id).first()
    tt = Timetable(
        university_id=user.university_id,
        semester_id=sem.id if sem else None,
        name=payload.name,
        status="draft",
        algorithm=payload.algorithm,
        fitness_score=payload.fitness_score,
        hard_violations_count=payload.hard_violations,
        soft_penalties_score=payload.soft_penalties,
        parameters_json=payload.optimization_params,
        current_version=1,
        created_by_user_id=user.id,
    )
    db.add(tt)
    db.flush()

    for idx, a in enumerate(payload.assignments, start=1):
        db.add(TimetableAssignment(
            timetable_id=tt.id,
            assignment_code=str(a.get("assignment_id") or f"A-{idx}"),
            course_code=str(a.get("course_id") or a.get("course_code") or ""),
            course_name=str(a.get("course_name") or a.get("course_code") or ""),
            faculty_code=str(a.get("faculty_id") or a.get("faculty_code") or ""),
            room_code=str(a.get("room_id") or a.get("room_code") or ""),
            cohort_code=str(a.get("cohort_id") or a.get("cohort_code") or ""),
            day=str(a.get("day") or ""),
            start_time=str(a.get("start_time") or ""),
            end_time=str(a.get("end_time") or ""),
            timeslot_code=str(a.get("slot_id") or a.get("slot_code") or f"S-{idx}"),
            is_locked=bool(a.get("is_locked", False)),
        ))

    db.add(TimetableVersion(
        timetable_id=tt.id,
        version_number=1,
        status="draft",
        note=payload.change_summary,
        assignments_snapshot_json=payload.assignments,
        fitness_score=payload.fitness_score,
        hard_violations_count=payload.hard_violations,
        created_by_user_id=user.id,
    ))
    record_audit_log(db, "timetable.create", "timetable", str(tt.id), user=user, details={"name": tt.name, "algorithm": tt.algorithm})
    db.commit()
    db.refresh(tt)
    return _serialize_timetable(tt, include_assignments=True)


@router.get("/timetables/{timetable_id}")
def get_timetable(
    timetable_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Retrieve a saved timetable with all assignments (enforcing university and role isolation)."""
    tt = db.query(Timetable).filter(Timetable.id == timetable_id, Timetable.university_id == user.university_id).first()
    if not tt:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Timetable not found.")
    role_name = get_user_role_name(user, db)
    if role_name == "student" and tt.status != "published":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Students can only view published timetables.")
    return _serialize_timetable(tt, include_assignments=True)


@router.patch("/timetables/{timetable_id}/status")
def transition_timetable_status(
    timetable_id: int,
    payload: StatusTransitionRequest,
    user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    """Transition timetable lifecycle state (Draft -> Under Review -> Approved -> Published -> Archived)."""
    tt = db.query(Timetable).filter(Timetable.id == timetable_id, Timetable.university_id == user.university_id).first()
    if not tt:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Timetable not found.")

    target = payload.status.strip().lower()
    allowed = LIFECYCLE_TRANSITIONS.get(tt.status, set())
    if target not in allowed:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid lifecycle transition from '{tt.status}' to '{target}'. Allowed: {sorted(allowed)}.",
        )
    old_status = tt.status
    tt.status = target
    if target in ("approved", "published"):
        tt.approved_by_user_id = user.id
    tt.updated_at = datetime.now(timezone.utc)
    record_audit_log(
        db,
        action="timetable.status_change",
        entity_type="timetable",
        entity_id=str(tt.id),
        user=user,
        details={"from": old_status, "to": target},
    )
    db.commit()
    db.refresh(tt)
    return _serialize_timetable(tt, include_assignments=False)


@router.get("/timetables/{timetable_id}/versions")
def list_timetable_versions(
    timetable_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    tt = db.query(Timetable).filter(Timetable.id == timetable_id, Timetable.university_id == user.university_id).first()
    if not tt:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Timetable not found.")
    versions = (
        db.query(TimetableVersion)
        .filter(TimetableVersion.timetable_id == tt.id)
        .order_by(TimetableVersion.version_number.desc())
        .all()
    )
    return {
        "timetable_id": tt.id,
        "current_version": tt.current_version,
        "versions": [
            {
                "version_number": v.version_number,
                "change_summary": v.note,
                "fitness_score": v.fitness_score,
                "hard_violations": v.hard_violations_count,
                "assignment_count": len(v.assignments_snapshot_json or []),
                "created_by": v.created_by_user_id,
                "created_at": v.created_at.isoformat() if v.created_at else None,
            }
            for v in versions
        ],
    }


@router.post("/timetables/{timetable_id}/versions", status_code=status.HTTP_201_CREATED)
def create_timetable_version(
    timetable_id: int,
    payload: VersionCreateRequest,
    user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    tt = db.query(Timetable).filter(Timetable.id == timetable_id, Timetable.university_id == user.university_id).first()
    if not tt:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Timetable not found.")

    next_ver = tt.current_version + 1
    snapshot = payload.assignments if payload.assignments is not None else _serialize_timetable(tt, True)["assignments"]
    if payload.assignments is not None:
        db.query(TimetableAssignment).filter(TimetableAssignment.timetable_id == tt.id).delete()
        for idx, a in enumerate(payload.assignments, start=1):
            db.add(TimetableAssignment(
                timetable_id=tt.id,
                assignment_code=str(a.get("assignment_id") or f"A-{idx}"),
                course_code=str(a.get("course_id") or a.get("course_code") or ""),
                course_name=str(a.get("course_name") or a.get("course_code") or ""),
                faculty_code=str(a.get("faculty_id") or a.get("faculty_code") or ""),
                room_code=str(a.get("room_id") or a.get("room_code") or ""),
                cohort_code=str(a.get("cohort_id") or a.get("cohort_code") or ""),
                day=str(a.get("day") or ""),
                start_time=str(a.get("start_time") or ""),
                end_time=str(a.get("end_time") or ""),
                timeslot_code=str(a.get("slot_id") or a.get("slot_code") or f"S-{idx}"),
                is_locked=bool(a.get("is_locked", False)),
            ))

    ver = TimetableVersion(
        timetable_id=tt.id,
        version_number=next_ver,
        status=tt.status,
        note=payload.change_summary,
        assignments_snapshot_json=snapshot,
        fitness_score=payload.fitness_score if payload.fitness_score is not None else tt.fitness_score,
        hard_violations_count=payload.hard_violations if payload.hard_violations is not None else tt.hard_violations_count,
        created_by_user_id=user.id,
    )
    tt.current_version = next_ver
    db.add(ver)
    record_audit_log(db, "timetable.version_create", "timetable", str(tt.id), user=user, details={"version": next_ver})
    db.commit()
    return {"timetable_id": tt.id, "version_number": next_ver, "change_summary": payload.change_summary}


@router.get("/timetables/{timetable_id}/versions/compare")
def compare_timetable_versions(
    timetable_id: int,
    v1: int = Query(..., ge=1),
    v2: int = Query(..., ge=1),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    tt = db.query(Timetable).filter(Timetable.id == timetable_id, Timetable.university_id == user.university_id).first()
    if not tt:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Timetable not found.")
    ver1 = db.query(TimetableVersion).filter(TimetableVersion.timetable_id == tt.id, TimetableVersion.version_number == v1).first()
    ver2 = db.query(TimetableVersion).filter(TimetableVersion.timetable_id == tt.id, TimetableVersion.version_number == v2).first()
    if not ver1 or not ver2:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="One or both versions not found.")

    s1 = {f"{a.get('course_code') or a.get('course_id')}|{a.get('day')}|{a.get('start_time')}|{a.get('room_code') or a.get('room_id')}" for a in (ver1.assignments_snapshot_json or [])}
    s2 = {f"{a.get('course_code') or a.get('course_id')}|{a.get('day')}|{a.get('start_time')}|{a.get('room_code') or a.get('room_id')}" for a in (ver2.assignments_snapshot_json or [])}
    return {
        "timetable_id": tt.id,
        "v1": {"version_number": v1, "fitness_score": ver1.fitness_score, "hard_violations": ver1.hard_violations_count, "count": len(s1)},
        "v2": {"version_number": v2, "fitness_score": ver2.fitness_score, "hard_violations": ver2.hard_violations_count, "count": len(s2)},
        "added": sorted(s2 - s1),
        "removed": sorted(s1 - s2),
        "unchanged_count": len(s1 & s2),
    }


@router.post("/timetables/{timetable_id}/versions/{version_number}/restore")
def restore_timetable_version(
    timetable_id: int,
    version_number: int,
    user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    tt = db.query(Timetable).filter(Timetable.id == timetable_id, Timetable.university_id == user.university_id).first()
    if not tt:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Timetable not found.")
    target_ver = (
        db.query(TimetableVersion)
        .filter(TimetableVersion.timetable_id == tt.id, TimetableVersion.version_number == version_number)
        .first()
    )
    if not target_ver:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Target version not found.")

    db.query(TimetableAssignment).filter(TimetableAssignment.timetable_id == tt.id).delete()
    for idx, a in enumerate(target_ver.assignments_snapshot_json or [], start=1):
        db.add(TimetableAssignment(
            timetable_id=tt.id,
            assignment_code=str(a.get("assignment_id") or f"A-{idx}"),
            course_code=str(a.get("course_id") or a.get("course_code") or ""),
            course_name=str(a.get("course_name") or a.get("course_code") or ""),
            faculty_code=str(a.get("faculty_id") or a.get("faculty_code") or ""),
            room_code=str(a.get("room_id") or a.get("room_code") or ""),
            cohort_code=str(a.get("cohort_id") or a.get("cohort_code") or ""),
            day=str(a.get("day") or ""),
            start_time=str(a.get("start_time") or ""),
            end_time=str(a.get("end_time") or ""),
            timeslot_code=str(a.get("slot_id") or a.get("slot_code") or f"S-{idx}"),
            is_locked=bool(a.get("is_locked", False)),
        ))

    next_ver = tt.current_version + 1
    db.add(TimetableVersion(
        timetable_id=tt.id,
        version_number=next_ver,
        status=tt.status,
        note=f"Restored from version {version_number}",
        assignments_snapshot_json=target_ver.assignments_snapshot_json,
        fitness_score=target_ver.fitness_score,
        hard_violations_count=target_ver.hard_violations_count,
        created_by_user_id=user.id,
    ))
    tt.current_version = next_ver
    tt.fitness_score = target_ver.fitness_score
    tt.hard_violations_count = target_ver.hard_violations_count
    record_audit_log(db, "timetable.version_restore", "timetable", str(tt.id), user=user, details={"restored_from": version_number, "new_version": next_ver})
    db.commit()
    return {"message": f"Restored timetable to version {version_number} (saved as v{next_ver}).", "current_version": next_ver}


# ---------------------------------------------------------------------------
# Async Background Optimization Jobs
# ---------------------------------------------------------------------------
def _run_optimization_job(job_id: int, university_id: int, user_id: int, req_data: Dict[str, Any]) -> None:
    """Execute Greedy or GA optimization in a background worker and persist results."""
    db = SessionLocal()
    try:
        job = db.query(OptimizationJob).filter(OptimizationJob.id == job_id).first()
        if not job:
            return
        job.status = "running"
        job.started_at = datetime.now(timezone.utc)
        db.commit()

        from backend.app.database.data_loader import DataLoader
        from backend.app.services.baseline_scheduler import BaselineScheduler
        from backend.app.services.fitness import FitnessEvaluator
        from backend.app.services.genetic_algorithm import GeneticAlgorithmScheduler

        loader = DataLoader()
        if req_data.get("dataset_name"):
            loader.load_dataset(req_data["dataset_name"])
        else:
            loader.load_default_dataset()

        algo = req_data.get("algorithm", "ga").lower()
        if algo == "greedy":
            scheduler = BaselineScheduler(loader)
            schedule = scheduler.generate_schedule()
        else:
            ga = GeneticAlgorithmScheduler(
                loader,
                population_size=req_data.get("population_size", 30),
                generations=req_data.get("generations", 40),
                mutation_rate=req_data.get("mutation_rate", 0.15),
                crossover_rate=req_data.get("crossover_rate", 0.8),
                seed=req_data.get("seed", 42),
            )
            schedule = ga.run()

        evaluator = FitnessEvaluator(loader)
        metrics = evaluator.evaluate(schedule)

        assignments_list = []
        for entry in schedule:
            d = entry.model_dump() if hasattr(entry, "model_dump") else (entry.dict() if hasattr(entry, "dict") else dict(entry))
            assignments_list.append(d)

        sem = db.query(AcademicSemester).filter(AcademicSemester.university_id == university_id).first()
        tt = Timetable(
            university_id=university_id,
            semester_id=sem.id if sem else None,
            name=req_data.get("timetable_name", f"{algo.upper()} Timetable"),
            status="draft",
            algorithm=algo,
            fitness_score=float(metrics.get("fitness_score", 0.0)),
            hard_violations=int(metrics.get("hard_conflicts", metrics.get("hard_violations", 0))),
            soft_penalties=float(metrics.get("soft_penalties", 0.0)),
            optimization_params_json=req_data,
            current_version=1,
            created_by=user_id,
            updated_by=user_id,
        )
        db.add(tt)
        db.flush()

        for a in assignments_list:
            db.add(TimetableAssignment(
                timetable_id=tt.id,
                course_code=str(a.get("course_id") or ""),
                course_name=a.get("course_name"),
                faculty_code=str(a.get("faculty_id") or ""),
                faculty_name=a.get("faculty_name"),
                room_code=str(a.get("room_id") or ""),
                room_name=a.get("room_name"),
                cohort_code=str(a.get("cohort_id") or ""),
                day=str(a.get("day") or ""),
                start_time=str(a.get("start_time") or ""),
                end_time=str(a.get("end_time") or ""),
                slot_code=a.get("slot_id"),
            ))

        db.add(TimetableVersion(
            timetable_id=tt.id,
            version_number=1,
            change_summary=f"Generated by async {algo.upper()} job #{job_id}",
            snapshot_json=assignments_list,
            fitness_score=tt.fitness_score,
            hard_violations=tt.hard_violations,
            created_by=user_id,
        ))

        job.status = "completed"
        job.progress = 100
        job.result_timetable_id = tt.id
        job.result_summary_json = {
            "timetable_id": tt.id,
            "fitness_score": tt.fitness_score,
            "hard_violations": tt.hard_violations,
            "soft_penalties": tt.soft_penalties,
            "scheduled_count": len(assignments_list),
        }
        job.completed_at = datetime.now(timezone.utc)
        db.commit()
    except Exception as exc:
        db.rollback()
        job = db.query(OptimizationJob).filter(OptimizationJob.id == job_id).first()
        if job:
            job.status = "failed"
            job.error_message = str(exc)
            job.completed_at = datetime.now(timezone.utc)
            db.commit()
    finally:
        db.close()


@router.post("/jobs/optimize", status_code=status.HTTP_202_ACCEPTED)
def submit_optimization_job(
    payload: OptimizationJobRequest,
    user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    """Queue a non-blocking Greedy or Genetic Algorithm optimization job."""
    job = OptimizationJob(
        university_id=user.university_id,
        submitted_by=user.id,
        algorithm=payload.algorithm.lower(),
        status="queued",
        progress=0,
        parameters_json=payload.model_dump(),
    )
    db.add(job)
    db.flush()
    record_audit_log(db, "job.submit", "optimization_job", str(job.id), user=user, details={"algorithm": job.algorithm})
    db.commit()
    db.refresh(job)

    _JOB_EXECUTOR.submit(_run_optimization_job, job.id, user.university_id, user.id, payload.model_dump())
    return {"job_id": job.id, "status": job.status, "algorithm": job.algorithm}


@router.get("/jobs")
def list_optimization_jobs(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    jobs = (
        db.query(OptimizationJob)
        .filter(OptimizationJob.university_id == user.university_id)
        .order_by(OptimizationJob.created_at.desc())
        .limit(50)
        .all()
    )
    return {
        "items": [
            {
                "id": j.id,
                "algorithm": j.algorithm,
                "status": j.status,
                "progress": j.progress,
                "result_timetable_id": j.result_timetable_id,
                "result_summary": j.result_summary_json,
                "error_message": j.error_message,
                "created_at": j.created_at.isoformat() if j.created_at else None,
                "completed_at": j.completed_at.isoformat() if j.completed_at else None,
            }
            for j in jobs
        ]
    }


@router.get("/jobs/{job_id}")
def get_optimization_job(
    job_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    j = db.query(OptimizationJob).filter(OptimizationJob.id == job_id, OptimizationJob.university_id == user.university_id).first()
    if not j:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Optimization job not found.")
    return {
        "id": j.id,
        "algorithm": j.algorithm,
        "status": j.status,
        "progress": j.progress,
        "result_timetable_id": j.result_timetable_id,
        "result_summary": j.result_summary_json,
        "error_message": j.error_message,
        "created_at": j.created_at.isoformat() if j.created_at else None,
        "completed_at": j.completed_at.isoformat() if j.completed_at else None,
    }


# ---------------------------------------------------------------------------
# Audit Logs (Admin-Only, University-Scoped)
# ---------------------------------------------------------------------------
@router.get("/audit-logs")
def list_audit_logs(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    q = db.query(AuditLog).filter(AuditLog.university_id == user.university_id)
    total = q.count()
    logs = q.order_by(AuditLog.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return {
        "page": page,
        "page_size": page_size,
        "total": total,
        "items": [
            {
                "id": l.id,
                "user_id": l.user_id,
                "action": l.action,
                "entity_type": l.resource_type,
                "entity_id": l.resource_id,
                "details": l.details_json,
                "created_at": l.created_at.isoformat() if l.created_at else None,
            }
            for l in logs
        ],
    }


# ---------------------------------------------------------------------------
# Secured AI Assistant Endpoints (JWT-Authenticated, RBAC-Enforced, Audited)
# ---------------------------------------------------------------------------
_PROMPT_INJECTION_PATTERNS = (
    "ignore previous instructions",
    "drop table",
    "delete from",
    "; select ",
    "union select",
    "system prompt",
    "grant me admin",
    "make me admin",
)


class SecureAssistantChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=1000)
    timetable_id: Optional[int] = None


class SecureAssistantConfirmRequest(BaseModel):
    timetable_id: int
    assignment_id: int
    new_day: str
    new_start_time: str
    new_end_time: str
    new_room_code: Optional[str] = None
    reason: str = Field(default="Admin-approved AI rescheduling")


@router.post("/assistant/chat")
def secure_assistant_chat(
    payload: SecureAssistantChatRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Authenticated, RBAC-enforced, database-grounded AI timetable assistant."""
    msg_lower = payload.message.strip().lower()
    if any(pat in msg_lower for pat in _PROMPT_INJECTION_PATTERNS):
        record_audit_log(
            db,
            action="assistant.blocked_prompt_injection",
            entity_type="assistant",
            user=user,
            details={"message_preview": payload.message[:120]},
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Request blocked by security policy: unsafe instruction or SQL-like pattern detected.",
        )

    role_name = get_user_role_name(user, db)

    # Resolve target timetable strictly within the user's university
    q = db.query(Timetable).filter(Timetable.university_id == user.university_id)
    if role_name == "student":
        q = q.filter(Timetable.status == "published")
    if payload.timetable_id is not None:
        q = q.filter(Timetable.id == payload.timetable_id)
    tt = q.order_by(Timetable.created_at.desc()).first()

    if not tt:
        return {
            "reply": "No accessible timetable is currently available for your role.",
            "role": role_name,
            "data": [],
            "can_modify": role_name == "admin",
        }

    assignments = list(tt.assignments)
    # Enforce role-based data scoping
    if role_name == "student" and user.cohort_code:
        assignments = [a for a in assignments if a.cohort_code == user.cohort_code]
    elif role_name == "faculty" and user.faculty_code and ("my " in msg_lower or "mera" in msg_lower):
        assignments = [a for a in assignments if a.faculty_code == user.faculty_code]

    # Filter by day if mentioned
    for d in ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday"):
        if d in msg_lower:
            assignments = [a for a in assignments if a.day.lower() == d]
            break

    return {
        "reply": f"Found {len(assignments)} scheduled session(s) in '{tt.name}' (status: {tt.status}).",
        "role": role_name,
        "timetable_id": tt.id,
        "can_modify": role_name == "admin",
        "data": [
            {
                "id": a.id,
                "course_code": a.course_code,
                "course_name": a.course_name,
                "faculty_code": a.faculty_code,
                "room_code": a.room_code,
                "cohort_code": a.cohort_code,
                "day": a.day,
                "start_time": a.start_time,
                "end_time": a.end_time,
            }
            for a in assignments[:30]
        ],
    }


@router.post("/assistant/confirm")
def secure_assistant_confirm(
    payload: SecureAssistantConfirmRequest,
    user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    """Admin-only, constraint-validated, audited confirmation of an AI-proposed schedule change."""
    from backend.app.validators.advanced_constraints import evaluate_advanced_constraints

    tt = db.query(Timetable).filter(Timetable.id == payload.timetable_id, Timetable.university_id == user.university_id).first()
    if not tt:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Timetable not found.")

    target = next((a for a in tt.assignments if a.id == payload.assignment_id), None)
    if not target:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assignment not found.")
    if target.is_locked:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Cannot reschedule a locked assignment.")

    # Simulate proposed change and validate all hard constraints before committing
    simulated = []
    for a in tt.assignments:
        if a.id == target.id:
            simulated.append({
                "course_code": a.course_code,
                "faculty_code": a.faculty_code,
                "room_code": payload.new_room_code or a.room_code,
                "cohort_code": a.cohort_code,
                "day": payload.new_day,
                "start_time": payload.new_start_time,
                "end_time": payload.new_end_time,
            })
        else:
            simulated.append({
                "course_code": a.course_code,
                "faculty_code": a.faculty_code,
                "room_code": a.room_code,
                "cohort_code": a.cohort_code,
                "day": a.day,
                "start_time": a.start_time,
                "end_time": a.end_time,
            })

    validation = evaluate_advanced_constraints(simulated)
    if not validation["is_feasible"]:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"message": "Proposed schedule change violates hard constraints.", "violations": validation["hard_violations"]},
        )

    old_state = {"day": target.day, "start_time": target.start_time, "end_time": target.end_time, "room_code": target.room_code}
    target.day = payload.new_day
    target.start_time = payload.new_start_time
    target.end_time = payload.new_end_time
    if payload.new_room_code:
        target.room_code = payload.new_room_code
    tt.updated_by = user.id

    record_audit_log(
        db,
        action="assistant.reschedule_confirmed",
        entity_type="timetable_assignment",
        entity_id=str(target.id),
        user=user,
        details={"timetable_id": tt.id, "old": old_state, "new": payload.model_dump()},
    )
    db.commit()
    return {"message": "Schedule change validated and applied.", "assignment_id": target.id, "validation": validation}

