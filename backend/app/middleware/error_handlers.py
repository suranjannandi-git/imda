"""Central translation of domain exceptions to the {"detail": "..."} error shape."""

from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app import exceptions as exc
from app.middleware.request_logging import logger

_STATUS: list[tuple[type[Exception], int]] = [
    (exc.ValidationFailedError, 422),
    (exc.InvalidTransitionError, 400),
    (exc.GuardFailedError, 400),
    (exc.IdempotencyConflictError, 400),
    (exc.DuplicateError, 400),
    (exc.AuthenticationError, 401),
    (exc.ForbiddenError, 403),
    (exc.NotFoundError, 404),
    (exc.RateLimitedError, 429),
    (exc.NotReadyError, 500),
]


def _response(status: int, detail: str, headers: dict[str, str] | None = None) -> JSONResponse:
    return JSONResponse({"detail": detail}, status_code=status, headers=headers)


def _domain_handler(status: int):  # noqa: ANN202
    async def handler(request: Request, error: Exception) -> JSONResponse:
        assert isinstance(error, exc.DomainError)
        if status in (401, 403, 429):
            logger.warning(
                "security_response",
                status=status,
                path=request.url.path,
                correlation_id=getattr(request.state, "correlation_id", None),
            )
        headers = {"WWW-Authenticate": "Bearer"} if status == 401 else None
        return _response(status, error.detail, headers)

    return handler


def _validation_message(error: RequestValidationError) -> str:
    parts = []
    for item in jsonable_encoder(error.errors()):
        location = ".".join(str(p) for p in item.get("loc", []) if p != "body")
        parts.append(f"{location}: {item.get('msg', 'invalid')}" if location else str(item.get("msg", "invalid")))
    return "; ".join(parts) or "Validation failed"


def register_error_handlers(app: FastAPI) -> None:
    for cls, status in _STATUS:
        app.add_exception_handler(cls, _domain_handler(status))

    async def validation_handler(request: Request, error: Exception) -> JSONResponse:
        assert isinstance(error, RequestValidationError)
        return _response(422, _validation_message(error))

    async def value_error_handler(request: Request, error: Exception) -> JSONResponse:
        return _response(400, str(error) or "Bad request")

    async def http_handler(request: Request, error: Exception) -> JSONResponse:
        assert isinstance(error, StarletteHTTPException)
        status = error.status_code if error.status_code in (400, 401, 403, 404, 422, 429) else 500
        if error.status_code == 405:
            status = 404
        return _response(status, str(error.detail) if status != 500 else "Internal error")

    async def unhandled_handler(request: Request, error: Exception) -> JSONResponse:
        logger.error(
            "unhandled_exception",
            error_type=type(error).__name__,
            path=request.url.path,
            correlation_id=getattr(request.state, "correlation_id", None),
        )
        return _response(500, "Internal error")

    app.add_exception_handler(RequestValidationError, validation_handler)
    app.add_exception_handler(ValueError, value_error_handler)
    app.add_exception_handler(StarletteHTTPException, http_handler)
    app.add_exception_handler(Exception, unhandled_handler)
