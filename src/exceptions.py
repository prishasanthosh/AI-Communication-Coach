"""Custom exceptions and global exception handlers."""

import logging

from fastapi import HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

logger = logging.getLogger(__name__)


class AppException(Exception):
    """Base application exception."""

    def __init__(self, message: str, code: str = "APP_ERROR"):
        self.message = message
        self.code = code
        super().__init__(self.message)


class NotFoundException(AppException):
    """Resource not found exception."""

    def __init__(self, message: str = "Resource not found"):
        super().__init__(message, "NOT_FOUND")


class ValidationException(AppException):
    """Validation error exception."""

    def __init__(self, message: str = "Validation failed"):
        super().__init__(message, "VALIDATION_ERROR")


class AuthenticationException(AppException):
    """Authentication error exception."""

    def __init__(self, message: str = "Authentication failed"):
        super().__init__(message, "AUTH_ERROR")


async def app_exception_handler(request: Request, exc: AppException):
    """Handle custom application exceptions."""
    logger.error(f"[EXCEPTION] AppException: {exc.message} (code: {exc.code})")
    logger.error(f"[EXCEPTION] Path: {request.url.path}, Method: {request.method}")
    return JSONResponse(
        status_code=400,
        content={"error": {"message": exc.message, "code": exc.code}},
    )


async def http_exception_handler(request: Request, exc: HTTPException):
    """Handle HTTP exceptions."""
    logger.error(f"[EXCEPTION] HTTPException: {exc.status_code} - {exc.detail}")
    logger.error(f"[EXCEPTION] Path: {request.url.path}, Method: {request.method}")
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": {"message": exc.detail, "code": "HTTP_ERROR"}},
    )


async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """Handle validation exceptions."""
    logger.error(f"[EXCEPTION] ValidationError: {exc.errors()}")
    logger.error(f"[EXCEPTION] Path: {request.url.path}, Method: {request.method}")
    return JSONResponse(
        status_code=422,
        content={
            "error": {
                "message": "Validation error",
                "code": "VALIDATION_ERROR",
                "details": exc.errors(),
            }
        },
    )
