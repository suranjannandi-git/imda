"""ReportingService: five labelled measures. Derived, read-only; every result repeats its definition and claims no target."""

from __future__ import annotations

import datetime as dt
import uuid

from sqlalchemy.orm import Session

from app.clock import utcnow
from app.exceptions import ForbiddenError, NotFoundError
from app.models import ReportMeasureDefinition
from app.repositories.b2_repository import AuditQueryRepository, ReportRepository
from app.repositories.registration_repository import RegistrationRepository
from app.schemas.auth_schemas import CurrentUser
from app.schemas.b2_schemas import ReportGroup, ReportMeasureDefinitionOut, ReportMeasureResult
from app.services.authorization_service import READ_WIDE_ROLES, AuthorizationService

MEASURE_KEYS = ("case_flow", "pending_age", "handoff_count", "evidence_completeness", "exception_patterns")
HOURS = 3600.0


class ReportingService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = ReportRepository(db)
        self.reg = RegistrationRepository(db)
        self.authz = AuthorizationService(db)
        self.audit_repo = AuditQueryRepository(db)

    def _scope(self, actor: CurrentUser) -> list[uuid.UUID] | None:
        if not self.authz.can(actor, "report.read"):
            raise ForbiddenError()
        if actor.base_role in READ_WIDE_ROLES:
            return None
        return self.audit_repo.participant_case_ids(actor.user_id, utcnow())

    def definitions(self, actor: CurrentUser) -> list[ReportMeasureDefinition]:
        self._scope(actor)
        return self.repo.definitions()

    def measure(self, actor: CurrentUser, key: str, as_of: dt.datetime | None, limit: int, offset: int) -> ReportMeasureResult:
        scope = self._scope(actor)
        definition = self.repo.definition(key)
        if definition is None or key not in MEASURE_KEYS:
            raise NotFoundError()
        when = as_of or utcnow()
        groups = getattr(self, f"_{key}")(scope, when)
        return ReportMeasureResult(
            definition=ReportMeasureDefinitionOut.model_validate(definition), as_of=when,
            groups=groups[offset:offset + limit], total_groups=len(groups))

    # ------------------------------------------------------------------ measures
    def _case_flow(self, scope: list[uuid.UUID] | None, when: dt.datetime) -> list[ReportGroup]:
        return [ReportGroup(label=f"{case} / {gate}", value=float(n), unit="cases") for case, gate, n in self.repo.case_flow(scope, when)]

    def _pending_age(self, scope: list[uuid.UUID] | None, when: dt.datetime) -> list[ReportGroup]:
        oldest: dict[str, float] = {}
        for kind, rows in (("task", self.repo.open_tasks(scope, when)), ("exception", self.repo.open_exceptions(scope, when))):
            for name, created in rows:
                age = max((when - _aware(created)).total_seconds() / HOURS, 0.0)
                label = f"{kind}: {name} (oldest open)"
                oldest[label] = max(oldest.get(label, 0.0), round(age, 2))
        return [ReportGroup(label=label, value=value, unit="hours") for label, value in sorted(oldest.items())]

    def _handoff_count(self, scope: list[uuid.UUID] | None, when: dt.datetime) -> list[ReportGroup]:
        return [ReportGroup(label=route, value=float(n), unit="tasks") for route, n in self.repo.handoffs(scope, when)]

    def _evidence_completeness(self, scope: list[uuid.UUID] | None, when: dt.datetime) -> list[ReportGroup]:
        required = self.repo.required_field_keys()
        satisfied_cases = 0
        satisfied_fields = 0
        case_ids = self.repo.case_ids(scope, when)
        for case_id in case_ids:
            current = {i.field_key: i.satisfies_required_field for i in self.reg.current_items(case_id)}
            done = sum(1 for k in required if current.get(k, False))
            satisfied_fields += done
            satisfied_cases += 1 if required and done == len(required) else 0
        possible = len(required) * len(case_ids)
        share = round(100.0 * satisfied_fields / possible, 1) if possible else 0.0
        return [
            ReportGroup(label="Required fields satisfied", value=share, unit="percent"),
            ReportGroup(label="Cases with every required field satisfied", value=float(satisfied_cases), unit="cases"),
            ReportGroup(label="Cases counted", value=float(len(case_ids)), unit="cases"),
        ]

    def _exception_patterns(self, scope: list[uuid.UUID] | None, when: dt.datetime) -> list[ReportGroup]:
        return [ReportGroup(label=f"{etype} / {boundary or 'no boundary'} / {failure}", value=float(n), unit="exceptions")
                for etype, boundary, failure, n in self.repo.exception_patterns(scope, when)]


def _aware(value: dt.datetime) -> dt.datetime:
    return value if value.tzinfo is not None else value.replace(tzinfo=dt.UTC)
