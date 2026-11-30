import time
import random
import uuid
from collections import Counter
from typing import List, Dict, Tuple, Optional
from ..models.timetable_models import (
    Assignment,
    Course,
    Room,
    Timeslot,
    TimetableDataset,
    ScheduleResult
)
from ..validators.constraint_validator import ConstraintValidator
from .fitness import evaluate_detailed_fitness, FitnessWeights, DEFAULT_WEIGHTS


class Gene:
    __slots__ = ("course", "room_id", "timeslot_id")

    def __init__(self, course: Course, room_id: str, timeslot_id: str):
        self.course = course
        self.room_id = room_id
        self.timeslot_id = timeslot_id

    def clone(self) -> 'Gene':
        return Gene(self.course, self.room_id, self.timeslot_id)


class _FastAssignment:
    __slots__ = ("course_id", "cohort_id", "faculty_id", "room_id", "timeslot_id", "requires_lab")

    def __init__(self, course: Course, room_id: str, timeslot_id: str):
        self.course_id = course.course_id
        self.cohort_id = course.cohort_id
        self.faculty_id = course.faculty_id
        self.room_id = room_id
        self.timeslot_id = timeslot_id
        self.requires_lab = course.requires_lab


class Individual:
    def __init__(self, genes: List[Gene]):
        self.genes = genes
        self.fitness: float = 0.0
        self.hard_violations: int = 0
        self.soft_violations: int = 0
        self.soft_penalties: float = 0.0
        self.total_penalty: float = 0.0

    def to_assignments(self, dataset: TimetableDataset, prefix: str = "GA_GENE") -> List[Assignment]:
        assignments: List[Assignment] = []
        for idx, g in enumerate(self.genes):
            rm = dataset.rooms.get(g.room_id)
            ts = dataset.timeslots.get(g.timeslot_id)
            assignments.append(Assignment(
                assignment_id=f"{prefix}_{idx}",
                course_id=g.course.course_id,
                course_name=g.course.course_name,
                cohort_id=g.course.cohort_id,
                faculty_id=g.course.faculty_id,
                room_id=g.room_id,
                timeslot_id=g.timeslot_id,
                day=ts.day if ts else "Mon",
                start_time=ts.start_time if ts else "09:00",
                end_time=ts.end_time if ts else "10:00",
                requires_lab=g.course.requires_lab,
                is_lab_room=rm.is_lab if rm else False
            ))
        return assignments

    def evaluate(self, dataset: TimetableDataset, weights: FitnessWeights = DEFAULT_WEIGHTS) -> float:
        fast_assignments = [_FastAssignment(g.course, g.room_id, g.timeslot_id) for g in self.genes]
        breakdown = evaluate_detailed_fitness(fast_assignments, dataset, weights)  # type: ignore[arg-type]
        self.fitness = breakdown.fitness_score
        self.hard_violations = breakdown.hard.violation_count
        self.soft_violations = breakdown.soft.violation_count
        self.soft_penalties = breakdown.soft.total_penalty
        self.total_penalty = breakdown.total_penalty
        return self.fitness


