"""Run Step 2 validation across all 5 original scenarios, 3 benchmark datasets, and 8 invalid-data fixtures."""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Any, Dict, List

from backend.app.database.data_loader import DataLoader
from backend.app.services.baseline_scheduler import BaselineScheduler
from backend.app.validators.constraint_validator import ConstraintValidator

ROOT = Path(__file__).resolve().parent.parent
SCENARIOS_DIR = ROOT / "data" / "scenarios"
FIXTURES_DIR = ROOT / "backend" / "tests" / "fixtures" / "invalid_datasets"
OUT_CSV = ROOT / "results" / "reports" / "step2_validation_results.csv"


def run_validation() -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []

    scenario_order = [
        ("small_feasible", "Original Scenario (Small & Simple)", "42", True),
        ("typical_feasible", "Original Scenario (Typical / Normal)", "43", True),
        ("large_feasible", "Original Scenario (Large Scale)", "44", True),
        ("edge_tight_capacity", "Original Scenario (Boundary / Edge Case)", "45", True),
        ("invalid_capacity_and_lab", "Original Scenario (Intentionally Invalid)", "46", False),
    ]
    for name, category, seed, exp_valid in scenario_order:
        sdir = SCENARIOS_DIR / name
        loader = DataLoader(data_dir=str(sdir))
        errs = loader.validate_directory()
        ds = loader.load_dataset()
        res = BaselineScheduler(ds).schedule(sort_strategy="degree")
        viols, metrics = ConstraintValidator(ds).validate(res.assignments)
        hard_codes = sorted({v.code for v in viols if v.violation_type == "HARD"})
        actual_valid = len(errs) == 0 and metrics.hard_violations_count == 0
        rows.append({
            "dataset_or_case": name,
            "category": category,
            "seed": seed,
            "courses": len(ds.courses),
            "sessions": sum(c.credits for c in ds.courses.values()),
            "faculty": len(ds.faculty),
            "rooms": len(ds.rooms),
            "cohorts": len(ds.cohorts),
            "timeslots": len(ds.timeslots),
            "expected_result": "VALID_FEASIBLE" if exp_valid else "REJECTED_INVALID",
            "actual_result": "VALID_FEASIBLE" if actual_valid else "REJECTED_INVALID",
            "validation_error_count": len(errs),
            "hard_violations": metrics.hard_violations_count,
            "baseline_fitness": round(metrics.fitness_score, 2),
            "status": "PASS" if actual_valid == exp_valid else "FAIL",
            "sample_message": "; ".join(errs[:2]) if errs else ("NONE" if not hard_codes else "; ".join(hard_codes)),
        })

    for name, label in (
        ("small", "Benchmark Dataset (Small)"),
        ("medium", "Benchmark Dataset (Medium)"),
        ("large", "Benchmark Dataset (Large)"),
    ):
        loader = DataLoader(dataset_name=name)
        errs = loader.validate_directory()
        ds = loader.load_dataset()
        res = BaselineScheduler(ds).schedule(sort_strategy="degree")
        _, metrics = ConstraintValidator(ds).validate(res.assignments)
        actual_valid = len(errs) == 0 and metrics.hard_violations_count == 0
        rows.append({
            "dataset_or_case": f"benchmark_{name}",
            "category": label,
            "seed": "deterministic (42)",
            "courses": len(ds.courses),
            "sessions": sum(c.credits for c in ds.courses.values()),
            "faculty": len(ds.faculty),
            "rooms": len(ds.rooms),
            "cohorts": len(ds.cohorts),
            "timeslots": len(ds.timeslots),
            "expected_result": "VALID_FEASIBLE",
            "actual_result": "VALID_FEASIBLE" if actual_valid else "REJECTED_INVALID",
            "validation_error_count": len(errs),
            "hard_violations": metrics.hard_violations_count,
            "baseline_fitness": round(metrics.fitness_score, 2),
            "status": "PASS" if actual_valid else "FAIL",
            "sample_message": "NONE" if not errs else "; ".join(errs[:2]),
        })

    for case_dir in sorted(FIXTURES_DIR.iterdir()):
        if not case_dir.is_dir():
            continue
        loader = DataLoader(data_dir=str(case_dir))
        errs = loader.validate_directory()
        ds = loader.load_dataset()
        actual_valid = len(errs) == 0
        rows.append({
            "dataset_or_case": f"invalid_fixture/{case_dir.name}",
            "category": "Invalid-Data Fixture",
            "seed": "N/A",
            "courses": len(ds.courses),
            "sessions": sum(c.credits for c in ds.courses.values()),
            "faculty": len(ds.faculty),
            "rooms": len(ds.rooms),
            "cohorts": len(ds.cohorts),
            "timeslots": len(ds.timeslots),
            "expected_result": "REJECTED_INVALID",
            "actual_result": "REJECTED_INVALID" if not actual_valid else "VALID_FEASIBLE",
            "validation_error_count": len(errs),
            "hard_violations": "N/A",
            "baseline_fitness": "N/A",
            "status": "PASS" if not actual_valid else "FAIL",
            "sample_message": "; ".join(errs[:2]),
        })

    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    with OUT_CSV.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    return rows


if __name__ == "__main__":
    results = run_validation()
    for row in results:
        print(
            f"[{row['status']}] {row['dataset_or_case']}: expected={row['expected_result']}, "
            f"actual={row['actual_result']}, errs={row['validation_error_count']}, "
            f"hard={row['hard_violations']}, fitness={row['baseline_fitness']}"
        )
