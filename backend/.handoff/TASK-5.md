# TASK-5 handoff: routed tasks, ITSM, notifications, exceptions and control room (PB-013)

All routes are mounted once under the API prefix `/api/v1` (see `app/main.py`). Errors are `{"detail": "..."}`. Lists return
`{items, total, limit, offset}` (limit 1..200, default 50). Mutating calls marked "key" need an `Idempotency-Key` header (8-128 chars).

## Endpoints

GET /api/v1/review-tasks
- Query: `case_id`, `task_status`, `review_type`, `accountable_route`, `owner_user_id`, `overdue`, `limit`, `offset`.
- Staff see tasks on their own route or owned by them; operations_user, system_owner, audit_reviewer see all. A procurement_coordinator also sees every task on cases they are an active participant of (added in TASK-7 for the case view); `GET /review-tasks/{id}` follows the same rule.
- A supplier user gets only supplier-visible tasks of its own organisation, as `{task_id, case_id, review_type, task_status, supplier_safe_action_text, created_at}`.

GET /api/v1/review-tasks/{task_id}
- `ReviewTask` (staff) or the supplier projection above. Supplier asking for an internal task: 404. Staff outside the route: 403.

POST /api/v1/review-tasks/{task_id}/assign
- Body `{owner_user_id}`. The owner must hold the role of the task's route (400 otherwise). Sets `In Progress`. Repeating the same owner returns 200.

POST /api/v1/review-tasks/{task_id}/disposition (key, scope `review_task_disposition`)
- Body `{disposition_code: resolved|resubmission_requested|escalated|fallback_completed|no_action_required, disposition_note}`.
- Only the route's role (finance_tax_reviewer for finance_tax, compliance_risk_reviewer for compliance_risk, procurement_coordinator or operations_user for
  procurement_operations, system_owner for any) - wrong role 403. Returns the `ReviewTask` (200). A replay with the same key returns 200; a second key on a
  dispositioned task is 400. Audit event `review_task.dispositioned`, class `accountable_human_outcome`. It never sets Validated and does not resolve an exception.

POST /api/v1/cases/{case_id}/review-tasks
- Body `{review_type, accountable_route, owner_user_id?, exception_id?, required_action_text, supplier_visible?, supplier_safe_action_text?, due_at?}`. 201 `ReviewTask`.
  Duplicate open task of the same type on the case: 400. `supplier_visible` without safe text: 422.

POST /api/v1/cases/{case_id}/manual-support-requests
- Body `{reason_text, preferred_contact?}`. 201 with a new supplier-visible `delivery_followup` task (Procurement Operations); 200 with the same task while one is open.
  A supplier caller receives the supplier projection (no `required_action_text`).

GET /api/v1/integration-work
- system_owner, operations_user, audit_reviewer. Query `case_id`, `boundary_type`, `work_type`, `work_status`, `limit`, `offset`. `Page<IntegrationWork>`.

GET /api/v1/integration-work/{integration_work_id}

POST /api/v1/integration-work/{integration_work_id}/retry
- system_owner, operations_user. 400 when the work is not idempotent or `attempt_count >= max_attempts` (the default while `integration.retry_parameters` is open).
  In-flight work returns 200 unchanged.

GET /api/v1/exceptions
- Query `case_id`, `resolution_status`, `exception_type`, `accountable_queue`, `boundary_type`, `unassigned_only`. Finance/tax and compliance reviewers see only their own queue.

POST /api/v1/exceptions
- Body `{case_id, integration_work_id?, agent_action_id?, exception_type, failure_class, boundary_type?, accountable_queue, reconciliation_owner_user_id?, reconciliation_path, disputed_facts_reference?}`.
  201 `ExceptionReconciliation`. Owner is the queue's case participant, else the `system_owner` queue. Duplicate open type for the same work: 400. The Orchestrator records an `escalation` action.

GET /api/v1/exceptions/{exception_id}

POST /api/v1/exceptions/{exception_id}/assign-owner
- Body `{reconciliation_owner_user_id}`; the owner must hold a role in the exception's queue (or be a system_owner), else 400.

