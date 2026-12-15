"""Policy and reference data access (read only)."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import PolicyReference, SupplierMessageTemplate


class PolicyRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get(self, policy_key: str) -> PolicyReference | None:
        return self.db.get(PolicyReference, policy_key)

    def list_all(self) -> list[PolicyReference]:
        return list(self.db.scalars(select(PolicyReference).order_by(PolicyReference.policy_key)))

    def list_page(self, domain: str | None, limit: int, offset: int) -> tuple[list[PolicyReference], int]:
        stmt = select(PolicyReference)
        if domain:
            stmt = stmt.where(PolicyReference.policy_domain == domain)
        total = int(self.db.scalar(select(func.count()).select_from(stmt.subquery())) or 0)
        rows = self.db.scalars(stmt.order_by(PolicyReference.policy_key).limit(limit).offset(offset))
        return list(rows), total

    def templates(self) -> list[SupplierMessageTemplate]:
        return list(self.db.scalars(select(SupplierMessageTemplate).order_by(SupplierMessageTemplate.template_key)))

    def get_template(self, key: str) -> SupplierMessageTemplate | None:
        return self.db.get(SupplierMessageTemplate, key)
