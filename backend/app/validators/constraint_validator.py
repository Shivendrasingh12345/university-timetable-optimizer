from typing import List, Dict, Tuple
from collections import defaultdict
from ..models.timetable_models import (
    Assignment,
    TimetableDataset,
    ConstraintViolation,
    ScheduleMetrics
)

class ConstraintValidator:
    def __init__(self, dataset: TimetableDataset):
        self.dataset = dataset

    def validate(self, assignments: List[Assignment], execution_time_ms: float = 0.0) -> Tuple[List[ConstraintViolation], ScheduleMetrics]:
        violations: List[ConstraintViolation] = []

        # Tracking structures
        room_slot_map: Dict[Tuple[str, str], List[Assignment]] = defaultdict(list)
        faculty_slot_map: Dict[Tuple[str, str], List[Assignment]] = defaultdict(list)
        cohort_slot_map: Dict[Tuple[str, str], List[Assignment]] = defaultdict(list)
        faculty_day_hours: Dict[Tuple[str, str], int] = defaultdict(int)
        cohort_day_slots: Dict[Tuple[str, str], List[int]] = defaultdict(list)
        course_day_counts: Dict[Tuple[str, str], int] = defaultdict(int)
        total_capacity_wasted = 0
        total_capacity_assigned = 0

        faculty_conflicts = 0
        room_conflicts = 0
        cohort_conflicts = 0
        hard_count = 0
        soft_penalty = 0.0

        for a in assignments:
            room = self.dataset.rooms.get(a.room_id)
            cohort = self.dataset.cohorts.get(a.cohort_id)
            faculty = self.dataset.faculty.get(a.faculty_id)
            timeslot = self.dataset.timeslots.get(a.timeslot_id)

            room_slot_key = (a.room_id, a.timeslot_id)
            faculty_slot_key = (a.faculty_id, a.timeslot_id)
            cohort_slot_key = (a.cohort_id, a.timeslot_id)

            room_slot_map[room_slot_key].append(a)
            faculty_slot_map[faculty_slot_key].append(a)
            cohort_slot_map[cohort_slot_key].append(a)

            if timeslot:
                faculty_day_hours[(a.faculty_id, timeslot.day)] += 1
                cohort_day_slots[(a.cohort_id, timeslot.day)].append(timeslot.slot_index)
                course_day_counts[(a.course_id, timeslot.day)] += 1

            # HARD CONSTRAINT 1: Lab Requirement
            if a.requires_lab and (room and not room.is_lab):
                violations.append(ConstraintViolation(
                    violation_type="HARD",
                    code="LAB_REQUIRED",
                    description=f"Course {a.course_id} requires a lab but assigned to non-lab room {a.room_id}.",
                    severity=100,
                    affected_ids=[a.assignment_id, a.room_id]
                ))
                hard_count += 1
                soft_penalty += 100

            # HARD CONSTRAINT 2: Room Capacity
            if room and cohort and room.capacity < cohort.size:
                violations.append(ConstraintViolation(
                    violation_type="HARD",
                    code="CAPACITY_DEFICIT",
                    description=f"Room {a.room_id} (cap: {room.capacity}) cannot accommodate Cohort {a.cohort_id} (size: {cohort.size}).",
                    severity=80,
                    affected_ids=[a.assignment_id, a.room_id, a.cohort_id]
                ))
                hard_count += 1
                soft_penalty += 80

            # HARD CONSTRAINT 2b: Valid Faculty Reference
            if not faculty:
                violations.append(ConstraintViolation(
                    violation_type="HARD",
                    code="INVALID_FACULTY_ID",
                    description=f"Faculty ID '{a.faculty_id}' does not exist in the dataset.",
                    severity=100,
                    affected_ids=[a.assignment_id, a.faculty_id]
                ))
                hard_count += 1
                soft_penalty += 100

            # HARD CONSTRAINT 3: Faculty Day Availability
            if faculty and timeslot:
                if faculty.available_days and timeslot.day not in faculty.available_days:
                    violations.append(ConstraintViolation(
                        violation_type="HARD",
                        code="FACULTY_UNAVAILABLE",
                        description=f"Faculty {faculty.name} is not available on {timeslot.day}.",
                        severity=90,
                        affected_ids=[a.assignment_id, a.faculty_id]
                    ))
                    hard_count += 1
                    soft_penalty += 90

            # Room utilization metrics
            if room and cohort:
                total_capacity_assigned += room.capacity
                total_capacity_wasted += max(0, room.capacity - cohort.size)

        # HARD CONSTRAINT 4: Room Overlap
        for (r_id, s_id), group in room_slot_map.items():
            if len(group) > 1:
                room_conflicts += (len(group) - 1)
                hard_count += (len(group) - 1)
                soft_penalty += (len(group) - 1) * 150
                violations.append(ConstraintViolation(
                    violation_type="HARD",
                    code="ROOM_DOUBLE_BOOKED",
                    description=f"Room {r_id} is double-booked by {len(group)} courses at timeslot {s_id}.",
                    severity=150 * (len(group) - 1),
                    affected_ids=[g.assignment_id for g in group]
                ))

        # HARD CONSTRAINT 5: Faculty Overlap
        for (f_id, s_id), group in faculty_slot_map.items():
            if len(group) > 1:
                faculty_conflicts += (len(group) - 1)
                hard_count += (len(group) - 1)
                soft_penalty += (len(group) - 1) * 150
                violations.append(ConstraintViolation(
                    violation_type="HARD",
                    code="FACULTY_DOUBLE_BOOKED",
                    description=f"Faculty {f_id} is assigned {len(group)} simultaneous lectures at timeslot {s_id}.",
                    severity=150 * (len(group) - 1),
                    affected_ids=[g.assignment_id for g in group]
                ))

        # HARD CONSTRAINT 6: Cohort Overlap
        for (c_id, s_id), group in cohort_slot_map.items():
            if len(group) > 1:
                cohort_conflicts += (len(group) - 1)
                hard_count += (len(group) - 1)
                soft_penalty += (len(group) - 1) * 150
                violations.append(ConstraintViolation(
                    violation_type="HARD",
                    code="COHORT_DOUBLE_BOOKED",
                    description=f"Cohort {c_id} has {len(group)} concurrent classes at timeslot {s_id}.",
                    severity=150 * (len(group) - 1),
                    affected_ids=[g.assignment_id for g in group]
                ))

        # SOFT CONSTRAINT 1: Student Idle Time / Gaps
        for (c_id, day), slot_indices in cohort_day_slots.items():
            if len(slot_indices) > 1:
                sorted_slots = sorted(slot_indices)
                gap_count = (sorted_slots[-1] - sorted_slots[0] + 1) - len(sorted_slots)
                if gap_count > 0:
                    soft_penalty += gap_count * 10
                    violations.append(ConstraintViolation(
                        violation_type="SOFT",
                        code="COHORT_GAP_HOURS",
                        description=f"Cohort {c_id} has {gap_count} idle/gap hour(s) on {day}.",
                        severity=gap_count * 10,
                        affected_ids=[c_id]
                    ))

        # SOFT CONSTRAINT 2: Daily Course Cramming (same course > 2 times on the same day)
        for (c_id, day), count in course_day_counts.items():
            if count > 2:
                penalty = (count - 2) * 15
                soft_penalty += penalty
                violations.append(ConstraintViolation(
                    violation_type="SOFT",
                    code="COURSE_CRAMMED",
                    description=f"Course {c_id} scheduled {count} sessions on {day} (preferred max: 2).",
                    severity=penalty,
                    affected_ids=[c_id]
                ))

        # Room utilization percentage
        utilization = 0.0
        if total_capacity_assigned > 0:
            used_seats = max(0, total_capacity_assigned - total_capacity_wasted)
            utilization = round((used_seats / total_capacity_assigned) * 100, 2)

        # Total required sessions across all courses
        total_required = sum(c.credits for c in self.dataset.courses.values())

        # Fitness score formulation: 1000 - (hard * 200) - (soft * 0.5)
        raw_fitness = 1000.0 - (hard_count * 200.0) - (soft_penalty * 0.5)
        fitness_score = max(0.0, round(raw_fitness, 2))

        metrics = ScheduleMetrics(
            total_assignments=len(assignments),
            scheduled_courses=len({a.course_id for a in assignments}),
            total_required_sessions=total_required,
            hard_violations_count=hard_count,
            soft_penalties_score=round(soft_penalty, 2),
            fitness_score=fitness_score,
            execution_time_ms=round(execution_time_ms, 2),
            room_utilization_pct=utilization,
            faculty_conflict_count=faculty_conflicts,
            room_conflict_count=room_conflicts,
            cohort_conflict_count=cohort_conflicts
        )

        return violations, metrics
