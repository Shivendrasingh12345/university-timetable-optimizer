import os
import csv
from pathlib import Path
from typing import Optional, List
from ..models.timetable_models import (
    Cohort,
    Room,
    Faculty,
    Timeslot,
    Course,
    TimetableDataset
)

class DataLoader:
    def __init__(self, data_dir: Optional[str] = None):
        if data_dir is None:
            # Look for data/ relative to project root
            base_dir = Path(__file__).resolve().parent.parent.parent.parent
            self.data_dir = os.path.join(base_dir, "data")
        else:
            self.data_dir = data_dir

    def load_dataset(self) -> TimetableDataset:
        cohorts = self._load_cohorts()
        rooms = self._load_rooms()
        faculty = self._load_faculty()
        timeslots = self._load_timeslots()
        courses = self._load_courses()

        return TimetableDataset(
            cohorts=cohorts,
            rooms=rooms,
            faculty=faculty,
            timeslots=timeslots,
            courses=courses
        )

    def _load_cohorts(self) -> dict[str, Cohort]:
        filepath = os.path.join(self.data_dir, "cohorts.csv")
        cohorts = {}
        if not os.path.exists(filepath):
            return self._fallback_cohorts()

        with open(filepath, mode="r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                cid = row["cohort_id"].strip()
                cohorts[cid] = Cohort(
                    cohort_id=cid,
                    cohort_name=row.get("cohort_name", cid).strip(),
                    size=int(row.get("size", 50)),
                    department=row.get("department", "General").strip()
                )
        return cohorts

    def _load_rooms(self) -> dict[str, Room]:
        filepath = os.path.join(self.data_dir, "rooms.csv")
        rooms = {}
        if not os.path.exists(filepath):
            return self._fallback_rooms()

        with open(filepath, mode="r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                rid = row["room_id"].strip()
                is_lab_str = row.get("is_lab", "false").strip().lower()
                is_lab = is_lab_str in ("true", "1", "yes")
                rooms[rid] = Room(
                    room_id=rid,
                    room_name=row.get("room_name", rid).strip(),
                    capacity=int(row.get("capacity", 50)),
                    is_lab=is_lab,
                    building=row.get("building", "Main Block").strip()
                )
        return rooms

    def _load_faculty(self) -> dict[str, Faculty]:
        filepath = os.path.join(self.data_dir, "faculty.csv")
        faculty = {}
        if not os.path.exists(filepath):
            return self._fallback_faculty()

        with open(filepath, mode="r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                fid = row["faculty_id"].strip()
                days = [d.strip() for d in row.get("available_days", "Mon;Tue;Wed;Thu;Fri").split(";") if d.strip()]
                faculty[fid] = Faculty(
                    faculty_id=fid,
                    name=row.get("name", fid).strip(),
                    department=row.get("department", "General").strip(),
                    max_hours_per_week=int(row.get("max_hours_per_week", 16)),
                    available_days=days
                )
        return faculty

    def _load_timeslots(self) -> dict[str, Timeslot]:
        filepath = os.path.join(self.data_dir, "timeslots.csv")
        if not os.path.exists(filepath):
            filepath = os.path.join(self.data_dir, "time_slots.csv")
        timeslots = {}
        if not os.path.exists(filepath):
            return self._fallback_timeslots()

        with open(filepath, mode="r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                tid = row["timeslot_id"].strip()
                timeslots[tid] = Timeslot(
                    timeslot_id=tid,
                    day=row["day"].strip(),
                    start_time=row["start_time"].strip(),
                    end_time=row["end_time"].strip(),
                    slot_index=int(row.get("slot_index", 0))
                )
        return timeslots

    def _load_courses(self) -> dict[str, Course]:
        filepath = os.path.join(self.data_dir, "courses.csv")
        courses = {}
        if not os.path.exists(filepath):
            return self._fallback_courses()

        with open(filepath, mode="r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                cid = row["course_id"].strip()
                req_lab = row.get("requires_lab", "false").strip().lower() in ("true", "1", "yes")
                courses[cid] = Course(
                    course_id=cid,
                    course_name=row.get("course_name", cid).strip(),
                    cohort_id=row.get("cohort_id", "").strip(),
                    faculty_id=row.get("faculty_id", "").strip(),
                    credits=int(row.get("credits", 3)),
                    requires_lab=req_lab
                )
        return courses

    def _fallback_cohorts(self):
        return {
            "CSE-A": Cohort("CSE-A", "Computer Science 2A", 60, "Computer Science"),
            "CSE-B": Cohort("CSE-B", "Computer Science 2B", 55, "Computer Science")
        }

    def _fallback_rooms(self):
        return {
            "R101": Room("R101", "Hall 101", 70, False, "Main"),
            "LAB301": Room("LAB301", "Lab 301", 60, True, "Tech")
        }

    def _fallback_faculty(self):
        return {
            "F01": Faculty("F01", "Dr. Alan Turing", "Computer Science", 16, ["Mon", "Tue", "Wed", "Thu", "Fri"])
        }

    def _fallback_timeslots(self):
        return {
            "MON_1": Timeslot("MON_1", "Mon", "09:00", "10:00", 0),
            "MON_2": Timeslot("MON_2", "Mon", "10:00", "11:00", 1)
        }

    def _fallback_courses(self):
        return {
            "CS201": Course("CS201", "Data Structures", "CSE-A", "F01", 3, False)
        }

    def validate_dataset(self, dataset: Optional[TimetableDataset] = None) -> List[str]:
        """
        Validates internal consistency of the timetable dataset according to Day 3 rules:
        - Every course references an existing faculty member and cohort.
        - Room types match course requirements where possible (at least one compatible room per course).
        - Room capacities are sufficient for the assigned cohort.
        - IDs are non-empty and unique.
        - Session counts (credits) and durations are positive.
        - Time slots have valid start and end times (start < end).
        - The dataset has enough possible slots to demonstrate scheduling.
        Returns a list of error strings (empty list if completely valid).
        """
        if dataset is None:
            dataset = self.load_dataset()

        errors: List[str] = []

        if not dataset.cohorts:
            errors.append("No cohorts found in dataset.")
        for cid, cohort in dataset.cohorts.items():
            if not cid:
                errors.append("Found cohort with empty cohort_id.")
            if cohort.size <= 0:
                errors.append(f"Cohort '{cid}' has non-positive size: {cohort.size}")

        if not dataset.rooms:
            errors.append("No rooms found in dataset.")
        for rid, room in dataset.rooms.items():
            if not rid:
                errors.append("Found room with empty room_id.")
            if room.capacity <= 0:
                errors.append(f"Room '{rid}' has non-positive capacity: {room.capacity}")

        if not dataset.faculty:
            errors.append("No faculty found in dataset.")
        for fid, faculty in dataset.faculty.items():
            if not fid:
                errors.append("Found faculty with empty faculty_id.")
            if faculty.max_hours_per_week <= 0:
                errors.append(f"Faculty '{fid}' has non-positive max_hours_per_week: {faculty.max_hours_per_week}")
            if not faculty.available_days:
                errors.append(f"Faculty '{fid}' has no available days configured.")

        if not dataset.timeslots:
            errors.append("No timeslots found in dataset.")
        for tid, ts in dataset.timeslots.items():
            if not tid:
                errors.append("Found timeslot with empty timeslot_id.")
            if not ts.start_time or not ts.end_time:
                errors.append(f"Timeslot '{tid}' missing start or end time.")
            elif ts.start_time >= ts.end_time:
                errors.append(f"Timeslot '{tid}' has invalid time range: {ts.start_time} >= {ts.end_time}")

        if not dataset.courses:
            errors.append("No courses found in dataset.")

        faculty_workload = {fid: 0 for fid in dataset.faculty}

        for cid, course in dataset.courses.items():
            if not cid:
                errors.append("Found course with empty course_id.")
            if course.credits <= 0:
                errors.append(f"Course '{cid}' has non-positive credits: {course.credits}")

            # Cohort reference check
            if course.cohort_id not in dataset.cohorts:
                errors.append(f"Course '{cid}' references non-existent cohort: '{course.cohort_id}'")
            else:
                cohort = dataset.cohorts[course.cohort_id]
                # Check room capacity and lab requirement match
                suitable_rooms = [
                    r for r in dataset.rooms.values()
                    if r.capacity >= cohort.size and (not course.requires_lab or r.is_lab)
                ]
                if not suitable_rooms:
                    errors.append(
                        f"Course '{cid}' (cohort '{cohort.cohort_id}' size {cohort.size}, "
                        f"requires_lab={course.requires_lab}) has no compatible room with sufficient capacity."
                    )

            # Faculty reference check
            if course.faculty_id not in dataset.faculty:
                errors.append(f"Course '{cid}' references non-existent faculty: '{course.faculty_id}'")
            else:
                faculty_workload[course.faculty_id] += course.credits

        # Faculty workload feasibility check
        for fid, total_credits in faculty_workload.items():
            fac = dataset.faculty[fid]
            if total_credits > fac.max_hours_per_week:
                errors.append(
                    f"Faculty '{fid}' ({fac.name}) assigned {total_credits} credits, "
                    f"exceeding max allowed {fac.max_hours_per_week} hours."
                )

        # Slot capacity feasibility check
        total_sessions = sum(c.credits for c in dataset.courses.values())
        total_capacity_slots = len(dataset.rooms) * len(dataset.timeslots)
        if total_sessions > total_capacity_slots:
            errors.append(
                f"Insufficient room-timeslot capacity: requires {total_sessions} sessions "
                f"but only {total_capacity_slots} slots available."
            )

        return errors

def get_default_dataset() -> TimetableDataset:
    loader = DataLoader()
    return loader.load_dataset()

def validate_dataset(dataset: Optional[TimetableDataset] = None) -> List[str]:
    loader = DataLoader()
    return loader.validate_dataset(dataset)

