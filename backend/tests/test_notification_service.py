"""NotificationService: template-only, consent policy, suppression, failed delivery -> follow-up task + exception together."""

from __future__ import annotations

import uuid
from typing import Any

from b3_helpers import LOGIN_USER, NW_HELD, key, ratify_channel_consent
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import ExceptionReconciliation, NotificationDelivery, ReviewTask


def _send(client: TestClient, headers: dict[str, str], channel: str, template: str = "registration_under_review") -> Any:
    return client.post(f"/api/v1/cases/{NW_HELD}/notifications", headers={**headers, **key()},
                       json={"recipient_user_id": str(LOGIN_USER["anita.rao"]), "template_key": template, "channel": channel})


def test_open_consent_sends_portal_inbox_and_suppresses_others(client: TestClient, auth_headers: Any, db_session: Session) -> None:
    headers = auth_headers("meera.iyer")
    inbox, email = _send(client, headers, "portal_inbox"), _send(client, headers, "email")
    assert inbox.status_code == email.status_code == 201
    assert inbox.json()["delivery_status"] == "Queued" or inbox.json()["delivery_status"] == "Delivered"
    assert email.json()["delivery_status"] == "Suppressed" and email.json()["integration_work_id"] is None
    db_session.expire_all()
    row = db_session.get(NotificationDelivery, uuid.UUID(inbox.json()["delivery_id"]))
    assert row is not None and row.delivery_status == "Delivered" and row.return_link_path.endswith("/status")


def test_free_text_and_unknown_template_rejected(client: TestClient, auth_headers: Any) -> None:
    headers = auth_headers("meera.iyer")
    assert _send(client, headers, "portal_inbox", "not_a_template").status_code == 422
    free = client.post(f"/api/v1/cases/{NW_HELD}/notifications", headers={**headers, **key()},
                       json={"recipient_user_id": str(LOGIN_USER["anita.rao"]), "template_key": "registration_under_review", "channel": "portal_inbox",
                             "body": "free text"})
    assert free.status_code == 201 and "body" not in free.json()
    assert client.post(f"/api/v1/cases/{NW_HELD}/notifications", headers=auth_headers("kiran.shah"), json={}).status_code in (403, 422)


def test_failed_sms_creates_followup_task_and_exception(client: TestClient, auth_headers: Any, db_session: Session) -> None:
    ratify_channel_consent(db_session)
    response = _send(client, auth_headers("meera.iyer"), "sms")
    assert response.status_code == 201
    db_session.expire_all()
    delivery = db_session.get(NotificationDelivery, uuid.UUID(response.json()["delivery_id"]))
    assert delivery is not None and delivery.delivery_status == "Failed" and delivery.failure_reason
    task = db_session.get(ReviewTask, delivery.followup_task_id)
    assert task is not None and task.review_type == "delivery_followup" and task.accountable_route == "procurement_operations"
    exc = db_session.get(ExceptionReconciliation, task.exception_id)
    assert exc is not None and exc.exception_type == "delivery_failure" and exc.boundary_type == "notification_provider"
    assert exc.reconciliation_owner_user_id is not None and exc.resolution_status == "Owner Assigned"


def test_idempotent_replay_and_supplier_projection(client: TestClient, auth_headers: Any) -> None:
    headers = {**auth_headers("meera.iyer"), **key()}
    body = {"recipient_user_id": str(LOGIN_USER["anita.rao"]), "template_key": "registration_under_review", "channel": "portal_inbox"}
    one = client.post(f"/api/v1/cases/{NW_HELD}/notifications", headers=headers, json=body)
    two = client.post(f"/api/v1/cases/{NW_HELD}/notifications", headers=headers, json=body)
    assert one.json()["delivery_id"] == two.json()["delivery_id"]
    page = client.get(f"/api/v1/cases/{NW_HELD}/notifications", headers=auth_headers("anita.rao")).json()
    assert page["total"] >= 1
    for item in page["items"]:
        assert set(item) == {"delivery_id", "case_id", "channel", "delivery_status", "subject_text", "body_text", "return_link_path", "queued_at"}
    assert client.post(f"/api/v1/cases/{NW_HELD}/notifications", headers={**auth_headers("anita.rao"), **key()}, json=body).status_code == 403
