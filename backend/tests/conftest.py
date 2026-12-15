# backend/tests/conftest.py - shared by every test file. Extend it; never add a second database setup.
from __future__ import annotations

import os
import sqlite3
import tempfile
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

# 1. Configuration BEFORE anything imports the app: the committed dev.env, then test overrides.
_BACKEND = Path(__file__).resolve().parents[1]
for _seed in ("dev.env", ".env.example"):
    if (_BACKEND / _seed).is_file():
        for _line in (_BACKEND / _seed).read_text().splitlines():
            _line = _line.strip()
            if _line and not _line.startswith("#") and "=" in _line:
                _key, _value = _line.removeprefix("export ").split("=", 1)
                os.environ.setdefault(_key.strip(), _value.strip().strip("\"'"))
        break
_DB_FILE = Path(tempfile.mkdtemp()) / "test.db"
os.environ["DATABASE_URL"] = f"sqlite:///{_DB_FILE.as_posix()}"
os.environ["ENVIRONMENT"] = "test"
os.environ["SEED_ON_START"] = "false"  # fixtures seed explicitly

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

import app.models  # noqa: E402, F401  - registers every model on Base before create_all
from app.adapters.base import AdapterEvidence, BaseAdapter  # noqa: E402
from app.clock import utcnow  # noqa: E402
from app.database import Base, SessionLocal, engine, get_db  # noqa: E402
from app.main import app as fastapi_app  # noqa: E402  (last: `import app.models` rebinds `app`)
from app.middleware.request_logging import configure_logging  # noqa: E402
from app.seed import seed_database  # noqa: E402
from app.seed_data.personas import PERSONA_BY_LOGIN, PERSONAS, SUPPLIERS  # noqa: E402

DEMO_PASSWORD = os.environ["SEED_DEFAULT_PASSWORD"]
ROLE_PERSONA: dict[str, str] = {p.base_role: p.login_name for p in PERSONAS if p.base_role != "supplier_user"}
ROLE_PERSONA["supplier_user"] = "anita.rao"
configure_logging("WARNING")


def _copy_database(source: Path, target: Path) -> None:
    engine.dispose()  # no pooled connection keeps the old pages
    src, dst = sqlite3.connect(source), sqlite3.connect(target)
    try:
        src.backup(dst)
    finally:
        src.close()
        dst.close()


@pytest.fixture(scope="session")
def _template_db() -> Path:
    """Schema built ONCE per run with create_all (tests only; the app uses Alembic)."""
    Base.metadata.create_all(engine)
    path = _DB_FILE.with_name("template.db")
    _copy_database(_DB_FILE, path)
    return path


@pytest.fixture(autouse=True)
def _fresh_database(_template_db: Path) -> None:
    _copy_database(_template_db, _DB_FILE)


@pytest.fixture(scope="session")
def _seeded_file(_template_db: Path) -> Path:
    """Reference data and the nine personas, seeded ONCE per run into their own copy."""
    path = _DB_FILE.with_name("seeded.db")
    _copy_database(_template_db, path)
    with SessionLocal() as session:
        seed_database(session)
        session.commit()
    _copy_database(_DB_FILE, path)  # seeding wrote into the live file; snapshot it
    _copy_database(_template_db, _DB_FILE)
    return path


@pytest.fixture
def seeded(_seeded_file: Path) -> None:
    _copy_database(_seeded_file, _DB_FILE)


@pytest.fixture
def db_session() -> Iterator[Session]:
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def client(seeded: None, db_session: Session) -> Iterator[TestClient]:
    fastapi_app.dependency_overrides[get_db] = lambda: db_session
    with TestClient(fastapi_app) as test_client:
        yield test_client
    fastapi_app.dependency_overrides.clear()


def login(client: TestClient, persona: str = "anita.rao", password: str | None = None) -> dict[str, Any]:
    """Log in through the REAL endpoint with the REAL seed credentials; returns the TokenResponse body."""
    assert persona in PERSONA_BY_LOGIN, f"unknown persona {persona}"
    response = client.post(
        "/api/v1/auth/login", json={"login_name": persona, "password": password or DEMO_PASSWORD}
    )
    assert response.status_code == 200, response.text
    body: dict[str, Any] = response.json()
    return body


