import csv
import io
from datetime import datetime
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
    DashboardStatsSchema,
    DatasetResponse,
    FacultySchema,
    GeneticRequest,
    RepeatedExperimentRequest,
    RepeatedExperimentResponse,
    RoomSchema,
    ScheduleMetricsSchema,
    ScheduleResponse,
    TimeslotSchema,
    TimetableEntryDetailSchema,
    TimetableFilterResponse,
)
from ..services.ai_assistant import (
    answer_timetable_query,
    clear_session,
    get_or_create_session,
    validate_timetable_change,
)
from ..services.analytics import (
    compute_timetable_analytics,
    export_analytics_csv,
    export_analytics_pdf,
)
from ..services.ann_predictor import (
    FEATURE_NAMES as ANN_FEATURE_NAMES,
    TimetableANNPredictor,
    extract_schedule_features,
)
from ..services.baseline_scheduler import BaselineScheduler
from ..services.benchmark import BenchmarkConfig, run_repeated_ga_experiments
from ..services.genetic_algorithm import GeneticAlgorithmScheduler
from ..validators.constraint_validator import ConstraintValidator

router = APIRouter(prefix="/api", tags=["Timetable"])

# In-memory session state for active dataset & latest generated schedule
active_dataset_state: Dict[str, Any] = {
    "name": "default",
    "custom_dataset": None,
}
latest_schedule: Dict[str, Any] = {
    "assignments": [],
    "dataset_name": "default",
    "algorithm": None,
    "metrics": None,
    "violations": [],
}

DAY_NORMALIZE_MAP = {
    "mon": "Mon", "monday": "Mon",
    "tue": "Tue", "tuesday": "Tue",
    "wed": "Wed", "wednesday": "Wed",
    "thu": "Thu", "thursday": "Thu",
    "fri": "Fri", "friday": "Fri",
    "sat": "Sat", "saturday": "Sat",
}
ORDERED_DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]
DAY_FULL_NAMES = {
    "Mon": "Monday",
    "Tue": "Tuesday",
    "Wed": "Wednesday",
    "Thu": "Thursday",
    "Fri": "Friday",
    "Sat": "Saturday",
}


class SelectDatasetRequest(BaseModel):
    dataset_name: str


class AssistantChatRequest(BaseModel):
    message: str
    dataset_name: Optional[str] = None
    session_id: str = "default_session"
    user_role: str = "admin"
    user_faculty_id: Optional[str] = None


class AssistantConfirmRequest(BaseModel):
    session_id: str = "default_session"
    proposal_id: str
    action: str = "confirm"  # "confirm" | "cancel"
    user_role: str = "admin"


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


def _build_schedule_response(
    result,
    dataset_name: str = "default",
    repair_stats: Optional[Dict[str, Any]] = None,
) -> ScheduleResponse:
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
    latest_schedule["algorithm"] = result.algorithm
    latest_schedule["metrics"] = metrics
    latest_schedule["violations"] = violations
    latest_schedule["convergence_history"] = result.convergence_history
    latest_schedule["repair_stats"] = repair_stats

    return ScheduleResponse(
        success=True,
        algorithm=result.algorithm,
        metrics=metrics,
        assignments=assignments,
        violations=violations,
        convergence_history=result.convergence_history,
        repair_stats=repair_stats,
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
    latest_schedule["algorithm"] = None
    latest_schedule["metrics"] = None
    latest_schedule["violations"] = []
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
    latest_schedule["algorithm"] = None
    latest_schedule["metrics"] = None
    latest_schedule["violations"] = []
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
    latest_schedule["algorithm"] = None
    latest_schedule["metrics"] = None
    latest_schedule["violations"] = []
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
        selection_strategy=req.selection_strategy,
        enable_repair=req.enable_repair,
    )
    result = scheduler.schedule()
    return _build_schedule_response(
        result, dataset_name=name, repair_stats=scheduler.last_repair_stats.to_dict()
    )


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
        selection_strategy=req.selection_strategy,
        enable_repair=req.enable_repair,
    )
    ga_result = ga_scheduler.schedule()
    ga_response = _build_schedule_response(
        ga_result, dataset_name=name, repair_stats=ga_scheduler.last_repair_stats.to_dict()
    )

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


