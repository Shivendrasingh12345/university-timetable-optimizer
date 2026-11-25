import pytest
from backend.app.database.data_loader import DataLoader
from backend.app.services.baseline_scheduler import BaselineScheduler

def test_baseline_scheduler_runs():
    dataset = DataLoader().load_dataset()
    scheduler = BaselineScheduler(dataset)
    result = scheduler.schedule(sort_strategy="degree")

    assert result is not None
    assert result.algorithm == "Greedy Baseline Heuristic"
    assert len(result.assignments) > 0
    assert result.metrics.total_assignments == len(result.assignments)
    assert result.metrics.fitness_score >= 0.0
    assert result.metrics.execution_time_ms >= 0.0

def test_baseline_scheduler_sessions_count():
    dataset = DataLoader().load_dataset()
    expected_sessions = sum(c.credits for c in dataset.courses.values())
    scheduler = BaselineScheduler(dataset)
    result = scheduler.schedule(sort_strategy="degree")

    assert len(result.assignments) == expected_sessions