POST /api/v1/exceptions/{exception_id}/manual-fallback
- Body `{manual_fallback_reference, escalation_reference?}`. Status becomes `Manual Fallback Active`; a repeat returns 200.

POST /api/v1/exceptions/{exception_id}/resolve
- Body `{resolution_summary, resolved_by_type: human|retained_system}` (anything else 422). Sets `resolved_by_user_id`. A repeat returns 200 unchanged. No gate is touched.

GET /api/v1/cases/{case_id}/itsm-links
- Array of `ItsmLink` (`ticket_state` Open|In Progress|Closed|Unknown, `is_ticket_status_only` always true).

POST /api/v1/cases/{case_id}/itsm-links (key, scope `itsm_sync`)
- Body `{ticket_kind: onboarding|risk, update_summary?}`. 201 `IntegrationWork` (queued; the local double runs after commit). Writes the ticket to `itsm_links` and
  `case_correlations.itsm_ticket_reference`. Closure is stored only in `itsm_links.ticket_state`. Failure raises an exception and sets `manual_fallback_status` Requested.

GET /api/v1/cases/{case_id}/notifications
- Query `delivery_status`, `channel`. Staff get `NotificationDelivery`; a supplier gets only its own notices as `{delivery_id, case_id, channel, delivery_status, subject_text, body_text, return_link_path, queued_at}`.

POST /api/v1/cases/{case_id}/notifications (key, scope `notification_dispatch`)
- Body `{recipient_user_id, template_key, channel}`; only approved template keys. While `notification.channel_consent` is open, only `portal_inbox` is sent; other channels are stored as `Suppressed`.
  A failed delivery stores `failure_reason`, creates a `delivery_followup` task and a `delivery_failure` exception in the same transaction. Local double: every `sms` send fails.

GET /api/v1/control-room/cases
- operations_user, system_owner, procurement_coordinator (own cases), audit_reviewer. Query `case_status`, `hold_reason_code`, `has_open_exception`, `pending_owner_user_id`, `limit`, `offset`.
- Response `ControlRoomCasePage` `{items, total, limit, offset}`; item `{case_id, case_reference, supplier_reference, supplier_name, case_status, current_stage, registration_gate_status,
  hold_reason_code, next_action_text, pending_owner_user_id, pending_owner_role, open_task_count, open_exception_count, oldest_open_item_raised_at, updated_at}`.
  The UI computes the "Pending age" from `oldest_open_item_raised_at`. No hold explanation, exception route, tax identifier or evidence value is returned.

## Seeded records per screen (password `ChangeMe!2026Demo`, from `dev.env`)
- Supplier status (screen 3): `anita.rao`. Case `VO-2026-004817`: supplier-safe task "Please upload a clearer cancelled cheque by 20 Dec 2026."; notices portal inbox Delivered, email Delivered, SMS Failed.
- Disposition (screen 2): `kiran.shah` on "Review Pending KYC result" (compliance_risk); `farah.khan` on "Bank account holder name unreadable on cheque" (finance_tax);
  follow-up "Notification follow-up (SMS not delivered)" (procurement_operations, owner `meera.iyer`). ITSM link `ITSM-INC-120934` Open, SLP-88231.
- Control room (screen 4): `rahul.menon`. Four cases: 004817 (2 h), 004809 Lakshmi tax conflict (1 d 4 h), 004802 Brightline (3 d, supplier correction task plus Finance/tax task), 004795 Harbor (6 h).
  Harbor: MDG timeout exception owned by `sana.owner` (assigned 2 minutes after raising), ambiguous call not retried (non-idempotent, Manual Fallback), fallback active, `ITSM-INC-120911`, SLP-88197.
- Case view (screen 2): `meera.iyer` (participant on all four cases).

## Flows started
- Disposition audits an accountable outcome (`accountable_human_outcome`) and leaves every gate unchanged.
- A failed notice creates the follow-up task and the exception in one transaction, linked from the delivery's `followup_task_id`.
- Task creation by the B1/B2 agents now goes through `OrchestratorAgent.route_task` (adds an `orchestrator` agent action, `advances_gate` false).
- ITSM sync, notice dispatch, escalation and manual fallback each record an Orchestrator action. The Orchestrator has no gate access and no way to resolve an exception.
