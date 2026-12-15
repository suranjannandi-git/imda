"""Supplier status acceptance (PB-014 / PB-013 wording): template-only text, no internal fields, no approval claims."""

from __future__ import annotations

from typing import Any

from b2_helpers import NW_HELD_CASE, permit_sources, request_kyc, submitted_case
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.services.supplier_status_service import wording_violations

FIELDS = {"case_id", "case_reference", "stage", "registration_status_text", "requested_action_text", "resubmission_explanation",
          "proposals_awaiting_confirmation", "manual_support_available", "deferred_stages_text", "updated_at"}


def _status(client: TestClient, headers: dict[str, str], case_id: Any) -> Any:
    return client.get(f"/api/v1/cases/{case_id}/supplier-status", headers=headers)


def test_supplier_response_omits_internal_fields(client: TestClient, auth_headers: Any) -> None:
    response = _status(client, auth_headers("anita.rao"), NW_HELD_CASE)
    body = response.json()
    assert response.status_code == 200 and set(body) == FIELDS
    assert body["stage"] == "Registration" and body["case_reference"] == "VO-2026-004817"
    raw = response.text.lower()
    for word in ("kyc", "pending kyc", "compliance", "itsm", "hold_reason", "exception", "score", "internal", "approved", "validated"):
        assert word not in raw


def test_held_pending_case_uses_under_review_template(client: TestClient, auth_headers: Any) -> None:
    body = _status(client, auth_headers("anita.rao"), NW_HELD_CASE).json()
    assert body["registration_status_text"] == "Your registration is being reviewed. We will contact you if anything is needed from you."
    assert body["requested_action_text"] == "Please upload a clearer cancelled cheque by 20 Dec 2026."  # the open supplier-safe task text
    assert body["deferred_stages_text"] == "Later stages are Deferred, not implemented."
    assert body["manual_support_available"] is True


def test_resubmit_shows_explanation_and_correction_wording(client: TestClient, db_session: Session, auth_headers: Any) -> None:
    permit_sources(db_session)
    case_id = submitted_case(client, db_session, auth_headers("anita.rao"), "KYC-RESUBMIT")
    request_kyc(client, auth_headers("meera.iyer"), case_id)
    body = _status(client, auth_headers("anita.rao"), case_id).json()
    assert body["registration_status_text"] == "One or more details need to be corrected and submitted again."
    assert body["resubmission_explanation"] == body["registration_status_text"]
    assert body["requested_action_text"] == "Sign in, correct the flagged details and resubmit."
    assert wording_violations(" ".join(str(v) for v in body.values() if isinstance(v, str))) == []


def test_never_states_approval_for_any_gate_state(client: TestClient, db_session: Session, auth_headers: Any) -> None:
    permit_sources(db_session)
    supplier = auth_headers("anita.rao")
    for marker in ("", "KYC-PENDING", "KYC-RESUBMIT", "KYC-CONFLICT", "KYC-UNAVAILABLE"):
        case_id = submitted_case(client, db_session, supplier, marker, tax=f"TAX-S-{abs(hash(marker)) % 10000}")
        request_kyc(client, auth_headers("meera.iyer"), case_id)
        body = _status(client, supplier, case_id).json()
        text = " ".join(str(v) for k, v in body.items() if isinstance(v, str) and k not in ("case_reference", "case_id", "updated_at", "stage"))
        assert wording_violations(text) == [], (marker, text)


def test_supplier_isolation_and_roles(client: TestClient, auth_headers: Any) -> None:
    assert _status(client, auth_headers("ravi.kulkarni"), NW_HELD_CASE).status_code == 404
    assert _status(client, auth_headers("meera.iyer"), NW_HELD_CASE).status_code == 200
    assert _status(client, auth_headers("admin"), NW_HELD_CASE).status_code == 403
    assert client.get(f"/api/v1/cases/{NW_HELD_CASE}/supplier-status").status_code == 401


def test_proposals_awaiting_confirmation_counts_unconfirmed(client: TestClient, auth_headers: Any) -> None:
    from b2_helpers import uid

    nw_reg = uid("case:nw_reg")
    body = _status(client, auth_headers("anita.rao"), nw_reg).json()
    assert body["proposals_awaiting_confirmation"] == 5


def test_correlation_mismatch_raises_exception(client: TestClient, db_session: Session, auth_headers: Any) -> None:
    from sqlalchemy import select

    from app.models import CaseCorrelation, ExceptionReconciliation

    row = db_session.scalar(select(CaseCorrelation).where(CaseCorrelation.case_id == NW_HELD_CASE))
    assert row is not None
    row.correlation_status = "Mismatch"
    db_session.commit()
    for _ in range(2):  # a repeat read does not raise a second exception
        assert client.get(f"/api/v1/cases/{NW_HELD_CASE}/correlation", headers=auth_headers("sana.owner")).status_code == 200
    db_session.expire_all()
    found = list(db_session.scalars(select(ExceptionReconciliation).where(
        ExceptionReconciliation.case_id == NW_HELD_CASE, ExceptionReconciliation.exception_type == "correlation_mismatch")))
    assert len(found) == 1 and found[0].accountable_queue == "system_owner"
