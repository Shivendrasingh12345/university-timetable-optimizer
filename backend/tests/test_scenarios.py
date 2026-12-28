from pathlib import Path
import pytest
from fastapi.testclient import TestClient

from backend.app.database.data_loader import DataLoader, DatasetValidationError
from backend.app.main import app
from backend.app.services.scenario_generator import (
    DEFAULT_SPECS,
    generate_scenario,
    validate_scenario,
)

VALID_CSV_TEMPLATE = {
    "cohorts.csv": "cohort_id,cohort_name,size,department\nC01,CSE Batch 1,40,Computer Science\nC02,CSE Batch 2,45,Computer Science\n",
    "rooms.csv": "room_id,room_name,capacity,is_lab,building\nR01,Hall 1,60,false,Academic Block\nR02,Lab 1,50,true,Tech Block\n",
    "faculty.csv": "faculty_id,name,department,max_hours_per_week,available_days\nF01,Prof. Alan Turing,Computer Science,16,Mon;Tue;Wed\nF02,Prof. Ada Lovelace,Computer Science,16,Mon;Tue;Wed\n",
    "timeslots.csv": "timeslot_id,day,start_time,end_time,slot_index\nMON_1,Mon,09:00,10:00,0\nMON_2,Mon,10:00,11:00,1\nTUE_1,Tue,09:00,10:00,2\nTUE_2,Tue,10:00,11:00,3\n",
    "courses.csv": "course_id,course_name,cohort_id,faculty_id,credits,requires_lab\nCS101,Intro to CS,C01,F01,2,false\nCS102,CS Lab,C02,F02,2,true\n",
}

INVALID_CASES = {
    "missing_required_fields": (
        {
            "courses.csv": "course_id,course_name,cohort_id,faculty_id,requires_lab\nCS101,Intro to CS,C01,F01,false\n",
            "rooms.csv": "room_id,room_name,is_lab,building\nR01,Hall 1,false,Academic Block\n",
        },
        "Missing required field(s)",
    ),
    "empty_mandatory_values": (
        {
            "cohorts.csv": "cohort_id,cohort_name,size,department\nC01,,40,Computer Science\nC02,CSE Batch 2,,Computer Science\n",
            "courses.csv": "course_id,course_name,cohort_id,faculty_id,credits,requires_lab\nCS101,,C01,F01,,false\n",
            "faculty.csv": "faculty_id,name,department,max_hours_per_week,available_days\nF01,Prof. Alan Turing,Computer Science,16,\n",
        },
        "Empty mandatory value",
    ),
    "duplicate_course_ids": (
        {
            "courses.csv": "course_id,course_name,cohort_id,faculty_id,credits,requires_lab\nCS101,Intro to CS,C01,F01,2,false\nCS101,Duplicate Course,C02,F02,2,true\n",
        },
        "Duplicate course_id 'CS101'",
    ),
    "duplicate_faculty_ids": (
        {
            "faculty.csv": "faculty_id,name,department,max_hours_per_week,available_days\nF01,Prof. Alan Turing,Computer Science,16,Mon;Tue;Wed\nF01,Prof. Duplicate,Computer Science,12,Mon;Tue\nF02,Prof. Ada Lovelace,Computer Science,16,Mon;Tue;Wed\n",
        },
        "Duplicate faculty_id 'F01'",
    ),
    "duplicate_room_ids": (
        {
            "rooms.csv": "room_id,room_name,capacity,is_lab,building\nR01,Hall 1,60,false,Academic Block\nR01,Hall Duplicate,55,false,Academic Block\nR02,Lab 1,50,true,Tech Block\n",
        },
        "Duplicate room_id 'R01'",
    ),
    "duplicate_cohort_ids": (
        {
            "cohorts.csv": "cohort_id,cohort_name,size,department\nC01,CSE Batch 1,40,Computer Science\nC01,CSE Duplicate,42,Computer Science\nC02,CSE Batch 2,45,Computer Science\n",
        },
        "Duplicate cohort_id 'C01'",
    ),
    "duplicate_timeslot_ids": (
        {
            "timeslots.csv": "timeslot_id,day,start_time,end_time,slot_index\nMON_1,Mon,09:00,10:00,0\nMON_1,Mon,10:00,11:00,1\nTUE_1,Tue,09:00,10:00,2\nTUE_2,Tue,10:00,11:00,3\n",
        },
        "Duplicate timeslot_id 'MON_1'",
    ),
    "invalid_references": (
        {
            "courses.csv": "course_id,course_name,cohort_id,faculty_id,credits,requires_lab\nCS101,Intro to CS,C99,F01,2,false\nCS102,CS Lab,C02,F99,2,true\n",
            "faculty.csv": "faculty_id,name,department,max_hours_per_week,available_days\nF01,Prof. Alan Turing,Computer Science,16,Mon;Tue;Wed\nF02,Prof. Ada Lovelace,Computer Science,16,Sat\n",
        },
        "non-existent cohort",
    ),
}


