import csv
import io
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, File, HTTPException, Query, Response, UploadFile
from pydantic import BaseModel

from ..database.data_loader import DataLoader
from ..models.timetable_models import Assignment, TimetableDataset
from ..schemas.timetable_schemas import (
    AssignmentSchema,
    BaselineRequest,
    CohortSchema,
    CompareResponse,
    ConstraintViolationSchema,
    CourseSchema,
    DatasetResponse,
    FacultySchema,
    GeneticRequest,
    RoomSchema,
    ScheduleMetricsSchema,
    ScheduleResponse,
    TimeslotSchema,
)
from ..services.baseline_scheduler import BaselineScheduler
from ..services.genetic_algorithm import GeneticAlgorithmScheduler
from ..validators.constraint_validator import ConstraintValidator

router = APIRouter(prefix="/api", tags=["Timetable"])

# In-memory session state for active dataset & latest generated schedule
active_dataset_state: Dict[str, Any] = {
    "name": "default",
    "custom_dataset": None,
}
latest_schedule: Dict[str, Any] = {"assignments": [], "dataset_name": "default"}


class SelectDatasetRequest(BaseModel):
    dataset_name: str


class UploadDatasetJsonRequest(BaseModel):
    dataset_name: str = "custom"
    cohorts_csv: str
    rooms_csv: str
    faculty_csv: str
    timeslots_csv: str
    courses_csv: str


def _resolve_dataset(dataset_name: Optional[str] = None) -> tuple[str, TimetableDataset]:
    target = dataset_name or active_dataset_state.get("name", "default")
    if target == "custom" and active_dataset_state.get("custom_dataset") is not None:
        return "custom", active_dataset_state["custom_dataset"]

    base_dir = Path(__file__).resolve().parent.parent.parent.parent / "data"
    if target != "default":
        candidate = base_dir / target
        if not candidate.exists():
            raise HTTPException(status_code=404, detail=f"Dataset '{target}' not found.")
        return target, DataLoader(dataset_name=target).load_dataset()

    return "default", DataLoader(dataset_name="default").load_dataset()


def _build_dataset_response(name: str, dataset: TimetableDataset) -> DatasetResponse:
    validation_errors = DataLoader().validate_dataset(dataset)
    total_credits = sum(c.credits for c in dataset.courses.values())

    return DatasetResponse(
        dataset_name=name,
        cohorts_count=len(dataset.cohorts),
        rooms_count=len(dataset.rooms),
        faculty_count=len(dataset.faculty),
        timeslots_count=len(dataset.timeslots),
        courses_count=len(dataset.courses),
        total_required_sessions=total_credits,
        is_valid=len(validation_errors) == 0,
        validation_errors=validation_errors,
        cohorts=[CohortSchema(**vars(c)) for c in dataset.cohorts.values()],
        rooms=[RoomSchema(**vars(r)) for r in dataset.rooms.values()],
        faculty=[
            FacultySchema(
                faculty_id=f.faculty_id,
                name=f.name,
                department=f.department,
                max_hours_per_week=f.max_hours_per_week,
                available_days=f.available_days,
            )
            for f in dataset.faculty.values()
        ],
        timeslots=[TimeslotSchema(**vars(t)) for t in dataset.timeslots.values()],
        courses=[CourseSchema(**vars(c)) for c in dataset.courses.values()],
    )


def _build_schedule_response(result, dataset_name: str = "default") -> ScheduleResponse:
    metrics = ScheduleMetricsSchema(
        total_assignments=result.metrics.total_assignments,
        scheduled_courses=result.metrics.scheduled_courses,
        total_required_sessions=result.metrics.total_required_sessions,
        hard_violations_count=result.metrics.hard_violations_count,
        soft_penalties_score=result.metrics.soft_penalties_score,
        fitness_score=result.metrics.fitness_score,
        execution_time_ms=result.metrics.execution_time_ms,
        room_utilization_pct=result.metrics.room_utilization_pct,
        faculty_conflict_count=result.metrics.faculty_conflict_count,
        room_conflict_count=result.metrics.room_conflict_count,
        cohort_conflict_count=result.metrics.cohort_conflict_count,
        soft_violations_count=result.metrics.soft_violations_count,
        hard_penalty_score=result.metrics.hard_penalty_score,
        objective_breakdown=result.metrics.objective_breakdown,
    )

    assignments = [AssignmentSchema(**vars(a)) for a in result.assignments]
    violations = [ConstraintViolationSchema(**vars(v)) for v in result.violations]

    latest_schedule["assignments"] = result.assignments
    latest_schedule["dataset_name"] = dataset_name

    return ScheduleResponse(
        success=True,
        algorithm=result.algorithm,
        metrics=metrics,
        assignments=assignments,
        violations=violations,
        convergence_history=result.convergence_history,
    )


