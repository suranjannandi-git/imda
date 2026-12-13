"""Review tasks and exception reconciliations data access."""

from __future__ import annotations

import datetime as dt
import uuid
from typing import Any

from sqlalchemy import Select, func, or_, select
from sqlalchemy.orm import Session

from app.models import CaseParticipant, ExceptionReconciliation, OnboardingCase, ReviewTask

OPEN_TASK = ("Open", "In Progress")


class TaskRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    @staticmethod
    def _participant_cases(user_id: uuid.UUID) -> Select[Any]:
        return select(CaseParticipant.case_id).where(CaseParticipant.user_id == user_id, CaseParticipant.participation_status == "Active")

    def is_active_participant(self, user_id: uuid.UUID, case_id: uuid.UUID) -> bool:
        return self.db.scalar(self._participant_cases(user_id).where(CaseParticipant.case_id == case_id).limit(1)) is not None

    def add(self, row: object) -> None:
        self.db.add(row)
        self.db.flush()

    def get(self, task_id: uuid.UUID) -> ReviewTask | None:
        return self.db.get(ReviewTask, task_id)

    def open_count(self, case_id: uuid.UUID, review_type: str | None = None, route: str | None = None) -> int:
        stmt = select(func.count()).select_from(ReviewTask).where(
            ReviewTask.case_id == case_id, ReviewTask.task_status.in_(OPEN_TASK)
        )
        if review_type:
            stmt = stmt.where(ReviewTask.review_type == review_type)
        if route:
            stmt = stmt.where(ReviewTask.accountable_route == route)
        return int(self.db.scalar(stmt) or 0)

    def for_case(self, case_id: uuid.UUID) -> list[ReviewTask]:
        return list(self.db.scalars(select(ReviewTask).where(ReviewTask.case_id == case_id).order_by(ReviewTask.created_at)))

    def list_tasks(
        self, *, case_id: uuid.UUID | None, task_status: str | None, review_type: str | None, route: str | None,
        owner_user_id: uuid.UUID | None, overdue: bool, now: dt.datetime, supplier_org_id: uuid.UUID | None,
        staff_user_id: uuid.UUID | None, staff_routes: frozenset[str] | None, limit: int, offset: int,
        participant_user_id: uuid.UUID | None = None,
    ) -> tuple[list[ReviewTask], int]:
        """supplier_org_id set -> supplier-visible tasks of that organisation. staff_user_id set -> routes the role holds or own tasks."""
        stmt = select(ReviewTask)
        if supplier_org_id is not None:
            stmt = stmt.where(ReviewTask.supplier_visible.is_(True), ReviewTask.case_id.in_(
                select(OnboardingCase.case_id).where(OnboardingCase.supplier_org_id == supplier_org_id)))
        if staff_user_id is not None:
            conditions = [ReviewTask.owner_user_id == staff_user_id, ReviewTask.accountable_route.in_(sorted(staff_routes or ()))]
            if participant_user_id is not None:
                conditions.append(ReviewTask.case_id.in_(self._participant_cases(participant_user_id)))
            stmt = stmt.where(or_(*conditions))
        if case_id:
            stmt = stmt.where(ReviewTask.case_id == case_id)
        if task_status:
            stmt = stmt.where(ReviewTask.task_status == task_status)
        if review_type:
            stmt = stmt.where(ReviewTask.review_type == review_type)
        if route:
            stmt = stmt.where(ReviewTask.accountable_route == route)
        if owner_user_id:
            stmt = stmt.where(ReviewTask.owner_user_id == owner_user_id)
        if overdue:
            stmt = stmt.where(ReviewTask.task_status.in_(OPEN_TASK), ReviewTask.due_at.is_not(None), ReviewTask.due_at < now)
        total = int(self.db.scalar(select(func.count()).select_from(stmt.subquery())) or 0)
        rows = self.db.scalars(stmt.order_by(ReviewTask.created_at, ReviewTask.task_id).limit(limit).offset(offset))
        return list(rows), total

    def open_manual_support(self, case_id: uuid.UUID, prefix: str) -> ReviewTask | None:
        return self.db.scalar(select(ReviewTask).where(
            ReviewTask.case_id == case_id, ReviewTask.review_type == "delivery_followup", ReviewTask.task_status.in_(OPEN_TASK),
            ReviewTask.required_action_text.like(f"{prefix}%")).order_by(ReviewTask.created_at).limit(1))

    def get_exception(self, exception_id: uuid.UUID) -> ExceptionReconciliation | None:
        return self.db.get(ExceptionReconciliation, exception_id)

    def open_exception_of_type(self, case_id: uuid.UUID, exception_type: str) -> ExceptionReconciliation | None:
        return self.db.scalar(
            select(ExceptionReconciliation).where(
                ExceptionReconciliation.case_id == case_id, ExceptionReconciliation.exception_type == exception_type,
                ExceptionReconciliation.resolution_status != "Resolved").limit(1))

    def open_exception_for_work(self, work_id: uuid.UUID, exception_type: str) -> ExceptionReconciliation | None:
        return self.db.scalar(
            select(ExceptionReconciliation).where(
                ExceptionReconciliation.integration_work_id == work_id, ExceptionReconciliation.exception_type == exception_type,
                ExceptionReconciliation.resolution_status != "Resolved").limit(1))

    def list_exceptions(
        self, *, case_id: uuid.UUID | None, resolution_status: str | None, exception_type: str | None, queue: str | None,
        boundary_type: str | None, unassigned_only: bool, only_queues: frozenset[str] | None, limit: int, offset: int,
    ) -> tuple[list[ExceptionReconciliation], int]:
        stmt = select(ExceptionReconciliation)
        if only_queues is not None:
            stmt = stmt.where(ExceptionReconciliation.accountable_queue.in_(sorted(only_queues)))
        if case_id:
            stmt = stmt.where(ExceptionReconciliation.case_id == case_id)
        if resolution_status:
            stmt = stmt.where(ExceptionReconciliation.resolution_status == resolution_status)
        if exception_type:
            stmt = stmt.where(ExceptionReconciliation.exception_type == exception_type)
        if queue:
            stmt = stmt.where(ExceptionReconciliation.accountable_queue == queue)
        if boundary_type:
            stmt = stmt.where(ExceptionReconciliation.boundary_type == boundary_type)
        if unassigned_only:
            stmt = stmt.where(ExceptionReconciliation.reconciliation_owner_user_id.is_(None))
        total = int(self.db.scalar(select(func.count()).select_from(stmt.subquery())) or 0)
        rows = self.db.scalars(stmt.order_by(ExceptionReconciliation.raised_at.desc(), ExceptionReconciliation.exception_id).limit(limit).offset(offset))
        return list(rows), total
