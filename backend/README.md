# Backend (FastAPI modular monolith)

Python 3.11+, FastAPI, sync SQLAlchemy 2.0, Alembic, bcrypt, structlog. SQLite locally, PostgreSQL elsewhere.

## Run locally (no Docker)

```bash
cd backend
python -m venv .venv && . .venv/bin/activate     # Windows Git Bash: . .venv/Scripts/activate
pip install ".[dev]"                              # add ".[postgres]" for PostgreSQL
[ -f .env ] || cp dev.env .env
alembic upgrade head                              # the only way the schema is built
python -m app.seed                                # idempotent reference data + demo personas
uvicorn app.main:app --port 9000
```

- Liveness `GET /health`, readiness `GET /health/ready`, API under `/api/v1`, docs at `/docs` (development/test only).
- Tests: `pytest` (test DB is built with `create_all` in `tests/conftest.py` only). Lint/types: `ruff check app tests && mypy app`.

## Demo credentials (local/dev/test only)

Single source: `app/seed_data/personas.py` + `SEED_DEFAULT_PASSWORD` in `dev.env`. Password for every persona: `ChangeMe!2026Demo`.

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

## Configuration

Every variable is documented in `.env.example`. In `production`/`staging`, `DATABASE_URL` (PostgreSQL), the session lifetimes and every adapter `*_BASE_URL` must be set explicitly, `ADAPTER_MODE=http` is required, and no demo seed runs.

## Layout

`app/{models,schemas,repositories,services,routers,middleware,adapters}` with one-way imports (enforced by `tests/test_layering.py`); `alembic/versions/0001..0007`; `tests/` named `test_<domain>_{service,integration,acceptance}.py`.
