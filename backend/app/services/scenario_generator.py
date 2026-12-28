"""Reproducible Step 2 scenario generator and data-quality validator."""

from __future__ import annotations

import argparse
import csv
import json
import random
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List

import pandas as pd

from backend.app.database.data_loader import DataLoader
from backend.app.services.baseline_scheduler import BaselineScheduler
from backend.app.validators.constraint_validator import ConstraintValidator

DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri"]
SLOTS_PER_DAY = [
    ("09:00", "10:00", 0),
    ("10:00", "11:00", 1),
    ("11:00", "12:00", 2),
    ("13:00", "14:00", 3),
    ("14:00", "15:00", 4),
    ("15:00", "16:00", 5),
]

EXPECTED_COLUMNS: Dict[str, List[str]] = {
    "cohorts.csv": ["cohort_id", "cohort_name", "size", "department"],
    "courses.csv": ["course_id", "course_name", "cohort_id", "faculty_id", "credits", "requires_lab"],
    "faculty.csv": ["faculty_id", "name", "department", "max_hours_per_week", "available_days"],
    "rooms.csv": ["room_id", "room_name", "capacity", "is_lab", "building"],
    "timeslots.csv": ["timeslot_id", "day", "start_time", "end_time", "slot_index"],
}


@dataclass
class ScenarioSpec:
    name: str
    category: str
    expected_feasible: bool
    description: str
    num_cohorts: int
    courses_per_cohort: int
    num_faculty: int
    num_rooms: int
    num_days: int
    slots_per_day: int
    cohort_size_range: tuple[int, int]
    room_capacity_range: tuple[int, int]
    include_labs: bool = True
    force_invalid: str | None = None


DEFAULT_SPECS: List[ScenarioSpec] = [
    ScenarioSpec(
        name="small_feasible",
        category="Small & Simple",
        expected_feasible=True,
        description="Small feasible scenario with 2 cohorts, 4 courses, 2 faculty, 3 rooms, 10 timeslots.",
        num_cohorts=2,
        courses_per_cohort=2,
        num_faculty=2,
        num_rooms=3,
        num_days=2,
        slots_per_day=5,
        cohort_size_range=(35, 45),
        room_capacity_range=(50, 65),
    ),
    ScenarioSpec(
        name="typical_feasible",
        category="Typical / Normal",
        expected_feasible=True,
        description="Typical department scenario with 3 cohorts, 9 courses, 4 faculty, 5 rooms, 20 timeslots.",
        num_cohorts=3,
        courses_per_cohort=3,
        num_faculty=4,
        num_rooms=5,
        num_days=4,
        slots_per_day=5,
        cohort_size_range=(45, 60),
        room_capacity_range=(60, 80),
    ),
    ScenarioSpec(
        name="large_feasible",
        category="Large Scale",
        expected_feasible=True,
        description="Larger scenario with 5 cohorts, 15 courses, 6 faculty, 7 rooms, 30 timeslots.",
        num_cohorts=5,
        courses_per_cohort=3,
        num_faculty=6,
        num_rooms=7,
        num_days=5,
        slots_per_day=6,
        cohort_size_range=(40, 65),
        room_capacity_range=(65, 90),
    ),
    ScenarioSpec(
        name="edge_tight_capacity",
        category="Boundary / Edge Case",
        expected_feasible=True,
        description="Boundary scenario where cohort sizes exactly match room capacities.",
        num_cohorts=2,
        courses_per_cohort=2,
        num_faculty=2,
        num_rooms=3,
        num_days=3,
        slots_per_day=4,
        cohort_size_range=(50, 50),
        room_capacity_range=(50, 50),
    ),
    ScenarioSpec(
        name="invalid_capacity_and_lab",
        category="Intentionally Invalid",
        expected_feasible=False,
        description="Invalid scenario: cohort size (90) exceeds all room capacities (40) and lab course has no lab rooms.",
        num_cohorts=2,
        courses_per_cohort=2,
        num_faculty=2,
        num_rooms=3,
        num_days=2,
        slots_per_day=5,
        cohort_size_range=(90, 90),
        room_capacity_range=(35, 40),
        include_labs=False,
        force_invalid="capacity_and_lab",
    ),
]


