"""AuditService: append-only writer for audit_events."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.models import AuditEvent
from app.repositories.audit_repository import AuditRepository
from app.schemas.audit_schemas import AuditEventIn


class AuditService:
    def __init__(self, db: Session) -> None:
        self.repo = AuditRepository(db)

    def record(self, event: AuditEventIn) -> int:
        """Append one event inside the caller's transaction (the caller commits). Returns its id."""
        row = AuditEvent(**event.model_dump())
        self.repo.append(row)
        return row.audit_event_id
