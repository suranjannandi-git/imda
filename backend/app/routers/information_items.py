"""Information item routes (mounted under /api/v1 by main.py). Static paths are declared before /{information_id}."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, Header, Query, Response
from sqlalchemy.orm import Session

from app.database import get_db
from app.middleware.session_auth import get_current_user
from app.schemas.auth_schemas import CurrentUser
from app.schemas.case_schemas import IntegrationWorkOut
from app.schemas.common_schemas import Page
from app.schemas.registration_schemas import InformationItemCorrection, InformationItemCreate, InformationItemOut, PrefillRequest
from app.services.agents.prefill_agent import PrefillAgent
from app.services.information_service import InformationService
from app.services.work_runner import run_work_ids

router = APIRouter(prefix="/cases/{case_id}/information-items", tags=["information-items"])


@router.get("", response_model=Page[InformationItemOut])
def list_items(
    case_id: uuid.UUID, field_key: str | None = Query(None, max_length=80), information_state: str | None = Query(None, max_length=30),
    current_only: bool = False, limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0),
    user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db),
) -> Page[InformationItemOut]:
    rows, total = InformationService(db).list(user, case_id, field_key, information_state, current_only, limit, offset)
    return Page[InformationItemOut](items=[InformationItemOut.model_validate(r) for r in rows], total=total, limit=limit, offset=offset)


@router.post("", status_code=201, response_model=InformationItemOut)
def create_item(case_id: uuid.UUID, body: InformationItemCreate, idempotency_key: str | None = Header(None, alias="Idempotency-Key"),
                user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)) -> InformationItemOut:
    item, _ = InformationService(db).create(user, case_id, body, idempotency_key)
    return InformationItemOut.model_validate(item)


@router.post("/prefill-requests", response_model=IntegrationWorkOut)
def request_prefill(case_id: uuid.UUID, body: PrefillRequest, background: BackgroundTasks, response: Response,
                    user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)) -> IntegrationWorkOut:
    work, existing = PrefillAgent(db).request_prefill(user, case_id, body.evidence_id)
    response.status_code = 200 if existing else 201
    if not existing and work.work_status == "Queued":
        background.add_task(run_work_ids, [work.integration_work_id])
    return IntegrationWorkOut.model_validate(work)


@router.get("/{information_id}", response_model=InformationItemOut)
def get_item(case_id: uuid.UUID, information_id: uuid.UUID, user: CurrentUser = Depends(get_current_user),
             db: Session = Depends(get_db)) -> InformationItemOut:
    return InformationItemOut.model_validate(InformationService(db).get(user, case_id, information_id))


@router.post("/{information_id}/confirm", status_code=201, response_model=InformationItemOut)
def confirm_item(case_id: uuid.UUID, information_id: uuid.UUID, idempotency_key: str | None = Header(None, alias="Idempotency-Key"),
                 user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)) -> InformationItemOut:
    item, _ = InformationService(db).confirm(user, case_id, information_id, idempotency_key)
    return InformationItemOut.model_validate(item)


@router.post("/{information_id}/correct", status_code=201, response_model=InformationItemOut)
def correct_item(case_id: uuid.UUID, information_id: uuid.UUID, body: InformationItemCorrection,
                 idempotency_key: str | None = Header(None, alias="Idempotency-Key"),
                 user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)) -> InformationItemOut:
    item, _ = InformationService(db).correct(user, case_id, information_id, body, idempotency_key)
    return InformationItemOut.model_validate(item)
