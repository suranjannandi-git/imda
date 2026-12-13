"""Integration: schema-level guards hold on a real database (named CHECK constraints, uniqueness, FKs)."""

from __future__ import annotations

from typing import Any

import pytest
from conftest import Factories
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

import app.models as m
from app.clock import utcnow
from app.database import Base, engine


def _rejected(db: Session, build: Any, constraint: str) -> None:
    with pytest.raises(IntegrityError) as err:
        build()
        db.flush()
    db.rollback()
    if engine.dialect.name != "sqlite":  # SQLite does not report the constraint name
        assert constraint in str(err.value)


def test_all_23_tables_exist_with_named_checks() -> None:
    assert len(Base.metadata.tables) == 23
    names = {c.name for t in Base.metadata.tables.values() for c in t.constraints if c.name}
    for required in (
        "ck_agent_actions_never_advances_gate", "ck_lifecycle_gates_validated_guard",
        "ck_onboarding_cases_held_has_reason", "ck_user_accounts_supplier_link",
        "ck_audit_events_agent_is_assistance", "ck_itsm_links_status_only",
        "ck_supplier_message_templates_no_approval", "ck_supplier_message_templates_no_internal",
    ):
        assert required in names, required


def test_every_foreign_key_column_is_indexed() -> None:
    inspector = inspect(engine)
    missing = []
    for table in Base.metadata.tables:
        indexed = {col for ix in inspector.get_indexes(table) for col in ix["column_names"][:1]}
        pk = set(inspector.get_pk_constraint(table)["constrained_columns"])
        uniques = {c for uq in inspector.get_unique_constraints(table) for c in uq["column_names"][:1]}
        for fk in inspector.get_foreign_keys(table):
            col = fk["constrained_columns"][0]
            if col not in indexed | pk | uniques:
                missing.append(f"{table}.{col}")
    assert missing == []


def test_agent_action_can_never_advance_gate(db_session: Session, factories: Factories) -> None:
    assert factories.agent_action().advances_gate is False
    _rejected(db_session, lambda: factories.agent_action(advances_gate=True), "ck_agent_actions_never_advances_gate")


def test_agent_action_pairing_and_kyc_outcome(db_session: Session, factories: Factories) -> None:
    _rejected(db_session, lambda: factories.agent_action(agent_type="kyc"), "agent_action_pair")
    kyc = dict(agent_type="kyc", action_type="official_source_check", output_class="check")
    _rejected(db_session, lambda: factories.agent_action(**kyc), "kyc_completed")  # Completed needs an outcome
    _rejected(db_session, lambda: factories.agent_action(**kyc, outcome_status="Approved!"), "outcome")
    assert factories.agent_action(**kyc, outcome_status="Pending").outcome_status == "Pending"


def test_non_completed_agent_action_needs_intervention_route(db_session: Session, factories: Factories) -> None:
    _rejected(db_session, lambda: factories.agent_action(action_status="Failed"), "exception_routes")
    ok = factories.agent_action(
        action_status="Failed", intervention_owner_role="operations_user", intervention_action="Review"
    )
    assert ok.action_status == "Failed"


def test_validated_gate_requires_decision_and_human_recorder(db_session: Session, factories: Factories) -> None:
    _rejected(db_session, lambda: factories.gate(gate_status="Validated"), "validated_guard")
    _rejected(
        db_session,
        lambda: factories.gate(gate_status="Validated", decided_at=utcnow(), outcome_recorded_by_type="supplier"),
        "validated_guard",
    )
    ok = factories.gate(gate_status="Validated", decided_at=utcnow(), outcome_recorded_by_type="human")
    assert ok.gate_status == "Validated"


def test_gate_hold_states_need_reason_and_other_gate_types_rejected(db_session: Session, factories: Factories) -> None:
    _rejected(db_session, lambda: factories.gate(gate_status="Validation Held"), "held_reason")
    _rejected(db_session, lambda: factories.gate(gate_type="qualification"), "type")
    assert factories.gate(gate_status="Validation Held", hold_reason_code="kyc_pending").hold_reason_code


def test_held_case_needs_reason(db_session: Session, factories: Factories) -> None:
    _rejected(db_session, lambda: factories.case(case_status="Held"), "held_has_reason")
    assert factories.case(case_status="Held", hold_reason_code="missing_evidence").case_status == "Held"
    _rejected(db_session, lambda: factories.case(hold_reason_code="not_a_reason"), "hold_reason")


