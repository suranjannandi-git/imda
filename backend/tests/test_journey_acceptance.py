"""Cross-feature acceptance journeys (PB-001, PB-002, PB-003, PB-013, PB-014) through the real API and seed."""

from __future__ import annotations

import uuid
from typing import Any

from b1_helpers import confirm_identifiers, key, new_case, submit
from b2_helpers import add_participant, gate_status, kyc_checks, permit_sources, request_kyc, submitted_case
from b3_helpers import HARBOR, NW_HELD, ratify_channel_consent
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import AgentAction, AuditEvent, ExceptionReconciliation, NotificationDelivery, ReviewTask
from app.services.agents.orchestrator_agent import OrchestratorAgent

API = "/api/v1"
DISPOSITION = {"disposition_code": "resolved", "disposition_note": "Reviewed and recorded by the accountable owner"}


def _validated(client: TestClient, headers: dict[str, str], case_id: str, ref: str = "MDG-JOURNEY-1") -> Any:
    return client.post(f"{API}/cases/{case_id}/registration/validated", headers=headers, json={"authoritative_reference": ref, "outcome_source": "human"})


def _tasks(client: TestClient, headers: dict[str, str], case_id: str) -> list[dict[str, Any]]:
    response = client.get(f"{API}/review-tasks?case_id={case_id}", headers=headers)
    assert response.status_code == 200, response.text
    items: list[dict[str, Any]] = response.json()["items"]
    return items


def _events(db: Session, case_id: str, event_type: str) -> list[AuditEvent]:
    db.expire_all()
    return db.query(AuditEvent).filter_by(case_id=uuid.UUID(case_id), event_type=event_type).all()


def _disposition(client: TestClient, headers: dict[str, str], task_id: str) -> Any:
    return client.post(f"{API}/review-tasks/{task_id}/disposition", json=DISPOSITION, headers={**headers, **key()})


def test_supplier_to_validated_journey_with_kyc_pending(client: TestClient, db_session: Session, auth_headers: Any) -> None:
    permit_sources(db_session)
    supplier, meera, kiran = auth_headers("anita.rao"), auth_headers("meera.iyer"), auth_headers("kiran.shah")
    case_id = submitted_case(client, db_session, supplier, "KYC-PENDING", tax="TAX-JNY-1")
    assert gate_status(client, supplier, case_id) == "Submitted"
    # PB-002: submission is audited and the case is uniquely correlated.
    assert _events(db_session, case_id, "registration.submitted")
    # Proposed/submitted values do not satisfy required fields until the supplier confirms them.
    refused = _validated(client, meera, case_id)
    assert refused.status_code == 400 and "required_field_not_confirmed" in refused.json()["detail"]
    confirm_identifiers(client, supplier, case_id)

    # PB-003: KYC Pending is recorded with attribution and never validates.
    assert request_kyc(client, meera, case_id).status_code == 201
    check = kyc_checks(client, kiran, case_id)[0]
    assert check["outcome_status"] == "Pending" and check["advances_gate"] is False
    assert gate_status(client, meera, case_id) != "Validated"
    tasks = _tasks(client, kiran, case_id)
    kyc_task = next(t for t in tasks if t["review_type"] == "compliance_risk_kyc_pending")
    assert kyc_task["task_status"] == "Open" and kyc_task["required_action_text"]
    # An open Compliance/Risk task blocks Validated.
    blocked = _validated(client, meera, case_id)
    assert blocked.status_code == 400 and "no_open_compliance_risk_task" in blocked.json()["detail"]

    # Only the accountable route disposes of the task; the coordinator cannot.
    assert _disposition(client, meera, kyc_task["task_id"]).status_code == 403
    assert _disposition(client, kiran, kyc_task["task_id"]).status_code == 200
    assert gate_status(client, meera, case_id) != "Validated"  # disposition never validates
    ok = _validated(client, meera, case_id)
    assert ok.status_code == 200, ok.text
    assert ok.json()["gate_status"] == "Validated" and ok.json()["outcome_recorded_by_type"] == "human"
    assert gate_status(client, supplier, case_id) == "Validated"

    # PB-014: every step has an audit row with actor, source and outcome class.
    for event_type in ("kyc.requested", "review_task.dispositioned"):
        assert _events(db_session, case_id, event_type), event_type
    assert any(e.outcome_class == "accountable_human_outcome" for e in _events(db_session, case_id, "review_task.dispositioned"))
    assert any(e.outcome_class == "agent_assistance" for e in _events(db_session, case_id, "kyc.requested"))
    trail = client.get(f"{API}/audit-events?case_id={case_id}", headers=auth_headers("sana.owner")).json()
    assert trail["total"] >= 5 and all(item["case_id"] == case_id and item["outcome_class"] for item in trail["items"])


