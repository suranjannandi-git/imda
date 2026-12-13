"""IntegrationWorkService: queue, claim, execute, complete/fail with classification, retry sweep.

No gate decision lives here: the owning service passes an `on_result` callback that decides the gate effect.
"""

from __future__ import annotations

import datetime as dt
import uuid
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeout
from typing import Any

from sqlalchemy.orm import Session

from app.adapters.base import AdapterEvidence, BaseAdapter
from app.clock import utcnow
from app.config import get_settings
from app.exceptions import InvalidTransitionError, NotFoundError
from app.models import IntegrationWork
from app.repositories.b3_repository import IntegrationWorkQueryRepository
from app.repositories.work_repository import WorkRepository
from app.schemas.audit_schemas import AuditEventIn
from app.schemas.auth_schemas import CurrentUser
from app.services.audit_service import AuditService
from app.services.authorization_service import AuthorizationService
from app.services.policy_service import PolicyService

LEASE = dt.timedelta(minutes=2)
BACKOFF = dt.timedelta(seconds=30)
BOUNDARY_OWNER = {
    "supplier_lifecycle": "Supplier Lifecycle Platform", "mdg_vendor_master": "MDG and Vendor Master Operations",
    "itsm": "ITSM Portal", "official_sources": "Official validation sources", "notification_provider": "Notification provider",
}
_POOL = ThreadPoolExecutor(max_workers=max(get_settings().worker_threads, 2), thread_name_prefix="adapter")

BuildRequest = Callable[[IntegrationWork], dict[str, Any]]
OnResult = Callable[[IntegrationWork, AdapterEvidence], None]


def classify(evidence: AdapterEvidence) -> tuple[str, str]:
    """(work_status for a non-retried result, failure_class)."""
    if evidence.failure_class == "conflict":
        return "Conflict", "conflict"
    if "timeout" in evidence.outcome_summary.lower():
        return "Timed Out", evidence.failure_class or "dependency"
    return "Failed", evidence.failure_class or "dependency"


