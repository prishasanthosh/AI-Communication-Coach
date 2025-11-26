"""Health check router."""

from fastapi import APIRouter

from src.health.schemas import HealthResponse

router = APIRouter(prefix="/health", tags=["health"])


@router.get("", response_model=HealthResponse)
async def health_check() -> HealthResponse:
    """Check application health status."""
    return HealthResponse(status="healthy", version="1.0.0")