@router.get("/datasets")
def list_datasets():
    """List built-in datasets and active dataset metadata."""
    datasets = DataLoader.list_available_datasets()
    if active_dataset_state.get("custom_dataset") is not None:
        custom_ds = active_dataset_state["custom_dataset"]
        errors = DataLoader().validate_dataset(custom_ds)
        datasets.append({
            "name": "custom",
            "label": "Custom Uploaded Dataset",
            "courses_count": len(custom_ds.courses),
            "cohorts_count": len(custom_ds.cohorts),
            "rooms_count": len(custom_ds.rooms),
            "faculty_count": len(custom_ds.faculty),
            "timeslots_count": len(custom_ds.timeslots),
            "total_required_sessions": sum(c.credits for c in custom_ds.courses.values()),
            "is_valid": len(errors) == 0,
            "validation_errors": errors,
        })
    return {
        "active_dataset": active_dataset_state.get("name", "default"),
        "datasets": datasets,
    }


@router.post("/datasets/select", response_model=DatasetResponse)
def select_dataset(request: SelectDatasetRequest):
    """Select active benchmark dataset ('default', 'small', 'medium', 'large', or 'custom')."""
    name, dataset = _resolve_dataset(request.dataset_name)
    errors = DataLoader().validate_dataset(dataset)
    if errors:
        raise HTTPException(
            status_code=400,
            detail={"message": f"Dataset '{name}' failed validation.", "errors": errors},
        )
    active_dataset_state["name"] = name
    latest_schedule["assignments"] = []
    latest_schedule["dataset_name"] = name
    return _build_dataset_response(name, dataset)


