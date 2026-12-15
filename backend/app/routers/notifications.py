"""Notification routes (mounted under /api/v1 by main.py)."""

from __future__ import annotations

import uuid
from typing import Literal

from fastapi import APIRouter, BackgroundTasks, Depends, Header, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.middleware.session_auth import get_current_user
from app.schemas.auth_schemas import CurrentUser
from app.schemas.b3_schemas import Channel, NotificationDispatchRequest, NotificationOut, SupplierNotificationOut
from app.schemas.common_schemas import Page
from app.services.notification_service import NotificationService
from app.services.work_runner import run_work_ids

router = APIRouter(prefix="/cases/{case_id}/notifications", tags=["notifications"])
DeliveryStatus = Literal["Queued", "Sent", "Delivered", "Failed", "Suppressed"]


@router.get("")
def list_notifications(
    case_id: uuid.UUID, delivery_status: DeliveryStatus | None = None, channel: Channel | None = None,
    limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0),
    user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db),
) -> Page[NotificationOut | SupplierNotificationOut]:
    rows, total = NotificationService(db).list_notifications(user, case_id, delivery_status, channel, limit, offset)
    return Page[NotificationOut | SupplierNotificationOut].model_construct(items=rows, total=total, limit=limit, offset=offset)


@router.post("", status_code=201, response_model=NotificationOut)
def dispatch_notification(case_id: uuid.UUID, body: NotificationDispatchRequest, background: BackgroundTasks,
                          idempotency_key: str | None = Header(None, alias="Idempotency-Key"),
                          user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)) -> NotificationOut:
    delivery, work = NotificationService(db).dispatch(user, case_id, body, idempotency_key)
    if work is not None and work.work_status == "Queued":
        background.add_task(run_work_ids, [work.integration_work_id])
    return NotificationOut.model_validate(delivery)
