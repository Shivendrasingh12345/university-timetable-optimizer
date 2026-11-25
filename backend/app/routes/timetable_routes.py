from fastapi import APIRouter, HTTPException, Query, Response
from typing import List, Optional
import io
import csv

from ..database.data_loader import DataLoader
from ..schemas.timetable_schemas import (
    DatasetResponse,
    CohortSchema,
    RoomSchema,
    FacultySchema,
    TimeslotSchema,
    CourseSchema,
    ScheduleResponse,
    AssignmentSchema,
    ConstraintViolationSchema,
    ScheduleMetricsSchema,
    BaselineRequest,
    GeneticRequest,
    CompareResponse
)
from ..services.baseline_scheduler import BaselineScheduler
from ..services.genetic_algorithm import GeneticAlgorithmScheduler
from ..validators.constraint_validator import ConstraintValidator
from ..models.timetable_models import Assignment

router = APIRouter(prefix="/api", tags=["Timetable"])

# Global in-memory cache of latest generated schedule
latest_schedule = {"assignments": []}

@router.get("/data", response_model=DatasetResponse)
def get_dataset():
    """Retrieve the active timetable dataset (cohorts, rooms, faculty, timeslots, courses)."""
    dataset = DataLoader().load_dataset()
    total_credits = sum(c.credits for c in dataset.courses.values())

    return DatasetResponse(
        cohorts_count=len(dataset.cohorts),
        rooms_count=len(dataset.rooms),
        faculty_count=len(dataset.faculty),
        timeslots_count=len(dataset.timeslots),
        courses_count=len(dataset.courses),
        total_required_sessions=total_credits,
        cohorts=[CohortSchema(**vars(c)) for c in dataset.cohorts.values()],
        rooms=[RoomSchema(**vars(r)) for r in dataset.rooms.values()],
        faculty=[FacultySchema(
            faculty_id=f.faculty_id,
            name=f.name,
            department=f.department,
            max_hours_per_week=f.max_hours_per_week,
            available_days=f.available_days
        ) for f in dataset.faculty.values()],
        timeslots=[TimeslotSchema(**vars(t)) for t in dataset.timeslots.values()],
        courses=[CourseSchema(**vars(c)) for c in dataset.courses.values()]
    )

def _build_schedule_response(result) -> ScheduleResponse:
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
        cohort_conflict_count=result.metrics.cohort_conflict_count
    )

    assignments = [AssignmentSchema(**vars(a)) for a in result.assignments]
    violations = [ConstraintViolationSchema(**vars(v)) for v in result.violations]

    # Save to latest cache
    latest_schedule["assignments"] = result.assignments

    return ScheduleResponse(
        success=True,
        algorithm=result.algorithm,
        metrics=metrics,
        assignments=assignments,
        violations=violations,
        convergence_history=result.convergence_history
    )

@router.post("/schedule/baseline", response_model=ScheduleResponse)
def run_baseline_schedule(request: Optional[BaselineRequest] = None):
    """Execute the Greedy Baseline heuristic scheduler."""
    req = request or BaselineRequest()
    dataset = DataLoader().load_dataset()
    scheduler = BaselineScheduler(dataset)
    result = scheduler.schedule(sort_strategy=req.sort_strategy)
    return _build_schedule_response(result)

@router.post("/schedule/genetic", response_model=ScheduleResponse)
def run_genetic_schedule(request: Optional[GeneticRequest] = None):
    """Execute the Genetic Algorithm timetable optimizer."""
    req = request or GeneticRequest()
    dataset = DataLoader().load_dataset()
    scheduler = GeneticAlgorithmScheduler(
        dataset=dataset,
        population_size=req.population_size,
        generations=req.generations,
        mutation_rate=req.mutation_rate,
        crossover_rate=req.crossover_rate,
        tournament_size=req.tournament_size,
        elitism_count=req.elitism_count
    )
    result = scheduler.schedule()
    return _build_schedule_response(result)

@router.post("/schedule/compare", response_model=CompareResponse)
def run_comparison(request: Optional[GeneticRequest] = None):
    """Benchmark Greedy Baseline vs Genetic Algorithm side-by-side."""
    dataset = DataLoader().load_dataset()

    # 1. Run Baseline
    base_scheduler = BaselineScheduler(dataset)
    base_result = base_scheduler.schedule(sort_strategy="degree")
    base_response = _build_schedule_response(base_result)

    # 2. Run Genetic Algorithm
    req = request or GeneticRequest(population_size=40, generations=80)
    ga_scheduler = GeneticAlgorithmScheduler(
        dataset=dataset,
        population_size=req.population_size,
        generations=req.generations,
        mutation_rate=req.mutation_rate,
        crossover_rate=req.crossover_rate
    )
    ga_result = ga_scheduler.schedule()
    ga_response = _build_schedule_response(ga_result)

    # Calculate summary comparisons
    fitness_diff = ga_response.metrics.fitness_score - base_response.metrics.fitness_score
    hard_diff = base_response.metrics.hard_violations_count - ga_response.metrics.hard_violations_count
    soft_diff = base_response.metrics.soft_penalties_score - ga_response.metrics.soft_penalties_score

    summary = {
        "winner": "Genetic Algorithm" if ga_response.metrics.fitness_score >= base_response.metrics.fitness_score else "Greedy Baseline",
        "fitness_improvement": round(fitness_diff, 2),
        "hard_violations_reduced": hard_diff,
        "soft_penalties_reduced": round(soft_diff, 2),
        "baseline_runtime_ms": base_response.metrics.execution_time_ms,
        "genetic_runtime_ms": ga_response.metrics.execution_time_ms
    }

    return CompareResponse(
        baseline=base_response,
        genetic=ga_response,
        summary=summary
    )

@router.post("/validate")
def validate_schedule(assignments: List[AssignmentSchema]):
    """Validate a custom or edited timetable schedule against constraints."""
    dataset = DataLoader().load_dataset()
    validator = ConstraintValidator(dataset)
    domain_assignments = [Assignment(**a.model_dump()) for a in assignments]
    violations, metrics = validator.validate(domain_assignments)

    return {
        "success": True,
        "metrics": vars(metrics),
        "violations": [vars(v) for v in violations]
    }

@router.get("/export/csv")
def export_csv():
    """Export the latest generated schedule to CSV."""
    dataset = DataLoader().load_dataset()
    assignments = latest_schedule.get("assignments")
    if not assignments:
        # Run baseline if no schedule yet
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
        headers={"Content-Disposition": "attachment; filename=timetable_schedule.csv"}
    )
