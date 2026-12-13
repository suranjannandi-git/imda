"""App factory: middleware, error handlers, and every router mounted once under /api/v1 (health at root)."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import inspect

from app.config import Settings, get_settings
from app.middleware.correlation import CorrelationMiddleware
from app.middleware.error_handlers import register_error_handlers
from app.middleware.request_logging import RequestLoggingMiddleware, configure_logging, logger
from app.middleware.security_headers import SecurityHeadersMiddleware
from app.observability import setup_tracing
from app.routers import (
    audit_events,
    auth,
    case_participants,
    cases,
    control_room,
    evidence,
    exceptions,
    health,
    information_items,
    integration_work,
    itsm_links,
    kyc_checks,
    notifications,
    reference_data,
    registration,
    reports,
    review_tasks,
    supplier_status,
)
from app.routers.case_participants import users_router
from app.services.work_runner import sweep_loop

API_PREFIX = "/api/v1"


def _maybe_seed(settings: Settings) -> None:
    """Seed only when allowed and the schema (built by `alembic upgrade head`) exists."""
    if not settings.seed_on_start or settings.is_deployed:
        return
    from app.database import SessionLocal, engine
    from app.seed import seed_database

    if not inspect(engine).has_table("user_accounts"):
        logger.warning("seed_skipped_schema_missing", hint="run `alembic upgrade head`")
        return
    with SessionLocal() as db:
        seed_database(db)
        db.commit()


def create_app(settings: Settings | None = None) -> FastAPI:
    cfg = settings or get_settings()
    configure_logging(cfg.log_level)

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        _maybe_seed(cfg)
        sweep = asyncio.create_task(sweep_loop()) if cfg.environment.lower() != "test" else None
        try:
            yield
        finally:
            if sweep is not None:
                sweep.cancel()

    app = FastAPI(
        title="SaaS Vendor Onboarding Portal API",
        version="0.1.0",
        lifespan=lifespan,
        docs_url="/docs" if cfg.docs_enabled else None,
        redoc_url=None,
        openapi_url="/openapi.json" if cfg.docs_enabled else None,
    )

    # Added last = outermost: CORS -> security headers -> correlation -> request logging -> app.
    app.add_middleware(RequestLoggingMiddleware)
    app.add_middleware(CorrelationMiddleware)
    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origins_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "Idempotency-Key", "X-Correlation-ID"],
        expose_headers=["X-Correlation-ID"],
    )
    register_error_handlers(app)
    setup_tracing(app, cfg)

    for router in (
        auth.router, users_router, case_participants.router, cases.router, registration.router,
        information_items.router, evidence.router, reference_data.router, kyc_checks.router, audit_events.router,
        reports.router, supplier_status.router, review_tasks.router, integration_work.router, exceptions.router, itsm_links.router,
        notifications.router, control_room.router,
    ):
        app.include_router(router, prefix=API_PREFIX)
    app.include_router(health.router)
    return app


app = create_app()