@router.post("/datasets/upload", response_model=DatasetResponse)
async def upload_dataset_files(
    cohorts: UploadFile = File(...),
    rooms: UploadFile = File(...),
    faculty: UploadFile = File(...),
    timeslots: UploadFile = File(...),
    courses: UploadFile = File(...),
):
    """Upload and validate custom CSV dataset files."""
    try:
        cohorts_csv = (await cohorts.read()).decode("utf-8")
        rooms_csv = (await rooms.read()).decode("utf-8")
        faculty_csv = (await faculty.read()).decode("utf-8")
        timeslots_csv = (await timeslots.read()).decode("utf-8")
        courses_csv = (await courses.read()).decode("utf-8")
        dataset = DataLoader.from_csv_strings(
            cohorts_csv=cohorts_csv,
            rooms_csv=rooms_csv,
            faculty_csv=faculty_csv,
            timeslots_csv=timeslots_csv,
            courses_csv=courses_csv,
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Failed to parse uploaded CSV files: {exc}") from exc

    errors = DataLoader().validate_dataset(dataset)
    if errors:
        raise HTTPException(
            status_code=400,
            detail={"message": "Uploaded dataset failed validation.", "errors": errors},
        )

    active_dataset_state["name"] = "custom"
    active_dataset_state["custom_dataset"] = dataset
    latest_schedule["assignments"] = []
    latest_schedule["dataset_name"] = "custom"
    return _build_dataset_response("custom", dataset)


@router.post("/datasets/upload-json", response_model=DatasetResponse)
def upload_dataset_json(payload: UploadDatasetJsonRequest):
    """Upload and validate custom CSV text payloads via JSON."""
    try:
        dataset = DataLoader.from_csv_strings(
            cohorts_csv=payload.cohorts_csv,
            rooms_csv=payload.rooms_csv,
            faculty_csv=payload.faculty_csv,
            timeslots_csv=payload.timeslots_csv,
            courses_csv=payload.courses_csv,
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Failed to parse CSV payload: {exc}") from exc

    errors = DataLoader().validate_dataset(dataset)
    if errors:
        raise HTTPException(
            status_code=400,
            detail={"message": "Uploaded dataset failed validation.", "errors": errors},
        )

    active_dataset_state["name"] = "custom"
    active_dataset_state["custom_dataset"] = dataset
    latest_schedule["assignments"] = []
    latest_schedule["dataset_name"] = "custom"
    return _build_dataset_response("custom", dataset)


@router.get("/data", response_model=DatasetResponse)
def get_dataset(dataset: Optional[str] = Query(default=None)):
    """Retrieve the active timetable dataset (cohorts, rooms, faculty, timeslots, courses)."""
    name, ds = _resolve_dataset(dataset)
    return _build_dataset_response(name, ds)


@router.post("/schedule/baseline", response_model=ScheduleResponse)
def run_baseline_schedule(request: Optional[BaselineRequest] = None):
    """Execute the Greedy Baseline heuristic scheduler."""
    req = request or BaselineRequest()
    name, dataset = _resolve_dataset(req.dataset_name)
    errors = DataLoader().validate_dataset(dataset)
    if errors:
        raise HTTPException(status_code=400, detail={"message": "Dataset validation failed.", "errors": errors})

    scheduler = BaselineScheduler(dataset)
    result = scheduler.schedule(sort_strategy=req.sort_strategy)
    return _build_schedule_response(result, dataset_name=name)


@router.post("/schedule/genetic", response_model=ScheduleResponse)
def run_genetic_schedule(request: Optional[GeneticRequest] = None):
    """Execute the Multi-Objective Genetic Algorithm timetable optimizer."""
    req = request or GeneticRequest()
    name, dataset = _resolve_dataset(req.dataset_name)
    errors = DataLoader().validate_dataset(dataset)
    if errors:
        raise HTTPException(status_code=400, detail={"message": "Dataset validation failed.", "errors": errors})

    scheduler = GeneticAlgorithmScheduler(
        dataset=dataset,
        population_size=req.population_size,
        generations=req.generations,
        mutation_rate=req.mutation_rate,
        crossover_rate=req.crossover_rate,
        tournament_size=req.tournament_size,
        elitism_count=req.elitism_count,
        seed=req.seed,
    )
    result = scheduler.schedule()
    return _build_schedule_response(result, dataset_name=name)


@router.post("/schedule/compare", response_model=CompareResponse)
def run_comparison(request: Optional[GeneticRequest] = None):
    """Benchmark Greedy Baseline vs Multi-Objective Genetic Algorithm side-by-side."""
    req = request or GeneticRequest(population_size=50, generations=100, mutation_rate=0.05, crossover_rate=0.80)
    name, dataset = _resolve_dataset(req.dataset_name)
    errors = DataLoader().validate_dataset(dataset)
    if errors:
        raise HTTPException(status_code=400, detail={"message": "Dataset validation failed.", "errors": errors})

    base_scheduler = BaselineScheduler(dataset)
    base_result = base_scheduler.schedule(sort_strategy="degree")
    base_response = _build_schedule_response(base_result, dataset_name=name)

    ga_scheduler = GeneticAlgorithmScheduler(
        dataset=dataset,
        population_size=req.population_size,
        generations=req.generations,
        mutation_rate=req.mutation_rate,
        crossover_rate=req.crossover_rate,
        tournament_size=req.tournament_size,
        elitism_count=req.elitism_count,
        seed=req.seed,
    )
    ga_result = ga_scheduler.schedule()
    ga_response = _build_schedule_response(ga_result, dataset_name=name)

    fitness_diff = ga_response.metrics.fitness_score - base_response.metrics.fitness_score
    hard_diff = base_response.metrics.hard_violations_count - ga_response.metrics.hard_violations_count
    soft_diff = base_response.metrics.soft_penalties_score - ga_response.metrics.soft_penalties_score

    summary = {
        "dataset_name": name,
        "winner": "Genetic Algorithm" if ga_response.metrics.fitness_score >= base_response.metrics.fitness_score else "Greedy Baseline",
        "fitness_improvement": round(fitness_diff, 2),
        "hard_violations_reduced": hard_diff,
        "soft_penalties_reduced": round(soft_diff, 2),
        "baseline_runtime_ms": base_response.metrics.execution_time_ms,
        "genetic_runtime_ms": ga_response.metrics.execution_time_ms,
    }

    return CompareResponse(
        baseline=base_response,
        genetic=ga_response,
        summary=summary,
    )


@router.post("/validate")
def validate_schedule(assignments: List[AssignmentSchema], dataset: Optional[str] = Query(default=None)):
    """Validate a custom or edited timetable schedule against all constraints."""
    _name, ds = _resolve_dataset(dataset)
    validator = ConstraintValidator(ds)
    domain_assignments = [Assignment(**a.model_dump()) for a in assignments]
    violations, metrics = validator.validate(domain_assignments)

    return {
        "success": True,
        "conflict_free": metrics.hard_violations_count == 0,
        "metrics": vars(metrics),
        "violations": [vars(v) for v in violations],
    }


@router.get("/export/csv")
def export_csv():
    """Export the latest generated schedule to CSV."""
    name, dataset = _resolve_dataset(latest_schedule.get("dataset_name"))
    assignments = latest_schedule.get("assignments")
    if not assignments:
        base_result = BaselineScheduler(dataset).schedule()
        assignments = base_result.assignments

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "Assignment ID", "Course ID", "Course Name", "Cohort ID",
        "Faculty ID", "Room ID", "Timeslot ID", "Day", "Start Time", "End Time", "Lab Required"
    ])

    for a in assignments:
        writer.writerow([
            a.assignment_id, a.course_id, a.course_name, a.cohort_id,
            a.faculty_id, a.room_id, a.timeslot_id, a.day, a.start_time, a.end_time, a.requires_lab
        ])

    return Response(
        content=output.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=timetable_schedule_{name}.csv"},
    )


@router.get("/experiments")
def get_experiment_results():
    """Retrieve saved M2 GA experiment comparison results from experiments/."""
    exp_dir = Path(__file__).resolve().parent.parent.parent.parent / "experiments"
    comparison_path = exp_dir / "ga_comparison.csv"
    if not comparison_path.exists():
        return {"available": False, "comparison": [], "datasets": {}}

    def _read_csv_rows(path: Path) -> List[Dict[str, Any]]:
        if not path.exists():
            return []
        with open(path, mode="r", encoding="utf-8") as f:
            return list(csv.DictReader(f))

    return {
        "available": True,
        "comparison": _read_csv_rows(comparison_path),
        "datasets": {
            "small": _read_csv_rows(exp_dir / "small_dataset_results.csv"),
            "medium": _read_csv_rows(exp_dir / "medium_dataset_results.csv"),
            "large": _read_csv_rows(exp_dir / "large_dataset_results.csv"),
        },
    }
