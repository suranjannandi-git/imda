"""Group 1 - access: supplier organisations, user accounts, sessions, login attempts."""

from __future__ import annotations

import datetime as dt
import uuid

from sqlalchemy import CHAR, Boolean, CheckConstraint, Index, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from app.models._base import (
    BASE_ROLES,
    created_at_col,
    fk,
    in_list,
    ts_col,
    updated_at_col,
    uuid_pk,
)


class SupplierOrganization(Base):
    __tablename__ = "supplier_organizations"
    __table_args__ = (UniqueConstraint("supplier_reference", name="uq_supplier_organizations_reference"),)

    supplier_org_id: Mapped[uuid.UUID] = uuid_pk()
    supplier_reference: Mapped[str] = mapped_column(String(40), nullable=False)
    legal_entity_name: Mapped[str] = mapped_column(String(300), nullable=False)
    tax_identifier: Mapped[str | None] = mapped_column(String(60), index=True)
    country_code: Mapped[str | None] = mapped_column(CHAR(2))
    created_at: Mapped[dt.datetime] = created_at_col()
    updated_at: Mapped[dt.datetime] = updated_at_col()


class UserAccount(Base):
    __tablename__ = "user_accounts"
    __table_args__ = (
        UniqueConstraint("login_name", name="uq_user_accounts_login_name"),
        CheckConstraint("user_type IN ('supplier', 'staff')", name="user_type"),
        CheckConstraint(in_list("base_role", BASE_ROLES), name="base_role"),
        CheckConstraint("access_status IN ('Active', 'Disabled')", name="access_status"),
        CheckConstraint(
            "(user_type = 'supplier' AND base_role = 'supplier_user' AND supplier_org_id IS NOT NULL)"
            " OR (user_type = 'staff' AND base_role <> 'supplier_user' AND supplier_org_id IS NULL)",
            name="supplier_link",
        ),
    )

    user_id: Mapped[uuid.UUID] = uuid_pk()
    login_name: Mapped[str] = mapped_column(String(254), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(100), nullable=False)
    display_name: Mapped[str] = mapped_column(String(200), nullable=False)
    user_type: Mapped[str] = mapped_column(String(20), nullable=False)
    base_role: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    supplier_org_id: Mapped[uuid.UUID | None] = fk("supplier_organizations.supplier_org_id", nullable=True)
    access_status: Mapped[str] = mapped_column(String(20), nullable=False, default="Active", server_default="Active")
    password_changed_at: Mapped[dt.datetime | None] = ts_col()
    last_login_at: Mapped[dt.datetime | None] = ts_col()
    created_at: Mapped[dt.datetime] = created_at_col()
    updated_at: Mapped[dt.datetime] = updated_at_col()


class SessionRecord(Base):
    __tablename__ = "session_records"
    __table_args__ = (
        UniqueConstraint("token_hash", name="uq_session_records_token_hash"),
        CheckConstraint(
            "revoked_reason IS NULL OR revoked_reason IN ('logout', 'administrator_revocation', "
            "'owner_revocation', 'inactivity', 'expiry', 'access_removed')",
            name="revoked_reason",
        ),
        CheckConstraint("(revoked_at IS NULL) = (revoked_reason IS NULL)", name="revocation_pair"),
    )

    session_id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = fk("user_accounts.user_id")
    token_hash: Mapped[str] = mapped_column(CHAR(64), nullable=False)
    issued_at: Mapped[dt.datetime] = ts_col(now=True)
    expires_at: Mapped[dt.datetime] = ts_col(nullable=False, index=True)
    last_activity_at: Mapped[dt.datetime] = ts_col(now=True, index=True)
    revoked_at: Mapped[dt.datetime | None] = ts_col()
    revoked_reason: Mapped[str | None] = mapped_column(String(40))
    revoked_by_user_id: Mapped[uuid.UUID | None] = fk("user_accounts.user_id", nullable=True)
    source_ip_hash: Mapped[str | None] = mapped_column(CHAR(64))
    correlation_id: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[dt.datetime] = created_at_col()
    updated_at: Mapped[dt.datetime] = updated_at_col()


class LoginAttempt(Base):
    __tablename__ = "login_attempts"
    __table_args__ = (
        Index("ix_login_attempts_window", "login_name_normalized", "source_ip_hash", "occurred_at"),
    )

    attempt_id: Mapped[uuid.UUID] = uuid_pk()
    login_name_normalized: Mapped[str] = mapped_column(String(254), nullable=False)
    user_id: Mapped[uuid.UUID | None] = fk("user_accounts.user_id", nullable=True)
    source_ip_hash: Mapped[str] = mapped_column(CHAR(64), nullable=False)
    succeeded: Mapped[bool] = mapped_column(Boolean, nullable=False)
    correlation_id: Mapped[str | None] = mapped_column(String(64))
    occurred_at: Mapped[dt.datetime] = ts_col(now=True, index=True)
