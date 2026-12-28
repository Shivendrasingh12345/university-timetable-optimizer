"""Database seeding and validated CSV / Excel (.xlsx) dataset importer."""
from __future__ import annotations

import csv
import io
import os
import re
from typing import Any, Dict, List, Tuple

from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.models.db_models import (
    AcademicSemester,
    Classroom,
    Cohort,
    Course,
    Department,
    Faculty,
    Role,
    TimeSlot,
    University,
    User,
)
from backend.app.security.auth import hash_password

TIME_RE = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")
VALID_DAYS = {"Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"}


def _time_to_minutes(t: str) -> int:
    h, m = t.split(":")
    return int(h) * 60 + int(m)


def seed_default_data(db: Session) -> Dict[str, Any]:
    """Idempotently seed default university, department, semester, roles, and demo users."""
    # 1. Roles
    role_map: Dict[str, Role] = {}
    for role_name, desc in [
        ("super_admin", "Platform-level super administrator for multi-tenant SaaS operations"),
        ("admin", "University administrator with full scheduling and management privileges"),
        ("faculty", "Faculty member who can view schedules, manage availability, and request changes"),
        ("student", "Student who can view and export published section timetables"),
    ]:
        role = db.query(Role).filter(Role.name == role_name).first()
        if not role:
            role = Role(name=role_name, description=desc)
            db.add(role)
            db.flush()
        role_map[role_name] = role

    # 2. Default University
    uni = db.query(University).filter(University.code == "GU").first()
    if not uni:
        uni = University(
            code="GU",
            name="Galgotias University",
        )
        db.add(uni)
        db.flush()

    # 3. Default Department
    dept = (
        db.query(Department)
        .filter(Department.university_id == uni.id, Department.code == "CSE")
        .first()
    )
    if not dept:
        dept = Department(
            university_id=uni.id,
            code="CSE",
            name="Computer Science & Engineering",
        )
        db.add(dept)
        db.flush()

    # 4. Default Semester
    sem = (
        db.query(AcademicSemester)
        .filter(AcademicSemester.university_id == uni.id, AcademicSemester.code == "2026-EVEN")
        .first()
    )
    if not sem:
        sem = AcademicSemester(
            university_id=uni.id,
            code="2026-EVEN",
            name="Spring / Even Semester 2026",
            is_active=True,
        )
        db.add(sem)
        db.flush()

    # 5. Default Users (admin, faculty, student)
    default_users = [
        (
            "superadmin@unioptima.ai",
            "Platform Super Admin",
            "SuperAdmin@2026!",
            "super_admin",
            None,
            None,
        ),
        (
            settings.DEFAULT_ADMIN_EMAIL,
            "University Administrator",
            settings.DEFAULT_ADMIN_PASSWORD,
            "admin",
            None,
            None,
        ),
        (
            "faculty@galgotias.edu.in",
            "Dr. Rajesh Sharma",
            "Faculty@12345",
            "faculty",
            "F1",
            None,
        ),
        (
            "student@galgotias.edu.in",
            "Aarav Verma",
            "Student@12345",
            "student",
            None,
            "CS-3A",
        ),
    ]
    for email, full_name, password, r_name, fac_code, coh_code in default_users:
        existing = db.query(User).filter(User.email == email).first()
        if not existing:
            user = User(
                university_id=uni.id,
                role_id=role_map[r_name].id,
                email=email,
                full_name=full_name,
                password_hash=hash_password(password),
                faculty_code=fac_code,
                cohort_code=coh_code,
                is_active=True,
            )
            db.add(user)

    db.commit()
    return {
        "university_id": uni.id,
        "department_id": dept.id,
        "semester_id": sem.id,
    }


