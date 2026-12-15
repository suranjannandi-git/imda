"""Session authentication: the single get_current_user dependency and require_roles."""

from __future__ import annotations

from collections.abc import Callable

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.database import get_db
from app.exceptions import AuthenticationError
from app.schemas.auth_schemas import CurrentUser
from app.services.authorization_service import AuthorizationService
from app.services.session_service import SessionService

bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> CurrentUser:
    """Resolve the bearer token to a CurrentUser (hash match, not revoked/expired/inactive, account Active)."""
    if credentials is None or credentials.scheme.lower() != "bearer" or not credentials.credentials:
        raise AuthenticationError("Authentication required")
    correlation_id = getattr(request.state, "correlation_id", "") or ""
    validated = SessionService(db).validate(credentials.credentials, correlation_id)
    user = validated.user
    return CurrentUser(
        user_id=user.user_id,
        login_name=user.login_name,
        display_name=user.display_name,
        base_role=user.base_role,
        supplier_org_id=user.supplier_org_id,
        correlation_id=correlation_id,
        session_id=validated.record.session_id,
    )


def require_roles(*roles: str) -> Callable[..., CurrentUser]:
    """Dependency factory: authenticated AND base role in `roles` (else 403)."""
    allowed = frozenset(roles)

    def dependency(user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)) -> CurrentUser:
        AuthorizationService(db).require_role(user, allowed)
        return user

    return dependency
