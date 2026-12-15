"""Audit event routes. Read-only: there is deliberately no POST, PATCH, PUT or DELETE."""

from __future__ import annotations

import datetime as dt
import uuid
from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.middleware.session_auth import get_current_user
from app.schemas.auth_schemas import CurrentUser
from app.schemas.b2_schemas import AuditEventOut
from app.schemas.common_schemas import Page
from app.services.audit_query_service import AuditQueryService

router = APIRouter(prefix="/audit-events", tags=["audit-events"])

OutcomeClassQuery = Literal[
    "agent_assistance", "accountable_human_outcome", "retained_system_outcome", "integration_event", "security_event", "system_event"]


@router.get("", response_model=Page[AuditEventOut])
def list_audit_events(
    case_id: uuid.UUID | None = None, correlation_id: str | None = Query(None, max_length=64), event_type: str | None = Query(None, max_length=60),
    entity_type: str | None = Query(None, max_length=40), outcome_class: OutcomeClassQuery | None = None,
    occurred_from: dt.datetime | None = None, occurred_to: dt.datetime | None = None,
    limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0),
    user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db),
) -> Page[AuditEventOut]:
    rows, total = AuditQueryService(db).list_events(
        user, case_id=case_id, correlation_id=correlation_id, event_type=event_type, entity_type=entity_type,
        outcome_class=outcome_class, occurred_from=occurred_from, occurred_to=occurred_to, limit=limit, offset=offset)
    return Page[AuditEventOut](items=[AuditEventOut.model_validate(r) for r in rows], total=total, limit=limit, offset=offset)


@router.get("/{audit_event_id}", response_model=AuditEventOut)
def get_audit_event(audit_event_id: int, user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)) -> AuditEventOut:
    return AuditEventOut.model_validate(AuditQueryService(db).get_event(user, audit_event_id))
