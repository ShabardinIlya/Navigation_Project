"""Domain exceptions and the HTTP safety-net middleware.

This is the single place where application-level exceptions are defined.
Lower layers raise them; the transport layers (``routes`` / ``ws_handler``)
translate them into responses.  The middleware below is only a safety net for
*unexpected* failures in HTTP handlers.
"""

from __future__ import annotations

import logging

from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request

logger = logging.getLogger(__name__)


class AppError(Exception):
    """Base class for all expected, domain-level errors."""

    status: int = 400
    code: str = "APP_ERROR"
    default_message: str = "Application error"

    def __init__(self, message: str | None = None) -> None:
        self.message = message or self.default_message
        super().__init__(self.message)


class ConfigurationError(AppError):
    """Invalid or missing configuration. Fatal at start-up."""

    status = 500
    code = "CONFIGURATION"
    default_message = "Invalid configuration"


class InvalidPacketError(AppError):
    """Malformed or semantically invalid client packet."""

    status = 400
    code = "BAD_INPUT"
    default_message = "Invalid packet"


class SessionNotFoundError(AppError):
    """Requested PDR session does not exist."""

    status = 404
    code = "SESSION_NOT_FOUND"
    default_message = "Session not found"


class PDRError(AppError):
    """PDR pipeline could not process the input."""

    status = 500
    code = "PDR_ERROR"
    default_message = "PDR processing error"


class UnhandledExceptionMiddleware(BaseHTTPMiddleware):
    """Convert domain errors to JSON and hide unexpected exception details.

    WebSocket connections are not handled by this middleware; ``ws_handler``
    has its own equivalent guard because the ASGI HTTP middleware never sees
    websocket scopes.
    """

    async def dispatch(
        self, request: Request, call_next: RequestResponseEndpoint
    ) -> JSONResponse:
        try:
            return await call_next(request)
        except AppError as exc:
            # Expected: log at warning level without a traceback.
            logger.warning("Handled error on %s %s: %s", request.method, request.url.path, exc.message)
            return JSONResponse(
                status_code=exc.status,
                content={"error": exc.message, "code": exc.code},
            )
        except Exception:
            # Unexpected: full traceback in the log, generic message to client.
            logger.exception("Unhandled request error on %s %s", request.method, request.url.path)
            return JSONResponse(
                status_code=500,
                content={"error": "Internal error", "code": "INTERNAL"},
            )
