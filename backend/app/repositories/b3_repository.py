"""B3 data access: integration-work listing, ITSM links, notification deliveries and the control-room aggregate."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models import (
    CaseCorrelation,
    CaseParticipant,
    ExceptionReconciliation,
    IntegrationWork,
    ItsmLink,
    LifecycleGate,
    NotificationDelivery,
    OnboardingCase,
    ReviewTask,
    SupplierMessageTemplate,
    SupplierOrganization,
    UserAccount,
)

OPEN_TASK = ("Open", "In Progress")


class IntegrationWorkQueryRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list_work(self, *, case_id: uuid.UUID | None, boundary_type: str | None, work_type: str | None, work_status: str | None,
                  limit: int, offset: int) -> tuple[list[IntegrationWork], int]:
        stmt = select(IntegrationWork)
        if case_id:
            stmt = stmt.where(IntegrationWork.case_id == case_id)
        if boundary_type:
            stmt = stmt.where(IntegrationWork.boundary_type == boundary_type)
        if work_type:
            stmt = stmt.where(IntegrationWork.work_type == work_type)
        if work_status:
            stmt = stmt.where(IntegrationWork.work_status == work_status)
        total = int(self.db.scalar(select(func.count()).select_from(stmt.subquery())) or 0)
        rows = self.db.scalars(stmt.order_by(IntegrationWork.requested_at.desc(), IntegrationWork.integration_work_id).limit(limit).offset(offset))
        return list(rows), total


class ItsmRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def add(self, row: object) -> None:
        self.db.add(row)
        self.db.flush()

    def for_case(self, case_id: uuid.UUID) -> list[ItsmLink]:
        return list(self.db.scalars(select(ItsmLink).where(ItsmLink.case_id == case_id).order_by(ItsmLink.created_at, ItsmLink.ticket_reference)))

    def find(self, case_id: uuid.UUID, ticket_reference: str) -> ItsmLink | None:
        return self.db.scalar(select(ItsmLink).where(ItsmLink.case_id == case_id, ItsmLink.ticket_reference == ticket_reference))

    def latest(self, case_id: uuid.UUID, kind: str) -> ItsmLink | None:
        return self.db.scalar(select(ItsmLink).where(ItsmLink.case_id == case_id, ItsmLink.ticket_kind == kind)
                              .order_by(ItsmLink.created_at.desc()).limit(1))

    def correlation(self, case_id: uuid.UUID) -> CaseCorrelation | None:
        return self.db.scalar(select(CaseCorrelation).where(CaseCorrelation.case_id == case_id))

    def case(self, case_id: uuid.UUID) -> OnboardingCase | None:
        return self.db.get(OnboardingCase, case_id)


class NotificationRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def add(self, row: object) -> None:
        self.db.add(row)
        self.db.flush()

    def get(self, delivery_id: uuid.UUID) -> NotificationDelivery | None:
        return self.db.get(NotificationDelivery, delivery_id)

    def for_work(self, work_id: uuid.UUID) -> NotificationDelivery | None:
        return self.db.scalar(select(NotificationDelivery).where(NotificationDelivery.integration_work_id == work_id))

    def template(self, key: str) -> SupplierMessageTemplate | None:
        return self.db.get(SupplierMessageTemplate, key)

    def user(self, user_id: uuid.UUID) -> UserAccount | None:
        return self.db.get(UserAccount, user_id)

    def list_for_case(self, case_id: uuid.UUID, delivery_status: str | None, channel: str | None, recipient_user_id: uuid.UUID | None,
                      limit: int, offset: int) -> tuple[list[NotificationDelivery], int]:
        stmt = select(NotificationDelivery).where(NotificationDelivery.case_id == case_id)
        if delivery_status:
            stmt = stmt.where(NotificationDelivery.delivery_status == delivery_status)
        if channel:
            stmt = stmt.where(NotificationDelivery.channel == channel)
        if recipient_user_id:
            stmt = stmt.where(NotificationDelivery.recipient_user_id == recipient_user_id)
        total = int(self.db.scalar(select(func.count()).select_from(stmt.subquery())) or 0)
        rows = self.db.scalars(stmt.order_by(NotificationDelivery.queued_at.desc(), NotificationDelivery.delivery_id).limit(limit).offset(offset))
        return list(rows), total


@dataclass(frozen=True)
class ControlRoomRow:
    case: OnboardingCase
    supplier_reference: str
    supplier_name: str
    gate_status: str | None
    open_task_count: int
    open_exception_count: int
    oldest: datetime | None


class ControlRoomRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list_rows(self, *, case_status: str | None, hold_reason_code: str | None, has_open_exception: bool | None,
                  pending_owner_user_id: uuid.UUID | None, participant_user_id: uuid.UUID | None, now: datetime, limit: int,
                  offset: int) -> tuple[list[ControlRoomRow], int]:
        tasks = (select(ReviewTask.case_id.label("case_id"), func.count().label("n"), func.min(ReviewTask.created_at).label("oldest"))
                 .where(ReviewTask.task_status.in_(OPEN_TASK)).group_by(ReviewTask.case_id).subquery())
        excs = (select(ExceptionReconciliation.case_id.label("case_id"), func.count().label("n"),
                       func.min(ExceptionReconciliation.raised_at).label("oldest"))
                .where(ExceptionReconciliation.resolution_status != "Resolved").group_by(ExceptionReconciliation.case_id).subquery())
        open_tasks = func.coalesce(tasks.c.n, 0)
        open_excs = func.coalesce(excs.c.n, 0)
        stmt = (
            select(OnboardingCase, SupplierOrganization.supplier_reference, SupplierOrganization.legal_entity_name, LifecycleGate.gate_status,
                   open_tasks, open_excs, tasks.c.oldest, excs.c.oldest)
            .join(SupplierOrganization, SupplierOrganization.supplier_org_id == OnboardingCase.supplier_org_id)
            .outerjoin(LifecycleGate, (LifecycleGate.case_id == OnboardingCase.case_id) & (LifecycleGate.gate_type == "registration"))
            .outerjoin(tasks, tasks.c.case_id == OnboardingCase.case_id)
            .outerjoin(excs, excs.c.case_id == OnboardingCase.case_id)
            .where(OnboardingCase.case_status != "Withdrawn")
            .where((OnboardingCase.case_status == "Held") | (open_tasks > 0) | (open_excs > 0))
        )
        if participant_user_id is not None:
            active = select(CaseParticipant.case_id).where(
                CaseParticipant.user_id == participant_user_id, CaseParticipant.participation_status == "Active",
                CaseParticipant.starts_at <= now, or_(CaseParticipant.ends_at.is_(None), CaseParticipant.ends_at > now))
            stmt = stmt.where(OnboardingCase.case_id.in_(active))
        if case_status:
            stmt = stmt.where(OnboardingCase.case_status == case_status)
        if hold_reason_code:
            stmt = stmt.where(OnboardingCase.hold_reason_code == hold_reason_code)
        if has_open_exception is True:
            stmt = stmt.where(open_excs > 0)
        elif has_open_exception is False:
            stmt = stmt.where(open_excs == 0)
        if pending_owner_user_id:
            stmt = stmt.where(OnboardingCase.next_action_owner_user_id == pending_owner_user_id)
        total = int(self.db.scalar(select(func.count()).select_from(stmt.subquery())) or 0)
        rows = self.db.execute(stmt.order_by(OnboardingCase.case_reference.desc()).limit(limit).offset(offset)).all()
        out: list[ControlRoomRow] = []
        for case, sref, sname, gate, n_tasks, n_excs, t_old, e_old in rows:
            olds = [d for d in (t_old, e_old) if d is not None]
            out.append(ControlRoomRow(case, sref, sname, gate, int(n_tasks), int(n_excs), min(olds) if olds else None))
        return out, total
