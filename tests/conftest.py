"""Pytest configuration and fixtures."""

import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from src.config import settings
from src.main import app


@pytest_asyncio.fixture
async def client():
    """Create test client with API key."""
    headers = {"X-API-Key": settings.API_KEY}
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
        headers=headers,
    ) as ac:
        yield ac


@pytest_asyncio.fixture
async def client_no_auth():
    """Create test client without API key."""
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as ac:
        yield ac
