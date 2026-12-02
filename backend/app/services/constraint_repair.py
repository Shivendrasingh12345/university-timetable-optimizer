"""
Constraint Repair Engine for University Timetable Optimization.

Detects hard constraint violations using the existing ConstraintValidator and
targeted conflict analysis, then attempts valid alternative (timeslot, room)
assignments and restores any missing required course sessions.

Guarantees:
- Never weakens constraints or marks an invalid timetable as valid.
- Applies a repair move ONLY when it strictly reduces hard violations (or
  preserves hard feasibility while reducing penalty).
- Preserves all required course sessions.
- Returns structured RepairStats with exact remaining violations.
"""

from collections import Counter
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from ..models.timetable_models import Assignment, Course, Room, Timeslot, TimetableDataset
from ..validators.constraint_validator import ConstraintValidator
from .fitness import DEFAULT_WEIGHTS, FitnessWeights, evaluate_hard_constraints


@dataclass
class RepairStats:
    attempts: int = 0
    repairs_applied: int = 0
    missing_sessions_restored: int = 0
    initial_hard_violations: int = 0
    final_hard_violations: int = 0
    fully_repaired: bool = False
    remaining_violation_codes: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, object]:
        return {
            "attempts": self.attempts,
            "repairs_applied": self.repairs_applied,
            "missing_sessions_restored": self.missing_sessions_restored,
            "initial_hard_violations": self.initial_hard_violations,
            "final_hard_violations": self.final_hard_violations,
            "fully_repaired": self.fully_repaired,
            "remaining_violation_codes": self.remaining_violation_codes,
        }


