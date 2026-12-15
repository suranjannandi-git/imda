# Vendor Onboarding Portal

Single web application for supplier and staff vendor onboarding (MVP: registration, validation hold/resubmission,
KYC outcome routing, routed tasks and exceptions, audit and control room). Gates are independent; agents and
integrations never decide a gate.

## Repository structure

| Path | Purpose |
|---|---|
| `backend/` | FastAPI modular monolith, SQLAlchemy 2.0, Alembic (`backend/README.md`) |
| `frontend/` | React + TypeScript + Vite SPA (`frontend/README.md`) |
| `infra/` | Kustomize base and staging/production overlays (`infra/README.md`) |
| `.github/workflows/ci.yml` | Backend and frontend CI jobs (parallel, both blocking) |
| `start.sh`, `stop.sh` | Local launcher and stopper (Git Bash, Linux, macOS; no Docker) |
| `docker-compose.yml`, `docker-compose.postgres.yml` | Container run; the second adds PostgreSQL 16.4 |

## Run locally (no Docker)

Prerequisites: Python 3.11+, Node >= 20.19 (`frontend/package.json` `engines.node`), npm.

```bash
./start.sh     # setup, migrate, seed, start both servers; Ctrl+C or ./stop.sh to stop
./stop.sh
```

`start.sh` stops anything recorded in `.pids`, creates `backend/.venv`, copies `backend/dev.env` to `backend/.env`
only if missing, runs `pip install .`, `alembic upgrade head` and `python -m app.seed`, runs `npm ci`, picks free ports
(backend from 9000, frontend from 5173), writes `CORS_ORIGINS` for the chosen frontend port into `backend/.env`, then
starts uvicorn and Vite. The chosen ports are in `.ports` (line 1 backend, line 2 frontend); logs are in `.logs/`.

### Runtime contract

- Frontend dev server: `http://localhost:<frontend port>` (default 5173). It proxies `/api` to the backend, so the browser
  stays on one origin. `start.sh` exports `BACKEND_PORT` for the proxy and never writes a `VITE_*` URL.
- Backend: `http://localhost:<backend port>` (default 9000). API prefix `/api/v1`; `GET /health` and `GET /health/ready`
  sit at the root (no prefix).
- Docs: `/docs` only when `ENVIRONMENT` is `development`, `local` or `test`; off in staging and production.
- Debug defaults: `ENVIRONMENT=development`, SQLite `sqlite:///./app.db`, `ADAPTER_MODE=local_double`, seed on start.
  Staging and production refuse SQLite, local doubles and missing secrets, and never seed.

### Credentials (single source)

`backend/app/seed_data/personas.py` (logins) and `SEED_DEFAULT_PASSWORD` in `backend/dev.env` (password,
`ChangeMe!2026Demo`). `start.sh` prints them from those files; the login-page hints
(`frontend/src/lib/demo-logins.ts`) mirror them. Development only. Examples: `anita.rao` (supplier),
`meera.iyer` (procurement coordinator), `admin`.

## Docker

```bash
docker compose up --build                                                        # SQLite on a named volume
docker compose -f docker-compose.yml -f docker-compose.postgres.yml up --build   # PostgreSQL 16.4
```

App at `http://localhost` (nginx forwards `/api/` to the backend on port 8000); the backend is also published on `8000`.
The backend entrypoint runs `alembic upgrade head`; reference data and demo personas are seeded by the app at start
(`SEED_ON_START`, development only). Compose runs in `development` mode for demo use; do not expose it publicly.

## Environments

| Environment | Database | Notes |
|---|---|---|
| Local (`start.sh`) | SQLite | docs on, demo seed |
| CI | PostgreSQL 16.4 service for migrations; tests use SQLite copies | ruff, mypy, pytest, lint, tsc, vitest, build |
| Compose | SQLite (base) or PostgreSQL (override) | development mode |
| Staging / production | Managed PostgreSQL via `DATABASE_URL` secret | `infra/`; open decisions in `infra/README.md` |

## Configuration

Every variable is listed with required/default/source in `.env.example` (root), `backend/.env.example` and `frontend/.env.example`.

## Tests

```bash
cd backend && .venv/bin/python -m pytest        # also: ruff check app tests && mypy app
cd frontend && npx vitest --run && npx playwright test
```
