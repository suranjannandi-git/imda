"""Auth routes: login and logout (mounted under /api/v1 by main.py)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.orm import Session

from app.database import get_db
from app.middleware.session_auth import get_current_user
from app.schemas.auth_schemas import CurrentUser, LoginRequest, TokenResponse, UserAccountOut
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=TokenResponse)
def login(body: LoginRequest, request: Request, db: Session = Depends(get_db)) -> TokenResponse:
    source_ip = request.client.host if request.client else "unknown"
    result = AuthService(db).login(
        body.login_name, body.password, source_ip, getattr(request.state, "correlation_id", "")
    )
    return TokenResponse(
        access_token=result.token,
        expires_at=result.expires_at,
        inactivity_timeout_seconds=result.inactivity_timeout_seconds,
        user=UserAccountOut.model_validate(result.user),
    )


@router.post("/logout", status_code=204)
def logout(user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)) -> Response:
    AuthService(db).logout(user.session_id, user.user_id, user.correlation_id)
    return Response(status_code=204)
