"""Domain exceptions. Services raise these; middleware/error_handlers.py maps them to HTTP."""

from __future__ import annotations


class DomainError(Exception):
    """Base class. `detail` is safe to show to a client."""

    default_detail = "Request failed"

    def __init__(self, detail: str | None = None) -> None:
        self.detail = detail or self.default_detail
        super().__init__(self.detail)


class ValidationFailedError(DomainError):  # 422
    default_detail = "Validation failed"


class InvalidTransitionError(DomainError):  # 400
    default_detail = "Transition refused"


class GuardFailedError(DomainError):  # 400
    default_detail = "Guard failed"

    def __init__(self, unmet: list[str], detail: str | None = None) -> None:
        self.unmet = unmet
        super().__init__(detail or f"Guard failed: {', '.join(unmet)}")


class IdempotencyConflictError(DomainError):  # 400
    default_detail = "Idempotency key reused with a different request"


class DuplicateError(DomainError):  # 400
    default_detail = "Duplicate"


class AuthenticationError(DomainError):  # 401
    default_detail = "Invalid credentials"


class SessionExpiredError(AuthenticationError):
    default_detail = "Session expired"


class SessionRevokedError(AuthenticationError):
    default_detail = "Session revoked"


class InactivityTimeoutError(AuthenticationError):
    default_detail = "Session timed out"


class ForbiddenError(DomainError):  # 403
    default_detail = "Your role or scope does not permit this action"


class NotFoundError(DomainError):  # 404
    default_detail = "Not found"


class RateLimitedError(DomainError):  # 429
    default_detail = "Too many failed login attempts. Try again later."


class NotReadyError(DomainError):  # 500 on readiness
    default_detail = "Not ready"
