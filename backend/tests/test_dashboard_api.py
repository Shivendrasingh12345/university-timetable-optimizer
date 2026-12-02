"""
Automated tests for the Interactive Timetable Dashboard APIs:
- Dashboard overview statistics (/api/dashboard/stats)
- Overall & filtered timetable (/api/timetable)
- Faculty, Classroom, Course, Cohort, Day, and Combined filters
- Invalid filter handling (HTTP 400) & empty results
- Filtered CSV export (/api/export/csv)
- Filtered PDF export (/api/export/pdf)
- Compatibility with Greedy and Genetic Algorithm schedulers
"""

from fastapi.testclient import TestClient
from backend.app.main import app

client = TestClient(app)


def test_dashboard_stats_after_greedy_and_ga():
    r_base = client.post("/api/schedule/baseline", json={"sort_strategy": "degree", "dataset_name": "default"})
    assert r_base.status_code == 200

    stats = client.get("/api/dashboard/stats").json()
    assert stats["has_schedule"] is True
    assert stats["total_courses"] > 0
    assert stats["total_faculty"] > 0
    assert stats["total_classrooms"] > 0
    assert stats["total_scheduled_classes"] == len(r_base.json()["assignments"])
    assert stats["unscheduled_classes"] >= 0
    assert stats["scheduling_conflicts"] == r_base.json()["metrics"]["hard_violations_count"]
    assert 0.0 <= stats["room_utilization_pct"] <= 100.0
    assert stats["faculty_workload_pct"] > 0.0

    r_ga = client.post(
        "/api/schedule/genetic",
        json={"population_size": 15, "generations": 10, "seed": 42, "dataset_name": "default"},
    )
    assert r_ga.status_code == 200
    stats_ga = client.get("/api/dashboard/stats").json()
    assert "Genetic Algorithm" in (stats_ga["algorithm"] or "")
    assert stats_ga["fitness_score"] == r_ga.json()["metrics"]["fitness_score"]


def test_timetable_overall_and_individual_filters():
    client.post("/api/schedule/baseline", json={"sort_strategy": "degree", "dataset_name": "default"})
    overall = client.get("/api/timetable").json()
    assert overall["success"] is True
    assert overall["total_count"] > 0
    assert overall["filtered_count"] == overall["total_count"]

    sample = overall["entries"][0]

    # Faculty filter
    fac_res = client.get("/api/timetable", params={"faculty_id": sample["faculty_id"]}).json()
    assert fac_res["filtered_count"] > 0
    assert all(e["faculty_id"] == sample["faculty_id"] for e in fac_res["entries"])

    # Classroom filter
    room_res = client.get("/api/timetable", params={"room_id": sample["room_id"]}).json()
    assert room_res["filtered_count"] > 0
    assert all(e["room_id"] == sample["room_id"] for e in room_res["entries"])

    # Course filter
    course_res = client.get("/api/timetable", params={"course_id": sample["course_id"]}).json()
    assert course_res["filtered_count"] > 0
    assert all(e["course_id"] == sample["course_id"] for e in course_res["entries"])

    # Cohort filter
    cohort_res = client.get("/api/timetable", params={"cohort_id": sample["cohort_id"]}).json()
    assert cohort_res["filtered_count"] > 0
    assert all(e["cohort_id"] == sample["cohort_id"] for e in cohort_res["entries"])

    # Day filter (supports both Mon and Monday)
    day_res = client.get("/api/timetable", params={"day": sample["day"]}).json()
    assert day_res["filtered_count"] > 0
    assert all(e["day"] == sample["day"] for e in day_res["entries"])

    # Combined filters
    combo_res = client.get(
        "/api/timetable",
        params={
            "faculty_id": sample["faculty_id"],
            "room_id": sample["room_id"],
            "course_id": sample["course_id"],
            "cohort_id": sample["cohort_id"],
            "day": sample["day"],
        },
    ).json()
    assert combo_res["filtered_count"] >= 1
    assert all(
        e["faculty_id"] == sample["faculty_id"]
        and e["room_id"] == sample["room_id"]
        and e["course_id"] == sample["course_id"]
        and e["cohort_id"] == sample["cohort_id"]
        and e["day"] == sample["day"]
        for e in combo_res["entries"]
    )


def test_timetable_empty_and_invalid_filters():
    client.post("/api/schedule/baseline", json={"sort_strategy": "degree", "dataset_name": "default"})

    # Saturday is valid but has 0 classes in default Mon-Fri dataset
    sat_res = client.get("/api/timetable", params={"day": "Saturday"})
    assert sat_res.status_code == 200
    assert sat_res.json()["filtered_count"] == 0
    assert sat_res.json()["entries"] == []

    # Invalid filter IDs must return HTTP 400
    assert client.get("/api/timetable", params={"faculty_id": "INVALID_FAC"}).status_code == 400
    assert client.get("/api/timetable", params={"room_id": "INVALID_ROOM"}).status_code == 400
    assert client.get("/api/timetable", params={"course_id": "INVALID_COURSE"}).status_code == 400
    assert client.get("/api/timetable", params={"cohort_id": "INVALID_COHORT"}).status_code == 400
    assert client.get("/api/timetable", params={"day": "Funday"}).status_code == 400


def test_filtered_csv_and_pdf_exports():
    client.post("/api/schedule/baseline", json={"sort_strategy": "degree", "dataset_name": "default"})
    overall = client.get("/api/timetable").json()
    sample = overall["entries"][0]

    # Filtered CSV export
    csv_res = client.get("/api/export/csv", params={"faculty_id": sample["faculty_id"]})
    assert csv_res.status_code == 200
    assert "text/csv" in csv_res.headers["content-type"]
    lines = [ln for ln in csv_res.text.splitlines() if ln.strip()]
    assert lines[0].startswith("Course ID,Course Name,Faculty ID,Faculty Name")
    assert len(lines) >= 2
    assert all(sample["faculty_id"] in ln for ln in lines[1:])

    # Filtered PDF export
    pdf_res = client.get(
        "/api/export/pdf",
        params={"faculty_id": sample["faculty_id"], "view_mode": "faculty"},
    )
    assert pdf_res.status_code == 200
    assert "application/pdf" in pdf_res.headers["content-type"]
    assert pdf_res.content[:4] == b"%PDF"
    assert len(pdf_res.content) > 1000
