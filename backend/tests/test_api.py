from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_health_and_dashboard():
    assert client.get("/health").json()["status"] == "healthy"
    assert client.get("/").status_code == 200

def test_zone_api_accepts_independent_threshold():
    response = client.post("/api/v1/calculate/zone", json={
        "threshold": 10,
        "candles": [{"timestamp":"09:15","open":100,"high":104,"low":90,"close":100}]
    })
    assert response.status_code == 200
    assert response.json()["formation_time"] == "09:15"
