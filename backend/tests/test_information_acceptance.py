"""Acceptance PB-002: proposals never satisfy a field, confirmation does, prefill follows source policy."""

from __future__ import annotations

import uuid
from typing import Any

from b1_helpers import NW_REG_CASE, key, new_case, sha, submit
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import AgentAction, IntegrationWork, PolicyReference, ReviewTask
from app.services.gate_guard_service import GateGuardService


def _upload(client: TestClient, headers: dict[str, str], case_id: Any, name: str = "Certificate.pdf") -> str:
    r = client.post(f"/api/v1/cases/{case_id}/evidence", headers=headers,
                    json={"original_file_name": name, "media_type": "application/pdf", "size_bytes": 5, "integrity_reference": sha(name + str(case_id))})
    assert r.status_code == 201, r.text
    return str(r.json()["evidence_id"])


def test_proposal_cannot_satisfy_required_field(db_session: Session, seeded: None) -> None:
    # An empty case: the required fields start unsatisfied; a proposal for one of them stays unsatisfied.
    from app.models import InformationItem, LifecycleGate, OnboardingCase
    from app.services.information_service import InformationService

    case_id = uuid.uuid4()
    org_id = db_session.get(OnboardingCase, NW_REG_CASE).supplier_org_id  # type: ignore[union-attr]
    db_session.add(OnboardingCase(case_id=case_id, case_reference="VO-TEST-1", supplier_org_id=org_id, created_by_user_id=db_session.get(OnboardingCase, NW_REG_CASE).created_by_user_id))  # type: ignore[union-attr]
    db_session.flush()
    db_session.add(LifecycleGate(case_id=case_id, gate_type="registration", accountable_owner="x"))
    action = AgentAction(case_id=case_id, agent_type="prefill", action_type="prefill_proposal", output_class="proposal",
                         explanation_reference="t", correlation_id="c")
    db_session.add(action)
    db_session.flush()
    item = InformationService(db_session).record_proposal(
        case_id, "tax_identifier", "PROPOSED-TAX", "uploaded_document", "doc", None, action.agent_action_id, "c")
    db_session.flush()
    assert isinstance(item, InformationItem) and item.satisfies_required_field is False and item.information_state == "proposed"
    guard = GateGuardService(db_session)
    assert guard.field_satisfaction(case_id)["tax_identifier"] is False
    assert any("required_field_not_confirmed:tax_identifier" in u for u in guard.evaluate_validated_guards(case_id, "X"))


def test_manual_entry_and_confirmation_flow_over_http(client: TestClient, auth_headers: Any) -> None:
    supplier = auth_headers("anita.rao")
    case = new_case(client, supplier)
    cid = case["case_id"]
    created = client.post(f"/api/v1/cases/{cid}/information-items", headers={**supplier, **key()},
                          json={"field_key": "registered_address", "value_text": "1 Road"})
    assert created.status_code == 201 and created.json()["satisfies_required_field"] is False
    assert client.post(f"/api/v1/cases/{cid}/information-items", headers={**supplier, **key()},
                       json={"field_key": "nope", "value_text": "x"}).status_code == 422
    confirm_key = {**supplier, "Idempotency-Key": "confirm-key-001"}
    url = f"/api/v1/cases/{cid}/information-items/{created.json()['information_id']}/confirm"
    first, second = client.post(url, headers=confirm_key), client.post(url, headers=confirm_key)
    assert first.json()["information_id"] == second.json()["information_id"] and first.json()["satisfies_required_field"] is True
    assert client.post(url, headers={**supplier, **key()}).status_code == 400  # superseded
    assert client.post(url, headers=auth_headers("meera.iyer")).status_code in (403, 422)  # staff cannot confirm for the supplier


