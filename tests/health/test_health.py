"""Health endpoint tests."""

import pytest


@pytest.mark.asyncio
async def test_health_with_api_key(client):
    """Test health endpoint with valid API key."""
    response = await client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert data["version"] == "1.0.0"


@pytest.mark.asyncio
async def test_health_without_api_key(client_no_auth):
    """Test health endpoint without API key (should fail)."""
    response = await client_no_auth.get("/health")
    assert response.status_code == 401
    data = response.json()
    assert "error" in data or "detail" in data


@pytest.mark.asyncio
async def test_root_endpoint(client):
    """Test root endpoint."""
    response = await client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert data["message"] == "FastAPI Boilerplate"
    assert data["version"] == "1.0.0"
