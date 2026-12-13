"""Exception reconciliation routes (mounted under /api/v1 by main.py)."""

from __future__ import annotations

import uuid
from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.middleware.session_auth import get_current_user
from app.schemas.auth_schemas import CurrentUser
from app.schemas.b3_schemas import (
    Boundary,
    ExceptionCreate,
    ExceptionOut,
    ExceptionOwnerAssign,
    ExceptionResolve,
    ExceptionType,
    ManualFallbackStart,
    Queue,
)
from app.schemas.common_schemas import Page
from app.services.exception_service import ExceptionService

router = APIRouter(prefix="/exceptions", tags=["exceptions"])
Status = Literal["Open", "Owner Assigned", "Manual Fallback Active", "Resolved"]


@router.get("", response_model=Page[ExceptionOut])
def list_exceptions(
    case_id: uuid.UUID | None = None, resolution_status: Status | None = None, exception_type: ExceptionType | None = None,
    accountable_queue: Queue | None = None, boundary_type: Boundary | None = None, unassigned_only: bool = False,
    limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0),
    user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db),
) -> Page[ExceptionOut]:
    rows, total = ExceptionService(db).list_exceptions(
        user, case_id=case_id, resolution_status=resolution_status, exception_type=exception_type, queue=accountable_queue,
        boundary_type=boundary_type, unassigned_only=unassigned_only, limit=limit, offset=offset)
    return Page[ExceptionOut](items=[ExceptionOut.model_validate(r) for r in rows], total=total, limit=limit, offset=offset)


@router.post("", status_code=201, response_model=ExceptionOut)
def raise_exception(body: ExceptionCreate, user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)) -> ExceptionOut:
    return ExceptionOut.model_validate(ExceptionService(db).create(user, body))


@router.get("/{exception_id}", response_model=ExceptionOut)
def get_exception(exception_id: uuid.UUID, user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)) -> ExceptionOut:
    return ExceptionOut.model_validate(ExceptionService(db).get_exception(user, exception_id))


@router.post("/{exception_id}/assign-owner", response_model=ExceptionOut)
def assign_owner(exception_id: uuid.UUID, body: ExceptionOwnerAssign, user: CurrentUser = Depends(get_current_user),
                 db: Session = Depends(get_db)) -> ExceptionOut:
    return ExceptionOut.model_validate(ExceptionService(db).assign_owner(user, exception_id, body.reconciliation_owner_user_id))


@router.post("/{exception_id}/manual-fallback", response_model=ExceptionOut)
def manual_fallback(exception_id: uuid.UUID, body: ManualFallbackStart, user: CurrentUser = Depends(get_current_user),
                    db: Session = Depends(get_db)) -> ExceptionOut:
    return ExceptionOut.model_validate(ExceptionService(db).start_fallback(user, exception_id, body))


@router.post("/{exception_id}/resolve", response_model=ExceptionOut)
def resolve_exception(exception_id: uuid.UUID, body: ExceptionResolve, user: CurrentUser = Depends(get_current_user),
                      db: Session = Depends(get_db)) -> ExceptionOut:
    return ExceptionOut.model_validate(ExceptionService(db).resolve(user, exception_id, body))
