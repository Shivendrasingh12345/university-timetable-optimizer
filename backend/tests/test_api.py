import pytest
from fastapi.testclient import TestClient
from backend.app.main import app

client = TestClient(app)

def test_api_health():
    response = client.get("/api/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"

def test_api_data():
    response = client.get("/api/data")
    assert response.status_code == 200
    data = response.json()
    assert "cohorts" in data
    assert "rooms" in data
    assert "faculty" in data
    assert "timeslots" in data
    assert "courses" in data

def test_api_schedule_baseline():
    response = client.post("/api/schedule/baseline", json={"sort_strategy": "degree"})
    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert data["algorithm"] == "Greedy Baseline Heuristic"
    assert "metrics" in data
    assert "assignments" in data

def test_api_schedule_genetic():
    response = client.post("/api/schedule/genetic", json={"population_size": 10, "generations": 5})
    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert "Genetic Algorithm" in data["algorithm"]
    assert "metrics" in data
    assert len(data["assignments"]) > 0

def test_api_schedule_compare():
    response = client.post("/api/schedule/compare", json={"population_size": 10, "generations": 5})
    assert response.status_code == 200
    data = response.json()
    assert "baseline" in data
    assert "genetic" in data
    assert "summary" in data
