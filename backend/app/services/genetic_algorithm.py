import random
import time
import uuid
from collections import Counter
from typing import Dict, List, Optional, Tuple

from ..models.timetable_models import (
    Assignment,
    Course,
    Faculty,
    Room,
    ScheduleResult,
    Timeslot,
    TimetableDataset,
)
from ..validators.constraint_validator import ConstraintValidator
from .constraint_repair import ConstraintRepairer, RepairStats
from .fitness import DEFAULT_WEIGHTS, FitnessWeights, evaluate_detailed_fitness


class Gene:
    """
    Atomic timetable gene representing one scheduled course session:
    (course, room_id, timeslot_id, faculty_id).
    """

    __slots__ = ("course", "room_id", "timeslot_id", "faculty_id")

    def __init__(
        self,
        course: Course,
        room_id: str,
        timeslot_id: str,
        faculty_id: Optional[str] = None,
    ):
        self.course = course
        self.room_id = room_id
        self.timeslot_id = timeslot_id
        self.faculty_id = faculty_id or course.faculty_id

    def clone(self) -> "Gene":
        return Gene(self.course, self.room_id, self.timeslot_id, self.faculty_id)


class _FastAssignment:
    __slots__ = ("course_id", "cohort_id", "faculty_id", "room_id", "timeslot_id", "requires_lab")

    def __init__(self, gene: Gene):
        self.course_id = gene.course.course_id
        self.cohort_id = gene.course.cohort_id
        self.faculty_id = gene.faculty_id
        self.room_id = gene.room_id
        self.timeslot_id = gene.timeslot_id
        self.requires_lab = gene.course.requires_lab


class Individual:
    def __init__(self, genes: List[Gene]):
        self.genes = genes
        self.fitness: float = 0.0
        self.hard_violations: int = 0
        self.soft_violations: int = 0
        self.soft_penalties: float = 0.0
        self.total_penalty: float = 0.0

    def signature(self) -> Tuple[Tuple[str, str, str, str], ...]:
        """Hashable chromosome signature used to prevent duplicate elites/clones."""
        return tuple(
            (g.course.course_id, g.room_id, g.timeslot_id, g.faculty_id)
            for g in self.genes
        )

    def clone(self) -> "Individual":
        copy = Individual([g.clone() for g in self.genes])
        copy.fitness = self.fitness
        copy.hard_violations = self.hard_violations
        copy.soft_violations = self.soft_violations
        copy.soft_penalties = self.soft_penalties
        copy.total_penalty = self.total_penalty
        return copy

    def to_assignments(self, dataset: TimetableDataset, prefix: str = "GA_GENE") -> List[Assignment]:
        assignments: List[Assignment] = []
        for idx, g in enumerate(self.genes):
            rm = dataset.rooms.get(g.room_id)
            ts = dataset.timeslots.get(g.timeslot_id)
            assignments.append(
                Assignment(
                    assignment_id=f"{prefix}_{idx}",
                    course_id=g.course.course_id,
                    course_name=g.course.course_name,
                    cohort_id=g.course.cohort_id,
                    faculty_id=g.faculty_id,
                    room_id=g.room_id,
                    timeslot_id=g.timeslot_id,
                    day=ts.day if ts else "Mon",
                    start_time=ts.start_time if ts else "09:00",
                    end_time=ts.end_time if ts else "10:00",
                    requires_lab=g.course.requires_lab,
                    is_lab_room=rm.is_lab if rm else False,
                )
            )
        return assignments

    def evaluate(
        self,
        dataset: TimetableDataset,
        weights: FitnessWeights = DEFAULT_WEIGHTS,
        check_completeness: bool = True,
    ) -> float:
        fast_assignments = [_FastAssignment(g) for g in self.genes]
        breakdown = evaluate_detailed_fitness(
            fast_assignments, dataset, weights, check_completeness=check_completeness  # type: ignore[arg-type]
        )
        self.fitness = breakdown.fitness_score
        self.hard_violations = breakdown.hard.violation_count
        self.soft_violations = breakdown.soft.violation_count
        self.soft_penalties = breakdown.soft.total_penalty
        self.total_penalty = breakdown.total_penalty
        return self.fitness


