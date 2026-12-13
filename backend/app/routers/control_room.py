"""Control-room routes (mounted under /api/v1 by main.py)."""

from __future__ import annotations

import uuid
from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.middleware.session_auth import get_current_user
from app.schemas.auth_schemas import CurrentUser
from app.schemas.b3_schemas import ControlRoomCaseOut
from app.schemas.common_schemas import Page
from app.services.control_room_service import ControlRoomService

router = APIRouter(prefix="/control-room", tags=["control-room"])
HoldReason = Literal[
    "duplicate_block", "identity_conflict", "tax_conflict", "bank_discrepancy", "missing_evidence", "unconfirmed_proposals", "kyc_pending",
    "kyc_resubmit", "source_unavailable", "source_conflict", "integration_uncertainty", "finance_tax_open", "compliance_risk_open"]


@router.get("/cases", response_model=Page[ControlRoomCaseOut])
def list_control_room_cases(
    case_status: Literal["Open", "Held", "Withdrawn"] | None = None, hold_reason_code: HoldReason | None = None,
    has_open_exception: bool | None = None, pending_owner_user_id: uuid.UUID | None = None,
    limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0),
    user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db),
) -> Page[ControlRoomCaseOut]:
    rows, total = ControlRoomService(db).list_cases(
        user, case_status=case_status, hold_reason_code=hold_reason_code, has_open_exception=has_open_exception,
        pending_owner_user_id=pending_owner_user_id, limit=limit, offset=offset)
    return Page[ControlRoomCaseOut](items=rows, total=total, limit=limit, offset=offset)
