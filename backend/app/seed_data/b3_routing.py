"""B3 demo data (wireframes 2-4): routed tasks, ITSM links, notification deliveries and exceptions for the four in-flight cases.

Runs after the B1/B2 seeds, which create the cases, gates and base tasks. Idempotent: skipped once the marker ITSM link exists.
Open-item ages are set relative to the seeding time so the control room reads 2 h, 1 d 4 h, 3 d and 6 h.
"""

from __future__ import annotations

import datetime as dt
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.clock import utcnow
from app.models import (
    AgentAction,
    ExceptionReconciliation,
    IntegrationWork,
    ItsmLink,
    NotificationDelivery,
    OnboardingCase,
    ReviewTask,
)
from app.seed_data.b1_builder import uid, user_id

MARKER_KEY = "b3:itsm:nw_held"
TASK_FOLLOWUP = "Notification follow-up (SMS not delivered)"


def _set_task_times(db: Session, key: str, name: str, created: dt.datetime) -> None:
    task = db.get(ReviewTask, uid(f"task:{key}:{name}"))
    if task is not None:
        task.created_at = created
        task.updated_at = created


def _work(db: Session, key: str, name: str, boundary: str, work_type: str, status: str, ref: str | None, when: dt.datetime, *,
          component: str, failure: str | None = None, summary: str | None = None) -> uuid.UUID:
    work_id = uid(f"b3:work:{key}:{name}")
    db.add(IntegrationWork(
        integration_work_id=work_id, case_id=uid(f"case:{key}"), boundary_type=boundary, work_type=work_type, work_status=status,
        initiating_component=component, authoritative_owner="Seeded retained system", external_reference=ref, requested_at=when,
        request_sent_at=when, response_received_at=when, outcome_summary=summary, failure_class=failure, attempt_count=1, max_attempts=1,
        correlation_id=f"seed-{key}", created_at=when, updated_at=when))
    db.flush()
    return work_id


def _itsm_link(db: Session, key: str, ticket: str, work_id: uuid.UUID, action_id: uuid.UUID | None, when: dt.datetime, summary: str) -> None:
    db.add(ItsmLink(
        itsm_link_id=uid(f"b3:itsm:{key}"), case_id=uid(f"case:{key}"), integration_work_id=work_id, agent_action_id=action_id,
        ticket_reference=ticket, ticket_kind="onboarding", ticket_state="Open", is_ticket_status_only=True, state_observed_at=when,
        last_update_summary=summary, correlation_id=f"seed-{key}", created_at=when, updated_at=when))
    db.flush()


def _seed_held_case(db: Session, now: dt.datetime) -> None:
    key = "nw_held"
    case_id, gate_id = uid("case:nw_held"), uid("gate:nw_held")
    t0 = now - dt.timedelta(hours=2)
    for name, delta in (("kyc", 0), ("bank", 10), ("correct", 20)):
        _set_task_times(db, key, name, t0 + dt.timedelta(minutes=delta))
    itsm_work = _work(db, key, "itsm", "itsm", "itsm_create_or_update", "Succeeded", "ITSM-INC-120934", t0, component="orchestrator_agent",
                      summary="Ticket ITSM-INC-120934 Open")
    route = uid("agent:nw_held:route")
    _itsm_link(db, key, "ITSM-INC-120934", itsm_work, route if db.get(AgentAction, route) else None, t0, "Ticket opened for the Pending KYC review")
    dispatch = AgentAction(
        agent_action_id=uid("b3:agent:nw_held:notice"), case_id=case_id, agent_type="orchestrator", action_type="notification_dispatch",
        output_class="communication", action_status="Completed", explanation_reference="Notice registration_under_review sent on three channels",
        advances_gate=False, correlation_id=f"seed-{key}", occurred_at=t0 + dt.timedelta(minutes=2), created_at=t0 + dt.timedelta(minutes=2))
    db.add(dispatch)
    db.flush()
    recipient = user_id("anita.rao")
    link = f"/supplier/cases/{case_id}/status"
    for channel, template, status, ref in (("portal_inbox", "registration_under_review", "Delivered", "NTF-PORTAL01"),
                                           ("email", "registration_correction_requested", "Delivered", "NTF-EMAIL01"),
                                           ("sms", "registration_under_review", "Failed", None)):
        when = t0 + dt.timedelta(minutes=3)
        work_id = _work(db, key, channel, "notification_provider", "notification_dispatch", "Succeeded" if status == "Delivered" else "Failed", ref,
                        when, component="orchestrator_agent", failure=None if status == "Delivered" else "dependency",
                        summary="Notice delivered" if status == "Delivered" else "SMS not delivered: provider rejected the message")
        db.add(NotificationDelivery(
            delivery_id=uid(f"b3:notice:{key}:{channel}"), case_id=case_id, recipient_user_id=recipient, agent_action_id=dispatch.agent_action_id,
            integration_work_id=work_id, template_key=template, channel=channel, delivery_status=status,
            consent_reference="Seeded consent for the demo contact", return_link_path=link, provider_reference=ref,
            failure_reason="SMS not delivered: provider rejected the message" if status == "Failed" else None, queued_at=when,
            sent_at=when, delivered_at=when if status == "Delivered" else None, correlation_id=f"seed-{key}", created_at=when, updated_at=when))
    db.flush()
    exc_id = uid("b3:exc:nw_held:sms")
    sms_work = uid(f"b3:work:{key}:sms")
    db.add(ExceptionReconciliation(
        exception_id=exc_id, case_id=case_id, integration_work_id=sms_work, agent_action_id=dispatch.agent_action_id,
        exception_type="delivery_failure", failure_class="dependency", boundary_type="notification_provider",
        resolution_status="Owner Assigned", accountable_queue="procurement_operations", reconciliation_owner_user_id=user_id("meera.iyer"),
        reconciliation_path="Procurement Operations uses the portal inbox and email; the SMS is not retried",
        manual_fallback_reference="Open: portal inbox and email used", raised_at=t0 + dt.timedelta(minutes=4),
        owner_assigned_at=t0 + dt.timedelta(minutes=5), correlation_id=f"seed-{key}", created_at=t0 + dt.timedelta(minutes=4),
        updated_at=t0 + dt.timedelta(minutes=5)))
    db.flush()
    followup = ReviewTask(
        task_id=uid("b3:task:nw_held:followup"), case_id=case_id, gate_id=gate_id, exception_id=exc_id, agent_action_id=dispatch.agent_action_id,
        review_type="delivery_followup", accountable_route="procurement_operations", owner_user_id=user_id("meera.iyer"),
        required_action_text=TASK_FOLLOWUP, supplier_visible=False, correlation_id=f"seed-{key}",
        created_at=t0 + dt.timedelta(minutes=4), updated_at=t0 + dt.timedelta(minutes=4))
    db.add(followup)
    db.flush()
    sms = db.get(NotificationDelivery, uid(f"b3:notice:{key}:sms"))
    if sms is not None:
        sms.followup_task_id = followup.task_id
    case = db.get(OnboardingCase, case_id)
    if case is not None:
        case.updated_at = now - dt.timedelta(minutes=30)
    db.flush()