class GeneticAlgorithmScheduler:
    """
    Advanced Multi-Objective Genetic Algorithm for University Timetable Optimization:
    - Chromosome: Fixed-length ordered session gene list preserving all required course credits
    - Initialization: Constraint-aware diverse population with duplicate avoidance
    - Selection: Configurable Tournament Selection (default) or Roulette Wheel Selection
    - Crossover: Timetable-aware uniform crossover preserving required sessions
    - Mutation: Multi-operator mutation (timeslot shift, room change, day change, compatible swap,
                and optional permitted faculty reassignment)
    - Elitism: Duplicate-free elite preservation guaranteeing monotonic best fitness
    - Constraint Repair: Post-operator repair engine with detailed RepairStats
    """

    VALID_SELECTION_STRATEGIES = ("tournament", "roulette")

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
        selection_strategy: str = "tournament",
        enable_repair: bool = True,
        repair_probability: float = 0.35,
        allow_faculty_mutation: bool = False,
    ):
        if selection_strategy not in self.VALID_SELECTION_STRATEGIES:
            raise ValueError(
                f"Invalid selection_strategy '{selection_strategy}'. "
                f"Expected one of {self.VALID_SELECTION_STRATEGIES}."
            )

        self.dataset = dataset
        self.population_size = max(2, population_size)
        self.generations = max(1, generations)
        self.mutation_rate = max(0.0, min(1.0, mutation_rate))
        self.crossover_rate = max(0.0, min(1.0, crossover_rate))
        self.tournament_size = max(2, tournament_size)
        self.elitism_count = max(0, min(elitism_count, self.population_size - 1))
        self.seed = seed
        self.rng = random.Random(seed)
        self.weights = weights
        self.selection_strategy = selection_strategy
        self.enable_repair = enable_repair
        self.repair_probability = max(0.0, min(1.0, repair_probability))
        self.allow_faculty_mutation = allow_faculty_mutation

        self.validator = ConstraintValidator(dataset)
        self.repairer = ConstraintRepairer(dataset, weights=weights, max_passes=2)
        self.last_repair_stats: RepairStats = RepairStats()

        # Expand courses into 1-hour atomic sessions (ordered deterministically)
        self.sessions: List[Course] = []
        for course in self.dataset.courses.values():
            for _ in range(course.credits):
                self.sessions.append(course)

        self.rooms_list = list(self.dataset.rooms.values())
        self.timeslots_list = sorted(self.dataset.timeslots.values(), key=lambda t: t.slot_index)

        # Precompute compatible rooms, timeslots, and optional department faculty per course
        self.course_rooms: Dict[str, List[Room]] = {}
        self.course_slots: Dict[str, List[Timeslot]] = {}
        self.course_alt_faculty: Dict[str, List[Faculty]] = {}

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

            rooms.sort(key=lambda r: abs(r.capacity - cohort_size))
            self.course_rooms[course.course_id] = rooms

            faculty = self.dataset.faculty.get(course.faculty_id)
            if faculty and faculty.available_days:
                slots = [t for t in self.timeslots_list if t.day in faculty.available_days]
                self.course_slots[course.course_id] = slots if slots else self.timeslots_list
            else:
                self.course_slots[course.course_id] = self.timeslots_list

            if faculty:
                self.course_alt_faculty[course.course_id] = [
                    f for f in self.dataset.faculty.values() if f.department == faculty.department
                ]
            else:
                self.course_alt_faculty[course.course_id] = []

    def _random_gene(self, course: Course) -> Gene:
        rooms = self.course_rooms.get(course.course_id, self.rooms_list)
        slots = self.course_slots.get(course.course_id, self.timeslots_list)
        room = self.rng.choice(rooms)
        timeslot = self.rng.choice(slots)
        return Gene(course, room.room_id, timeslot.timeslot_id, course.faculty_id)

    def _guided_gene(
        self,
        course: Course,
        occupied_room: set,
        occupied_faculty: set,
        occupied_cohort: set,
        sample_k: int = 8,
    ) -> Gene:
        """Selects a low-conflict, capacity-appropriate (room, timeslot) candidate."""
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
                best_gene = Gene(course, rm.room_id, ts.timeslot_id, course.faculty_id)
                if cost <= 1.0:
                    break

        return best_gene if best_gene is not None else self._random_gene(course)

    def _create_individual(self, constraint_aware: bool = True) -> Individual:
        """
        Generates a candidate chromosome.
        When constraint_aware=True, assigns sessions sequentially using guided
        conflict-avoiding picks in a randomized order to build diverse, high-validity seeds.
        """
        if not constraint_aware:
            genes = [self._random_gene(course) for course in self.sessions]
        else:
            n = len(self.sessions)
            genes_opt: List[Optional[Gene]] = [None] * n
            order = list(range(n))
            self.rng.shuffle(order)

            occ_room: set = set()
            occ_fac: set = set()
            occ_coh: set = set()

            for idx in order:
                course = self.sessions[idx]
                g = self._guided_gene(course, occ_room, occ_fac, occ_coh, sample_k=8)
                genes_opt[idx] = g
                occ_room.add((g.room_id, g.timeslot_id))
                occ_fac.add((g.faculty_id, g.timeslot_id))
                occ_coh.add((course.cohort_id, g.timeslot_id))

            genes = [g for g in genes_opt if g is not None]

        ind = Individual(genes)
        ind.evaluate(self.dataset, self.weights)
        return ind

    def _initialize_population(self) -> List[Individual]:
        """
        Creates a diverse initial population combining constraint-aware (~70%)
        and exploratory random (~30%) individuals while avoiding duplicates.
        """
        population: List[Individual] = []
        seen_signatures: set = set()
        guided_target = int(self.population_size * 0.7)

        for i in range(self.population_size):
            use_guided = i < guided_target
            ind = self._create_individual(constraint_aware=use_guided)
            sig = ind.signature()
            retries = 0
            while sig in seen_signatures and retries < 4:
                ind = self._create_individual(constraint_aware=False)
                sig = ind.signature()
                retries += 1
            seen_signatures.add(sig)
            population.append(ind)

        population.sort(key=lambda item: item.fitness, reverse=True)
        return population

    def _tournament_select(self, population: List[Individual]) -> Individual:
        sample = self.rng.sample(population, min(self.tournament_size, len(population)))
        return max(sample, key=lambda ind: ind.fitness)

    def _roulette_select(self, population: List[Individual]) -> Individual:
        """
        Fitness-proportionate Roulette Wheel Selection with safe positive shifting
        so zero/low fitness values never cause division-by-zero errors.
        """
        min_fit = min(ind.fitness for ind in population)
        shift = (1.0 - min_fit) if min_fit <= 0.0 else 0.0
        weights = [max(0.01, ind.fitness + shift) for ind in population]
        total = sum(weights)
        if total <= 0.0:
            return self.rng.choice(population)

        pick = self.rng.uniform(0.0, total)
        cumulative = 0.0
        for ind, w in zip(population, weights):
            cumulative += w
            if cumulative >= pick:
                return ind
        return population[-1]

    def _select_parent(self, population: List[Individual]) -> Individual:
        if self.selection_strategy == "roulette":
            return self._roulette_select(population)
        return self._tournament_select(population)

    def _crossover(self, parent1: Individual, parent2: Individual) -> Tuple[Individual, Individual]:
        """
        Timetable-aware uniform crossover. Because both parents share the exact
        indexed session template (self.sessions), swapping aligned genes preserves
        100% of required course sessions without dropping or duplicating courses.
        """
        if self.rng.random() > self.crossover_rate or len(parent1.genes) != len(parent2.genes):
            return parent1.clone(), parent2.clone()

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

    def _mutate(self, ind: Individual) -> None:
        """
        Multi-operator timetable-aware mutation:
        1. Targeted repair-biased mutation on conflicting genes
        2. Gene-level operators: change timeslot, change classroom, change day,
           swap two compatible assignments, or (if enabled) permitted faculty change
        """
        n = len(ind.genes)
        if n == 0:
            return

        room_counts = Counter((g.room_id, g.timeslot_id) for g in ind.genes)
        fac_counts = Counter((g.faculty_id, g.timeslot_id) for g in ind.genes)
        cohort_counts = Counter((g.course.cohort_id, g.timeslot_id) for g in ind.genes)

        occupied_room = set(room_counts.keys())
        occupied_fac = set(fac_counts.keys())
        occupied_cohort = set(cohort_counts.keys())

        conflicting_indices = [
            idx for idx, g in enumerate(ind.genes)
            if room_counts[(g.room_id, g.timeslot_id)] > 1
            or fac_counts[(g.faculty_id, g.timeslot_id)] > 1
            or cohort_counts[(g.course.cohort_id, g.timeslot_id)] > 1
        ]

        # Targeted conflict-resolution step
        if conflicting_indices and self.rng.random() < min(0.85, 0.25 + self.mutation_rate * 4.0):
            idx = self.rng.choice(conflicting_indices)
            old_g = ind.genes[idx]
            new_g = self._guided_gene(
                old_g.course, occupied_room, occupied_fac, occupied_cohort, sample_k=10
            )
            ind.genes[idx] = new_g
            occupied_room.add((new_g.room_id, new_g.timeslot_id))
            occupied_fac.add((new_g.faculty_id, new_g.timeslot_id))
            occupied_cohort.add((new_g.course.cohort_id, new_g.timeslot_id))

        # Gene-wise multi-operator mutation
        for idx in range(n):
            if self.rng.random() >= self.mutation_rate:
                continue

            g = ind.genes[idx]
            course = g.course
            rooms = self.course_rooms.get(course.course_id, self.rooms_list)
            slots = self.course_slots.get(course.course_id, self.timeslots_list)

            op_roll = self.rng.random()
            if op_roll < 0.35:
                # Operator 1: Guided low-conflict move
                new_g = self._guided_gene(course, occupied_room, occupied_fac, occupied_cohort, sample_k=6)
                ind.genes[idx] = new_g
            elif op_roll < 0.55 and slots:
                # Operator 2: Change timeslot only (keep classroom)
                ts = self.rng.choice(slots)
                ind.genes[idx] = Gene(course, g.room_id, ts.timeslot_id, g.faculty_id)
            elif op_roll < 0.72 and rooms:
                # Operator 3: Change classroom only (keep timeslot)
                rm = self.rng.choice(rooms)
                ind.genes[idx] = Gene(course, rm.room_id, g.timeslot_id, g.faculty_id)
            elif op_roll < 0.86 and slots:
                # Operator 4: Change day to a different available day
                cur_ts = self.dataset.timeslots.get(g.timeslot_id)
                cur_day = cur_ts.day if cur_ts else None
                diff_day_slots = [s for s in slots if s.day != cur_day]
                chosen_ts = self.rng.choice(diff_day_slots) if diff_day_slots else self.rng.choice(slots)
                ind.genes[idx] = Gene(course, g.room_id, chosen_ts.timeslot_id, g.faculty_id)
            elif n >= 2:
                # Operator 5: Swap timeslots between two compatible assignments
                other_idx = self.rng.randrange(n)
                if other_idx != idx:
                    other = ind.genes[other_idx]
                    ts_a = self.dataset.timeslots.get(g.timeslot_id)
                    ts_b = self.dataset.timeslots.get(other.timeslot_id)
                    fac_a = self.dataset.faculty.get(g.faculty_id)
                    fac_b = self.dataset.faculty.get(other.faculty_id)
                    ok_a = ts_b is not None and (not fac_a or not fac_a.available_days or ts_b.day in fac_a.available_days)
                    ok_b = ts_a is not None and (not fac_b or not fac_b.available_days or ts_a.day in fac_b.available_days)
                    if ok_a and ok_b:
                        ind.genes[idx] = Gene(g.course, g.room_id, other.timeslot_id, g.faculty_id)
                        ind.genes[other_idx] = Gene(other.course, other.room_id, g.timeslot_id, other.faculty_id)

            # Optional Operator 6: Permitted faculty reassignment
            if self.allow_faculty_mutation and self.rng.random() < 0.15:
                alts = self.course_alt_faculty.get(course.course_id, [])
                if len(alts) > 1:
                    alt_f = self.rng.choice(alts)
                    ind.genes[idx] = Gene(
                        ind.genes[idx].course,
                        ind.genes[idx].room_id,
                        ind.genes[idx].timeslot_id,
                        alt_f.faculty_id,
                    )

            updated = ind.genes[idx]
            occupied_room.add((updated.room_id, updated.timeslot_id))
            occupied_fac.add((updated.faculty_id, updated.timeslot_id))
            occupied_cohort.add((updated.course.cohort_id, updated.timeslot_id))

    def _repair_individual(self, ind: Individual) -> RepairStats:
        """Applies ConstraintRepairer to an individual if it has hard violations."""
        if ind.hard_violations == 0:
            return RepairStats(
                initial_hard_violations=0, final_hard_violations=0, fully_repaired=True
            )
        raw_assignments = ind.to_assignments(self.dataset, prefix="REP")
        repaired_assignments, stats = self.repairer.repair_assignments(
            raw_assignments, restore_missing_sessions=False
        )
        if stats.repairs_applied > 0 and len(repaired_assignments) == len(ind.genes):
            for idx, a in enumerate(repaired_assignments):
                ind.genes[idx].room_id = a.room_id
                ind.genes[idx].timeslot_id = a.timeslot_id
                ind.genes[idx].faculty_id = a.faculty_id
            ind.evaluate(self.dataset, self.weights)
        return stats

    def _select_elites(self, population: List[Individual]) -> List[Individual]:
        """Selects up to elitism_count top distinct individuals (avoiding duplicate clones)."""
        elites: List[Individual] = []
        seen: set = set()
        for ind in population:
            if len(elites) >= self.elitism_count:
                break
            sig = ind.signature()
            if sig not in seen:
                seen.add(sig)
                elites.append(ind.clone())
        return elites

    def schedule(self) -> ScheduleResult:
        start_time = time.perf_counter()

        if not self.sessions or not self.rooms_list or not self.timeslots_list:
            violations, metrics = self.validator.validate([], 0.0, check_completeness=True)
            return ScheduleResult(
                algorithm="Genetic Algorithm Optimizer",
                assignments=[],
                metrics=metrics,
                violations=violations,
            )

        population = self._initialize_population()
        convergence_history: List[Dict[str, float]] = []
        sample_step = max(1, self.generations // 25)

        total_repair_attempts = 0
        total_repairs_applied = 0

        for gen in range(self.generations):
            new_population: List[Individual] = self._select_elites(population)

            while len(new_population) < self.population_size:
                p1 = self._select_parent(population)
                p2 = self._select_parent(population)
                c1, c2 = self._crossover(p1, p2)

                self._mutate(c1)
                c1.evaluate(self.dataset, self.weights)
                if self.enable_repair and c1.hard_violations > 0 and self.rng.random() < self.repair_probability:
                    st = self._repair_individual(c1)
                    total_repair_attempts += st.attempts
                    total_repairs_applied += st.repairs_applied
                new_population.append(c1)

                if len(new_population) < self.population_size:
                    self._mutate(c2)
                    c2.evaluate(self.dataset, self.weights)
                    if self.enable_repair and c2.hard_violations > 0 and self.rng.random() < self.repair_probability:
                        st = self._repair_individual(c2)
                        total_repair_attempts += st.attempts
                        total_repairs_applied += st.repairs_applied
                    new_population.append(c2)

            new_population.sort(key=lambda ind: ind.fitness, reverse=True)
            population = new_population

            best = population[0]
            avg_fit = sum(ind.fitness for ind in population) / len(population)

            if (
                gen % sample_step == 0
                or gen == self.generations - 1
                or (best.hard_violations == 0 and best.soft_penalties == 0)
            ):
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

        # Final guaranteed repair pass if best individual still has hard violations
        final_repair_stats = RepairStats(
            attempts=total_repair_attempts,
            repairs_applied=total_repairs_applied,
            initial_hard_violations=best_ind.hard_violations,
            final_hard_violations=best_ind.hard_violations,
            fully_repaired=best_ind.hard_violations == 0,
        )
        if self.enable_repair and best_ind.hard_violations > 0:
            st = self._repair_individual(best_ind)
            final_repair_stats.attempts += st.attempts
            final_repair_stats.repairs_applied += st.repairs_applied
            final_repair_stats.missing_sessions_restored = st.missing_sessions_restored
            final_repair_stats.final_hard_violations = st.final_hard_violations
            final_repair_stats.fully_repaired = st.fully_repaired
            final_repair_stats.remaining_violation_codes = st.remaining_violation_codes

        self.last_repair_stats = final_repair_stats

        final_assignments: List[Assignment] = []
        for idx, g in enumerate(best_ind.genes):
            rm = self.dataset.rooms.get(g.room_id)
            ts = self.dataset.timeslots.get(g.timeslot_id)
            final_assignments.append(
                Assignment(
                    assignment_id=f"GA_{g.course.course_id}_{idx+1}_{uuid.uuid4().hex[:4]}",
                    course_id=g.course.course_id,
                    course_name=g.course.course_name,
                    cohort_id=g.course.cohort_id,
                    faculty_id=g.faculty_id,
                    room_id=g.room_id,
                    timeslot_id=g.timeslot_id,
                    day=ts.day if ts else "Mon",
                    start_time=ts.start_time if ts else "09:00",
                    end_time=ts.end_time if ts else "10:00",
                    requires_lab=g.course.requires_lab,
                    is_lab_room=rm.is_lab if rm else False,
                )
            )

        exec_time = (time.perf_counter() - start_time) * 1000.0
        violations, metrics = self.validator.validate(
            final_assignments, execution_time_ms=exec_time, check_completeness=True
        )

        return ScheduleResult(
            algorithm="Genetic Algorithm Optimizer",
            assignments=final_assignments,
            metrics=metrics,
            violations=violations,
            convergence_history=convergence_history,
        )