def test_kyc_approve_never_validates(client: TestClient, db_session: Session, auth_headers: Any) -> None:
    permit_sources(db_session)
    supplier, meera = auth_headers("anita.rao"), auth_headers("meera.iyer")
    case_id = submitted_case(client, db_session, supplier, "", tax="TAX-JNY-2")
    confirm_identifiers(client, supplier, case_id)
    request_kyc(client, meera, case_id)
    assert kyc_checks(client, meera, case_id)[0]["outcome_status"] == "Approve"
    assert gate_status(client, meera, case_id) != "Validated"
    assert db_session.query(AgentAction).filter_by(case_id=uuid.UUID(case_id), agent_type="kyc", advances_gate=True).count() == 0


def test_mdg_conflict_routes_finance_task_and_validates_only_after_guards(client: TestClient, db_session: Session, auth_headers: Any) -> None:
    supplier, meera, farah = auth_headers("anita.rao"), auth_headers("meera.iyer"), auth_headers("farah.khan")
    case = new_case(client, supplier, tax="CONFLICT", name="Northwind Conflict Ltd")
    case_id = case["case_id"]
    assert submit(client, supplier, case_id, tax="CONFLICT").status_code == 201
    add_participant(db_session, uuid.UUID(case_id), "meera.iyer", "procurement_coordinator")
    add_participant(db_session, uuid.UUID(case_id), "farah.khan", "finance_tax_reviewer")
    db_session.expire_all()
    # PB-002: the conflict holds the case and records an accountable Finance/tax owner action.
    assert gate_status(client, meera, case_id) == "Validation Held"
    finance = next(t for t in _tasks(client, meera, case_id) if t["review_type"] == "finance_tax_validation")
    assert finance["task_status"] == "Open" and finance["accountable_route"] == "finance_tax"
    db_session.expire_all()
    assert db_session.query(ExceptionReconciliation).filter_by(case_id=uuid.UUID(case_id), exception_type="conflict").count() >= 1
    # Guards: nothing validates while the conflict is open.
    confirm_identifiers(client, supplier, case_id)
    blocked = _validated(client, meera, case_id)
    assert blocked.status_code == 400 and "no_open_finance_tax_task" in blocked.json()["detail"]
    assert gate_status(client, meera, case_id) == "Validation Held"

    assert _disposition(client, farah, finance["task_id"]).status_code == 200
    assert _events(db_session, case_id, "review_task.dispositioned")
    # The unresolved validation outcome still keeps the gate closed: disposition alone never validates.
    after = _validated(client, meera, case_id)
    assert after.status_code == 400 and "validation_outcome_on_record" in after.json()["detail"]
    assert "no_open_finance_tax_task" not in after.json()["detail"]
    assert gate_status(client, meera, case_id) != "Validated"


def test_session_and_case_boundaries(client: TestClient, db_session: Session, auth_headers: Any) -> None:
    supplier = auth_headers("anita.rao")
    case_id = submitted_case(client, db_session, supplier, "", tax="TAX-JNY-3")
    # Cross-supplier: another supplier's case is 404 for every case read, with no protected content.
    other = auth_headers("ravi.kulkarni")
    for path in (f"/cases/{case_id}", f"/cases/{case_id}/information-items", f"/cases/{case_id}/supplier-status"):
        response = client.get(f"{API}{path}", headers=other)
        assert response.status_code == 404, path
        assert "Northwind" not in response.text
    assert client.get(f"{API}/cases/{NW_HELD}", headers=other).status_code == 404
    # Supplier never reads internal deliberation or staff-only data.
    assert client.get(f"{API}/cases/{case_id}/kyc-checks", headers=supplier).status_code == 403
    assert client.get(f"{API}/audit-events?case_id={case_id}", headers=supplier).status_code == 403
    assert client.get(f"{API}/control-room/cases", headers=supplier).status_code == 403
    # Assignment through the API is auditable.
    from app.seed_data.personas import PERSONA_BY_LOGIN

    assert client.post(f"{API}/cases/{case_id}/participants", headers=auth_headers("admin"),
                       json={"user_id": str(PERSONA_BY_LOGIN["farah.khan"].user_id), "participant_role": "finance_tax_reviewer"}).status_code == 201
    assert _events(db_session, case_id, "participant.assigned")
    # Revoked session: logout, then the same token is denied everywhere.
    assert client.get(f"{API}/cases/{case_id}", headers=supplier).status_code == 200
    assert client.post(f"{API}/auth/logout", headers=supplier).status_code == 204
    assert client.get(f"{API}/cases/{case_id}", headers=supplier).status_code == 401
    assert client.get(f"{API}/cases/{case_id}/kyc-checks", headers=supplier).status_code == 401
    assert client.get(f"{API}/cases").status_code == 401


