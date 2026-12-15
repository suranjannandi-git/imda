# TASK-3 handoff: access, case boundaries, supplier registration (PB-001, PB-002)

API prefix: /api/v1 (every route below is mounted once under it). Errors are `{"detail": "..."}` (400/401/403/404/422/429).
Lists return `{items, total, limit, offset}` (limit 1..200, default 50). Send `Authorization: Bearer <access_token>` from `POST /api/v1/auth/login`.
Operations marked (Idem) need an `Idempotency-Key` header (8 to 128 characters; missing = 422; same key + different body = 400; same key + same body replays the first result).

## Endpoints

POST /api/v1/users — administrator only. Body `{login_name, password(min 12), display_name, user_type: supplier|staff, base_role, supplier_org_id?}`. 201 `UserAccount` (no password hash). Duplicate login = 400.
GET /api/v1/cases/{case_id}/participants — query `participation_status`, `limit`, `offset`. Roles: procurement_coordinator (participant), system_owner/audit_reviewer (participant or read-wide), administrator. Page of CaseParticipant.
POST /api/v1/cases/{case_id}/participants — body `{user_id, participant_role, starts_at?, ends_at?}`. procurement_coordinator (participant) or administrator. 201 CaseParticipant. Repeat (case, user, role) = 400. Audited.
POST /api/v1/cases/{case_id}/participants/{participant_id}/revoke — body `{revocation_reason}`. 200 CaseParticipant (repeat returns same record). Revoked staff get 403 on the next request (read-wide roles keep read access).
POST /api/v1/cases — (Idem, scope case_create). Body `{legal_entity_name, tax_identifier, country_code, supplier_org_id?}`. supplier_user (own org, taken from the session) or procurement_coordinator (creates or reuses the supplier organisation by tax id + country). 201 OnboardingCase with `registration_gate_status: "Draft"`; also creates the correlation row.
GET /api/v1/cases — query `case_status, supplier_org_id, case_reference, supplier_lifecycle_reference, itsm_ticket_reference, master_data_reference, limit, offset`. Suppliers: own organisation only. Staff: cases they actively participate in; operations_user, system_owner, audit_reviewer: all.
GET /api/v1/cases/{case_id} — OnboardingCase (staff) or the supplier projection (no `hold_explanation`, no `exception_route_summary`, no `next_action_owner_user_id`). Other supplier's case = 404. Includes `registration_gate_status`.
GET /api/v1/cases/{case_id}/correlation — CaseCorrelation (`supplier_reference, supplier_lifecycle_reference, itsm_ticket_reference, master_data_reference, vendor_code_reference, correlation_status`). Roles: system_owner, operations_user, procurement_coordinator (participant), audit_reviewer. No endpoint sets a vendor code.
POST /api/v1/cases/{case_id}/registration/submissions — (Idem, registration_submit). Body `{legal_entity_name, tax_identifier, country_code}`. 201 `{submission, gate, queued_work[]}`. Second initial submission = 400.
GET /api/v1/cases/{case_id}/registration/submissions — Page of RegistrationSubmission ordered by sequence_number.
POST /api/v1/cases/{case_id}/registration/resubmissions — (Idem, registration_resubmit). Body `{submission_kind: correction|resubmission, legal_entity_name, tax_identifier, country_code, correction_reason_code?}`. Allowed only while the gate is Resubmission Required or Validation Held, else 400. 201 same shape as submit.
POST /api/v1/cases/{case_id}/registration/validation-requests — (Idem, validation_request). No body. procurement_coordinator or system_owner (participant). 201 IntegrationWork (`mdg_validation_request`).
POST /api/v1/cases/{case_id}/registration/correction-requests — Body `{hold_reason_code, required_action_text, supplier_safe_action_text, template_key?}`. finance_tax_reviewer, compliance_risk_reviewer, procurement_coordinator (participants). 201 ReviewTask (supplier-visible `supplier_correction`). Gate becomes Resubmission Required; a repeat = 400; internal wording in the safe text = 422.
POST /api/v1/cases/{case_id}/registration/validated — Body `{authoritative_reference, outcome_source: human|retained_system, note?}`. procurement_coordinator or system_owner only. 200 LifecycleGate. Unmet guards = 400 with the names in `detail`: `validation_outcome_on_record`, `no_open_finance_tax_task`, `no_open_compliance_risk_task`, `required_field_not_confirmed:<field_key>`. A repeat on a Validated gate returns 200 unchanged.
GET /api/v1/cases/{case_id}/information-items — query `field_key, information_state, current_only, limit, offset`. Chronological, append-only history. Suppliers see Confidential and Supplier-visible permitted rows.
POST /api/v1/cases/{case_id}/information-items — (Idem, registration_submit). Body `{field_key, value_text, submission_id?}`. 201 InformationItem state `supplier_submitted` (never satisfies a field until confirmed).
GET /api/v1/cases/{case_id}/information-items/{information_id} — InformationItem.
POST /api/v1/cases/{case_id}/information-items/prefill-requests — Body `{evidence_id}`. 201 IntegrationWork (`official_source_prefill`), 200 if one is already active for that evidence. While policy `kyc.source_permissions` is open (the seeded state) no source is queried: the work is `Manual Fallback`, an agent action (advances_gate false) and a `source_fallback` task + exception are created.
POST /api/v1/cases/{case_id}/information-items/{information_id}/confirm — (Idem, information_confirm). supplier_user of the case only. 201 new `supplier_confirmed` item (supersedes the old one, `satisfies_required_field` true). Non-current item = 400.
POST /api/v1/cases/{case_id}/information-items/{information_id}/correct — (Idem, information_confirm). Body `{value_text, state_reason}`. 201 new `corrected` item superseding the old.
GET /api/v1/cases/{case_id}/evidence — query `evidence_type, limit, offset`. Metadata only. Suppliers see uploaded documents only.
POST /api/v1/cases/{case_id}/evidence — Body `{original_file_name, media_type, size_bytes, integrity_reference (lowercase 64-hex SHA256), information_id?}`. 201 EvidenceReference (`content_location_ref` null). Duplicate hash on the case = 400.
GET /api/v1/reference-data/registration-fields — any authenticated user; plain array of `{field_key, label, is_required, classification, display_order, definition_status, policy_key}`. Required: legal_entity_name, tax_identifier, country_code.
GET /api/v1/reference-data/message-templates — staff roles; plain array of templates.
GET /api/v1/reference-data/policy-references — system_owner, administrator, audit_reviewer; query `policy_domain, limit, offset`; Page.

