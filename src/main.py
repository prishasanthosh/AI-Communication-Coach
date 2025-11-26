"""FastAPI application entry point."""

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from src.sessions.router import router as sessions_router


from src.exceptions import (
    AppException,
    app_exception_handler,
    validation_exception_handler,
)
from src.health.router import router as health_router
#from src.middleware.auth import APIKeyMiddleware
from src.middleware.cors import add_cors_middleware
from src.middleware.logging import LoggingMiddleware

# Create FastAPI application
app = FastAPI(
    title="FastAPI Boilerplate",
    description="Production-ready FastAPI boilerplate for Gen AI projects and backend services",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

# Add middleware (order matters - last added runs first)
add_cors_middleware(app)
# app.add_middleware(APIKeyMiddleware)
app.add_middleware(LoggingMiddleware)

# Register exception handlers
app.add_exception_handler(AppException, app_exception_handler)  # type: ignore
app.add_exception_handler(RequestValidationError, validation_exception_handler)  # type: ignore

# Include routers
app.include_router(health_router)
app.include_router(sessions_router)

@app.get("/")
async def root():
    """Root endpoint."""
    return {
        "message": "FastAPI Boilerplate",
        "version": "1.0.0",
        "docs": "/docs",
    }
