"""OrchestratorAgent: assistance rows only, never a gate write, never resolves an exception."""

from __future__ import annotations

import ast
from pathlib import Path
from typing import Any

from b3_helpers import MDG_EXCEPTION, NW_HELD
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import AgentAction, AuditEvent, ExceptionReconciliation, LifecycleGate
from app.services.agents.orchestrator_agent import OrchestratorAgent

SOURCE = Path(__file__).resolve().parents[1] / "app" / "services" / "agents" / "orchestrator_agent.py"


def test_orchestrator_has_no_gate_or_resolve_reference() -> None:
    tree = ast.parse(SOURCE.read_text())
    imported = {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}
    assert not {m for m in imported if "gate_guard" in m or "registration_service" in m or "exception_service" in m}
    text = SOURCE.read_text()
    assert "LifecycleGate" not in text and "gate_status" not in text and "resolution_status" not in text
    assert not hasattr(OrchestratorAgent, "resolve") and not hasattr(OrchestratorAgent, "resolve_exception")


def test_actions_never_advance_gate(db_session: Session, client: TestClient, auth_headers: Any) -> None:
    agent = OrchestratorAgent(db_session)
    before = db_session.query(LifecycleGate).filter_by(case_id=NW_HELD).one().gate_status
    task = agent.route_task(case_id=NW_HELD, review_type="reconciliation_followup", accountable_route="operations",
                            required_action_text="Reconcile", correlation_id="c1")
    agent.escalate(case_id=NW_HELD, correlation_id="c1", reason="x", queue="system_owner")
    agent.start_manual_fallback(case_id=NW_HELD, correlation_id="c1", reference="ref")
    agent.sync_itsm(case_id=NW_HELD, ticket_kind="onboarding", update_summary=None, correlation_id="c1")
    db_session.commit()
    assert task.agent_action_id is not None
    actions = db_session.query(AgentAction).filter_by(case_id=NW_HELD, agent_type="orchestrator").all()
    assert {a.action_type for a in actions} >= {"route_task", "escalation", "manual_fallback_start", "itsm_create_or_update"}
    assert all(a.advances_gate is False for a in actions)
    assert db_session.query(LifecycleGate).filter_by(case_id=NW_HELD).one().gate_status == before
    events = db_session.query(AuditEvent).filter(AuditEvent.event_type.like("orchestrator.%")).all()
    assert events and all(e.actor_type == "agent" and e.outcome_class == "agent_assistance" for e in events)


def test_orchestrator_cannot_resolve_its_own_exception(client: TestClient, auth_headers: Any, db_session: Session) -> None:
    agent = OrchestratorAgent(db_session)
    agent.escalate(case_id=NW_HELD, correlation_id="c2", reason="x", queue="system_owner")
    db_session.commit()
    row = db_session.get(ExceptionReconciliation, MDG_EXCEPTION)
    assert row is not None and row.resolution_status != "Resolved"
    # No endpoint accepts an agent or system resolver, and a non-staff caller cannot resolve at all.
    body = {"resolution_summary": "done", "resolved_by_type": "agent"}
    assert client.post(f"/api/v1/exceptions/{MDG_EXCEPTION}/resolve", headers=auth_headers("sana.owner"), json=body).status_code == 422
    assert client.post(f"/api/v1/exceptions/{MDG_EXCEPTION}/resolve", headers=auth_headers("anita.rao"),
                       json={**body, "resolved_by_type": "human"}).status_code == 403
    db_session.expire_all()
    assert db_session.get(ExceptionReconciliation, MDG_EXCEPTION).resolution_status != "Resolved"  # type: ignore[union-attr]
