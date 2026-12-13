# AGENTS.md: Vendor Onboarding Portal

Sources: codebase, HLD. The HLD lives outside this repository, so no path to it is given. Commands below are copied from the files named next to them; they are declared, not run by the author of this file.

## What this is

A single web application for supplier and staff vendor onboarding. The MVP covers supplier registration with validation hold and resubmission, KYC outcome routing with accountable fallback, routed tasks and exceptions with ITSM and notification coordination, and an audit trail with a control room. It ends at the Registration gate. Gates are independent: agents and integrations never decide a gate (`README.md`, HLD).

## Repository layout

| Path | Owns |
|---|---|
| `backend/` | FastAPI modular monolith: `app/{models,schemas,repositories,services,routers,middleware,adapters,seed_data}`, `alembic/versions/0001..0007`, `tests/`, `Dockerfile`, `docker-entrypoint.sh`, `dev.env`, `.env.example` |
| `frontend/` | React + TypeScript + Vite SPA: `src/{lib,components/{auth,layout,ui,staff,supplier},pages,types,__tests__,test}`, `nginx/default.conf.template`, `Dockerfile`, `playwright.config.ts` |
| `tests/e2e/` | Playwright specs (journeys and wireframe specs); run through `frontend/playwright.config.ts` |
| `infra/` | Kustomize `base/` plus `overlays/staging` and `overlays/production` (`infra/README.md`) |
| `.github/workflows/ci.yml` | CI: a backend job and a frontend job |
| `start.sh`, `stop.sh`, `start.bat`, `stop.bat` | Local launcher and stopper, no Docker |
| `docker-compose.yml`, `docker-compose.postgres.yml` | Container run; the second file adds PostgreSQL 16.4 |
| `shared_config.json` | API prefix `/api/v1` and health paths `/health`, `/health/ready` |
| `.verification/` | JUnit results from the last runs: `pytest.xml`, `vitest.xml`, `playwright.xml` |

## Stack

- Backend (`backend/pyproject.toml`): Python >=3.11, FastAPI, SQLAlchemy >=2.0 (sync), Alembic, pydantic-settings, bcrypt, structlog, httpx, OpenTelemetry. Optional extras: `.[dev]` (pytest, pytest-cov, ruff, mypy) and `.[postgres]` (psycopg). SQLite locally, PostgreSQL 16.4 in compose and CI.
- Frontend (`frontend/package.json`): Node >=20.19, React ^18.3.1, react-router-dom ^7.18.7, Vite ^7, TypeScript ~5.6.3, Tailwind ^3.4, vitest ^3, Playwright ^1.49, ESLint 9.

## Run it

Start from a fresh checkout (`start.sh`; needs Python 3.11+, Node >=20.19, npm):

```bash
./start.sh     # creates backend/.venv, copies backend/dev.env to backend/.env if missing, pip install ., alembic upgrade head, python -m app.seed, npm ci, starts uvicorn and Vite
./stop.sh      # stops the PIDs recorded in .pids
```

- `start.sh` picks free ports itself: backend from 9000, frontend from 5173. The chosen ports are in `.ports` (line 1 backend, line 2 frontend). Logs go to `.logs/backend.log` and `.logs/frontend.log`.
- It rewrites `CORS_ORIGINS` in `backend/.env` for the chosen frontend port.
- App: `http://localhost:<frontend port>`. API: `/api/v1` (the Vite dev server proxies `/api` to the backend, so the browser stays on one origin). API docs: `http://localhost:<backend port>/docs`. Health: `/health` and `/health/ready` (no prefix).
- `start.sh` prints the seeded logins and password at the end.

Manual backend run (`backend/README.md`):

```bash
cd backend
python -m venv .venv && . .venv/bin/activate
pip install ".[dev]"
[ -f .env ] || cp dev.env .env
alembic upgrade head
python -m app.seed
uvicorn app.main:app --port 9000
```

Docker (`README.md`, compose files):

```bash
docker compose up --build
docker compose -f docker-compose.yml -f docker-compose.postgres.yml up --build
```

Compose publishes the app on port 80 (nginx forwards `/api/` to the backend) and the backend on 8000. The backend entrypoint runs `alembic upgrade head`; seeding happens at app start through `SEED_ON_START`. Compose runs in `development` mode; do not expose it publicly.

## Test, lint, build

