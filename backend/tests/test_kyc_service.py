"""KycAgent service-level tests."""

from __future__ import annotations

import uuid
from typing import Any

import pytest
from b2_helpers import current_user, permit_sources, request_kyc, submitted_case
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.exceptions import ForbiddenError, InvalidTransitionError, ValidationFailedError
from app.models import AgentAction, ExceptionReconciliation, ReviewTask
from app.services.agents.kyc_agent import KycAgent


def _actions(db: Session, case_id: str) -> list[AgentAction]:
    db.expire_all()
    return list(db.scalars(select(AgentAction).where(AgentAction.case_id == uuid.UUID(case_id), AgentAction.agent_type == "kyc")
                           .order_by(AgentAction.created_at)))


def _tasks(db: Session, case_id: str) -> list[ReviewTask]:
    db.expire_all()
    return list(db.scalars(select(ReviewTask).where(ReviewTask.case_id == uuid.UUID(case_id))))


def test_outcome_vocabulary_is_closed_in_the_database(factories: Any) -> None:
    with pytest.raises(IntegrityError):
        factories.agent_action(agent_type="kyc", action_type="official_source_check", output_class="check",
                               action_status="Completed", outcome_status="Validated")


def test_completed_kyc_action_needs_an_outcome(factories: Any) -> None:
    with pytest.raises(IntegrityError):
        factories.agent_action(agent_type="kyc", action_type="official_source_check", output_class="check", action_status="Completed")


@pytest.mark.parametrize(("marker", "outcome"), [("", "Approve"), ("KYC-PENDING", "Pending"), ("KYC-RESUBMIT", "Resubmit")])
def test_outcome_is_recorded_and_never_validates(client: TestClient, db_session: Session, auth_headers: Any, marker: str, outcome: str) -> None:
    permit_sources(db_session)
    case_id = submitted_case(client, db_session, auth_headers("anita.rao"), marker)
    assert request_kyc(client, auth_headers("meera.iyer"), case_id).status_code == 201
    actions = _actions(db_session, case_id)
    assert [a.outcome_status for a in actions] == [outcome]
    assert actions[0].action_status == "Completed" and actions[0].advances_gate is False
    gate = client.get(f"/api/v1/cases/{case_id}", headers=auth_headers("meera.iyer")).json()["registration_gate_status"]
    assert gate != "Validated"


def test_pending_creates_compliance_task_and_validation_hold(client: TestClient, db_session: Session, auth_headers: Any) -> None:
    permit_sources(db_session)
    case_id = submitted_case(client, db_session, auth_headers("anita.rao"), "KYC-PENDING")
    request_kyc(client, auth_headers("meera.iyer"), case_id)
    tasks = [t for t in _tasks(db_session, case_id) if t.review_type == "compliance_risk_kyc_pending"]
    assert len(tasks) == 1 and tasks[0].accountable_route == "compliance_risk" and tasks[0].task_status == "Open"
    body = client.get(f"/api/v1/cases/{case_id}", headers=auth_headers("kiran.shah")).json()
    assert body["registration_gate_status"] == "Validation Held" and body["hold_reason_code"] == "kyc_pending"


def test_resubmit_creates_supplier_visible_task_and_resubmission_required(client: TestClient, db_session: Session, auth_headers: Any) -> None:
    permit_sources(db_session)
    case_id = submitted_case(client, db_session, auth_headers("anita.rao"), "KYC-RESUBMIT")
    request_kyc(client, auth_headers("meera.iyer"), case_id)
    tasks = [t for t in _tasks(db_session, case_id) if t.review_type == "supplier_correction"]
    assert len(tasks) == 1 and tasks[0].supplier_visible and tasks[0].supplier_safe_action_text
    assert client.get(f"/api/v1/cases/{case_id}", headers=auth_headers("meera.iyer")).json()["registration_gate_status"] == "Resubmission Required"
    assert client.get(f"/api/v1/cases/{case_id}", headers=auth_headers("meera.iyer")).json()["hold_reason_code"] == "kyc_resubmit"


def test_approve_creates_no_task_and_no_hold(client: TestClient, db_session: Session, auth_headers: Any) -> None:
    permit_sources(db_session)
    case_id = submitted_case(client, db_session, auth_headers("anita.rao"))
    request_kyc(client, auth_headers("meera.iyer"), case_id)
    assert [t for t in _tasks(db_session, case_id) if t.review_type in ("compliance_risk_kyc_pending", "supplier_correction")] == []
    assert client.get(f"/api/v1/cases/{case_id}", headers=auth_headers("meera.iyer")).json()["registration_gate_status"] == "Submitted"