@router.post("/schedule/experiments", response_model=RepeatedExperimentResponse)
def run_repeated_experiments_endpoint(request: Optional[RepeatedExperimentRequest] = None):
    """Run seed-controlled repeated Genetic Algorithm experiments and compare against Greedy."""
    req = request or RepeatedExperimentRequest()
    name, dataset = _resolve_dataset(req.dataset_name)
    errors = DataLoader().validate_dataset(dataset)
    if errors:
        raise HTTPException(
            status_code=400,
            detail={"message": "Dataset validation failed.", "errors": errors},
        )

    cfg = BenchmarkConfig(
        dataset_name=name,
        population_size=req.population_size,
        generations=req.generations,
        mutation_rate=req.mutation_rate,
        crossover_rate=req.crossover_rate,
        elitism_count=req.elitism_count,
        tournament_size=req.tournament_size,
        selection_strategy=req.selection_strategy,
        enable_repair=req.enable_repair,
        num_runs=req.num_runs,
        base_seed=req.base_seed,
        seeds=req.seeds,
    )
    exp = run_repeated_ga_experiments(dataset, cfg)
    if exp.get("best_result") is not None:
        _build_schedule_response(
            exp["best_result"],
            dataset_name=name,
            repair_stats=exp.get("best_repair_stats"),
        )

    return RepeatedExperimentResponse(
        success=True,
        config=exp["config"],
        greedy=exp["greedy"],
        runs=exp["runs"],
        summary=exp["summary"],
        best_repair_stats=exp["best_repair_stats"],
        best_convergence_history=exp["best_convergence_history"],
    )


@router.get("/schedule/results")
def get_latest_optimization_results():
    """Retrieve the latest optimization result metrics, repair stats, and convergence history."""
    metrics = latest_schedule.get("metrics")
    if metrics is None:
        return {
            "has_result": False,
            "dataset_name": active_dataset_state.get("name", "default"),
            "algorithm": None,
            "metrics": None,
            "repair_stats": None,
            "convergence_history": [],
        }

    return {
        "has_result": True,
        "dataset_name": latest_schedule.get("dataset_name"),
        "algorithm": latest_schedule.get("algorithm"),
        "metrics": metrics.model_dump() if hasattr(metrics, "model_dump") else metrics,
        "repair_stats": latest_schedule.get("repair_stats"),
        "convergence_history": latest_schedule.get("convergence_history", []),
    }


@router.get("/schedule/violations")
def get_latest_violations():
    """Retrieve constraint violations for the latest generated schedule, split by HARD and SOFT."""
    violations = latest_schedule.get("violations") or []
    hard = [v.model_dump() if hasattr(v, "model_dump") else v for v in violations if v.violation_type == "HARD"]
    soft = [v.model_dump() if hasattr(v, "model_dump") else v for v in violations if v.violation_type == "SOFT"]
    return {
        "dataset_name": latest_schedule.get("dataset_name"),
        "algorithm": latest_schedule.get("algorithm"),
        "total_violations": len(violations),
        "hard_violations_count": len(hard),
        "soft_violations_count": len(soft),
        "hard_violations": hard,
        "soft_violations": soft,
    }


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


def _categorize_course(course_id: str, requires_lab: bool, department: str) -> str:
    if requires_lab:
        return "Lab"
    prefix = "".join(ch for ch in course_id.upper() if ch.isalpha())
    dept_lower = (department or "").lower()
    if prefix.startswith("CS") or "computer" in dept_lower or "software" in dept_lower:
        return "Computer Science"
    if prefix.startswith(("MA", "MT", "STAT")) or "math" in dept_lower:
        return "Mathematics"
    if prefix.startswith(("EC", "EE", "EL")) or "electr" in dept_lower:
        return "Electronics"
    if prefix.startswith(("ME", "CE", "PH")) or "mech" in dept_lower or "phys" in dept_lower:
        return "Engineering & Science"
    return "Core / General"


def _ensure_active_schedule(dataset_name: Optional[str] = None) -> tuple[str, TimetableDataset, List[Assignment]]:
    name, dataset = _resolve_dataset(dataset_name or latest_schedule.get("dataset_name"))
    assignments = latest_schedule.get("assignments") or []
    if not assignments or latest_schedule.get("dataset_name") != name:
        base_result = BaselineScheduler(dataset).schedule(sort_strategy="degree")
        _build_schedule_response(base_result, dataset_name=name)
        assignments = latest_schedule["assignments"]
    return name, dataset, assignments


