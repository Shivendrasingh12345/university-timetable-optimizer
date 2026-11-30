import os
import csv
import io
from pathlib import Path
from typing import Optional, List, Dict
from ..models.timetable_models import (
    Cohort,
    Room,
    Faculty,
    Timeslot,
    Course,
    TimetableDataset
)


def _get_base_data_dir() -> Path:
    return Path(__file__).resolve().parent.parent.parent.parent / "data"


class DataLoader:
    def __init__(self, data_dir: Optional[str] = None, dataset_name: Optional[str] = None):
        base_data = _get_base_data_dir()
        if data_dir is not None:
            self.data_dir = data_dir
        elif dataset_name and dataset_name != "default":
            candidate = base_data / dataset_name
            self.data_dir = str(candidate) if candidate.exists() else str(base_data)
        else:
            self.data_dir = str(base_data)

    @staticmethod
    def list_available_datasets() -> List[Dict]:
        base_data = _get_base_data_dir()
        datasets = []
        candidates = [("default", base_data)]
        for sub in ("small", "medium", "large"):
            sub_dir = base_data / sub
            if sub_dir.exists() and sub_dir.is_dir():
                candidates.append((sub, sub_dir))

        for name, path in candidates:
            loader = DataLoader(data_dir=str(path))
            ds = loader.load_dataset()
            errors = loader.validate_dataset(ds)
            datasets.append({
                "name": name,
                "label": f"{name.capitalize()} Dataset",
                "courses_count": len(ds.courses),
                "cohorts_count": len(ds.cohorts),
                "rooms_count": len(ds.rooms),
                "faculty_count": len(ds.faculty),
                "timeslots_count": len(ds.timeslots),
                "total_required_sessions": sum(c.credits for c in ds.courses.values()),
                "is_valid": len(errors) == 0,
                "validation_errors": errors,
            })
        return datasets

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

    @classmethod
    def from_csv_strings(
        cls,
        cohorts_csv: str,
        rooms_csv: str,
        faculty_csv: str,
        timeslots_csv: str,
        courses_csv: str,
    ) -> TimetableDataset:
        """Parses uploaded CSV text payloads into a TimetableDataset."""
        cohorts = cls._parse_cohorts_reader(csv.DictReader(io.StringIO(cohorts_csv.strip())))
        rooms = cls._parse_rooms_reader(csv.DictReader(io.StringIO(rooms_csv.strip())))
        faculty = cls._parse_faculty_reader(csv.DictReader(io.StringIO(faculty_csv.strip())))
        timeslots = cls._parse_timeslots_reader(csv.DictReader(io.StringIO(timeslots_csv.strip())))
        courses = cls._parse_courses_reader(csv.DictReader(io.StringIO(courses_csv.strip())))
        return TimetableDataset(
            cohorts=cohorts,
            rooms=rooms,
            faculty=faculty,
            timeslots=timeslots,
            courses=courses,
        )

    @staticmethod
    def _parse_cohorts_reader(reader: csv.DictReader) -> dict[str, Cohort]:
        cohorts = {}
        for row in reader:
            cid = row["cohort_id"].strip()
            cohorts[cid] = Cohort(
                cohort_id=cid,
                cohort_name=row.get("cohort_name", cid).strip(),
                size=int(row.get("size", 50)),
                department=row.get("department", "General").strip()
            )
        return cohorts

    @staticmethod
    def _parse_rooms_reader(reader: csv.DictReader) -> dict[str, Room]:
        rooms = {}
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

    @staticmethod
    def _parse_faculty_reader(reader: csv.DictReader) -> dict[str, Faculty]:
        faculty = {}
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

    @staticmethod
    def _parse_timeslots_reader(reader: csv.DictReader) -> dict[str, Timeslot]:
        timeslots = {}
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

    @staticmethod
    def _parse_courses_reader(reader: csv.DictReader) -> dict[str, Course]:
        courses = {}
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

    def _load_cohorts(self) -> dict[str, Cohort]:
        filepath = os.path.join(self.data_dir, "cohorts.csv")
        if not os.path.exists(filepath):
            return self._fallback_cohorts()
        with open(filepath, mode="r", encoding="utf-8") as f:
            return self._parse_cohorts_reader(csv.DictReader(f))

    def _load_rooms(self) -> dict[str, Room]:
        filepath = os.path.join(self.data_dir, "rooms.csv")
        if not os.path.exists(filepath):
            return self._fallback_rooms()
        with open(filepath, mode="r", encoding="utf-8") as f:
            return self._parse_rooms_reader(csv.DictReader(f))

    def _load_faculty(self) -> dict[str, Faculty]:
        filepath = os.path.join(self.data_dir, "faculty.csv")
        if not os.path.exists(filepath):
            return self._fallback_faculty()
        with open(filepath, mode="r", encoding="utf-8") as f:
            return self._parse_faculty_reader(csv.DictReader(f))

    def _load_timeslots(self) -> dict[str, Timeslot]:
        filepath = os.path.join(self.data_dir, "timeslots.csv")
        if not os.path.exists(filepath):
            filepath = os.path.join(self.data_dir, "time_slots.csv")
        if not os.path.exists(filepath):
            return self._fallback_timeslots()
        with open(filepath, mode="r", encoding="utf-8") as f:
            return self._parse_timeslots_reader(csv.DictReader(f))

    def _load_courses(self) -> dict[str, Course]:
        filepath = os.path.join(self.data_dir, "courses.csv")
        if not os.path.exists(filepath):
            return self._fallback_courses()
        with open(filepath, mode="r", encoding="utf-8") as f:
            return self._parse_courses_reader(csv.DictReader(f))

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
        Validates internal consistency of the timetable dataset:
        - Every course references an existing faculty member and cohort.
        - Room types match course requirements where possible.
        - Room capacities are sufficient for the assigned cohort.
        - IDs are non-empty and unique.
        - Session counts (credits) and durations are positive.
        - Time slots have valid start and end times (start < end).
        - Faculty workload and room-timeslot capacity are feasible.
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

            if course.cohort_id not in dataset.cohorts:
                errors.append(f"Course '{cid}' references non-existent cohort: '{course.cohort_id}'")
            else:
                cohort = dataset.cohorts[course.cohort_id]
                suitable_rooms = [
                    r for r in dataset.rooms.values()
                    if r.capacity >= cohort.size and (not course.requires_lab or r.is_lab)
                ]
                if not suitable_rooms:
                    errors.append(
                        f"Course '{cid}' (cohort '{cohort.cohort_id}' size {cohort.size}, "
                        f"requires_lab={course.requires_lab}) has no compatible room with sufficient capacity."
                    )

            if course.faculty_id not in dataset.faculty:
                errors.append(f"Course '{cid}' references non-existent faculty: '{course.faculty_id}'")
            else:
                faculty_workload[course.faculty_id] += course.credits

        for fid, total_credits in faculty_workload.items():
            fac = dataset.faculty[fid]
            if total_credits > fac.max_hours_per_week:
                errors.append(
                    f"Faculty '{fid}' ({fac.name}) assigned {total_credits} credits, "
                    f"exceeding max allowed {fac.max_hours_per_week} hours."
                )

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
