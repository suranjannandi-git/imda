"""CaseParticipantService: assign, list and revoke case roles (audited; revocation denies the next request)."""

from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.clock import utcnow
from app.exceptions import DuplicateError, NotFoundError, ValidationFailedError
from app.models import CaseParticipant
from app.repositories.case_repository import CaseRepository
from app.repositories.user_repository import UserRepository
from app.schemas.audit_schemas import AuditEventIn
from app.schemas.auth_schemas import CurrentUser
from app.schemas.user_schemas import CaseParticipantCreate
from app.services.audit_service import AuditService
from app.services.authorization_service import AuthorizationService


class CaseParticipantService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = CaseRepository(db)
        self.users = UserRepository(db)
        self.audit = AuditService(db)
        self.authz = AuthorizationService(db)

    def list(self, actor: CurrentUser, case_id: uuid.UUID, status: str | None, limit: int, offset: int) -> tuple[list[CaseParticipant], int]:
        self.authz.require_case_access(actor, case_id, "participant.read")
        return self.repo.list_participants(case_id, status, limit, offset)

    def assign(self, actor: CurrentUser, case_id: uuid.UUID, body: CaseParticipantCreate) -> CaseParticipant:
        scope = self.authz.require_case_access(actor, case_id, "participant.assign")
        target = self.users.get(body.user_id)
        if target is None or target.access_status != "Active":
            raise NotFoundError("User not found")
        if target.base_role != body.participant_role:
            raise ValidationFailedError("participant_role must match the user's base role")
        if body.participant_role == "supplier_user" and target.supplier_org_id != scope.case.supplier_org_id:
            raise ValidationFailedError("A supplier user can only join a case of its own organisation")
        now = utcnow()
        starts = body.starts_at or now
        if body.ends_at is not None and body.ends_at <= starts:
            raise ValidationFailedError("ends_at must be later than starts_at")
        if self.repo.find_participant(case_id, body.user_id, body.participant_role) is not None:
            raise DuplicateError("This user already holds this role on the case")
        row = CaseParticipant(
            case_id=case_id, user_id=body.user_id, participant_role=body.participant_role,
            assigned_by_user_id=actor.user_id, assigned_at=now, starts_at=starts, ends_at=body.ends_at,
        )
        self.repo.add(row)
        self.audit.record(AuditEventIn(
            case_id=case_id, event_type="participant.assigned", entity_type="case_participant", entity_id=str(row.participant_id),
            actor_type="user", actor_user_id=actor.user_id, outcome_class="accountable_human_outcome",
            resulting_status="Active", purpose=body.participant_role, correlation_id=actor.correlation_id,
        ))
        self.db.commit()
        return row

    def revoke(self, actor: CurrentUser, case_id: uuid.UUID, participant_id: uuid.UUID, reason: str) -> CaseParticipant:
        self.authz.require_case_access(actor, case_id, "participant.revoke")
        row = self.repo.get_participant(case_id, participant_id)
        if row is None:
            raise NotFoundError("Participant not found")
        if row.participation_status == "Revoked":
            return row  # naturally idempotent
        prior = row.participation_status
        row.participation_status = "Revoked"
        row.revoked_at = utcnow()
        row.revoked_by_user_id = actor.user_id
        row.revocation_reason = reason
        self.audit.record(AuditEventIn(
            case_id=case_id, event_type="participant.revoked", entity_type="case_participant", entity_id=str(row.participant_id),
            actor_type="user", actor_user_id=actor.user_id, outcome_class="accountable_human_outcome",
            prior_status=prior, resulting_status="Revoked", reason_reference=reason[:300], correlation_id=actor.correlation_id,
        ))
        self.db.commit()
        return row