def _validate_and_filter_assignments(
    dataset: TimetableDataset,
    assignments: List[Assignment],
    faculty_id: Optional[str] = None,
    room_id: Optional[str] = None,
    course_id: Optional[str] = None,
    cohort_id: Optional[str] = None,
    day: Optional[str] = None,
) -> tuple[List[Assignment], Dict[str, Optional[str]]]:
    normalized_day: Optional[str] = None
    if day and day.upper() != "ALL":
        normalized_day = DAY_NORMALIZE_MAP.get(day.strip().lower())
        if not normalized_day:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid day filter '{day}'. Allowed values: Mon-Sat or Monday-Saturday.",
            )

    if faculty_id and faculty_id.upper() != "ALL" and faculty_id not in dataset.faculty:
        raise HTTPException(status_code=400, detail=f"Invalid faculty_id filter '{faculty_id}'.")
    if room_id and room_id.upper() != "ALL" and room_id not in dataset.rooms:
        raise HTTPException(status_code=400, detail=f"Invalid room_id filter '{room_id}'.")
    if course_id and course_id.upper() != "ALL" and course_id not in dataset.courses:
        raise HTTPException(status_code=400, detail=f"Invalid course_id filter '{course_id}'.")
    if cohort_id and cohort_id.upper() != "ALL" and cohort_id not in dataset.cohorts:
        raise HTTPException(status_code=400, detail=f"Invalid cohort_id filter '{cohort_id}'.")

    f_fac = None if (not faculty_id or faculty_id.upper() == "ALL") else faculty_id
    f_room = None if (not room_id or room_id.upper() == "ALL") else room_id
    f_course = None if (not course_id or course_id.upper() == "ALL") else course_id
    f_cohort = None if (not cohort_id or cohort_id.upper() == "ALL") else cohort_id

    filtered = [
        a for a in assignments
        if (f_fac is None or a.faculty_id == f_fac)
        and (f_room is None or a.room_id == f_room)
        and (f_course is None or a.course_id == f_course)
        and (f_cohort is None or a.cohort_id == f_cohort)
        and (normalized_day is None or a.day == normalized_day)
    ]

    applied = {
        "faculty_id": f_fac,
        "room_id": f_room,
        "course_id": f_course,
        "cohort_id": f_cohort,
        "day": normalized_day,
    }
    return filtered, applied


def _compute_validated_analytics(
    dataset: Optional[str] = None,
    faculty_id: Optional[str] = None,
    room_id: Optional[str] = None,
    course_id: Optional[str] = None,
    cohort_id: Optional[str] = None,
    day: Optional[str] = None,
    low_load_ratio: float = 0.40,
    high_load_ratio: float = 0.85,
) -> Dict[str, Any]:
    name, ds, assignments = _ensure_active_schedule(dataset)

    if faculty_id and faculty_id.upper() != "ALL" and faculty_id not in ds.faculty:
        raise HTTPException(status_code=400, detail=f"Invalid faculty_id filter '{faculty_id}'.")
    if room_id and room_id.upper() != "ALL" and room_id not in ds.rooms:
        raise HTTPException(status_code=400, detail=f"Invalid room_id filter '{room_id}'.")
    if course_id and course_id.upper() != "ALL" and course_id not in ds.courses:
        raise HTTPException(status_code=400, detail=f"Invalid course_id filter '{course_id}'.")
    if cohort_id and cohort_id.upper() != "ALL" and cohort_id not in ds.cohorts:
        raise HTTPException(status_code=400, detail=f"Invalid cohort_id filter '{cohort_id}'.")
    if day and day.upper() != "ALL" and day.strip().lower() not in DAY_NORMALIZE_MAP:
        raise HTTPException(status_code=400, detail=f"Invalid day filter '{day}'.")

    return compute_timetable_analytics(
        dataset_name=name,
        dataset=ds,
        assignments=assignments,
        metrics=latest_schedule.get("metrics"),
        violations=latest_schedule.get("violations") or [],
        algorithm=latest_schedule.get("algorithm"),
        convergence_history=latest_schedule.get("convergence_history") or [],
        faculty_id=faculty_id,
        room_id=room_id,
        course_id=course_id,
        cohort_id=cohort_id,
        day=day,
        low_load_ratio=low_load_ratio,
        high_load_ratio=high_load_ratio,
    )


@router.get("/analytics")
def get_advanced_analytics(
    dataset: Optional[str] = Query(default=None),
    faculty_id: Optional[str] = Query(default=None),
    room_id: Optional[str] = Query(default=None),
    course_id: Optional[str] = Query(default=None),
    cohort_id: Optional[str] = Query(default=None),
    day: Optional[str] = Query(default=None),
    low_load_ratio: float = Query(default=0.40, ge=0.05, le=0.80),
    high_load_ratio: float = Query(default=0.85, ge=0.50, le=1.00),
):
    """Return full real-time analytics payload across all dimensions."""
    return _compute_validated_analytics(
        dataset=dataset,
        faculty_id=faculty_id,
        room_id=room_id,
        course_id=course_id,
        cohort_id=cohort_id,
        day=day,
        low_load_ratio=low_load_ratio,
        high_load_ratio=high_load_ratio,
    )


