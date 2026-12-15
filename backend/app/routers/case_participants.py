"""Users and case participants routes (mounted under /api/v1 by main.py)."""

from __future__ import annotations

import uuid
from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.middleware.session_auth import get_current_user
from app.schemas.auth_schemas import CurrentUser, UserAccountOut
from app.schemas.common_schemas import Page
from app.schemas.user_schemas import CaseParticipantCreate, CaseParticipantOut, ParticipantRevocation, UserAccountCreate
from app.services.case_participant_service import CaseParticipantService
from app.services.user_service import UserService

users_router = APIRouter(prefix="/users", tags=["users"])
router = APIRouter(prefix="/cases/{case_id}/participants", tags=["case-participants"])


@users_router.post("", status_code=201, response_model=UserAccountOut)
def create_user(body: UserAccountCreate, user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)) -> UserAccountOut:
    return UserAccountOut.model_validate(UserService(db).create(user, body))


@router.get("", response_model=Page[CaseParticipantOut])
def list_participants(
    case_id: uuid.UUID, participation_status: Literal["Active", "Revoked", "Expired"] | None = None,
    limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0),
    user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db),
) -> Page[CaseParticipantOut]:
    rows, total = CaseParticipantService(db).list(user, case_id, participation_status, limit, offset)
    return Page[CaseParticipantOut](items=[CaseParticipantOut.model_validate(r) for r in rows], total=total, limit=limit, offset=offset)


@router.post("", status_code=201, response_model=CaseParticipantOut)
def assign_participant(case_id: uuid.UUID, body: CaseParticipantCreate, user: CurrentUser = Depends(get_current_user),
                       db: Session = Depends(get_db)) -> CaseParticipantOut:
    return CaseParticipantOut.model_validate(CaseParticipantService(db).assign(user, case_id, body))


@router.post("/{participant_id}/revoke", response_model=CaseParticipantOut)
def revoke_participant(case_id: uuid.UUID, participant_id: uuid.UUID, body: ParticipantRevocation,
                       user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)) -> CaseParticipantOut:
    return CaseParticipantOut.model_validate(CaseParticipantService(db).revoke(user, case_id, participant_id, body.revocation_reason))
