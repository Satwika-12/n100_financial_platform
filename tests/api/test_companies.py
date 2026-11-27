"""API tests for /api/v1/companies endpoints."""

from fastapi.testclient import TestClient
from src.api.main import app

client = TestClient(app)


def test_get_all_companies_returns_92():
    response = client.get("/api/v1/companies")
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 92


def test_get_company_tcs_returns_profile():
    response = client.get("/api/v1/companies/TCS")
    assert response.status_code == 200
    data = response.json()
    assert data["company_id"] == "TCS"
    assert "latest_kpis" in data


def test_get_company_invalid_returns_404():
    response = client.get("/api/v1/companies/INVALID")
    assert response.status_code == 404


def test_get_company_ratios_returns_10_plus_years():
    response = client.get("/api/v1/companies/TCS/ratios")
    assert response.status_code == 200
    assert len(response.json()) >= 10
