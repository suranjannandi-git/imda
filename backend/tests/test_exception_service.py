"""ExceptionService: resolver type guard, owner assignment within target, fallback, retry guard, system_owner fallback queue."""

from __future__ import annotations

from typing import Any

from b3_helpers import HARBOR, LOGIN_USER, MDG_EXCEPTION, NW_HELD
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import ExceptionReconciliation, IntegrationWork
from app.services.routing import OWNER_TARGET

RAISE = {"exception_type": "unavailable", "failure_class": "dependency", "accountable_queue": "finance_tax",
         "reconciliation_path": "Finance/tax reviewer reconciles"}


def test_resolver_type_guard(client: TestClient, auth_headers: Any) -> None:
    headers = auth_headers("sana.owner")
    for bad in ("agent", "system"):
        r = client.post(f"/api/v1/exceptions/{MDG_EXCEPTION}/resolve", headers=headers, json={"resolution_summary": "x", "resolved_by_type": bad})
        assert r.status_code == 422
    ok = client.post(f"/api/v1/exceptions/{MDG_EXCEPTION}/resolve", headers=headers,
                     json={"resolution_summary": "Vendor Master Operations confirmed", "resolved_by_type": "retained_system"})
    assert ok.status_code == 200 and ok.json()["resolved_by_type"] == "retained_system" and ok.json()["resolution_status"] == "Resolved"
    again = client.post(f"/api/v1/exceptions/{MDG_EXCEPTION}/resolve", headers=headers,
                        json={"resolution_summary": "again", "resolved_by_type": "human"})
    assert again.status_code == 200 and again.json()["resolved_by_type"] == "retained_system"


def test_raise_assigns_owner_within_target_and_dedupes(client: TestClient, auth_headers: Any, db_session: Session) -> None:
    headers = auth_headers("meera.iyer")
    response = client.post("/api/v1/exceptions", headers=headers, json={"case_id": str(NW_HELD), **RAISE})
    assert response.status_code == 201, response.text
    row = db_session.get(ExceptionReconciliation, __import__("uuid").UUID(response.json()["exception_id"]))
    assert row is not None and row.reconciliation_owner_user_id == LOGIN_USER["farah.khan"]
    assert row.owner_assigned_at is not None and row.owner_assigned_at - row.raised_at <= OWNER_TARGET
    work = db_session.query(IntegrationWork).filter_by(case_id=HARBOR, work_type="mdg_validation_request").one()
    dup = {"case_id": str(HARBOR), "integration_work_id": str(work.integration_work_id), "exception_type": "timeout",
           "failure_class": "dependency", "accountable_queue": "system_owner", "reconciliation_path": "again"}
    assert client.post("/api/v1/exceptions", headers=auth_headers("sana.owner"), json=dup).status_code == 400


def test_no_resolvable_owner_goes_to_system_owner_queue(client: TestClient, auth_headers: Any) -> None:
    body = {"case_id": str(HARBOR), **{**RAISE, "accountable_queue": "compliance_risk"}}
    response = client.post("/api/v1/exceptions", headers=auth_headers("sana.owner"), json=body)
    assert response.status_code == 201
    assert response.json()["accountable_queue"] == "system_owner" and response.json()["reconciliation_owner_user_id"] == str(LOGIN_USER["sana.owner"])


def test_assign_owner_within_target_queue(client: TestClient, auth_headers: Any) -> None:
    headers = auth_headers("rahul.menon")
    bad = client.post(f"/api/v1/exceptions/{MDG_EXCEPTION}/assign-owner", headers=headers,
                      json={"reconciliation_owner_user_id": str(LOGIN_USER["farah.khan"])})
    assert bad.status_code == 400
    ok = client.post(f"/api/v1/exceptions/{MDG_EXCEPTION}/assign-owner", headers=headers,
                     json={"reconciliation_owner_user_id": str(LOGIN_USER["rahul.menon"])})
    assert ok.status_code == 400  # operations user is not a system_owner-queue role
    ok2 = client.post(f"/api/v1/exceptions/{MDG_EXCEPTION}/assign-owner", headers=auth_headers("sana.owner"),
                      json={"reconciliation_owner_user_id": str(LOGIN_USER["sana.owner"])})
    assert ok2.status_code == 200


def test_manual_fallback_is_idempotent_and_roles_checked(client: TestClient, auth_headers: Any) -> None:
    body = {"manual_fallback_reference": "Vendor Master Operations checks the supplier master"}
    assert client.post(f"/api/v1/exceptions/{MDG_EXCEPTION}/manual-fallback", headers=auth_headers("anita.rao"), json=body).status_code == 403
    one = client.post(f"/api/v1/exceptions/{MDG_EXCEPTION}/manual-fallback", headers=auth_headers("rahul.menon"), json=body)
    two = client.post(f"/api/v1/exceptions/{MDG_EXCEPTION}/manual-fallback", headers=auth_headers("rahul.menon"), json=body)
    assert one.status_code == two.status_code == 200 and one.json()["resolution_status"] == "Manual Fallback Active"


def test_retry_without_parameters_is_400(client: TestClient, auth_headers: Any, db_session: Session) -> None:
    work = db_session.query(IntegrationWork).filter_by(case_id=HARBOR, work_type="mdg_validation_request").one()
    r = client.post(f"/api/v1/integration-work/{work.integration_work_id}/retry", headers=auth_headers("rahul.menon"))
    assert r.status_code == 400
    assert client.post(f"/api/v1/integration-work/{work.integration_work_id}/retry", headers=auth_headers("meera.iyer")).status_code == 403
    listing = client.get("/api/v1/integration-work", headers=auth_headers("rahul.menon"), params={"case_id": str(HARBOR)}).json()
    assert set(listing) == {"items", "total", "limit", "offset"} and listing["total"] >= 2
    assert client.get(f"/api/v1/integration-work/{work.integration_work_id}", headers=auth_headers("rahul.menon")).status_code == 200


def test_finance_reviewer_sees_only_own_queue(client: TestClient, auth_headers: Any) -> None:
    items = client.get("/api/v1/exceptions", headers=auth_headers("farah.khan")).json()["items"]
    assert items and {i["accountable_queue"] for i in items} == {"finance_tax"}
    assert client.get(f"/api/v1/exceptions/{MDG_EXCEPTION}", headers=auth_headers("farah.khan")).status_code == 403
    assert client.get("/api/v1/exceptions", headers=auth_headers("anita.rao")).status_code == 403
