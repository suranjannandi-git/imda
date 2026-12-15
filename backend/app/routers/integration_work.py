"""Integration-work routes (mounted under /api/v1 by main.py)."""

from __future__ import annotations

import uuid
from typing import Literal

from fastapi import APIRouter, BackgroundTasks, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.middleware.session_auth import get_current_user
from app.schemas.auth_schemas import CurrentUser
from app.schemas.b3_schemas import Boundary
from app.schemas.case_schemas import IntegrationWorkOut
from app.schemas.common_schemas import Page
from app.services.integration_work_service import IntegrationWorkService
from app.services.work_runner import run_work_ids

router = APIRouter(prefix="/integration-work", tags=["integration-work"])
WorkType = Literal["supplier_lifecycle_sync", "mdg_validation_request", "itsm_create_or_update", "official_source_prefill",
                   "official_source_kyc_check", "notification_dispatch"]
WorkStatus = Literal["Queued", "In Progress", "Succeeded", "Failed", "Timed Out", "Conflict", "Retry Scheduled", "Needs Reconciliation",
                     "Manual Fallback"]


@router.get("", response_model=Page[IntegrationWorkOut])
def list_integration_work(
    case_id: uuid.UUID | None = None, boundary_type: Boundary | None = None, work_type: WorkType | None = None,
    work_status: WorkStatus | None = None, limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0),
    user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db),
) -> Page[IntegrationWorkOut]:
    rows, total = IntegrationWorkService(db).list_work(
        user, case_id=case_id, boundary_type=boundary_type, work_type=work_type, work_status=work_status, limit=limit, offset=offset)
    return Page[IntegrationWorkOut](items=[IntegrationWorkOut.model_validate(r) for r in rows], total=total, limit=limit, offset=offset)


@router.get("/{integration_work_id}", response_model=IntegrationWorkOut)
def get_integration_work(integration_work_id: uuid.UUID, user: CurrentUser = Depends(get_current_user),
                         db: Session = Depends(get_db)) -> IntegrationWorkOut:
    return IntegrationWorkOut.model_validate(IntegrationWorkService(db).get_for(user, integration_work_id))


@router.post("/{integration_work_id}/retry", response_model=IntegrationWorkOut)
def retry_integration_work(integration_work_id: uuid.UUID, background: BackgroundTasks, user: CurrentUser = Depends(get_current_user),
                           db: Session = Depends(get_db)) -> IntegrationWorkOut:
    work, scheduled = IntegrationWorkService(db).retry(user, integration_work_id)
    if scheduled:
        background.add_task(run_work_ids, [work.integration_work_id])
    return IntegrationWorkOut.model_validate(work)
