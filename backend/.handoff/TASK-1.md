# TASK-1 handoff: backend scaffold, database, shared fixtures

## Scaffold facts
- Root `/repos/imda/backend`; install with `pip install ".[dev]"` (never `-e`); `postgres` extra = `psycopg[binary]>=3.2`.
- `app/config.py` `Settings` (+ `get_settings()`, `reset_settings_cache()`); `app/database.py` (`Base`, `UtcDateTime`, `engine`, `SessionLocal`, `get_db`); `app/clock.py` `utcnow`; `app/context.py` correlation id contextvar; `app/exceptions.py` domain errors; `app/security.py` bcrypt/SHA-256 helpers.
- Models: all 23 tables in `app/models/{access,policy,case,work,registration}.py`. IDs are `Uuid` (Python `uuid4`), timestamps `UtcDateTime`; `audit_events.audit_event_id` is an autoincrement integer. Helpers in `models/_base.py` (`uuid_pk`, `fk`, `ts_col`, `in_list`).
- Migrations `0001_access_and_policy` .. `0006_audit_events` (portable, batch mode), `0007_seed_reference_data` (insert-if-absent). `env.py` reads `DATABASE_URL`.
- Shared components: `AuditService.record(AuditEventIn) -> int` (caller commits); `PolicyService`; `SessionService`; `AuthService`; `AuthorizationService` (`require_role`, `require_action`, `require_case_access`, `ROLE_ACTIONS`); `HealthService`; `BaseAdapter`/`AdapterEvidence`; middleware `correlation`, `session_auth` (`get_current_user`, `require_roles(*roles)`), `error_handlers`, `request_logging` (redaction), `security_headers`; `observability.setup_tracing`.
- `CurrentUser` (in `schemas/auth_schemas.py`): `user_id, login_name, display_name, base_role, supplier_org_id, correlation_id, session_id`.
- Add new routers by `app.include_router(router, prefix=API_PREFIX)` in `app/main.py` (health stays at root). Routers declare only their resource path.

## Mounted paths
`POST /api/v1/auth/login`, `POST /api/v1/auth/logout` (204), `GET /health`, `GET /health/ready`. Docs `/docs`, `/openapi.json` only when `ENVIRONMENT` is development/local/test.

## Personas (password `ChangeMe!2026Demo`, source `app/seed_data/personas.py`)
anita.rao (supplier_user, Northwind), ravi.kulkarni (supplier_user, Lakshmi), meera.iyer (procurement_coordinator), farah.khan (finance_tax_reviewer), kiran.shah (compliance_risk_reviewer), rahul.menon (operations_user), sana.owner (system_owner), arjun.audit (audit_reviewer), admin (administrator). Org/user ids are deterministic (`stable_id`).

## Test fixtures (`tests/conftest.py`)
`client` (seeded DB copy, `get_db` overridden), `db_session`, `seeded`, `login(client, persona)` (real endpoint), `auth_headers(role_or_persona)`, `factories` (`supplier_org, user, case, gate, agent_action, integration_work, audit_event, session_record`; add more here, one per model), `fake_adapter`. Import helpers as `from conftest import login` (not `tests.conftest`).
Schema is built once per run with `create_all`; seed once per run; each test starts from a copy.

## Rules for later tasks
- Services commit nothing except Auth/Session (security events); other services write state + audit in the caller's transaction.
- Unauthorised supplier access to another org's case = 404 (`AuthorizationService.require_case_access`).
- Login limit 10 failures / 15 min per login name + IP hash, read from policy `auth.login_rate_limit`.
- Session inactivity/absolute lifetime come from Settings while the policy decisions are open.
