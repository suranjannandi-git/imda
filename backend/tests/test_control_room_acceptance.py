"""Control room: derived metadata only, filters, pagination, role limits."""

from __future__ import annotations

import datetime as dt
from typing import Any

from b3_helpers import BRIGHTLINE, HARBOR, LAKSHMI, LOGIN_USER, NW_HELD
from fastapi.testclient import TestClient

ALLOWED = {"case_id", "case_reference", "supplier_reference", "supplier_name", "case_status", "current_stage", "registration_gate_status",
           "hold_reason_code", "next_action_text", "pending_owner_user_id", "pending_owner_role", "open_task_count", "open_exception_count",
           "oldest_open_item_raised_at", "updated_at"}


def _page(client: TestClient, headers: dict[str, str], **params: Any) -> dict[str, Any]:
    response = client.get("/api/v1/control-room/cases", headers=headers, params=params)
    assert response.status_code == 200, response.text
    body: dict[str, Any] = response.json()
    return body


def test_lists_four_cases_with_wireframe_ages(client: TestClient, auth_headers: Any) -> None:
    page = _page(client, auth_headers("rahul.menon"))
    assert set(page) == {"items", "total", "limit", "offset"} and page["total"] == 4
    now = dt.datetime.now(dt.UTC)
    ages = {i["case_reference"]: now - dt.datetime.fromisoformat(i["oldest_open_item_raised_at"]).astimezone(dt.UTC) for i in page["items"]}
    expect = {"VO-2026-004817": dt.timedelta(hours=2), "VO-2026-004809": dt.timedelta(days=1, hours=4),
              "VO-2026-004802": dt.timedelta(days=3), "VO-2026-004795": dt.timedelta(hours=6)}
    for ref, age in expect.items():
        assert abs(ages[ref] - age) < dt.timedelta(minutes=30), (ref, ages[ref])


def test_omits_sensitive_fields(client: TestClient, auth_headers: Any) -> None:
    response = client.get("/api/v1/control-room/cases", headers=auth_headers("rahul.menon"))
    for item in response.json()["items"]:
        assert set(item) == ALLOWED
    raw = response.text
    for secret in ("TAX-NW-0001", "hold_explanation", "exception_route_summary", "tax_identifier", "XXXXXX4821", "value_text"):
        assert secret not in raw


def test_filters_and_pagination(client: TestClient, auth_headers: Any) -> None:
    headers = auth_headers("rahul.menon")
    first = _page(client, headers, limit=2, offset=0)
    second = _page(client, headers, limit=2, offset=2)
    assert len(first["items"]) == 2 and len(second["items"]) == 2 and first["total"] == 4
    assert {i["case_id"] for i in first["items"]}.isdisjoint({i["case_id"] for i in second["items"]})
    held = _page(client, headers, hold_reason_code="kyc_pending")
    assert [i["case_id"] for i in held["items"]] == [str(NW_HELD)] and held["items"][0]["open_task_count"] == 4
    exc = _page(client, headers, has_open_exception=True)
    assert {i["case_id"] for i in exc["items"]} == {str(NW_HELD), str(LAKSHMI), str(BRIGHTLINE), str(HARBOR)}
    owner = _page(client, headers, pending_owner_user_id=str(LOGIN_USER["sana.owner"]))
    assert {i["case_id"] for i in owner["items"]} <= {str(HARBOR)}
    assert _page(client, headers, case_status="Withdrawn")["total"] == 0


def test_role_limits(client: TestClient, auth_headers: Any) -> None:
    assert client.get("/api/v1/control-room/cases", headers=auth_headers("anita.rao")).status_code == 403
    assert client.get("/api/v1/control-room/cases", headers=auth_headers("farah.khan")).status_code == 403
    assert client.get("/api/v1/control-room/cases").status_code == 401
    assert client.get("/api/v1/control-room/cases", headers=auth_headers("rahul.menon"), params={"limit": 500}).status_code == 422
    assert _page(client, auth_headers("meera.iyer"))["total"] == 4
