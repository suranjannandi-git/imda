"""Audit acceptance (PB-014): evidence history, append-only, scoped access."""

from __future__ import annotations

from typing import Any

from b2_helpers import NW_HELD_CASE, permit_sources, request_kyc, submitted_case
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

BASE = "/api/v1/audit-events"


def test_held_case_trail_has_seven_chronological_entries(client: TestClient, auth_headers: Any) -> None:
    page = client.get(f"{BASE}?case_id={NW_HELD_CASE}", headers=auth_headers("arjun.audit")).json()
    items = page["items"]
    assert page["total"] == len(items) == 7
    times = [i["occurred_at"] for i in items]
    assert times == sorted(times)
    classes = [i["outcome_class"] for i in items]
    assert classes.count("agent_assistance") == 4 and classes.count("accountable_human_outcome") == 1 and classes.count("system_event") == 2
    assert [i["agent_type"] for i in items if i["actor_type"] == "agent"] == ["prefill", "kyc", "orchestrator", "orchestrator"]
    kyc = next(i for i in items if i["event_type"] == "kyc.outcome_recorded")
    assert kyc["resulting_status"] == "Pending" and kyc["source_reference"] and kyc["occurred_at"].startswith("2026-12-13T09:41")
    held = next(i for i in items if i["event_type"] == "orchestrator.route_task")
    assert held["prior_status"] == "Submitted" and held["resulting_status"] == "Validation Held"


def test_every_entry_identifies_case_actor_source_time_and_state(client: TestClient, auth_headers: Any) -> None:
    for item in client.get(f"{BASE}?case_id={NW_HELD_CASE}", headers=auth_headers("sana.owner")).json()["items"]:
        assert item["case_id"] == str(NW_HELD_CASE) and item["actor_type"] and item["occurred_at"] and item["outcome_class"]
        assert item["source_reference"] and item["correlation_id"]


def test_state_changes_write_audit_rows(client: TestClient, db_session: Session, auth_headers: Any) -> None:
    permit_sources(db_session)
    case_id = submitted_case(client, db_session, auth_headers("anita.rao"), "KYC-PENDING")
    request_kyc(client, auth_headers("meera.iyer"), case_id)
    events = client.get(f"{BASE}?case_id={case_id}&limit=200", headers=auth_headers("sana.owner")).json()["items"]
    types = {e["event_type"] for e in events}
    assert {"case.created", "registration.submitted", "kyc.requested", "kyc.outcome_recorded", "review_task.created", "registration.held"} <= types
    held = next(e for e in events if e["event_type"] == "registration.held")
    assert held["prior_status"] == "Submitted" and held["resulting_status"] == "Validation Held"
    outcome = next(e for e in events if e["event_type"] == "kyc.outcome_recorded")
    assert outcome["outcome_class"] == "agent_assistance" and outcome["actor_type"] == "agent"


def test_filters(client: TestClient, auth_headers: Any) -> None:
    headers = auth_headers("sana.owner")
    only = client.get(f"{BASE}?case_id={NW_HELD_CASE}&outcome_class=accountable_human_outcome", headers=headers).json()
    assert only["total"] == 1 and only["items"][0]["actor_user_id"]
    assert client.get(f"{BASE}?case_id={NW_HELD_CASE}&entity_type=agent_action", headers=headers).json()["total"] == 3
    assert client.get(f"{BASE}?outcome_class=nonsense", headers=headers).status_code == 422
    window = client.get(f"{BASE}?case_id={NW_HELD_CASE}&occurred_from=2026-12-13T09:40:00Z&occurred_to=2026-12-13T09:43:00Z", headers=headers).json()
    assert window["total"] == 2


def test_pagination_has_limit_and_offset(client: TestClient, auth_headers: Any) -> None:
    headers = auth_headers("arjun.audit")
    page = client.get(f"{BASE}?case_id={NW_HELD_CASE}&limit=3&offset=2", headers=headers).json()
    assert page["limit"] == 3 and page["offset"] == 2 and len(page["items"]) == 3 and page["total"] == 7
    assert client.get(f"{BASE}?limit=500", headers=headers).status_code == 422
    assert client.get(f"{BASE}", headers=headers).json()["limit"] == 50


def test_no_update_or_delete_route_for_audit(client: TestClient, auth_headers: Any) -> None:
    headers = auth_headers("sana.owner")
    first = client.get(f"{BASE}?limit=1", headers=headers).json()["items"][0]["audit_event_id"]
    for method in ("post", "put", "patch", "delete"):
        for path in (BASE, f"{BASE}/{first}"):
            assert getattr(client, method)(path, headers=headers).status_code in (404, 405)


def test_suppliers_and_unrelated_staff_see_no_audit(client: TestClient, auth_headers: Any) -> None:
    for login in ("anita.rao", "ravi.kulkarni", "farah.khan", "kiran.shah", "admin"):
        assert client.get(BASE, headers=auth_headers(login)).status_code == 403
        assert client.get(f"{BASE}/1", headers=auth_headers(login)).status_code == 403
    assert client.get(BASE).status_code == 401


def test_procurement_coordinator_sees_only_own_cases(client: TestClient, db_session: Session, auth_headers: Any) -> None:
    meera = auth_headers("meera.iyer")
    page = client.get(f"{BASE}?limit=200", headers=meera).json()
    wide = client.get(f"{BASE}?limit=200", headers=auth_headers("sana.owner")).json()
    case_ids = {i["case_id"] for i in page["items"]}
    assert None not in case_ids and str(NW_HELD_CASE) in case_ids and page["total"] < wide["total"]
    other = client.get(f"{BASE}?limit=200&case_id=00000000-0000-0000-0000-00000000dead", headers=meera).json()
    assert other["total"] == 0


def test_single_event_roles_and_not_found(client: TestClient, auth_headers: Any) -> None:
    first = client.get(f"{BASE}?limit=1", headers=auth_headers("arjun.audit")).json()["items"][0]
    assert client.get(f"{BASE}/{first['audit_event_id']}", headers=auth_headers("arjun.audit")).json() == first
    assert client.get(f"{BASE}/999999", headers=auth_headers("sana.owner")).status_code == 404
    assert client.get(f"{BASE}/{first['audit_event_id']}", headers=auth_headers("meera.iyer")).status_code == 403


def test_system_owner_can_locate_boundary_failure_evidence(client: TestClient, db_session: Session, auth_headers: Any) -> None:
    permit_sources(db_session)
    case_id = submitted_case(client, db_session, auth_headers("anita.rao"), "KYC-UNAVAILABLE")
    request_kyc(client, auth_headers("meera.iyer"), case_id)
    events = client.get(f"{BASE}?case_id={case_id}&limit=200", headers=auth_headers("sana.owner")).json()["items"]
    failed = [e for e in events if e["event_type"] in ("integration.timed_out", "integration.failed", "exception.raised", "kyc.source_failed")]
    assert {e["event_type"] for e in failed} >= {"exception.raised", "kyc.source_failed"}
    exc = next(e for e in events if e["event_type"] == "exception.raised")
    assert exc["correlation_id"] and exc["override_or_escalation"] and exc["entity_id"]
    same_corr = client.get(f"{BASE}?correlation_id={exc['correlation_id']}", headers=auth_headers("sana.owner")).json()
    assert same_corr["total"] >= 1
