"""Registration service tests through the real endpoints (background work runs in TestClient)."""

from __future__ import annotations

import uuid
from typing import Any

from b1_helpers import NW_HELD_CASE, NW_REG_CASE, key, new_case, submit
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import IntegrationWork, LifecycleGate, ReviewTask


def test_create_case_creates_correlation_and_draft_gate(client: TestClient, auth_headers: Any) -> None:
    case = new_case(client, auth_headers("anita.rao"))
    assert case["registration_gate_status"] == "Draft" and "hold_explanation" not in case
    meera = auth_headers("meera.iyer")
    # a creator staff user is not needed: the supplier's case is visible to staff only as participant; use correlation as coordinator
    assert client.get(f"/api/v1/cases/{case['case_id']}/correlation", headers=meera).status_code == 403


def test_create_case_idempotent_replay_and_conflict(client: TestClient, auth_headers: Any) -> None:
    headers = {**auth_headers("anita.rao"), "Idempotency-Key": "same-key-0001"}
    body = {"legal_entity_name": "A", "tax_identifier": "T1", "country_code": "IN"}
    first = client.post("/api/v1/cases", json=body, headers=headers)
    second = client.post("/api/v1/cases", json=body, headers=headers)
    assert first.json()["case_id"] == second.json()["case_id"]
    assert client.post("/api/v1/cases", json={**body, "tax_identifier": "T2"}, headers=headers).status_code == 400
    assert client.post("/api/v1/cases", json=body, headers=auth_headers("anita.rao")).status_code == 422


def test_staff_create_reuses_supplier_organisation(client: TestClient, auth_headers: Any) -> None:
    headers = auth_headers("meera.iyer")
    first = new_case(client, headers, tax="TAX-REUSE", name="Reuse Co")
    second = new_case(client, headers, tax="TAX-REUSE", name="Reuse Co")
    assert first["supplier_org_id"] == second["supplier_org_id"] and first["case_id"] != second["case_id"]
    assert client.get(f"/api/v1/cases/{first['case_id']}/correlation", headers=headers).json()["supplier_reference"].startswith("SUP-")


def test_submit_queues_two_work_rows_and_moves_gate(client: TestClient, auth_headers: Any, db_session: Session) -> None:
    headers = auth_headers("anita.rao")
    case = new_case(client, headers)
    response = submit(client, headers, case["case_id"])
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["gate"]["gate_status"] == "Submitted"
    assert sorted(w["work_type"] for w in body["queued_work"]) == ["mdg_validation_request", "supplier_lifecycle_sync"]
    assert body["submission"]["sequence_number"] == 1
    db_session.expire_all()
    works = db_session.query(IntegrationWork).filter_by(case_id=uuid.UUID(case["case_id"])).all()
    assert {w.work_status for w in works} == {"Succeeded"}  # local doubles ran after commit
    again = submit(client, headers, case["case_id"])
    assert again.status_code == 400  # a second initial submission


def test_submit_replay_returns_same_submission(client: TestClient, auth_headers: Any) -> None:
    headers = auth_headers("anita.rao")
    case = new_case(client, headers)
    idem = {**headers, "Idempotency-Key": "submit-key-001"}
    body = {"legal_entity_name": "Acme", "tax_identifier": "T9", "country_code": "IN"}
    url = f"/api/v1/cases/{case['case_id']}/registration/submissions"
    first, second = client.post(url, json=body, headers=idem), client.post(url, json=body, headers=idem)
    assert first.json()["submission"]["submission_id"] == second.json()["submission"]["submission_id"]
    assert client.get(url, headers=headers).json()["total"] == 1


def test_conflict_holds_gate_and_creates_finance_task(client: TestClient, auth_headers: Any, db_session: Session) -> None:
    headers = auth_headers("anita.rao")
    case = new_case(client, headers)
    assert submit(client, headers, case["case_id"], tax="TAX-CONFLICT-1").status_code == 201
    db_session.expire_all()
    gate = db_session.query(LifecycleGate).filter_by(case_id=uuid.UUID(case["case_id"])).one()
    assert gate.gate_status == "Validation Held" and gate.hold_reason_code == "tax_conflict"
    task = db_session.query(ReviewTask).filter_by(case_id=uuid.UUID(case["case_id"])).one()
    assert task.review_type == "finance_tax_validation" and task.accountable_route == "finance_tax" and task.exception_id is not None
    view = client.get(f"/api/v1/cases/{case['case_id']}", headers=headers).json()
    assert view["case_status"] == "Held" and "hold_explanation" not in view


def test_timeout_holds_as_source_unavailable(client: TestClient, auth_headers: Any, db_session: Session) -> None:
    headers = auth_headers("anita.rao")
    case = new_case(client, headers)
    submit(client, headers, case["case_id"], tax="TAX-TIMEOUT-1")
    db_session.expire_all()
    gate = db_session.query(LifecycleGate).filter_by(case_id=uuid.UUID(case["case_id"])).one()
    assert gate.gate_status == "Validation Held" and gate.hold_reason_code == "source_unavailable"


def test_correction_request_and_resubmission(client: TestClient, auth_headers: Any) -> None:
    supplier, meera = auth_headers("anita.rao"), auth_headers("meera.iyer")
    case_id = str(NW_HELD_CASE)
    bad = client.post(f"/api/v1/cases/{case_id}/registration/correction-requests", headers=meera, json={
        "hold_reason_code": "kyc_resubmit", "required_action_text": "x", "supplier_safe_action_text": "Our internal legal view is needed"})
    assert bad.status_code == 422
    ok = client.post(f"/api/v1/cases/{case_id}/registration/correction-requests", headers=meera, json={
        "hold_reason_code": "kyc_resubmit", "required_action_text": "Resubmit", "supplier_safe_action_text": "Please correct the flagged details."})
    assert ok.status_code == 201 and ok.json()["supplier_visible"] is True
    assert client.post(f"/api/v1/cases/{case_id}/registration/correction-requests", headers=meera, json={
        "hold_reason_code": "kyc_resubmit", "required_action_text": "Resubmit", "supplier_safe_action_text": "Again please."}).status_code == 400
    resub = client.post(f"/api/v1/cases/{case_id}/registration/resubmissions", headers={**supplier, **key()}, json={
        "submission_kind": "correction", "legal_entity_name": "Northwind Precision Components Pvt Ltd", "tax_identifier": "TAX-NW-0001", "country_code": "IN"})
    assert resub.status_code == 201, resub.text
    assert resub.json()["submission"]["sequence_number"] == 2 and resub.json()["submission"]["prior_submission_id"]
    history = client.get(f"/api/v1/cases/{case_id}/registration/submissions", headers=supplier).json()
    assert history["total"] == 2


def test_resubmission_refused_from_submitted(client: TestClient, auth_headers: Any) -> None:
    response = client.post(f"/api/v1/cases/{NW_REG_CASE}/registration/resubmissions", headers={**auth_headers("anita.rao"), **key()}, json={
        "submission_kind": "correction", "legal_entity_name": "N", "tax_identifier": "T", "country_code": "IN"})
    assert response.status_code == 400