@router.get("/analytics/overview")
def get_analytics_overview(
    dataset: Optional[str] = Query(default=None),
    faculty_id: Optional[str] = Query(default=None),
    room_id: Optional[str] = Query(default=None),
    course_id: Optional[str] = Query(default=None),
    cohort_id: Optional[str] = Query(default=None),
    day: Optional[str] = Query(default=None),
):
    data = _compute_validated_analytics(dataset, faculty_id, room_id, course_id, cohort_id, day)
    return {"dataset_name": data["dataset_name"], "algorithm": data["algorithm"], "applied_filters": data["applied_filters"], "kpi": data["kpi"]}


@router.get("/analytics/faculty-workload")
def get_analytics_faculty_workload(
    dataset: Optional[str] = Query(default=None),
    faculty_id: Optional[str] = Query(default=None),
    day: Optional[str] = Query(default=None),
    low_load_ratio: float = Query(default=0.40, ge=0.05, le=0.80),
    high_load_ratio: float = Query(default=0.85, ge=0.50, le=1.00),
):
    data = _compute_validated_analytics(dataset, faculty_id=faculty_id, day=day, low_load_ratio=low_load_ratio, high_load_ratio=high_load_ratio)
    return {"dataset_name": data["dataset_name"], "thresholds": data["thresholds"], "summary": data["kpi"]["faculty_workload"], "faculty": data["faculty_analytics"]}


@router.get("/analytics/room-utilization")
def get_analytics_room_utilization(
    dataset: Optional[str] = Query(default=None),
    room_id: Optional[str] = Query(default=None),
    day: Optional[str] = Query(default=None),
):
    data = _compute_validated_analytics(dataset, room_id=room_id, day=day)
    return {"dataset_name": data["dataset_name"], "summary": data["kpi"]["room_utilization"], "room_analytics": data["room_analytics"]}


@router.get("/analytics/conflicts")
def get_analytics_conflicts(
    dataset: Optional[str] = Query(default=None),
    faculty_id: Optional[str] = Query(default=None),
    room_id: Optional[str] = Query(default=None),
    course_id: Optional[str] = Query(default=None),
    cohort_id: Optional[str] = Query(default=None),
    day: Optional[str] = Query(default=None),
):
    data = _compute_validated_analytics(dataset, faculty_id, room_id, course_id, cohort_id, day)
    return {"dataset_name": data["dataset_name"], "conflict_analytics": data["conflict_analytics"]}


@router.get("/analytics/optimization-performance")
def get_analytics_optimization_performance(dataset: Optional[str] = Query(default=None)):
    data = _compute_validated_analytics(dataset)
    return {"dataset_name": data["dataset_name"], "optimization_performance": data["optimization_performance"]}


@router.get("/analytics/unscheduled-classes")
def get_analytics_unscheduled_classes(
    dataset: Optional[str] = Query(default=None),
    course_id: Optional[str] = Query(default=None),
    faculty_id: Optional[str] = Query(default=None),
    cohort_id: Optional[str] = Query(default=None),
):
    data = _compute_validated_analytics(dataset, faculty_id=faculty_id, course_id=course_id, cohort_id=cohort_id)
    return {"dataset_name": data["dataset_name"], "unscheduled_analytics": data["unscheduled_analytics"]}


@router.get("/analytics/greedy-vs-ga")
def get_analytics_greedy_vs_ga(dataset: Optional[str] = Query(default=None)):
    data = _compute_validated_analytics(dataset)
    return {"dataset_name": data["dataset_name"], "greedy_vs_ga": data["optimization_performance"]["greedy_vs_ga"]}


@router.get("/analytics/export/csv/{report_type}")
def export_analytics_csv_endpoint(
    report_type: str,
    dataset: Optional[str] = Query(default=None),
    faculty_id: Optional[str] = Query(default=None),
    room_id: Optional[str] = Query(default=None),
    course_id: Optional[str] = Query(default=None),
    cohort_id: Optional[str] = Query(default=None),
    day: Optional[str] = Query(default=None),
):
    """Export filtered analytics CSV for faculty-workload, room-utilization, conflicts, unscheduled-classes, or optimization-comparison."""
    data = _compute_validated_analytics(dataset, faculty_id, room_id, course_id, cohort_id, day)
    try:
        csv_text, filename = export_analytics_csv(data, report_type)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return Response(
        content=csv_text,
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


@router.get("/analytics/export/pdf")
def export_analytics_pdf_endpoint(
    dataset: Optional[str] = Query(default=None),
    faculty_id: Optional[str] = Query(default=None),
    room_id: Optional[str] = Query(default=None),
    course_id: Optional[str] = Query(default=None),
    cohort_id: Optional[str] = Query(default=None),
    day: Optional[str] = Query(default=None),
):
    """Export printable multi-section Analytics PDF report."""
    data = _compute_validated_analytics(dataset, faculty_id, room_id, course_id, cohort_id, day)
    pdf_bytes = export_analytics_pdf(data)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename=galgotias_analytics_report_{data['dataset_name']}.pdf"},
    )


