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


REQUIRED_COLUMNS: Dict[str, List[str]] = {
    "cohorts.csv": ["cohort_id", "cohort_name", "size", "department"],
    "rooms.csv": ["room_id", "room_name", "capacity", "is_lab", "building"],
    "faculty.csv": ["faculty_id", "name", "department", "max_hours_per_week", "available_days"],
    "timeslots.csv": ["timeslot_id", "day", "start_time", "end_time", "slot_index"],
    "courses.csv": ["course_id", "course_name", "cohort_id", "faculty_id", "credits", "requires_lab"],
}

VALID_BOOL_VALUES = {"true", "false", "1", "0", "yes", "no"}


class DatasetValidationError(ValueError):
    """Raised when a timetable dataset fails schema, uniqueness, or integrity validation."""

    def __init__(self, errors: List[str]):
        self.errors = list(errors)
        summary = "Dataset validation failed:\n- " + "\n- ".join(self.errors)
        super().__init__(summary)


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
        self.load_errors: List[str] = []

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

    def load_dataset(self, strict: bool = False) -> TimetableDataset:
        self.load_errors = []
        cohorts = self._load_cohorts()
        rooms = self._load_rooms()
        faculty = self._load_faculty()
        timeslots = self._load_timeslots()
        courses = self._load_courses()

        dataset = TimetableDataset(
            cohorts=cohorts,
            rooms=rooms,
            faculty=faculty,
            timeslots=timeslots,
            courses=courses
        )
        if strict:
            all_errors = self.validate_dataset(dataset)
            if all_errors:
                raise DatasetValidationError(all_errors)
        return dataset

    def validate_directory(self) -> List[str]:
        """Strictly validates all 5 CSV files in self.data_dir without falling back to defaults."""
        self.load_errors = []
        missing_files = []
        for fname in REQUIRED_COLUMNS:
            fpath = os.path.join(self.data_dir, fname)
            if fname == "timeslots.csv" and not os.path.exists(fpath):
                alt = os.path.join(self.data_dir, "time_slots.csv")
                if not os.path.exists(alt):
                    missing_files.append(fname)
            elif not os.path.exists(fpath):
                missing_files.append(fname)

        if missing_files:
            return [f"Missing required dataset file(s) in '{self.data_dir}': {', '.join(missing_files)}."]

        dataset = self.load_dataset(strict=False)
        return self.validate_dataset(dataset)

    @classmethod
    def from_csv_strings(
        cls,
        cohorts_csv: str,
        rooms_csv: str,
        faculty_csv: str,
        timeslots_csv: str,
        courses_csv: str,
        strict: bool = True,
    ) -> TimetableDataset:
        """Parses uploaded CSV text payloads into a TimetableDataset."""
        parse_errors: List[str] = []
        cohorts = cls._parse_cohorts_reader(csv.DictReader(io.StringIO(cohorts_csv.strip())), parse_errors)
        rooms = cls._parse_rooms_reader(csv.DictReader(io.StringIO(rooms_csv.strip())), parse_errors)
        faculty = cls._parse_faculty_reader(csv.DictReader(io.StringIO(faculty_csv.strip())), parse_errors)
        timeslots = cls._parse_timeslots_reader(csv.DictReader(io.StringIO(timeslots_csv.strip())), parse_errors)
        courses = cls._parse_courses_reader(csv.DictReader(io.StringIO(courses_csv.strip())), parse_errors)
        if strict and parse_errors:
            raise DatasetValidationError(parse_errors)
        return TimetableDataset(
            cohorts=cohorts,
            rooms=rooms,
            faculty=faculty,
            timeslots=timeslots,
            courses=courses,
        )

    @staticmethod
    def _check_required_columns(reader: csv.DictReader, source_name: str, errors: List[str]) -> bool:
        required = REQUIRED_COLUMNS[source_name]
        if not reader.fieldnames:
            errors.append(f"Missing header row in {source_name}; required fields: {', '.join(required)}.")
            return False
        cleaned_headers = [h.strip() for h in reader.fieldnames if h is not None]
        missing = [col for col in required if col not in cleaned_headers]
        if missing:
            errors.append(f"Missing required field(s) in {source_name}: {', '.join(missing)}.")
            return False
        return True

    @staticmethod
    def _require_text(row: dict, field: str, source_name: str, row_num: int, errors: List[str]) -> str:
        val = (row.get(field) or "").strip()
        if not val:
            errors.append(f"Empty mandatory value for '{field}' in {source_name} at row {row_num}.")
        return val

    @staticmethod
    def _require_int(row: dict, field: str, source_name: str, row_num: int, errors: List[str], default: int = 0) -> int:
        raw = (row.get(field) or "").strip()
        if not raw:
            errors.append(f"Empty mandatory value for '{field}' in {source_name} at row {row_num}.")
            return default
        try:
            return int(raw)
        except ValueError:
            errors.append(f"Invalid integer value '{raw}' for '{field}' in {source_name} at row {row_num}.")
            return default

    @staticmethod
    def _require_bool(row: dict, field: str, source_name: str, row_num: int, errors: List[str]) -> bool:
        raw = (row.get(field) or "").strip().lower()
        if not raw:
            errors.append(f"Empty mandatory value for '{field}' in {source_name} at row {row_num}.")
            return False
        if raw not in VALID_BOOL_VALUES:
            errors.append(f"Invalid boolean value '{raw}' for '{field}' in {source_name} at row {row_num}.")
            return False
        return raw in ("true", "1", "yes")

    @classmethod
    def _parse_cohorts_reader(cls, reader: csv.DictReader, errors: Optional[List[str]] = None) -> dict[str, Cohort]:
        err_list = errors if errors is not None else []
        if not cls._check_required_columns(reader, "cohorts.csv", err_list):
            return {}
        cohorts: dict[str, Cohort] = {}
        for row_num, row in enumerate(reader, start=2):
            cid = cls._require_text(row, "cohort_id", "cohorts.csv", row_num, err_list)
            cname = cls._require_text(row, "cohort_name", "cohorts.csv", row_num, err_list)
            size = cls._require_int(row, "size", "cohorts.csv", row_num, err_list, default=0)
            dept = cls._require_text(row, "department", "cohorts.csv", row_num, err_list)
            if cid and cid in cohorts:
                err_list.append(f"Duplicate cohort_id '{cid}' in cohorts.csv at row {row_num}.")
                continue
            if cid:
                cohorts[cid] = Cohort(
                    cohort_id=cid,
                    cohort_name=cname,
                    size=size,
                    department=dept
                )
        return cohorts

    @classmethod
    def _parse_rooms_reader(cls, reader: csv.DictReader, errors: Optional[List[str]] = None) -> dict[str, Room]:
        err_list = errors if errors is not None else []
        if not cls._check_required_columns(reader, "rooms.csv", err_list):
            return {}
        rooms: dict[str, Room] = {}
        for row_num, row in enumerate(reader, start=2):
            rid = cls._require_text(row, "room_id", "rooms.csv", row_num, err_list)
            rname = cls._require_text(row, "room_name", "rooms.csv", row_num, err_list)
            capacity = cls._require_int(row, "capacity", "rooms.csv", row_num, err_list, default=0)
            is_lab = cls._require_bool(row, "is_lab", "rooms.csv", row_num, err_list)
            building = cls._require_text(row, "building", "rooms.csv", row_num, err_list)
            if rid and rid in rooms:
                err_list.append(f"Duplicate room_id '{rid}' in rooms.csv at row {row_num}.")
                continue
            if rid:
                rooms[rid] = Room(
                    room_id=rid,
                    room_name=rname,
                    capacity=capacity,
                    is_lab=is_lab,
                    building=building
                )
        return rooms

    @classmethod
    def _parse_faculty_reader(cls, reader: csv.DictReader, errors: Optional[List[str]] = None) -> dict[str, Faculty]:
        err_list = errors if errors is not None else []
        if not cls._check_required_columns(reader, "faculty.csv", err_list):
            return {}
        faculty: dict[str, Faculty] = {}
        for row_num, row in enumerate(reader, start=2):
            fid = cls._require_text(row, "faculty_id", "faculty.csv", row_num, err_list)
            name = cls._require_text(row, "name", "faculty.csv", row_num, err_list)
            dept = cls._require_text(row, "department", "faculty.csv", row_num, err_list)
            max_hrs = cls._require_int(row, "max_hours_per_week", "faculty.csv", row_num, err_list, default=0)
            days_raw = cls._require_text(row, "available_days", "faculty.csv", row_num, err_list)
            days = [d.strip() for d in days_raw.split(";") if d.strip()]
            if fid and fid in faculty:
                err_list.append(f"Duplicate faculty_id '{fid}' in faculty.csv at row {row_num}.")
                continue
            if fid:
                faculty[fid] = Faculty(
                    faculty_id=fid,
                    name=name,
                    department=dept,
                    max_hours_per_week=max_hrs,
                    available_days=days
                )
        return faculty

    @classmethod
    def _parse_timeslots_reader(cls, reader: csv.DictReader, errors: Optional[List[str]] = None) -> dict[str, Timeslot]:
        err_list = errors if errors is not None else []
        if not cls._check_required_columns(reader, "timeslots.csv", err_list):
            return {}
        timeslots: dict[str, Timeslot] = {}
        for row_num, row in enumerate(reader, start=2):
            tid = cls._require_text(row, "timeslot_id", "timeslots.csv", row_num, err_list)
            day = cls._require_text(row, "day", "timeslots.csv", row_num, err_list)
            start_time = cls._require_text(row, "start_time", "timeslots.csv", row_num, err_list)
            end_time = cls._require_text(row, "end_time", "timeslots.csv", row_num, err_list)
            slot_index = cls._require_int(row, "slot_index", "timeslots.csv", row_num, err_list, default=-1)
            if tid and tid in timeslots:
                err_list.append(f"Duplicate timeslot_id '{tid}' in timeslots.csv at row {row_num}.")
                continue
            if tid:
                timeslots[tid] = Timeslot(
                    timeslot_id=tid,
                    day=day,
                    start_time=start_time,
                    end_time=end_time,
                    slot_index=slot_index
                )
        return timeslots

    @classmethod
    def _parse_courses_reader(cls, reader: csv.DictReader, errors: Optional[List[str]] = None) -> dict[str, Course]:
        err_list = errors if errors is not None else []
        if not cls._check_required_columns(reader, "courses.csv", err_list):
            return {}
        courses: dict[str, Course] = {}
        for row_num, row in enumerate(reader, start=2):
            cid = cls._require_text(row, "course_id", "courses.csv", row_num, err_list)
            cname = cls._require_text(row, "course_name", "courses.csv", row_num, err_list)
            cohort_id = cls._require_text(row, "cohort_id", "courses.csv", row_num, err_list)
            faculty_id = cls._require_text(row, "faculty_id", "courses.csv", row_num, err_list)
            credits = cls._require_int(row, "credits", "courses.csv", row_num, err_list, default=0)
            req_lab = cls._require_bool(row, "requires_lab", "courses.csv", row_num, err_list)
            if cid and cid in courses:
                err_list.append(f"Duplicate course_id '{cid}' in courses.csv at row {row_num}.")
                continue
            if cid:
                courses[cid] = Course(
                    course_id=cid,
                    course_name=cname,
                    cohort_id=cohort_id,
                    faculty_id=faculty_id,
                    credits=credits,
                    requires_lab=req_lab
                )
        return courses

    def _load_cohorts(self) -> dict[str, Cohort]:
        filepath = os.path.join(self.data_dir, "cohorts.csv")
        if not os.path.exists(filepath):
            return self._fallback_cohorts()
        with open(filepath, mode="r", encoding="utf-8") as f:
            return self._parse_cohorts_reader(csv.DictReader(f), self.load_errors)

    def _load_rooms(self) -> dict[str, Room]:
        filepath = os.path.join(self.data_dir, "rooms.csv")
        if not os.path.exists(filepath):
            return self._fallback_rooms()
        with open(filepath, mode="r", encoding="utf-8") as f:
            return self._parse_rooms_reader(csv.DictReader(f), self.load_errors)

    def _load_faculty(self) -> dict[str, Faculty]:
        filepath = os.path.join(self.data_dir, "faculty.csv")
        if not os.path.exists(filepath):
            return self._fallback_faculty()
        with open(filepath, mode="r", encoding="utf-8") as f:
            return self._parse_faculty_reader(csv.DictReader(f), self.load_errors)

    def _load_timeslots(self) -> dict[str, Timeslot]:
        filepath = os.path.join(self.data_dir, "timeslots.csv")
        if not os.path.exists(filepath):
            filepath = os.path.join(self.data_dir, "time_slots.csv")
        if not os.path.exists(filepath):
            return self._fallback_timeslots()
        with open(filepath, mode="r", encoding="utf-8") as f:
            return self._parse_timeslots_reader(csv.DictReader(f), self.load_errors)

    def _load_courses(self) -> dict[str, Course]:
        filepath = os.path.join(self.data_dir, "courses.csv")
        if not os.path.exists(filepath):
            return self._fallback_courses()
        with open(filepath, mode="r", encoding="utf-8") as f:
            return self._parse_courses_reader(csv.DictReader(f), self.load_errors)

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

        errors: List[str] = list(self.load_errors)

        if not dataset.cohorts:
            errors.append("No cohorts found in dataset.")
        for cid, cohort in dataset.cohorts.items():
            if not cid:
                errors.append("Found cohort with empty cohort_id.")
            if not cohort.cohort_name or not cohort.cohort_name.strip():
                errors.append(f"Cohort '{cid}' has empty mandatory cohort_name.")
            if cohort.size <= 0:
                errors.append(f"Cohort '{cid}' has non-positive size: {cohort.size}")

        if not dataset.rooms:
            errors.append("No rooms found in dataset.")
        for rid, room in dataset.rooms.items():
            if not rid:
                errors.append("Found room with empty room_id.")
            if not room.room_name or not room.room_name.strip():
                errors.append(f"Room '{rid}' has empty mandatory room_name.")
            if room.capacity <= 0:
                errors.append(f"Room '{rid}' has non-positive capacity: {room.capacity}")

        timeslot_days = {ts.day for ts in dataset.timeslots.values() if ts.day}

        if not dataset.faculty:
            errors.append("No faculty found in dataset.")
        for fid, faculty in dataset.faculty.items():
            if not fid:
                errors.append("Found faculty with empty faculty_id.")
            if not faculty.name or not faculty.name.strip():
                errors.append(f"Faculty '{fid}' has empty mandatory name.")
            if faculty.max_hours_per_week <= 0:
                errors.append(f"Faculty '{fid}' has non-positive max_hours_per_week: {faculty.max_hours_per_week}")
            if not faculty.available_days:
                errors.append(f"Faculty '{fid}' has no available days configured.")
            elif timeslot_days and not any(d in timeslot_days for d in faculty.available_days):
                errors.append(
                    f"Faculty '{fid}' available_days ({', '.join(faculty.available_days)}) "
                    f"do not match any scheduled timeslot day ({', '.join(sorted(timeslot_days))})."
                )

        if not dataset.timeslots:
            errors.append("No timeslots found in dataset.")
        for tid, ts in dataset.timeslots.items():
            if not tid:
                errors.append("Found timeslot with empty timeslot_id.")
            if not ts.day or not ts.day.strip():
                errors.append(f"Timeslot '{tid}' has empty mandatory day.")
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
            if not course.course_name or not course.course_name.strip():
                errors.append(f"Course '{cid}' has empty mandatory course_name.")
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
