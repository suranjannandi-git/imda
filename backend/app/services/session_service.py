"""SessionService: server-side revocable sessions; only the SHA-256 token hash is stored."""

from __future__ import annotations

import datetime as dt
import uuid
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.clock import utcnow
from app.exceptions import (
    AuthenticationError,
    InactivityTimeoutError,
    SessionExpiredError,
    SessionRevokedError,
)
from app.models import SessionRecord, UserAccount
from app.repositories.session_repository import SessionRepository
from app.repositories.user_repository import UserRepository
from app.schemas.audit_schemas import AuditEventIn
from app.security import hash_token, new_token
from app.services.audit_service import AuditService
from app.services.policy_service import PolicyService


@dataclass(frozen=True)
class IssuedSession:
    token: str
    record: SessionRecord


@dataclass(frozen=True)
class ValidatedSession:
    record: SessionRecord
    user: UserAccount


class SessionService:
    def __init__(self, db: Session, policy: PolicyService | None = None) -> None:
        self.db = db
        self.sessions = SessionRepository(db)
        self.users = UserRepository(db)
        self.policy = policy or PolicyService(db)
        self.audit = AuditService(db)

    def create(self, user: UserAccount, source_ip_hash: str | None, correlation_id: str) -> IssuedSession:
        now = utcnow()
        token = new_token()
        record = SessionRecord(
            user_id=user.user_id,
            token_hash=hash_token(token),
            issued_at=now,
            last_activity_at=now,
            expires_at=now + dt.timedelta(seconds=self.policy.session_absolute_lifetime_seconds()),
            source_ip_hash=source_ip_hash,
            correlation_id=correlation_id,
        )
        self.sessions.add(record)
        return IssuedSession(token=token, record=record)

    def validate(self, token: str, correlation_id: str) -> ValidatedSession:
        """Resolve a bearer token. Expired/inactive sessions are revoked (committed) before the 401."""
        record = self.sessions.get_by_token_hash(hash_token(token))
        if record is None:
            raise AuthenticationError("Authentication required")
        if record.revoked_at is not None:
            raise SessionRevokedError()
        now = utcnow()
        user = self.users.get(record.user_id)
        if user is None or user.access_status != "Active":
            self._end(record, "access_removed", correlation_id, user.user_id if user else None)
            raise AuthenticationError("Authentication required")
        if record.expires_at <= now:
            self._end(record, "expiry", correlation_id, user.user_id)
            raise SessionExpiredError()
        inactivity = dt.timedelta(seconds=self.policy.session_inactivity_timeout_seconds())
        if record.last_activity_at + inactivity <= now:
            self._end(record, "inactivity", correlation_id, user.user_id)
            raise InactivityTimeoutError()
        record.last_activity_at = now
        self.db.commit()
        return ValidatedSession(record=record, user=user)

    def revoke(self, session_id: uuid.UUID, reason: str, revoked_by: uuid.UUID | None = None) -> None:
        record = self.db.get(SessionRecord, session_id)
        if record is None or record.revoked_at is not None:
            return
        record.revoked_at = utcnow()
        record.revoked_reason = reason
        record.revoked_by_user_id = revoked_by

    def _end(self, record: SessionRecord, reason: str, correlation_id: str, user_id: uuid.UUID | None) -> None:
        self.revoke(record.session_id, reason)
        self.audit.record(
            AuditEventIn(
                event_type=f"session.{reason}",
                severity="notice",
                entity_type="session",
                entity_id=str(record.session_id),
                actor_type="system",
                actor_user_id=user_id,
                outcome_class="security_event",
                reason_reference=reason,
                correlation_id=correlation_id,
            )
        )
        self.db.commit()
