# TASK-4 handoff: KYC outcome routing, audit evidence, reporting, supplier status (PB-003, PB-014)

All paths are mounted under `/api/v1` (routers declare only their resource path; `app/main.py` adds the prefix). Auth is
`Authorization: Bearer <token>` from `POST /api/v1/auth/login`. Errors are `{"detail": "..."}`. Lists return `{items, total, limit, offset}`
(limit 1..200, default 50).

## Endpoints added

POST /api/v1/cases/{case_id}/kyc-checks
- Header `Idempotency-Key` required (8..128 chars; missing -> 422). Roles: procurement_coordinator, compliance_risk_reviewer, system_owner, who must be case participants.
- Gate must be Submitted or Validation Held, else 400. Response 201 `{queued_work: IntegrationWork, note}`. Replaying the same key returns the same work.
- Flow started: queues `official_source_kyc_check` (boundary `official_sources`, initiator `kyc_agent`), writes an `agent_assistance` audit event (`kyc.requested`),
  and after commit runs the official-source adapter. While `kyc.source_permissions` is an open decision (the seed default) no source is queried:
  work goes straight to `Manual Fallback`, a `Source Unavailable` action with no outcome is recorded, and an exception plus `source_fallback` task are created.

GET /api/v1/cases/{case_id}/kyc-checks
- Any staff case participant (and wide-read roles). Suppliers get 403 (own case) or 404 (other case). Response `{items: AgentAction[], total, limit, offset}`, oldest first, prior results stay listed.

GET /api/v1/cases/{case_id}/kyc-checks/{agent_action_id}
- One `AgentAction`; 404 when not a KYC action of that case.

GET /api/v1/audit-events
- Query: `case_id`, `correlation_id`, `event_type`, `entity_type`, `outcome_class`, `occurred_from`, `occurred_to`, `limit`, `offset`.
- audit_reviewer, system_owner, operations_user see every case; procurement_coordinator sees only cases they participate in; everyone else 403 (suppliers never see internal events).
- Response `{items: AuditEvent[], total, limit, offset}` in chronological order. There is no POST/PUT/PATCH/DELETE (405/404).

GET /api/v1/audit-events/{audit_event_id}
- audit_reviewer, system_owner only (others 403); unknown id 404.

GET /api/v1/reports/measures
- operations_user, system_owner, procurement_coordinator, audit_reviewer. Returns an array of the five `ReportMeasureDefinition`
  (`measure_key, measure_name, definition_text, source_entities, target_status, definition_owner`). `target_status` is `No approved target`.

GET /api/v1/reports/measures/{measure_key}
- `measure_key` in `case_flow | pending_age | handoff_count | evidence_completeness | exception_patterns`; query `as_of`, `limit`, `offset`.
- `ReportMeasureResult = {definition, as_of, groups: [{label, value, unit}], total_groups}`. No target value is ever returned. Procurement coordinators are scoped to their own cases.

GET /api/v1/cases/{case_id}/supplier-status
- Own supplier or case participants. `SupplierStatus = {case_id, case_reference, stage: "Registration", registration_status_text, requested_action_text, resubmission_explanation,
  proposals_awaiting_confirmation, manual_support_available, deferred_stages_text, updated_at}`. Text comes only from approved templates and
  `supplier_safe_action_text`; no hold code, KYC outcome, exception, ITSM or approval wording. Other supplier's case -> 404.

## Shapes
- `AgentAction`: agent_action_id, case_id, agent_type, action_type, output_class, action_status (Completed | Failed | Source Unavailable | Source Conflict | Low Confidence),
  outcome_status (Approve | Resubmit | Pending | null), explanation_reference, confidence_flag, advances_gate (always false), intervention_owner_role,
  intervention_action, intervention_disposition, override_of_agent_action_id, correlation_id, occurred_at, created_at.
- `AuditEvent`: audit_event_id (int), case_id, event_type, severity, entity_type, entity_id, actor_type, actor_user_id, agent_type, outcome_class, source_reference,
  purpose, prior_status, resulting_status, accountable_outcome, override_or_escalation, reason_reference, correlation_id, occurred_at.

## Outcome routing (what a completed check does)
- Pending -> `compliance_risk_kyc_pending` task (route compliance_risk) and gate Validation Held, hold `kyc_pending`.
- Resubmit -> supplier-visible `supplier_correction` task and gate Resubmission Required, hold `kyc_resubmit`. The supplier then uses the existing `POST /cases/{case_id}/registration/resubmissions`.
- Approve -> recorded as an agent outcome only. No task, no hold change, never Validated.
- Source unavailable / conflict / low confidence / outcome outside the vocabulary -> no outcome, `intervention_owner_role` + `intervention_action` set, `source_fallback` task, exception, gate held.
- Override (service `KycAgent.override`, no endpoint in the API spec) writes a new row with `override_of_agent_action_id`; the prior row is untouched.
- `GET /cases/{case_id}/correlation` with correlation_status `Mismatch` raises one open `correlation_mismatch` exception for the system_owner queue.

## Local adapter double (outside production)
The KYC result is chosen by markers in the legal entity name or tax identifier: `KYC-PENDING`, `KYC-RESUBMIT`, `KYC-UNAVAILABLE` (timeout), `KYC-CONFLICT`, `KYC-LOWCONF`; anything else returns Approve.
Tests ratify `kyc.source_permissions` first (`tests/b2_helpers.permit_sources`); the seed leaves it open.

## Seed records and logins (password `ChangeMe!2026Demo`, see `backend/dev.env`)
- Screen 2-4 case `VO-2026-004817` (id `uid("case:nw_held")`, Validation Held on `kyc_pending`): KYC action Pending at 09:41 UTC, Pre-fill action 09:30, Orchestrator route action 09:42,
  Compliance/Risk task, Finance/tax task, supplier-visible correction task ("Please upload a clearer image of your cancelled cheque.").
- Evidence history of that case: 7 chronological audit entries (09:12, 09:30, 09:35, 09:41, 09:42, 09:44, 10:05 UTC) from `seed_data/b2_kyc_audit.py`:
  4 `agent_assistance`, 1 `accountable_human_outcome`, 2 supplier actions as `system_event`.
- Logins: `anita.rao` supplier status; `ravi.kulkarni` (other supplier, 404); `kiran.shah` KYC list; `meera.iyer` request KYC + own-case audit/report;
  `sana.owner` / `arjun.audit` / `rahul.menon` audit and reports; `farah.khan`, `admin` get 403 on audit and reports.
- Wire note: B1's held-case seed no longer writes its own four audit rows; `b2_kyc_audit.py` owns the case trail.