def parse_tabular_file(filename: str, content_bytes: bytes) -> List[Dict[str, Any]]:
    """Parse a CSV or Excel (.xlsx) upload into a list of row dicts."""
    lower = filename.lower()
    if lower.endswith(".csv"):
        text = content_bytes.decode("utf-8-sig")
        reader = csv.DictReader(io.StringIO(text))
        return [
            {str(k).strip(): (str(v).strip() if v is not None else "") for k, v in row.items() if k is not None}
            for row in reader
        ]
    if lower.endswith(".xlsx"):
        import openpyxl

        wb = openpyxl.load_workbook(io.BytesIO(content_bytes), read_only=True, data_only=True)
        ws = wb.active
        rows_iter = ws.iter_rows(values_only=True)
        try:
            headers = [str(h).strip() if h is not None else "" for h in next(rows_iter)]
        except StopIteration:
            return []
        result: List[Dict[str, Any]] = []
        for values in rows_iter:
            if all(v is None or str(v).strip() == "" for v in values):
                continue
            row_dict = {}
            for idx, h in enumerate(headers):
                if h:
                    val = values[idx] if idx < len(values) else ""
                    row_dict[h] = str(val).strip() if val is not None else ""
            result.append(row_dict)
        return result
    raise ValueError("Unsupported file format. Only .csv and .xlsx files are allowed.")


