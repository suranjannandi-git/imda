"""Acceptance: PB-001 auth over HTTP, security headers, redaction, error shape."""

from __future__ import annotations

import datetime as dt
import json

import pytest
import structlog
from conftest import DEMO_PASSWORD, auth_headers_for, login
from fastapi import Depends
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.clock import utcnow
from app.config import Settings
from app.main import create_app
from app.middleware.request_logging import REDACTED, redact_processor
from app.middleware.session_auth import get_current_user, require_roles
from app.models import SessionRecord
from app.schemas.auth_schemas import CurrentUser


def _register_probes() -> None:
    from app.main import app as the_app

    if any(getattr(r, "path", "") == "/_probe/any" for r in the_app.routes):
        return

    @the_app.get("/_probe/any", include_in_schema=False)
    def any_user(user: CurrentUser = Depends(get_current_user)) -> dict[str, str]:
        return {"role": user.base_role}

    @the_app.get("/_probe/coordinator", include_in_schema=False)
    def coordinator(user: CurrentUser = Depends(require_roles("procurement_coordinator"))) -> dict[str, str]:
        return {"ok": "yes"}


@pytest.fixture
def protected(client: TestClient) -> TestClient:
    """Throwaway protected routes on the real app to exercise get_current_user/require_roles."""
    _register_probes()
    return client


def test_missing_token_is_401_with_detail(protected: TestClient) -> None:
    response = protected.get("/_probe/any")
    assert response.status_code == 401
    assert set(response.json()) == {"detail"}


def test_valid_token_resolves_current_user(protected: TestClient) -> None:
    headers = auth_headers_for(protected, "meera.iyer")
    assert protected.get("/_probe/any", headers=headers).json() == {"role": "procurement_coordinator"}


def test_revoked_session_is_401(protected: TestClient) -> None:
    headers = auth_headers_for(protected, "anita.rao")
    assert protected.post("/api/v1/auth/logout", headers=headers).status_code == 204
    assert protected.get("/_probe/any", headers=headers).status_code == 401
    assert protected.post("/api/v1/auth/logout", headers=headers).status_code == 401  # naturally idempotent


def test_expired_session_is_401(protected: TestClient, db_session: Session) -> None:
    headers = auth_headers_for(protected, "anita.rao")
    record = db_session.scalar(select(SessionRecord))
    assert record is not None
    record.expires_at = utcnow() - dt.timedelta(seconds=5)
    db_session.commit()
    assert protected.get("/_probe/any", headers=headers).status_code == 401


def test_inactive_session_is_401(protected: TestClient, db_session: Session) -> None:
    headers = auth_headers_for(protected, "anita.rao")
    record = db_session.scalar(select(SessionRecord))
    assert record is not None
    record.last_activity_at = utcnow() - dt.timedelta(hours=3)
    db_session.commit()
    assert protected.get("/_probe/any", headers=headers).status_code == 401


def test_disabled_account_session_is_401(protected: TestClient, db_session: Session) -> None:
    from app.models import UserAccount

    headers = auth_headers_for(protected, "anita.rao")
    user = db_session.scalar(select(UserAccount).where(UserAccount.login_name == "anita.rao"))
    assert user is not None
    user.access_status = "Disabled"
    db_session.commit()
    assert protected.get("/_probe/any", headers=headers).status_code == 401


def test_require_roles_403_for_wrong_role(protected: TestClient) -> None:
    assert protected.get("/_probe/coordinator", headers=auth_headers_for(protected, "anita.rao")).status_code == 403
    assert protected.get("/_probe/coordinator", headers=auth_headers_for(protected, "meera.iyer")).status_code == 200


def test_login_failure_modes_over_http(client: TestClient) -> None:
    wrong = client.post("/api/v1/auth/login", json={"login_name": "anita.rao", "password": "bad"})
    unknown = client.post("/api/v1/auth/login", json={"login_name": "nobody", "password": "bad"})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()
    assert client.post("/api/v1/auth/login", json={"login_name": "x"}).status_code == 422


def test_eleventh_failed_login_is_429(client: TestClient) -> None:
    codes = [
        client.post("/api/v1/auth/login", json={"login_name": "arjun.audit", "password": "bad"}).status_code
        for _ in range(11)
    ]
    assert codes[:10] == [401] * 10 and codes[10] == 429
    assert set(client.post("/api/v1/auth/login", json={"login_name": "arjun.audit", "password": "bad"}).json()) == {
        "detail"
    }


def test_login_response_never_contains_password_hash(client: TestClient) -> None:
    text = json.dumps(login(client, "sana.owner"))
    assert "password_hash" not in text and DEMO_PASSWORD not in text