class IntegrationWorkService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = WorkRepository(db)
        self.audit = AuditService(db)
        self.policy = PolicyService(db)
        self.query = IntegrationWorkQueryRepository(db)
        self.authz = AuthorizationService(db)

    def max_attempts(self) -> int:
        view = self.policy.get("integration.retry_parameters")
        if view is None or view.is_open or not view.value_text:
            return 1  # open decision: single attempt, no retry
        digits = "".join(ch for ch in view.value_text.split()[0] if ch.isdigit())
        return max(int(digits), 1) if digits else 1

    def queue(
        self, *, case_id: uuid.UUID, boundary_type: str, work_type: str, initiating_component: str, correlation_id: str,
        request_ref: str | None = None, is_idempotent: bool = True, agent_action_id: uuid.UUID | None = None,
    ) -> IntegrationWork:
        work = IntegrationWork(
            case_id=case_id, boundary_type=boundary_type, work_type=work_type, initiating_component=initiating_component,
            authoritative_owner=BOUNDARY_OWNER[boundary_type], request_summary_reference=request_ref,
            is_idempotent=is_idempotent, max_attempts=self.max_attempts() if is_idempotent else 1,
            correlation_id=correlation_id, agent_action_id=agent_action_id,
        )
        self.repo.add(work)
        self.audit.record(AuditEventIn(
            case_id=case_id, event_type="integration.queued", entity_type="integration_work", entity_id=str(work.integration_work_id),
            actor_type="system", outcome_class="integration_event", resulting_status="Queued", purpose=work_type, correlation_id=correlation_id,
        ))
        return work

    def get(self, work_id: uuid.UUID) -> IntegrationWork:
        work = self.repo.get(work_id)
        if work is None:
            raise NotFoundError()
        return work

    def claim(self, work_id: uuid.UUID, worker: str) -> IntegrationWork | None:
        now = utcnow()
        if not self.repo.claim(work_id, worker, now, now + LEASE):
            self.db.rollback()
            return None
        self.db.commit()
        work = self.repo.get(work_id)
        if work is not None:
            self.repo.refresh(work)
        return work

    @staticmethod
    def call_adapter(adapter: BaseAdapter, request: dict[str, Any]) -> AdapterEvidence:
        """Run the adapter in a worker thread bounded by the configured timeout (open policy: settings default)."""
        started = utcnow()
        future = _POOL.submit(adapter.call, request)
        try:
            return future.result(timeout=get_settings().adapter_timeout_seconds)
        except FutureTimeout:
            return AdapterEvidence(None, f"Timeout at {adapter.boundary_type}", started, utcnow(), "dependency")

    def execute(self, work_id: uuid.UUID, build_request: BuildRequest, adapter: BaseAdapter, on_result: OnResult) -> IntegrationWork | None:
        worker = f"worker-{uuid.uuid4().hex[:8]}"
        work = self.claim(work_id, worker)
        if work is None:
            return None
        request = build_request(work)
        request["correlation_id"] = work.correlation_id
        sent = utcnow()
        evidence = self.call_adapter(adapter, request)
        self.repo.refresh(work)
        if work.claimed_by != worker or work.work_status != "In Progress":
            self._discard_late(work, worker)
            return work
        work.request_sent_at = sent
        work.response_received_at = evidence.responded_at
        work.attempt_count += 1
        work.external_reference = evidence.external_reference
        work.outcome_summary = evidence.outcome_summary[:500]
        work.response_summary_reference = f"{work.boundary_type}:{evidence.external_reference or 'none'}"[:300]
        work.claimed_by = None
        work.claimed_until = None
        if evidence.failure_class is None:
            work.work_status = "Succeeded"
            work.failure_class = None
        else:
            status, failure = classify(evidence)
            work.failure_class = failure
            if status != "Conflict" and work.is_idempotent and work.attempt_count < work.max_attempts:
                work.work_status = "Retry Scheduled"
                work.next_attempt_at = utcnow() + BACKOFF
            elif not work.is_idempotent and status != "Conflict":
                work.work_status = "Needs Reconciliation"
            else:
                work.work_status = status
        self.audit.record(AuditEventIn(
            case_id=work.case_id, event_type=f"integration.{work.work_status.lower().replace(' ', '_')}", entity_type="integration_work",
            entity_id=str(work.integration_work_id), actor_type="retained_system" if evidence.failure_class is None else "system",
            outcome_class="integration_event", resulting_status=work.work_status, source_reference=work.response_summary_reference,
            purpose=work.work_type, correlation_id=work.correlation_id,
        ))
        if work.work_status != "Retry Scheduled":
            on_result(work, evidence)
        self.db.commit()
        return work

    def _discard_late(self, work: IntegrationWork, worker: str) -> None:
        self.audit.record(AuditEventIn(
            case_id=work.case_id, event_type="integration.late_result_discarded", severity="warning", entity_type="integration_work",
            entity_id=str(work.integration_work_id), actor_type="system", outcome_class="integration_event",
            reason_reference=f"lease lost by {worker}", correlation_id=work.correlation_id,
        ))
        self.db.commit()

    def due_ids(self) -> list[uuid.UUID]:
        return self.repo.due_ids(utcnow())

    def requeue_for_retry(self, work: IntegrationWork) -> None:
        """Manual retry is allowed only for idempotent work with attempts left."""
        if not work.is_idempotent or work.attempt_count >= work.max_attempts:
            raise ValueError("This work item has no retry available")
        work.work_status = "Retry Scheduled"
        work.next_attempt_at = utcnow()
        self.db.flush()

    # ------------------------------------------------------------------ B3 reads and manual retry
    def list_work(self, actor: CurrentUser, *, case_id: uuid.UUID | None, boundary_type: str | None, work_type: str | None,
                  work_status: str | None, limit: int, offset: int) -> tuple[list[IntegrationWork], int]:
        self.authz.require_action(actor, "integration.read")
        return self.query.list_work(case_id=case_id, boundary_type=boundary_type, work_type=work_type, work_status=work_status,
                                    limit=limit, offset=offset)

    def get_for(self, actor: CurrentUser, work_id: uuid.UUID) -> IntegrationWork:
        self.authz.require_action(actor, "integration.read")
        return self.get(work_id)

    def retry(self, actor: CurrentUser, work_id: uuid.UUID) -> tuple[IntegrationWork, bool]:
        """Returns (work, scheduled). 400 when no retry parameter allows another attempt; in-flight work is returned unchanged."""
        self.authz.require_action(actor, "integration.retry")
        work = self.get(work_id)
        if work.work_status in ("Queued", "In Progress") or work.claimed_by is not None:
            return work, False
        if work.work_status not in ("Retry Scheduled", "Failed", "Timed Out"):
            raise InvalidTransitionError(f"Work in status {work.work_status} cannot be retried")
        if not work.is_idempotent or work.attempt_count >= work.max_attempts:
            raise InvalidTransitionError("No retry is available: the retry parameters allow no further attempt")
        self.requeue_for_retry(work)
        self.audit.record(AuditEventIn(
            case_id=work.case_id, event_type="integration.retry_requested", entity_type="integration_work",
            entity_id=str(work.integration_work_id), actor_type="user", actor_user_id=actor.user_id, outcome_class="system_event",
            resulting_status="Retry Scheduled", purpose=work.work_type, correlation_id=actor.correlation_id))
        self.db.commit()
        return work, True