| Task | Command | Defined in |
|---|---|---|
| Backend tests | `cd backend && pytest` (CI: `pytest --cov=app --cov-report=term --junitxml=pytest-report.xml`) | `backend/pyproject.toml`, `.github/workflows/ci.yml` |
| One backend test file | `cd backend && pytest tests/test_layering.py` | pytest usage; files are in `backend/tests/` |
| Backend lint and types | `cd backend && ruff check app tests && mypy app` | `.github/workflows/ci.yml` |
| Frontend unit tests | `cd frontend && npx vitest --run` | `.github/workflows/ci.yml` |
| One frontend test | `cd frontend && npx vitest --run src/__tests__/LoginPage.test.tsx` | `frontend/README.md` pattern |
| Frontend lint, types, build | `npm run lint`, `npx tsc --noEmit`, `npm run build` (in `frontend/`) | `frontend/package.json`, CI |
| End-to-end | `cd frontend && npx playwright install chromium && npx playwright test` | `frontend/README.md`, `frontend/playwright.config.ts` |

- The Playwright config reads specs from `../tests/e2e`, runs with one worker, and writes JUnit XML to `.verification/playwright.xml`. It starts its own backend (default port 9100, fresh `e2e.db` built by `alembic upgrade head` then `python -m app.seed`) and Vite (default port 5200), so nothing needs to be running first. Optional variables: `E2E_BACKEND_PORT`, `E2E_FRONTEND_PORT`, `E2E_PYTHON`, `E2E_DATABASE_URL`, `E2E_TEST_TIMEOUT`, `E2E_ACTION_TIMEOUT`, `E2E_NAVIGATION_TIMEOUT`. It uses `backend/.venv/bin/python` when that file exists.
- `tests/e2e` imports from `tests/e2e/_pipeline_guard.ts`; intended API refusals in specs are declared with `apiGuard.allow`. `tests/node_modules` is a gitignored link to `frontend/node_modules`.
- Backend tests use their own SQLite file in a temp directory, built with `create_all` in `backend/tests/conftest.py`; they never touch `app.db`. `conftest.py` sets `ENVIRONMENT=test` and `SEED_ON_START=false`, and fixtures seed explicitly. Extend `conftest.py`; do not add a second database setup.
- Backend test files are named `test_<domain>_{service,integration,acceptance}.py`; shared helpers are `b1_helpers.py`, `b2_helpers.py`, `b3_helpers.py`.

## Rules not to break

1. **Keep imports one-way between layers** (`code`, matches LLD 14.0 per the test docstring). `models` import no higher layer; `repositories` import no services, routers or schemas; HTTP client libraries (`httpx`, `requests`, `urllib3`, `aiohttp`) are imported only in `app/adapters/`. Reason: the layering keeps domain code testable and outside calls in one place. Check: `cd backend && pytest tests/test_layering.py`.
2. **Change the schema only through Alembic migrations** in `backend/alembic/versions/` (`code`). Reason: `alembic upgrade head` is the only way the schema is built outside tests, and `tests/test_pipeline_migration_parity.py` compares migrations with the models. Add the next numbered file after `0007_seed_reference_data.py`. Check: `cd backend && pytest tests/test_pipeline_migration_parity.py`.
3. **Read environment variables only through `backend/app/config.py`** (`code`). Reason: it enforces fail-closed startup. In `production` and `staging`, `DATABASE_URL` (PostgreSQL), the session lifetimes and every adapter `*_BASE_URL` must be set explicitly, `ADAPTER_MODE=http` is required, SQLite and local doubles are refused, and no demo seed runs.
4. **Mount every router once, under `/api/v1`, in `backend/app/main.py`; health stays at the root** (`code`). Reason: the frontend, nginx, Ingress and `shared_config.json` all assume `/api/v1` and `/health`.
5. **Build the API URL only in `frontend/src/lib/api-client.ts`** (`code`): `import.meta.env.VITE_API_URL ?? '/api/v1'`. Leave `VITE_API_URL` unset. Reason: the browser calls the same origin and the Vite proxy or nginx forwards `/api` unchanged. All pages go through this client.
6. **Gates are independent; agents and integrations never decide a gate** (`HLD`, `README.md`). Reason: only accountable people clear a gate. KYC records only Approve, Resubmit or Pending, and Pending, unavailable or conflicting evidence creates a fallback action instead of inferring success. Unconfirmed pre-fill data cannot satisfy a required field. Gate logic lives in `app/services/gate_guard_service.py` and `app/services/agents/`.
7. **Audit events are append-only and a supplier never sees another supplier's case** (`HLD`, security report). Reason: the audit trail must stay reconstructable and cases are isolated (404 across suppliers, 403 for a role that is refused). Checks: `backend/tests/test_audit_acceptance.py`, `backend/tests/test_access_acceptance.py`.
8. **Never commit secrets or real credentials** (`code`). `backend/dev.env` holds development-only values. Staging and production secrets come from the `portal-secrets` Secret (`infra/README.md`).
9. **Deferred scope: do not implement** (`HLD`). Out of scope for this release: backlog features PB-004, PB-005, PB-006, PB-007, PB-008, PB-009, PB-010, PB-011, PB-012 (discovery, qualification, relationship conflict and due diligence, qualification outcome, commercial approval, technical provisioning, work authorization, vendor-code readiness, vendor-code creation) and every lifecycle gate after Registration. PB-015 to PB-018 (accessibility, portability, security/observability, test and CI) are not separate features in this release but their obligations still bind the in-scope features. In scope: PB-001, PB-002, PB-003, PB-013, PB-014.

