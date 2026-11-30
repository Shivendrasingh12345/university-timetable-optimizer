from collections import defaultdict
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple
from ..models.timetable_models import Assignment, TimetableDataset


@dataclass(frozen=True)
class FitnessWeights:
    """
    Penalty weights for multi-objective timetable evaluation.
    Hard constraint penalties are an order of magnitude higher than soft penalties
    so feasible schedules always dominate infeasible ones.
    """
    # Hard constraint penalties
    room_conflict: float = 250.0
    faculty_conflict: float = 250.0
    cohort_conflict: float = 250.0
    lab_mismatch: float = 200.0
    capacity_deficit: float = 200.0
    faculty_unavailable: float = 200.0
    faculty_overload: float = 200.0

    # Soft constraint penalties
    cohort_gap_per_hour: float = 12.0
    faculty_gap_per_hour: float = 8.0
    faculty_daily_overload: float = 12.0
    faculty_workload_imbalance: float = 8.0
    room_capacity_waste_per_seat: float = 0.4
    room_capacity_buffer_seats: int = 5
    course_cramming: float = 10.0
    timeslot_distribution_imbalance: float = 4.0

    # Smooth conversion scale for 0..1000 fitness score
    fitness_scale: float = 250.0


DEFAULT_WEIGHTS = FitnessWeights()


@dataclass
class HardEvaluationResult:
    violation_count: int
    total_penalty: float
    room_conflicts: int = 0
    faculty_conflicts: int = 0
    cohort_conflicts: int = 0
    lab_mismatches: int = 0
    capacity_deficits: int = 0
    faculty_unavailable: int = 0
    faculty_overloads: int = 0


@dataclass
class SoftEvaluationResult:
    violation_count: int
    total_penalty: float
    cohort_gap_penalty: float = 0.0
    faculty_gap_penalty: float = 0.0
    faculty_workload_balance_penalty: float = 0.0
    room_capacity_allocation_penalty: float = 0.0
    timeslot_utilization_penalty: float = 0.0
    course_distribution_penalty: float = 0.0


@dataclass
class FitnessBreakdown:
    fitness_score: float
    total_penalty: float
    hard: HardEvaluationResult
    soft: SoftEvaluationResult
    objective_breakdown: Dict[str, float] = field(default_factory=dict)


def _compute_day_gaps(slot_indices: List[int]) -> int:
    """Counts intervening idle periods between the earliest and latest class on a day."""
    if len(slot_indices) <= 1:
        return 0
    ordered = sorted(slot_indices)
    return max(0, (ordered[-1] - ordered[0] + 1) - len(ordered))


def evaluate_hard_constraints(
    assignments: List[Assignment],
    dataset: TimetableDataset,
    weights: FitnessWeights = DEFAULT_WEIGHTS,
) -> HardEvaluationResult:
    """
    Evaluates all physical and feasibility hard constraints independently of soft preferences.
    """
    room_slot_counts: Dict[Tuple[str, str], int] = defaultdict(int)
    faculty_slot_counts: Dict[Tuple[str, str], int] = defaultdict(int)
    cohort_slot_counts: Dict[Tuple[str, str], int] = defaultdict(int)
    faculty_total_hours: Dict[str, int] = defaultdict(int)

    lab_mismatches = 0
    capacity_deficits = 0
    faculty_unavailable = 0
    invalid_faculty = 0

    for a in assignments:
        room = dataset.rooms.get(a.room_id)
        cohort = dataset.cohorts.get(a.cohort_id)
        faculty = dataset.faculty.get(a.faculty_id)
        timeslot = dataset.timeslots.get(a.timeslot_id)

        room_slot_counts[(a.room_id, a.timeslot_id)] += 1
        faculty_slot_counts[(a.faculty_id, a.timeslot_id)] += 1
        cohort_slot_counts[(a.cohort_id, a.timeslot_id)] += 1
        faculty_total_hours[a.faculty_id] += 1

        if a.requires_lab and room is not None and not room.is_lab:
            lab_mismatches += 1

        if room is not None and cohort is not None and room.capacity < cohort.size:
            capacity_deficits += 1

        if faculty is None:
            invalid_faculty += 1
        elif timeslot is not None and faculty.available_days:
            if timeslot.day not in faculty.available_days:
                faculty_unavailable += 1

    room_conflicts = sum(c - 1 for c in room_slot_counts.values() if c > 1)
    faculty_conflicts = sum(c - 1 for c in faculty_slot_counts.values() if c > 1)
    cohort_conflicts = sum(c - 1 for c in cohort_slot_counts.values() if c > 1)

    faculty_overloads = 0
    for fid, assigned_hrs in faculty_total_hours.items():
        fac = dataset.faculty.get(fid)
        if fac is not None and assigned_hrs > fac.max_hours_per_week:
            faculty_overloads += (assigned_hrs - fac.max_hours_per_week)

    violation_count = (
        room_conflicts
        + faculty_conflicts
        + cohort_conflicts
        + lab_mismatches
        + capacity_deficits
        + faculty_unavailable
        + invalid_faculty
        + faculty_overloads
    )

    total_penalty = (
        room_conflicts * weights.room_conflict
        + faculty_conflicts * weights.faculty_conflict
        + cohort_conflicts * weights.cohort_conflict
        + lab_mismatches * weights.lab_mismatch
        + capacity_deficits * weights.capacity_deficit
        + (faculty_unavailable + invalid_faculty) * weights.faculty_unavailable
        + faculty_overloads * weights.faculty_overload
    )

    return HardEvaluationResult(
        violation_count=violation_count,
        total_penalty=round(total_penalty, 2),
        room_conflicts=room_conflicts,
        faculty_conflicts=faculty_conflicts,
        cohort_conflicts=cohort_conflicts,
        lab_mismatches=lab_mismatches,
        capacity_deficits=capacity_deficits,
        faculty_unavailable=faculty_unavailable,
        faculty_overloads=faculty_overloads,
    )


