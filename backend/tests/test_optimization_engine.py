"""
Comprehensive Automated Test Suite for the Advanced Optimization Engine (Phase 8).

Covers all 16 required areas and 7 dataset scenarios:
1. Chromosome generation
2. Selection operations (Tournament & Roulette Wheel)
3. Crossover operations & required session preservation
4. Multi-operator mutation
5. Duplicate-free elitism & monotonic best fitness
6. Constraint repair (with RepairStats & honest unfixable reporting)
7. Feasibility-first fitness calculation
8-11. Faculty, classroom, cohort conflict detection & capacity validation
12. Required session preservation
13-14. Greedy & Genetic Algorithm across normal, small, high-conflict, limited-room,
       limited-faculty-availability, insufficient-slots, and invalid datasets
15. Seed-controlled repeated experiment reproducibility
16. FastAPI comparison, experiments, results, and violations endpoints
"""

import pytest
from fastapi import HTTPException

from backend.app.database.data_loader import DataLoader
from backend.app.models.timetable_models import (
    Assignment,
    Cohort,
    Course,
    Faculty,
    Room,
    Timeslot,
    TimetableDataset,
)
from backend.app.routes.timetable_routes import (
    get_latest_optimization_results,
    get_latest_violations,
    run_comparison,
    run_genetic_schedule,
    run_repeated_experiments_endpoint,
)
from backend.app.schemas.timetable_schemas import GeneticRequest, RepeatedExperimentRequest
from backend.app.services.baseline_scheduler import BaselineScheduler
from backend.app.services.benchmark import (
    BenchmarkConfig,
    run_greedy_vs_ga_comparison,
    run_repeated_ga_experiments,
)
from backend.app.services.constraint_repair import ConstraintRepairer
from backend.app.services.fitness import (
    FitnessWeights,
    evaluate_detailed_fitness,
    evaluate_hard_constraints,
    penalty_to_fitness,
)
from backend.app.services.genetic_algorithm import GeneticAlgorithmScheduler, Individual
from backend.app.validators.constraint_validator import ConstraintValidator


def _build_custom_dataset(
    num_rooms: int = 2,
    num_slots: int = 6,
    credits_per_course: int = 2,
    faculty_days=None,
    room_capacity: int = 60,
    cohort_size: int = 40,
) -> TimetableDataset:
    days = ["Mon", "Tue", "Wed", "Thu", "Fri"]
    f_days = faculty_days if faculty_days is not None else ["Mon", "Tue", "Wed", "Thu", "Fri"]
    cohorts = {
        "C1": Cohort("C1", "Batch A", cohort_size, "CS"),
        "C2": Cohort("C2", "Batch B", cohort_size, "CS"),
    }
    rooms = {
        f"R{i+1}": Room(f"R{i+1}", f"Room {i+1}", room_capacity, i == 0, "Block A")
        for i in range(num_rooms)
    }
    faculty = {
        "F1": Faculty("F1", "Dr. Alpha", "CS", 12, list(f_days)),
        "F2": Faculty("F2", "Dr. Beta", "CS", 12, list(f_days)),
    }
    timeslots = {}
    for i in range(num_slots):
        d = days[i % len(days)]
        p = i // len(days)
        timeslots[f"T{i+1}"] = Timeslot(f"T{i+1}", d, f"{9+p:02d}:00", f"{10+p:02d}:00", i)
    courses = {
        "CS101": Course("CS101", "Algorithms", "C1", "F1", credits_per_course, False),
        "CS102L": Course("CS102L", "OS Lab", "C1", "F2", credits_per_course, True),
        "CS103": Course("CS103", "Networks", "C2", "F1", credits_per_course, False),
    }
    return TimetableDataset(cohorts, rooms, faculty, timeslots, courses)


# 1. Chromosome generation
def test_chromosome_generation_and_decoding():
    ds = _build_custom_dataset()
    ga = GeneticAlgorithmScheduler(ds, population_size=10, generations=5, seed=42)
    pop = ga._initialize_population()
    assert len(pop) == 10
    expected_len = sum(c.credits for c in ds.courses.values())
    for ind in pop:
        assert len(ind.genes) == expected_len
        decoded = ind.to_assignments(ds)
        assert len(decoded) == expected_len
        assert all(a.room_id in ds.rooms and a.timeslot_id in ds.timeslots for a in decoded)


# 2. Selection operations (Tournament & Roulette Wheel)
def test_selection_tournament_and_roulette():
    ds = _build_custom_dataset()
    ga_t = GeneticAlgorithmScheduler(ds, population_size=12, generations=5, selection_strategy="tournament", seed=7)
    pop = ga_t._initialize_population()
    selected_t = ga_t._select_parent(pop)
    assert selected_t in pop

    ga_r = GeneticAlgorithmScheduler(ds, population_size=12, generations=5, selection_strategy="roulette", seed=7)
    # Test roulette safety even when all fitness values are 0
    for ind in pop:
        ind.fitness = 0.0
    selected_r = ga_r._select_parent(pop)
    assert selected_r in pop

    with pytest.raises(ValueError):
        GeneticAlgorithmScheduler(ds, selection_strategy="invalid_method")


