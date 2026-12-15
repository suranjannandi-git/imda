"""B2 read queries: KYC checks, audit events (read-only), report inputs. No update or delete of audit rows exists here."""

from __future__ import annotations

import datetime as dt
import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import (
    AgentAction,
    AuditEvent,
    CaseParticipant,
    ExceptionReconciliation,
    LifecycleGate,
    OnboardingCase,
    RegistrationFieldDefinition,
    ReportMeasureDefinition,
    ReviewTask,
    SupplierMessageTemplate,
)


class KycRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get(self, case_id: uuid.UUID, agent_action_id: uuid.UUID) -> AgentAction | None:
        row = self.db.get(AgentAction, agent_action_id)
        return row if row is not None and row.case_id == case_id and row.agent_type == "kyc" else None

    def list(self, case_id: uuid.UUID, limit: int, offset: int) -> tuple[list[AgentAction], int]:
        stmt = select(AgentAction).where(AgentAction.case_id == case_id, AgentAction.agent_type == "kyc")
        total = int(self.db.scalar(select(func.count()).select_from(stmt.subquery())) or 0)
        rows = self.db.scalars(stmt.order_by(AgentAction.occurred_at, AgentAction.created_at).limit(limit).offset(offset))
        return list(rows), total

    def latest(self, case_id: uuid.UUID) -> AgentAction | None:
        return self.db.scalar(
            select(AgentAction).where(AgentAction.case_id == case_id, AgentAction.agent_type == "kyc")
            .order_by(AgentAction.occurred_at.desc(), AgentAction.created_at.desc()).limit(1)
        )


class AuditQueryRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get(self, audit_event_id: int) -> AuditEvent | None:
        return self.db.get(AuditEvent, audit_event_id)

    def page(
        self, *, case_id: uuid.UUID | None, case_ids: list[uuid.UUID] | None, correlation_id: str | None, event_type: str | None,
        entity_type: str | None, outcome_class: str | None, occurred_from: dt.datetime | None, occurred_to: dt.datetime | None,
        limit: int, offset: int,
    ) -> tuple[list[AuditEvent], int]:
        stmt = select(AuditEvent)
        if case_ids is not None:
            stmt = stmt.where(AuditEvent.case_id.in_(case_ids))
        if case_id is not None:
            stmt = stmt.where(AuditEvent.case_id == case_id)
        if correlation_id:
            stmt = stmt.where(AuditEvent.correlation_id == correlation_id)
        if event_type:
            stmt = stmt.where(AuditEvent.event_type == event_type)
        if entity_type:
            stmt = stmt.where(AuditEvent.entity_type == entity_type)
        if outcome_class:
            stmt = stmt.where(AuditEvent.outcome_class == outcome_class)
        if occurred_from:
            stmt = stmt.where(AuditEvent.occurred_at >= occurred_from)
        if occurred_to:
            stmt = stmt.where(AuditEvent.occurred_at <= occurred_to)
        total = int(self.db.scalar(select(func.count()).select_from(stmt.subquery())) or 0)
        rows = self.db.scalars(stmt.order_by(AuditEvent.occurred_at, AuditEvent.audit_event_id).limit(limit).offset(offset))
        return list(rows), total

    def participant_case_ids(self, user_id: uuid.UUID, now: dt.datetime) -> list[uuid.UUID]:
        stmt = select(CaseParticipant.case_id).where(
            CaseParticipant.user_id == user_id, CaseParticipant.participation_status == "Active", CaseParticipant.revoked_at.is_(None),
            CaseParticipant.starts_at <= now,
            (CaseParticipant.ends_at.is_(None)) | (CaseParticipant.ends_at > now),
        ).distinct()
        return list(self.db.scalars(stmt))


class ReportRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def definitions(self) -> list[ReportMeasureDefinition]:
        return list(self.db.scalars(select(ReportMeasureDefinition).order_by(ReportMeasureDefinition.measure_key)))

    def definition(self, key: str) -> ReportMeasureDefinition | None:
        return self.db.get(ReportMeasureDefinition, key)

    def case_flow(self, case_ids: list[uuid.UUID] | None, as_of: dt.datetime) -> list[tuple[str, str, int]]:
        stmt = (
            select(OnboardingCase.case_status, LifecycleGate.gate_status, func.count())
            .join(LifecycleGate, LifecycleGate.case_id == OnboardingCase.case_id)
            .where(OnboardingCase.created_at <= as_of)
            .group_by(OnboardingCase.case_status, LifecycleGate.gate_status)
            .order_by(OnboardingCase.case_status, LifecycleGate.gate_status)
        )
        if case_ids is not None:
            stmt = stmt.where(OnboardingCase.case_id.in_(case_ids))
        return [(a, b, int(c)) for a, b, c in self.db.execute(stmt)]

    def open_tasks(self, case_ids: list[uuid.UUID] | None, as_of: dt.datetime) -> list[tuple[str, dt.datetime]]:
        stmt = select(ReviewTask.review_type, ReviewTask.created_at).where(
            ReviewTask.task_status.in_(("Open", "In Progress")), ReviewTask.created_at <= as_of)
        if case_ids is not None:
            stmt = stmt.where(ReviewTask.case_id.in_(case_ids))
        return [(a, b) for a, b in self.db.execute(stmt)]

    def open_exceptions(self, case_ids: list[uuid.UUID] | None, as_of: dt.datetime) -> list[tuple[str, dt.datetime]]:
        stmt = select(ExceptionReconciliation.exception_type, ExceptionReconciliation.raised_at).where(
            ExceptionReconciliation.resolution_status != "Resolved", ExceptionReconciliation.raised_at <= as_of)
        if case_ids is not None:
            stmt = stmt.where(ExceptionReconciliation.case_id.in_(case_ids))
        return [(a, b) for a, b in self.db.execute(stmt)]

    def handoffs(self, case_ids: list[uuid.UUID] | None, as_of: dt.datetime) -> list[tuple[str, int]]:
        stmt = select(ReviewTask.accountable_route, func.count()).where(ReviewTask.created_at <= as_of).group_by(
            ReviewTask.accountable_route).order_by(ReviewTask.accountable_route)
        if case_ids is not None:
            stmt = stmt.where(ReviewTask.case_id.in_(case_ids))
        return [(a, int(c)) for a, c in self.db.execute(stmt)]

    def exception_patterns(self, case_ids: list[uuid.UUID] | None, as_of: dt.datetime) -> list[tuple[str, str | None, str, int]]:
        stmt = (
            select(ExceptionReconciliation.exception_type, ExceptionReconciliation.boundary_type,
                   ExceptionReconciliation.failure_class, func.count())
            .where(ExceptionReconciliation.raised_at <= as_of)
            .group_by(ExceptionReconciliation.exception_type, ExceptionReconciliation.boundary_type, ExceptionReconciliation.failure_class)
            .order_by(ExceptionReconciliation.exception_type, ExceptionReconciliation.boundary_type)
        )
        if case_ids is not None:
            stmt = stmt.where(ExceptionReconciliation.case_id.in_(case_ids))
        return [(a, b, c, int(n)) for a, b, c, n in self.db.execute(stmt)]

    def case_ids(self, case_ids: list[uuid.UUID] | None, as_of: dt.datetime) -> list[uuid.UUID]:
        stmt = select(OnboardingCase.case_id).where(OnboardingCase.created_at <= as_of).order_by(OnboardingCase.case_reference)
        if case_ids is not None:
            stmt = stmt.where(OnboardingCase.case_id.in_(case_ids))
        return list(self.db.scalars(stmt))

    def required_field_keys(self) -> list[str]:
        return list(self.db.scalars(
            select(RegistrationFieldDefinition.field_key).where(RegistrationFieldDefinition.is_required.is_(True))
            .order_by(RegistrationFieldDefinition.display_order)))


class TemplateRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get(self, key: str) -> SupplierMessageTemplate | None:
        return self.db.get(SupplierMessageTemplate, key)

    def by_hold(self, hold_reason_code: str) -> SupplierMessageTemplate | None:
        return self.db.scalar(
            select(SupplierMessageTemplate).where(SupplierMessageTemplate.hold_reason_code == hold_reason_code)
            .order_by(SupplierMessageTemplate.template_key).limit(1))

    def all(self) -> list[SupplierMessageTemplate]:
        return list(self.db.scalars(select(SupplierMessageTemplate).order_by(SupplierMessageTemplate.template_key)))
