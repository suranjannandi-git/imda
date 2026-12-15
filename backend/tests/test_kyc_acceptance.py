"""KYC acceptance (PB-003): attribution, fallback, resubmission reconstructability, no automated gate clearance."""

from __future__ import annotations

import uuid
from typing import Any

from b1_helpers import key
from b2_helpers import gate_status, kyc_checks, permit_sources, request_kyc, submitted_case
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session


def test_completed_check_has_source_attribution(client: TestClient, db_session: Session, auth_headers: Any) -> None:
    permit_sources(db_session)
    case_id = submitted_case(client, db_session, auth_headers("anita.rao"), "KYC-PENDING")
    request_kyc(client, auth_headers("meera.iyer"), case_id)
    item = kyc_checks(client, auth_headers("kiran.shah"), case_id)[0]
    assert item["outcome_status"] in ("Approve", "Resubmit", "Pending") and "Official identity source" in item["explanation_reference"]
    one = client.get(f"/api/v1/cases/{case_id}/kyc-checks/{item['agent_action_id']}", headers=auth_headers("kiran.shah"))
    assert one.status_code == 200 and one.json()["agent_action_id"] == item["agent_action_id"]


def test_request_returns_queued_work_and_audits_assistance(client: TestClient, db_session: Session, auth_headers: Any) -> None:
    permit_sources(db_session)
    case_id = submitted_case(client, db_session, auth_headers("anita.rao"))
    response = request_kyc(client, auth_headers("meera.iyer"), case_id)
    body = response.json()
    assert response.status_code == 201 and body["queued_work"]["work_type"] == "official_source_kyc_check"
    assert body["queued_work"]["boundary_type"] == "official_sources" and "clears" in body["note"]
    events = client.get(f"/api/v1/audit-events?case_id={case_id}&event_type=kyc.requested", headers=auth_headers("sana.owner")).json()
    assert events["total"] == 1 and events["items"][0]["outcome_class"] == "agent_assistance" and events["items"][0]["agent_type"] == "kyc"


def test_idempotent_request_replays_without_second_check(client: TestClient, db_session: Session, auth_headers: Any) -> None:
    permit_sources(db_session)
    case_id = submitted_case(client, db_session, auth_headers("anita.rao"))
    headers = {**auth_headers("meera.iyer"), "Idempotency-Key": uuid.uuid4().hex}
    first = client.post(f"/api/v1/cases/{case_id}/kyc-checks", headers=headers)
    second = client.post(f"/api/v1/cases/{case_id}/kyc-checks", headers=headers)
    assert first.status_code == second.status_code == 201
    assert first.json()["queued_work"]["integration_work_id"] == second.json()["queued_work"]["integration_work_id"]
    assert len(kyc_checks(client, auth_headers("meera.iyer"), case_id)) == 1
    assert client.post(f"/api/v1/cases/{case_id}/kyc-checks", headers=auth_headers("meera.iyer")).status_code == 422


def test_unavailable_source_creates_fallback_without_inferring_success(client: TestClient, db_session: Session, auth_headers: Any) -> None:
    permit_sources(db_session)
    case_id = submitted_case(client, db_session, auth_headers("anita.rao"), "KYC-UNAVAILABLE")
    request_kyc(client, auth_headers("meera.iyer"), case_id)
    item = kyc_checks(client, auth_headers("meera.iyer"), case_id)[0]
    assert item["outcome_status"] is None and item["action_status"] == "Source Unavailable"
    assert item["intervention_owner_role"] and item["intervention_action"]
    assert gate_status(client, auth_headers("meera.iyer"), case_id) == "Validation Held"
    refused = client.post(f"/api/v1/cases/{case_id}/registration/validated", headers=auth_headers("meera.iyer"),
                          json={"authoritative_reference": "MDG-1", "outcome_source": "human"})
    assert refused.status_code == 400


def test_resubmit_then_supplier_resubmission_keeps_prior_result_and_new_evidence(client: TestClient, db_session: Session, auth_headers: Any) -> None:
    permit_sources(db_session)
    supplier = auth_headers("anita.rao")
    case_id = submitted_case(client, db_session, supplier, "KYC-RESUBMIT")
    request_kyc(client, auth_headers("meera.iyer"), case_id)
    assert gate_status(client, supplier, case_id) == "Resubmission Required"
    resub = client.post(
        f"/api/v1/cases/{case_id}/registration/resubmissions", headers={**supplier, **key()},
        json={"legal_entity_name": "Northwind Precision Components Pvt Ltd", "tax_identifier": "TAX-KYC-1", "country_code": "IN",
              "submission_kind": "correction", "correction_reason_code": "kyc_resubmit"})
    assert resub.status_code == 201, resub.text
    assert gate_status(client, supplier, case_id) == "Submitted"
    request_kyc(client, auth_headers("meera.iyer"), case_id)
    checks = kyc_checks(client, auth_headers("kiran.shah"), case_id)
    assert [c["outcome_status"] for c in checks] == ["Resubmit", "Approve"]  # prior result stays listed, new result added
    submissions = client.get(f"/api/v1/cases/{case_id}/registration/submissions", headers=supplier).json()
    assert submissions["total"] == 2
    evidence = client.get(f"/api/v1/cases/{case_id}/evidence?evidence_type=official_source_result", headers=auth_headers("meera.iyer")).json()
    assert evidence["total"] == 2
    assert gate_status(client, supplier, case_id) != "Validated"  # no automated result clears the gate


def test_every_kyc_action_row_has_advances_gate_false(client: TestClient, db_session: Session, auth_headers: Any) -> None:
    permit_sources(db_session)
    for marker in ("", "KYC-PENDING", "KYC-CONFLICT"):
        case_id = submitted_case(client, db_session, auth_headers("anita.rao"), marker, tax=f"TAX-KYC-{uuid.uuid4().hex[:6]}")
        request_kyc(client, auth_headers("meera.iyer"), case_id)
        assert all(c["advances_gate"] is False for c in kyc_checks(client, auth_headers("meera.iyer"), case_id))


def test_kyc_access_rules(client: TestClient, db_session: Session, auth_headers: Any) -> None:
    permit_sources(db_session)
    case_id = submitted_case(client, db_session, auth_headers("anita.rao"))
    assert client.get(f"/api/v1/cases/{case_id}/kyc-checks", headers=auth_headers("anita.rao")).status_code == 403
    assert client.get(f"/api/v1/cases/{case_id}/kyc-checks", headers=auth_headers("ravi.kulkarni")).status_code == 404
    assert client.post(f"/api/v1/cases/{case_id}/kyc-checks", headers={**auth_headers("farah.khan"), **key()}).status_code == 403
    assert client.get(f"/api/v1/cases/{case_id}/kyc-checks").status_code == 401
    assert client.get(f"/api/v1/cases/{case_id}/kyc-checks/{uuid.uuid4()}", headers=auth_headers("meera.iyer")).status_code == 404


def test_kyc_list_is_limited(client: TestClient, db_session: Session, auth_headers: Any) -> None:
    case_id = submitted_case(client, db_session, auth_headers("anita.rao"))
    headers = auth_headers("meera.iyer")
    page = client.get(f"/api/v1/cases/{case_id}/kyc-checks", headers=headers).json()
    assert set(page) == {"items", "total", "limit", "offset"} and page["limit"] == 50
    assert client.get(f"/api/v1/cases/{case_id}/kyc-checks?limit=201", headers=headers).status_code == 422
    assert client.get(f"/api/v1/cases/{case_id}/kyc-checks?limit=0", headers=headers).status_code == 422