@router.post("/assistant/chat")
def assistant_chat_endpoint(request: AssistantChatRequest):
    """Conversational AI Timetable Assistant grounded in real dataset, schedule, validator, and analytics."""
    name, ds, assignments = _ensure_active_schedule(request.dataset_name)
    return answer_timetable_query(
        message=request.message,
        dataset_name=name,
        dataset=ds,
        assignments=assignments,
        metrics=latest_schedule.get("metrics"),
        violations=latest_schedule.get("violations") or [],
        algorithm=latest_schedule.get("algorithm"),
        convergence_history=latest_schedule.get("convergence_history") or [],
        session_id=request.session_id,
        user_role=request.user_role,
        user_faculty_id=request.user_faculty_id,
    )


@router.post("/assistant/confirm")
def assistant_confirm_endpoint(request: AssistantConfirmRequest):
    """Revalidate and apply (or cancel) a pending timetable change proposed by the AI assistant."""
    if request.user_role == "student":
        raise HTTPException(status_code=403, detail="Students are not authorized to modify timetables.")

    ctx = get_or_create_session(request.session_id, user_role=request.user_role)
    proposal = ctx.pending_proposals.pop(request.proposal_id, None)
    if proposal is None:
        raise HTTPException(status_code=404, detail="Pending rescheduling proposal not found or already handled.")

    if request.action.lower() != "confirm":
        return {"success": True, "modified": False, "message": "Rescheduling cancelled. Timetable remains unchanged."}

    name, ds, assignments = _ensure_active_schedule()
    validation = validate_timetable_change(
        dataset=ds,
        assignments=assignments,
        assignment_id=proposal["assignment_id"],
        target_room_id=proposal["target_room_id"],
        target_timeslot_id=proposal["target_timeslot_id"],
    )
    if not validation["valid"]:
        raise HTTPException(
            status_code=409,
            detail={
                "message": "Proposed change failed constraint revalidation and was not applied.",
                "hard_violations": validation["hard_violations"],
                "violations": validation.get("violations", []),
            },
        )

    latest_schedule["assignments"] = validation["updated_assignments"]
    latest_schedule["metrics"] = ScheduleMetricsSchema(**vars(validation["updated_metrics"]))
    latest_schedule["violations"] = [ConstraintViolationSchema(**vars(v)) for v in validation["all_violations"]]

    return {
        "success": True,
        "modified": True,
        "message": (
            f"Confirmed! Moved {proposal['course_id']} ({proposal['course_name']}) to "
            f"{proposal['target_day']} {proposal['target_time']} in {proposal['target_room_name']}. "
            f"Revalidated with 0 hard conflicts (Fitness: {validation['fitness_after']})."
        ),
        "fitness_after": validation["fitness_after"],
        "hard_violations": validation["hard_violations"],
    }


@router.post("/assistant/reset")
def assistant_reset_endpoint(session_id: str = Query(default="default_session")):
    """Clear conversation memory for the specified user session."""
    clear_session(session_id)
    return {"success": True, "session_id": session_id}


@router.get("/dashboard/stats", response_model=DashboardStatsSchema)
def get_dashboard_stats(dataset: Optional[str] = Query(default=None)):
    """Return real-time dashboard overview statistics derived from active dataset and latest schedule."""
    name, ds = _resolve_dataset(dataset)
    total_required = sum(c.credits for c in ds.courses.values())
    has_schedule = (
        bool(latest_schedule.get("assignments"))
        and latest_schedule.get("dataset_name") == name
    )
    assignments: List[Assignment] = latest_schedule["assignments"] if has_schedule else []
    metrics: Optional[ScheduleMetricsSchema] = latest_schedule.get("metrics") if has_schedule else None

    total_scheduled = len(assignments)
    unscheduled = max(0, total_required - total_scheduled) if has_schedule else total_required
    conflicts = metrics.hard_violations_count if metrics else 0
    room_util = metrics.room_utilization_pct if metrics else 0.0

    total_faculty_capacity = sum(f.max_hours_per_week for f in ds.faculty.values())
    faculty_workload_pct = (
        round((total_scheduled / total_faculty_capacity) * 100.0, 1)
        if total_faculty_capacity > 0 and has_schedule
        else 0.0
    )

    return DashboardStatsSchema(
        dataset_name=name,
        algorithm=latest_schedule.get("algorithm") if has_schedule else None,
        has_schedule=has_schedule,
        total_courses=len(ds.courses),
        total_faculty=len(ds.faculty),
        total_classrooms=len(ds.rooms),
        total_cohorts=len(ds.cohorts),
        total_required_sessions=total_required,
        total_scheduled_classes=total_scheduled,
        unscheduled_classes=unscheduled,
        scheduling_conflicts=conflicts,
        room_utilization_pct=room_util,
        faculty_workload_pct=faculty_workload_pct,
        fitness_score=metrics.fitness_score if metrics else None,
        soft_penalties_score=metrics.soft_penalties_score if metrics else None,
        execution_time_ms=metrics.execution_time_ms if metrics else None,
    )


