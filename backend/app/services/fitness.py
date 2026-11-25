from typing import List, Tuple, Dict
from collections import defaultdict
from ..models.timetable_models import Assignment, TimetableDataset

def evaluate_schedule_fitness(assignments: List[Assignment], dataset: TimetableDataset) -> Tuple[float, int, float]:
    """
    Evaluates timetable fitness score, hard violation count, and soft penalty sum.
    Higher fitness is better (Max: 1000).
    Hard violations carry severe penalty (-200 each).
    Soft violations carry proportionate penalties.
    """
    hard_violations = 0
    soft_penalties = 0.0

    room_slot_seen = set()
    faculty_slot_seen = set()
    cohort_slot_seen = set()
    cohort_day_slots: Dict[Tuple[str, str], List[int]] = defaultdict(list)
    course_day_counts: Dict[Tuple[str, str], int] = defaultdict(int)

    for a in assignments:
        room = dataset.rooms.get(a.room_id)
        cohort = dataset.cohorts.get(a.cohort_id)
        faculty = dataset.faculty.get(a.faculty_id)
        timeslot = dataset.timeslots.get(a.timeslot_id)

        # 1. Hard: Room conflict
        rk = (a.room_id, a.timeslot_id)
        if rk in room_slot_seen:
            hard_violations += 1
            soft_penalties += 150
        else:
            room_slot_seen.add(rk)

        # 2. Hard: Faculty conflict
        fk = (a.faculty_id, a.timeslot_id)
        if fk in faculty_slot_seen:
            hard_violations += 1
            soft_penalties += 150
        else:
            faculty_slot_seen.add(fk)

        # 3. Hard: Cohort conflict
        ck = (a.cohort_id, a.timeslot_id)
        if ck in cohort_slot_seen:
            hard_violations += 1
            soft_penalties += 150
        else:
            cohort_slot_seen.add(ck)

        # 4. Hard: Lab requirement
        if a.requires_lab and (room and not room.is_lab):
            hard_violations += 1
            soft_penalties += 100

        # 5. Hard: Capacity check
        if room and cohort and room.capacity < cohort.size:
            hard_violations += 1
            soft_penalties += 80

        # 6. Hard: Faculty day availability
        if faculty and timeslot and faculty.available_days:
            if timeslot.day not in faculty.available_days:
                hard_violations += 1
                soft_penalties += 90

        if timeslot:
            cohort_day_slots[(a.cohort_id, timeslot.day)].append(timeslot.slot_index)
            course_day_counts[(a.course_id, timeslot.day)] += 1

    # Soft 1: Idle gaps for cohorts
    for (cid, day), slots in cohort_day_slots.items():
        if len(slots) > 1:
            s_sorted = sorted(slots)
            gaps = (s_sorted[-1] - s_sorted[0] + 1) - len(s_sorted)
            if gaps > 0:
                soft_penalties += gaps * 10

    # Soft 2: Crammed courses
    for (cid, day), count in course_day_counts.items():
        if count > 2:
            soft_penalties += (count - 2) * 15

    fitness = max(0.0, 1000.0 - (hard_violations * 200.0) - (soft_penalties * 0.5))
    return round(fitness, 2), hard_violations, round(soft_penalties, 2)
