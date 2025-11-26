"""Structured JSON logging middleware."""

import json
import logging
import time
import uuid

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware

from src.config import settings

# Configure logging
logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL.upper()),
    format="%(message)s",
)
logger = logging.getLogger(__name__)


class LoggingMiddleware(BaseHTTPMiddleware):
    """Middleware for structured JSON logging."""

    async def dispatch(self, request: Request, call_next):
        """Log request and response with structured JSON format."""
        request_id = str(uuid.uuid4())
        start_time = time.time()

        # Log request
        logger.info(
            json.dumps(
                {
                    "timestamp": time.time(),
                    "request_id": request_id,
                    "method": request.method,
                    "path": request.url.path,
                    "event": "request_started",
                }
            )
        )

        # Process request
        response = await call_next(request)

        # Calculate duration
        duration_ms = (time.time() - start_time) * 1000

        # Log response
        logger.info(
            json.dumps(
                {
                    "timestamp": time.time(),
                    "request_id": request_id,
                    "method": request.method,
                    "path": request.url.path,
                    "status_code": response.status_code,
                    "duration_ms": round(duration_ms, 2),
                    "event": "request_completed",
                }
            )
        )

        return response