def evaluate_soft_constraints(
    assignments: List[Assignment],
    dataset: TimetableDataset,
    weights: FitnessWeights = DEFAULT_WEIGHTS,
) -> SoftEvaluationResult:
    """
    Evaluates multi-objective soft quality goals:
    1. Cohort idle gap minimization
    2. Faculty idle gap minimization
    3. Faculty workload balancing across days
    4. Appropriate room capacity allocation (minimizing wasted seats)
    5. Balanced utilization of available timeslots and weekdays
    6. Course session distribution across days (avoiding daily cramming)
    """
    if not assignments:
        return SoftEvaluationResult(violation_count=0, total_penalty=0.0)

    # Precompute daily period normalization when slot_index spans the whole week
    days_order = list(dict.fromkeys(ts.day for ts in sorted(dataset.timeslots.values(), key=lambda t: t.slot_index)))
    slots_per_day = max(1, len(dataset.timeslots) // max(1, len(days_order))) if days_order else 5

    cohort_day_slots: Dict[Tuple[str, str], List[int]] = defaultdict(list)
    faculty_day_slots: Dict[Tuple[str, str], List[int]] = defaultdict(list)
    faculty_day_counts: Dict[str, Dict[str, int]] = defaultdict(lambda: defaultdict(int))
    course_day_counts: Dict[Tuple[str, str], int] = defaultdict(int)
    day_session_counts: Dict[str, int] = defaultdict(int)

    room_waste_penalty = 0.0
    soft_violations = 0

    for a in assignments:
        room = dataset.rooms.get(a.room_id)
        cohort = dataset.cohorts.get(a.cohort_id)
        timeslot = dataset.timeslots.get(a.timeslot_id)

        if timeslot is not None:
            day_period = timeslot.slot_index % slots_per_day
            cohort_day_slots[(a.cohort_id, timeslot.day)].append(day_period)
            faculty_day_slots[(a.faculty_id, timeslot.day)].append(day_period)
            faculty_day_counts[a.faculty_id][timeslot.day] += 1
            course_day_counts[(a.course_id, timeslot.day)] += 1
            day_session_counts[timeslot.day] += 1

        if room is not None and cohort is not None and room.capacity > cohort.size:
            excess_seats = room.capacity - cohort.size - weights.room_capacity_buffer_seats
            if excess_seats > 0:
                room_waste_penalty += excess_seats * weights.room_capacity_waste_per_seat
                if excess_seats >= 15:
                    soft_violations += 1

    # 1. Cohort gaps
    cohort_gap_penalty = 0.0
    for slots in cohort_day_slots.values():
        gaps = _compute_day_gaps(slots)
        if gaps > 0:
            cohort_gap_penalty += gaps * weights.cohort_gap_per_hour
            soft_violations += 1

    # 2. Faculty gaps
    faculty_gap_penalty = 0.0
    for slots in faculty_day_slots.values():
        gaps = _compute_day_gaps(slots)
        if gaps > 0:
            faculty_gap_penalty += gaps * weights.faculty_gap_per_hour
            soft_violations += 1

    # 3. Faculty workload balancing across available days
    faculty_balance_penalty = 0.0
    for fid, day_counts in faculty_day_counts.items():
        fac = dataset.faculty.get(fid)
        avail_days = fac.available_days if (fac and fac.available_days) else days_order
        counts_on_avail = [day_counts.get(d, 0) for d in avail_days] if avail_days else list(day_counts.values())

        # Penalize single-day overload (>3 teaching hours in one day)
        for hrs in day_counts.values():
            if hrs > 3:
                faculty_balance_penalty += (hrs - 3) * weights.faculty_daily_overload
                soft_violations += 1

        # Penalize uneven spread across available days
        if len(counts_on_avail) > 1 and sum(counts_on_avail) >= 2:
            spread = max(counts_on_avail) - min(counts_on_avail)
            if spread > 2:
                faculty_balance_penalty += (spread - 2) * weights.faculty_workload_imbalance
                soft_violations += 1

    # 4. Course distribution across week (avoid cramming same course on one day)
    course_dist_penalty = 0.0
    num_days = max(1, len(days_order))
    for (course_id, _day), count in course_day_counts.items():
        course = dataset.courses.get(course_id)
        allowed_per_day = 2 if (course and course.credits > num_days) else 1
        if count > allowed_per_day:
            course_dist_penalty += (count - allowed_per_day) * weights.course_cramming
            soft_violations += 1

    # 5. Balanced utilization of available timeslots across weekdays
    timeslot_util_penalty = 0.0
    if days_order:
        target_per_day = len(assignments) / len(days_order)
        for d in days_order:
            diff = abs(day_session_counts.get(d, 0) - target_per_day)
            if diff > 1.5:
                timeslot_util_penalty += (diff - 1.5) * weights.timeslot_distribution_imbalance
                if diff > 3.0:
                    soft_violations += 1

    total_soft = (
        cohort_gap_penalty
        + faculty_gap_penalty
        + faculty_balance_penalty
        + room_waste_penalty
        + timeslot_util_penalty
        + course_dist_penalty
    )

    return SoftEvaluationResult(
        violation_count=soft_violations,
        total_penalty=round(total_soft, 2),
        cohort_gap_penalty=round(cohort_gap_penalty, 2),
        faculty_gap_penalty=round(faculty_gap_penalty, 2),
        faculty_workload_balance_penalty=round(faculty_balance_penalty, 2),
        room_capacity_allocation_penalty=round(room_waste_penalty, 2),
        timeslot_utilization_penalty=round(timeslot_util_penalty, 2),
        course_distribution_penalty=round(course_dist_penalty, 2),
    )


def penalty_to_fitness(total_penalty: float, scale: float = DEFAULT_WEIGHTS.fitness_scale) -> float:
    """
    Smooth, strictly decreasing penalty-to-fitness mapping in (0, 1000].
    Avoids zero-clamping plateaus on larger datasets so tournament selection
    retains selection pressure at every conflict level.
    """
    if total_penalty <= 0.0:
        return 1000.0
    return round(1000.0 / (1.0 + (total_penalty / scale)), 2)


def evaluate_detailed_fitness(
    assignments: List[Assignment],
    dataset: TimetableDataset,
    weights: FitnessWeights = DEFAULT_WEIGHTS,
) -> FitnessBreakdown:
    """
    Performs full multi-objective evaluation separating hard and soft constraints.
    """
    hard_res = evaluate_hard_constraints(assignments, dataset, weights)
    soft_res = evaluate_soft_constraints(assignments, dataset, weights)
    total_penalty = round(hard_res.total_penalty + soft_res.total_penalty, 2)
    fitness = penalty_to_fitness(total_penalty, weights.fitness_scale)

    breakdown = {
        "hard_penalty": hard_res.total_penalty,
        "soft_penalty": soft_res.total_penalty,
        "cohort_gaps": soft_res.cohort_gap_penalty,
        "faculty_gaps": soft_res.faculty_gap_penalty,
        "faculty_workload_balance": soft_res.faculty_workload_balance_penalty,
        "room_capacity_allocation": soft_res.room_capacity_allocation_penalty,
        "timeslot_utilization": soft_res.timeslot_utilization_penalty,
        "course_distribution": soft_res.course_distribution_penalty,
    }

    return FitnessBreakdown(
        fitness_score=fitness,
        total_penalty=total_penalty,
        hard=hard_res,
        soft=soft_res,
        objective_breakdown=breakdown,
    )


def evaluate_schedule_fitness(
    assignments: List[Assignment],
    dataset: TimetableDataset,
    weights: FitnessWeights = DEFAULT_WEIGHTS,
) -> Tuple[float, int, float]:
    """
    Backwards-compatible fitness evaluation API returning:
    (fitness_score, hard_violations_count, soft_penalties_score).
    """
    detailed = evaluate_detailed_fitness(assignments, dataset, weights)
    return detailed.fitness_score, detailed.hard.violation_count, detailed.soft.total_penalty