@router.get("/timetable", response_model=TimetableFilterResponse)
def get_filtered_timetable(
    faculty_id: Optional[str] = Query(default=None),
    room_id: Optional[str] = Query(default=None),
    course_id: Optional[str] = Query(default=None),
    cohort_id: Optional[str] = Query(default=None),
    day: Optional[str] = Query(default=None),
    dataset: Optional[str] = Query(default=None),
):
    """Retrieve enriched timetable entries with optional faculty, room, course, cohort, and day filters."""
    name, ds, assignments = _ensure_active_schedule(dataset)
    filtered, applied = _validate_and_filter_assignments(
        dataset=ds,
        assignments=assignments,
        faculty_id=faculty_id,
        room_id=room_id,
        course_id=course_id,
        cohort_id=cohort_id,
        day=day,
    )

    all_violations: List[ConstraintViolationSchema] = latest_schedule.get("violations") or []
    entries: List[TimetableEntryDetailSchema] = []

    for a in filtered:
        course = ds.courses.get(a.course_id)
        faculty = ds.faculty.get(a.faculty_id)
        room = ds.rooms.get(a.room_id)
        cohort = ds.cohorts.get(a.cohort_id)

        dept = (faculty.department if faculty else "") or (cohort.department if cohort else "")
        category = _categorize_course(a.course_id, a.requires_lab, dept)
        related = [
            v for v in all_violations
            if a.assignment_id in v.affected_ids
            or a.course_id in v.affected_ids
            or a.room_id in v.affected_ids
            or a.faculty_id in v.affected_ids
            or a.cohort_id in v.affected_ids
        ][:6]

        entries.append(
            TimetableEntryDetailSchema(
                assignment_id=a.assignment_id,
                course_id=a.course_id,
                course_name=a.course_name,
                course_credits=course.credits if course else 1,
                course_category=category,
                cohort_id=a.cohort_id,
                cohort_name=cohort.cohort_name if cohort else a.cohort_id,
                cohort_size=cohort.size if cohort else 0,
                cohort_department=cohort.department if cohort else "",
                faculty_id=a.faculty_id,
                faculty_name=faculty.name if faculty else a.faculty_id,
                faculty_department=faculty.department if faculty else "",
                faculty_max_hours=faculty.max_hours_per_week if faculty else 0,
                room_id=a.room_id,
                room_name=room.room_name if room else a.room_id,
                room_building=room.building if room else "",
                room_capacity=room.capacity if room else 0,
                timeslot_id=a.timeslot_id,
                day=a.day,
                start_time=a.start_time,
                end_time=a.end_time,
                requires_lab=a.requires_lab,
                is_lab_room=a.is_lab_room,
                related_violations=related,
            )
        )

    return TimetableFilterResponse(
        success=True,
        dataset_name=name,
        algorithm=latest_schedule.get("algorithm"),
        total_count=len(assignments),
        filtered_count=len(entries),
        applied_filters=applied,
        entries=entries,
    )


@router.get("/export/csv")
def export_csv(
    faculty_id: Optional[str] = Query(default=None),
    room_id: Optional[str] = Query(default=None),
    course_id: Optional[str] = Query(default=None),
    cohort_id: Optional[str] = Query(default=None),
    day: Optional[str] = Query(default=None),
):
    """Export the currently filtered (or full) timetable schedule to structured CSV."""
    name, dataset, assignments = _ensure_active_schedule()
    filtered, _applied = _validate_and_filter_assignments(
        dataset=dataset,
        assignments=assignments,
        faculty_id=faculty_id,
        room_id=room_id,
        course_id=course_id,
        cohort_id=cohort_id,
        day=day,
    )

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "Course ID", "Course Name", "Faculty ID", "Faculty Name",
        "Classroom ID", "Classroom", "Cohort ID", "Cohort Name",
        "Day", "Start Time", "End Time", "Type"
    ])

    day_rank = {d: idx for idx, d in enumerate(ORDERED_DAYS)}
    sorted_items = sorted(filtered, key=lambda a: (day_rank.get(a.day, 99), a.start_time, a.course_id))

    for a in sorted_items:
        fac = dataset.faculty.get(a.faculty_id)
        room = dataset.rooms.get(a.room_id)
        cohort = dataset.cohorts.get(a.cohort_id)
        writer.writerow([
            a.course_id,
            a.course_name,
            a.faculty_id,
            fac.name if fac else a.faculty_id,
            a.room_id,
            room.room_name if room else a.room_id,
            a.cohort_id,
            cohort.cohort_name if cohort else a.cohort_id,
            DAY_FULL_NAMES.get(a.day, a.day),
            a.start_time,
            a.end_time,
            "Lab" if a.requires_lab else "Lecture",
        ])

    return Response(
        content=output.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=galgotias_timetable_{name}.csv"},
    )


