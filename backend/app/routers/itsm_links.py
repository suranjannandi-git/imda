"""ITSM link routes (mounted under /api/v1 by main.py)."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, Header
from sqlalchemy.orm import Session

from app.database import get_db
from app.middleware.session_auth import get_current_user
from app.schemas.auth_schemas import CurrentUser
from app.schemas.b3_schemas import ItsmLinkOut, ItsmSyncRequest
from app.schemas.case_schemas import IntegrationWorkOut
from app.services.itsm_service import ItsmService
from app.services.work_runner import run_work_ids

router = APIRouter(prefix="/cases/{case_id}/itsm-links", tags=["itsm-links"])


@router.get("", response_model=list[ItsmLinkOut])
def list_itsm_links(case_id: uuid.UUID, user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)) -> list[ItsmLinkOut]:
    return [ItsmLinkOut.model_validate(r) for r in ItsmService(db).list_links(user, case_id)]


@router.post("", status_code=201, response_model=IntegrationWorkOut)
def sync_itsm_work(case_id: uuid.UUID, body: ItsmSyncRequest, background: BackgroundTasks,
                   idempotency_key: str | None = Header(None, alias="Idempotency-Key"),
                   user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)) -> IntegrationWorkOut:
    work, replayed = ItsmService(db).sync(user, case_id, body, idempotency_key)
    if not replayed and work.work_status == "Queued":
        background.add_task(run_work_ids, [work.integration_work_id])
    return IntegrationWorkOut.model_validate(work)
