from pydantic import BaseModel, Field
from typing import List, Dict, Optional, Any

class CohortSchema(BaseModel):
    cohort_id: str
    cohort_name: str
    size: int
    department: str

class RoomSchema(BaseModel):
    room_id: str
    room_name: str
    capacity: int
    is_lab: bool
    building: str

class FacultySchema(BaseModel):
    faculty_id: str
    name: str
    department: str
    max_hours_per_week: int
    available_days: List[str]

class TimeslotSchema(BaseModel):
    timeslot_id: str
    day: str
    start_time: str
    end_time: str
    slot_index: int

class CourseSchema(BaseModel):
    course_id: str
    course_name: str
    cohort_id: str
    faculty_id: str
    credits: int
    requires_lab: bool

class DatasetResponse(BaseModel):
    dataset_name: str = "default"
    cohorts_count: int
    rooms_count: int
    faculty_count: int
    timeslots_count: int
    courses_count: int
    total_required_sessions: int
    is_valid: bool = True
    validation_errors: List[str] = Field(default_factory=list)
    cohorts: List[CohortSchema]
    rooms: List[RoomSchema]
    faculty: List[FacultySchema]
    timeslots: List[TimeslotSchema]
    courses: List[CourseSchema]

class AssignmentSchema(BaseModel):
    assignment_id: str
    course_id: str
    course_name: str
    cohort_id: str
    faculty_id: str
    room_id: str
    timeslot_id: str
    day: str
    start_time: str
    end_time: str
    requires_lab: bool
    is_lab_room: bool

class ConstraintViolationSchema(BaseModel):
    violation_type: str
    code: str
    description: str
    severity: int
    affected_ids: List[str]

class ScheduleMetricsSchema(BaseModel):
    total_assignments: int
    scheduled_courses: int
    total_required_sessions: int
    hard_violations_count: int
    soft_penalties_score: float
    fitness_score: float
    execution_time_ms: float
    room_utilization_pct: float
    faculty_conflict_count: int
    room_conflict_count: int
    cohort_conflict_count: int
    soft_violations_count: int = 0
    hard_penalty_score: float = 0.0
    objective_breakdown: Dict[str, float] = Field(default_factory=dict)

class ScheduleResponse(BaseModel):
    success: bool
    algorithm: str
    metrics: ScheduleMetricsSchema
    assignments: List[AssignmentSchema]
    violations: List[ConstraintViolationSchema]
    convergence_history: List[Dict[str, float]] = []
    repair_stats: Optional[Dict[str, Any]] = None

class BaselineRequest(BaseModel):
    sort_strategy: str = Field(default="degree", description="Sort by 'degree', 'capacity', or 'random'")
    dataset_name: Optional[str] = Field(default=None, description="Optional dataset key ('default', 'small', 'medium', 'large')")

class GeneticRequest(BaseModel):
    population_size: int = Field(default=50, ge=2, le=500)
    generations: int = Field(default=100, ge=1, le=1000)
    mutation_rate: float = Field(default=0.10, ge=0.0, le=1.0)
    crossover_rate: float = Field(default=0.80, ge=0.0, le=1.0)
    tournament_size: int = Field(default=4, ge=2, le=20)
    elitism_count: int = Field(default=2, ge=0, le=10)
    seed: Optional[int] = Field(default=None, description="Optional random seed for reproducibility")
    dataset_name: Optional[str] = Field(default=None, description="Optional dataset key ('default', 'small', 'medium', 'large')")
    selection_strategy: str = Field(default="tournament", pattern="^(tournament|roulette)$")
    enable_repair: bool = Field(default=True)


class RepeatedExperimentRequest(BaseModel):
    dataset_name: Optional[str] = Field(default=None)
    population_size: int = Field(default=40, ge=2, le=300)
    generations: int = Field(default=60, ge=1, le=500)
    mutation_rate: float = Field(default=0.05, ge=0.0, le=1.0)
    crossover_rate: float = Field(default=0.80, ge=0.0, le=1.0)
    tournament_size: int = Field(default=4, ge=2, le=20)
    elitism_count: int = Field(default=2, ge=0, le=10)
    selection_strategy: str = Field(default="tournament", pattern="^(tournament|roulette)$")
    enable_repair: bool = Field(default=True)
    num_runs: int = Field(default=5, ge=1, le=20)
    base_seed: int = Field(default=42)
    seeds: Optional[List[int]] = Field(default=None)


class RepeatedExperimentResponse(BaseModel):
    success: bool = True
    config: Dict[str, Any]
    greedy: Dict[str, Any]
    runs: List[Dict[str, Any]]
    summary: Dict[str, Any]
    best_repair_stats: Dict[str, Any]
    best_convergence_history: List[Dict[str, float]] = []

class CompareResponse(BaseModel):
    baseline: ScheduleResponse
    genetic: ScheduleResponse
    summary: Dict[str, Any]


class DashboardStatsSchema(BaseModel):
    dataset_name: str
    algorithm: Optional[str] = None
    has_schedule: bool = False
    total_courses: int
    total_faculty: int
    total_classrooms: int
    total_cohorts: int
    total_required_sessions: int
    total_scheduled_classes: int
    unscheduled_classes: int
    scheduling_conflicts: int
    room_utilization_pct: float
    faculty_workload_pct: float
    fitness_score: Optional[float] = None
    soft_penalties_score: Optional[float] = None
    execution_time_ms: Optional[float] = None


class TimetableEntryDetailSchema(BaseModel):
    assignment_id: str
    course_id: str
    course_name: str
    course_credits: int
    course_category: str
    cohort_id: str
    cohort_name: str
    cohort_size: int
    cohort_department: str
    faculty_id: str
    faculty_name: str
    faculty_department: str
    faculty_max_hours: int
    room_id: str
    room_name: str
    room_building: str
    room_capacity: int
    timeslot_id: str
    day: str
    start_time: str
    end_time: str
    requires_lab: bool
    is_lab_room: bool
    related_violations: List[ConstraintViolationSchema] = Field(default_factory=list)


class TimetableFilterResponse(BaseModel):
    success: bool = True
    dataset_name: str
    algorithm: Optional[str] = None
    total_count: int
    filtered_count: int
    applied_filters: Dict[str, Optional[str]]
    entries: List[TimetableEntryDetailSchema]
