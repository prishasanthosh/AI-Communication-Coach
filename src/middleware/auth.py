from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from src.config import settings


class APIKeyMiddleware(BaseHTTPMiddleware):
    """Middleware to validate API Key from X-API-Key header."""

    async def dispatch(self, request: Request, call_next):
        """Validate API key before processing request."""

        # Skip public endpoints
        public_paths = ["/", "/docs", "/redoc", "/openapi.json", "/health"]
        if request.url.path in public_paths:
            return await call_next(request)

        # Skip OPTIONS preflight requests
        if request.method == "OPTIONS":
            return await call_next(request)

        # Get API key from header
        api_key = request.headers.get("X-API-Key")

        # Validate API key
        if not api_key or api_key != settings.API_KEY:
            return JSONResponse(
                status_code=401,
                content={"detail": "Invalid or missing API key"},
            )

        return await call_next(request)