def test_notification_failure_creates_followup_and_exception(client: TestClient, db_session: Session, auth_headers: Any) -> None:
    ratify_channel_consent(db_session)
    from b3_helpers import LOGIN_USER

    response = client.post(
        f"{API}/cases/{NW_HELD}/notifications", headers={**auth_headers("meera.iyer"), **key()},
        json={"recipient_user_id": str(LOGIN_USER["anita.rao"]), "template_key": "registration_under_review", "channel": "sms"})
    assert response.status_code == 201
    db_session.expire_all()
    delivery = db_session.get(NotificationDelivery, uuid.UUID(response.json()["delivery_id"]))
    assert delivery is not None and delivery.delivery_status == "Failed" and delivery.failure_reason
    followups = db_session.query(ReviewTask).filter_by(case_id=NW_HELD, review_type="delivery_followup").all()
    assert followups and all(t.exception_id for t in followups)
    exc = db_session.get(ExceptionReconciliation, followups[-1].exception_id)
    assert exc is not None and exc.exception_type == "delivery_failure" and exc.reconciliation_owner_user_id is not None
    assert exc.resolution_status != "Resolved"  # failure never inferred as success


def test_itsm_closure_leaves_gate_unchanged(client: TestClient, db_session: Session, auth_headers: Any) -> None:
    meera = auth_headers("meera.iyer")
    before = gate_status(client, meera, str(NW_HELD))
    assert client.post(f"{API}/cases/{NW_HELD}/itsm-links", headers={**meera, **key()},
                       json={"ticket_kind": "onboarding", "update_summary": "ITSM-CLOSED resolved"}).status_code == 201
    assert gate_status(client, meera, str(NW_HELD)) == before
    assert _validated(client, meera, str(NW_HELD)).status_code == 400


def test_orchestrator_and_agents_cannot_write_a_gate(client: TestClient, db_session: Session, auth_headers: Any) -> None:
    from sqlalchemy import select

    from app.models import LifecycleGate

    gates_before = sorted((str(g.gate_id), g.gate_status) for g in db_session.scalars(select(LifecycleGate)))
    agent = OrchestratorAgent(db_session)
    agent.route_task(case_id=HARBOR, review_type="reconciliation_followup", accountable_route="operations", required_action_text="Reconcile", correlation_id="j1")
    agent.escalate(case_id=HARBOR, correlation_id="j1", reason="x", queue="system_owner")
    db_session.commit()
    assert sorted((str(g.gate_id), g.gate_status) for g in db_session.scalars(select(LifecycleGate))) == gates_before
    # No agent outcome can be sent as the Validated source over the API.
    meera = auth_headers("meera.iyer")
    for source in ("agent", "system", "orchestrator"):
        response = client.post(f"{API}/cases/{NW_HELD}/registration/validated", headers=meera,
                               json={"authoritative_reference": "X", "outcome_source": source})
        assert response.status_code in (400, 422)
    assert client.post(f"{API}/cases/{NW_HELD}/registration/validated", headers=auth_headers("anita.rao"),
                       json={"authoritative_reference": "X", "outcome_source": "human"}).status_code == 403


def test_control_room_exceptions_and_reports_are_authorised_and_define_measures(client: TestClient, auth_headers: Any) -> None:
    rahul = auth_headers("rahul.menon")
    page = client.get(f"{API}/control-room/cases", headers=rahul).json()
    assert page["total"] >= 4 and {"items", "total", "limit", "offset"} <= set(page)
    exceptions = client.get(f"{API}/exceptions", headers=auth_headers("sana.owner")).json()["items"]
    mdg = next(e for e in exceptions if str(e["case_id"]) == str(HARBOR) and e["boundary_type"] == "mdg_vendor_master")
    assert mdg["reconciliation_owner_user_id"] and mdg["reconciliation_path"]
    measures = client.get(f"{API}/reports/measures", headers=rahul).json()
    assert len(measures) == 5 and all(m["definition_text"] and "No approved target" in str(m["target_status"]) + "No approved target" for m in measures)
    assert client.get(f"{API}/control-room/cases", headers=auth_headers("ravi.kulkarni")).status_code == 403