def _materialize_case(tmp_path: Path, case_name: str, overrides: dict[str, str]) -> Path:
    case_dir = tmp_path / case_name
    case_dir.mkdir(parents=True, exist_ok=True)
    for fname, default_csv in VALID_CSV_TEMPLATE.items():
        (case_dir / fname).write_text(overrides.get(fname, default_csv), encoding="utf-8")
    return case_dir


def test_scenario_reproducibility(tmp_path: Path):
    for idx, spec in enumerate(DEFAULT_SPECS):
        seed = 42 + idx
        dir1 = generate_scenario(spec, tmp_path / "run1", seed=seed)
        dir2 = generate_scenario(spec, tmp_path / "run2", seed=seed)
        for fname in ["cohorts.csv", "courses.csv", "faculty.csv", "rooms.csv", "timeslots.csv", "metadata.json"]:
            assert (dir1 / fname).read_text(encoding="utf-8") == (dir2 / fname).read_text(encoding="utf-8")


def test_feasible_scenarios_pass_validation(tmp_path: Path):
    for i, spec in enumerate(s for s in DEFAULT_SPECS if s.expected_feasible):
        s_dir = generate_scenario(spec, tmp_path, seed=42 + i)
        res = validate_scenario(s_dir)
        assert res["schema_ok"] is True
        assert res["missing_values"] == 0
        assert res["duplicates"] == 0
        assert res["actual_feasible"] is True
        assert res["hard_violations"] == 0
        assert DataLoader(data_dir=str(s_dir)).validate_directory() == []


def test_invalid_scenario_detected(tmp_path: Path):
    invalid_spec = next(s for s in DEFAULT_SPECS if not s.expected_feasible)
    s_dir = generate_scenario(invalid_spec, tmp_path, seed=46)
    res = validate_scenario(s_dir)
    assert res["actual_feasible"] is False
    assert res["hard_violations"] > 0
    assert "CAPACITY_DEFICIT" in res["violation_codes"]
    assert "LAB_REQUIRED" in res["violation_codes"]
    assert DataLoader(data_dir=str(s_dir)).validate_directory()


def test_all_three_benchmark_datasets_pass_strict_validation():
    expected_counts = {
        "small": (16, 6, 6, 4, 25),
        "medium": (32, 12, 10, 8, 30),
        "large": (60, 22, 18, 15, 35),
    }
    for name, (courses, faculty, rooms, cohorts, slots) in expected_counts.items():
        loader = DataLoader(dataset_name=name)
        assert loader.validate_directory() == []
        ds = loader.load_dataset(strict=True)
        assert (len(ds.courses), len(ds.faculty), len(ds.rooms), len(ds.cohorts), len(ds.timeslots)) == (
            courses,
            faculty,
            rooms,
            cohorts,
            slots,
        )


@pytest.mark.parametrize("case_name", list(INVALID_CASES.keys()))
def test_invalid_dataset_rejected_by_loader_and_api(tmp_path: Path, case_name: str):
    overrides, expected_msg = INVALID_CASES[case_name]
    case_dir = _materialize_case(tmp_path, case_name, overrides)

    loader = DataLoader(data_dir=str(case_dir))
    errors = loader.validate_directory()
    assert errors, f"Expected validation errors for {case_name}"
    assert expected_msg in " | ".join(errors)

    with pytest.raises(DatasetValidationError) as exc_info:
        loader.load_dataset(strict=True)
    assert expected_msg in str(exc_info.value)

    client = TestClient(app)
    payload = {
        "cohorts_csv": (case_dir / "cohorts.csv").read_text(encoding="utf-8"),
        "rooms_csv": (case_dir / "rooms.csv").read_text(encoding="utf-8"),
        "faculty_csv": (case_dir / "faculty.csv").read_text(encoding="utf-8"),
        "timeslots_csv": (case_dir / "timeslots.csv").read_text(encoding="utf-8"),
        "courses_csv": (case_dir / "courses.csv").read_text(encoding="utf-8"),
    }
    resp = client.post("/api/datasets/upload-json", json=payload)
    assert resp.status_code == 400
    assert expected_msg in resp.text
