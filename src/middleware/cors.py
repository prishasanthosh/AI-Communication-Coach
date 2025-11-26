"""CORS middleware configuration."""

from fastapi.middleware.cors import CORSMiddleware

from src.config import settings


def add_cors_middleware(app):
    """Add CORS middleware to FastAPI application."""
    origins = [origin.strip() for origin in settings.CORS_ORIGINS.split(",")]

    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