## Shapes (key fields)
OnboardingCase: `case_id, case_reference, supplier_org_id, case_status (Open|Held|Withdrawn), current_stage, hold_reason_code, hold_explanation (staff), next_action_text, next_action_owner_role, exception_route_summary (staff), registration_gate_status, created_at, updated_at`.
InformationItem: `information_id, field_key, information_state (proposed|supplier_submitted|supplier_confirmed|corrected), value_text, source_type, source_reference, source_purpose, supersedes_information_id, agent_action_id, actor_user_id, satisfies_required_field, state_reason, captured_at`.
IntegrationWork: `integration_work_id, work_type, boundary_type, work_status, failure_class, attempt_count, max_attempts, external_reference, outcome_summary`.

## Flows started
- Submit: writes submission 1 (+ three supplier_submitted identifier items), gate Draft to Submitted, queues two rows `supplier_lifecycle_sync` and `mdg_validation_request` (status Queued in the 201 body) and writes audit `registration.submitted`. After the response a background task runs both through the local doubles: references go onto the correlation (status Matched), MDG results are stored as evidence. Doubles are deterministic by tax identifier: contains `CONFLICT` = tax conflict, `DUPLICATE` = duplicate block, `IDENTITY` = identity conflict, `TIMEOUT` = unavailable. A conflict sets the gate to Validation Held, the case to Held, raises an exception with an owner, and creates a `finance_tax_validation` task (identity conflict: `reconciliation_followup`, procurement operations). Unavailable sets hold `source_unavailable` (single attempt: retry is open policy).
- Nothing in this task writes Validated except `POST .../registration/validated`.
- Retry sweep runs in the app lifespan every `RETRY_SWEEP_INTERVAL_SECONDS` (not started when ENVIRONMENT=test).

## Seed records and logins (password `ChangeMe!2026Demo`, from SEED_DEFAULT_PASSWORD)
- Screen 1 (registration): login `anita.rao`. Case `VO-2026-004816` (Northwind, gate Submitted): 6 values: registered_address, date_of_incorporation, business_type, small_business_status, bank_account_holder = `proposed`; bank_account_number = `corrected` by the supplier (supersedes its proposal). Evidence `Certificate_of_incorporation.pdf`, `Cancelled_cheque.jpg`; MDG results "No duplicate found" / "Returned valid" at 13 Dec 2026 09:12 UTC. The wireframe's reference VO-2026-004817 belongs to the held case below because case references are unique.
- Screens 2-4 (held): `VO-2026-004817` Northwind, Validation Held, hold `kyc_pending`; tasks: Compliance/Risk KYC, Finance/tax bank discrepancy, supplier correction. Logins: `anita.rao` (supplier), `meera.iyer`, `farah.khan`, `kiran.shah` (participants).
- Other: `VO-2026-004809` Lakshmi Packaging Works (Submitted; `ravi.kulkarni`, used for cross-supplier 404), `VO-2026-004802` Brightline (Validation Held, tax_conflict, Finance/tax task), `VO-2026-004795` Harbor Metals (Validated by `meera.iyer`).
- Case ids are stable (uuid5); read them from `GET /api/v1/cases` as `meera.iyer` or `rahul.menon`.
- Extra non-required field definitions seeded for the wireframe: date_of_incorporation, business_type, small_business_status, bank_account_number.
