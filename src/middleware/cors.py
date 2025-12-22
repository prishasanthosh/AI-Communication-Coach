"""CORS middleware configuration."""

from fastapi.middleware.cors import CORSMiddleware

from src.config import settings


def add_cors_middleware(app):
    """Add CORS middleware to FastAPI application."""
    # Start with origins from settings
    origins = [origin.strip() for origin in settings.CORS_ORIGINS.split(",")]

    # Robustly add 127.0.0.1 variants for development
    dev_origins = [
        "http://127.0.0.1:3000",
        "http://127.0.0.1:8000",
        "http://127.0.0.1:5173",
    ]
    for origin in dev_origins:
        if origin not in origins:
            origins.append(origin)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )
