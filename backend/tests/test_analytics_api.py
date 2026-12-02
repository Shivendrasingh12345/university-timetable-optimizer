"""
Comprehensive automated tests for the Advanced Analytics Dashboard (Sections 1-12).
"""

import pytest
from fastapi import HTTPException

from backend.app.models.timetable_models import TimetableDataset
from backend.app.routes.timetable_routes import (
    export_analytics_csv_endpoint,
    export_analytics_pdf_endpoint,
    get_advanced_analytics,
    get_analytics_conflicts,
    get_analytics_faculty_workload,
    get_analytics_greedy_vs_ga,
    get_analytics_optimization_performance,
    get_analytics_overview,
    get_analytics_room_utilization,
    get_analytics_unscheduled_classes,
    run_baseline_schedule,
    run_genetic_schedule,
)
from backend.app.schemas.timetable_schemas import BaselineRequest, GeneticRequest
from backend.app.services.analytics import compute_timetable_analytics


def test_analytics_kpi_and_formulas_after_greedy():
    base = run_baseline_schedule(BaselineRequest(sort_strategy="degree", dataset_name="small"))
    res = get_advanced_analytics(
        dataset="small", faculty_id=None, room_id=None, course_id=None, cohort_id=None, day=None,
        low_load_ratio=0.40, high_load_ratio=0.85,
    )

    # 1. Total Scheduled Classes
    sc = res["kpi"]["scheduled_classes"]
    assert sc["total_required_sessions"] == 45
    assert sc["scheduled_sessions"] == 45
    assert sc["completion_pct"] == 100.0

    # 2. Faculty Workload
    fw = res["kpi"]["faculty_workload"]
    assert fw["total_faculty"] == len(res["faculty_analytics"])
    assert fw["assigned_faculty"] > 0
    assert fw["average_workload_hours"] > 0
    assert all(f["status"] in {"Overloaded", "High", "Balanced", "Low"} for f in res["faculty_analytics"])

    # 3. Room Utilization exact formula: (Occupied / Available) * 100
    ru = res["kpi"]["room_utilization"]
    expected_util = round((ru["used_room_slots"] / ru["total_available_room_slots"]) * 100.0, 1)
    assert ru["room_utilization_pct"] == expected_util
    assert (
        res["room_analytics"]["occupied_slots_total"] + res["room_analytics"]["available_slots_total"]
        == ru["total_available_room_slots"]
    )

    # 4 & 5. Validator parity & Fitness parity
    assert res["kpi"]["scheduling_conflicts"]["total_hard_violations"] == base.metrics.hard_violations_count
    assert res["kpi"]["optimization_score"]["current_fitness"] == base.metrics.fitness_score
    assert res["kpi"]["unscheduled_classes"]["unscheduled_sessions"] == 0


def test_modular_analytics_endpoints_and_multi_filters():
    run_genetic_schedule(GeneticRequest(dataset_name="small", population_size=20, generations=15, seed=42))

    ov = get_analytics_overview("small", None, None, None, None, None)
    assert "kpi" in ov

    fw = get_analytics_faculty_workload("small", None, None, 0.40, 0.85)
    assert len(fw["faculty"]) > 0
    sample_fac = fw["faculty"][0]["faculty_id"]

    ru = get_analytics_room_utilization("small", None, None)
    assert len(ru["room_analytics"]["rooms"]) > 0
    sample_room = ru["room_analytics"]["rooms"][0]["room_id"]

    cf = get_analytics_conflicts("small", None, None, None, None, None)
    assert cf["conflict_analytics"]["feasible"] is True

    op = get_analytics_optimization_performance("small")
    assert op["optimization_performance"]["current_fitness"] is not None

    un = get_analytics_unscheduled_classes("small", None, None, None)
    assert un["unscheduled_analytics"]["total_unscheduled_sessions"] == 0

    gvg = get_analytics_greedy_vs_ga("small")
    assert "greedy_vs_ga" in gvg

    # Independent & combined multi-filters
    combo = get_advanced_analytics(
        dataset="small", faculty_id=sample_fac, room_id=sample_room, course_id=None, cohort_id=None, day="Mon",
        low_load_ratio=0.40, high_load_ratio=0.85,
    )
    assert combo["applied_filters"]["faculty_id"] == sample_fac
    assert combo["applied_filters"]["room_id"] == sample_room
    assert combo["applied_filters"]["day"] == "Mon"
    assert len(combo["faculty_analytics"]) == 1
    assert len(combo["room_analytics"]["rooms"]) == 1


def test_analytics_csv_and_pdf_exports():
    run_baseline_schedule(BaselineRequest(sort_strategy="degree", dataset_name="small"))

    for rtype in [
        "faculty-workload",
        "room-utilization",
        "conflicts",
        "unscheduled-classes",
        "optimization-comparison",
    ]:
        resp = export_analytics_csv_endpoint(rtype, "small", None, None, None, None, None)
        assert resp.media_type == "text/csv"
        assert len(resp.body.decode("utf-8").splitlines()) >= 1

    # Invalid CSV type -> HTTP 400
    with pytest.raises(HTTPException) as exc:
        export_analytics_csv_endpoint("unknown-report", "small", None, None, None, None, None)
    assert exc.value.status_code == 400

    # PDF Export
    pdf_resp = export_analytics_pdf_endpoint("small", None, None, None, None, None)
    assert pdf_resp.media_type == "application/pdf"
    assert pdf_resp.body[:4] == b"%PDF"
    assert len(pdf_resp.body) > 1500


def test_analytics_empty_dataset_and_invalid_filters():
    empty_ds = TimetableDataset({}, {}, {}, {}, {})
    res = compute_timetable_analytics("empty", empty_ds, [], None, [])
    assert res["kpi"]["scheduled_classes"]["completion_pct"] == 0.0
    assert res["kpi"]["room_utilization"]["room_utilization_pct"] == 0.0
    assert res["conflict_analytics"]["total_hard_violations"] == 0

    with pytest.raises(HTTPException) as exc_r:
        get_advanced_analytics("small", None, "BAD_ROOM", None, None, None, 0.40, 0.85)
    assert exc_r.value.status_code == 400

    with pytest.raises(HTTPException) as exc_d:
        get_advanced_analytics("small", None, None, None, None, "BadDay", 0.40, 0.85)
    assert exc_d.value.status_code == 400
