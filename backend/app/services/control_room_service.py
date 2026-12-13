"""ControlRoomService: derived read over cases, review tasks and exceptions. Nothing is stored; no sensitive detail is returned."""

from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.clock import utcnow
from app.repositories.b3_repository import ControlRoomRepository
from app.schemas.auth_schemas import CurrentUser
from app.schemas.b3_schemas import ControlRoomCaseOut
from app.services.authorization_service import AuthorizationService


class ControlRoomService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = ControlRoomRepository(db)
        self.authz = AuthorizationService(db)

    def list_cases(self, actor: CurrentUser, *, case_status: str | None, hold_reason_code: str | None, has_open_exception: bool | None,
                   pending_owner_user_id: uuid.UUID | None, limit: int, offset: int) -> tuple[list[ControlRoomCaseOut], int]:
        self.authz.require_action(actor, "control_room.read")
        rows, total = self.repo.list_rows(
            case_status=case_status, hold_reason_code=hold_reason_code, has_open_exception=has_open_exception,
            pending_owner_user_id=pending_owner_user_id, participant_user_id=actor.user_id if actor.base_role == "procurement_coordinator" else None,
            now=utcnow(), limit=limit, offset=offset)
        items = [
            ControlRoomCaseOut(
                case_id=r.case.case_id, case_reference=r.case.case_reference, supplier_reference=r.supplier_reference,
                supplier_name=r.supplier_name, case_status=r.case.case_status, current_stage=r.case.current_stage,
                registration_gate_status=r.gate_status, hold_reason_code=r.case.hold_reason_code, next_action_text=r.case.next_action_text,
                pending_owner_user_id=r.case.next_action_owner_user_id, pending_owner_role=r.case.next_action_owner_role,
                open_task_count=r.open_task_count, open_exception_count=r.open_exception_count,
                oldest_open_item_raised_at=r.oldest, updated_at=r.case.updated_at)
            for r in rows
        ]
        return items, total
