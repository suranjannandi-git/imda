"""ITSM: ticket state is evidence only; Closed leaves every gate unchanged; failures create exception and fallback."""

from __future__ import annotations

import uuid
from typing import Any

from b3_helpers import HARBOR, NW_HELD, key
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import CaseCorrelation, ExceptionReconciliation, ItsmLink, LifecycleGate, OnboardingCase


def _gates(db: Session) -> list[tuple[str, str, str | None]]:
    db.expire_all()
    return sorted((str(g.case_id), g.gate_status, g.hold_reason_code) for g in db.query(LifecycleGate).all())


def test_seeded_link_lists_for_case(client: TestClient, auth_headers: Any) -> None:
    links = client.get(f"/api/v1/cases/{NW_HELD}/itsm-links", headers=auth_headers("meera.iyer")).json()
    assert [(i["ticket_reference"], i["ticket_state"], i["is_ticket_status_only"]) for i in links] == [("ITSM-INC-120934", "Open", True)]
    assert client.get(f"/api/v1/cases/{NW_HELD}/itsm-links", headers=auth_headers("anita.rao")).status_code == 403


def test_closed_ticket_leaves_every_gate_unchanged(client: TestClient, auth_headers: Any, db_session: Session) -> None:
    before = _gates(db_session)
    case_before = db_session.get(OnboardingCase, NW_HELD).case_status  # type: ignore[union-attr]
    response = client.post(f"/api/v1/cases/{NW_HELD}/itsm-links", headers={**auth_headers("meera.iyer"), **key()},
                           json={"ticket_kind": "onboarding", "update_summary": "ITSM-CLOSED ticket resolved"})
    assert response.status_code == 201 and response.json()["work_type"] == "itsm_create_or_update"
    db_session.expire_all()
    link = db_session.query(ItsmLink).filter_by(case_id=NW_HELD, ticket_reference="ITSM-INC-120934").one()
    assert link.ticket_state == "Closed" and link.is_ticket_status_only is True
    assert db_session.query(CaseCorrelation).filter_by(case_id=NW_HELD).one().itsm_ticket_reference == "ITSM-INC-120934"
    assert _gates(db_session) == before
    assert db_session.get(OnboardingCase, NW_HELD).case_status == case_before  # type: ignore[union-attr]


def test_new_ticket_written_to_correlation_and_sync_is_idempotent(client: TestClient, auth_headers: Any, db_session: Session) -> None:
    headers = {**auth_headers("sana.owner"), **key()}
    body = {"ticket_kind": "risk"}
    one = client.post(f"/api/v1/cases/{HARBOR}/itsm-links", headers=headers, json=body)
    two = client.post(f"/api/v1/cases/{HARBOR}/itsm-links", headers=headers, json=body)
    assert one.json()["integration_work_id"] == two.json()["integration_work_id"]
    db_session.expire_all()
    risk = db_session.query(ItsmLink).filter_by(case_id=HARBOR, ticket_kind="risk").one()
    assert risk.ticket_reference.startswith("ITSM-RSK-") and risk.ticket_state == "Open"
    assert db_session.query(CaseCorrelation).filter_by(case_id=HARBOR).one().itsm_ticket_reference == risk.ticket_reference
    no_key = client.post(f"/api/v1/cases/{HARBOR}/itsm-links", headers=auth_headers("sana.owner"), json=body)
    assert no_key.status_code == 422


def test_unavailable_itsm_raises_exception_without_inferring_success(client: TestClient, auth_headers: Any, db_session: Session) -> None:
    response = client.post(f"/api/v1/cases/{NW_HELD}/itsm-links", headers={**auth_headers("meera.iyer"), **key()},
                           json={"ticket_kind": "onboarding", "update_summary": "ITSM-TIMEOUT"})
    assert response.status_code == 201
    db_session.expire_all()
    work_id = uuid.UUID(response.json()["integration_work_id"])
    exc = db_session.query(ExceptionReconciliation).filter_by(integration_work_id=work_id).one()
    assert exc.boundary_type == "itsm" and exc.exception_type == "timeout" and exc.reconciliation_owner_user_id is not None
    assert db_session.query(ItsmLink).filter_by(case_id=NW_HELD).count() == 1
    detail = client.get(f"/api/v1/integration-work/{work_id}", headers=auth_headers("rahul.menon")).json()
    assert detail["work_status"] in ("Timed Out", "Failed") and detail["manual_fallback_status"] == "Requested"
