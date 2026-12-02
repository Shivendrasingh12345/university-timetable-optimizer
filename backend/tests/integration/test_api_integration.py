"""
Integration Test Suite: FastAPI Routes, OpenAPI Docs, Scheduling, Filtering, Analytics & Exports.
"""

import pytest
from fastapi import HTTPException

from backend.app.main import app, health_check, health_check_root, root
from backend.app.routes.timetable_routes import (
    export_analytics_csv_endpoint,
    export_analytics_pdf_endpoint,
    export_csv,
    export_pdf,
    get_advanced_analytics,
    get_analytics_conflicts,
    get_analytics_faculty_workload,
    get_analytics_greedy_vs_ga,
    get_analytics_optimization_performance,
    get_analytics_overview,
    get_analytics_room_utilization,
    get_analytics_unscheduled_classes,
    get_dashboard_stats,
    get_dataset,
    get_filtered_timetable,
    get_latest_optimization_results,
    get_latest_violations,
    list_datasets,
    run_baseline_schedule,
    run_comparison,
    run_genetic_schedule,
    run_repeated_experiments_endpoint,
    select_dataset,
    upload_dataset_json,
    SelectDatasetRequest,
    UploadDatasetJsonRequest,
)
from backend.app.schemas.timetable_schemas import (
    BaselineRequest,
    GeneticRequest,
    RepeatedExperimentRequest,
)


def test_integration_health_and_openapi_schema():
    h1 = health_check_root()
    h2 = health_check()
    r = root()
    assert h1["status"] == "healthy"
    assert h2["status"] == "healthy"
    assert r["documentation"] == "/docs"
    assert r["redoc"] == "/redoc"
    assert r["health"] == "/health"

    schema = app.openapi()
    assert schema["info"]["title"] == "University Timetable Optimizer API"
    paths = schema["paths"]
    for required_path in [
        "/health",
        "/api/health",
        "/api/data",
        "/api/datasets",
        "/api/schedule/baseline",
        "/api/schedule/genetic",
        "/api/schedule/compare",
        "/api/schedule/experiments",
        "/api/timetable",
        "/api/dashboard/stats",
        "/api/analytics",
        "/api/export/csv",
        "/api/export/pdf",
        "/api/analytics/export/pdf",
    ]:
        assert required_path in paths, f"Missing OpenAPI path: {required_path}"


def test_integration_dataset_management_and_invalid_upload():
    listed = list_datasets()
    assert len(listed["datasets"]) >= 3

    ds_resp = get_dataset("small")
    assert ds_resp.is_valid is True
    assert ds_resp.courses_count == 16

    sel = select_dataset(SelectDatasetRequest(dataset_name="small"))
    assert sel.dataset_name == "small"

    # Invalid CSV upload must raise HTTP 400
    with pytest.raises(HTTPException) as exc:
        upload_dataset_json(
            UploadDatasetJsonRequest(
                cohorts_csv="cohort_id,cohort_name,size,department\nC1,Batch,80,CS",
                rooms_csv="room_id,room_name,capacity,is_lab,building\nR1,Small,20,false,Main",
                faculty_csv="faculty_id,name,department,max_hours_per_week,available_days\nF1,Prof,CS,5,Mon",
                timeslots_csv="timeslot_id,day,start_time,end_time,slot_index\nT1,Mon,09:00,10:00,0",
                courses_csv="course_id,course_name,cohort_id,faculty_id,credits,requires_lab\nCS1,Intro,C1,F1,2,false",
            )
        )
    assert exc.value.status_code == 400

    # Reset back to default
    select_dataset(SelectDatasetRequest(dataset_name="default"))


def test_integration_full_scheduling_filtering_analytics_and_exports():
    # 1. Greedy & GA & Compare & Repeated Experiments
    g = run_baseline_schedule(BaselineRequest(sort_strategy="degree", dataset_name="small"))
    assert g.success and g.metrics.hard_violations_count == 0

    ga = run_genetic_schedule(GeneticRequest(dataset_name="small", population_size=16, generations=12, seed=42))
    assert ga.success and ga.repair_stats is not None

    cmp = run_comparison(GeneticRequest(dataset_name="small", population_size=16, generations=12, seed=42))
    assert cmp.baseline.success and cmp.genetic.success

    exp = run_repeated_experiments_endpoint(
        RepeatedExperimentRequest(dataset_name="small", population_size=12, generations=8, num_runs=2, base_seed=42)
    )
    assert exp.success and exp.summary["num_runs"] == 2

    # 2. Latest Results & Violations & Dashboard Stats
    res = get_latest_optimization_results()
    assert res["has_result"] is True
    viol = get_latest_violations()
    assert "hard_violations" in viol and "soft_violations" in viol
    stats = get_dashboard_stats("small")
    assert stats.total_scheduled_classes == 45

    # 3. Filtered Timetable & Invalid Filter Handling
    tt = get_filtered_timetable(None, None, None, None, None, "small")
    assert tt.filtered_count == 45
    sample = tt.entries[0]
    tt_fac = get_filtered_timetable(sample.faculty_id, None, None, None, None, "small")
    assert all(e.faculty_id == sample.faculty_id for e in tt_fac.entries)
    with pytest.raises(HTTPException) as exc:
        get_filtered_timetable("INVALID_FAC", None, None, None, None, "small")
    assert exc.value.status_code == 400

    # 4. All Analytics Endpoints
    an = get_advanced_analytics("small", None, None, None, None, None, 0.40, 0.85)
    assert an["kpi"]["scheduled_classes"]["completion_pct"] == 100.0
    assert get_analytics_overview("small", None, None, None, None, None)["kpi"]
    assert get_analytics_faculty_workload("small", None, None, 0.40, 0.85)["faculty"]
    assert get_analytics_room_utilization("small", None, None)["room_analytics"]["rooms"]
    assert "conflict_analytics" in get_analytics_conflicts("small", None, None, None, None, None)
    assert "optimization_performance" in get_analytics_optimization_performance("small")
    assert "unscheduled_analytics" in get_analytics_unscheduled_classes("small", None, None, None)
    assert "greedy_vs_ga" in get_analytics_greedy_vs_ga("small")

    # 5. Timetable & Analytics Exports (CSV + PDF)
    assert export_csv(sample.faculty_id, None, None, None, None).media_type == "text/csv"
    assert export_pdf(sample.faculty_id, None, None, None, None, "faculty").body[:4] == b"%PDF"
    assert export_analytics_csv_endpoint("faculty-workload", "small", None, None, None, None, None).media_type == "text/csv"
    assert export_analytics_pdf_endpoint("small", None, None, None, None, None).body[:4] == b"%PDF"
