"""Registration submissions, information items and evidence data access (insert-only history)."""

from __future__ import annotations

import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import (
    EvidenceReference,
    InformationItem,
    RegistrationFieldDefinition,
    RegistrationSubmission,
)


class RegistrationRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def add(self, row: object) -> None:
        self.db.add(row)
        self.db.flush()

    # submissions
    def latest_submission(self, case_id: uuid.UUID) -> RegistrationSubmission | None:
        return self.db.scalar(
            select(RegistrationSubmission).where(RegistrationSubmission.case_id == case_id)
            .order_by(RegistrationSubmission.sequence_number.desc()).limit(1)
        )

    def get_submission(self, submission_id: uuid.UUID) -> RegistrationSubmission | None:
        return self.db.get(RegistrationSubmission, submission_id)

    def list_submissions(self, case_id: uuid.UUID, limit: int, offset: int) -> tuple[list[RegistrationSubmission], int]:
        stmt = select(RegistrationSubmission).where(RegistrationSubmission.case_id == case_id)
        total = int(self.db.scalar(select(func.count()).select_from(stmt.subquery())) or 0)
        rows = self.db.scalars(stmt.order_by(RegistrationSubmission.sequence_number).limit(limit).offset(offset))
        return list(rows), total

    # fields
    def field_definitions(self) -> list[RegistrationFieldDefinition]:
        return list(self.db.scalars(select(RegistrationFieldDefinition).order_by(RegistrationFieldDefinition.display_order)))

    def get_field(self, field_key: str) -> RegistrationFieldDefinition | None:
        return self.db.get(RegistrationFieldDefinition, field_key)

    # information
    def get_item(self, case_id: uuid.UUID, information_id: uuid.UUID) -> InformationItem | None:
        row = self.db.get(InformationItem, information_id)
        return row if row is not None and row.case_id == case_id else None

    def is_superseded(self, information_id: uuid.UUID) -> bool:
        return self.db.scalar(select(InformationItem.information_id).where(InformationItem.supersedes_information_id == information_id).limit(1)) is not None

    def all_items(self, case_id: uuid.UUID) -> list[InformationItem]:
        return list(self.db.scalars(select(InformationItem).where(InformationItem.case_id == case_id).order_by(InformationItem.captured_at, InformationItem.created_at)))

    def current_items(self, case_id: uuid.UUID) -> list[InformationItem]:
        """Rows no later row supersedes."""
        superseded = select(InformationItem.supersedes_information_id).where(
            InformationItem.case_id == case_id, InformationItem.supersedes_information_id.is_not(None)
        )
        return list(self.db.scalars(
            select(InformationItem).where(InformationItem.case_id == case_id, InformationItem.information_id.not_in(superseded))
            .order_by(InformationItem.captured_at, InformationItem.created_at)
        ))

    def list_items(
        self, case_id: uuid.UUID, field_key: str | None, state: str | None, current_only: bool,
        visible_classes: tuple[str, ...] | None, limit: int, offset: int,
    ) -> tuple[list[InformationItem], int]:
        stmt = select(InformationItem).where(InformationItem.case_id == case_id)
        if field_key:
            stmt = stmt.where(InformationItem.field_key == field_key)
        if state:
            stmt = stmt.where(InformationItem.information_state == state)
        if visible_classes is not None:
            stmt = stmt.where(InformationItem.classification.in_(visible_classes))
        if current_only:
            superseded = select(InformationItem.supersedes_information_id).where(InformationItem.supersedes_information_id.is_not(None))
            stmt = stmt.where(InformationItem.information_id.not_in(superseded))
        total = int(self.db.scalar(select(func.count()).select_from(stmt.subquery())) or 0)
        rows = self.db.scalars(stmt.order_by(InformationItem.captured_at, InformationItem.created_at).limit(limit).offset(offset))
        return list(rows), total

    # evidence
    def get_evidence(self, case_id: uuid.UUID, evidence_id: uuid.UUID) -> EvidenceReference | None:
        row = self.db.get(EvidenceReference, evidence_id)
        return row if row is not None and row.case_id == case_id else None

    def evidence_by_hash(self, case_id: uuid.UUID, integrity_reference: str) -> EvidenceReference | None:
        return self.db.scalar(select(EvidenceReference).where(
            EvidenceReference.case_id == case_id, EvidenceReference.integrity_reference == integrity_reference))

    def list_evidence(self, case_id: uuid.UUID, evidence_type: str | None, uploaded_only: bool, limit: int, offset: int) -> tuple[list[EvidenceReference], int]:
        stmt = select(EvidenceReference).where(EvidenceReference.case_id == case_id)
        if evidence_type:
            stmt = stmt.where(EvidenceReference.evidence_type == evidence_type)
        if uploaded_only:
            stmt = stmt.where(EvidenceReference.evidence_type == "uploaded_document")
        total = int(self.db.scalar(select(func.count()).select_from(stmt.subquery())) or 0)
        rows = self.db.scalars(stmt.order_by(EvidenceReference.observed_at, EvidenceReference.created_at).limit(limit).offset(offset))
        return list(rows), total