## Backend details

- Entry: `backend/app/main.py` (`create_app`). Middleware order, outermost first: CORS, security headers, correlation, request logging. Allowed CORS methods: GET, POST, PATCH, OPTIONS. Allowed headers include `Idempotency-Key` and `X-Correlation-ID`.
- Routers in `backend/app/routers/`: auth, users, case participants, cases, registration, information items, evidence, reference data, KYC checks, audit events, reports (`/reports/measures`), supplier status, review tasks, integration work, exceptions, ITSM links, notifications, control room.
- Background work: `sweep_loop` in `app/services/work_runner.py` runs from the app lifespan except when `ENVIRONMENT` is `test`.
- Add an endpoint: model or migration if a table changes, then `schemas/`, `repositories/`, `services/`, a router in `routers/`, and register the router in `main.py`. Add tests as `tests/test_<domain>_{service,integration,acceptance}.py`.
- External systems sit behind `app/adapters/` (`base.py`, `boundaries.py`). `ADAPTER_MODE=local_double` is the development default; `http` needs every `*_BASE_URL`.
- Seed: `python -m app.seed` (`backend/app/seed.py`, data in `app/seed_data/`) loads reference data and demo personas. It is documented as idempotent (`backend/README.md`). Seeding at app start requires `SEED_ON_START=true` and a non-deployed environment, and it is skipped with a warning when the `user_accounts` table does not exist.
- Reset: stop the app, delete `backend/app.db` (the default SQLite file), then run `alembic upgrade head` and `python -m app.seed`. For Docker, remove the `app-data` volume (or `pg-data` with the PostgreSQL override).

## Demo users (development, test only)

Logins are defined in `backend/app/seed_data/personas.py`; the password is `SEED_DEFAULT_PASSWORD` in `backend/dev.env`. The login-page hints in `frontend/src/lib/demo-logins.ts` mirror both.

| login_name | role |
|---|---|
| anita.rao | supplier_user (Northwind Precision Components Pvt Ltd) |
| ravi.kulkarni | supplier_user (Lakshmi Packaging Works) |
| meera.iyer | procurement_coordinator |
| farah.khan | finance_tax_reviewer |
| kiran.shah | compliance_risk_reviewer |
| rahul.menon | operations_user |
| sana.owner | system_owner |
| arjun.audit | audit_reviewer |
| admin | administrator |

## Frontend details

- Routes (`frontend/src/App.tsx`; all except `/login` are wrapped in `RequireAuth`): `/`, `/supplier/cases/new`, `/supplier/cases/:caseId/registration`, `/supplier/cases/:caseId/status`, `/staff/cases/:caseId`, `/staff/control-room`; any other path redirects to `/`.
- Pages are in `src/pages/`; supplier components in `src/components/supplier/`, staff components in `src/components/staff/` (API calls in `staff-api.ts`), shared UI in `src/components/ui/` (`Badge`, `Banner`, `DataTable`), shell in `src/components/layout/Layout.tsx`.
- Session handling is in `src/lib/auth-context.tsx`. `logout()` clears the local session first, then revokes with the captured token.
- The staff case view skips the audit-events and correlation calls for roles the backend refuses (see `staff-api.ts`, `EmployeeCaseViewPage.tsx`).
- Styling: Tailwind with colour tokens taken from the wireframe `:root` (`tailwind.config.js`, `src/index.css`).
- Add a page: component in `src/pages/`, route in `src/App.tsx`, API calls via `src/lib/api-client.ts`, types in `src/types/`, test in `src/__tests__/`.

