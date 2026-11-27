"""API tests for /api/v1/screener endpoint and dashboard integration check."""

from fastapi.testclient import TestClient
from src.api.main import app

client = TestClient(app)


def test_screener_min_roe_filter():
    response = client.get("/api/v1/screener", params={"min_roe": 15})
    assert response.status_code == 200
    results = response.json()
    assert len(results) > 0
    for row in results:
        assert row["return_on_equity_pct"] >= 15.0


def test_screener_invalid_parameter_returns_400():
    response = client.get("/api/v1/screener", params={"max_de": -2})
    assert response.status_code == 400


def test_screener_integration_consistency():
    r1 = client.get("/api/v1/screener", params={"min_roe": 15, "max_de": 1.0})
    r2 = client.get("/api/v1/screener", params={"min_roe": 15, "max_de": 1.0})
    assert r1.status_code == 200
    assert [x["company_id"] for x in r1.json()] == [x["company_id"] for x in r2.json()]