def _seed_harbor(db: Session, now: dt.datetime) -> None:
    key = "harbor"
    raised = now - dt.timedelta(hours=6)
    exc = db.get(ExceptionReconciliation, uid("exc:harbor:mdg"))
    if exc is not None:
        exc.raised_at = raised
        exc.owner_assigned_at = raised + dt.timedelta(minutes=2)
        exc.created_at = raised
        exc.manual_fallback_reference = "Open: supplier-master check by Vendor Master Operations"
        exc.resolution_status = "Manual Fallback Active"
        exc.disputed_facts_reference = "mdg_validation_request: ambiguous call not retried"
    mdg = db.get(IntegrationWork, uid("work:harbor:mdg_validation_request"))
    if mdg is not None:
        mdg.requested_at, mdg.request_sent_at, mdg.response_received_at = raised, raised, None
    itsm_work = _work(db, key, "itsm", "itsm", "itsm_create_or_update", "Succeeded", "ITSM-INC-120911", raised, component="orchestrator_agent",
                      summary="Ticket ITSM-INC-120911 Open")
    _itsm_link(db, key, "ITSM-INC-120911", itsm_work, None, raised, "Ticket opened for the MDG timeout")


def _anchor_tasks(db: Session, now: dt.datetime) -> None:
    lakshmi = now - dt.timedelta(days=1, hours=4)
    _set_task_times(db, "lakshmi", "tax", lakshmi)
    exc = db.get(ExceptionReconciliation, uid("exc:lakshmi:tax"))
    if exc is not None:
        exc.raised_at, exc.owner_assigned_at, exc.created_at = lakshmi, lakshmi + dt.timedelta(minutes=2), lakshmi
    _set_task_times(db, "brightline", "corr", now - dt.timedelta(days=3))
    _set_task_times(db, "brightline", "tax", now - dt.timedelta(days=2))
    brightline = db.get(ExceptionReconciliation, uid("exc:brightline:tax"))
    if brightline is not None:
        brightline.raised_at, brightline.created_at = now - dt.timedelta(days=2), now - dt.timedelta(days=2)
        brightline.owner_assigned_at = now - dt.timedelta(days=2) + dt.timedelta(minutes=2)


def seed_b3_routing(db: Session) -> None:
    if db.get(OnboardingCase, uid("case:nw_held")) is None or db.get(OnboardingCase, uid("case:harbor")) is None:
        return  # B1 cases are not seeded
    if db.scalar(select(ItsmLink.itsm_link_id).where(ItsmLink.itsm_link_id == uid(MARKER_KEY))) is not None:
        return
    now = utcnow()
    _seed_held_case(db, now)
    _seed_harbor(db, now)
    _anchor_tasks(db, now)
    db.flush()
