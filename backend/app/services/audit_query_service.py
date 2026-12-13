"""AuditQueryService: read-only, paginated, scope-filtered audit history. There is no update or delete path."""

from __future__ import annotations

import datetime as dt
import uuid

from sqlalchemy.orm import Session

from app.clock import utcnow
from app.exceptions import ForbiddenError, NotFoundError
from app.models import AuditEvent
from app.repositories.b2_repository import AuditQueryRepository
from app.schemas.auth_schemas import CurrentUser
from app.services.authorization_service import AuthorizationService


class AuditQueryService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = AuditQueryRepository(db)
        self.authz = AuthorizationService(db)

    def list_events(
        self, actor: CurrentUser, *, case_id: uuid.UUID | None, correlation_id: str | None, event_type: str | None,
        entity_type: str | None, outcome_class: str | None, occurred_from: dt.datetime | None, occurred_to: dt.datetime | None,
        limit: int, offset: int,
    ) -> tuple[list[AuditEvent], int]:
        """Wide roles see every case; a procurement coordinator sees only cases they participate in; suppliers see nothing (403)."""
        scope: list[uuid.UUID] | None = None
        if self.authz.can(actor, "audit.read"):
            scope = None
        elif self.authz.can(actor, "audit.read_own_cases"):
            scope = self.repo.participant_case_ids(actor.user_id, utcnow())
        else:
            raise ForbiddenError()
        return self.repo.page(
            case_id=case_id, case_ids=scope, correlation_id=correlation_id, event_type=event_type, entity_type=entity_type,
            outcome_class=outcome_class, occurred_from=occurred_from, occurred_to=occurred_to, limit=limit, offset=offset)

    def get_event(self, actor: CurrentUser, audit_event_id: int) -> AuditEvent:
        self.authz.require_action(actor, "audit.read_one")
        row = self.repo.get(audit_event_id)
        if row is None:
            raise NotFoundError()
        return row