@router.get("/export/pdf")
def export_pdf(
    faculty_id: Optional[str] = Query(default=None),
    room_id: Optional[str] = Query(default=None),
    course_id: Optional[str] = Query(default=None),
    cohort_id: Optional[str] = Query(default=None),
    day: Optional[str] = Query(default=None),
    view_mode: str = Query(default="overall"),
):
    """Export the currently filtered timetable as a clean, printable landscape PDF."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.backends.backend_pdf import PdfPages

    name, dataset, assignments = _ensure_active_schedule()
    filtered, applied = _validate_and_filter_assignments(
        dataset=dataset,
        assignments=assignments,
        faculty_id=faculty_id,
        room_id=room_id,
        course_id=course_id,
        cohort_id=cohort_id,
        day=day,
    )

    # Build readable filter summary
    filter_parts = []
    if applied["faculty_id"]:
        fac = dataset.faculty.get(applied["faculty_id"])
        filter_parts.append(f"Faculty: {fac.name if fac else applied['faculty_id']}")
    if applied["room_id"]:
        rm = dataset.rooms.get(applied["room_id"])
        filter_parts.append(f"Classroom: {rm.room_name if rm else applied['room_id']}")
    if applied["cohort_id"]:
        coh = dataset.cohorts.get(applied["cohort_id"])
        filter_parts.append(f"Cohort: {coh.cohort_name if coh else applied['cohort_id']}")
    if applied["course_id"]:
        crs = dataset.courses.get(applied["course_id"])
        filter_parts.append(f"Course: {applied['course_id']} ({crs.course_name if crs else ''})")
    if applied["day"]:
        filter_parts.append(f"Day: {DAY_FULL_NAMES.get(applied['day'], applied['day'])}")

    filter_label = " | ".join(filter_parts) if filter_parts else "All Classes (No Filter)"
    view_labels = {
        "overall": "Overall University Timetable",
        "faculty": "Faculty-wise Timetable",
        "room": "Classroom-wise Timetable",
        "cohort": "Student Cohort-wise Timetable",
    }
    view_title = view_labels.get(view_mode, "University Timetable")
    generated_at = datetime.now().strftime("%Y-%m-%d %H:%M")

    # Ordered time periods from dataset
    seen_periods: List[str] = []
    for ts in sorted(dataset.timeslots.values(), key=lambda t: t.slot_index):
        lbl = f"{ts.start_time} - {ts.end_time}"
        if lbl not in seen_periods:
            seen_periods.append(lbl)
    if not seen_periods:
        seen_periods = ["09:00 - 10:00", "10:00 - 11:00", "11:15 - 12:15", "13:30 - 14:30", "14:30 - 15:30"]

    display_days = [applied["day"]] if applied["day"] else ORDERED_DAYS

    # Map entries into grid
    grid: Dict[tuple[str, str], List[str]] = {}
    for a in filtered:
        period_lbl = f"{a.start_time} - {a.end_time}"
        fac = dataset.faculty.get(a.faculty_id)
        rm = dataset.rooms.get(a.room_id)
        coh = dataset.cohorts.get(a.cohort_id)
        entry_txt = (
            f"{a.course_id}: {a.course_name[:22]}\n"
            f"{rm.room_name if rm else a.room_id} | {fac.name[:16] if fac else a.faculty_id}\n"
            f"{coh.cohort_name[:18] if coh else a.cohort_id}"
        )
        grid.setdefault((period_lbl, a.day), []).append(entry_txt)

    col_labels = ["Time Slot"] + [DAY_FULL_NAMES[d] for d in display_days]
    table_rows = []
    for p in seen_periods:
        row = [p]
        for d in display_days:
            items = grid.get((p, d), [])
            if not items:
                row.append("—")
            elif len(items) <= 2:
                row.append("\n---\n".join(items))
            else:
                row.append("\n---\n".join(items[:2]) + f"\n(+{len(items) - 2} more)")
        table_rows.append(row)

    buf = io.BytesIO()
    with PdfPages(buf) as pdf:
        fig, ax = plt.subplots(figsize=(11.69, 8.27))  # A4 Landscape
        ax.axis("off")

        fig.text(
            0.04, 0.94,
            f"Galgotias University — {view_title}",
            fontsize=15, fontweight="bold", color="#1E3A8A",
        )
        fig.text(
            0.04, 0.905,
            f"Scope: {filter_label}",
            fontsize=9.5, color="#334155",
        )
        fig.text(
            0.04, 0.878,
            f"Algorithm: {latest_schedule.get('algorithm') or 'Greedy Baseline'}  |  Dataset: {name}  |  Classes: {len(filtered)}  |  Generated: {generated_at}",
            fontsize=8.5, color="#64748B",
        )

        if not filtered:
            ax.text(
                0.5, 0.5,
                "No scheduled classes match the selected filters.",
                ha="center", va="center", fontsize=12, color="#64748B",
            )
        else:
            table = ax.table(
                cellText=table_rows,
                colLabels=col_labels,
                loc="center",
                cellLoc="left",
                bbox=[0.0, 0.04, 1.0, 0.80],
            )
            table.auto_set_font_size(False)
            table.set_fontsize(6.8 if len(display_days) >= 5 else 8.5)

            for (r_idx, c_idx), cell in table.get_celld().items():
                cell.set_edgecolor("#CBD5E1")
                cell.set_linewidth(0.6)
                if r_idx == 0:
                    cell.set_facecolor("#1E3A8A")
                    cell.get_text().set_color("#FFFFFF")
                    cell.get_text().set_fontweight("bold")
                    cell.get_text().set_ha("center")
                elif c_idx == 0:
                    cell.set_facecolor("#F1F5F9")
                    cell.get_text().set_fontweight("bold")
                    cell.get_text().set_color("#0F172A")
                else:
                    cell.set_facecolor("#FFFFFF" if r_idx % 2 == 1 else "#F8FAFC")
                    cell.get_text().set_color("#0F172A")

        pdf.savefig(fig, bbox_inches="tight")
        plt.close(fig)

    pdf_bytes = buf.getvalue()
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename=galgotias_timetable_{name}.pdf"},
    )


@router.get("/analytics/ann-prediction")
def get_ann_quality_prediction(dataset: Optional[str] = Query(default=None)):
    """Predict schedule quality (0-1000) using the existing trained NumPy MLP model in results/models/."""
    import json as _json

    root_dir = Path(__file__).resolve().parent.parent.parent.parent
    model_npz = root_dir / "results" / "models" / "timetable_ann_model.npz"
    model_json = root_dir / "results" / "models" / "timetable_ann_model.json"
    eval_csv = root_dir / "results" / "ann_evaluation_metrics.csv"

    if not model_npz.exists():
        raise HTTPException(
            status_code=404,
            detail="Trained ANN model file (results/models/timetable_ann_model.npz) not found.",
        )

    name, ds, assignments = _ensure_active_schedule(dataset)
    model = TimetableANNPredictor.load(model_npz)
    feature_vec = extract_schedule_features(assignments, ds)
    predicted_fitness = round(float(model.predict(feature_vec)[0]), 2)

    _, actual_metrics = ConstraintValidator(ds).validate(assignments)
    actual_fitness = round(float(actual_metrics.fitness_score), 2)
    abs_error = round(abs(predicted_fitness - actual_fitness), 2)

    meta: Dict[str, Any] = {}
    if model_json.exists():
        meta = _json.loads(model_json.read_text(encoding="utf-8"))

    eval_metrics: List[Dict[str, Any]] = []
    if eval_csv.exists():
        with open(eval_csv, mode="r", encoding="utf-8") as f:
            eval_metrics = list(csv.DictReader(f))

    return {
        "model_loaded": True,
        "model_path": "results/models/timetable_ann_model.npz",
        "architecture": f"{meta.get('input_dim', 10)} -> Dense({meta.get('hidden1', 32)}, ReLU) -> Dense({meta.get('hidden2', 16)}, ReLU) -> Output(1)",
        "dataset_name": name,
        "algorithm": latest_schedule.get("algorithm") or "Greedy Baseline Heuristic",
        "predicted_fitness": predicted_fitness,
        "actual_fitness": actual_fitness,
        "absolute_error": abs_error,
        "features": {
            fname: round(float(val), 4)
            for fname, val in zip(ANN_FEATURE_NAMES, feature_vec.tolist())
        },
        "evaluation_metrics": eval_metrics,
    }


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
