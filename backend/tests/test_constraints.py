import pytest
from backend.app.models.timetable_models import (
    Course, Room, Faculty, Cohort, Timeslot, Assignment, TimetableDataset
)
from backend.app.validators.constraint_validator import ConstraintValidator

@pytest.fixture
def sample_dataset():
    cohorts = {"C1": Cohort("C1", "Section A", 50, "CS")}
    rooms = {
        "R1": Room("R1", "Hall 1", 60, False, "B1"),
        "LAB1": Room("LAB1", "Lab 1", 60, True, "B1"),
        "SMALL_R": Room("SMALL_R", "Small Room", 30, False, "B1")
    }
    faculty = {
        "F1": Faculty("F1", "Prof A", "CS", 10, ["Mon", "Tue"])
    }
    timeslots = {
        "T1": Timeslot("T1", "Mon", "09:00", "10:00", 0),
        "T2": Timeslot("T2", "Mon", "10:00", "11:00", 1),
        "T_WED": Timeslot("T_WED", "Wed", "09:00", "10:00", 5)
    }
    courses = {
        "CS101": Course("CS101", "Intro", "C1", "F1", 1, False),
        "CS102L": Course("CS102L", "Lab", "C1", "F1", 1, True)
    }
    return TimetableDataset(cohorts, rooms, faculty, timeslots, courses)

def test_hard_constraint_room_conflict(sample_dataset):
    validator = ConstraintValidator(sample_dataset)
    # Double-book room R1 at timeslot T1
    assignments = [
        Assignment("A1", "CS101", "Intro", "C1", "F1", "R1", "T1", "Mon", "09:00", "10:00", False, False),
        Assignment("A2", "CS102", "Other", "C1", "F1", "R1", "T1", "Mon", "09:00", "10:00", False, False)
    ]
    violations, metrics = validator.validate(assignments)
    assert metrics.hard_violations_count >= 1
    assert any(v.code == "ROOM_DOUBLE_BOOKED" for v in violations)

def test_hard_constraint_lab_requirement(sample_dataset):
    validator = ConstraintValidator(sample_dataset)
    # Assign course requiring lab to non-lab room R1
    assignments = [
        Assignment("A1", "CS102L", "Lab", "C1", "F1", "R1", "T1", "Mon", "09:00", "10:00", True, False)
    ]
    violations, metrics = validator.validate(assignments)
    assert any(v.code == "LAB_REQUIRED" for v in violations)

def test_hard_constraint_capacity_deficit(sample_dataset):
    validator = ConstraintValidator(sample_dataset)
    # Assign 50-student cohort C1 to 30-capacity room SMALL_R
    assignments = [
        Assignment("A1", "CS101", "Intro", "C1", "F1", "SMALL_R", "T1", "Mon", "09:00", "10:00", False, False)
    ]
    violations, metrics = validator.validate(assignments)
    assert any(v.code == "CAPACITY_DEFICIT" for v in violations)

def test_hard_constraint_faculty_availability(sample_dataset):
    validator = ConstraintValidator(sample_dataset)
    # F1 is only available Mon, Tue. Assign on Wed (T_WED)
    assignments = [
        Assignment("A1", "CS101", "Intro", "C1", "F1", "R1", "T_WED", "Wed", "09:00", "10:00", False, False)
    ]
    violations, metrics = validator.validate(assignments)
    assert any(v.code == "FACULTY_UNAVAILABLE" for v in violations)

def test_hard_constraint_invalid_faculty_id(sample_dataset):
    validator = ConstraintValidator(sample_dataset)
    assignments = [
        Assignment("A1", "CS101", "Intro", "C1", "F_UNKNOWN", "R1", "T1", "Mon", "09:00", "10:00", False, False)
    ]
    violations, metrics = validator.validate(assignments)
    assert metrics.hard_violations_count >= 1
    assert any(v.code == "INVALID_FACULTY_ID" for v in violations)
