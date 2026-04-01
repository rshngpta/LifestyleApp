import pytest
import json
from app import app, compute_sleep_score, compute_meal_score, compute_exercise_score

@pytest.fixture
def client():
    app.config["TESTING"] = True
    with app.test_client() as c:
        yield c

# ── Unit tests ────────────────────────────────────────────────

def test_sleep_score_ideal():
    result = compute_sleep_score(
        ["23:00", "23:00", "23:00", "23:00", "23:00"],
        ["07:00", "07:00", "07:00", "07:00", "07:00"]
    )
    assert result["score"] >= 90
    assert result["alerts"] == []

def test_sleep_score_irregular():
    result = compute_sleep_score(
        ["23:00", "01:30", "00:45", "02:00", "22:00"],
        ["07:00", "09:30", "08:00", "10:00", "06:00"]
    )
    assert result["score"] < 70
    assert len(result["alerts"]) > 0

def test_meal_score_consistent():
    meals = [{"breakfast": "08:00", "lunch": "13:00", "dinner": "19:00"}] * 5
    result = compute_meal_score(meals)
    assert result["score"] >= 90

def test_meal_score_missing():
    result = compute_meal_score([])
    assert result["score"] == 0

def test_exercise_score_who_met():
    result = compute_exercise_score({"frequency_per_week": 5, "duration_minutes": 40, "types": ["running", "cycling", "swimming"]})
    assert result["score"] >= 90

def test_exercise_score_sedentary():
    result = compute_exercise_score({"frequency_per_week": 0, "duration_minutes": 0, "types": []})
    assert result["score"] == 0
    assert len(result["alerts"]) > 0

# ── Integration / API tests ───────────────────────────────────

SAMPLE_PAYLOAD = {
    "user_id": "test-user-123",
    "sleep": {
        "sleep_times": ["23:00", "23:15", "23:05", "23:30", "23:00", "00:30", "23:10"],
        "wake_times":  ["07:00", "07:10", "07:00", "07:05", "07:00", "08:30", "07:00"]
    },
    "meals": [
        {"breakfast": "08:00", "lunch": "13:00", "dinner": "19:00"},
        {"breakfast": "08:15", "lunch": "13:10", "dinner": "19:15"},
        {"breakfast": "08:00", "lunch": "12:45", "dinner": "19:30"},
        {"breakfast": "09:00", "lunch": "14:00", "dinner": "20:00"},
        {"breakfast": "08:05", "lunch": "13:05", "dinner": "19:00"}
    ],
    "exercise": {
        "frequency_per_week": 4,
        "duration_minutes": 45,
        "types": ["running", "yoga", "cycling"]
    }
}

def test_stability_endpoint_200(client):
    r = client.post("/api/stability", json=SAMPLE_PAYLOAD)
    assert r.status_code == 200
    data = r.get_json()
    assert "routine_stability_index" in data
    assert 0 <= data["routine_stability_index"]["overall_score"] <= 100

def test_stability_label_present(client):
    r = client.post("/api/stability", json=SAMPLE_PAYLOAD)
    data = r.get_json()
    assert data["routine_stability_index"]["label"] in [
        "Excellent", "Good", "Moderate", "Needs Improvement", "Critical"
    ]

def test_stability_bad_json(client):
    r = client.post("/api/stability", data="not-json", content_type="text/plain")
    assert r.status_code == 400

def test_health_endpoint(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.get_json()["status"] == "healthy"

def test_sleep_endpoint(client):
    r = client.post("/api/sleep", json={
        "sleep_times": ["23:00", "23:00"],
        "wake_times":  ["07:00", "07:00"]
    })
    assert r.status_code == 200
    assert "sleep_score" in r.get_json()

def test_exercise_endpoint(client):
    r = client.post("/api/exercise", json={"frequency_per_week": 3, "duration_minutes": 30, "types": ["running"]})
    assert r.status_code == 200
    assert "exercise_score" in r.get_json()
