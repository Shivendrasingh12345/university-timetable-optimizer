"""
Unit Test Suite: Core Optimization, Constraint Validation, Repair, Dataset Validation & Analytics.
Covers normal, boundary, and invalid-input cases.
"""

import pytest

from backend.app.database.data_loader import DataLoader
from backend.app.models.timetable_models import (
    Assignment,
    Cohort,
    Course,
    Faculty,
    Room,
    Timeslot,
    TimetableDataset,
)
from backend.app.services.analytics import compute_timetable_analytics
from backend.app.services.baseline_scheduler import BaselineScheduler
from backend.app.services.constraint_repair import ConstraintRepairer
from backend.app.services.fitness import (
    evaluate_detailed_fitness,
    evaluate_hard_constraints,
    penalty_to_fitness,
)
from backend.app.services.genetic_algorithm import GeneticAlgorithmScheduler
from backend.app.validators.constraint_validator import ConstraintValidator


def _make_dataset(room_cap=60, cohort_size=40, faculty_days=None, num_slots=6):
    f_days = faculty_days if faculty_days is not None else ["Mon", "Tue", "Wed"]
    cohorts = {"C1": Cohort("C1", "CS-A", cohort_size, "CS")}
    rooms = {
        "R1": Room("R1", "Room 101", room_cap, False, "Main"),
        "L1": Room("L1", "Lab 1", room_cap, True, "Tech"),
    }
    faculty = {"F1": Faculty("F1", "Dr. One", "CS", 10, list(f_days))}
    days = ["Mon", "Tue", "Wed"]
    timeslots = {
        f"T{i+1}": Timeslot(f"T{i+1}", days[i % len(days)], f"{9 + i // 3:02d}:00", f"{10 + i // 3:02d}:00", i)
        for i in range(num_slots)
    }
    courses = {
        "CS1": Course("CS1", "Algorithms", "C1", "F1", 2, False),
        "CS2L": Course("CS2L", "Algorithms Lab", "C1", "F1", 1, True),
    }
    return TimetableDataset(cohorts, rooms, faculty, timeslots, courses)


def test_unit_greedy_normal_and_empty_dataset():
    ds = _make_dataset()
    res = BaselineScheduler(ds).schedule(sort_strategy="degree")
    assert len(res.assignments) == 3
    assert res.metrics.hard_violations_count == 0
    assert res.metrics.fitness_score > 500.0

    # Boundary: empty dataset
    empty_ds = TimetableDataset({}, {}, {}, {}, {})
    empty_res = BaselineScheduler(empty_ds).schedule()
    assert empty_res.assignments == []
    assert empty_res.metrics.hard_violations_count == 0


def test_unit_genetic_normal_boundary_and_invalid_selection():
    ds = _make_dataset()
    ga = GeneticAlgorithmScheduler(ds, population_size=12, generations=10, seed=42, selection_strategy="tournament")
    res = ga.schedule()
    assert len(res.assignments) == 3
    assert res.metrics.hard_violations_count == 0

    ga_roulette = GeneticAlgorithmScheduler(ds, population_size=12, generations=10, seed=42, selection_strategy="roulette")
    res_r = ga_roulette.schedule()
    assert len(res_r.assignments) == 3

    # Boundary: empty dataset
    empty_ga = GeneticAlgorithmScheduler(TimetableDataset({}, {}, {}, {}, {}), population_size=4, generations=3, seed=1)
    assert empty_ga.schedule().assignments == []

    # Invalid selection strategy
    with pytest.raises(ValueError):
        GeneticAlgorithmScheduler(ds, selection_strategy="unknown")


def test_unit_duplicate_class_faculty_room_cohort_conflicts():
    ds = _make_dataset()
    validator = ConstraintValidator(ds)
    # Exact duplicate class assignment at same room & timeslot triggers room, faculty, and cohort conflicts
    dup = [
        Assignment("A1", "CS1", "Algorithms", "C1", "F1", "R1", "T1", "Mon", "09:00", "10:00", False, False),
        Assignment("A2", "CS1", "Algorithms", "C1", "F1", "R1", "T1", "Mon", "09:00", "10:00", False, False),
    ]
    violations, metrics = validator.validate(dup, check_completeness=True)
    codes = {v.code for v in violations}
    assert "ROOM_DOUBLE_BOOKED" in codes
    assert "FACULTY_DOUBLE_BOOKED" in codes
    assert "COHORT_DOUBLE_BOOKED" in codes
    assert "MISSING_REQUIRED_SESSIONS" in codes
    assert metrics.hard_violations_count >= 4


def test_unit_capacity_availability_and_unscheduled_detection():
    ds = _make_dataset(room_cap=20, cohort_size=50, faculty_days=["Mon"])
    validator = ConstraintValidator(ds)
    # Assign on Tuesday (faculty unavailable) in undersized room, missing 2 sessions
    bad = [
        Assignment("A1", "CS1", "Algorithms", "C1", "F1", "R1", "T2", "Tue", "09:00", "10:00", False, False),
    ]
    violations, metrics = validator.validate(bad, check_completeness=True)
    codes = {v.code for v in violations}
    assert "CAPACITY_DEFICIT" in codes
    assert "FACULTY_UNAVAILABLE" in codes
    assert "MISSING_REQUIRED_SESSIONS" in codes
    assert metrics.fitness_score < 500.0

    analytics = compute_timetable_analytics("unit", ds, bad, None, [])
    assert analytics["unscheduled_analytics"]["total_unscheduled_sessions"] == 2
    assert len(analytics["unscheduled_analytics"]["courses"]) == 2


def test_unit_dataset_validation_errors():
    loader = DataLoader()
    # Invalid dataset: cohort size 100 > room cap 20, missing lab
    bad_ds = _make_dataset(room_cap=20, cohort_size=100)
    errors = loader.validate_dataset(bad_ds)
    assert len(errors) > 0

    # Valid built-in dataset
    good_ds = DataLoader(dataset_name="small").load_dataset()
    assert loader.validate_dataset(good_ds) == []


def test_unit_repair_and_feasibility_fitness_boundary():
    ds = _make_dataset()
    broken = [
        Assignment("A1", "CS1", "Algorithms", "C1", "F1", "R1", "T1", "Mon", "09:00", "10:00", False, False),
        Assignment("A2", "CS1", "Algorithms", "C1", "F1", "R1", "T1", "Mon", "09:00", "10:00", False, False),
    ]
    repaired, stats = ConstraintRepairer(ds).repair_assignments(broken, restore_missing_sessions=True)
    assert stats.missing_sessions_restored == 1
    assert stats.fully_repaired is True
    assert len(repaired) == 3

    assert penalty_to_fitness(5000.0, hard_violations=0, soft_penalty=5000.0) > 500.0
    assert penalty_to_fitness(200.0, hard_violations=1, hard_penalty=200.0, soft_penalty=0.0) < 500.0
