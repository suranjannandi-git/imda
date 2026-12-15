"""Shared helpers for B1 tests: real endpoints, real seed logins."""

from __future__ import annotations

import hashlib
import uuid
from typing import Any

from fastapi.testclient import TestClient

from app.seed_data.b1_builder import uid

NW_REG_CASE = uid("case:nw_reg")
NW_HELD_CASE = uid("case:nw_held")
LAKSHMI_CASE = uid("case:lakshmi")


def key() -> dict[str, str]:
    return {"Idempotency-Key": uuid.uuid4().hex}


def new_case(client: TestClient, headers: dict[str, str], tax: str = "TAX-NEW-1", name: str = "Acme Ltd") -> dict[str, Any]:
    response = client.post("/api/v1/cases", json={"legal_entity_name": name, "tax_identifier": tax, "country_code": "IN"}, headers={**headers, **key()})
    assert response.status_code == 201, response.text
    body: dict[str, Any] = response.json()
    return body


def submit(client: TestClient, headers: dict[str, str], case_id: Any, tax: str = "TAX-NW-0001") -> Any:
    return client.post(
        f"/api/v1/cases/{case_id}/registration/submissions",
        json={"legal_entity_name": "Northwind Precision Components Pvt Ltd", "tax_identifier": tax, "country_code": "IN"},
        headers={**headers, **key()},
    )


def confirm_identifiers(client: TestClient, headers: dict[str, str], case_id: Any) -> None:
    items = client.get(f"/api/v1/cases/{case_id}/information-items?current_only=true", headers=headers).json()["items"]
    for item in items:
        if item["information_state"] in ("supplier_submitted", "proposed"):
            r = client.post(f"/api/v1/cases/{case_id}/information-items/{item['information_id']}/confirm", headers={**headers, **key()})
            assert r.status_code == 201, r.text


def sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()
