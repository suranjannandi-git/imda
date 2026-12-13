# Acceptance checklist: PB-001, PB-002, PB-003, PB-013, PB-014

Each criterion maps to the test(s) that prove it. `journey` = `backend/tests/test_journey_acceptance.py`. `e2e` = `frontend/e2e/`.

## PB-001 Access control and case boundaries

| Criterion | Tests |
|---|---|
| Authenticated participant gets only authorized role actions and case content; assignment is auditable | `journey::test_session_and_case_boundaries` (assignment audit `participant.assigned`); `test_access_acceptance.py`; `test_case_service.py` |
| Supplier requesting another supplier's case or internal deliberation is denied, no protected content | `journey::test_session_and_case_boundaries` (404 on case, information, supplier-status; 403 on kyc-checks, audit, control room); `e2e/journey_access_boundaries.spec.ts` (ravi.kulkarni); `e2e/wireframe_02_supplier_case_status.spec.ts` |
| Revoked or expired session is denied; password, token, authorization and login-rate controls | `journey::test_session_and_case_boundaries` (logout, then 401); `test_auth_acceptance.py`; `test_auth_service.py`; `e2e/journey_access_boundaries.spec.ts` (logout then redirect to login) |

## PB-002 Supplier registration

| Criterion | Tests |
|---|---|
| Required identifiers produce a uniquely correlated case | `journey::test_supplier_to_validated_journey_with_kyc_pending`; `test_registration_acceptance.py`; `e2e/journey_supplier_registration_to_validated.spec.ts` |
| MDG duplicate/block, tax, identity or source conflict holds and records an accountable Finance/tax or other owner action | `journey::test_mdg_conflict_routes_finance_task_and_validates_only_after_guards`; `test_registration_integration.py` |
| Proposed pre-fill cannot satisfy a required field; corrections and resubmissions keep prior states and attribution | `journey::test_supplier_to_validated_journey_with_kyc_pending` (Validated refused until confirmed); `test_information_acceptance.py`; `test_kyc_acceptance.py::test_resubmit_then_supplier_resubmission_keeps_prior_result_and_new_evidence` |

## PB-003 KYC outcomes

| Criterion | Tests |
|---|---|
| Only Approve, Resubmit or Pending is recorded with source attribution | `journey::test_kyc_approve_never_validates`; `test_kyc_acceptance.py::test_completed_check_has_source_attribution` |
| Pending, unavailable or conflicting evidence creates a Compliance/Risk or fallback action; no inferred success | `journey::test_supplier_to_validated_journey_with_kyc_pending`; `test_kyc_acceptance.py::test_unavailable_source_creates_fallback_without_inferring_success`; `e2e/journey_supplier_registration_to_validated.spec.ts` |
| Resubmit then correction keeps new evidence and prior result; no automated result clears the gate | `test_kyc_acceptance.py::test_resubmit_then_supplier_resubmission_keeps_prior_result_and_new_evidence`; `journey::test_orchestrator_and_agents_cannot_write_a_gate`; `test_orchestrator_service.py` |

## PB-013 Routed tasks, exceptions and operations view

| Criterion | Tests |
|---|---|
| A due accountable action becomes a case-correlated task with gate, owner and action | `journey::test_supplier_to_validated_journey_with_kyc_pending`; `test_review_task_service.py`; `test_routing_acceptance.py` |
| ITSM, notification failure or unavailable/conflicting integration records correlation, owner, reconciliation path and manual fallback without inferring success | `journey::test_notification_failure_creates_followup_and_exception`; `journey::test_itsm_closure_leaves_gate_unchanged`; `test_itsm_acceptance.py`; `test_notification_service.py`; `test_exception_service.py`; `e2e/journey_exception_fallback_control_room.spec.ts` |
| Operations user sees holds, pending owners and exceptions without unauthorized sensitive detail | `journey::test_control_room_exceptions_and_reports_are_authorised_and_define_measures`; `test_control_room_acceptance.py`; `e2e/wireframe_04_control_room_audit.spec.ts` |

## PB-014 Audit, reconciliation and reporting

| Criterion | Tests |
|---|---|
| Material events record context, actor, source, time, prior/resulting state and assistance versus accountable decision | `journey::test_supplier_to_validated_journey_with_kyc_pending` (audit rows, outcome classes); `test_audit_acceptance.py` |
| Authorized system owner can locate identifiers, timing, error and manual-fallback evidence | `journey::test_control_room_exceptions_and_reports_are_authorised_and_define_measures`; `e2e/journey_exception_fallback_control_room.spec.ts` |
| Reports identify measure definitions and claim no unapproved targets | `journey::test_control_room_exceptions_and_reports_are_authorised_and_define_measures`; `test_reports_acceptance.py`; `e2e/wireframe_04_control_room_audit.spec.ts` |
