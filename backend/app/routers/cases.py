"""Case routes (mounted under /api/v1 by main.py)."""

from __future__ import annotations

import uuid
from typing import Literal

from fastapi import APIRouter, Depends, Header, Query, Response
from sqlalchemy.orm import Session

from app.database import get_db
from app.middleware.session_auth import get_current_user
from app.schemas.auth_schemas import CurrentUser
from app.schemas.case_schemas import CaseCorrelationOut, OnboardingCaseCreate, OnboardingCaseOut, SupplierCaseOut
from app.schemas.common_schemas import Page
from app.services.case_lifecycle_service import CaseLifecycleService

router = APIRouter(prefix="/cases", tags=["cases"])


@router.get("")
def list_cases(
    case_status: Literal["Open", "Held", "Withdrawn"] | None = None, supplier_org_id: uuid.UUID | None = None,
    case_reference: str | None = Query(None, max_length=40), supplier_lifecycle_reference: str | None = Query(None, max_length=120),
    itsm_ticket_reference: str | None = Query(None, max_length=120), master_data_reference: str | None = Query(None, max_length=120),
    limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0),
    user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db),
) -> Page[OnboardingCaseOut | SupplierCaseOut]:
    rows, total = CaseLifecycleService(db).list_cases(
        user, case_status=case_status, supplier_org_id=supplier_org_id, case_reference=case_reference,
        supplier_lifecycle_reference=supplier_lifecycle_reference, itsm_ticket_reference=itsm_ticket_reference,
        master_data_reference=master_data_reference, limit=limit, offset=offset,
    )
    return Page[OnboardingCaseOut | SupplierCaseOut].model_construct(items=rows, total=total, limit=limit, offset=offset)


@router.post("", status_code=201)
def create_case(
    body: OnboardingCaseCreate, response: Response, idempotency_key: str | None = Header(None, alias="Idempotency-Key"),
    user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db),
) -> OnboardingCaseOut | SupplierCaseOut:
    service = CaseLifecycleService(db)
    case, _replayed = service.create_case(user, body, idempotency_key)
    return service.get_case(user, case.case_id)


@router.get("/{case_id}")
def get_case(case_id: uuid.UUID, user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)) -> OnboardingCaseOut | SupplierCaseOut:
    return CaseLifecycleService(db).get_case(user, case_id)


@router.get("/{case_id}/correlation", response_model=CaseCorrelationOut)
def get_correlation(case_id: uuid.UUID, user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)) -> CaseCorrelationOut:
    return CaseCorrelationOut.model_validate(CaseLifecycleService(db).get_correlation(user, case_id))
