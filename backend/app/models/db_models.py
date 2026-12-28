"""
UniOptima AI — 18 Relational SQLAlchemy 2.0 ORM Models.

Tables:
  1. universities           10. classrooms
  2. departments            11. laboratories
  3. academic_semesters     12. courses
  4. roles                  13. timeslots
  5. users                  14. timetables
  6. faculty                15. timetable_assignments
  7. faculty_availability   16. optimization_jobs
  8. cohorts                17. timetable_versions
  9. students               18. audit_logs
"""

from datetime import datetime, timezone
from typing import List, Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..database.session import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class University(Base):
    __tablename__ = "universities"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    departments: Mapped[List["Department"]] = relationship(back_populates="university", cascade="all, delete-orphan")


class Department(Base):
    __tablename__ = "departments"
    __table_args__ = (UniqueConstraint("university_id", "code", name="uq_dept_univ_code"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    university_id: Mapped[int] = mapped_column(ForeignKey("universities.id", ondelete="CASCADE"), nullable=False, index=True)
    code: Mapped[str] = mapped_column(String(32), nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)

    university: Mapped["University"] = relationship(back_populates="departments")


class AcademicSemester(Base):
    __tablename__ = "academic_semesters"
    __table_args__ = (UniqueConstraint("university_id", "code", name="uq_sem_univ_code"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    university_id: Mapped[int] = mapped_column(ForeignKey("universities.id", ondelete="CASCADE"), nullable=False, index=True)
    code: Mapped[str] = mapped_column(String(32), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    holidays_json: Mapped[list] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class Role(Base):
    __tablename__ = "roles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)  # admin | faculty | student
    description: Mapped[str] = mapped_column(String(255), default="")


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    university_id: Mapped[int] = mapped_column(ForeignKey("universities.id", ondelete="CASCADE"), nullable=False, index=True)
    role_id: Mapped[int] = mapped_column(ForeignKey("roles.id"), nullable=False, index=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(160), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    faculty_code: Mapped[Optional[str]] = mapped_column(String(32), nullable=True, index=True)
    cohort_code: Mapped[Optional[str]] = mapped_column(String(32), nullable=True, index=True)
    reset_token: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    reset_token_expires: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    revoked_before: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)

    role: Mapped["Role"] = relationship()


class FacultyRecord(Base):
    __tablename__ = "faculty"
    __table_args__ = (UniqueConstraint("university_id", "faculty_code", name="uq_faculty_univ_code"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    university_id: Mapped[int] = mapped_column(ForeignKey("universities.id", ondelete="CASCADE"), nullable=False, index=True)
    department_id: Mapped[Optional[int]] = mapped_column(ForeignKey("departments.id", ondelete="SET NULL"), nullable=True)
    faculty_code: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    department_name: Mapped[str] = mapped_column(String(120), default="General")
    max_hours_per_week: Mapped[float] = mapped_column(Float, default=16.0)
    max_consecutive_classes: Mapped[int] = mapped_column(Integer, default=3)

    availabilities: Mapped[List["FacultyAvailability"]] = relationship(back_populates="faculty", cascade="all, delete-orphan")


class FacultyAvailability(Base):
    __tablename__ = "faculty_availability"
    __table_args__ = (UniqueConstraint("faculty_id", "day", "start_time", name="uq_fac_avail_slot"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    faculty_id: Mapped[int] = mapped_column(ForeignKey("faculty.id", ondelete="CASCADE"), nullable=False, index=True)
    day: Mapped[str] = mapped_column(String(16), nullable=False)
    start_time: Mapped[str] = mapped_column(String(10), default="00:00")
    end_time: Mapped[str] = mapped_column(String(10), default="23:59")
    is_available: Mapped[bool] = mapped_column(Boolean, default=True)

    faculty: Mapped["FacultyRecord"] = relationship(back_populates="availabilities")


class CohortRecord(Base):
    __tablename__ = "cohorts"
    __table_args__ = (UniqueConstraint("university_id", "cohort_code", name="uq_cohort_univ_code"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    university_id: Mapped[int] = mapped_column(ForeignKey("universities.id", ondelete="CASCADE"), nullable=False, index=True)
    cohort_code: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    cohort_name: Mapped[str] = mapped_column(String(160), nullable=False)
    size: Mapped[int] = mapped_column(Integer, nullable=False)
    department_name: Mapped[str] = mapped_column(String(120), default="General")


class StudentRecord(Base):
    __tablename__ = "students"
    __table_args__ = (UniqueConstraint("university_id", "roll_number", name="uq_student_univ_roll"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    university_id: Mapped[int] = mapped_column(ForeignKey("universities.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    cohort_id: Mapped[int] = mapped_column(ForeignKey("cohorts.id", ondelete="CASCADE"), nullable=False, index=True)
    roll_number: Mapped[str] = mapped_column(String(48), nullable=False)
    full_name: Mapped[str] = mapped_column(String(160), nullable=False)


class ClassroomRecord(Base):
    __tablename__ = "classrooms"
    __table_args__ = (UniqueConstraint("university_id", "room_code", name="uq_room_univ_code"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    university_id: Mapped[int] = mapped_column(ForeignKey("universities.id", ondelete="CASCADE"), nullable=False, index=True)
    room_code: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    room_name: Mapped[str] = mapped_column(String(160), nullable=False)
    capacity: Mapped[int] = mapped_column(Integer, nullable=False)
    is_lab: Mapped[bool] = mapped_column(Boolean, default=False)
    building: Mapped[str] = mapped_column(String(120), default="Main")
    equipment_json: Mapped[list] = mapped_column(JSON, default=list)


class LaboratoryRecord(Base):
    __tablename__ = "laboratories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    classroom_id: Mapped[int] = mapped_column(ForeignKey("classrooms.id", ondelete="CASCADE"), unique=True, nullable=False)
    lab_type: Mapped[str] = mapped_column(String(80), default="General Computing")
    workstations: Mapped[int] = mapped_column(Integer, default=30)
    equipment_json: Mapped[list] = mapped_column(JSON, default=list)


class CourseRecord(Base):
    __tablename__ = "courses"
    __table_args__ = (UniqueConstraint("university_id", "course_code", name="uq_course_univ_code"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    university_id: Mapped[int] = mapped_column(ForeignKey("universities.id", ondelete="CASCADE"), nullable=False, index=True)
    course_code: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    course_name: Mapped[str] = mapped_column(String(200), nullable=False)
    cohort_code: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    faculty_code: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    credits: Mapped[int] = mapped_column(Integer, default=3)
    weekly_sessions: Mapped[int] = mapped_column(Integer, default=3)
    session_duration_minutes: Mapped[int] = mapped_column(Integer, default=60)
    requires_lab: Mapped[bool] = mapped_column(Boolean, default=False)
    consecutive_sessions: Mapped[int] = mapped_column(Integer, default=1)
    required_equipment_json: Mapped[list] = mapped_column(JSON, default=list)


class TimeslotRecord(Base):
    __tablename__ = "timeslots"
    __table_args__ = (UniqueConstraint("university_id", "timeslot_code", name="uq_slot_univ_code"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    university_id: Mapped[int] = mapped_column(ForeignKey("universities.id", ondelete="CASCADE"), nullable=False, index=True)
    timeslot_code: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    day: Mapped[str] = mapped_column(String(16), nullable=False)
    start_time: Mapped[str] = mapped_column(String(10), nullable=False)
    end_time: Mapped[str] = mapped_column(String(10), nullable=False)
    slot_index: Mapped[int] = mapped_column(Integer, nullable=False)
    duration_minutes: Mapped[int] = mapped_column(Integer, default=60)
    is_lunch_break: Mapped[bool] = mapped_column(Boolean, default=False)
    is_holiday: Mapped[bool] = mapped_column(Boolean, default=False)


class TimetableRecord(Base):
    __tablename__ = "timetables"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    university_id: Mapped[int] = mapped_column(ForeignKey("universities.id", ondelete="CASCADE"), nullable=False, index=True)
    semester_id: Mapped[Optional[int]] = mapped_column(ForeignKey("academic_semesters.id", ondelete="SET NULL"), nullable=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    dataset_name: Mapped[str] = mapped_column(String(64), default="default")
    algorithm: Mapped[str] = mapped_column(String(80), nullable=False)
    # Lifecycle: draft -> under_review -> approved -> published -> archived
    status: Mapped[str] = mapped_column(String(32), default="draft", index=True)
    current_version: Mapped[int] = mapped_column(Integer, default=1)
    fitness_score: Mapped[float] = mapped_column(Float, default=0.0)
    hard_violations_count: Mapped[int] = mapped_column(Integer, default=0)
    soft_penalties_score: Mapped[float] = mapped_column(Float, default=0.0)
    parameters_json: Mapped[dict] = mapped_column(JSON, default=dict)
    created_by_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    approved_by_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)

    assignments: Mapped[List["TimetableAssignmentRecord"]] = relationship(back_populates="timetable", cascade="all, delete-orphan")
    versions: Mapped[List["TimetableVersionRecord"]] = relationship(back_populates="timetable", cascade="all, delete-orphan")


class TimetableAssignmentRecord(Base):
    __tablename__ = "timetable_assignments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    timetable_id: Mapped[int] = mapped_column(ForeignKey("timetables.id", ondelete="CASCADE"), nullable=False, index=True)
    assignment_code: Mapped[str] = mapped_column(String(64), nullable=False)
    course_code: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    course_name: Mapped[str] = mapped_column(String(200), nullable=False)
    cohort_code: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    faculty_code: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    room_code: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    timeslot_code: Mapped[str] = mapped_column(String(32), nullable=False)
    day: Mapped[str] = mapped_column(String(16), nullable=False)
    start_time: Mapped[str] = mapped_column(String(10), nullable=False)
    end_time: Mapped[str] = mapped_column(String(10), nullable=False)
    duration_minutes: Mapped[int] = mapped_column(Integer, default=60)
    requires_lab: Mapped[bool] = mapped_column(Boolean, default=False)
    is_lab_room: Mapped[bool] = mapped_column(Boolean, default=False)
    is_locked: Mapped[bool] = mapped_column(Boolean, default=False)

    timetable: Mapped["TimetableRecord"] = relationship(back_populates="assignments")


class OptimizationJobRecord(Base):
    __tablename__ = "optimization_jobs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    university_id: Mapped[int] = mapped_column(ForeignKey("universities.id", ondelete="CASCADE"), nullable=False, index=True)
    created_by_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    algorithm: Mapped[str] = mapped_column(String(64), nullable=False)
    dataset_name: Mapped[str] = mapped_column(String(64), default="default")
    status: Mapped[str] = mapped_column(String(24), default="queued", index=True)  # queued|running|completed|failed
    parameters_json: Mapped[dict] = mapped_column(JSON, default=dict)
    result_timetable_id: Mapped[Optional[int]] = mapped_column(ForeignKey("timetables.id", ondelete="SET NULL"), nullable=True)
    metrics_json: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class TimetableVersionRecord(Base):
    __tablename__ = "timetable_versions"
    __table_args__ = (UniqueConstraint("timetable_id", "version_number", name="uq_tt_version_num"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    timetable_id: Mapped[int] = mapped_column(ForeignKey("timetables.id", ondelete="CASCADE"), nullable=False, index=True)
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="draft")
    note: Mapped[str] = mapped_column(String(255), default="")
    fitness_score: Mapped[float] = mapped_column(Float, default=0.0)
    hard_violations_count: Mapped[int] = mapped_column(Integer, default=0)
    soft_penalties_score: Mapped[float] = mapped_column(Float, default=0.0)
    parameters_json: Mapped[dict] = mapped_column(JSON, default=dict)
    assignments_snapshot_json: Mapped[list] = mapped_column(JSON, default=list)
    violations_snapshot_json: Mapped[list] = mapped_column(JSON, default=list)
    created_by_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    timetable: Mapped["TimetableRecord"] = relationship(back_populates="versions")


class AuditLogRecord(Base):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    university_id: Mapped[int] = mapped_column(ForeignKey("universities.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    action: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    resource_type: Mapped[str] = mapped_column(String(64), nullable=False)
    resource_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    details_json: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, index=True)


Index("ix_tt_assign_univ_day", TimetableAssignmentRecord.timetable_id, TimetableAssignmentRecord.day)


# Convenient aliases for service/route imports
Faculty = FacultyRecord
Cohort = CohortRecord
Student = StudentRecord
Classroom = ClassroomRecord
Laboratory = LaboratoryRecord
Course = CourseRecord
TimeSlot = TimeslotRecord
Timetable = TimetableRecord
TimetableAssignment = TimetableAssignmentRecord
OptimizationJob = OptimizationJobRecord
TimetableVersion = TimetableVersionRecord
AuditLog = AuditLogRecord


# ===========================================================================
# Phase 3: Advanced Smart Scheduling & Dynamic Timetable Management Models
# ===========================================================================

class FacultyLeaveRequest(Base):
    __tablename__ = "faculty_leave_requests"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    university_id: Mapped[int] = mapped_column(ForeignKey("universities.id", ondelete="CASCADE"), nullable=False, index=True)
    faculty_code: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    requested_by_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    leave_date: Mapped[str] = mapped_column(String(20), nullable=False, index=True)  # YYYY-MM-DD
    day_of_week: Mapped[str] = mapped_column(String(16), nullable=False)
    is_full_day: Mapped[bool] = mapped_column(Boolean, default=True)
    start_time: Mapped[Optional[str]] = mapped_column(String(10), nullable=True)
    end_time: Mapped[Optional[str]] = mapped_column(String(10), nullable=True)
    reason: Mapped[str] = mapped_column(Text, default="")
    # Approval status: pending | approved | rejected | cancelled
    status: Mapped[str] = mapped_column(String(24), default="pending", index=True)
    # Scheduling resolution status: unresolved | proposed | resolved
    resolution_status: Mapped[str] = mapped_column(String(24), default="unresolved")
    reviewed_by_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    review_note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)


class ResourceUnavailability(Base):
    __tablename__ = "resource_unavailability"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    university_id: Mapped[int] = mapped_column(ForeignKey("universities.id", ondelete="CASCADE"), nullable=False, index=True)
    room_code: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(32), default="unavailable")  # unavailable | under_maintenance | reserved | temporarily_closed
    day_of_week: Mapped[str] = mapped_column(String(16), nullable=False)
    date_str: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    start_time: Mapped[str] = mapped_column(String(10), default="00:00")
    end_time: Mapped[str] = mapped_column(String(10), default="23:59")
    reason: Mapped[str] = mapped_column(Text, default="")
    created_by_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class ReschedulingRequest(Base):
    __tablename__ = "rescheduling_requests"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    university_id: Mapped[int] = mapped_column(ForeignKey("universities.id", ondelete="CASCADE"), nullable=False, index=True)
    timetable_id: Mapped[int] = mapped_column(ForeignKey("timetables.id", ondelete="CASCADE"), nullable=False, index=True)
    disruption_type: Mapped[str] = mapped_column(String(40), nullable=False)  # faculty_leave | room_unavailable | holiday | event | manual
    target_ref: Mapped[str] = mapped_column(String(64), nullable=False)
    day_of_week: Mapped[str] = mapped_column(String(16), nullable=False)
    start_time: Mapped[Optional[str]] = mapped_column(String(10), nullable=True)
    end_time: Mapped[Optional[str]] = mapped_column(String(10), nullable=True)
    reason: Mapped[str] = mapped_column(Text, default="")
    # Workflow: requested -> analyzed -> proposed -> approved -> applied | rejected | cancelled | failed
    status: Mapped[str] = mapped_column(String(24), default="requested", index=True)
    requested_by_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    approved_by_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    affected_assignments_json: Mapped[list] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class ReschedulingProposal(Base):
    __tablename__ = "rescheduling_proposals"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    university_id: Mapped[int] = mapped_column(ForeignKey("universities.id", ondelete="CASCADE"), nullable=False, index=True)
    request_id: Mapped[int] = mapped_column(ForeignKey("rescheduling_requests.id", ondelete="CASCADE"), nullable=False, index=True)
    timetable_id: Mapped[int] = mapped_column(ForeignKey("timetables.id", ondelete="CASCADE"), nullable=False)
    rank: Mapped[int] = mapped_column(Integer, default=1)
    disruption_score: Mapped[float] = mapped_column(Float, default=0.0)
    hard_violations: Mapped[int] = mapped_column(Integer, default=0)
    soft_penalty_delta: Mapped[float] = mapped_column(Float, default=0.0)
    summary: Mapped[str] = mapped_column(Text, default="")
    proposed_changes_json: Mapped[list] = mapped_column(JSON, default=list)
    unresolved_json: Mapped[list] = mapped_column(JSON, default=list)
    status: Mapped[str] = mapped_column(String(24), default="proposed")  # proposed | approved | applied | rejected
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class TimetableChange(Base):
    __tablename__ = "timetable_changes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    university_id: Mapped[int] = mapped_column(ForeignKey("universities.id", ondelete="CASCADE"), nullable=False, index=True)
    timetable_id: Mapped[int] = mapped_column(ForeignKey("timetables.id", ondelete="CASCADE"), nullable=False, index=True)
    assignment_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    action: Mapped[str] = mapped_column(String(32), nullable=False)  # move | create | delete | edit | lock | unlock
    before_json: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    after_json: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    is_undone: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    changed_by_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class TimetableLock(Base):
    __tablename__ = "timetable_locks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    university_id: Mapped[int] = mapped_column(ForeignKey("universities.id", ondelete="CASCADE"), nullable=False, index=True)
    timetable_id: Mapped[int] = mapped_column(ForeignKey("timetables.id", ondelete="CASCADE"), nullable=False, index=True)
    lock_type: Mapped[str] = mapped_column(String(32), nullable=False)  # assignment | faculty | classroom | slot | cohort | day
    target_id: Mapped[str] = mapped_column(String(64), nullable=False)
    locked_fields_json: Mapped[list] = mapped_column(JSON, default=list)
    reason: Mapped[str] = mapped_column(String(255), default="")
    locked_by_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class AcademicCalendarEvent(Base):
    __tablename__ = "academic_calendar_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    university_id: Mapped[int] = mapped_column(ForeignKey("universities.id", ondelete="CASCADE"), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    event_type: Mapped[str] = mapped_column(String(32), default="holiday")  # holiday | exam | workshop | meeting | break | special
    event_date: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    day_of_week: Mapped[str] = mapped_column(String(16), nullable=False)
    blocks_classes: Mapped[bool] = mapped_column(Boolean, default=True)
    is_recurring: Mapped[bool] = mapped_column(Boolean, default=False)
    department_code: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    created_by_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class SchedulingTemplate(Base):
    __tablename__ = "scheduling_templates"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    university_id: Mapped[int] = mapped_column(ForeignKey("universities.id", ondelete="CASCADE"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    template_type: Mapped[str] = mapped_column(String(32), default="standard_weekly")
    working_days_json: Mapped[list] = mapped_column(JSON, default=list)
    session_duration_minutes: Mapped[int] = mapped_column(Integer, default=60)
    lunch_start: Mapped[str] = mapped_column(String(10), default="13:00")
    lunch_end: Mapped[str] = mapped_column(String(10), default="14:00")
    slots_json: Mapped[list] = mapped_column(JSON, default=list)
    constraints_json: Mapped[dict] = mapped_column(JSON, default=dict)
    created_by_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class NotificationRecord(Base):
    __tablename__ = "notifications"
    __table_args__ = (UniqueConstraint("user_id", "idempotency_key", name="uq_notif_user_idem"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    university_id: Mapped[int] = mapped_column(ForeignKey("universities.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(40), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    idempotency_key: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, index=True)


class SubstituteFacultyAssignment(Base):
    __tablename__ = "substitute_faculty_assignments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    university_id: Mapped[int] = mapped_column(ForeignKey("universities.id", ondelete="CASCADE"), nullable=False, index=True)
    leave_request_id: Mapped[Optional[int]] = mapped_column(ForeignKey("faculty_leave_requests.id", ondelete="SET NULL"), nullable=True)
    timetable_id: Mapped[int] = mapped_column(ForeignKey("timetables.id", ondelete="CASCADE"), nullable=False)
    assignment_id: Mapped[int] = mapped_column(Integer, nullable=False)
    original_faculty_code: Mapped[str] = mapped_column(String(32), nullable=False)
    substitute_faculty_code: Mapped[str] = mapped_column(String(32), nullable=False)
    suitability_score: Mapped[float] = mapped_column(Float, default=0.0)
    explanation: Mapped[str] = mapped_column(Text, default="")
    approved_by_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


# ===========================================================================
# Phase 4: Advanced AI, Multi-Agent Runs, Knowledge Base & What-If Scenarios
# ===========================================================================

class KnowledgeDocument(Base):
    __tablename__ = "knowledge_documents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    university_id: Mapped[int] = mapped_column(ForeignKey("universities.id", ondelete="CASCADE"), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    category: Mapped[str] = mapped_column(String(40), default="policy")  # policy | regulation | guideline | handbook
    content: Mapped[str] = mapped_column(Text, nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1)
    created_by_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class SimulationScenario(Base):
    __tablename__ = "simulation_scenarios"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    university_id: Mapped[int] = mapped_column(ForeignKey("universities.id", ondelete="CASCADE"), nullable=False, index=True)
    timetable_id: Mapped[int] = mapped_column(ForeignKey("timetables.id", ondelete="CASCADE"), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    scenario_type: Mapped[str] = mapped_column(String(40), nullable=False)
    parameters_json: Mapped[dict] = mapped_column(JSON, default=dict)
    result_json: Mapped[dict] = mapped_column(JSON, default=dict)
    created_by_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class AgentExecutionRun(Base):
    __tablename__ = "agent_execution_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    university_id: Mapped[int] = mapped_column(ForeignKey("universities.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    intent: Mapped[str] = mapped_column(String(64), nullable=False)
    agents_invoked_json: Mapped[list] = mapped_column(JSON, default=list)
    blocked: Mapped[bool] = mapped_column(Boolean, default=False)
    execution_time_ms: Mapped[float] = mapped_column(Float, default=0.0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


# ===========================================================================
# Phase 5: Multi-Tenant University Management, Exams, Attendance, Bookings & SaaS
# ===========================================================================

class CampusRecord(Base):
    __tablename__ = "campuses"
    __table_args__ = (UniqueConstraint("university_id", "code", name="uq_campus_univ_code"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    university_id: Mapped[int] = mapped_column(ForeignKey("universities.id", ondelete="CASCADE"), nullable=False, index=True)
    code: Mapped[str] = mapped_column(String(32), nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    location: Mapped[str] = mapped_column(String(200), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class AcademicProgram(Base):
    __tablename__ = "academic_programs"
    __table_args__ = (UniqueConstraint("university_id", "code", name="uq_prog_univ_code"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    university_id: Mapped[int] = mapped_column(ForeignKey("universities.id", ondelete="CASCADE"), nullable=False, index=True)
    code: Mapped[str] = mapped_column(String(32), nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    degree_level: Mapped[str] = mapped_column(String(32), default="UG")  # UG | PG | PhD
    department_code: Mapped[str] = mapped_column(String(32), default="CSE")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class ExamSession(Base):
    __tablename__ = "exam_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    university_id: Mapped[int] = mapped_column(ForeignKey("universities.id", ondelete="CASCADE"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    exam_type: Mapped[str] = mapped_column(String(32), default="end_semester")  # mid_semester | end_semester | practical | supplementary
    exam_date: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    start_time: Mapped[str] = mapped_column(String(10), nullable=False)
    end_time: Mapped[str] = mapped_column(String(10), nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="draft")  # draft | approved | published
    created_by_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class ExamAssignment(Base):
    __tablename__ = "exam_assignments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    university_id: Mapped[int] = mapped_column(ForeignKey("universities.id", ondelete="CASCADE"), nullable=False, index=True)
    exam_session_id: Mapped[int] = mapped_column(ForeignKey("exam_sessions.id", ondelete="CASCADE"), nullable=False, index=True)
    course_code: Mapped[str] = mapped_column(String(32), nullable=False)
    cohort_code: Mapped[str] = mapped_column(String(32), nullable=False)
    room_code: Mapped[str] = mapped_column(String(32), nullable=False)
    student_count: Mapped[int] = mapped_column(Integer, default=30)


class StudentSeatAllocation(Base):
    __tablename__ = "student_seat_allocations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    university_id: Mapped[int] = mapped_column(ForeignKey("universities.id", ondelete="CASCADE"), nullable=False, index=True)
    exam_session_id: Mapped[int] = mapped_column(ForeignKey("exam_sessions.id", ondelete="CASCADE"), nullable=False, index=True)
    room_code: Mapped[str] = mapped_column(String(32), nullable=False)
    seat_label: Mapped[str] = mapped_column(String(16), nullable=False)  # e.g. R1-C1
    roll_number: Mapped[str] = mapped_column(String(48), nullable=False)
    course_code: Mapped[str] = mapped_column(String(32), nullable=False)


class InvigilatorAssignment(Base):
    __tablename__ = "invigilator_assignments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    university_id: Mapped[int] = mapped_column(ForeignKey("universities.id", ondelete="CASCADE"), nullable=False, index=True)
    exam_session_id: Mapped[int] = mapped_column(ForeignKey("exam_sessions.id", ondelete="CASCADE"), nullable=False, index=True)
    room_code: Mapped[str] = mapped_column(String(32), nullable=False)
    faculty_code: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="assigned")


class AttendanceSession(Base):
    __tablename__ = "attendance_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    university_id: Mapped[int] = mapped_column(ForeignKey("universities.id", ondelete="CASCADE"), nullable=False, index=True)
    course_code: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    cohort_code: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    faculty_code: Mapped[str] = mapped_column(String(32), nullable=False)
    session_date: Mapped[str] = mapped_column(String(20), nullable=False)
    is_cancelled: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class AttendanceRecord(Base):
    __tablename__ = "attendance_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    university_id: Mapped[int] = mapped_column(ForeignKey("universities.id", ondelete="CASCADE"), nullable=False, index=True)
    attendance_session_id: Mapped[int] = mapped_column(ForeignKey("attendance_sessions.id", ondelete="CASCADE"), nullable=False, index=True)
    roll_number: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(16), default="present")  # present | absent | late | excused
    corrected_by_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)


class ResourceBooking(Base):
    __tablename__ = "resource_bookings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    university_id: Mapped[int] = mapped_column(ForeignKey("universities.id", ondelete="CASCADE"), nullable=False, index=True)
    room_code: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    booking_date: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    start_time: Mapped[str] = mapped_column(String(10), nullable=False)
    end_time: Mapped[str] = mapped_column(String(10), nullable=False)
    purpose: Mapped[str] = mapped_column(String(255), default="")
    status: Mapped[str] = mapped_column(String(24), default="pending", index=True)  # pending | approved | rejected | cancelled | completed
    requested_by_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    approved_by_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class AnnouncementRecord(Base):
    __tablename__ = "announcements"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    university_id: Mapped[int] = mapped_column(ForeignKey("universities.id", ondelete="CASCADE"), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    audience: Mapped[str] = mapped_column(String(32), default="all")  # all | faculty | students | department
    target_code: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    created_by_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class SubscriptionRecord(Base):
    __tablename__ = "subscriptions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    university_id: Mapped[int] = mapped_column(ForeignKey("universities.id", ondelete="CASCADE"), unique=True, nullable=False, index=True)
    plan_code: Mapped[str] = mapped_column(String(32), default="enterprise")  # free | professional | enterprise
    status: Mapped[str] = mapped_column(String(24), default="active")  # active | trial | suspended | cancelled
    max_courses: Mapped[int] = mapped_column(Integer, default=500)
    max_users: Mapped[int] = mapped_column(Integer, default=5000)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)


class SupportTicket(Base):
    __tablename__ = "support_tickets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    university_id: Mapped[int] = mapped_column(ForeignKey("universities.id", ondelete="CASCADE"), nullable=False, index=True)
    created_by_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    subject: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[str] = mapped_column(String(32), default="general")
    priority: Mapped[str] = mapped_column(String(16), default="normal")
    status: Mapped[str] = mapped_column(String(24), default="open", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
