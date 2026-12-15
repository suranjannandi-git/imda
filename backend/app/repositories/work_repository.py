"""Integration work, agent actions and idempotency data access."""

from __future__ import annotations

import datetime as dt
import uuid

from sqlalchemy import or_, select, update
from sqlalchemy.orm import Session

from app.models import AgentAction, IdempotencyRecord, IntegrationWork


class WorkRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def add(self, row: object) -> None:
        self.db.add(row)
        self.db.flush()

    def get(self, work_id: uuid.UUID) -> IntegrationWork | None:
        return self.db.get(IntegrationWork, work_id)

    def refresh(self, work: IntegrationWork) -> None:
        self.db.refresh(work)

    def claim(self, work_id: uuid.UUID, worker: str, now: dt.datetime, lease_until: dt.datetime) -> bool:
        """Conditional update: win only when unclaimed or the lease has passed and the row is runnable."""
        result = self.db.execute(
            update(IntegrationWork)
            .where(
                IntegrationWork.integration_work_id == work_id,
                IntegrationWork.work_status.in_(("Queued", "Retry Scheduled", "In Progress")),
                or_(IntegrationWork.claimed_until.is_(None), IntegrationWork.claimed_until <= now),
            )
            .values(claimed_by=worker, claimed_until=lease_until, work_status="In Progress")
            .execution_options(synchronize_session=False)
        )
        self.db.flush()
        return bool(getattr(result, "rowcount", 0) == 1)

    def due_ids(self, now: dt.datetime, limit: int = 50) -> list[uuid.UUID]:
        stmt = select(IntegrationWork.integration_work_id).where(
            or_(
                (IntegrationWork.work_status == "Retry Scheduled") & (IntegrationWork.next_attempt_at <= now),
                (IntegrationWork.work_status.in_(("Queued", "In Progress")))
                & (IntegrationWork.claimed_until.is_not(None)) & (IntegrationWork.claimed_until <= now),
                (IntegrationWork.work_status == "Queued") & (IntegrationWork.claimed_until.is_(None))
                & (IntegrationWork.requested_at <= now - dt.timedelta(seconds=60)),
            )
        ).order_by(IntegrationWork.requested_at).limit(limit)
        return list(self.db.scalars(stmt))

    def latest_for_case(self, case_id: uuid.UUID, work_type: str) -> IntegrationWork | None:
        return self.db.scalar(
            select(IntegrationWork).where(IntegrationWork.case_id == case_id, IntegrationWork.work_type == work_type)
            .order_by(IntegrationWork.requested_at.desc(), IntegrationWork.created_at.desc()).limit(1)
        )

    def active_prefill(self, case_id: uuid.UUID, request_ref: str) -> IntegrationWork | None:
        return self.db.scalar(
            select(IntegrationWork).where(
                IntegrationWork.case_id == case_id, IntegrationWork.work_type == "official_source_prefill",
                IntegrationWork.request_summary_reference == request_ref,
                IntegrationWork.work_status.in_(("Queued", "In Progress", "Retry Scheduled")),
            ).limit(1)
        )

    def for_submission(self, case_id: uuid.UUID, ref: str) -> list[IntegrationWork]:
        return list(self.db.scalars(
            select(IntegrationWork).where(IntegrationWork.case_id == case_id, IntegrationWork.request_summary_reference == ref)
            .order_by(IntegrationWork.work_type)
        ))


class AgentActionRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def add(self, row: AgentAction) -> AgentAction:
        self.db.add(row)
        self.db.flush()
        return row


class IdempotencyRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get(self, scope: str, key_hash: str) -> IdempotencyRecord | None:
        return self.db.scalar(select(IdempotencyRecord).where(
            IdempotencyRecord.operation_scope == scope, IdempotencyRecord.idempotency_key_hash == key_hash))

    def add(self, row: IdempotencyRecord) -> IdempotencyRecord:
        self.db.add(row)
        self.db.flush()
        return row
