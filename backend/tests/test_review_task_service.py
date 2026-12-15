"""ReviewTaskService: assign, disposition role check and idempotency, supplier projection, manual support, creation."""

from __future__ import annotations

from typing import Any

from b3_helpers import BANK_TASK, KYC_TASK, LOGIN_USER, NW_HELD, key
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import AuditEvent, LifecycleGate, ReviewTask

BODY = {"disposition_code": "resolved", "disposition_note": "Reviewed the Pending KYC result"}


def test_disposition_by_wrong_role_is_403(client: TestClient, auth_headers: Any) -> None:
    response = client.post(f"/api/v1/review-tasks/{KYC_TASK}/disposition", json=BODY, headers={**auth_headers("farah.khan"), **key()})
    assert response.status_code == 403


def test_disposition_by_route_role_audits_accountable_outcome(client: TestClient, auth_headers: Any, db_session: Session) -> None:
    gate_before = db_session.query(LifecycleGate).filter_by(case_id=NW_HELD).one().gate_status
    response = client.post(f"/api/v1/review-tasks/{KYC_TASK}/disposition", json=BODY, headers={**auth_headers("kiran.shah"), **key()})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["task_status"] == "Dispositioned" and body["dispositioned_by_user_id"] == str(LOGIN_USER["kiran.shah"])
    db_session.expire_all()
    event = db_session.query(AuditEvent).filter_by(event_type="review_task.dispositioned", entity_id=str(KYC_TASK)).one()
    assert event.outcome_class == "accountable_human_outcome" and event.actor_user_id == LOGIN_USER["kiran.shah"]
    assert db_session.query(LifecycleGate).filter_by(case_id=NW_HELD).one().gate_status == gate_before  # never sets Validated


def test_disposition_requires_idempotency_key_and_replays(client: TestClient, auth_headers: Any) -> None:
    headers = auth_headers("kiran.shah")
    assert client.post(f"/api/v1/review-tasks/{KYC_TASK}/disposition", json=BODY, headers=headers).status_code == 422
    one = {**headers, **key()}
    assert client.post(f"/api/v1/review-tasks/{KYC_TASK}/disposition", json=BODY, headers=one).status_code == 200
    assert client.post(f"/api/v1/review-tasks/{KYC_TASK}/disposition", json=BODY, headers=one).status_code == 200
    assert client.post(f"/api/v1/review-tasks/{KYC_TASK}/disposition", json=BODY, headers={**headers, **key()}).status_code == 400


def test_assign_owner_must_hold_route_role(client: TestClient, auth_headers: Any) -> None:
    headers = auth_headers("meera.iyer")
    bad = client.post(f"/api/v1/review-tasks/{BANK_TASK}/assign", json={"owner_user_id": str(LOGIN_USER["kiran.shah"])}, headers=headers)
    assert bad.status_code == 400
    good = client.post(f"/api/v1/review-tasks/{BANK_TASK}/assign", json={"owner_user_id": str(LOGIN_USER["farah.khan"])}, headers=headers)
    assert good.status_code == 200 and good.json()["task_status"] == "In Progress"
    again = client.post(f"/api/v1/review-tasks/{BANK_TASK}/assign", json={"owner_user_id": str(LOGIN_USER["farah.khan"])}, headers=headers)
    assert again.status_code == 200


def test_supplier_sees_only_projection(client: TestClient, auth_headers: Any) -> None:
    page = client.get("/api/v1/review-tasks", headers=auth_headers("anita.rao")).json()
    assert page["total"] >= 1
    for item in page["items"]:
        assert set(item) == {"task_id", "case_id", "review_type", "task_status", "supplier_safe_action_text", "created_at"}
    texts = [i["supplier_safe_action_text"] for i in page["items"]]
    assert "Please upload a clearer cancelled cheque by 20 Dec 2026." in texts
    assert client.get(f"/api/v1/review-tasks/{KYC_TASK}", headers=auth_headers("anita.rao")).status_code == 404


def test_manual_support_is_idempotent_while_open(client: TestClient, auth_headers: Any, db_session: Session) -> None:
    headers = auth_headers("anita.rao")
    first = client.post(f"/api/v1/cases/{NW_HELD}/manual-support-requests", json={"reason_text": "Cannot upload the cheque"}, headers=headers)
    second = client.post(f"/api/v1/cases/{NW_HELD}/manual-support-requests", json={"reason_text": "Still cannot upload"}, headers=headers)
    assert first.status_code == 201 and second.status_code == 200
    assert first.json()["task_id"] == second.json()["task_id"]
    assert "required_action_text" not in first.json()
    db_session.expire_all()
    assert db_session.query(ReviewTask).filter_by(case_id=NW_HELD, review_type="delivery_followup").filter(
        ReviewTask.required_action_text.like("Manual support request%")).count() == 1


def test_staff_create_task_rules(client: TestClient, auth_headers: Any) -> None:
    headers = auth_headers("meera.iyer")
    bad = client.post(f"/api/v1/cases/{NW_HELD}/review-tasks", headers=headers, json={
        "review_type": "reconciliation_followup", "accountable_route": "operations", "required_action_text": "x", "supplier_visible": True})
    assert bad.status_code == 422
    body = {"review_type": "reconciliation_followup", "accountable_route": "operations", "required_action_text": "Reconcile identifiers"}
    assert client.post(f"/api/v1/cases/{NW_HELD}/review-tasks", headers=headers, json=body).status_code == 201
    assert client.post(f"/api/v1/cases/{NW_HELD}/review-tasks", headers=headers, json=body).status_code == 400
    assert client.post(f"/api/v1/cases/{NW_HELD}/review-tasks", headers=auth_headers("anita.rao"), json=body).status_code == 403
