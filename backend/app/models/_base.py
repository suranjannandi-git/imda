"""Shared column helpers and closed vocabularies for the ORM models (portable across SQLite/PostgreSQL)."""

from __future__ import annotations

import datetime as dt
import uuid
from typing import Any

from sqlalchemy import ForeignKey, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import UtcDateTime, utcnow

BASE_ROLES = (
    "supplier_user", "procurement_coordinator", "finance_tax_reviewer", "compliance_risk_reviewer",
    "operations_user", "system_owner", "audit_reviewer", "administrator",
)
PARTICIPANT_ROLES = BASE_ROLES[:-1]
HOLD_REASONS = (
    "duplicate_block", "identity_conflict", "tax_conflict", "bank_discrepancy", "missing_evidence",
    "unconfirmed_proposals", "kyc_pending", "kyc_resubmit", "source_unavailable", "source_conflict",
    "integration_uncertainty", "finance_tax_open", "compliance_risk_open",
)
CLASSIFICATIONS = ("Restricted", "Confidential", "Internal", "Supplier-visible permitted")
FAILURE_CLASSES = ("validation", "authorization", "policy_gate", "dependency", "conflict", "internal")
BOUNDARY_TYPES = ("supplier_lifecycle", "mdg_vendor_master", "itsm", "official_sources", "notification_provider")


def in_list(column: str, values: tuple[str, ...]) -> str:
    """SQL text `column IN ('a', 'b')` for a CheckConstraint."""
    quoted = ", ".join(f"'{v}'" for v in values)
    return f"{column} IN ({quoted})"


def uuid_pk() -> Mapped[uuid.UUID]:
    return mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)


def fk(target: str, *, nullable: bool = False) -> Mapped[Any]:
    """Indexed UUID foreign key column."""
    return mapped_column(Uuid(as_uuid=True), ForeignKey(target), nullable=nullable, index=True)


def created_at_col() -> Mapped[dt.datetime]:
    return mapped_column(UtcDateTime(), nullable=False, default=utcnow, server_default=func.now())


def updated_at_col() -> Mapped[dt.datetime]:
    return mapped_column(UtcDateTime(), nullable=False, default=utcnow, onupdate=utcnow, server_default=func.now())


def ts_col(*, nullable: bool = True, now: bool = False, index: bool = False) -> Mapped[Any]:
    """UTC timestamp column. `now=True` -> NOT NULL with a current-time default."""
    if now:
        return mapped_column(UtcDateTime(), nullable=False, default=utcnow, server_default=func.now(), index=index)
    return mapped_column(UtcDateTime(), nullable=nullable, index=index)