@pytest.mark.parametrize(("marker", "status", "exc_type"), [
    ("KYC-UNAVAILABLE", "Source Unavailable", "timeout"), ("KYC-CONFLICT", "Source Conflict", "conflict"),
    ("KYC-LOWCONF", "Low Confidence", "agent_low_confidence"),
])
def test_source_problem_records_no_outcome_and_routes_to_fallback(
    client: TestClient, db_session: Session, auth_headers: Any, marker: str, status: str, exc_type: str,
) -> None:
    permit_sources(db_session)
    case_id = submitted_case(client, db_session, auth_headers("anita.rao"), marker)
    request_kyc(client, auth_headers("meera.iyer"), case_id)
    action = _actions(db_session, case_id)[0]
    assert action.action_status == status and action.outcome_status is None
    assert action.intervention_owner_role and action.intervention_action and action.advances_gate is False
    assert [t.review_type for t in _tasks(db_session, case_id) if t.review_type == "source_fallback"] == ["source_fallback"]
    excs = list(db_session.scalars(select(ExceptionReconciliation).where(ExceptionReconciliation.case_id == uuid.UUID(case_id))))
    assert [e.exception_type for e in excs if e.agent_action_id == action.agent_action_id] == [exc_type]
    assert client.get(f"/api/v1/cases/{case_id}", headers=auth_headers("meera.iyer")).json()["registration_gate_status"] == "Validation Held"


def test_open_source_permissions_query_no_source(client: TestClient, db_session: Session, auth_headers: Any) -> None:
    case_id = submitted_case(client, db_session, auth_headers("anita.rao"), "KYC-PENDING")
    response = request_kyc(client, auth_headers("meera.iyer"), case_id)
    assert response.status_code == 201
    work = response.json()["queued_work"]
    assert work["work_status"] == "Manual Fallback" and work["attempt_count"] == 0 and work["manual_fallback_status"] == "Requested"
    action = _actions(db_session, case_id)[0]
    assert action.action_status == "Source Unavailable" and action.outcome_status is None
    assert any(t.review_type == "source_fallback" for t in _tasks(db_session, case_id))


def test_request_refused_outside_submitted_or_held(client: TestClient, db_session: Session, auth_headers: Any) -> None:
    permit_sources(db_session)
    case = client.post("/api/v1/cases", json={"legal_entity_name": "Draft Co", "tax_identifier": "TAX-D-1", "country_code": "IN"},
                       headers={**auth_headers("meera.iyer"), "Idempotency-Key": uuid.uuid4().hex}).json()
    response = request_kyc(client, auth_headers("meera.iyer"), case["case_id"])
    assert response.status_code == 400


def test_override_is_a_new_row_linked_to_the_prior_result(client: TestClient, db_session: Session, auth_headers: Any) -> None:
    permit_sources(db_session)
    case_id = submitted_case(client, db_session, auth_headers("anita.rao"), "KYC-PENDING")
    request_kyc(client, auth_headers("meera.iyer"), case_id)
    prior = _actions(db_session, case_id)[0]
    row = KycAgent(db_session).override(current_user("kiran.shah", "compliance_risk_reviewer"), uuid.UUID(case_id), prior.agent_action_id,
                                        "Approve", "Identity confirmed by phone with the registry")
    actions = _actions(db_session, case_id)
    assert len(actions) == 2 and row.override_of_agent_action_id == prior.agent_action_id
    assert actions[0].outcome_status == "Pending"  # the prior row is untouched
    assert row.outcome_status == "Approve" and row.advances_gate is False
    assert client.get(f"/api/v1/cases/{case_id}", headers=auth_headers("meera.iyer")).json()["registration_gate_status"] != "Validated"


def test_override_needs_reason_valid_outcome_and_role(client: TestClient, db_session: Session, auth_headers: Any) -> None:
    permit_sources(db_session)
    case_id = submitted_case(client, db_session, auth_headers("anita.rao"), "KYC-PENDING")
    request_kyc(client, auth_headers("meera.iyer"), case_id)
    prior = _actions(db_session, case_id)[0]
    agent = KycAgent(db_session)
    kiran = current_user("kiran.shah", "compliance_risk_reviewer")
    with pytest.raises(ValidationFailedError):
        agent.override(kiran, uuid.UUID(case_id), prior.agent_action_id, "Validated", "x")
    with pytest.raises(ValidationFailedError):
        agent.override(kiran, uuid.UUID(case_id), prior.agent_action_id, "Approve", "  ")
    with pytest.raises(ForbiddenError):
        agent.override(current_user("meera.iyer", "procurement_coordinator"), uuid.UUID(case_id), prior.agent_action_id, "Approve", "x")


def test_request_service_rejects_draft_gate(client: TestClient, db_session: Session, auth_headers: Any) -> None:
    permit_sources(db_session)
    case = client.post("/api/v1/cases", json={"legal_entity_name": "Draft Co", "tax_identifier": "TAX-D-2", "country_code": "IN"},
                       headers={**auth_headers("meera.iyer"), "Idempotency-Key": uuid.uuid4().hex}).json()
    with pytest.raises(InvalidTransitionError):
        KycAgent(db_session).request(current_user("meera.iyer", "procurement_coordinator"), uuid.UUID(case["case_id"]), uuid.uuid4().hex)
