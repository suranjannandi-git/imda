"""Case aggregate data access: organisations, cases, correlation, gates, participants."""

from __future__ import annotations

import datetime as dt
import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models import (
    CaseCorrelation,
    CaseParticipant,
    LifecycleGate,
    OnboardingCase,
    SupplierOrganization,
)


class CaseRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    # organisations
    def find_org(self, org_id: uuid.UUID) -> SupplierOrganization | None:
        return self.db.get(SupplierOrganization, org_id)

    def find_org_by_tax(self, tax_identifier: str, country_code: str) -> SupplierOrganization | None:
        return self.db.scalar(
            select(SupplierOrganization).where(
                SupplierOrganization.tax_identifier == tax_identifier,
                SupplierOrganization.country_code == country_code,
            )
        )

    def add(self, row: object) -> None:
        self.db.add(row)
        self.db.flush()

    def count_orgs(self) -> int:
        return int(self.db.scalar(select(func.count()).select_from(SupplierOrganization)) or 0)

    def count_cases(self) -> int:
        return int(self.db.scalar(select(func.count()).select_from(OnboardingCase)) or 0)

    def reference_exists(self, reference: str) -> bool:
        return self.db.scalar(select(OnboardingCase.case_id).where(OnboardingCase.case_reference == reference)) is not None

    # cases
    def get_case(self, case_id: uuid.UUID) -> OnboardingCase | None:
        return self.db.get(OnboardingCase, case_id)

    def get_case_for_update(self, case_id: uuid.UUID) -> OnboardingCase | None:
        return self.db.scalar(select(OnboardingCase).where(OnboardingCase.case_id == case_id).with_for_update())

    def list_cases(
        self, *, supplier_org_id: uuid.UUID | None, participant_user_id: uuid.UUID | None, now: dt.datetime,
        case_status: str | None, filter_org: uuid.UUID | None, case_reference: str | None,
        supplier_lifecycle_reference: str | None, itsm_ticket_reference: str | None,
        master_data_reference: str | None, limit: int, offset: int,
    ) -> tuple[list[OnboardingCase], int]:
        stmt = select(OnboardingCase)
        if supplier_org_id is not None:
            stmt = stmt.where(OnboardingCase.supplier_org_id == supplier_org_id)
        if participant_user_id is not None:
            active = select(CaseParticipant.case_id).where(
                CaseParticipant.user_id == participant_user_id,
                CaseParticipant.participation_status == "Active",
                CaseParticipant.starts_at <= now,
                or_(CaseParticipant.ends_at.is_(None), CaseParticipant.ends_at > now),
            )
            stmt = stmt.where(OnboardingCase.case_id.in_(active))
        if case_status:
            stmt = stmt.where(OnboardingCase.case_status == case_status)
        if filter_org:
            stmt = stmt.where(OnboardingCase.supplier_org_id == filter_org)
        if case_reference:
            stmt = stmt.where(OnboardingCase.case_reference == case_reference)
        corr_filters = {
            CaseCorrelation.supplier_lifecycle_reference: supplier_lifecycle_reference,
            CaseCorrelation.itsm_ticket_reference: itsm_ticket_reference,
            CaseCorrelation.master_data_reference: master_data_reference,
        }
        for column, value in corr_filters.items():
            if value:
                stmt = stmt.where(OnboardingCase.case_id.in_(select(CaseCorrelation.case_id).where(column == value)))
        total = int(self.db.scalar(select(func.count()).select_from(stmt.subquery())) or 0)
        rows = self.db.scalars(stmt.order_by(OnboardingCase.created_at.desc(), OnboardingCase.case_reference).limit(limit).offset(offset))
        return list(rows), total

    # correlation and gate
    def get_correlation(self, case_id: uuid.UUID) -> CaseCorrelation | None:
        return self.db.scalar(select(CaseCorrelation).where(CaseCorrelation.case_id == case_id))

    def get_gate(self, case_id: uuid.UUID) -> LifecycleGate | None:
        return self.db.scalar(select(LifecycleGate).where(LifecycleGate.case_id == case_id, LifecycleGate.gate_type == "registration"))

    def gate_statuses(self, case_ids: list[uuid.UUID]) -> dict[uuid.UUID, str]:
        if not case_ids:
            return {}
        rows = self.db.execute(select(LifecycleGate.case_id, LifecycleGate.gate_status).where(LifecycleGate.case_id.in_(case_ids)))
        return {cid: status for cid, status in rows}

    # participants
    def get_participant(self, case_id: uuid.UUID, participant_id: uuid.UUID) -> CaseParticipant | None:
        row = self.db.get(CaseParticipant, participant_id)
        return row if row is not None and row.case_id == case_id else None

    def find_participant(self, case_id: uuid.UUID, user_id: uuid.UUID, role: str) -> CaseParticipant | None:
        return self.db.scalar(
            select(CaseParticipant).where(
                CaseParticipant.case_id == case_id, CaseParticipant.user_id == user_id, CaseParticipant.participant_role == role
            )
        )

    def list_participants(self, case_id: uuid.UUID, status: str | None, limit: int, offset: int) -> tuple[list[CaseParticipant], int]:
        stmt = select(CaseParticipant).where(CaseParticipant.case_id == case_id)
        if status:
            stmt = stmt.where(CaseParticipant.participation_status == status)
        total = int(self.db.scalar(select(func.count()).select_from(stmt.subquery())) or 0)
        rows = self.db.scalars(stmt.order_by(CaseParticipant.assigned_at, CaseParticipant.participant_id).limit(limit).offset(offset))
        return list(rows), total

    def active_participant_user(self, case_id: uuid.UUID, role: str, now: dt.datetime) -> uuid.UUID | None:
        return self.db.scalar(
            select(CaseParticipant.user_id).where(
                CaseParticipant.case_id == case_id,
                CaseParticipant.participant_role == role,
                CaseParticipant.participation_status == "Active",
                CaseParticipant.starts_at <= now,
                or_(CaseParticipant.ends_at.is_(None), CaseParticipant.ends_at > now),
            ).order_by(CaseParticipant.assigned_at).limit(1)
        )