class GeneticAlgorithmScheduler:
    """
    Multi-Objective Genetic Algorithm for University Timetable Optimization:
    - Chromosome: Ordered list of session genes (course, room_id, timeslot_id)
    - Hard Objectives: Zero room/faculty/cohort clashes, lab match, capacity fit, faculty availability & weekly load
    - Soft Objectives: Faculty workload balancing, cohort & faculty gap minimization, snug room capacity fit,
                       balanced timeslot/weekday utilization, and course spread across days
    - Operators: Tournament Selection, Uniform Crossover, Conflict-Guided & Exploratory Mutation, Elitism
    - Reproducibility: Supports optional deterministic random seed
    """

    def __init__(
        self,
        dataset: TimetableDataset,
        population_size: int = 50,
        generations: int = 100,
        mutation_rate: float = 0.10,
        crossover_rate: float = 0.80,
        tournament_size: int = 4,
        elitism_count: int = 2,
        seed: Optional[int] = None,
        weights: FitnessWeights = DEFAULT_WEIGHTS,
    ):
        self.dataset = dataset
        self.population_size = max(2, population_size)
        self.generations = max(1, generations)
        self.mutation_rate = mutation_rate
        self.crossover_rate = crossover_rate
        self.tournament_size = tournament_size
        self.elitism_count = elitism_count
        self.seed = seed
        self.rng = random.Random(seed)
        self.weights = weights
        self.validator = ConstraintValidator(dataset)

        # Expand courses into 1-hour atomic sessions
        self.sessions: List[Course] = []
        for course in self.dataset.courses.values():
            for _ in range(course.credits):
                self.sessions.append(course)

        self.rooms_list = list(self.dataset.rooms.values())
        self.timeslots_list = sorted(self.dataset.timeslots.values(), key=lambda t: t.slot_index)

        # Precompute compatible rooms & timeslots per course
        self.course_rooms: Dict[str, List[Room]] = {}
        self.course_slots: Dict[str, List[Timeslot]] = {}

        for course in self.dataset.courses.values():
            cohort = self.dataset.cohorts.get(course.cohort_id)
            cohort_size = cohort.size if cohort else 0

            if course.requires_lab:
                rooms = [r for r in self.rooms_list if r.is_lab and r.capacity >= cohort_size]
                if not rooms:
                    rooms = [r for r in self.rooms_list if r.is_lab] or self.rooms_list
            else:
                rooms = [r for r in self.rooms_list if not r.is_lab and r.capacity >= cohort_size]
                if not rooms:
                    rooms = [r for r in self.rooms_list if r.capacity >= cohort_size] or self.rooms_list

            # Sort rooms by tightest capacity fit so candidates favor less wasted seats
            rooms.sort(key=lambda r: abs(r.capacity - cohort_size))
            self.course_rooms[course.course_id] = rooms

            faculty = self.dataset.faculty.get(course.faculty_id)
            if faculty and faculty.available_days:
                slots = [t for t in self.timeslots_list if t.day in faculty.available_days]
                self.course_slots[course.course_id] = slots if slots else self.timeslots_list
            else:
                self.course_slots[course.course_id] = self.timeslots_list

    def _random_gene(self, course: Course) -> Gene:
        rooms = self.course_rooms.get(course.course_id, self.rooms_list)
        slots = self.course_slots.get(course.course_id, self.timeslots_list)
        room = self.rng.choice(rooms)
        timeslot = self.rng.choice(slots)
        return Gene(course, room.room_id, timeslot.timeslot_id)

    def _guided_gene(self, course: Course, occupied_room: set, occupied_faculty: set, occupied_cohort: set, sample_k: int = 8) -> Gene:
        """Selects a low-conflict, capacity-appropriate (room, timeslot) candidate from a random sample."""
        rooms = self.course_rooms.get(course.course_id, self.rooms_list)
        slots = self.course_slots.get(course.course_id, self.timeslots_list)
        cohort = self.dataset.cohorts.get(course.cohort_id)
        cohort_size = cohort.size if cohort else 0

        best_gene: Optional[Gene] = None
        best_cost = float("inf")

        for _ in range(sample_k):
            rm = self.rng.choice(rooms)
            ts = self.rng.choice(slots)
            cost = 0.0
            if (rm.room_id, ts.timeslot_id) in occupied_room:
                cost += 250.0
            if (course.faculty_id, ts.timeslot_id) in occupied_faculty:
                cost += 250.0
            if (course.cohort_id, ts.timeslot_id) in occupied_cohort:
                cost += 250.0
            cost += max(0, rm.capacity - cohort_size) * 0.2
            if cost < best_cost:
                best_cost = cost
                best_gene = Gene(course, rm.room_id, ts.timeslot_id)
                if cost <= 1.0:
                    break

        return best_gene if best_gene is not None else self._random_gene(course)

    def _create_individual(self) -> Individual:
        genes = [self._random_gene(course) for course in self.sessions]
        ind = Individual(genes)
        ind.evaluate(self.dataset, self.weights)
        return ind

    def _tournament_select(self, population: List[Individual]) -> Individual:
        sample = self.rng.sample(population, min(self.tournament_size, len(population)))
        return max(sample, key=lambda ind: ind.fitness)

    def _crossover(self, parent1: Individual, parent2: Individual) -> Tuple[Individual, Individual]:
        if self.rng.random() > self.crossover_rate:
            return Individual([g.clone() for g in parent1.genes]), Individual([g.clone() for g in parent2.genes])

        child1_genes: List[Gene] = []
        child2_genes: List[Gene] = []

        for g1, g2 in zip(parent1.genes, parent2.genes):
            if self.rng.random() < 0.5:
                child1_genes.append(g1.clone())
                child2_genes.append(g2.clone())
            else:
                child1_genes.append(g2.clone())
                child2_genes.append(g1.clone())

        return Individual(child1_genes), Individual(child2_genes)

    def _mutate(self, ind: Individual):
        n = len(ind.genes)
        if n == 0:
            return

        # Build occupancy counts for guided conflict-resolving mutation
        room_counts = Counter((g.room_id, g.timeslot_id) for g in ind.genes)
        fac_counts = Counter((g.course.faculty_id, g.timeslot_id) for g in ind.genes)
        cohort_counts = Counter((g.course.cohort_id, g.timeslot_id) for g in ind.genes)

        occupied_room = set(room_counts.keys())
        occupied_fac = set(fac_counts.keys())
        occupied_cohort = set(cohort_counts.keys())

        conflicting_indices = [
            idx for idx, g in enumerate(ind.genes)
            if room_counts[(g.room_id, g.timeslot_id)] > 1
            or fac_counts[(g.course.faculty_id, g.timeslot_id)] > 1
            or cohort_counts[(g.course.cohort_id, g.timeslot_id)] > 1
        ]

        # Targeted conflict-resolution step on conflicting genes proportional to mutation activity
        if conflicting_indices and self.rng.random() < min(0.85, 0.25 + self.mutation_rate * 4.0):
            idx = self.rng.choice(conflicting_indices)
            old_g = ind.genes[idx]
            new_g = self._guided_gene(old_g.course, occupied_room, occupied_fac, occupied_cohort, sample_k=10)
            ind.genes[idx] = new_g
            occupied_room.add((new_g.room_id, new_g.timeslot_id))
            occupied_fac.add((new_g.course.faculty_id, new_g.timeslot_id))
            occupied_cohort.add((new_g.course.cohort_id, new_g.timeslot_id))

        # Standard gene-wise mutation with a mix of guided local search and random exploration
        for idx in range(n):
            if self.rng.random() < self.mutation_rate:
                course = ind.genes[idx].course
                if self.rng.random() < 0.65:
                    new_g = self._guided_gene(course, occupied_room, occupied_fac, occupied_cohort, sample_k=6)
                else:
                    new_g = self._random_gene(course)
                ind.genes[idx] = new_g
                occupied_room.add((new_g.room_id, new_g.timeslot_id))
                occupied_fac.add((course.faculty_id, new_g.timeslot_id))
                occupied_cohort.add((course.cohort_id, new_g.timeslot_id))

    def schedule(self) -> ScheduleResult:
        start_time = time.perf_counter()

        if not self.sessions or not self.rooms_list or not self.timeslots_list:
            violations, metrics = self.validator.validate([], 0.0)
            return ScheduleResult(
                algorithm="Genetic Algorithm Optimizer",
                assignments=[],
                metrics=metrics,
                violations=violations
            )

        # Initialize Population
        population: List[Individual] = [self._create_individual() for _ in range(self.population_size)]
        population.sort(key=lambda ind: ind.fitness, reverse=True)

        convergence_history: List[Dict[str, float]] = []
        sample_step = max(1, self.generations // 25)

        # Generational Evolution Loop
        for gen in range(self.generations):
            new_population: List[Individual] = []

            # Elitism: preserve top individuals untouched
            for i in range(min(self.elitism_count, len(population))):
                elite = Individual([g.clone() for g in population[i].genes])
                elite.fitness = population[i].fitness
                elite.hard_violations = population[i].hard_violations
                elite.soft_violations = population[i].soft_violations
                elite.soft_penalties = population[i].soft_penalties
                elite.total_penalty = population[i].total_penalty
                new_population.append(elite)

            # Breed remaining individuals
            while len(new_population) < self.population_size:
                p1 = self._tournament_select(population)
                p2 = self._tournament_select(population)
                c1, c2 = self._crossover(p1, p2)
                self._mutate(c1)
                c1.evaluate(self.dataset, self.weights)
                new_population.append(c1)

                if len(new_population) < self.population_size:
                    self._mutate(c2)
                    c2.evaluate(self.dataset, self.weights)
                    new_population.append(c2)

            new_population.sort(key=lambda ind: ind.fitness, reverse=True)
            population = new_population

            best = population[0]
            avg_fit = sum(ind.fitness for ind in population) / len(population)

            if gen % sample_step == 0 or gen == self.generations - 1 or (best.hard_violations == 0 and best.soft_penalties == 0):
                convergence_history.append({
                    "generation": gen + 1,
                    "best_fitness": round(best.fitness, 2),
                    "avg_fitness": round(avg_fit, 2),
                    "hard_violations": best.hard_violations,
                    "soft_violations": best.soft_violations,
                    "soft_penalties": round(best.soft_penalties, 2),
                })

            if best.hard_violations == 0 and best.soft_penalties == 0:
                break

        best_ind = population[0]
        final_assignments: List[Assignment] = []
        for idx, g in enumerate(best_ind.genes):
            rm = self.dataset.rooms.get(g.room_id)
            ts = self.dataset.timeslots.get(g.timeslot_id)
            final_assignments.append(Assignment(
                assignment_id=f"GA_{g.course.course_id}_{idx+1}_{uuid.uuid4().hex[:4]}",
                course_id=g.course.course_id,
                course_name=g.course.course_name,
                cohort_id=g.course.cohort_id,
                faculty_id=g.course.faculty_id,
                room_id=g.room_id,
                timeslot_id=g.timeslot_id,
                day=ts.day if ts else "Mon",
                start_time=ts.start_time if ts else "09:00",
                end_time=ts.end_time if ts else "10:00",
                requires_lab=g.course.requires_lab,
                is_lab_room=rm.is_lab if rm else False
            ))

        exec_time = (time.perf_counter() - start_time) * 1000.0
        violations, metrics = self.validator.validate(final_assignments, execution_time_ms=exec_time)

        return ScheduleResult(
            algorithm="Genetic Algorithm Optimizer",
            assignments=final_assignments,
            metrics=metrics,
            violations=violations,
            convergence_history=convergence_history
        )
