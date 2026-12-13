"""Structured request logging with a redaction processor (no secrets, tokens or tax/bank values)."""

from __future__ import annotations

import logging
import time
from collections.abc import Awaitable, Callable, MutableMapping
from typing import Any

import structlog
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

REDACTED = "[REDACTED]"
SENSITIVE_KEYS = (
    "password", "token", "authorization", "idempotency_key", "secret", "cookie", "value_text",
    "tax_identifier", "bank", "credential", "api_key",
)

logger = structlog.get_logger("app.request")


def redact_processor(_logger: Any, _method: str, event_dict: MutableMapping[str, Any]) -> MutableMapping[str, Any]:
    """structlog processor: mask the value of any key whose name contains a sensitive fragment."""

    def clean(value: Any) -> Any:
        if isinstance(value, dict):
            return {k: (REDACTED if _is_sensitive(str(k)) else clean(v)) for k, v in value.items()}
        if isinstance(value, list | tuple):
            return [clean(v) for v in value]
        return value

    for key in list(event_dict):
        event_dict[key] = REDACTED if _is_sensitive(key) else clean(event_dict[key])
    return event_dict


def _is_sensitive(key: str) -> bool:
    lowered = key.lower()
    return any(fragment in lowered for fragment in SENSITIVE_KEYS)


def configure_logging(level: str = "INFO") -> None:
    logging.basicConfig(format="%(message)s", level=getattr(logging, level.upper(), logging.INFO))
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso", utc=True),
            redact_processor,
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(getattr(logging, level.upper(), logging.INFO)),
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=False,
    )


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """Logs method, path, status, duration and correlation id only. Converts unhandled errors to a fixed 500."""

    async def dispatch(self, request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
        started = time.perf_counter()
        correlation_id = getattr(request.state, "correlation_id", None)
        try:
            response = await call_next(request)
        except Exception as exc:  # noqa: BLE001 - last line of defence, cause goes to the log only
            logger.error(
                "unhandled_exception",
                correlation_id=correlation_id,
                path=request.url.path,
                error_type=type(exc).__name__,
            )
            response = JSONResponse({"detail": "Internal error"}, status_code=500)
        logger.info(
            "request",
            correlation_id=correlation_id,
            method=request.method,
            path=request.url.path,
            status=response.status_code,
            duration_ms=round((time.perf_counter() - started) * 1000, 1),
        )
        return response
