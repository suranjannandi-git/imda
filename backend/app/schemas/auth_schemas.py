"""Auth and user transport DTOs."""

from __future__ import annotations

import datetime as dt
import uuid

from pydantic import BaseModel, ConfigDict, Field


class LoginRequest(BaseModel):
    login_name: str = Field(min_length=1, max_length=254)
    password: str = Field(min_length=1, max_length=256, repr=False)


class UserAccountOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    user_id: uuid.UUID
    login_name: str
    display_name: str
    user_type: str
    base_role: str
    supplier_org_id: uuid.UUID | None = None
    access_status: str
    password_changed_at: dt.datetime | None = None
    last_login_at: dt.datetime | None = None
    created_at: dt.datetime
    updated_at: dt.datetime


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_at: dt.datetime
    inactivity_timeout_seconds: int | None = None
    user: UserAccountOut


class CurrentUser(BaseModel):
    """Principal produced by get_current_user for every protected request."""

    user_id: uuid.UUID
    login_name: str
    display_name: str
    base_role: str
    supplier_org_id: uuid.UUID | None = None
    correlation_id: str
    session_id: uuid.UUID