def validate_and_preview_upload(
    entity_type: str,
    filename: str,
    content_bytes: bytes,
    db: Session,
    university_id: int,
) -> Dict[str, Any]:
    """Validate CSV/Excel rows and return preview + detailed validation errors before saving."""
    rows = parse_tabular_file(filename, content_bytes)
    errors: List[Dict[str, Any]] = []
    valid_rows: List[Dict[str, Any]] = []
    seen_ids: set = set()

    if not rows:
        errors.append({"row": 0, "field": "file", "message": "Uploaded file contains no data rows."})
        return {"entity_type": entity_type, "total_rows": 0, "valid_count": 0, "error_count": 1, "errors": errors, "preview": []}

    if entity_type == "faculty":
        for idx, row in enumerate(rows, start=2):
            code = row.get("faculty_id") or row.get("code") or ""
            name = row.get("name") or ""
            if not code:
                errors.append({"row": idx, "field": "faculty_id", "message": "Missing faculty_id."})
                continue
            if not name:
                errors.append({"row": idx, "field": "name", "message": "Missing faculty name."})
                continue
            if code in seen_ids:
                errors.append({"row": idx, "field": "faculty_id", "message": f"Duplicate faculty_id '{code}'."})
                continue
            seen_ids.add(code)
            try:
                max_hours = float(row.get("max_hours_per_week") or 18)
                if max_hours <= 0 or max_hours > 60:
                    raise ValueError()
            except ValueError:
                errors.append({"row": idx, "field": "max_hours_per_week", "message": "Invalid max_hours_per_week (must be 1-60)."})
                continue
            valid_rows.append({
                "code": code,
                "name": name,
                "email": row.get("email") or None,
                "max_hours_per_week": max_hours,
                "max_consecutive_classes": int(row.get("max_consecutive_classes") or 3),
            })

    elif entity_type == "classrooms":
        for idx, row in enumerate(rows, start=2):
            code = row.get("room_id") or row.get("code") or ""
            name = row.get("name") or code
            if not code:
                errors.append({"row": idx, "field": "room_id", "message": "Missing room_id."})
                continue
            if code in seen_ids:
                errors.append({"row": idx, "field": "room_id", "message": f"Duplicate room_id '{code}'."})
                continue
            seen_ids.add(code)
            try:
                capacity = int(row.get("capacity") or 0)
                if capacity <= 0:
                    raise ValueError()
            except ValueError:
                errors.append({"row": idx, "field": "capacity", "message": f"Invalid room capacity '{row.get('capacity')}' (must be > 0)."})
                continue
            valid_rows.append({
                "code": code,
                "name": name,
                "room_type": row.get("room_type") or "lecture",
                "capacity": capacity,
                "building": row.get("building") or "Main Block",
            })

    elif entity_type == "cohorts":
        for idx, row in enumerate(rows, start=2):
            code = row.get("cohort_id") or row.get("code") or ""
            name = row.get("name") or code
            if not code:
                errors.append({"row": idx, "field": "cohort_id", "message": "Missing cohort_id."})
                continue
            if code in seen_ids:
                errors.append({"row": idx, "field": "cohort_id", "message": f"Duplicate cohort_id '{code}'."})
                continue
            seen_ids.add(code)
            try:
                size = int(row.get("size") or row.get("student_count") or 0)
                if size <= 0:
                    raise ValueError()
            except ValueError:
                errors.append({"row": idx, "field": "size", "message": "Invalid cohort size (must be > 0)."})
                continue
            valid_rows.append({"code": code, "name": name, "student_count": size})

    elif entity_type == "timeslots":
        parsed_slots: List[Tuple[int, str, int, int, str]] = []
        for idx, row in enumerate(rows, start=2):
            code = row.get("slot_id") or row.get("code") or ""
            day = row.get("day") or ""
            start_t = row.get("start_time") or ""
            end_t = row.get("end_time") or ""
            if not code:
                errors.append({"row": idx, "field": "slot_id", "message": "Missing slot_id."})
                continue
            if code in seen_ids:
                errors.append({"row": idx, "field": "slot_id", "message": f"Duplicate slot_id '{code}'."})
                continue
            if day not in VALID_DAYS:
                errors.append({"row": idx, "field": "day", "message": f"Invalid day '{day}'."})
                continue
            if not TIME_RE.match(start_t) or not TIME_RE.match(end_t):
                errors.append({"row": idx, "field": "time", "message": f"Invalid time format '{start_t}-{end_t}' (expected HH:MM)."})
                continue
            s_min, e_min = _time_to_minutes(start_t), _time_to_minutes(end_t)
            if e_min <= s_min:
                errors.append({"row": idx, "field": "end_time", "message": "end_time must be after start_time."})
                continue
            # Check overlap with previously parsed slots on same day
            overlap = False
            for _, p_day, p_s, p_e, p_code in parsed_slots:
                if p_day == day and s_min < p_e and p_s < e_min:
                    errors.append({
                        "row": idx,
                        "field": "time",
                        "message": f"Time slot '{code}' ({start_t}-{end_t}) overlaps with '{p_code}' on {day}.",
                    })
                    overlap = True
                    break
            if overlap:
                continue
            seen_ids.add(code)
            parsed_slots.append((idx, day, s_min, e_min, code))
            valid_rows.append({
                "code": code,
                "day": day,
                "start_time": start_t,
                "end_time": end_t,
                "duration_minutes": e_min - s_min,
                "is_lunch_break": str(row.get("is_lunch_break", "")).lower() in ("true", "1", "yes"),
            })

    elif entity_type == "courses":
        existing_faculty = {f.faculty_code for f in db.query(Faculty).filter(Faculty.university_id == university_id).all()}
        existing_cohorts = {c.cohort_code for c in db.query(Cohort).filter(Cohort.university_id == university_id).all()}
        for idx, row in enumerate(rows, start=2):
            code = row.get("course_id") or row.get("code") or ""
            name = row.get("name") or ""
            if not code or not name:
                errors.append({"row": idx, "field": "course_id", "message": "Missing course_id or name."})
                continue
            if code in seen_ids:
                errors.append({"row": idx, "field": "course_id", "message": f"Duplicate course_id '{code}'."})
                continue
            fac_code = row.get("faculty_id") or ""
            coh_code = row.get("cohort_id") or ""
            if fac_code and existing_faculty and fac_code not in existing_faculty:
                errors.append({"row": idx, "field": "faculty_id", "message": f"Unknown faculty_id '{fac_code}'."})
                continue
            if coh_code and existing_cohorts and coh_code not in existing_cohorts:
                errors.append({"row": idx, "field": "cohort_id", "message": f"Unknown cohort_id '{coh_code}'."})
                continue
            seen_ids.add(code)
            valid_rows.append({
                "code": code,
                "name": name,
                "credits": int(row.get("credits") or 3),
                "weekly_sessions": int(row.get("sessions_per_week") or row.get("weekly_sessions") or 3),
                "session_duration_minutes": int(row.get("session_duration_minutes") or 60),
                "room_type": row.get("room_type") or "lecture",
                "faculty_code": fac_code or None,
                "cohort_code": coh_code or None,
            })
    else:
        raise ValueError(f"Unsupported entity_type '{entity_type}'.")

    return {
        "entity_type": entity_type,
        "total_rows": len(rows),
        "valid_count": len(valid_rows),
        "error_count": len(errors),
        "errors": errors,
        "preview": valid_rows[:25],
        "valid_rows": valid_rows,
    }


