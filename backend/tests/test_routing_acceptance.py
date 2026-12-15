"""PB-013: a due accountable action is a case-correlated task naming gate, owner and action; failures record path and fallback."""

from __future__ import annotations

from typing import Any

from b3_helpers import HARBOR, LOGIN_USER, NW_HELD, ids
from fastapi.testclient import TestClient


def test_seeded_tasks_identify_gate_owner_and_action(client: TestClient, auth_headers: Any) -> None:
    items = client.get("/api/v1/review-tasks", headers=auth_headers("rahul.menon"), params={"case_id": str(NW_HELD)}).json()["items"]
    texts = {i["required_action_text"] for i in items}
    assert {"Review Pending KYC result", "Bank account holder name unreadable on cheque", "Supplier correction request",
            "Notification follow-up (SMS not delivered)"} <= texts
    for item in items:
        assert item["case_id"] == str(NW_HELD) and item["gate_id"] and item["correlation_id"] and item["required_action_text"]
    by_text = {i["required_action_text"]: i for i in items}
    assert by_text["Review Pending KYC result"]["accountable_route"] == "compliance_risk"
    assert by_text["Review Pending KYC result"]["owner_user_id"] == str(LOGIN_USER["kiran.shah"])
    assert by_text["Bank account holder name unreadable on cheque"]["accountable_route"] == "finance_tax"
    assert by_text["Notification follow-up (SMS not delivered)"]["accountable_route"] == "procurement_operations"
    supplier = by_text["Supplier correction request"]
    assert supplier["supplier_visible"] and "20 Dec 2026" in supplier["supplier_safe_action_text"]


def test_reviewer_list_is_role_scoped(client: TestClient, auth_headers: Any) -> None:
    kiran = client.get("/api/v1/review-tasks", headers=auth_headers("kiran.shah")).json()
    assert kiran["total"] >= 1 and {i["accountable_route"] for i in kiran["items"]} == {"compliance_risk"}
    farah = client.get("/api/v1/review-tasks", headers=auth_headers("farah.khan")).json()
    assert {i["accountable_route"] for i in farah["items"]} == {"finance_tax"}
    assert client.get("/api/v1/review-tasks", params={"limit": 0}, headers=auth_headers("rahul.menon")).status_code == 422


def test_coordinator_reads_every_task_on_cases_they_participate_in(client: TestClient, auth_headers: Any) -> None:
    meera = client.get("/api/v1/review-tasks", headers=auth_headers("meera.iyer"), params={"case_id": str(NW_HELD)}).json()
    assert {i["accountable_route"] for i in meera["items"]} >= {"compliance_risk", "finance_tax", "supplier", "procurement_operations"}
    task_id = next(i["task_id"] for i in meera["items"] if i["accountable_route"] == "compliance_risk")
    assert client.get(f"/api/v1/review-tasks/{task_id}", headers=auth_headers("meera.iyer")).status_code == 200


def test_unavailable_integration_records_path_owner_and_fallback(client: TestClient, auth_headers: Any) -> None:
    items = client.get("/api/v1/exceptions", headers=auth_headers("rahul.menon"), params={"case_id": str(HARBOR)}).json()["items"]
    assert len(items) == 1
    exc = items[0]
    assert exc["exception_type"] == "timeout" and exc["boundary_type"] == "mdg_vendor_master" and exc["correlation_id"]
    assert exc["reconciliation_owner_user_id"] and exc["reconciliation_path"] and exc["manual_fallback_reference"]
    assert exc["resolution_status"] == "Manual Fallback Active" and exc["owner_assigned_at"]
    work = client.get("/api/v1/integration-work", headers=auth_headers("rahul.menon"),
                      params={"case_id": str(HARBOR), "work_type": "mdg_validation_request"}).json()["items"][0]
    assert work["work_status"] == "Manual Fallback" and work["is_idempotent"] is False and work["response_received_at"] is None
    assert ids([work], "case_id") == {str(HARBOR)}
