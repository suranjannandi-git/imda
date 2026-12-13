"""AuthService / SessionService unit tests (service layer, real test DB)."""

from __future__ import annotations

import datetime as dt

import pytest
from conftest import DEMO_PASSWORD
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.clock import utcnow
from app.exceptions import (
    AuthenticationError,
    InactivityTimeoutError,
    RateLimitedError,
    SessionExpiredError,
    SessionRevokedError,
)
from app.models import AuditEvent, LoginAttempt, SessionRecord, UserAccount
from app.security import hash_password, hash_token, verify_password
from app.services.auth_service import AuthService
from app.services.policy_service import PolicyService
from app.services.session_service import SessionService


@pytest.fixture
def svc(seeded: None, db_session: Session) -> AuthService:
    return AuthService(db_session)


def test_bcrypt_cost_is_at_least_12() -> None:
    hashed = hash_password("Sup3r-secret!")
    assert hashed.startswith(("$2b$12$", "$2b$13$", "$2b$14$"))
    assert verify_password("Sup3r-secret!", hashed)
    assert not verify_password("wrong", hashed)


def test_login_stores_only_token_hash(svc: AuthService, db_session: Session) -> None:
    result = svc.login("anita.rao", DEMO_PASSWORD, "10.0.0.1", "corr-1")
    record = db_session.scalar(select(SessionRecord))
    assert record is not None
    assert record.token_hash == hash_token(result.token) and len(record.token_hash) == 64
    assert result.token not in record.token_hash
    assert record.expires_at > utcnow()
    assert result.inactivity_timeout_seconds is None  # policy decision still open


def test_login_name_is_normalised(svc: AuthService) -> None:
    assert svc.login("  ANITA.Rao ", DEMO_PASSWORD, "10.0.0.1", "c").user.login_name == "anita.rao"


def test_wrong_password_and_disabled_account_same_message(svc: AuthService, db_session: Session) -> None:
    with pytest.raises(AuthenticationError) as wrong:
        svc.login("anita.rao", "nope", "10.0.0.1", "c")
    user = db_session.scalar(select(UserAccount).where(UserAccount.login_name == "ravi.kulkarni"))
    assert user is not None
    user.access_status = "Disabled"
    db_session.commit()
    with pytest.raises(AuthenticationError) as disabled:
        svc.login("ravi.kulkarni", DEMO_PASSWORD, "10.0.0.1", "c")
    with pytest.raises(AuthenticationError) as unknown:
        svc.login("ghost", "nope", "10.0.0.1", "c")
    assert wrong.value.detail == disabled.value.detail == unknown.value.detail


def test_eleventh_failure_is_rate_limited(svc: AuthService, db_session: Session) -> None:
    for _ in range(10):
        with pytest.raises(AuthenticationError):
            svc.login("anita.rao", "bad", "10.0.0.9", "c")
    with pytest.raises(RateLimitedError):
        svc.login("anita.rao", "bad", "10.0.0.9", "c")
    # even the right password is refused while limited; another source IP is unaffected
    with pytest.raises(RateLimitedError):
        svc.login("anita.rao", DEMO_PASSWORD, "10.0.0.9", "c")
    assert svc.login("anita.rao", DEMO_PASSWORD, "10.0.0.10", "c").token
    assert db_session.scalar(select(LoginAttempt).where(LoginAttempt.succeeded.is_(True))) is not None


def test_failures_outside_window_do_not_count(svc: AuthService, db_session: Session) -> None:
    for _ in range(10):
        with pytest.raises(AuthenticationError):
            svc.login("anita.rao", "bad", "10.0.0.9", "c")
    old = utcnow() - dt.timedelta(minutes=16)
    for attempt in db_session.scalars(select(LoginAttempt)):
        attempt.occurred_at = old
    db_session.commit()
    assert svc.login("anita.rao", DEMO_PASSWORD, "10.0.0.9", "c").token


def test_login_events_are_audited_without_secrets(svc: AuthService, db_session: Session) -> None:
    with pytest.raises(AuthenticationError):
        svc.login("anita.rao", "bad-password-123", "10.0.0.1", "corr-x")
    svc.login("anita.rao", DEMO_PASSWORD, "10.0.0.1", "corr-y")
    events = list(db_session.scalars(select(AuditEvent).where(AuditEvent.case_id.is_(None))))  # seeded case events are not login events
    assert {"login.failed", "login.succeeded"} <= {e.event_type for e in events}
    assert all(e.outcome_class == "security_event" for e in events)
    assert "bad-password-123" not in repr([vars(e) for e in events])


def test_session_validate_updates_activity_and_rejects_bad_states(svc: AuthService, db_session: Session) -> None:
    sessions = SessionService(db_session)
    token = svc.login("anita.rao", DEMO_PASSWORD, "10.0.0.1", "c").token
    record = db_session.scalar(select(SessionRecord))
    assert record is not None
    record.last_activity_at = utcnow() - dt.timedelta(minutes=5)
    db_session.commit()
    before = record.last_activity_at
    assert sessions.validate(token, "c").record.last_activity_at > before

    with pytest.raises(AuthenticationError):
        sessions.validate("not-a-token", "c")

    record.last_activity_at = utcnow() - dt.timedelta(hours=2)
    db_session.commit()
    with pytest.raises(InactivityTimeoutError):
        sessions.validate(token, "c")
    assert record.revoked_reason == "inactivity"
    with pytest.raises(SessionRevokedError):
        sessions.validate(token, "c")


def test_session_absolute_expiry(svc: AuthService, db_session: Session) -> None:
    token = svc.login("anita.rao", DEMO_PASSWORD, "10.0.0.1", "c").token
    record = db_session.scalar(select(SessionRecord))
    assert record is not None
    record.expires_at = utcnow() - dt.timedelta(seconds=1)
    db_session.commit()
    with pytest.raises(SessionExpiredError):
        SessionService(db_session).validate(token, "c")
    assert record.revoked_reason == "expiry"


def test_logout_revokes_with_reason(svc: AuthService, db_session: Session) -> None:
    result = svc.login("anita.rao", DEMO_PASSWORD, "10.0.0.1", "c")
    record = db_session.scalar(select(SessionRecord))
    assert record is not None
    svc.logout(record.session_id, result.user.user_id, "c")
    assert record.revoked_at is not None and record.revoked_reason == "logout"
    with pytest.raises(SessionRevokedError):
        SessionService(db_session).validate(result.token, "c")


def test_policy_rate_limit_is_parsed_from_policy_text(seeded: None, db_session: Session) -> None:
    assert PolicyService(db_session).login_rate_limit() == (10, 900)
    view = PolicyService(db_session).get("kyc.source_permissions")
    assert view is not None and view.is_open and "no official source" in (view.safe_behaviour or "")