def test_user_supplier_link_rule(db_session: Session, factories: Factories) -> None:
    org = factories.supplier_org()
    db_session.commit()
    _rejected(db_session, lambda: factories.user(user_type="supplier", base_role="supplier_user"), "supplier_link")
    _rejected(db_session, lambda: factories.user(supplier_org_id=org.supplier_org_id), "supplier_link")
    _rejected(db_session, lambda: factories.user(base_role="ceo"), "base_role")
    ok = factories.user(user_type="supplier", base_role="supplier_user", supplier_org_id=org.supplier_org_id)
    assert ok.supplier_org_id == org.supplier_org_id


def test_unique_login_name_and_token_hash(db_session: Session, factories: Factories) -> None:
    factories.user(login_name="dup")
    db_session.commit()
    _rejected(db_session, lambda: factories.user(login_name="dup"), "uq_user_accounts_login_name")
    user = factories.user()
    factories.session_record(user.user_id, token="same")
    db_session.commit()
    _rejected(db_session, lambda: factories.session_record(user.user_id, token="same"), "uq_session_records_token_hash")


def test_session_revocation_pair(db_session: Session, factories: Factories) -> None:
    user = factories.user()
    db_session.commit()
    _rejected(db_session, lambda: factories.session_record(user.user_id, token="a", revoked_at=utcnow()), "revocation_pair")
    _rejected(db_session, lambda: factories.session_record(user.user_id, token="b", revoked_reason="logout"), "revocation_pair")


def test_audit_agent_rules(db_session: Session, factories: Factories) -> None:
    _rejected(db_session, lambda: factories.audit_event(actor_type="agent"), "agent_pair")
    _rejected(
        db_session,
        lambda: factories.audit_event(actor_type="agent", agent_type="kyc", outcome_class="accountable_human_outcome"),
        "agent_is_assistance",
    )
    ok = factories.audit_event(actor_type="agent", agent_type="kyc", outcome_class="agent_assistance")
    assert ok.audit_event_id is not None


def test_integration_work_rules(db_session: Session, factories: Factories) -> None:
    case_id = factories.case().case_id
    db_session.commit()
    _rejected(db_session, lambda: factories.integration_work(case_id, boundary_type="mdg_vendor_master"), "boundary_work")
    _rejected(db_session, lambda: factories.integration_work(case_id, is_idempotent=False, max_attempts=3), "non_idempotent")
    _rejected(db_session, lambda: factories.integration_work(case_id, work_status="Failed"), "failure_has_class")
    assert factories.integration_work(case_id, work_status="Failed", failure_class="dependency").work_status == "Failed"


def test_policy_value_rules(db_session: Session) -> None:
    _rejected(
        db_session,
        lambda: db_session.add(m.PolicyReference(
            policy_key="x.y", policy_domain="d", description="d", value_status="Ratified",
            decision_owner="o", source_reference="s",
        )),
        "ck_policy_references_value",
    )


def test_message_template_cannot_hold_internal_detail_or_approval(db_session: Session) -> None:
    base: dict[str, Any] = dict(channel_scope="any", subject_text="s", body_text="b")
    _rejected(db_session, lambda: db_session.add(m.SupplierMessageTemplate(template_key="t1", contains_internal_detail=True, **base)), "no_internal")
    _rejected(db_session, lambda: db_session.add(m.SupplierMessageTemplate(template_key="t2", represents_approval=True, **base)), "no_approval")


def test_itsm_link_is_status_only(db_session: Session, factories: Factories) -> None:
    case_id = factories.case().case_id
    db_session.commit()

    def build() -> None:
        db_session.add(m.ItsmLink(
            case_id=case_id, ticket_reference="T-1", ticket_kind="onboarding", is_ticket_status_only=False,
            correlation_id="c",
        ))

    _rejected(db_session, build, "status_only")


def test_foreign_keys_enforced(db_session: Session) -> None:
    import uuid

    with pytest.raises(IntegrityError):
        db_session.add(m.OnboardingCase(
            case_reference="X", supplier_org_id=uuid.uuid4(), created_by_user_id=uuid.uuid4()
        ))
        db_session.flush()
    db_session.rollback()


def test_timestamps_round_trip_as_utc_aware(db_session: Session, factories: Factories) -> None:
    org = factories.supplier_org()
    db_session.commit()
    db_session.expire_all()
    fetched = db_session.get(m.SupplierOrganization, org.supplier_org_id)
    assert fetched is not None and fetched.created_at.tzinfo is not None
    assert fetched.created_at.utcoffset().total_seconds() == 0  # type: ignore[union-attr]
    row = db_session.execute(text("select 1")).scalar()
    assert row == 1