def _write_csv(path: Path, fieldnames: List[str], rows: List[Dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def generate_scenario(spec: ScenarioSpec, out_dir: Path, seed: int = 42) -> Path:
    """Generate a reproducible scenario dataset matching project CSV schemas."""
    rng = random.Random(seed)
    scenario_dir = out_dir / spec.name
    scenario_dir.mkdir(parents=True, exist_ok=True)

    cohorts = []
    for i in range(spec.num_cohorts):
        cid = f"C{i+1:02d}"
        cohorts.append({
            "cohort_id": cid,
            "cohort_name": f"CSE Batch {i+1}",
            "size": rng.randint(*spec.cohort_size_range),
            "department": "Computer Science",
        })

    days_used = DAYS[: spec.num_days]
    faculty = []
    for i in range(spec.num_faculty):
        fid = f"F{i+1:02d}"
        faculty.append({
            "faculty_id": fid,
            "name": f"Prof. Faculty {i+1}",
            "department": "Computer Science",
            "max_hours_per_week": 18,
            "available_days": ";".join(days_used),
        })

    rooms = []
    for i in range(spec.num_rooms):
        rid = f"R{i+1:02d}"
        is_lab = spec.include_labs and (i == spec.num_rooms - 1)
        rooms.append({
            "room_id": rid,
            "room_name": f"{'Lab' if is_lab else 'Hall'} {i+1}",
            "capacity": rng.randint(*spec.room_capacity_range),
            "is_lab": str(is_lab).lower(),
            "building": "Academic Block",
        })

    timeslots = []
    for d in days_used:
        for start, end, idx in SLOTS_PER_DAY[: spec.slots_per_day]:
            timeslots.append({
                "timeslot_id": f"{d.upper()}_{idx+1}",
                "day": d,
                "start_time": start,
                "end_time": end,
                "slot_index": idx,
            })

    courses = []
    course_idx = 1
    for c_i, cohort in enumerate(cohorts):
        for j in range(spec.courses_per_cohort):
            fac = faculty[(course_idx - 1) % len(faculty)]
            requires_lab = (j == spec.courses_per_cohort - 1) and (spec.include_labs or spec.force_invalid == "capacity_and_lab")
            courses.append({
                "course_id": f"CS{100 + course_idx}",
                "course_name": f"Course {course_idx}{' Lab' if requires_lab else ''}",
                "cohort_id": cohort["cohort_id"],
                "faculty_id": fac["faculty_id"],
                "credits": 2,
                "requires_lab": str(requires_lab).lower(),
            })
            course_idx += 1

    _write_csv(scenario_dir / "cohorts.csv", EXPECTED_COLUMNS["cohorts.csv"], cohorts)
    _write_csv(scenario_dir / "faculty.csv", EXPECTED_COLUMNS["faculty.csv"], faculty)
    _write_csv(scenario_dir / "rooms.csv", EXPECTED_COLUMNS["rooms.csv"], rooms)
    _write_csv(scenario_dir / "timeslots.csv", EXPECTED_COLUMNS["timeslots.csv"], timeslots)
    _write_csv(scenario_dir / "courses.csv", EXPECTED_COLUMNS["courses.csv"], courses)

    meta = {
        "name": spec.name,
        "category": spec.category,
        "expected_feasible": spec.expected_feasible,
        "description": spec.description,
        "seed": seed,
    }
    (scenario_dir / "metadata.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return scenario_dir


def validate_scenario(scenario_dir: Path) -> Dict[str, Any]:
    """Validate CSV schemas, missing values, duplicates, and scheduling constraints."""
    meta = json.loads((scenario_dir / "metadata.json").read_text(encoding="utf-8"))
    missing_total = 0
    duplicate_total = 0
    schema_ok = True
    counts: Dict[str, int] = {}

    for fname, expected_cols in EXPECTED_COLUMNS.items():
        df = pd.read_csv(scenario_dir / fname)
        counts[fname] = len(df)
        if list(df.columns) != expected_cols:
            schema_ok = False
        missing_total += int(df.isna().sum().sum())
        duplicate_total += int(df.duplicated().sum())

    dataset = DataLoader(str(scenario_dir)).load_dataset()
    result = BaselineScheduler(dataset).schedule(sort_strategy="degree")
    violations, metrics = ConstraintValidator(dataset).validate(result.assignments)
    violation_codes = sorted({v.code for v in violations if v.violation_type == "HARD"})

    is_feasible = schema_ok and missing_total == 0 and duplicate_total == 0 and metrics.hard_violations_count == 0
    return {
        "name": meta["name"],
        "category": meta["category"],
        "expected_feasible": meta["expected_feasible"],
        "actual_feasible": is_feasible,
        "schema_ok": schema_ok,
        "missing_values": missing_total,
        "duplicates": duplicate_total,
        "cohorts": counts["cohorts.csv"],
        "courses": counts["courses.csv"],
        "faculty": counts["faculty.csv"],
        "rooms": counts["rooms.csv"],
        "timeslots": counts["timeslots.csv"],
        "assignments": len(result.assignments),
        "hard_violations": metrics.hard_violations_count,
        "fitness_score": round(metrics.fitness_score, 2),
        "violation_codes": ";".join(violation_codes) if violation_codes else "NONE",
        "description": meta["description"],
    }


def generate_all_and_report(
    out_dir: Path = Path("data/scenarios"),
    report_md: Path = Path("results/reports/step2_data_quality_report.md"),
    report_csv: Path = Path("results/reports/step2_scenario_summary.csv"),
    seed: int = 42,
) -> List[Dict[str, Any]]:
    """Generate all scenarios, validate them, and write Markdown + CSV reports."""
    results = []
    for i, spec in enumerate(DEFAULT_SPECS):
        s_dir = generate_scenario(spec, out_dir, seed=seed + i)
        results.append(validate_scenario(s_dir))

    report_csv.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = list(results[0].keys())
    _write_csv(report_csv, fieldnames, results)

    total = len(results)
    feasible_cnt = sum(1 for r in results if r["actual_feasible"])
    invalid_cnt = total - feasible_cnt

    lines = [
        "# Step 2 Data-Quality & Scenario Coverage Report",
        "",
        f"- **Total Scenarios Generated:** {total}",
        f"- **Feasible Scenarios:** {feasible_cnt}",
        f"- **Invalid Scenarios:** {invalid_cnt}",
        f"- **Base Random Seed:** {seed}",
        "",
        "## Scenario Summary",
        "",
        "| Scenario | Category | Expected Feasible | Actual Feasible | Missing | Duplicates | Hard Violations | Fitness | Violation Codes |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for r in results:
        lines.append(
            f"| `{r['name']}` | {r['category']} | {r['expected_feasible']} | {r['actual_feasible']} | "
            f"{r['missing_values']} | {r['duplicates']} | {r['hard_violations']} | {r['fitness_score']} | `{r['violation_codes']}` |"
        )
    lines.extend([
        "",
        "## Dataset Sizes",
        "",
        "| Scenario | Cohorts | Courses | Faculty | Rooms | Timeslots | Assignments |",
        "|---|---|---|---|---|---|---|",
    ])
    for r in results:
        lines.append(
            f"| `{r['name']}` | {r['cohorts']} | {r['courses']} | {r['faculty']} | {r['rooms']} | {r['timeslots']} | {r['assignments']} |"
        )
    report_md.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return results


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate and validate reproducible Step 2 scenarios."
    )
    parser.add_argument(
        "--scenario",
        default="all",
        choices=["all", *[s.name for s in DEFAULT_SPECS]],
        help="Scenario name to generate, or 'all' (default: all).",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="Fixed random seed (base seed when --scenario=all; exact seed for a single scenario).",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=Path("data/scenarios"),
        help="Output directory for generated scenario CSVs.",
    )
    parser.add_argument(
        "--report-md",
        type=Path,
        default=Path("results/reports/step2_data_quality_report.md"),
        help="Output path for Markdown data quality report.",
    )
    parser.add_argument(
        "--report-csv",
        type=Path,
        default=Path("results/reports/step2_scenario_summary.csv"),
        help="Output path for CSV scenario summary.",
    )
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    if args.scenario == "all":
        summary = generate_all_and_report(
            out_dir=args.out_dir,
            report_md=args.report_md,
            report_csv=args.report_csv,
            seed=args.seed,
        )
    else:
        spec = next(s for s in DEFAULT_SPECS if s.name == args.scenario)
        s_dir = generate_scenario(spec, args.out_dir, seed=args.seed)
        summary = [validate_scenario(s_dir)]
    for row in summary:
        print(
            f"{row['name']}: feasible={row['actual_feasible']}, "
            f"hard_violations={row['hard_violations']}, codes={row['violation_codes']}"
        )
