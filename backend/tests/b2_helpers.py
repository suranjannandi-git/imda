"""Shared helpers for B2 tests: real endpoints, real seed logins, a case whose KYC double result is chosen by the entity name."""

from __future__ import annotations

import uuid
from typing import Any

from b1_helpers import key, new_case
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import CaseParticipant, PolicyReference
from app.schemas.auth_schemas import CurrentUser
from app.seed_data.b1_builder import uid, user_id

NW_HELD_CASE = uid("case:nw_held")


def permit_sources(db: Session) -> None:
    """Ratify kyc.source_permissions so the double is queried (the seed leaves it an open decision)."""
    row = db.get(PolicyReference, "kyc.source_permissions")
    assert row is not None
    row.value_status = "Ratified"
    row.value_text = "Official identity source, for registration KYC only"
    db.commit()


def add_participant(db: Session, case_id: Any, login: str, role: str) -> None:
    db.add(CaseParticipant(case_id=case_id, user_id=user_id(login), participant_role=role, assigned_by_user_id=user_id("meera.iyer")))
    db.commit()


def submitted_case(client: TestClient, db: Session, headers: dict[str, str], marker: str = "", tax: str = "TAX-KYC-1") -> str:
    """Supplier (anita.rao) creates and submits a case; staff participants are attached. Returns the case id."""
    case = new_case(client, headers, tax=tax, name=f"Northwind {marker}".strip())
    case_id = case["case_id"]
    response = client.post(
        f"/api/v1/cases/{case_id}/registration/submissions",
        json={"legal_entity_name": f"Northwind {marker}".strip(), "tax_identifier": tax, "country_code": "IN"},
        headers={**headers, **key()},
    )
    assert response.status_code == 201, response.text
    for login, role in (("meera.iyer", "procurement_coordinator"), ("kiran.shah", "compliance_risk_reviewer"), ("sana.owner", "system_owner")):
        add_participant(db, uuid.UUID(case_id), login, role)
    db.expire_all()
    return str(case_id)


def request_kyc(client: TestClient, headers: dict[str, str], case_id: str) -> Any:
    return client.post(f"/api/v1/cases/{case_id}/kyc-checks", headers={**headers, **key()})


def kyc_checks(client: TestClient, headers: dict[str, str], case_id: str) -> list[dict[str, Any]]:
    response = client.get(f"/api/v1/cases/{case_id}/kyc-checks", headers=headers)
    assert response.status_code == 200, response.text
    items: list[dict[str, Any]] = response.json()["items"]
    return items


def gate_status(client: TestClient, headers: dict[str, str], case_id: str) -> str:
    body = client.get(f"/api/v1/cases/{case_id}", headers=headers).json()
    return str(body["registration_gate_status"])


def current_user(login: str, role: str) -> CurrentUser:
    return CurrentUser(user_id=user_id(login), login_name=login, display_name=login, base_role=role,
                       correlation_id=uuid.uuid4().hex, session_id=uuid.uuid4())
