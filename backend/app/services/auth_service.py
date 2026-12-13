"""AuthService: login (bcrypt, rate limit, session issue) and logout, all audited."""

from __future__ import annotations

import datetime as dt
import uuid
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.clock import utcnow
from app.exceptions import AuthenticationError, RateLimitedError
from app.models import LoginAttempt, UserAccount
from app.repositories.user_repository import LoginAttemptRepository, UserRepository
from app.schemas.audit_schemas import AuditEventIn
from app.security import burn_password_check, sha256_hex, verify_password
from app.services.audit_service import AuditService
from app.services.policy_service import PolicyService
from app.services.session_service import SessionService

INVALID_CREDENTIALS = "Invalid credentials"


@dataclass(frozen=True)
class LoginResult:
    token: str
    expires_at: dt.datetime
    inactivity_timeout_seconds: int | None
    user: UserAccount


class AuthService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.users = UserRepository(db)
        self.attempts = LoginAttemptRepository(db)
        self.policy = PolicyService(db)
        self.sessions = SessionService(db, self.policy)
        self.audit = AuditService(db)

    def login(self, login_name: str, password: str, source_ip: str, correlation_id: str) -> LoginResult:
        name = login_name.strip().lower()
        ip_hash = sha256_hex(source_ip)
        max_failures, window = self.policy.login_rate_limit()
        since = utcnow() - dt.timedelta(seconds=window)
        user = self.users.get_by_login_name(name)

        if self.attempts.count_failures_since(name, ip_hash, since) >= max_failures:
            self._attempt(name, user, ip_hash, False, correlation_id, "login.rate_limited", "warning")
            self.db.commit()
            raise RateLimitedError()

        valid = False
        if user is None:
            burn_password_check(password)
        else:
            valid = verify_password(password, user.password_hash) and user.access_status == "Active"
        if not valid or user is None:
            self._attempt(name, user, ip_hash, False, correlation_id, "login.failed", "notice")
            self.db.commit()
            raise AuthenticationError(INVALID_CREDENTIALS)

        issued = self.sessions.create(user, ip_hash, correlation_id)
        user.last_login_at = utcnow()
        self._attempt(name, user, ip_hash, True, correlation_id, "login.succeeded", "info")
        self.db.commit()
        return LoginResult(
            token=issued.token,
            expires_at=issued.record.expires_at,
            inactivity_timeout_seconds=self.policy.inactivity_policy_value(),
            user=user,
        )

    def logout(self, session_id: uuid.UUID, user_id: uuid.UUID, correlation_id: str) -> None:
        self.sessions.revoke(session_id, "logout")
        self.audit.record(
            AuditEventIn(
                event_type="logout",
                entity_type="session",
                entity_id=str(session_id),
                actor_type="user",
                actor_user_id=user_id,
                outcome_class="security_event",
                correlation_id=correlation_id,
            )
        )
        self.db.commit()

    def _attempt(
        self,
        name: str,
        user: UserAccount | None,
        ip_hash: str,
        succeeded: bool,
        correlation_id: str,
        event_type: str,
        severity: str,
    ) -> None:
        self.attempts.add(
            LoginAttempt(
                login_name_normalized=name,
                user_id=user.user_id if user else None,
                source_ip_hash=ip_hash,
                succeeded=succeeded,
                correlation_id=correlation_id,
            )
        )
        self.audit.record(
            AuditEventIn(
                event_type=event_type,
                severity=severity,
                entity_type="user_account",
                entity_id=str(user.user_id) if user else None,
                actor_type="user" if user else "system",
                actor_user_id=user.user_id if user else None,
                outcome_class="security_event",
                correlation_id=correlation_id,
            )
        )
