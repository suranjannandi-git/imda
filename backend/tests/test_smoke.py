"""Smoke: the app boots, health is up, and the shared login helper works with real seed credentials."""

from __future__ import annotations

from conftest import login
from fastapi.testclient import TestClient


def test_health_liveness(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_health_readiness(client: TestClient) -> None:
    response = client.get("/health/ready")
    assert response.status_code == 200


def test_login_through_helper(client: TestClient) -> None:
    body = login(client, "meera.iyer")
    assert body["token_type"] == "bearer"
    assert body["user"]["base_role"] == "procurement_coordinator"
    assert "password_hash" not in body["user"]


def test_every_persona_can_log_in(client: TestClient) -> None:
    from app.seed_data.personas import PERSONAS

    for persona in PERSONAS:
        assert login(client, persona.login_name)["user"]["login_name"] == persona.login_name


def test_routes_are_mounted_once_with_prefix(client: TestClient) -> None:
    paths = list(client.get("/openapi.json").json()["paths"])
    assert paths.count("/api/v1/auth/login") == 1
    assert paths.count("/api/v1/auth/logout") == 1
    assert "/health" in paths and "/health/ready" in paths
    assert not any(p.startswith("/api/v1/api") or p.startswith("/api/v1/v1") for p in paths)
