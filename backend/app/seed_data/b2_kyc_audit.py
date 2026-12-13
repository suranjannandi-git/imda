"""B2 demo data for screens 2-4: the KYC Pending action and the full audit trail of VO-2026-004817 (wireframe 4 evidence table).

The KYC (09:41), Pre-fill (09:30) and Orchestrator (09:42) agent actions are created by the B1 held-case seed; this module
adds the seven chronological audit entries. Idempotent: skipped when the marker correlation id already exists.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import AgentAction, AuditEvent
from app.seed_data.b1_builder import at, uid, user_id

MARKER = "seed-nw_held-evidence"
CASE_KEY = "case:nw_held"

# (hour, minute, actor login | None, actor_type, agent_type, outcome_class, event_type, entity_type, entity key, source, purpose, prior, resulting, note)
TRAIL: list[tuple[int, int, str | None, str, str | None, str, str, str, str | None, str, str | None, str | None, str | None, str]] = [
    (9, 12, "anita.rao", "user", None, "system_event", "registration.submitted", "lifecycle_gate", "gate:nw_held", "Portal", None,
     "Draft", "Submitted", "Supplier action: registration submitted"),
    (9, 30, None, "agent", "prefill", "agent_assistance", "prefill.proposed", "agent_action", "agent:nw_held:prefill",
     "Uploaded documents and official sources", "Pre-fill proposal for supplier registration", None, "proposed",
     "6 values proposed from uploaded documents"),
    (9, 35, "anita.rao", "user", None, "system_event", "information.confirmed", "information_item", None, "Portal", None,
     "proposed", "supplier_confirmed", "Supplier action: confirmed 6 proposed values"),
    (9, 41, None, "agent", "kyc", "agent_assistance", "kyc.outcome_recorded", "agent_action", "agent:nw_held:kyc",
     "Official identity source", "Official-source identity check for supplier registration", None, "Pending", "Outcome Pending recorded"),
    (9, 42, None, "agent", "orchestrator", "agent_assistance", "orchestrator.route_task", "agent_action", "agent:nw_held:route",
     "ITSM Portal", "Route the Pending KYC result to Compliance/Risk", "Submitted", "Validation Held",
     "Compliance/Risk task created; ITSM ticket updated"),
    (9, 44, None, "agent", "orchestrator", "agent_assistance", "notification.delivery_failed", "notification_delivery", None,
     "Notification provider", "Tell the supplier a status update is available", None, "Failed",
     "SMS delivery failure recorded; follow-up task created"),
    (10, 5, "meera.iyer", "user", None, "accountable_human_outcome", "registration.correction_requested", "review_task", None, "Portal", None,
     None, "Open", "Supplier correction request sent for bank document; Finance/tax task open"),
]


def seed_b2_kyc_audit(db: Session) -> None:
    case_id = uid(CASE_KEY)
    kyc_id = uid("agent:nw_held:kyc")
    if db.get(AgentAction, kyc_id) is None:
        return  # the held case is not seeded
    if db.scalar(select(AuditEvent.audit_event_id).where(AuditEvent.case_id == case_id, AuditEvent.correlation_id == MARKER).limit(1)):
        return
    for hour, minute, login, actor_type, agent, outcome, event, entity, key, source, purpose, prior, result, note in TRAIL:
        db.add(AuditEvent(
            case_id=case_id, event_type=event, entity_type=entity, entity_id=str(uid(key)) if key else None, actor_type=actor_type,
            actor_user_id=user_id(login) if login else None, agent_type=agent, outcome_class=outcome, source_reference=source,
            purpose=purpose, prior_status=prior, resulting_status=result,
            accountable_outcome="Registration support request recorded by staff" if outcome == "accountable_human_outcome" else None,
            reason_reference=note, correlation_id=MARKER, occurred_at=at(hour, minute),
        ))
    db.flush()
