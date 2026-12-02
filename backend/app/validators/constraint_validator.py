from typing import List, Dict, Tuple
from collections import Counter, defaultdict
from ..models.timetable_models import (
    Assignment,
    TimetableDataset,
    ConstraintViolation,
    ScheduleMetrics
)
from ..services.fitness import evaluate_detailed_fitness, _compute_day_gaps


class ConstraintValidator:
    def __init__(self, dataset: TimetableDataset):
        self.dataset = dataset

    def validate(
        self,
        assignments: List[Assignment],
        execution_time_ms: float = 0.0,
        check_completeness: bool = False,
    ) -> Tuple[List[ConstraintViolation], ScheduleMetrics]:
        violations: List[ConstraintViolation] = []

        # Tracking structures for detailed violation reporting
        room_slot_map: Dict[Tuple[str, str], List[Assignment]] = defaultdict(list)
        faculty_slot_map: Dict[Tuple[str, str], List[Assignment]] = defaultdict(list)
        cohort_slot_map: Dict[Tuple[str, str], List[Assignment]] = defaultdict(list)
        faculty_total_hours: Dict[str, List[Assignment]] = defaultdict(list)
        faculty_day_hours: Dict[Tuple[str, str], int] = defaultdict(int)
        faculty_day_slots: Dict[Tuple[str, str], List[int]] = defaultdict(list)
        cohort_day_slots: Dict[Tuple[str, str], List[int]] = defaultdict(list)
        course_day_counts: Dict[Tuple[str, str], int] = defaultdict(int)

        days_order = list(dict.fromkeys(
            ts.day for ts in sorted(self.dataset.timeslots.values(), key=lambda t: t.slot_index)
        ))
        slots_per_day = max(1, len(self.dataset.timeslots) // max(1, len(days_order))) if days_order else 5

        total_capacity_wasted = 0
        total_capacity_assigned = 0

        for a in assignments:
            room = self.dataset.rooms.get(a.room_id)
            cohort = self.dataset.cohorts.get(a.cohort_id)
            faculty = self.dataset.faculty.get(a.faculty_id)
            timeslot = self.dataset.timeslots.get(a.timeslot_id)

            room_slot_map[(a.room_id, a.timeslot_id)].append(a)
            faculty_slot_map[(a.faculty_id, a.timeslot_id)].append(a)
            cohort_slot_map[(a.cohort_id, a.timeslot_id)].append(a)
            faculty_total_hours[a.faculty_id].append(a)

            if timeslot is not None:
                day_period = timeslot.slot_index % slots_per_day
                faculty_day_hours[(a.faculty_id, timeslot.day)] += 1
                faculty_day_slots[(a.faculty_id, timeslot.day)].append(day_period)
                cohort_day_slots[(a.cohort_id, timeslot.day)].append(day_period)
                course_day_counts[(a.course_id, timeslot.day)] += 1

            # HARD 0a: Valid Room Reference
            if room is None:
                violations.append(ConstraintViolation(
                    violation_type="HARD",
                    code="INVALID_ROOM_ID",
                    description=f"Room ID '{a.room_id}' does not exist in the dataset.",
                    severity=250,
                    affected_ids=[a.assignment_id, a.room_id]
                ))

            # HARD 0b: Valid Timeslot Reference
            if timeslot is None:
                violations.append(ConstraintViolation(
                    violation_type="HARD",
                    code="INVALID_TIMESLOT_ID",
                    description=f"Timeslot ID '{a.timeslot_id}' does not exist in the dataset.",
                    severity=250,
                    affected_ids=[a.assignment_id, a.timeslot_id]
                ))

            # HARD 1: Lab Requirement
            if a.requires_lab and room is not None and not room.is_lab:
                violations.append(ConstraintViolation(
                    violation_type="HARD",
                    code="LAB_REQUIRED",
                    description=f"Course {a.course_id} requires a lab but was assigned to non-lab room {a.room_id}.",
                    severity=200,
                    affected_ids=[a.assignment_id, a.room_id]
                ))

            # HARD 2: Room Capacity
            if room is not None and cohort is not None and room.capacity < cohort.size:
                violations.append(ConstraintViolation(
                    violation_type="HARD",
                    code="CAPACITY_DEFICIT",
                    description=f"Room {a.room_id} (cap: {room.capacity}) cannot accommodate Cohort {a.cohort_id} (size: {cohort.size}).",
                    severity=200,
                    affected_ids=[a.assignment_id, a.room_id, a.cohort_id]
                ))

            # HARD 2b: Valid Faculty Reference
            if faculty is None:
                violations.append(ConstraintViolation(
                    violation_type="HARD",
                    code="INVALID_FACULTY_ID",
                    description=f"Faculty ID '{a.faculty_id}' does not exist in the dataset.",
                    severity=200,
                    affected_ids=[a.assignment_id, a.faculty_id]
                ))

            # HARD 3: Faculty Day Availability
            if faculty is not None and timeslot is not None:
                if faculty.available_days and timeslot.day not in faculty.available_days:
                    violations.append(ConstraintViolation(
                        violation_type="HARD",
                        code="FACULTY_UNAVAILABLE",
                        description=f"Faculty {faculty.name} is not available on {timeslot.day}.",
                        severity=200,
                        affected_ids=[a.assignment_id, a.faculty_id]
                    ))

            # Room utilization tracking
            if room is not None and cohort is not None:
                total_capacity_assigned += room.capacity
                total_capacity_wasted += max(0, room.capacity - cohort.size)
                if room.capacity - cohort.size > 20:
                    violations.append(ConstraintViolation(
                        violation_type="SOFT",
                        code="ROOM_OVERSIZED",
                        description=f"Room {a.room_id} (cap: {room.capacity}) has {room.capacity - cohort.size} excess seats for {a.cohort_id} (size: {cohort.size}).",
                        severity=int((room.capacity - cohort.size - 5) * 0.4),
                        affected_ids=[a.assignment_id, a.room_id, a.cohort_id]
                    ))

        # HARD 4: Room Overlap
        for (r_id, s_id), group in room_slot_map.items():
            if len(group) > 1:
                violations.append(ConstraintViolation(
                    violation_type="HARD",
                    code="ROOM_DOUBLE_BOOKED",
                    description=f"Room {r_id} is double-booked by {len(group)} courses at timeslot {s_id}.",
                    severity=250 * (len(group) - 1),
                    affected_ids=[g.assignment_id for g in group]
                ))

        # HARD 5: Faculty Overlap
        for (f_id, s_id), group in faculty_slot_map.items():
            if len(group) > 1:
                violations.append(ConstraintViolation(
                    violation_type="HARD",
                    code="FACULTY_DOUBLE_BOOKED",
                    description=f"Faculty {f_id} is assigned {len(group)} simultaneous classes at timeslot {s_id}.",
                    severity=250 * (len(group) - 1),
                    affected_ids=[g.assignment_id for g in group]
                ))

        # HARD 6: Cohort Overlap
        for (c_id, s_id), group in cohort_slot_map.items():
            if len(group) > 1:
                violations.append(ConstraintViolation(
                    violation_type="HARD",
                    code="COHORT_DOUBLE_BOOKED",
                    description=f"Cohort {c_id} has {len(group)} concurrent classes at timeslot {s_id}.",
                    severity=250 * (len(group) - 1),
                    affected_ids=[g.assignment_id for g in group]
                ))

        # HARD 7: Faculty Max Weekly Workload
        for fid, items in faculty_total_hours.items():
            fac = self.dataset.faculty.get(fid)
            if fac is not None and len(items) > fac.max_hours_per_week:
                excess = len(items) - fac.max_hours_per_week
                violations.append(ConstraintViolation(
                    violation_type="HARD",
                    code="FACULTY_WEEKLY_OVERLOAD",
                    description=f"Faculty {fac.name} ({fid}) assigned {len(items)} hrs/week, exceeding max {fac.max_hours_per_week}.",
                    severity=200 * excess,
                    affected_ids=[fid]
                ))

        # HARD 8: Missing Required Course Sessions (when completeness check is active)
        if check_completeness and self.dataset.courses:
            course_counts = Counter(a.course_id for a in assignments)
            for cid, course in self.dataset.courses.items():
                actual = course_counts.get(cid, 0)
                if actual < course.credits:
                    missing = course.credits - actual
                    violations.append(ConstraintViolation(
                        violation_type="HARD",
                        code="MISSING_REQUIRED_SESSIONS",
                        description=f"Course {cid} ({course.course_name}) has {actual}/{course.credits} scheduled sessions ({missing} missing).",
                        severity=300 * missing,
                        affected_ids=[cid]
                    ))

        # SOFT 1: Student Cohort Idle Gaps
        for (c_id, day), slot_indices in cohort_day_slots.items():
            gap_count = _compute_day_gaps(slot_indices)
            if gap_count > 0:
                violations.append(ConstraintViolation(
                    violation_type="SOFT",
                    code="COHORT_GAP_HOURS",
                    description=f"Cohort {c_id} has {gap_count} idle gap hour(s) on {day}.",
                    severity=gap_count * 12,
                    affected_ids=[c_id]
                ))

        # SOFT 2: Faculty Idle Gaps
        for (f_id, day), slot_indices in faculty_day_slots.items():
            gap_count = _compute_day_gaps(slot_indices)
            if gap_count > 0:
                violations.append(ConstraintViolation(
                    violation_type="SOFT",
                    code="FACULTY_GAP_HOURS",
                    description=f"Faculty {f_id} has {gap_count} idle gap hour(s) on {day}.",
                    severity=gap_count * 8,
                    affected_ids=[f_id]
                ))

        # SOFT 3: Faculty Daily Overload (>3 hrs/day)
        for (f_id, day), hrs in faculty_day_hours.items():
            if hrs > 3:
                violations.append(ConstraintViolation(
                    violation_type="SOFT",
                    code="FACULTY_DAILY_OVERLOAD",
                    description=f"Faculty {f_id} has {hrs} teaching hours on {day} (preferred max: 3/day).",
                    severity=(hrs - 3) * 12,
                    affected_ids=[f_id]
                ))

        # SOFT 4: Daily Course Cramming
        num_days = max(1, len(days_order))
        for (c_id, day), count in course_day_counts.items():
            course = self.dataset.courses.get(c_id)
            allowed = 2 if (course and course.credits > num_days) else 1
            if count > allowed:
                violations.append(ConstraintViolation(
                    violation_type="SOFT",
                    code="COURSE_CRAMMED",
                    description=f"Course {c_id} scheduled {count} times on {day} (preferred max: {allowed}).",
                    severity=(count - allowed) * 10,
                    affected_ids=[c_id]
                ))

        # Room utilization percentage
        utilization = 0.0
        if total_capacity_assigned > 0:
            used_seats = max(0, total_capacity_assigned - total_capacity_wasted)
            utilization = round((used_seats / total_capacity_assigned) * 100, 2)

        total_required = sum(c.credits for c in self.dataset.courses.values())
        detailed = evaluate_detailed_fitness(
            assignments, self.dataset, check_completeness=check_completeness
        )

        metrics = ScheduleMetrics(
            total_assignments=len(assignments),
            scheduled_courses=len({a.course_id for a in assignments}),
            total_required_sessions=total_required,
            hard_violations_count=detailed.hard.violation_count,
            soft_penalties_score=detailed.soft.total_penalty,
            fitness_score=detailed.fitness_score,
            execution_time_ms=round(execution_time_ms, 2),
            room_utilization_pct=utilization,
            faculty_conflict_count=detailed.hard.faculty_conflicts,
            room_conflict_count=detailed.hard.room_conflicts,
            cohort_conflict_count=detailed.hard.cohort_conflicts,
            soft_violations_count=detailed.soft.violation_count,
            hard_penalty_score=detailed.hard.total_penalty,
            objective_breakdown=detailed.objective_breakdown,
        )

        return violations, metrics