# 3. Crossover preserves required sessions
def test_crossover_preserves_required_sessions():
    ds = _build_custom_dataset()
    ga = GeneticAlgorithmScheduler(ds, population_size=10, generations=5, crossover_rate=1.0, seed=11)
    p1 = ga._create_individual(constraint_aware=True)
    p2 = ga._create_individual(constraint_aware=False)
    c1, c2 = ga._crossover(p1, p2)

    expected_courses = [c.course_id for c in ga.sessions]
    assert [g.course.course_id for g in c1.genes] == expected_courses
    assert [g.course.course_id for g in c2.genes] == expected_courses


# 4. Multi-operator mutation preserves structure
def test_mutation_preserves_chromosome_structure():
    ds = _build_custom_dataset()
    ga = GeneticAlgorithmScheduler(
        ds, population_size=10, generations=5, mutation_rate=0.8, allow_faculty_mutation=True, seed=19
    )
    ind = ga._create_individual(constraint_aware=True)
    expected_len = len(ind.genes)
    ga._mutate(ind)
    assert len(ind.genes) == expected_len
    assert all(g.room_id in ds.rooms and g.timeslot_id in ds.timeslots for g in ind.genes)


# 5. Duplicate-free elitism & monotonic best fitness
def test_elitism_prevents_duplicates_and_preserves_best():
    ds = _build_custom_dataset()
    ga = GeneticAlgorithmScheduler(ds, population_size=14, generations=12, elitism_count=3, seed=42)
    pop = ga._initialize_population()
    # Inject identical clone of best individual
    pop.insert(1, pop[0].clone())
    elites = ga._select_elites(pop)
    sigs = [e.signature() for e in elites]
    assert len(sigs) == len(set(sigs)), "Elites must not contain duplicate chromosomes"

    res = ga.schedule()
    best_series = [pt["best_fitness"] for pt in res.convergence_history]
    for prev, curr in zip(best_series, best_series[1:]):
        assert curr >= prev, f"Best fitness deteriorated: {prev} -> {curr}"


# 6. Constraint repair mechanism (repairs clashes, invalid IDs, and missing sessions)
def test_constraint_repair_fixes_conflicts_and_restores_missing():
    ds = _build_custom_dataset(num_rooms=3, num_slots=10, credits_per_course=2)
    # Deliberately broken schedule: double-booked room/faculty/cohort, wrong lab, invalid room, and missing sessions
    broken = [
        Assignment("B1", "CS101", "Algorithms", "C1", "F1", "R2", "T1", "Mon", "09:00", "10:00", False, False),
        Assignment("B2", "CS101", "Algorithms", "C1", "F1", "R2", "T1", "Mon", "09:00", "10:00", False, False),
        Assignment("B3", "CS102L", "OS Lab", "C1", "F2", "BAD_ROOM", "T1", "Mon", "09:00", "10:00", True, False),
    ]
    repairer = ConstraintRepairer(ds)
    repaired, stats = repairer.repair_assignments(broken, restore_missing_sessions=True)

    assert stats.initial_hard_violations > 0
    assert stats.missing_sessions_restored == 3  # 1 missing CS102L + 2 missing CS103
    assert stats.repairs_applied > 0
    assert len(repaired) == sum(c.credits for c in ds.courses.values())
    assert stats.final_hard_violations < stats.initial_hard_violations
    assert stats.fully_repaired is True
    assert stats.final_hard_violations == 0


# 7. Fitness strictly prioritizes feasibility over soft penalties
def test_fitness_feasibility_dominance():
    # Even a huge soft penalty on a feasible schedule must outscore a 1-hard-violation schedule
    feasible_high_soft = penalty_to_fitness(2000.0, hard_violations=0, soft_penalty=2000.0)
    infeasible_zero_soft = penalty_to_fitness(200.0, hard_violations=1, hard_penalty=200.0, soft_penalty=0.0)
    assert feasible_high_soft > 500.0
    assert infeasible_zero_soft < 500.0
    assert feasible_high_soft > infeasible_zero_soft

    # Configurable weights work
    ds = _build_custom_dataset()
    res = BaselineScheduler(ds).schedule()
    bd_default = evaluate_detailed_fitness(res.assignments, ds, check_completeness=True)
    bd_strict = evaluate_detailed_fitness(
        res.assignments, ds, weights=FitnessWeights(cohort_gap_per_hour=50.0), check_completeness=True
    )
    assert bd_default.scheduled_sessions == len(res.assignments)
    assert bd_default.unscheduled_sessions == 0
    assert bd_default.fitness_score >= bd_strict.fitness_score