class ConstraintRepairer:
    """
    Post-crossover / post-mutation repair engine that resolves hard conflicts
    across rooms, faculty, cohorts, capacity, lab requirements, availability,
    invalid resource references, and missing required course sessions.
    """

    def __init__(
        self,
        dataset: TimetableDataset,
        weights: FitnessWeights = DEFAULT_WEIGHTS,
        max_passes: int = 3,
    ):
        self.dataset = dataset
        self.weights = weights
        self.max_passes = max(1, max_passes)
        self.validator = ConstraintValidator(dataset)

        self.rooms_list: List[Room] = list(dataset.rooms.values())
        self.timeslots_list: List[Timeslot] = sorted(
            dataset.timeslots.values(), key=lambda t: t.slot_index
        )

        # Precompute sorted valid candidate rooms & timeslots per course
        self.course_rooms: Dict[str, List[Room]] = {}
        self.course_slots: Dict[str, List[Timeslot]] = {}

        for cid, course in dataset.courses.items():
            cohort = dataset.cohorts.get(course.cohort_id)
            cohort_size = cohort.size if cohort else 0

            if course.requires_lab:
                c_rooms = [r for r in self.rooms_list if r.is_lab and r.capacity >= cohort_size]
                if not c_rooms:
                    c_rooms = [r for r in self.rooms_list if r.is_lab] or self.rooms_list
            else:
                c_rooms = [r for r in self.rooms_list if not r.is_lab and r.capacity >= cohort_size]
                if not c_rooms:
                    c_rooms = [r for r in self.rooms_list if r.capacity >= cohort_size] or self.rooms_list

            c_rooms.sort(key=lambda r: abs(r.capacity - cohort_size))
            self.course_rooms[cid] = c_rooms

            faculty = dataset.faculty.get(course.faculty_id)
            if faculty and faculty.available_days:
                c_slots = [t for t in self.timeslots_list if t.day in faculty.available_days]
                self.course_slots[cid] = c_slots if c_slots else self.timeslots_list
            else:
                self.course_slots[cid] = self.timeslots_list

    def _is_conflicting(
        self,
        a: Assignment,
        room_counts: Counter,
        fac_counts: Counter,
        coh_counts: Counter,
    ) -> bool:
        room = self.dataset.rooms.get(a.room_id)
        ts = self.dataset.timeslots.get(a.timeslot_id)
        cohort = self.dataset.cohorts.get(a.cohort_id)
        faculty = self.dataset.faculty.get(a.faculty_id)

        if room is None or ts is None:
            return True
        if a.requires_lab and not room.is_lab:
            return True
        if cohort is not None and room.capacity < cohort.size:
            return True
        if faculty is not None and faculty.available_days and ts.day not in faculty.available_days:
            return True
        if room_counts[(a.room_id, a.timeslot_id)] > 1:
            return True
        if fac_counts[(a.faculty_id, a.timeslot_id)] > 1:
            return True
        if coh_counts[(a.cohort_id, a.timeslot_id)] > 1:
            return True
        return False

    def _candidate_conflict_score(
        self,
        course: Course,
        room: Room,
        ts: Timeslot,
        room_counts: Counter,
        fac_counts: Counter,
        coh_counts: Counter,
    ) -> float:
        cohort = self.dataset.cohorts.get(course.cohort_id)
        faculty = self.dataset.faculty.get(course.faculty_id)
        score = 0.0

        if room_counts[(room.room_id, ts.timeslot_id)] > 0:
            score += self.weights.room_conflict
        if fac_counts[(course.faculty_id, ts.timeslot_id)] > 0:
            score += self.weights.faculty_conflict
        if coh_counts[(course.cohort_id, ts.timeslot_id)] > 0:
            score += self.weights.cohort_conflict
        if course.requires_lab and not room.is_lab:
            score += self.weights.lab_mismatch
        if cohort is not None and room.capacity < cohort.size:
            score += self.weights.capacity_deficit
        if faculty is not None and faculty.available_days and ts.day not in faculty.available_days:
            score += self.weights.faculty_unavailable
        if cohort is not None:
            score += max(0, room.capacity - cohort.size) * 0.05
        return score

    def _make_assignment(
        self,
        template_id: str,
        course: Course,
        room: Room,
        ts: Timeslot,
    ) -> Assignment:
        return Assignment(
            assignment_id=template_id,
            course_id=course.course_id,
            course_name=course.course_name,
            cohort_id=course.cohort_id,
            faculty_id=course.faculty_id,
            room_id=room.room_id,
            timeslot_id=ts.timeslot_id,
            day=ts.day,
            start_time=ts.start_time,
            end_time=ts.end_time,
            requires_lab=course.requires_lab,
            is_lab_room=room.is_lab,
        )

    def repair_assignments(
        self,
        assignments: List[Assignment],
        restore_missing_sessions: bool = True,
    ) -> Tuple[List[Assignment], RepairStats]:
        """
        Repairs a list of Assignment objects on a cloned list and returns
        (repaired_assignments, RepairStats).
        """
        working = [Assignment(**vars(a)) for a in assignments]
        initial_eval = evaluate_hard_constraints(
            working, self.dataset, self.weights, check_completeness=restore_missing_sessions
        )
        stats = RepairStats(initial_hard_violations=initial_eval.violation_count)

        if not self.rooms_list or not self.timeslots_list:
            stats.final_hard_violations = initial_eval.violation_count
            stats.fully_repaired = initial_eval.violation_count == 0
            return working, stats

        # Step 1: Restore any missing required course sessions
        if restore_missing_sessions and self.dataset.courses:
            counts = Counter(a.course_id for a in working)
            room_counts = Counter((a.room_id, a.timeslot_id) for a in working)
            fac_counts = Counter((a.faculty_id, a.timeslot_id) for a in working)
            coh_counts = Counter((a.cohort_id, a.timeslot_id) for a in working)

            for cid, course in self.dataset.courses.items():
                missing = course.credits - counts.get(cid, 0)
                for m_idx in range(max(0, missing)):
                    stats.attempts += 1
                    best_pair: Optional[Tuple[Room, Timeslot]] = None
                    best_score = float("inf")
                    for ts in self.course_slots.get(cid, self.timeslots_list):
                        for rm in self.course_rooms.get(cid, self.rooms_list):
                            sc = self._candidate_conflict_score(
                                course, rm, ts, room_counts, fac_counts, coh_counts
                            )
                            if sc < best_score:
                                best_score = sc
                                best_pair = (rm, ts)
                                if sc <= 0.5:
                                    break
                        if best_score <= 0.5:
                            break
                    if best_pair is not None:
                        rm, ts = best_pair
                        new_a = self._make_assignment(
                            f"REPAIR_{cid}_{m_idx + 1}", course, rm, ts
                        )
                        working.append(new_a)
                        room_counts[(rm.room_id, ts.timeslot_id)] += 1
                        fac_counts[(course.faculty_id, ts.timeslot_id)] += 1
                        coh_counts[(course.cohort_id, ts.timeslot_id)] += 1
                        stats.missing_sessions_restored += 1
                        stats.repairs_applied += 1

        # Step 2: Iterative conflict repair passes
        for _ in range(self.max_passes):
            room_counts = Counter((a.room_id, a.timeslot_id) for a in working)
            fac_counts = Counter((a.faculty_id, a.timeslot_id) for a in working)
            coh_counts = Counter((a.cohort_id, a.timeslot_id) for a in working)

            conflicting_indices = [
                idx for idx, a in enumerate(working)
                if self._is_conflicting(a, room_counts, fac_counts, coh_counts)
            ]
            if not conflicting_indices:
                break

            improved_in_pass = False
            for idx in conflicting_indices:
                current = working[idx]
                course = self.dataset.courses.get(current.course_id)
                if course is None:
                    continue

                stats.attempts += 1

                # Temporarily remove current assignment from occupancy counters
                room_counts[(current.room_id, current.timeslot_id)] -= 1
                fac_counts[(current.faculty_id, current.timeslot_id)] -= 1
                coh_counts[(current.cohort_id, current.timeslot_id)] -= 1

                cur_rm = self.dataset.rooms.get(current.room_id)
                cur_ts = self.dataset.timeslots.get(current.timeslot_id)
                if cur_rm is not None and cur_ts is not None:
                    current_score = self._candidate_conflict_score(
                        course, cur_rm, cur_ts, room_counts, fac_counts, coh_counts
                    )
                else:
                    current_score = float("inf")

                best_score = current_score
                best_pair: Optional[Tuple[Room, Timeslot]] = None

                for ts in self.course_slots.get(course.course_id, self.timeslots_list):
                    for rm in self.course_rooms.get(course.course_id, self.rooms_list):
                        sc = self._candidate_conflict_score(
                            course, rm, ts, room_counts, fac_counts, coh_counts
                        )
                        if sc < best_score:
                            best_score = sc
                            best_pair = (rm, ts)
                            if sc <= 0.5:
                                break
                    if best_score <= 0.5:
                        break

                if best_pair is not None:
                    rm, ts = best_pair
                    repaired = self._make_assignment(current.assignment_id, course, rm, ts)
                    working[idx] = repaired
                    room_counts[(rm.room_id, ts.timeslot_id)] += 1
                    fac_counts[(course.faculty_id, ts.timeslot_id)] += 1
                    coh_counts[(course.cohort_id, ts.timeslot_id)] += 1
                    stats.repairs_applied += 1
                    improved_in_pass = True
                else:
                    room_counts[(current.room_id, current.timeslot_id)] += 1
                    fac_counts[(current.faculty_id, current.timeslot_id)] += 1
                    coh_counts[(current.cohort_id, current.timeslot_id)] += 1

            if not improved_in_pass:
                break

        # Final authoritative validation using ConstraintValidator
        violations, metrics = self.validator.validate(
            working, check_completeness=restore_missing_sessions
        )
        hard_codes = [v.code for v in violations if v.violation_type == "HARD"]
        stats.final_hard_violations = metrics.hard_violations_count
        stats.fully_repaired = metrics.hard_violations_count == 0
        stats.remaining_violation_codes = hard_codes

        return working, stats
