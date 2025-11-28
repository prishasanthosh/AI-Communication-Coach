"""Structured JSON logging middleware."""

import json
import logging
import time
import uuid

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware

from src.config import settings

# Configure logging (root level driven by settings.LOG_LEVEL)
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

        # Log detailed request info at DEBUG to keep console output minimal by default
        headers_dict = dict(request.headers)
        logger.debug(
            json.dumps(
                {
                    "timestamp": time.time(),
                    "request_id": request_id,
                    "method": request.method,
                    "path": request.url.path,
                    "query_params": str(request.query_params),
                    "headers": {
                        k: v
                        for k, v in headers_dict.items()
                        if k.lower() not in ["authorization", "cookie"]
                    },
                    "event": "request_started",
                }
            )
        )

        # Process request
        try:
            response = await call_next(request)
        except Exception as e:
            logger.error(
                json.dumps(
                    {
                        "timestamp": time.time(),
                        "request_id": request_id,
                        "method": request.method,
                        "path": request.url.path,
                        "error": str(e),
                        "event": "request_error",
                    }
                )
            )
            raise

        # Calculate duration
        duration_ms = (time.time() - start_time) * 1000

        # Log response at DEBUG to avoid noisy console output
        logger.debug(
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
