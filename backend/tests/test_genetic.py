import pytest
from backend.app.database.data_loader import DataLoader
from backend.app.services.genetic_algorithm import GeneticAlgorithmScheduler

def test_genetic_algorithm_runs():
    dataset = DataLoader().load_dataset()
    scheduler = GeneticAlgorithmScheduler(
        dataset=dataset,
        population_size=15,
        generations=10,
        mutation_rate=0.2,
        crossover_rate=0.8
    )
    result = scheduler.schedule()

    assert result is not None
    assert result.algorithm == "Genetic Algorithm Optimizer"
    assert len(result.assignments) > 0
    assert result.metrics.fitness_score >= 0.0
    assert len(result.convergence_history) > 0
    # Convergence history contains generation number and best_fitness
    assert "best_fitness" in result.convergence_history[0]
