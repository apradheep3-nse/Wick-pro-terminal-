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


def test_config_exposes_automatic_instrument_mapping_without_manual_tokens():
    response = client.get("/api/v1/config")
    assert response.status_code == 200
    config = response.json()
    assert "stock_tokens" in config
    assert "universe_source" in config
    assert config["timezone"] == "Asia/Kolkata"


def test_feed_does_not_report_live_before_fresh_price_ticks():
    response = client.get("/api/v1/feed/status")
    assert response.status_code == 200
    state = response.json()["state"]
    assert state["connected"] is False
