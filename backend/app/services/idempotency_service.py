"""IdempotencyService: nine scopes, SHA256 key hash and request fingerprint (LLD 7.2)."""

from __future__ import annotations

import datetime as dt
import json
import uuid
from dataclasses import dataclass
from typing import Any

from sqlalchemy.orm import Session

from app.clock import utcnow
from app.exceptions import IdempotencyConflictError, ValidationFailedError
from app.models import IdempotencyRecord
from app.repositories.work_repository import IdempotencyRepository
from app.security import sha256_hex

SCOPES = (
    "case_create", "registration_submit", "registration_resubmit", "information_confirm", "validation_request",
    "kyc_check_request", "notification_dispatch", "itsm_sync", "review_task_disposition",
)
DEFAULT_RETENTION = dt.timedelta(hours=24)  # idempotency.retention is an open decision: conservative local default
MIN_KEY, MAX_KEY = 8, 128


@dataclass(frozen=True)
class IdempotencyResult:
    replay: bool
    record: IdempotencyRecord

    @property
    def result_reference(self) -> str | None:
        return self.record.result_reference


def fingerprint(payload: Any) -> str:
    """Stable SHA256 of the request body (and any path identifiers the caller adds)."""
    return sha256_hex(json.dumps(payload, sort_keys=True, default=str, separators=(",", ":")))


def key_hash(key: str) -> str:
    return sha256_hex(key)


class IdempotencyService:
    def __init__(self, db: Session) -> None:
        self.repo = IdempotencyRepository(db)

    def begin(self, scope: str, key: str | None, payload: Any, user_id: uuid.UUID | None, case_id: uuid.UUID | None) -> IdempotencyResult:
        """New request -> record In Progress (replay False). Same key and body -> stored record (replay True)."""
        if scope not in SCOPES:
            raise ValueError(f"unknown idempotency scope {scope}")
        if key is None or not (MIN_KEY <= len(key.strip()) <= MAX_KEY):
            raise ValidationFailedError(f"Idempotency-Key header is required ({MIN_KEY} to {MAX_KEY} characters)")
        hashed, fp, now = key_hash(key.strip()), fingerprint(payload), utcnow()
        existing = self.repo.get(scope, hashed)
        if existing is not None and existing.expires_at > now:
            if existing.request_fingerprint != fp:
                raise IdempotencyConflictError()
            return IdempotencyResult(replay=True, record=existing)
        if existing is not None:  # expired: reuse the row for the new request
            existing.request_fingerprint = fp
            existing.completion_status = "In Progress"
            existing.result_reference = None
            existing.response_status_code = None
            existing.requested_by_user_id = user_id
            existing.case_id = case_id
            existing.expires_at = now + DEFAULT_RETENTION
            self.repo.db.flush()
            return IdempotencyResult(replay=False, record=existing)
        record = self.repo.add(IdempotencyRecord(
            operation_scope=scope, idempotency_key_hash=hashed, request_fingerprint=fp, requested_by_user_id=user_id,
            case_id=case_id, expires_at=now + DEFAULT_RETENTION,
        ))
        return IdempotencyResult(replay=False, record=record)

    def complete(self, record: IdempotencyRecord, status_code: int, result_reference: str, integration_work_id: uuid.UUID | None = None) -> None:
        record.completion_status = "Completed"
        record.response_status_code = status_code
        record.result_reference = result_reference
        record.integration_work_id = integration_work_id
        self.repo.db.flush()
