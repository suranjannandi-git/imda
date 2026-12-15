"""Work runner: executes queued integration work after commit (BackgroundTasks) and from the retry sweep.

Each run opens its own session so it never shares the request's transaction.
"""

from __future__ import annotations

import asyncio
import contextlib
import uuid

from sqlalchemy.orm import Session

from app.adapters.base import BaseAdapter
from app.adapters.boundaries import (
    ItsmAdapter,
    MdgAdapter,
    NotificationAdapter,
    OfficialSourcesAdapter,
    SupplierLifecycleAdapter,
)
from app.config import get_settings
from app.middleware.request_logging import logger
from app.services.agents.kyc_agent import KycAgent
from app.services.agents.prefill_agent import PrefillAgent
from app.services.integration_work_service import IntegrationWorkService
from app.services.itsm_service import ItsmService
from app.services.notification_service import NotificationService
from app.services.registration_service import RegistrationService

ADAPTERS: dict[str, type[BaseAdapter]] = {
    "supplier_lifecycle_sync": SupplierLifecycleAdapter,
    "mdg_validation_request": MdgAdapter,
    "official_source_prefill": OfficialSourcesAdapter,
    "official_source_kyc_check": OfficialSourcesAdapter,
    "itsm_create_or_update": ItsmAdapter,
    "notification_dispatch": NotificationAdapter,
}


def run_work(db: Session, work_id: uuid.UUID) -> None:
    service = IntegrationWorkService(db)
    work = service.repo.get(work_id)
    if work is None or work.work_type not in ADAPTERS:
        return
    adapter = ADAPTERS[work.work_type]()
    if work.work_type == "official_source_prefill":
        agent = PrefillAgent(db)
        service.execute(work_id, agent.build_request, adapter, agent.apply_result)
    elif work.work_type == "official_source_kyc_check":
        kyc = KycAgent(db)
        service.execute(work_id, kyc.build_request, adapter, kyc.check)
    elif work.work_type == "itsm_create_or_update":
        itsm = ItsmService(db)
        service.execute(work_id, itsm.build_request, adapter, itsm.apply_result)
    elif work.work_type == "notification_dispatch":
        notices = NotificationService(db)
        service.execute(work_id, notices.build_request, adapter, notices.apply_result)
    else:
        registration = RegistrationService(db)
        service.execute(work_id, registration.build_request, adapter, registration.apply_result)


def run_work_ids(work_ids: list[uuid.UUID]) -> None:
    """BackgroundTasks entry point: one fresh session per work row."""
    from app.database import SessionLocal

    for work_id in work_ids:
        try:
            with SessionLocal() as db:
                run_work(db, work_id)
        except Exception as exc:  # noqa: BLE001 - background failure must not crash the worker; the sweep retries
            logger.error("work_run_failed", work_id=str(work_id), error_type=type(exc).__name__)


def sweep_once() -> int:
    from app.database import SessionLocal

    with SessionLocal() as db:
        ids = IntegrationWorkService(db).due_ids()
    run_work_ids(ids)
    return len(ids)


async def sweep_loop() -> None:
    interval = get_settings().retry_sweep_interval_seconds
    while True:
        await asyncio.sleep(interval)
        with contextlib.suppress(Exception):
            await asyncio.to_thread(sweep_once)
