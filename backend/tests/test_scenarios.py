from pathlib import Path
from backend.app.services.scenario_generator import (
    DEFAULT_SPECS,
    generate_scenario,
    validate_scenario,
)


def test_scenario_reproducibility(tmp_path: Path):
    spec = DEFAULT_SPECS[0]
    dir1 = generate_scenario(spec, tmp_path / "run1", seed=42)
    dir2 = generate_scenario(spec, tmp_path / "run2", seed=42)
    for fname in ["cohorts.csv", "courses.csv", "faculty.csv", "rooms.csv", "timeslots.csv"]:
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


def test_invalid_scenario_detected(tmp_path: Path):
    invalid_spec = next(s for s in DEFAULT_SPECS if not s.expected_feasible)
    s_dir = generate_scenario(invalid_spec, tmp_path, seed=46)
    res = validate_scenario(s_dir)
    assert res["actual_feasible"] is False
    assert res["hard_violations"] > 0
    assert "CAPACITY_DEFICIT" in res["violation_codes"]
    assert "LAB_REQUIRED" in res["violation_codes"]