def test_prefill_with_open_source_policy_creates_fallback_and_queries_nothing(client: TestClient, auth_headers: Any, db_session: Session) -> None:
    supplier = auth_headers("anita.rao")
    cid = new_case(client, supplier)["case_id"]
    evidence = _upload(client, supplier, cid)
    response = client.post(f"/api/v1/cases/{cid}/information-items/prefill-requests", headers=supplier, json={"evidence_id": evidence})
    assert response.status_code == 201 and response.json()["work_status"] == "Manual Fallback"
    db_session.expire_all()
    task = db_session.query(ReviewTask).filter_by(case_id=uuid.UUID(cid)).one()
    assert task.review_type == "source_fallback"
    action = db_session.query(AgentAction).filter_by(case_id=uuid.UUID(cid), agent_type="prefill").one()
    assert action.advances_gate is False and action.agent_type == "prefill"
    items = client.get(f"/api/v1/cases/{cid}/information-items", headers=supplier).json()
    assert items["total"] == 0


def test_prefill_with_ratified_policy_writes_proposed_items(client: TestClient, auth_headers: Any, db_session: Session) -> None:
    policy = db_session.get(PolicyReference, "kyc.source_permissions")
    assert policy is not None
    policy.value_status, policy.value_text = "Ratified", "Corporate registry lookups for registration"
    db_session.commit()
    supplier = auth_headers("anita.rao")
    cid = new_case(client, supplier)["case_id"]
    evidence = _upload(client, supplier, cid)
    url = f"/api/v1/cases/{cid}/information-items/prefill-requests"
    first = client.post(url, headers=supplier, json={"evidence_id": evidence})
    assert first.status_code == 201
    db_session.expire_all()
    work = db_session.query(IntegrationWork).filter_by(case_id=uuid.UUID(cid), work_type="official_source_prefill").one()
    assert work.work_status == "Succeeded" and work.agent_action_id is not None
    items = client.get(f"/api/v1/cases/{cid}/information-items", headers=supplier).json()["items"]
    assert items and all(i["information_state"] == "proposed" and i["agent_action_id"] and not i["satisfies_required_field"] for i in items)
    official = [i for i in items if i["source_type"] == "official_source"]
    assert official and all(i["source_purpose"] for i in official)
    assert client.post(url, headers=supplier, json={"evidence_id": str(uuid.uuid4())}).status_code == 404


def test_prefill_source_conflict_creates_fallback(client: TestClient, auth_headers: Any, db_session: Session) -> None:
    policy = db_session.get(PolicyReference, "kyc.source_permissions")
    assert policy is not None
    policy.value_status, policy.value_text = "Ratified", "Corporate registry lookups"
    db_session.commit()
    supplier = auth_headers("anita.rao")
    cid = new_case(client, supplier)["case_id"]
    evidence = _upload(client, supplier, cid, "CONFLICT_certificate.pdf")
    client.post(f"/api/v1/cases/{cid}/information-items/prefill-requests", headers=supplier, json={"evidence_id": evidence})
    db_session.expire_all()
    assert db_session.query(AgentAction).filter_by(case_id=uuid.UUID(cid), agent_type="prefill").one().action_status == "Source Conflict"
    assert db_session.query(ReviewTask).filter_by(case_id=uuid.UUID(cid)).one().review_type == "source_fallback"


def test_resubmission_preserves_prior_states(client: TestClient, auth_headers: Any) -> None:
    supplier = auth_headers("anita.rao")
    cid = new_case(client, supplier)["case_id"]
    submit(client, supplier, cid, tax="TAX-CONFLICT-9")
    resub = client.post(f"/api/v1/cases/{cid}/registration/resubmissions", headers={**supplier, **key()}, json={
        "submission_kind": "resubmission", "legal_entity_name": "Northwind Precision Components Pvt Ltd", "tax_identifier": "TAX-FIXED", "country_code": "IN"})
    assert resub.status_code == 201 and resub.json()["gate"]["gate_status"] == "Submitted"
    taxes = client.get(f"/api/v1/cases/{cid}/information-items?field_key=tax_identifier", headers=supplier).json()["items"]
    assert [t["value_text"] for t in taxes] == ["TAX-CONFLICT-9", "TAX-FIXED"]
    assert taxes[1]["supersedes_information_id"] == taxes[0]["information_id"]
