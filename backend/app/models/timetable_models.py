from dataclasses import dataclass, field
from typing import List, Dict, Optional

@dataclass
class Cohort:
    cohort_id: str
    cohort_name: str
    size: int
    department: str

@dataclass
class Room:
    room_id: str
    room_name: str
    capacity: int
    is_lab: bool
    building: str

@dataclass
class Faculty:
    faculty_id: str
    name: str
    department: str
    max_hours_per_week: int
    available_days: List[str] = field(default_factory=list)

@dataclass
class Timeslot:
    timeslot_id: str
    day: str
    start_time: str
    end_time: str
    slot_index: int

@dataclass
class Course:
    course_id: str
    course_name: str
    cohort_id: str
    faculty_id: str
    credits: int
    requires_lab: bool

@dataclass
class Assignment:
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

@dataclass
class TimetableDataset:
    cohorts: Dict[str, Cohort] = field(default_factory=dict)
    rooms: Dict[str, Room] = field(default_factory=dict)
    faculty: Dict[str, Faculty] = field(default_factory=dict)
    timeslots: Dict[str, Timeslot] = field(default_factory=dict)
    courses: Dict[str, Course] = field(default_factory=dict)

@dataclass
class ConstraintViolation:
    violation_type: str  # "HARD" or "SOFT"
    code: str            # e.g., "ROOM_DOUBLE_BOOKED", "FACULTY_DOUBLE_BOOKED"
    description: str
    severity: int        # Penalty score
    affected_ids: List[str] = field(default_factory=list)

@dataclass
class ScheduleMetrics:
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
    objective_breakdown: Dict[str, float] = field(default_factory=dict)

@dataclass
class ScheduleResult:
    algorithm: str
    assignments: List[Assignment]
    metrics: ScheduleMetrics
    violations: List[ConstraintViolation]
    convergence_history: List[Dict[str, float]] = field(default_factory=list)