## Configuration

Variable names (values are in the files, not here); defaults and meaning are in `backend/.env.example`, `.env.example` and `frontend/.env.example`:

- Backend (`backend/app/config.py`): `ENVIRONMENT`, `DATABASE_URL`, `CORS_ORIGINS`, `SESSION_ABSOLUTE_LIFETIME_SECONDS`, `SESSION_INACTIVITY_TIMEOUT_SECONDS`, `BCRYPT_ROUNDS` (must be >= 12), `LOGIN_MAX_FAILURES`, `LOGIN_WINDOW_SECONDS`, `SEED_ON_START`, `SEED_DEFAULT_PASSWORD`, `ADAPTER_MODE`, `ADAPTER_TIMEOUT_SECONDS`, `WORKER_THREADS`, `RETRY_SWEEP_INTERVAL_SECONDS`, `OTEL_EXPORTER_OTLP_ENDPOINT`, `LOG_LEVEL`, and per adapter `*_BASE_URL` and `*_CREDENTIAL_REF` for `SUPPLIER_LIFECYCLE`, `MDG`, `ITSM`, `OFFICIAL_SOURCES`, `NOTIFICATION`.
- Root `.env.example`: `POSTGRES_PASSWORD` (used only by `docker-compose.postgres.yml`).
- Frontend: `VITE_API_URL` (leave unset), `BACKEND_PORT` (dev proxy target, default 9000).
- API docs (`/docs`) are enabled only when `ENVIRONMENT` is `development`, `local` or `test`.

## Logs

Backend logging is structlog, configured in `backend/app/middleware/request_logging.py`; raise detail with `LOG_LEVEL`. With `start.sh`, logs are in `.logs/`. Requests carry an `X-Correlation-ID` header.

## Infrastructure and CI

- `infra/`: Kustomize base (backend and frontend Deployments, `alembic upgrade head` migration Job, Ingress, ConfigMap, NetworkPolicies) and staging and production overlays. Preview with `kubectl kustomize infra/overlays/staging`; apply with `kubectl apply -k infra/overlays/production`, running the migration Job first on each release. The migration Job name is fixed, so delete the previous Job before re-applying. Secrets are read from `portal-secrets` by `secretKeyRef`. Open decisions are listed in `infra/README.md`.
- `.github/workflows/ci.yml` runs on push to `main` and on pull requests. Backend job: PostgreSQL 16.4 service, Python 3.12, `pip install ".[dev,postgres]"`, `alembic upgrade head`, `ruff check app tests`, `mypy app`, pytest with coverage and JUnit. Frontend job: Node 22, `npm ci`, `npm run lint`, `npx tsc --noEmit`, `npx vitest --run`, `npm run build`.

## State of the repo

- Last recorded results (`.verification/`): backend 317 passed, 0 failed, 0 skipped; vitest 72 passed across 15 files; Playwright 11 passed, 0 failed, 0 skipped. Backend tests ran on SQLite, not PostgreSQL. Backend line coverage was 94%; the weakest modules were `exception_service`, `work_runner`, `integration_work_service`, `gate_guard_service`, `idempotency_service` and `information_service` (77% to 84%).
- Known issue: `npm audit` reports 3 findings (2 critical, 1 moderate) in dev tooling (`tinypool`, `@vitest/mocker`, `vitest`). They affect the test runner only, not the production bundle. The fix is a major vitest upgrade, not yet applied.
- Reports: `.verification/pytest.xml`, `.verification/vitest.xml`, `.verification/playwright.xml`; per-pass notes in `.pass_summaries/`; handoff notes in `backend/.handoff/`; acceptance list in `backend/tests/ACCEPTANCE_CHECKLIST.md`.

## Open gaps

- `frontend/README.md` says React Router v6 and points Playwright at `e2e/smoke_login.spec.ts` under `frontend/`. The code uses react-router-dom ^7.18.7 (`frontend/package.json`) and the specs are in `tests/e2e/` (`frontend/playwright.config.ts` `testDir`). Follow the code.
- `frontend/README.md` lists `e2e/` in the frontend layout; the specs live in the top-level `tests/e2e/`.