def auth_headers_for(client: TestClient, persona: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {login(client, persona)['access_token']}"}


@pytest.fixture
def auth_headers(client: TestClient) -> Callable[[str], dict[str, str]]:
    """auth_headers("supplier_user" | "meera.iyer" | ...) accepts a base role or a persona login name."""

    def _headers(role_or_persona: str = "supplier_user") -> dict[str, str]:
        return auth_headers_for(client, ROLE_PERSONA.get(role_or_persona, role_or_persona))

    return _headers


# ---------------------------------------------------------------- model factories (real field names)
class Factories:
    """Build and flush valid rows. Every factory accepts overrides for any column."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def _add(self, obj: Any) -> Any:
        self.db.add(obj)
        self.db.flush()
        return obj

    def supplier_org(self, **kw: Any) -> app.models.SupplierOrganization:
        n = _seq()
        data: dict[str, Any] = dict(supplier_reference=f"SUP-T{n}", legal_entity_name=f"Test Supplier {n}")
        return self._add(app.models.SupplierOrganization(**{**data, **kw}))

    def user(self, **kw: Any) -> app.models.UserAccount:
        n = _seq()
        data: dict[str, Any] = dict(
            login_name=f"user{n}", password_hash="x" * 60, display_name=f"User {n}",
            user_type="staff", base_role="operations_user",
        )
        return self._add(app.models.UserAccount(**{**data, **kw}))

    def case(self, **kw: Any) -> app.models.OnboardingCase:
        if "supplier_org_id" not in kw:
            kw["supplier_org_id"] = self.supplier_org().supplier_org_id
        if "created_by_user_id" not in kw:
            kw["created_by_user_id"] = self.user().user_id
        data: dict[str, Any] = dict(case_reference=f"CASE-T{_seq()}")
        return self._add(app.models.OnboardingCase(**{**data, **kw}))

    def gate(self, case_id: Any = None, **kw: Any) -> app.models.LifecycleGate:
        data: dict[str, Any] = dict(
            case_id=case_id or self.case().case_id, gate_type="registration", accountable_owner="Procurement"
        )
        return self._add(app.models.LifecycleGate(**{**data, **kw}))

    def agent_action(self, case_id: Any = None, **kw: Any) -> app.models.AgentAction:
        data: dict[str, Any] = dict(
            case_id=case_id or self.case().case_id, agent_type="prefill", action_type="prefill_proposal",
            output_class="proposal", explanation_reference="test", correlation_id="corr-test",
        )
        return self._add(app.models.AgentAction(**{**data, **kw}))

    def integration_work(self, case_id: Any = None, **kw: Any) -> app.models.IntegrationWork:
        data: dict[str, Any] = dict(
            case_id=case_id or self.case().case_id, boundary_type="itsm", work_type="itsm_create_or_update",
            initiating_component="orchestrator_agent", authoritative_owner="ITSM", correlation_id="corr-test",
        )
        return self._add(app.models.IntegrationWork(**{**data, **kw}))

    def audit_event(self, **kw: Any) -> app.models.AuditEvent:
        data: dict[str, Any] = dict(
            event_type="test.event", entity_type="test", actor_type="system", outcome_class="system_event",
            correlation_id="corr-test",
        )
        return self._add(app.models.AuditEvent(**{**data, **kw}))

    def session_record(self, user_id: Any, token: str = "tok", **kw: Any) -> app.models.SessionRecord:
        from app.security import hash_token

        now = utcnow()
        data: dict[str, Any] = dict(
            user_id=user_id, token_hash=hash_token(token), issued_at=now, last_activity_at=now,
            expires_at=now.replace(year=now.year + 1),
        )
        return self._add(app.models.SessionRecord(**{**data, **kw}))


_counter = 0


def _seq() -> int:
    global _counter
    _counter += 1
    return _counter


@pytest.fixture
def factories(db_session: Session) -> Factories:
    return Factories(db_session)


# ---------------------------------------------------------------- local adapter doubles
class FakeAdapter(BaseAdapter):
    """Deterministic local double: returns configured evidence, records requests, can simulate failure."""

    boundary_type = "test"

    def __init__(self, failure_class: str | None = None, reference: str | None = "EXT-1") -> None:
        super().__init__()
        self.failure_class = failure_class
        self.reference = reference
        self.requests: list[dict[str, Any]] = []

    def _execute(self, request: dict[str, Any], started: Any) -> AdapterEvidence:
        self.requests.append(request)
        if self.failure_class == "raise":
            raise TimeoutError("simulated")
        return AdapterEvidence(
            external_reference=self.reference, outcome_summary="ok" if not self.failure_class else "failed",
            requested_at=started, responded_at=utcnow(), failure_class=self.failure_class,
        )


@pytest.fixture
def fake_adapter() -> Callable[..., FakeAdapter]:
    return FakeAdapter


NORTHWIND_REF = SUPPLIERS[0].supplier_reference
