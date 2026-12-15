"""Unit tests: transition table, guards helpers, idempotency, field satisfaction."""

from __future__ import annotations

import pytest
from sqlalchemy.orm import Session

from app.exceptions import IdempotencyConflictError, ValidationFailedError
from app.services.gate_guard_service import HOLD_ORDER, TRANSITIONS, GateGuardService
from app.services.idempotency_service import SCOPES, IdempotencyService, fingerprint, key_hash


def test_transition_table_never_leaves_validated_or_enters_draft() -> None:
    assert TRANSITIONS["Validated"] == frozenset()
    assert all("Draft" not in targets for targets in TRANSITIONS.values())
    assert GateGuardService.can_transition("Draft", "Submitted")
    assert not GateGuardService.can_transition("Draft", "Validated")
    assert not GateGuardService.can_transition("Resubmission Required", "Validated")


def test_hold_vocabulary_is_closed_and_complete() -> None:
    assert len(HOLD_ORDER) == 13 and len(set(HOLD_ORDER)) == 13


def test_nine_idempotency_scopes() -> None:
    assert len(SCOPES) == 9


def test_fingerprint_and_key_hash_are_sha256() -> None:
    assert len(key_hash("abc")) == 64
    assert fingerprint({"a": 1, "b": 2}) == fingerprint({"b": 2, "a": 1})


def test_idempotency_replay_and_conflict(db_session: Session, seeded: None) -> None:
    service = IdempotencyService(db_session)
    first = service.begin("case_create", "key-12345678", {"x": 1}, None, None)
    assert not first.replay
    service.complete(first.record, 201, "ref-1")
    db_session.commit()
    again = service.begin("case_create", "key-12345678", {"x": 1}, None, None)
    assert again.replay and again.result_reference == "ref-1"
    with pytest.raises(IdempotencyConflictError):
        service.begin("case_create", "key-12345678", {"x": 2}, None, None)


def test_idempotency_key_required(db_session: Session, seeded: None) -> None:
    with pytest.raises(ValidationFailedError):
        IdempotencyService(db_session).begin("case_create", None, {}, None, None)


def test_field_satisfaction_uses_only_current_item(db_session: Session, seeded: None) -> None:
    from b1_helpers import NW_REG_CASE

    satisfied = GateGuardService(db_session).field_satisfaction(NW_REG_CASE)
    assert satisfied == {"legal_entity_name": True, "tax_identifier": True, "country_code": True}