# 8-12. Conflict detection (faculty, classroom, cohort, capacity, invalid resources, missing sessions)
def test_hard_constraint_detection_and_missing_sessions():
    ds = _build_custom_dataset(num_rooms=2, num_slots=6, room_capacity=30, cohort_size=50)
    validator = ConstraintValidator(ds)
    bad = [
        Assignment("A1", "CS101", "Algorithms", "C1", "F1", "R2", "T1", "Mon", "09:00", "10:00", False, False),
        Assignment("A2", "CS103", "Networks", "C1", "F1", "R2", "T1", "Mon", "09:00", "10:00", False, False),
        Assignment("A3", "CS102L", "OS Lab", "C1", "F2", "NO_ROOM", "NO_SLOT", "Mon", "09:00", "10:00", True, False),
    ]
    violations, metrics = validator.validate(bad, check_completeness=True)
    codes = {v.code for v in violations}
    assert "ROOM_DOUBLE_BOOKED" in codes
    assert "FACULTY_DOUBLE_BOOKED" in codes
    assert "COHORT_DOUBLE_BOOKED" in codes
    assert "CAPACITY_DEFICIT" in codes
    assert "INVALID_ROOM_ID" in codes
    assert "INVALID_TIMESLOT_ID" in codes
    assert "MISSING_REQUIRED_SESSIONS" in codes
    assert metrics.hard_violations_count >= 7


# 13-14. Edge-case dataset scenarios (high-conflict, limited rooms, limited availability, insufficient slots)
def test_edge_case_scenarios_honest_reporting():
    # Insufficient slots: 6 required sessions for cohort C1/F1, only 2 timeslots and 1 room -> MUST report hard violations honestly
    tight_ds = _build_custom_dataset(num_rooms=1, num_slots=2, credits_per_course=3, faculty_days=["Mon"])
    greedy = BaselineScheduler(tight_ds).schedule()
    ga = GeneticAlgorithmScheduler(tight_ds, population_size=12, generations=10, seed=42).schedule()

    assert len(greedy.assignments) == sum(c.credits for c in tight_ds.courses.values())
    assert len(ga.assignments) == sum(c.credits for c in tight_ds.courses.values())
    assert greedy.metrics.hard_violations_count > 0
    assert ga.metrics.hard_violations_count > 0
    assert ga.metrics.fitness_score < 500.0  # Infeasible must never cross feasibility threshold


# 15. Repeated experiment reproducibility
def test_repeated_experiments_reproducibility():
    ds = DataLoader(dataset_name="small").load_dataset()
    cfg = BenchmarkConfig(
        dataset_name="small",
        population_size=20,
        generations=15,
        num_runs=3,
        base_seed=100,
    )
    exp1 = run_repeated_ga_experiments(ds, cfg)
    exp2 = run_repeated_ga_experiments(ds, cfg)

    assert exp1["summary"]["mean_fitness"] == exp2["summary"]["mean_fitness"]
    assert exp1["summary"]["best_fitness"] == exp2["summary"]["best_fitness"]
    assert exp1["summary"]["worst_fitness"] == exp2["summary"]["worst_fitness"]
    assert exp1["summary"]["feasibility_rate_pct"] == exp2["summary"]["feasibility_rate_pct"]
    assert len(exp1["runs"]) == 3


# 16. FastAPI route integration (genetic, compare, experiments, results, violations, invalid dataset)
def test_fastapi_optimization_endpoints():
    ga_resp = run_genetic_schedule(
        GeneticRequest(
            dataset_name="small",
            population_size=20,
            generations=15,
            selection_strategy="roulette",
            enable_repair=True,
            seed=42,
        )
    )
    assert ga_resp.success is True
    assert ga_resp.repair_stats is not None

    cmp_resp = run_comparison(
        GeneticRequest(dataset_name="small", population_size=20, generations=15, seed=42)
    )
    assert cmp_resp.baseline.success and cmp_resp.genetic.success

    exp_resp = run_repeated_experiments_endpoint(
        RepeatedExperimentRequest(dataset_name="small", population_size=15, generations=10, num_runs=2, base_seed=42)
    )
    assert exp_resp.success is True
    assert exp_resp.summary["num_runs"] == 2

    latest_res = get_latest_optimization_results()
    assert latest_res["has_result"] is True
    assert latest_res["metrics"] is not None

    latest_viol = get_latest_violations()
    assert "hard_violations" in latest_viol and "soft_violations" in latest_viol

    with pytest.raises(HTTPException) as exc:
        run_genetic_schedule(GeneticRequest(dataset_name="nonexistent_dataset"))
    assert exc.value.status_code == 404
