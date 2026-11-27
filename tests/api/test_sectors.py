"""API tests for /api/v1/sectors endpoints."""

from fastapi.testclient import TestClient
from src.api.main import app

client = TestClient(app)


def test_sectors_endpoint_returns_sectors():
    response = client.get("/api/v1/sectors")
    assert response.status_code == 200
    sectors = response.json()
    assert len(sectors) >= 10


def test_sector_companies_it_only():
    sectors = client.get("/api/v1/sectors").json()
    it_sector = next((s["sector"] for s in sectors if "IT" in s["sector"] or "Information" in s["sector"]), sectors[0]["sector"])
    response = client.get(f"/api/v1/sectors/{it_sector}/companies")
    assert response.status_code == 200
    companies = response.json()
    assert len(companies) > 0
    for comp in companies:
        assert comp["broad_sector"].lower() == it_sector.lower()
