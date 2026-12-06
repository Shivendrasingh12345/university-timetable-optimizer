"""Step 2 invalid-data validation tests covering schema, mandatory fields, duplicates, and references."""

from pathlib import Path
import pytest
from fastapi.testclient import TestClient

from backend.app.database.data_loader import DataLoader, DatasetValidationError
from backend.app.main import app


FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures" / "invalid_datasets"


def _read_fixture_payload(case_dir: Path) -> dict[str, str]:
    return {
        "cohorts_csv": (case_dir / "cohorts.csv").read_text(encoding="utf-8"),
        "rooms_csv": (case_dir / "rooms.csv").read_text(encoding="utf-8"),
        "faculty_csv": (case_dir / "faculty.csv").read_text(encoding="utf-8"),
        "timeslots_csv": (case_dir / "timeslots.csv").read_text(encoding="utf-8"),
        "courses_csv": (case_dir / "courses.csv").read_text(encoding="utf-8"),
    }


def test_missing_required_fields_rejected():
    case_dir = FIXTURES_DIR / "missing_required_fields"
    loader = DataLoader(data_dir=str(case_dir))
    errors = loader.validate_directory()

    assert errors, "Expected validation errors for missing required fields."
    joined = " | ".join(errors)
    assert "Missing required field(s) in courses.csv: credits" in joined
    assert "Missing required field(s) in rooms.csv: capacity" in joined

    with pytest.raises(DatasetValidationError) as exc_info:
        loader.load_dataset(strict=True)
    assert "Missing required field(s)" in str(exc_info.value)


def test_empty_mandatory_values_rejected():
    case_dir = FIXTURES_DIR / "empty_mandatory_values"
    loader = DataLoader(data_dir=str(case_dir))
    errors = loader.validate_directory()

    assert errors, "Expected validation errors for empty mandatory values."
    joined = " | ".join(errors)
    assert "Empty mandatory value for 'cohort_name' in cohorts.csv" in joined
    assert "Empty mandatory value for 'size' in cohorts.csv" in joined
    assert "Empty mandatory value for 'course_name' in courses.csv" in joined
    assert "Empty mandatory value for 'credits' in courses.csv" in joined
    assert "Empty mandatory value for 'available_days' in faculty.csv" in joined

    with pytest.raises(DatasetValidationError) as exc_info:
        loader.load_dataset(strict=True)
    assert "Empty mandatory value" in str(exc_info.value)


def test_duplicate_course_ids_rejected():
    case_dir = FIXTURES_DIR / "duplicate_course_ids"
    loader = DataLoader(data_dir=str(case_dir))
    errors = loader.validate_directory()

    assert any("Duplicate course_id 'CS101' in courses.csv" in e for e in errors), errors
    with pytest.raises(DatasetValidationError) as exc_info:
        loader.load_dataset(strict=True)
    assert "Duplicate course_id 'CS101'" in str(exc_info.value)


def test_duplicate_faculty_ids_rejected():
    case_dir = FIXTURES_DIR / "duplicate_faculty_ids"
    loader = DataLoader(data_dir=str(case_dir))
    errors = loader.validate_directory()

    assert any("Duplicate faculty_id 'F01' in faculty.csv" in e for e in errors), errors
    with pytest.raises(DatasetValidationError) as exc_info:
        loader.load_dataset(strict=True)
    assert "Duplicate faculty_id 'F01'" in str(exc_info.value)


def test_duplicate_room_ids_rejected():
    case_dir = FIXTURES_DIR / "duplicate_room_ids"
    loader = DataLoader(data_dir=str(case_dir))
    errors = loader.validate_directory()

    assert any("Duplicate room_id 'R01' in rooms.csv" in e for e in errors), errors
    with pytest.raises(DatasetValidationError) as exc_info:
        loader.load_dataset(strict=True)
    assert "Duplicate room_id 'R01'" in str(exc_info.value)


def test_duplicate_cohort_ids_rejected():
    case_dir = FIXTURES_DIR / "duplicate_cohort_ids"
    loader = DataLoader(data_dir=str(case_dir))
    errors = loader.validate_directory()

    assert any("Duplicate cohort_id 'C01' in cohorts.csv" in e for e in errors), errors
    with pytest.raises(DatasetValidationError) as exc_info:
        loader.load_dataset(strict=True)
    assert "Duplicate cohort_id 'C01'" in str(exc_info.value)


def test_duplicate_timeslot_ids_rejected():
    case_dir = FIXTURES_DIR / "duplicate_timeslot_ids"
    loader = DataLoader(data_dir=str(case_dir))
    errors = loader.validate_directory()

    assert any("Duplicate timeslot_id 'MON_1' in timeslots.csv" in e for e in errors), errors
    with pytest.raises(DatasetValidationError) as exc_info:
        loader.load_dataset(strict=True)
    assert "Duplicate timeslot_id 'MON_1'" in str(exc_info.value)


def test_invalid_cross_dataset_references_rejected():
    case_dir = FIXTURES_DIR / "invalid_references"
    loader = DataLoader(data_dir=str(case_dir))
    errors = loader.validate_directory()

    joined = " | ".join(errors)
    assert "Course 'CS101' references non-existent cohort: 'C99'" in joined
    assert "Course 'CS102' references non-existent faculty: 'F99'" in joined
    assert "Faculty 'F02' available_days (Sat) do not match any scheduled timeslot day" in joined

    with pytest.raises(DatasetValidationError) as exc_info:
        loader.load_dataset(strict=True)
    assert "non-existent cohort" in str(exc_info.value)
    assert "non-existent faculty" in str(exc_info.value)


@pytest.mark.parametrize(
    "case_name,expected_substring",
    [
        ("missing_required_fields", "Missing required field(s)"),
        ("empty_mandatory_values", "Empty mandatory value"),
        ("duplicate_course_ids", "Duplicate course_id"),
        ("duplicate_faculty_ids", "Duplicate faculty_id"),
        ("duplicate_room_ids", "Duplicate room_id"),
        ("duplicate_cohort_ids", "Duplicate cohort_id"),
        ("duplicate_timeslot_ids", "Duplicate timeslot_id"),
        ("invalid_references", "non-existent cohort"),
    ],
)
def test_api_upload_rejects_invalid_fixtures(case_name: str, expected_substring: str):
    client = TestClient(app)
    payload = _read_fixture_payload(FIXTURES_DIR / case_name)
    resp = client.post("/api/datasets/upload-json", json=payload)

    assert resp.status_code == 400
    body = resp.text
    assert expected_substring in body
