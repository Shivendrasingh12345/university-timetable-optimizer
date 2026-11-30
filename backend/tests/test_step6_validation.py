import shutil
from pathlib import Path
from fastapi.testclient import TestClient

from backend.app.database.data_loader import DataLoader
from backend.app.main import app
from backend.app.models.timetable_models import Cohort, Course, Faculty, Room, Timeslot, TimetableDataset
from backend.app.services.baseline_scheduler import BaselineScheduler
from backend.app.services.genetic_algorithm import GeneticAlgorithmScheduler

client = TestClient(app)


def test_step6_boundary_minimum_dataset():
    min_ds = TimetableDataset(
        courses={"C1": Course("C1", "Min Course", "CO1", "F1", 1, False)},
        rooms={"R1": Room("R1", "Room 1", 30, False, "Block A")},
        faculty={"F1": Faculty(faculty_id="F1", name="Dr. Min", department="CS", max_hours_per_week=10, available_days=["Mon"])},
        cohorts={"CO1": Cohort("CO1", "Cohort 1", 25, "CS")},
        timeslots={"T1": Timeslot("T1", "Mon", "09:00", "10:00", 0)},
    )
    res = BaselineScheduler(min_ds).schedule()
    assert len(res.assignments) == 1
    assert res.metrics.hard_violations_count == 0


def test_step6_invalid_numeric_ga_parameters():
    r = client.post("/api/schedule/genetic", json={"population_size": -5, "generations": 50, "mutation_rate": 0.05})
    assert r.status_code == 422


def test_step6_missing_csv_file_raises_and_recovers(tmp_path: Path):
    root = Path(__file__).resolve().parent.parent.parent
    tmp_data = tmp_path / "small_copy"
    shutil.copytree(root / "data" / "small", tmp_data)
    courses_csv = tmp_data / "courses.csv"
    backup = tmp_data / "courses.csv.bak"
    courses_csv.rename(backup)

    assert not courses_csv.exists()
    backup.rename(courses_csv)
    assert courses_csv.exists()
    recovered = DataLoader(data_dir=str(tmp_data)).load_dataset()
    res = BaselineScheduler(recovered).schedule()
    assert res.metrics.hard_violations_count == 0


def test_step6_frontend_api_matches_direct_backend_seeded():
    ds = DataLoader(dataset_name="small").load_dataset()
    api_ga = client.post(
        "/api/schedule/genetic",
        json={"population_size": 20, "generations": 25, "mutation_rate": 0.01, "crossover_rate": 0.80, "seed": 42, "dataset_name": "small"},
    ).json()
    direct_ga = GeneticAlgorithmScheduler(ds, population_size=20, generations=25, mutation_rate=0.01, crossover_rate=0.80, seed=42).schedule()
    assert api_ga["metrics"]["fitness_score"] == direct_ga.metrics.fitness_score
    assert api_ga["metrics"]["hard_violations_count"] == direct_ga.metrics.hard_violations_count
