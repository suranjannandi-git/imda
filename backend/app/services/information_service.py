"""InformationService (proposed/confirmed/corrected, supersede chain), EvidenceService (metadata + SHA256)."""

from __future__ import annotations

import hashlib
import uuid

from sqlalchemy.orm import Session

from app.clock import utcnow
from app.exceptions import DuplicateError, InvalidTransitionError, NotFoundError, ValidationFailedError
from app.models import EvidenceReference, InformationItem
from app.repositories.case_repository import CaseRepository
from app.repositories.registration_repository import RegistrationRepository
from app.schemas.audit_schemas import AuditEventIn
from app.schemas.auth_schemas import CurrentUser
from app.schemas.registration_schemas import EvidenceDocumentCreate, InformationItemCorrection, InformationItemCreate
from app.services.audit_service import AuditService
from app.services.authorization_service import AuthorizationService
from app.services.idempotency_service import IdempotencyService

SUPPLIER_VISIBLE_CLASSES = ("Supplier-visible permitted", "Confidential")


def sha256_of(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


class InformationService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = RegistrationRepository(db)
        self.cases = CaseRepository(db)
        self.audit = AuditService(db)
        self.authz = AuthorizationService(db)
        self.idem = IdempotencyService(db)

    def _audit(self, item: InformationItem, event: str, actor: CurrentUser | None, prior: str | None, correlation_id: str) -> None:
        self.audit.record(AuditEventIn(
            case_id=item.case_id, event_type=event, entity_type="information_item", entity_id=str(item.information_id),
            actor_type="user" if actor else "system", actor_user_id=actor.user_id if actor else None,
            outcome_class="accountable_human_outcome" if actor else "system_event", prior_status=prior,
            resulting_status=item.information_state, source_reference=item.source_reference[:300], purpose=item.field_key,
            correlation_id=correlation_id,
        ))

    def list(self, actor: CurrentUser, case_id: uuid.UUID, field_key: str | None, state: str | None, current_only: bool,
             limit: int, offset: int) -> tuple[list[InformationItem], int]:
        self.authz.require_case_access(actor, case_id, "information.read")
        classes = SUPPLIER_VISIBLE_CLASSES if actor.base_role == "supplier_user" else None
        return self.repo.list_items(case_id, field_key, state, current_only, classes, limit, offset)

    def get(self, actor: CurrentUser, case_id: uuid.UUID, information_id: uuid.UUID) -> InformationItem:
        self.authz.require_case_access(actor, case_id, "information.read")
        item = self.repo.get_item(case_id, information_id)
        if item is None or (actor.base_role == "supplier_user" and item.classification not in SUPPLIER_VISIBLE_CLASSES):
            raise NotFoundError()
        return item

    def create(self, actor: CurrentUser, case_id: uuid.UUID, body: InformationItemCreate, key: str | None) -> tuple[InformationItem, bool]:
        self.authz.require_case_access(actor, case_id, "information.write")
        idem = self.idem.begin("registration_submit", key, {"op": "info_create", "case": str(case_id), **body.model_dump(mode="json")}, actor.user_id, case_id)
        if idem.replay:
            replay = self.repo.get_item(case_id, uuid.UUID(idem.result_reference or ""))
            if replay is None:
                raise NotFoundError()
            return replay, True
        field = self.repo.get_field(body.field_key)
        if field is None:
            raise ValidationFailedError("field_key is not in the registration field catalogue")
        current = next((i for i in self.repo.current_items(case_id) if i.field_key == body.field_key), None)
        item = InformationItem(
            case_id=case_id, field_key=body.field_key, information_state="supplier_submitted", value_text=body.value_text,
            source_type="supplier_entry", source_reference=f"supplier entry by {actor.login_name}"[:300], classification=field.classification,
            supersedes_information_id=current.information_id if current else None, submission_id=body.submission_id,
            actor_user_id=actor.user_id, correlation_id=actor.correlation_id, captured_at=utcnow(),
        )
        self.repo.add(item)
        self._audit(item, "information.submitted", actor, current.information_state if current else None, actor.correlation_id)
        self.idem.complete(idem.record, 201, str(item.information_id))
        self.db.commit()
        return item, False

    def record_proposal(self, case_id: uuid.UUID, field_key: str, value: str, source_type: str, source_reference: str,
                        source_purpose: str | None, agent_action_id: uuid.UUID, correlation_id: str) -> InformationItem:
        """Pre-fill Agent output: always `proposed`, never satisfies a required field. Caller commits."""
        field = self.repo.get_field(field_key)
        if field is None:
            raise ValidationFailedError(f"Unknown field {field_key}")
        current = next((i for i in self.repo.current_items(case_id) if i.field_key == field_key), None)
        if current is not None and current.information_state != "proposed":
            raise DuplicateError("A supplier value already exists for this field")
        item = InformationItem(
            case_id=case_id, field_key=field_key, information_state="proposed", value_text=value, source_type=source_type,
            source_reference=source_reference[:300], source_purpose=source_purpose, classification=field.classification,
            supersedes_information_id=current.information_id if current else None, agent_action_id=agent_action_id,
            satisfies_required_field=False, correlation_id=correlation_id, captured_at=utcnow(),
        )
        self.repo.add(item)
        self.audit.record(AuditEventIn(
            case_id=case_id, event_type="information.proposed", entity_type="information_item", entity_id=str(item.information_id),
            actor_type="agent", agent_type="prefill", outcome_class="agent_assistance", resulting_status="proposed",
            source_reference=source_reference[:300], purpose=field_key, correlation_id=correlation_id,
        ))
        return item

    def _current_for_supplier(self, actor: CurrentUser, case_id: uuid.UUID, information_id: uuid.UUID) -> InformationItem:
        self.authz.require_case_access(actor, case_id, "information.confirm")
        item = self.repo.get_item(case_id, information_id)
        if item is None:
            raise NotFoundError()
        if self.repo.is_superseded(information_id):
            raise InvalidTransitionError("This item is no longer current")
        return item

    def confirm(self, actor: CurrentUser, case_id: uuid.UUID, information_id: uuid.UUID, key: str | None) -> tuple[InformationItem, bool]:
        self.authz.require_case_access(actor, case_id, "information.confirm")
        idem = self.idem.begin("information_confirm", key, {"op": "confirm", "case": str(case_id), "item": str(information_id)}, actor.user_id, case_id)
        if idem.replay:
            replay = self.repo.get_item(case_id, uuid.UUID(idem.result_reference or ""))
            if replay is None:
                raise NotFoundError()
            return replay, True
        item = self._current_for_supplier(actor, case_id, information_id)
        if item.information_state not in ("proposed", "supplier_submitted"):
            raise InvalidTransitionError(f"A {item.information_state} item cannot be confirmed")
        confirmed = InformationItem(
            case_id=case_id, field_key=item.field_key, information_state="supplier_confirmed", value_text=item.value_text,
            source_type=item.source_type, source_reference=item.source_reference, source_purpose=item.source_purpose,
            classification=item.classification, supersedes_information_id=item.information_id, submission_id=item.submission_id,
            actor_user_id=actor.user_id, satisfies_required_field=True, state_reason="Confirmed by supplier",
            correlation_id=actor.correlation_id, captured_at=utcnow(),
        )
        self.repo.add(confirmed)
        self._audit(confirmed, "information.confirmed", actor, item.information_state, actor.correlation_id)
        self.idem.complete(idem.record, 201, str(confirmed.information_id))
        self.db.commit()
        return confirmed, False

    def correct(self, actor: CurrentUser, case_id: uuid.UUID, information_id: uuid.UUID, body: InformationItemCorrection,
                key: str | None) -> tuple[InformationItem, bool]:
        self.authz.require_case_access(actor, case_id, "information.confirm")
        idem = self.idem.begin("information_confirm", key, {"op": "correct", "case": str(case_id), "item": str(information_id), **body.model_dump()}, actor.user_id, case_id)
        if idem.replay:
            replay = self.repo.get_item(case_id, uuid.UUID(idem.result_reference or ""))
            if replay is None:
                raise NotFoundError()
            return replay, True
        item = self._current_for_supplier(actor, case_id, information_id)
        corrected = InformationItem(
            case_id=case_id, field_key=item.field_key, information_state="corrected", value_text=body.value_text,
            source_type="supplier_entry", source_reference=f"correction of {item.source_reference}"[:300], classification=item.classification,
            supersedes_information_id=item.information_id, submission_id=item.submission_id, actor_user_id=actor.user_id,
            satisfies_required_field=True, state_reason=body.state_reason, correlation_id=actor.correlation_id, captured_at=utcnow(),
        )
        self.repo.add(corrected)
        self._audit(corrected, "information.corrected", actor, item.information_state, actor.correlation_id)
        self.idem.complete(idem.record, 201, str(corrected.information_id))
        self.db.commit()
        return corrected, False


class EvidenceService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = RegistrationRepository(db)
        self.cases = CaseRepository(db)
        self.audit = AuditService(db)
        self.authz = AuthorizationService(db)

    def list(self, actor: CurrentUser, case_id: uuid.UUID, evidence_type: str | None, limit: int, offset: int) -> tuple[list[EvidenceReference], int]:
        self.authz.require_case_access(actor, case_id, "evidence.read")
        return self.repo.list_evidence(case_id, evidence_type, actor.base_role == "supplier_user", limit, offset)

    def register(self, actor: CurrentUser, case_id: uuid.UUID, body: EvidenceDocumentCreate) -> EvidenceReference:
        self.authz.require_case_access(actor, case_id, "evidence.write")
        if self.repo.evidence_by_hash(case_id, body.integrity_reference) is not None:
            raise DuplicateError("This document is already registered on the case")
        if body.information_id is not None and self.repo.get_item(case_id, body.information_id) is None:
            raise ValidationFailedError("information_id does not belong to this case")
        gate = self.cases.get_gate(case_id)
        row = EvidenceReference(
            case_id=case_id, information_id=body.information_id, gate_id=gate.gate_id if gate else None, uploaded_by_user_id=actor.user_id,
            evidence_type="uploaded_document", original_file_name=body.original_file_name, media_type=body.media_type,
            size_bytes=body.size_bytes, source_reference=f"upload:{body.original_file_name}"[:300], integrity_reference=body.integrity_reference,
            content_location_ref=None, classification="Confidential", observed_at=utcnow(),
        )
        self.repo.add(row)
        self.audit.record(AuditEventIn(
            case_id=case_id, event_type="evidence.registered", entity_type="evidence_reference", entity_id=str(row.evidence_id),
            actor_type="user", actor_user_id=actor.user_id, outcome_class="system_event", source_reference=row.source_reference,
            correlation_id=actor.correlation_id,
        ))
        self.db.commit()
        return row
