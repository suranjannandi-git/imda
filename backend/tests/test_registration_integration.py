"""Integration: supersede chains, DB constraints, work claim, evidence hash."""

from __future__ import annotations

import datetime as dt
import uuid
from typing import Any

import pytest
from b1_helpers import NW_REG_CASE, key, sha
from fastapi.testclient import TestClient
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import AgentAction, InformationItem, LifecycleGate
from app.services.integration_work_service import IntegrationWorkService


def test_seeded_registration_case_shape(client: TestClient, auth_headers: Any) -> None:
    headers = auth_headers("anita.rao")
    items = client.get(f"/api/v1/cases/{NW_REG_CASE}/information-items?current_only=true&limit=200", headers=headers).json()["items"]
    by_field = {i["field_key"]: i for i in items}
    optional = ["registered_address", "date_of_incorporation", "business_type", "small_business_status", "bank_account_holder"]
    assert all(by_field[f]["information_state"] == "proposed" for f in optional)
    assert by_field["bank_account_number"]["information_state"] == "corrected" and by_field["bank_account_number"]["satisfies_required_field"]
    assert by_field["business_type"]["source_purpose"]
    docs = client.get(f"/api/v1/cases/{NW_REG_CASE}/evidence?evidence_type=uploaded_document", headers=headers).json()
    assert sorted(d["original_file_name"] for d in docs["items"]) == ["Cancelled_cheque.jpg", "Certificate_of_incorporation.pdf"]
    mdg = client.get(f"/api/v1/cases/{NW_REG_CASE}/evidence?evidence_type=mdg_validation_result", headers=headers)
    assert mdg.status_code == 403 or mdg.json()["total"] == 0  # suppliers see uploaded documents only


def test_supersede_chain_preserves_history(client: TestClient, auth_headers: Any) -> None:
    headers = auth_headers("anita.rao")
    history = client.get(f"/api/v1/cases/{NW_REG_CASE}/information-items?field_key=bank_account_number", headers=headers).json()["items"]
    assert [h["information_state"] for h in history] == ["proposed", "corrected"]
    assert history[1]["supersedes_information_id"] == history[0]["information_id"]
    stale = client.post(f"/api/v1/cases/{NW_REG_CASE}/information-items/{history[0]['information_id']}/confirm", headers={**headers, **key()})
    assert stale.status_code == 400  # no longer current


def test_confirm_then_correct_chain(client: TestClient, auth_headers: Any) -> None:
    headers = auth_headers("anita.rao")
    items = client.get(f"/api/v1/cases/{NW_REG_CASE}/information-items?field_key=registered_address", headers=headers).json()["items"]
    confirmed = client.post(f"/api/v1/cases/{NW_REG_CASE}/information-items/{items[-1]['information_id']}/confirm", headers={**headers, **key()}).json()
    assert confirmed["information_state"] == "supplier_confirmed" and confirmed["satisfies_required_field"]
    corrected = client.post(f"/api/v1/cases/{NW_REG_CASE}/information-items/{confirmed['information_id']}/correct", headers={**headers, **key()},
                            json={"value_text": "New address", "state_reason": "Moved"}).json()
    assert corrected["supersedes_information_id"] == confirmed["information_id"] and corrected["state_reason"] == "Moved"
    chain = client.get(f"/api/v1/cases/{NW_REG_CASE}/information-items?field_key=registered_address", headers=headers).json()
    assert chain["total"] == 3


def test_constraint_proposed_requires_agent_and_satisfies_requires_confirmation(db_session: Session, seeded: None) -> None:
    base: dict[str, Any] = dict(case_id=NW_REG_CASE, field_key="registered_address", source_type="supplier_entry", source_reference="x", correlation_id="c")
    db_session.add(InformationItem(information_state="proposed", **base))
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()
    db_session.add(InformationItem(information_state="supplier_submitted", satisfies_required_field=True, **base))
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_constraint_validated_gate_needs_recorder(db_session: Session, seeded: None) -> None:
    gate = db_session.query(LifecycleGate).filter_by(case_id=NW_REG_CASE).one()
    gate.gate_status = "Validated"
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


def test_constraint_agent_never_advances_gate(db_session: Session, seeded: None) -> None:
    db_session.add(AgentAction(case_id=NW_REG_CASE, agent_type="prefill", action_type="prefill_proposal", output_class="proposal",
                               explanation_reference="x", advances_gate=True, correlation_id="c"))
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_work_claim_is_exclusive_until_lease_expires(db_session: Session, seeded: None) -> None:
    service = IntegrationWorkService(db_session)
    work = service.queue(case_id=NW_REG_CASE, boundary_type="mdg_vendor_master", work_type="mdg_validation_request",
                         initiating_component="case_lifecycle", correlation_id="c")
    db_session.commit()
    assert service.claim(work.integration_work_id, "a") is not None
    assert service.claim(work.integration_work_id, "b") is None
    work = service.get(work.integration_work_id)
    work.claimed_until = dt.datetime.now(dt.UTC) - dt.timedelta(seconds=1)
    db_session.commit()
    assert service.claim(work.integration_work_id, "b") is not None
    assert uuid.UUID(str(work.integration_work_id))


def test_evidence_duplicate_hash_refused_and_metadata_only(client: TestClient, auth_headers: Any) -> None:
    headers = auth_headers("anita.rao")
    body = {"original_file_name": "tax.pdf", "media_type": "application/pdf", "size_bytes": 10, "integrity_reference": sha("tax")}
    first = client.post(f"/api/v1/cases/{NW_REG_CASE}/evidence", json=body, headers=headers)
    assert first.status_code == 201 and first.json()["content_location_ref"] is None
    assert client.post(f"/api/v1/cases/{NW_REG_CASE}/evidence", json=body, headers=headers).status_code == 400
    assert client.post(f"/api/v1/cases/{NW_REG_CASE}/evidence", json={**body, "integrity_reference": "ABC"}, headers=headers).status_code == 422
