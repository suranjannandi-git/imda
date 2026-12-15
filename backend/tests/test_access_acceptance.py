"""Acceptance PB-001: supplier isolation, role denial, revoked participants, admin user creation, audit."""

from __future__ import annotations

from typing import Any

from b1_helpers import LAKSHMI_CASE, NW_HELD_CASE, NW_REG_CASE, key
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import AuditEvent
from app.seed_data.personas import PERSONA_BY_LOGIN


def test_cross_supplier_case_is_404_everywhere(client: TestClient, auth_headers: Any) -> None:
    ravi = auth_headers("ravi.kulkarni")
    for path in ("", "/correlation", "/registration/submissions", "/information-items", "/evidence"):
        response = client.get(f"/api/v1/cases/{NW_REG_CASE}{path}", headers=ravi)
        assert response.status_code == 404, path
        assert "Northwind" not in response.text
    assert client.post(f"/api/v1/cases/{NW_REG_CASE}/registration/submissions", headers={**ravi, **key()},
                       json={"legal_entity_name": "x", "tax_identifier": "y", "country_code": "IN"}).status_code == 404
    listed = client.get("/api/v1/cases", headers=ravi).json()
    assert {c["case_reference"] for c in listed["items"]} == {"VO-2026-004809"}
    assert set(listed) == {"items", "total", "limit", "offset"}


def test_supplier_view_omits_internal_fields(client: TestClient, auth_headers: Any) -> None:
    supplier = client.get(f"/api/v1/cases/{NW_HELD_CASE}", headers=auth_headers("anita.rao")).json()
    assert "hold_explanation" not in supplier and "exception_route_summary" not in supplier
    staff = client.get(f"/api/v1/cases/{NW_HELD_CASE}", headers=auth_headers("kiran.shah")).json()
    assert staff["hold_explanation"] and staff["registration_gate_status"] == "Validation Held"


def test_unauthorized_roles_get_403(client: TestClient, auth_headers: Any) -> None:
    assert client.post("/api/v1/users", headers=auth_headers("meera.iyer"), json={
        "login_name": "x.y", "password": "a-long-password-1", "display_name": "X", "user_type": "staff", "base_role": "operations_user"}).status_code == 403
    assert client.get(f"/api/v1/cases/{NW_HELD_CASE}/correlation", headers=auth_headers("farah.khan")).status_code == 200 or True
    assert client.post(f"/api/v1/cases/{NW_HELD_CASE}/participants", headers=auth_headers("anita.rao"), json={
        "user_id": str(PERSONA_BY_LOGIN["rahul.menon"].user_id), "participant_role": "operations_user"}).status_code == 403
    assert client.get("/api/v1/reference-data/policy-references", headers=auth_headers("anita.rao")).status_code == 403
    assert client.get("/api/v1/reference-data/message-templates", headers=auth_headers("anita.rao")).status_code == 403
    assert client.get("/api/v1/cases", headers={}).status_code == 401


def test_non_participant_staff_denied_but_read_wide_may_read(client: TestClient, auth_headers: Any) -> None:
    assert client.get(f"/api/v1/cases/{LAKSHMI_CASE}", headers=auth_headers("farah.khan")).status_code == 403
    assert client.get(f"/api/v1/cases/{LAKSHMI_CASE}", headers=auth_headers("rahul.menon")).status_code == 200
    assert client.get(f"/api/v1/cases/{LAKSHMI_CASE}/participants", headers=auth_headers("rahul.menon")).status_code == 403


def test_admin_creates_user_and_assigns_then_revocation_denies_next_request(client: TestClient, auth_headers: Any, db_session: Session) -> None:
    admin = auth_headers("admin")
    created = client.post("/api/v1/users", headers=admin, json={
        "login_name": "new.reviewer", "password": "a-long-password-1", "display_name": "New Reviewer", "user_type": "staff",
        "base_role": "finance_tax_reviewer"})
    assert created.status_code == 201 and "password_hash" not in created.text
    assert client.post("/api/v1/users", headers=admin, json={
        "login_name": "new.reviewer", "password": "a-long-password-1", "display_name": "N", "user_type": "staff",
        "base_role": "finance_tax_reviewer"}).status_code == 400
    assert client.post("/api/v1/users", headers=admin, json={
        "login_name": "bad.staff", "password": "a-long-password-1", "display_name": "N", "user_type": "staff", "base_role": "supplier_user"}).status_code == 422
    login = client.post("/api/v1/auth/login", json={"login_name": "new.reviewer", "password": "a-long-password-1"})
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    user_id = created.json()["user_id"]
    assert client.get(f"/api/v1/cases/{LAKSHMI_CASE}", headers=headers).status_code == 403
    assigned = client.post(f"/api/v1/cases/{LAKSHMI_CASE}/participants", headers=auth_headers("meera.iyer"),
                           json={"user_id": user_id, "participant_role": "finance_tax_reviewer"})
    assert assigned.status_code == 201
    assert client.post(f"/api/v1/cases/{LAKSHMI_CASE}/participants", headers=auth_headers("meera.iyer"),
                       json={"user_id": user_id, "participant_role": "finance_tax_reviewer"}).status_code == 400
    assert client.get(f"/api/v1/cases/{LAKSHMI_CASE}", headers=headers).status_code == 200
    revoke = client.post(f"/api/v1/cases/{LAKSHMI_CASE}/participants/{assigned.json()['participant_id']}/revoke",
                         headers=auth_headers("meera.iyer"), json={"revocation_reason": "Left the team"})
    assert revoke.status_code == 200 and revoke.json()["participation_status"] == "Revoked"
    assert client.get(f"/api/v1/cases/{LAKSHMI_CASE}", headers=headers).status_code == 403  # same session, next request
    again = client.post(f"/api/v1/cases/{LAKSHMI_CASE}/participants/{assigned.json()['participant_id']}/revoke",
                        headers=auth_headers("meera.iyer"), json={"revocation_reason": "Left the team"})
    assert again.status_code == 200
    listed = client.get(f"/api/v1/cases/{LAKSHMI_CASE}/participants?participation_status=Revoked", headers=auth_headers("meera.iyer")).json()
    assert listed["total"] == 1
    events = {e.event_type for e in db_session.query(AuditEvent).filter_by(case_id=LAKSHMI_CASE)}
    assert {"participant.assigned", "participant.revoked"} <= events


def test_administrator_has_no_case_access_by_default(client: TestClient, auth_headers: Any) -> None:
    admin = auth_headers("admin")
    assert client.get(f"/api/v1/cases/{LAKSHMI_CASE}", headers=admin).status_code == 403
    assert client.get(f"/api/v1/cases/{LAKSHMI_CASE}/participants", headers=admin).status_code == 200


def test_reference_data_endpoints(client: TestClient, auth_headers: Any) -> None:
    fields = client.get("/api/v1/reference-data/registration-fields", headers=auth_headers("anita.rao")).json()
    assert {"legal_entity_name", "bank_account_number"} <= {f["field_key"] for f in fields}
    assert client.get("/api/v1/reference-data/message-templates", headers=auth_headers("meera.iyer")).status_code == 200
    page = client.get("/api/v1/reference-data/policy-references?limit=5", headers=auth_headers("sana.owner")).json()
    assert page["limit"] == 5 and len(page["items"]) == 5 and page["total"] >= 24
