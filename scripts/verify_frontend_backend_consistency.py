"""
Step 6 T09 — Frontend (HTTP API) vs. Direct Backend Consistency Verification.

Calls the exact FastAPI HTTP endpoints invoked by the frontend and compares
their assignments and metrics against direct Python service calls using
identical dataset inputs and fixed GA seed (42).
"""

import sys
from pathlib import Path
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from backend.app.database.data_loader import DataLoader
from backend.app.main import app
from backend.app.services.baseline_scheduler import BaselineScheduler
from backend.app.services.genetic_algorithm import GeneticAlgorithmScheduler

EVIDENCE_PATH = ROOT / "evidence" / "step6" / "t09_consistency_check.txt"
EVIDENCE_PATH.parent.mkdir(parents=True, exist_ok=True)


def main():
    client = TestClient(app)
    dataset = DataLoader(dataset_name="small").load_dataset()
    lines = []

    # 1. Greedy Baseline (Deterministic — exact match required)
    api_g = client.post("/api/schedule/baseline", json={"sort_strategy": "degree", "dataset_name": "small"}).json()
    direct_g = BaselineScheduler(dataset).schedule(sort_strategy="degree")

    api_g_tuples = [(a["course_id"], a["room_id"], a["timeslot_id"]) for a in api_g["assignments"]]
    dir_g_tuples = [(a.course_id, a.room_id, a.timeslot_id) for a in direct_g.assignments]
    greedy_exact = (api_g_tuples == dir_g_tuples) and (api_g["metrics"]["fitness_score"] == direct_g.metrics.fitness_score)
    lines.append(f"Greedy Exact Assignment Match: {greedy_exact} (API fit={api_g['metrics']['fitness_score']}, Direct fit={direct_g.metrics.fitness_score})")

    # 2. Genetic Algorithm (Same seed=42 — exact match required)
    ga_cfg = {"population_size": 30, "generations": 40, "mutation_rate": 0.01, "crossover_rate": 0.80, "seed": 42, "dataset_name": "small"}
    api_ga = client.post("/api/schedule/genetic", json=ga_cfg).json()
    direct_ga = GeneticAlgorithmScheduler(
        dataset=dataset, population_size=30, generations=40, mutation_rate=0.01, crossover_rate=0.80, seed=42
    ).schedule()

    api_ga_tuples = [(a["course_id"], a["room_id"], a["timeslot_id"]) for a in api_ga["assignments"]]
    dir_ga_tuples = [(a.course_id, a.room_id, a.timeslot_id) for a in direct_ga.assignments]
    ga_exact = (api_ga_tuples == dir_ga_tuples) and (api_ga["metrics"]["fitness_score"] == direct_ga.metrics.fitness_score)
    lines.append(f"GA (seed=42) Exact Assignment Match: {ga_exact} (API fit={api_ga['metrics']['fitness_score']}, Direct fit={direct_ga.metrics.fitness_score})")

    overall = "PASS" if (greedy_exact and ga_exact) else "FAIL"
    lines.append(f"\nT09 OVERALL RESULT: {overall}")

    report = "\n".join(lines) + "\n"
    print(report)
    EVIDENCE_PATH.write_text(report, encoding="utf-8")
    sys.exit(0 if overall == "PASS" else 1)


if __name__ == "__main__":
    main()
