"""Acceptance PB-002: submit, conflict hold, Validated guards and named-human rule."""

from __future__ import annotations

from typing import Any

from b1_helpers import NW_REG_CASE, confirm_identifiers, key, new_case, submit
from fastapi.testclient import TestClient


def _validated(client: TestClient, headers: dict[str, str], case_id: Any, ref: str = "MDG-1") -> Any:
    return client.post(f"/api/v1/cases/{case_id}/registration/validated", headers=headers,
                       json={"authoritative_reference": ref, "outcome_source": "human"})


def test_validated_refused_for_each_unmet_guard_then_accepted(client: TestClient, auth_headers: Any) -> None:
    supplier, meera = auth_headers("anita.rao"), auth_headers("meera.iyer")
    case = new_case(client, supplier, tax="TAX-NW-0002", name="Northwind Precision Components Pvt Ltd")
    cid = case["case_id"]
    assert client.post(f"/api/v1/cases/{cid}/participants", headers=auth_headers("admin"),
                       json={"user_id": _user_id(client, auth_headers, "meera.iyer"),
                             "participant_role": "procurement_coordinator"}).status_code == 201
    assert _validated(client, meera, cid).status_code == 400  # gate Draft: transition refused
    assert submit(client, supplier, cid, tax="TAX-NW-0002").status_code == 201
    refused = _validated(client, meera, cid)
    assert refused.status_code == 400
    assert all(name in refused.json()["detail"] for name in ("required_field_not_confirmed:legal_entity_name", "required_field_not_confirmed:tax_identifier"))
    assert "validation_outcome_on_record" not in refused.json()["detail"]  # doubles succeeded
    confirm_identifiers(client, supplier, cid)
    assert client.post(f"/api/v1/cases/{cid}/registration/validated", headers=auth_headers("farah.khan"),
                       json={"authoritative_reference": "MDG-1", "outcome_source": "human"}).status_code == 403
    assert client.post(f"/api/v1/cases/{cid}/registration/validated", headers=supplier,
                       json={"authoritative_reference": "MDG-1", "outcome_source": "human"}).status_code == 403
    ok = _validated(client, meera, cid, "MDG-NW-2")
    assert ok.status_code == 200, ok.text
    gate = ok.json()
    assert gate["gate_status"] == "Validated" and gate["outcome_recorded_by_type"] == "human" and gate["decided_by_user_id"]
    assert _validated(client, meera, cid).json()["authoritative_reference"] == "MDG-NW-2"  # idempotent repeat


def _user_id(client: TestClient, auth_headers: Any, login: str) -> str:
    from app.seed_data.personas import PERSONA_BY_LOGIN

    return str(PERSONA_BY_LOGIN[login].user_id)


def test_validated_refused_with_open_finance_task(client: TestClient, auth_headers: Any) -> None:
    meera = auth_headers("meera.iyer")
    response = _validated(client, meera, "00000000-0000-0000-0000-000000000000")
    assert response.status_code == 404
    refused = client.post("/api/v1/cases/" + _brightline() + "/registration/validated", headers=meera,
                          json={"authoritative_reference": "X", "outcome_source": "human"})
    assert refused.status_code == 400 and "no_open_finance_tax_task" in refused.json()["detail"]
    assert "validation_outcome_on_record" in refused.json()["detail"]


def _brightline() -> str:
    from app.seed_data.b1_builder import uid

    return str(uid("case:brightline"))


def test_held_case_refused_naming_open_tasks_and_gate_unchanged(client: TestClient, auth_headers: Any) -> None:
    from b1_helpers import NW_HELD_CASE

    meera = auth_headers("meera.iyer")
    refused = _validated(client, meera, NW_HELD_CASE)
    assert refused.status_code == 400
    detail = refused.json()["detail"]
    assert "no_open_finance_tax_task" in detail and "no_open_compliance_risk_task" in detail
    assert client.get(f"/api/v1/cases/{NW_HELD_CASE}", headers=meera).json()["registration_gate_status"] == "Validation Held"


def test_seeded_registration_case_meets_guards_for_named_human(client: TestClient, auth_headers: Any) -> None:
    assert _validated(client, auth_headers("meera.iyer"), NW_REG_CASE, "MDG-88230").json()["gate_status"] == "Validated"


def test_validation_request_requeues_work(client: TestClient, auth_headers: Any) -> None:
    meera = auth_headers("meera.iyer")
    response = client.post(f"/api/v1/cases/{NW_REG_CASE}/registration/validation-requests", headers={**meera, **key()})
    assert response.status_code == 201 and response.json()["work_type"] == "mdg_validation_request"
    assert client.post(f"/api/v1/cases/{NW_REG_CASE}/registration/validation-requests", headers=meera).status_code == 422
