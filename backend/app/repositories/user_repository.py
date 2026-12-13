"""User and login-attempt data access."""

from __future__ import annotations

import datetime as dt
import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import LoginAttempt, UserAccount


class UserRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get(self, user_id: uuid.UUID) -> UserAccount | None:
        return self.db.get(UserAccount, user_id)

    def get_by_login_name(self, login_name: str) -> UserAccount | None:
        return self.db.scalar(select(UserAccount).where(UserAccount.login_name == login_name))

    def first_active_with_role(self, role: str) -> uuid.UUID | None:
        return self.db.scalar(select(UserAccount.user_id).where(
            UserAccount.base_role == role, UserAccount.access_status == "Active").order_by(UserAccount.login_name).limit(1))

    def add(self, user: UserAccount) -> UserAccount:
        self.db.add(user)
        self.db.flush()
        return user


class LoginAttemptRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def add(self, attempt: LoginAttempt) -> LoginAttempt:
        self.db.add(attempt)
        self.db.flush()
        return attempt

    def count_failures_since(self, login_name: str, source_ip_hash: str, since: dt.datetime) -> int:
        stmt = (
            select(func.count())
            .select_from(LoginAttempt)
            .where(
                LoginAttempt.login_name_normalized == login_name,
                LoginAttempt.source_ip_hash == source_ip_hash,
                LoginAttempt.succeeded.is_(False),
                LoginAttempt.occurred_at >= since,
            )
        )
        return int(self.db.scalar(stmt) or 0)
