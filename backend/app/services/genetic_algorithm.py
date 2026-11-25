import time
import random
import uuid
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
from .fitness import evaluate_schedule_fitness

class Gene:
    def __init__(self, course: Course, room_id: str, timeslot_id: str):
        self.course = course
        self.room_id = room_id
        self.timeslot_id = timeslot_id

    def clone(self) -> 'Gene':
        return Gene(self.course, self.room_id, self.timeslot_id)

class Individual:
    def __init__(self, genes: List[Gene]):
        self.genes = genes
        self.fitness: float = 0.0
        self.hard_violations: int = 0
        self.soft_penalties: float = 0.0

    def evaluate(self, dataset: TimetableDataset) -> float:
        # Convert genes to light assignments for evaluation
        assignments = []
        for idx, g in enumerate(self.genes):
            rm = dataset.rooms.get(g.room_id)
            ts = dataset.timeslots.get(g.timeslot_id)
            assignments.append(Assignment(
                assignment_id=f"GA_GENE_{idx}",
                course_id=g.course.course_id,
                course_name=g.course.course_name,
                cohort_id=g.course.cohort_id,
                faculty_id=g.course.faculty_id,
                room_id=g.room_id,
                timeslot_id=g.timeslot_id,
                day=ts.day if ts else "",
                start_time=ts.start_time if ts else "",
                end_time=ts.end_time if ts else "",
                requires_lab=g.course.requires_lab,
                is_lab_room=rm.is_lab if rm else False
            ))

        self.fitness, self.hard_violations, self.soft_penalties = evaluate_schedule_fitness(assignments, dataset)
        return self.fitness

class GeneticAlgorithmScheduler:
    """
    Genetic Algorithm for University Timetable Optimization:
    - Chromosome: List of Course Session Genes (course, room, timeslot)
    - Population Size: Configurable (default 50)
    - Generations: Configurable (default 100)
    - Selection: Tournament Selection
    - Crossover: Uniform Crossover
    - Mutation: Random Timeslot & Room Perturbation
    - Elitism: Top individuals preserved directly into next generation
    """
    def __init__(
        self,
        dataset: TimetableDataset,
        population_size: int = 50,
        generations: int = 100,
        mutation_rate: float = 0.15,
        crossover_rate: float = 0.85,
        tournament_size: int = 4,
        elitism_count: int = 2
    ):
        self.dataset = dataset
        self.population_size = max(2, population_size)
        self.generations = max(1, generations)
        self.mutation_rate = mutation_rate
        self.crossover_rate = crossover_rate
        self.tournament_size = tournament_size
        self.elitism_count = elitism_count
        self.validator = ConstraintValidator(dataset)

        # Precompute lists
        self.sessions: List[Course] = []
        for course in self.dataset.courses.values():
            for _ in range(course.credits):
                self.sessions.append(course)

        self.rooms_list = list(self.dataset.rooms.values())
        self.timeslots_list = list(self.dataset.timeslots.values())
        self.lab_rooms = [r for r in self.rooms_list if r.is_lab]
        self.general_rooms = [r for r in self.rooms_list if not r.is_lab]

    def _random_gene(self, course: Course) -> Gene:
        # Choose room matching lab requirement
        if course.requires_lab and self.lab_rooms:
            room = random.choice(self.lab_rooms)
        elif self.general_rooms:
            room = random.choice(self.general_rooms)
        else:
            room = random.choice(self.rooms_list)

        faculty = self.dataset.faculty.get(course.faculty_id)
        if faculty and faculty.available_days:
            # Pick timeslot on available day if possible
            matching_slots = [t for t in self.timeslots_list if t.day in faculty.available_days]
            timeslot = random.choice(matching_slots) if matching_slots else random.choice(self.timeslots_list)
        else:
            timeslot = random.choice(self.timeslots_list)

        return Gene(course, room.room_id, timeslot.timeslot_id)

    def _create_individual(self) -> Individual:
        genes = [self._random_gene(course) for course in self.sessions]
        ind = Individual(genes)
        ind.evaluate(self.dataset)
        return ind

    def _tournament_select(self, population: List[Individual]) -> Individual:
        sample = random.sample(population, min(self.tournament_size, len(population)))
        return max(sample, key=lambda ind: ind.fitness)

    def _crossover(self, parent1: Individual, parent2: Individual) -> Tuple[Individual, Individual]:
        if random.random() > self.crossover_rate:
            return Individual([g.clone() for g in parent1.genes]), Individual([g.clone() for g in parent2.genes])

        child1_genes: List[Gene] = []
        child2_genes: List[Gene] = []

        for g1, g2 in zip(parent1.genes, parent2.genes):
            if random.random() < 0.5:
                child1_genes.append(g1.clone())
                child2_genes.append(g2.clone())
            else:
                child1_genes.append(g2.clone())
                child2_genes.append(g1.clone())

        return Individual(child1_genes), Individual(child2_genes)

    def _mutate(self, ind: Individual):
        for idx in range(len(ind.genes)):
            if random.random() < self.mutation_rate:
                ind.genes[idx] = self._random_gene(ind.genes[idx].course)

    def schedule(self) -> ScheduleResult:
        start_time = time.perf_counter()

        if not self.sessions or not self.rooms_list or not self.timeslots_list:
            return ScheduleResult(
                algorithm="Genetic Algorithm Optimizer",
                assignments=[],
                metrics=self.validator.validate([], 0.0)[1],
                violations=[]
            )

        # Initialize Population
        population: List[Individual] = [self._create_individual() for _ in range(self.population_size)]
        population.sort(key=lambda ind: ind.fitness, reverse=True)

        convergence_history: List[Dict[str, float]] = []

        # Generational Evolution Loop
        for gen in range(self.generations):
            new_population: List[Individual] = []

            # Elitism: retain top individuals
            for i in range(min(self.elitism_count, len(population))):
                new_population.append(Individual([g.clone() for g in population[i].genes]))

            # Breed remaining individuals
            while len(new_population) < self.population_size:
                p1 = self._tournament_select(population)
                p2 = self._tournament_select(population)
                c1, c2 = self._crossover(p1, p2)
                self._mutate(c1)
                self._mutate(c2)
                new_population.append(c1)
                if len(new_population) < self.population_size:
                    new_population.append(c2)

            # Evaluate new population
            for ind in new_population:
                ind.evaluate(self.dataset)

            new_population.sort(key=lambda ind: ind.fitness, reverse=True)
            population = new_population

            best = population[0]
            avg_fit = sum(ind.fitness for ind in population) / len(population)

            # Record history at intervals and key milestones
            if gen % max(1, self.generations // 20) == 0 or gen == self.generations - 1:
                convergence_history.append({
                    "generation": gen + 1,
                    "best_fitness": round(best.fitness, 2),
                    "avg_fitness": round(avg_fit, 2),
                    "hard_violations": best.hard_violations
                })

            # Early stopping if perfect fitness reached
            if best.hard_violations == 0 and best.soft_penalties == 0:
                break

        # Best Individual Schedule Construction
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
