"""Reference data routes (mounted under /api/v1 by main.py)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.middleware.session_auth import get_current_user
from app.schemas.auth_schemas import CurrentUser
from app.schemas.common_schemas import Page
from app.schemas.registration_schemas import MessageTemplateOut, PolicyReferenceOut, RegistrationFieldOut
from app.services.policy_service import PolicyService

router = APIRouter(prefix="/reference-data", tags=["reference-data"])


@router.get("/registration-fields", response_model=list[RegistrationFieldOut])
def registration_fields(_user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)) -> list[RegistrationFieldOut]:
    return [RegistrationFieldOut.model_validate(r) for r in PolicyService(db).registration_fields()]


@router.get("/message-templates", response_model=list[MessageTemplateOut])
def message_templates(user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)) -> list[MessageTemplateOut]:
    return [MessageTemplateOut.model_validate(r) for r in PolicyService(db).message_templates(user)]


@router.get("/policy-references", response_model=Page[PolicyReferenceOut])
def policy_references(policy_domain: str | None = Query(None, max_length=40), limit: int = Query(50, ge=1, le=200),
                      offset: int = Query(0, ge=0), user: CurrentUser = Depends(get_current_user),
                      db: Session = Depends(get_db)) -> Page[PolicyReferenceOut]:
    rows, total = PolicyService(db).policy_page(user, policy_domain, limit, offset)
    return Page[PolicyReferenceOut](items=[PolicyReferenceOut.model_validate(r) for r in rows], total=total, limit=limit, offset=offset)
