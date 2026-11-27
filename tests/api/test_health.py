"""API tests for /api/v1/health endpoint."""

from fastapi.testclient import TestClient
from src.api.main import app

client = TestClient(app)


def test_health_endpoint_returns_ok_and_all_10_tables():
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert "uptime_seconds" in payload
    assert "version" in payload
    counts = payload["db_row_counts"]
    expected_tables = {
        "companies",
        "profitandloss",
        "balancesheet",
        "cashflow",
        "peer_groups",
        "sectors",
        "stock_prices",
        "prosandcons",
        "analysis",
        "documents",
    }
    assert expected_tables.issubset(set(counts.keys()))
    assert counts["companies"] == 92