def commit_validated_rows(
    entity_type: str,
    valid_rows: List[Dict[str, Any]],
    db: Session,
    university_id: int,
) -> int:
    """Upsert validated rows into the relational database."""
    saved = 0
    if entity_type == "faculty":
        for r in valid_rows:
            obj = db.query(Faculty).filter(Faculty.university_id == university_id, Faculty.faculty_code == r["code"]).first()
            if not obj:
                obj = Faculty(university_id=university_id, faculty_code=r["code"], name=r["name"])
                db.add(obj)
            obj.name = r["name"]
            obj.max_hours_per_week = r.get("max_hours_per_week", 18.0)
            obj.max_consecutive_classes = r.get("max_consecutive_classes", 3)
            saved += 1

    elif entity_type == "classrooms":
        for r in valid_rows:
            obj = db.query(Classroom).filter(Classroom.university_id == university_id, Classroom.room_code == r["code"]).first()
            if not obj:
                obj = Classroom(university_id=university_id, room_code=r["code"], room_name=r["name"], capacity=r["capacity"])
                db.add(obj)
            obj.room_name = r["name"]
            obj.is_lab = str(r.get("room_type", "lecture")).lower() == "lab"
            obj.capacity = r["capacity"]
            obj.building = r.get("building", "Main Block")
            saved += 1

    elif entity_type == "cohorts":
        for r in valid_rows:
            obj = db.query(Cohort).filter(Cohort.university_id == university_id, Cohort.cohort_code == r["code"]).first()
            if not obj:
                obj = Cohort(university_id=university_id, cohort_code=r["code"], cohort_name=r["name"], size=r["student_count"])
                db.add(obj)
            obj.cohort_name = r["name"]
            obj.size = r["student_count"]
            saved += 1

    elif entity_type == "timeslots":
        for idx, r in enumerate(valid_rows, start=1):
            obj = db.query(TimeSlot).filter(TimeSlot.university_id == university_id, TimeSlot.timeslot_code == r["code"]).first()
            if not obj:
                obj = TimeSlot(
                    university_id=university_id,
                    timeslot_code=r["code"],
                    day=r["day"],
                    start_time=r["start_time"],
                    end_time=r["end_time"],
                    slot_index=idx,
                    duration_minutes=r["duration_minutes"],
                )
                db.add(obj)
            obj.day = r["day"]
            obj.start_time = r["start_time"]
            obj.end_time = r["end_time"]
            obj.duration_minutes = r["duration_minutes"]
            obj.is_lunch_break = r.get("is_lunch_break", False)
            saved += 1

    elif entity_type == "courses":
        for r in valid_rows:
            obj = db.query(Course).filter(Course.university_id == university_id, Course.course_code == r["code"]).first()
            if not obj:
                obj = Course(
                    university_id=university_id,
                    course_code=r["code"],
                    course_name=r["name"],
                    cohort_code=r.get("cohort_code") or "GENERAL",
                    faculty_code=r.get("faculty_code") or "TBA",
                )
                db.add(obj)
            obj.course_name = r["name"]
            obj.credits = r.get("credits", 3)
            obj.weekly_sessions = r.get("weekly_sessions", 3)
            obj.session_duration_minutes = r.get("session_duration_minutes", 60)
            obj.requires_lab = str(r.get("room_type", "lecture")).lower() == "lab"
            obj.faculty_code = r.get("faculty_code") or obj.faculty_code
            obj.cohort_code = r.get("cohort_code") or obj.cohort_code
            saved += 1

    db.commit()
    return saved


def import_dataset_directory_to_db(db: Session, university_id: int, dataset_dir: str) -> Dict[str, int]:
    """Import an existing CSV dataset directory into the relational DB."""
    counts: Dict[str, int] = {}
    mapping = [
        ("faculty", "faculty.csv"),
        ("classrooms", "rooms.csv"),
        ("cohorts", "cohorts.csv"),
        ("timeslots", "timeslots.csv"),
        ("courses", "courses.csv"),
    ]
    for entity_type, fname in mapping:
        fpath = os.path.join(dataset_dir, fname)
        if not os.path.exists(fpath):
            continue
        with open(fpath, "rb") as f:
            content = f.read()
        result = validate_and_preview_upload(entity_type, fname, content, db, university_id)
        counts[entity_type] = commit_validated_rows(entity_type, result["valid_rows"], db, university_id)
    return counts
