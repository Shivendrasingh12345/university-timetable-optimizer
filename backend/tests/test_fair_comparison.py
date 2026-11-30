from pathlib import Path

from backend.app.database.data_loader import DataLoader
from backend.app.services.baseline_scheduler import BaselineScheduler
from backend.app.services.genetic_algorithm import GeneticAlgorithmScheduler
from backend.app.validators.constraint_validator import ConstraintValidator


def test_fair_comparison_same_inputs_and_validator():
    dataset = DataLoader(dataset_name="small").load_dataset()
    validator = ConstraintValidator(dataset)
    required = sum(c.credits for c in dataset.courses.values())

    greedy_res = BaselineScheduler(dataset).schedule(sort_strategy="degree")
    ga_res = GeneticAlgorithmScheduler(
        dataset=dataset, population_size=25, generations=40, mutation_rate=0.01, seed=42
    ).schedule()

    _, g_metrics = validator.validate(greedy_res.assignments, greedy_res.metrics.execution_time_ms)
    _, ga_metrics = validator.validate(ga_res.assignments, ga_res.metrics.execution_time_ms)

    assert len(greedy_res.assignments) == required
    assert len(ga_res.assignments) == required
    assert g_metrics.hard_violations_count >= 0
    assert ga_metrics.hard_violations_count >= 0
    assert g_metrics.soft_penalties_score >= 0.0
    assert ga_metrics.soft_penalties_score >= 0.0
    assert g_metrics.execution_time_ms >= 0.0
    assert ga_metrics.execution_time_ms >= 0.0


def test_ga_seed_reproducibility_fair_comparison():
    dataset = DataLoader(dataset_name="small").load_dataset()
    r1 = GeneticAlgorithmScheduler(dataset, population_size=20, generations=25, mutation_rate=0.01, seed=123).schedule()
    r2 = GeneticAlgorithmScheduler(dataset, population_size=20, generations=25, mutation_rate=0.01, seed=123).schedule()
    assert r1.metrics.fitness_score == r2.metrics.fitness_score
    assert r1.metrics.hard_violations_count == r2.metrics.hard_violations_count
    assert r1.metrics.soft_penalties_score == r2.metrics.soft_penalties_score


def test_fair_comparison_exports_exist():
    root = Path(__file__).resolve().parent.parent.parent
    assert (root / "results" / "fair_comparison_results.csv").exists()
    assert (root / "results" / "fair_comparison_summary.csv").exists()
    assert (root / "results" / "comparison_timetables" / "greedy_timetable.csv").exists()
    assert (root / "results" / "comparison_timetables" / "best_overall_ga_timetable.csv").exists()
    assert (root / "results" / "comparison_timetables" / "violation_reports.txt").exists()
