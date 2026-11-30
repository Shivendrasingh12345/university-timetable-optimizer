import pytest
from fastapi.testclient import TestClient

from backend.app.database.data_loader import DataLoader
from backend.app.main import app
from backend.app.models.timetable_models import (
    Assignment,
    Cohort,
    Course,
    Faculty,
    Room,
    Timeslot,
    TimetableDataset,
)
from backend.app.services.baseline_scheduler import BaselineScheduler
from backend.app.services.fitness import (
    evaluate_detailed_fitness,
    evaluate_hard_constraints,
    evaluate_soft_constraints,
)
from backend.app.services.genetic_algorithm import GeneticAlgorithmScheduler


@pytest.fixture
def multi_obj_dataset():
    cohorts = {
        "C1": Cohort("C1", "Batch 1", 40, "CS"),
        "C2": Cohort("C2", "Batch 2", 40, "CS"),
    }
    rooms = {
        "R_FIT": Room("R_FIT", "Room 45", 45, False, "Main"),
        "R_HUGE": Room("R_HUGE", "Auditorium 120", 120, False, "Main"),
        "LAB1": Room("LAB1", "Lab 1", 45, True, "Tech"),
    }
    faculty = {
        "F1": Faculty("F1", "Dr. One", "CS", 6, ["Mon", "Tue", "Wed", "Thu", "Fri"]),
    }
    timeslots = {
        "MON_1": Timeslot("MON_1", "Mon", "09:00", "10:00", 0),
        "MON_2": Timeslot("MON_2", "Mon", "10:00", "11:00", 1),
        "MON_3": Timeslot("MON_3", "Mon", "11:15", "12:15", 2),
        "MON_4": Timeslot("MON_4", "Mon", "13:30", "14:30", 3),
        "TUE_1": Timeslot("TUE_1", "Tue", "09:00", "10:00", 4),
    }
    courses = {
        "CS1": Course("CS1", "Algorithms", "C1", "F1", 3, False),
        "CS2": Course("CS2", "Systems", "C2", "F1", 2, False),
    }
    return TimetableDataset(cohorts, rooms, faculty, timeslots, courses)


def test_hard_vs_soft_penalty_separation(multi_obj_dataset):
    # Clean schedule with 0 hard conflicts but soft waste (oversized room & gap)
    soft_only = [
        Assignment("A1", "CS1", "Algorithms", "C1", "F1", "R_HUGE", "MON_1", "Mon", "09:00", "10:00", False, False),
        Assignment("A2", "CS1", "Algorithms", "C1", "F1", "R_HUGE", "MON_3", "Mon", "11:15", "12:15", False, False),
    ]
    hard_and_soft = [
        Assignment("A1", "CS1", "Algorithms", "C1", "F1", "R_FIT", "MON_1", "Mon", "09:00", "10:00", False, False),
        Assignment("A2", "CS2", "Systems", "C2", "F1", "R_FIT", "MON_1", "Mon", "09:00", "10:00", False, False),
    ]

    soft_bd = evaluate_detailed_fitness(soft_only, multi_obj_dataset)
    hard_bd = evaluate_detailed_fitness(hard_and_soft, multi_obj_dataset)

    assert soft_bd.hard.violation_count == 0
    assert soft_bd.hard.total_penalty == 0.0
    assert soft_bd.soft.total_penalty > 0.0

    assert hard_bd.hard.violation_count >= 2  # room + faculty conflict
    assert hard_bd.hard.total_penalty > soft_bd.soft.total_penalty
    assert soft_bd.fitness_score > hard_bd.fitness_score


def test_soft_objectives_faculty_balance_and_capacity(multi_obj_dataset):
    # Cram 4 classes on Monday -> triggers faculty daily overload (>3/day) and imbalance
    crammed = [
        Assignment("A1", "CS1", "Algorithms", "C1", "F1", "R_HUGE", "MON_1", "Mon", "09:00", "10:00", False, False),
        Assignment("A2", "CS1", "Algorithms", "C1", "F1", "R_HUGE", "MON_2", "Mon", "10:00", "11:00", False, False),
        Assignment("A3", "CS2", "Systems", "C2", "F1", "R_HUGE", "MON_3", "Mon", "11:15", "12:15", False, False),
        Assignment("A4", "CS2", "Systems", "C2", "F1", "R_HUGE", "MON_4", "Mon", "13:30", "14:30", False, False),
    ]
    soft_res = evaluate_soft_constraints(crammed, multi_obj_dataset)
    assert soft_res.faculty_workload_balance_penalty > 0.0
    assert soft_res.room_capacity_allocation_penalty > 0.0
    assert soft_res.course_distribution_penalty > 0.0


def test_ga_seed_reproducibility_and_quality():
    ds = DataLoader(dataset_name="small").load_dataset()
    ga1 = GeneticAlgorithmScheduler(ds, population_size=30, generations=50, mutation_rate=0.05, crossover_rate=0.80, seed=42).schedule()
    ga2 = GeneticAlgorithmScheduler(ds, population_size=30, generations=50, mutation_rate=0.05, crossover_rate=0.80, seed=42).schedule()

    assert ga1.metrics.fitness_score == ga2.metrics.fitness_score
    assert ga1.metrics.hard_violations_count == 0
    assert [a.timeslot_id for a in ga1.assignments] == [a.timeslot_id for a in ga2.assignments]

    base = BaselineScheduler(ds).schedule()
    assert ga1.metrics.fitness_score >= base.metrics.fitness_score


def test_benchmark_datasets_validate():
    for name in ("small", "medium", "large"):
        loader = DataLoader(dataset_name=name)
        ds = loader.load_dataset()
        errors = loader.validate_dataset(ds)
        assert errors == [], f"Dataset {name} had validation errors: {errors}"


def test_api_m2_datasets_and_validation():
    client = TestClient(app)

    res = client.get("/api/datasets")
    assert res.status_code == 200
    payload = res.json()
    names = {d["name"] for d in payload["datasets"]}
    assert {"default", "small", "medium", "large"}.issubset(names)

    # Select medium dataset and verify /api/data updates
    sel = client.post("/api/datasets/select", json={"dataset_name": "medium"})
    assert sel.status_code == 200
    assert sel.json()["dataset_name"] == "medium"
    assert sel.json()["courses_count"] == 32

    # Invalid custom CSV payload returns 400 with validation errors
    bad_upload = client.post("/api/datasets/upload-json", json={
        "cohorts_csv": "cohort_id,cohort_name,size,department\nC1,Cohort 1,60,CS",
        "rooms_csv": "room_id,room_name,capacity,is_lab,building\nR1,Small,20,false,Main",
        "faculty_csv": "faculty_id,name,department,max_hours_per_week,available_days\nF1,Prof,CS,10,Mon",
        "timeslots_csv": "timeslot_id,day,start_time,end_time,slot_index\nM1,Mon,09:00,10:00,0",
        "courses_csv": "course_id,course_name,cohort_id,faculty_id,credits,requires_lab\nCS1,Intro,C1,F1,2,false",
    })
    assert bad_upload.status_code == 400

    # Reset back to default
    reset = client.post("/api/datasets/select", json={"dataset_name": "default"})
    assert reset.status_code == 200
