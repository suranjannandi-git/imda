"""Reports acceptance (PB-014): five labelled measures, no target claimed."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

BASE = "/api/v1/reports/measures"
KEYS = ["case_flow", "evidence_completeness", "exception_patterns", "handoff_count", "pending_age"]


def test_definitions_present_with_no_target(client: TestClient, auth_headers: Any) -> None:
    body = client.get(BASE, headers=auth_headers("sana.owner")).json()
    assert sorted(d["measure_key"] for d in body) == KEYS
    for d in body:
        assert d["target_status"] == "No approved target" and d["definition_text"] and d["source_entities"] and d["definition_owner"]
        assert "target" not in {k for k in d if k != "target_status"}


@pytest.mark.parametrize("key", KEYS)
def test_each_measure_identifies_definition_and_claims_no_target(client: TestClient, auth_headers: Any, key: str) -> None:
    response = client.get(f"{BASE}/{key}", headers=auth_headers("operations_user" if False else "rahul.menon"))
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["definition"]["measure_key"] == key and body["definition"]["target_status"] == "No approved target"
    assert body["as_of"] and isinstance(body["groups"], list) and body["total_groups"] >= len(body["groups"])
    assert not any("target" in g["label"].lower() for g in body["groups"])
    assert set(body) == {"definition", "as_of", "groups", "total_groups"}


def test_case_flow_counts_seeded_cases(client: TestClient, auth_headers: Any) -> None:
    body = client.get(f"{BASE}/case_flow", headers=auth_headers("sana.owner")).json()
    assert sum(g["value"] for g in body["groups"]) == 5
    assert any(g["label"] == "Held / Validation Held" for g in body["groups"])


def test_pending_age_and_handoffs_and_exceptions_from_seed(client: TestClient, auth_headers: Any) -> None:
    owner = auth_headers("sana.owner")
    age = client.get(f"{BASE}/pending_age", headers=owner).json()["groups"]
    assert any(g["label"].startswith("task: compliance_risk_kyc_pending") and g["unit"] == "hours" and g["value"] > 0 for g in age)
    handoff = {g["label"]: g["value"] for g in client.get(f"{BASE}/handoff_count", headers=owner).json()["groups"]}
    assert handoff["compliance_risk"] >= 1 and handoff["finance_tax"] >= 1
    patterns = client.get(f"{BASE}/exception_patterns", headers=owner).json()["groups"]
    assert any(g["label"].startswith("conflict / mdg_vendor_master") for g in patterns)


def test_evidence_completeness_is_a_share(client: TestClient, auth_headers: Any) -> None:
    groups = {g["label"]: g for g in client.get(f"{BASE}/evidence_completeness", headers=auth_headers("sana.owner")).json()["groups"]}
    assert groups["Required fields satisfied"]["unit"] == "percent" and 0 <= groups["Required fields satisfied"]["value"] <= 100
    assert groups["Cases counted"]["value"] == 5


def test_pagination_and_as_of(client: TestClient, auth_headers: Any) -> None:
    owner = auth_headers("sana.owner")
    page = client.get(f"{BASE}/case_flow?limit=1&offset=1", headers=owner).json()
    assert len(page["groups"]) == 1 and page["total_groups"] > 1
    assert client.get(f"{BASE}/case_flow?limit=201", headers=owner).status_code == 422
    early = client.get(f"{BASE}/case_flow?as_of=2020-01-01T00:00:00Z", headers=owner).json()
    assert early["groups"] == [] and early["as_of"].startswith("2020-01-01")


def test_roles_and_unknown_measure(client: TestClient, auth_headers: Any) -> None:
    for login in ("anita.rao", "kiran.shah", "farah.khan"):
        assert client.get(BASE, headers=auth_headers(login)).status_code == 403
        assert client.get(f"{BASE}/case_flow", headers=auth_headers(login)).status_code == 403
    for login in ("rahul.menon", "meera.iyer", "arjun.audit", "sana.owner"):
        assert client.get(BASE, headers=auth_headers(login)).status_code == 200
    assert client.get(f"{BASE}/revenue", headers=auth_headers("sana.owner")).status_code == 422
    assert client.get(BASE).status_code == 401


def test_coordinator_report_is_scoped_to_own_cases(client: TestClient, auth_headers: Any) -> None:
    mine = client.get(f"{BASE}/case_flow", headers=auth_headers("meera.iyer")).json()
    wide = client.get(f"{BASE}/case_flow", headers=auth_headers("sana.owner")).json()
    assert sum(g["value"] for g in mine["groups"]) <= sum(g["value"] for g in wide["groups"])
