from pathlib import Path
from backend.app.database.data_loader import DataLoader
from backend.app.services.scenario_generator import (
    DEFAULT_SPECS,
    generate_scenario,
    validate_scenario,
)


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
    errs = DataLoader(data_dir=str(s_dir)).validate_directory()
    assert errs, "Expected DataLoader.validate_directory() to report capacity/lab errors."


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
            courses, faculty, rooms, cohorts, slots
        )