def test_supplier_org_link_in_login_response(client: TestClient) -> None:
    anita, ravi = login(client, "anita.rao")["user"], login(client, "ravi.kulkarni")["user"]
    assert anita["supplier_org_id"] and ravi["supplier_org_id"] and anita["supplier_org_id"] != ravi["supplier_org_id"]
    assert login(client, "meera.iyer")["user"]["supplier_org_id"] is None


# ---------------------------------------------------------------- headers, correlation, errors, CORS
def test_security_headers_on_success_and_error(client: TestClient) -> None:
    for response in (client.get("/health"), client.get("/api/v1/nope")):
        assert response.headers["X-Content-Type-Options"] == "nosniff"
        assert response.headers["X-Frame-Options"] == "DENY"
        assert "max-age" in response.headers["Strict-Transport-Security"]


def test_correlation_id_reused_or_generated(client: TestClient) -> None:
    assert client.get("/health", headers={"X-Correlation-ID": "abc-123"}).headers["X-Correlation-ID"] == "abc-123"
    generated = client.get("/health", headers={"X-Correlation-ID": "bad value!!"}).headers["X-Correlation-ID"]
    assert generated and generated != "bad value!!"
    assert client.get("/health").headers["X-Correlation-ID"]


def test_unknown_route_is_404_detail(client: TestClient) -> None:
    response = client.get("/api/v1/does-not-exist")
    assert response.status_code == 404 and set(response.json()) == {"detail"}


def test_unhandled_exception_is_fixed_500(client: TestClient) -> None:
    @client.app.get("/_probe/boom", include_in_schema=False)  # type: ignore[attr-defined]
    def boom() -> None:
        raise RuntimeError("secret internals")

    response = TestClient(client.app, raise_server_exceptions=False).get("/_probe/boom")
    assert response.status_code == 500
    assert response.json() == {"detail": "Internal error"}
    assert response.headers["X-Content-Type-Options"] == "nosniff"


def test_cors_allow_list_only(client: TestClient) -> None:
    ok = client.options(
        "/api/v1/auth/login",
        headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "POST"},
    )
    assert ok.headers.get("access-control-allow-origin") == "http://localhost:5173"
    bad = client.options(
        "/api/v1/auth/login", headers={"Origin": "http://evil.test", "Access-Control-Request-Method": "POST"}
    )
    assert "access-control-allow-origin" not in bad.headers


def test_docs_only_in_development_or_test() -> None:
    def build(env: str) -> TestClient:
        return TestClient(create_app(Settings(environment=env)))

    assert build("development").get("/docs").status_code == 200
    assert build("test").get("/openapi.json").status_code == 200


def test_production_requires_explicit_settings() -> None:
    with pytest.raises(ValueError):
        Settings(environment="production")
    with pytest.raises(ValueError):
        Settings(environment="development", cors_origins="*")
    with pytest.raises(ValueError):
        Settings(environment="development", bcrypt_rounds=4)


def test_readiness_ok_and_failure_hides_internals(client: TestClient) -> None:
    from app.database import get_db

    class Broken:
        def execute(self, *_a: object, **_k: object) -> None:
            raise RuntimeError("db password=hunter2")

    client.app.dependency_overrides[get_db] = lambda: Broken()  # type: ignore[attr-defined]
    response = client.get("/health/ready")
    assert response.status_code == 500
    assert "hunter2" not in response.text and set(response.json()) == {"detail"}


# ---------------------------------------------------------------- redaction
def test_redaction_processor_masks_sensitive_keys() -> None:
    event = {
        "event": "x", "password": "p", "Authorization": "Bearer abc", "token": "t", "idempotency_key": "k",
        "value_text": "secret value", "tax_identifier": "TAX1", "bank_account_reference": "B1", "status": 200,
        "nested": {"access_token": "zzz", "ok": 1},
    }
    out = redact_processor(None, "info", dict(event))
    assert out["password"] == out["Authorization"] == out["token"] == REDACTED
    assert out["idempotency_key"] == out["value_text"] == out["tax_identifier"] == REDACTED
    assert out["bank_account_reference"] == REDACTED
    assert out["nested"] == {"access_token": REDACTED, "ok": 1}
    assert out["status"] == 200 and out["event"] == "x"


def test_request_logs_contain_no_secrets(client: TestClient, capsys: pytest.CaptureFixture[str]) -> None:
    structlog.reset_defaults()
    from app.middleware.request_logging import configure_logging

    configure_logging("INFO")
    body = login(client, "anita.rao")
    client.post("/api/v1/auth/login", json={"login_name": "anita.rao", "password": "very-secret-pw"})
    logged = capsys.readouterr().out
    assert "very-secret-pw" not in logged and body["access_token"] not in logged and DEMO_PASSWORD not in logged
    assert '"path": "/api/v1/auth/login"' in logged
    configure_logging("WARNING")
