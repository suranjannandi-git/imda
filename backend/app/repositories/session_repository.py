"""Session record data access."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import SessionRecord


class SessionRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def add(self, record: SessionRecord) -> SessionRecord:
        self.db.add(record)
        self.db.flush()
        return record

    def get_by_token_hash(self, token_hash: str) -> SessionRecord | None:
        return self.db.scalar(select(SessionRecord).where(SessionRecord.token_hash == token_hash))
