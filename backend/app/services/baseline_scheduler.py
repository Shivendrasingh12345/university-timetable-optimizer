import time
import uuid
from typing import List, Dict, Optional, Tuple
from ..models.timetable_models import (
    Assignment,
    Course,
    Room,
    Faculty,
    Timeslot,
    TimetableDataset,
    ScheduleResult
)
from ..validators.constraint_validator import ConstraintValidator

class BaselineScheduler:
    """
    Greedy Baseline Heuristic Scheduler:
    - Sorts required course sessions by degree of constraint (Lab requirements, Cohort size, Faculty availability).
    - Iterates sequentially through sessions and greedily assigns the best feasible (Timeslot, Room) pair.
    - Provides a fast, deterministic baseline benchmark for comparison against Genetic Algorithm.
    """
    def __init__(self, dataset: TimetableDataset):
        self.dataset = dataset
        self.validator = ConstraintValidator(dataset)

    def schedule(self, sort_strategy: str = "degree") -> ScheduleResult:
        start_time = time.perf_counter()

        # Step 1: Expand courses into atomic 1-hour sessions
        sessions: List[Course] = []
        for course in self.dataset.courses.values():
            for _ in range(course.credits):
                sessions.append(course)

        # Step 2: Heuristic ordering
        if sort_strategy == "degree":
            # Most Constrained Variable first:
            # Requires lab -> True first, cohort size descending, faculty days ascending
            def _degree_key(c):
                cohort = self.dataset.cohorts.get(c.cohort_id)
                faculty = self.dataset.faculty.get(c.faculty_id)
                cohort_size = cohort.size if cohort else 0
                faculty_days = len(faculty.available_days) if faculty else 5
                return (not c.requires_lab, -cohort_size, faculty_days)

            sessions.sort(key=_degree_key)
        elif sort_strategy == "capacity":
            def _capacity_key(c):
                cohort = self.dataset.cohorts.get(c.cohort_id)
                return -cohort.size if cohort else 0

            sessions.sort(key=_capacity_key)

        # Step 3: Greedy assignment tracking
        assigned: List[Assignment] = []
        room_slot_occupied = set()
        faculty_slot_occupied = set()
        cohort_slot_occupied = set()

        timeslots_list = list(self.dataset.timeslots.values())
        # Sort timeslots by slot index
        timeslots_list.sort(key=lambda t: t.slot_index)

        rooms_list = list(self.dataset.rooms.values())

        for idx, course in enumerate(sessions):
            cohort = self.dataset.cohorts.get(course.cohort_id)
            faculty = self.dataset.faculty.get(course.faculty_id)

            best_assignment: Optional[Assignment] = None
            lowest_penalty = float("inf")

            # Evaluate each candidate (timeslot, room)
            for timeslot in timeslots_list:
                day_penalty = 0
                if faculty and faculty.available_days and timeslot.day not in faculty.available_days:
                    day_penalty = 1000

                for room in rooms_list:
                    penalty = day_penalty

                    # Lab requirement check
                    if course.requires_lab and not room.is_lab:
                        penalty += 1000

                    # Capacity feasibility check
                    if cohort and room.capacity < cohort.size:
                        penalty += 800

                    # Clash checks
                    rk = (room.room_id, timeslot.timeslot_id)
                    fk = (course.faculty_id, timeslot.timeslot_id)
                    ck = (course.cohort_id, timeslot.timeslot_id)

                    if rk in room_slot_occupied:
                        penalty += 500
                    if fk in faculty_slot_occupied:
                        penalty += 500
                    if ck in cohort_slot_occupied:
                        penalty += 500

                    # Soft preference: fit capacity snugly
                    if cohort:
                        penalty += max(0, room.capacity - cohort.size) * 0.1

                    if penalty < lowest_penalty:
                        lowest_penalty = penalty
                        best_assignment = Assignment(
                            assignment_id=f"BASE_{course.course_id}_{idx+1}_{uuid.uuid4().hex[:4]}",
                            course_id=course.course_id,
                            course_name=course.course_name,
                            cohort_id=course.cohort_id,
                            faculty_id=course.faculty_id,
                            room_id=room.room_id,
                            timeslot_id=timeslot.timeslot_id,
                            day=timeslot.day,
                            start_time=timeslot.start_time,
                            end_time=timeslot.end_time,
                            requires_lab=course.requires_lab,
                            is_lab_room=room.is_lab
                        )
                        if penalty == 0:
                            break  # Greedy perfect clash-free match found for this session
                if best_assignment and lowest_penalty == 0:
                    break

            # Fallback if somehow no assignment was constructed
            if not best_assignment and timeslots_list and rooms_list:
                ts = timeslots_list[0]
                rm = rooms_list[0]
                best_assignment = Assignment(
                    assignment_id=f"BASE_{course.course_id}_{idx+1}_{uuid.uuid4().hex[:4]}",
                    course_id=course.course_id,
                    course_name=course.course_name,
                    cohort_id=course.cohort_id,
                    faculty_id=course.faculty_id,
                    room_id=rm.room_id,
                    timeslot_id=ts.timeslot_id,
                    day=ts.day,
                    start_time=ts.start_time,
                    end_time=ts.end_time,
                    requires_lab=course.requires_lab,
                    is_lab_room=rm.is_lab
                )

            if best_assignment:
                assigned.append(best_assignment)
                room_slot_occupied.add((best_assignment.room_id, best_assignment.timeslot_id))
                faculty_slot_occupied.add((best_assignment.faculty_id, best_assignment.timeslot_id))
                cohort_slot_occupied.add((best_assignment.cohort_id, best_assignment.timeslot_id))

        exec_time = (time.perf_counter() - start_time) * 1000.0
        violations, metrics = self.validator.validate(assigned, execution_time_ms=exec_time)

        return ScheduleResult(
            algorithm="Greedy Baseline Heuristic",
            assignments=assigned,
            metrics=metrics,
            violations=violations,
            convergence_history=[{"generation": 0, "best_fitness": metrics.fitness_score, "avg_fitness": metrics.fitness_score}]
        )
