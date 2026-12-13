"""Review-task routes (mounted under /api/v1 by main.py)."""

from __future__ import annotations

import uuid
from typing import Literal

from fastapi import APIRouter, Depends, Header, Query, Response
from sqlalchemy.orm import Session

from app.database import get_db
from app.middleware.session_auth import get_current_user
from app.schemas.auth_schemas import CurrentUser
from app.schemas.b3_schemas import (
    ManualSupportRequest,
    ReviewTaskAssign,
    ReviewTaskCreate,
    ReviewTaskDisposition,
    ReviewTaskOut,
)
from app.schemas.common_schemas import Page
from app.schemas.registration_schemas import SupplierTaskOut
from app.services.review_task_service import ReviewTaskService

router = APIRouter(tags=["review-tasks"])
TaskView = ReviewTaskOut | SupplierTaskOut
TaskStatus = Literal["Open", "In Progress", "Dispositioned", "Cancelled"]
ReviewType = Literal["finance_tax_validation", "compliance_risk_kyc_pending", "supplier_correction", "source_fallback",
                     "delivery_followup", "reconciliation_followup"]
Route = Literal["finance_tax", "compliance_risk", "supplier", "procurement_operations", "operations", "system_owner"]


@router.get("/review-tasks")
def list_review_tasks(
    case_id: uuid.UUID | None = None, task_status: TaskStatus | None = None, review_type: ReviewType | None = None,
    accountable_route: Route | None = None, owner_user_id: uuid.UUID | None = None, overdue: bool = False,
    limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0),
    user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db),
) -> Page[TaskView]:
    rows, total = ReviewTaskService(db).list_tasks(
        user, case_id=case_id, task_status=task_status, review_type=review_type, route=accountable_route,
        owner_user_id=owner_user_id, overdue=overdue, limit=limit, offset=offset)
    return Page[TaskView].model_construct(items=rows, total=total, limit=limit, offset=offset)


@router.get("/review-tasks/{task_id}")
def get_review_task(task_id: uuid.UUID, user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)) -> TaskView:
    return ReviewTaskService(db).get_task(user, task_id)


@router.post("/review-tasks/{task_id}/assign", response_model=ReviewTaskOut)
def assign_review_task(task_id: uuid.UUID, body: ReviewTaskAssign, user: CurrentUser = Depends(get_current_user),
                       db: Session = Depends(get_db)) -> ReviewTaskOut:
    return ReviewTaskService(db).assign(user, task_id, body.owner_user_id)


@router.post("/review-tasks/{task_id}/disposition", response_model=ReviewTaskOut)
def disposition_review_task(
    task_id: uuid.UUID, body: ReviewTaskDisposition, idempotency_key: str | None = Header(None, alias="Idempotency-Key"),
    user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db),
) -> ReviewTaskOut:
    return ReviewTaskService(db).disposition(user, task_id, body, idempotency_key)


@router.post("/cases/{case_id}/review-tasks", status_code=201, response_model=ReviewTaskOut)
def create_review_task(case_id: uuid.UUID, body: ReviewTaskCreate, user: CurrentUser = Depends(get_current_user),
                       db: Session = Depends(get_db)) -> ReviewTaskOut:
    return ReviewTaskService(db).create_for_case(user, case_id, body)


@router.post("/cases/{case_id}/manual-support-requests", status_code=201)
def request_manual_support(case_id: uuid.UUID, body: ManualSupportRequest, response: Response,
                           user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)) -> TaskView:
    task, created = ReviewTaskService(db).manual_support(user, case_id, body)
    if not created:
        response.status_code = 200
    return task
