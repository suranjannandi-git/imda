# Graph Report - imda  (2026-12-13)

## Corpus Check
- 254 files · ~84,287 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 16 file(s) not represented in the graph (top: (none) 7, .example 3, .ini 2)

## Summary
- 2560 nodes · 7778 edges · 113 communities (85 shown, 28 thin omitted)
- Extraction: 91% EXTRACTED · 9% INFERRED · 0% AMBIGUOUS · INFERRED: 688 edges (avg confidence: 0.89)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `876ea555`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- Vendor Onboarding Portal
- Base
- with
- staff-api.ts
- test_auth_acceptance.py
- test_schema_constraints_integration.py
- test_pipeline_smoke_journey.py
- podSelector
- utcnow
- case_participants.py
- error_handlers.py
- key
- sqlalchemy_orm
- main.py
- .require_case_access
- AdapterEvidence
- b3_helpers.py
- Builder
- RequestLoggingMiddleware
- Backend (FastAPI modular monolith)
- Base
- auth-context.tsx
- vendor-onboarding-portal-backend
- render.tsx
- HomePage.tsx
- CaseLifecycleService
- test_journey_acceptance.py
- IntegrationWork
- containers
- compilerOptions
- ReviewTaskService
- sqlalchemy
- IdempotencyRepository
- containers
- request_logging.py
- SupplierRegistrationPage.tsx
- SupplierCaseStatusPage.tsx
- compilerOptions
- b3_schemas.py
- submitted_case
- RegistrationService
- playwright.config.ts
- scripts
- supplier-api.ts
- ExceptionService
- Frontend (React 18 + TypeScript + Vite)
- ReportingService
- healthcheck
- test_reports_acceptance.py
- conftest.py
- backend
- routers/registration.py
- containers
- wireframe_03_employee_case_view.spec.ts
- uuid
- journey_supplier_registration_to_validated.spec.ts
- login
- test_templates_service.py
- fastapi_testclient
- TASK-3 handoff: access, case boundaries, supplier registration (PB-001, PB-002)
- TASK-1 handoff: backend scaffold, database, shared fixtures
- AuthorizationService
- CurrentUser
- OrchestratorAgent
- ReviewTaskService
- PolicyService
- data
- itsm_links.py
- ingress.yaml
- test_audit_acceptance.py
- case_access_repository.py
- evidence.py
- b3_repository.py
- OrchestratorAgent
- test_access_acceptance.py
- kyc_checks.py
- typing
- test_registration_acceptance.py
- .dispatch
- production/kustomization.yaml
- package.json
- staging/kustomization.yaml
- UUID
- test_control_room_acceptance.py
- env.py
- eslint.config.js
- registration_schemas.py
- base/kustomization.yaml
- @vitejs/plugin-react
- test_layering.py
- health.py
- namespace.yaml
- Infrastructure (Kustomize)
- start.sh
- docker-entrypoint.sh
- stop.sh
- list_integration_work
- PrefillAgent
- .begin
- list_control_room_cases
- policy_references

## God Nodes (most connected - your core abstractions)
1. `CurrentUser` - 169 edges
2. `utcnow()` - 77 edges
3. `AuthorizationService` - 65 edges
4. `AuditEventIn` - 54 edges
5. `NotFoundError` - 49 edges
6. `CaseRepository` - 46 edges
7. `IntegrationWork` - 44 edges
8. `ExceptionService` - 44 edges
9. `AuditService` - 38 edges
10. `Base` - 37 edges

## Surprising Connections (you probably didn't know these)
- `Personas (password `ChangeMe!2026Demo`, source `app/seed_data/personas.py`)` --references--> `stable_id()`  [INFERRED]
  backend/.handoff/TASK-1.md → backend/app/seed_data/personas.py
- `Scaffold facts` --references--> `reset_settings_cache()`  [INFERRED]
  backend/.handoff/TASK-1.md → backend/app/config.py
- `Scaffold facts` --references--> `Settings`  [INFERRED]
  backend/.handoff/TASK-1.md → backend/app/config.py
- `Scaffold facts` --references--> `HealthService`  [INFERRED]
  backend/.handoff/TASK-1.md → backend/app/services/health_service.py
- `Scaffold facts` --references--> `AdapterEvidence`  [INFERRED]
  backend/.handoff/TASK-1.md → backend/app/adapters/base.py

## Import Cycles
- None detected.

## Communities (113 total, 28 thin omitted)

### Community 0 - "Vendor Onboarding Portal"
Cohesion: 0.20
Nodes (9): Configuration, Credentials (single source), Docker, Environments, Repository structure, Run locally (no Docker), Runtime contract, Tests (+1 more)

### Community 1 - "Base"
Cohesion: 0.18
Nodes (8): UtcDateTime, created_at_col(), fk(), in_list(), ts_col(), updated_at_col(), uuid_pk(), Scaffold facts

### Community 2 - "with"
Cohesion: 0.05
Nodes (40): defaults, env, runs-on, services, steps, run, DATABASE_URL, ENVIRONMENT (+32 more)

### Community 3 - "staff-api.ts"
Cohesion: 0.06
Nodes (65): AgentActionsTable(), Row, rows(), AGES, ControlRoomFilters(), Filters, NO_FILTERS, OWNERS (+57 more)

### Community 4 - "test_auth_acceptance.py"
Cohesion: 0.10
Nodes (25): configure_logging(), require_roles(), dependency(), auth_headers_for(), login(), protected(), _register_probes(), test_correlation_id_reused_or_generated() (+17 more)

### Community 5 - "test_schema_constraints_integration.py"
Cohesion: 0.17
Nodes (21): Factories, _seq(), _rejected(), test_agent_action_can_never_advance_gate(), test_agent_action_pairing_and_kyc_outcome(), test_all_23_tables_exist_with_named_checks(), test_audit_agent_rules(), test_every_foreign_key_column_is_indexed() (+13 more)

### Community 6 - "test_pipeline_smoke_journey.py"
Cohesion: 0.06
Nodes (39): _alembic(), _annotation_kind(), _column_kind(), _env_py_text(), _foreign_key(), _has_alembic_version(), _last_name(), _mapped_columns() (+31 more)

### Community 7 - "podSelector"
Cohesion: 0.07
Nodes (38): NetworkPolicy default-deny-ingress, NetworkPolicy backend-ingress, NetworkPolicy frontend-ingress, NetworkPolicy database-egress-only-from-backend, ports, namespaceSelector, podSelector, from (+30 more)

### Community 8 - "utcnow"
Cohesion: 0.06
Nodes (35): utcnow(), AuthenticationError, InactivityTimeoutError, RateLimitedError, SessionExpiredError, SessionRevokedError, LoginAttempt, SessionRecord (+27 more)

### Community 9 - "case_participants.py"
Cohesion: 0.13
Nodes (12): DuplicateError, CaseParticipant, assign_participant(), create_user(), list_participants(), revoke_participant(), CaseParticipantCreate, CaseParticipantOut (+4 more)

### Community 10 - "error_handlers.py"
Cohesion: 0.14
Nodes (9): _domain_handler(), handler(), register_error_handlers(), http_handler(), unhandled_handler(), validation_handler(), value_error_handler(), _response() (+1 more)

### Community 11 - "key"
Cohesion: 0.19
Nodes (19): key(), new_case(), submit(), test_manual_entry_and_confirmation_flow_over_http(), test_prefill_source_conflict_creates_fallback(), test_prefill_with_open_source_policy_creates_fallback_and_queries_nothing(), test_prefill_with_ratified_policy_writes_proposed_items(), test_proposal_cannot_satisfy_required_field() (+11 more)

### Community 12 - "sqlalchemy_orm"
Cohesion: 0.09
Nodes (8): DomainError, ForbiddenError, GuardFailedError, IdempotencyConflictError, InvalidTransitionError, NotFoundError, ValidationFailedError, AuditEventIn

### Community 13 - "main.py"
Cohesion: 0.08
Nodes (13): get_settings(), reset_settings_cache(), Settings, build_engine(), create_app(), lifespan(), _maybe_seed(), setup_tracing() (+5 more)

### Community 14 - ".require_case_access"
Cohesion: 0.19
Nodes (3): EvidenceReference, InformationItem, InformationService

### Community 15 - "AdapterEvidence"
Cohesion: 0.11
Nodes (10): AdapterEvidence, BaseAdapter, _evidence(), _HttpMixin, ItsmAdapter, MdgAdapter, NotificationAdapter, OfficialSourcesAdapter (+2 more)

### Community 16 - "b3_helpers.py"
Cohesion: 0.08
Nodes (31): ids(), key(), ratify_channel_consent(), test_assign_owner_within_target_queue(), test_finance_reviewer_sees_only_own_queue(), test_manual_fallback_is_idempotent_and_roles_checked(), test_no_resolvable_owner_goes_to_system_owner_queue(), test_raise_assigns_owner_within_target_and_dedupes() (+23 more)

### Community 17 - "Builder"
Cohesion: 0.10
Nodes (29): at(), Builder, case_exists(), ensure_orgs_and_fields(), has_user(), uid(), user_id(), _identifiers() (+21 more)

### Community 19 - "Backend (FastAPI modular monolith)"
Cohesion: 0.33
Nodes (5): Backend (FastAPI modular monolith), Configuration, Demo credentials (local/dev/test only), Layout, Run locally (no Docker)

### Community 20 - "Base"
Cohesion: 0.24
Nodes (5): Base, UserAccount, PolicyReference, RegistrationFieldDefinition, ReviewTask

### Community 21 - "auth-context.tsx"
Cohesion: 0.19
Nodes (11): KYC_ROLES, VALIDATE_ROLES, API_BASE, apiClient, ApiError, AuthBridge, bridge, buildUrl() (+3 more)

### Community 29 - "render.tsx"
Cohesion: 0.07
Nodes (43): registerAuthBridge(), AuthContext, AuthContextValue, AuthProvider(), readStored(), StoredSession, DEMO_LOGINS, DEMO_PASSWORD (+35 more)

### Community 30 - "HomePage.tsx"
Cohesion: 0.09
Nodes (35): dependencies, react@^18.3.1, react-dom@^18.3.1, react-router-dom@^6.28.0, App(), guarded(), RequireAuth(), Layout() (+27 more)

### Community 31 - "CaseLifecycleService"
Cohesion: 0.15
Nodes (9): create_case(), get_case(), get_correlation(), list_cases(), CaseCorrelationOut, OnboardingCaseCreate, OnboardingCaseOut, SupplierCaseOut (+1 more)

### Community 32 - "test_journey_acceptance.py"
Cohesion: 0.23
Nodes (20): Acceptance checklist: PB-001, PB-002, PB-003, PB-013, PB-014, PB-001 Access control and case boundaries, PB-002 Supplier registration, PB-003 KYC outcomes, PB-013 Routed tasks, exceptions and operations view, PB-014 Audit, reconciliation and reporting, confirm_identifiers(), gate_status() (+12 more)

### Community 33 - "IntegrationWork"
Cohesion: 0.13
Nodes (4): IntegrationWork, IntegrationWorkService, run_work(), test_work_claim_is_exclusive_until_lease_expires()

### Community 34 - "containers"
Cohesion: 0.06
Nodes (36): env, envFrom, image, livenessProbe, name, ports, readinessProbe, resources (+28 more)

### Community 35 - "compilerOptions"
Cohesion: 0.12
Nodes (15): compilerOptions, isolatedModules, jsx, lib, module, moduleResolution, noEmit, noFallthroughCasesInSwitch (+7 more)

### Community 36 - "ReviewTaskService"
Cohesion: 0.16
Nodes (13): assign_review_task(), create_review_task(), disposition_review_task(), get_review_task(), list_review_tasks(), request_manual_support(), ControlRoomCaseOut, ManualSupportRequest (+5 more)

### Community 37 - "sqlalchemy"
Cohesion: 0.11
Nodes (9): upgrade(), upgrade(), upgrade(), upgrade(), upgrade(), upgrade(), downgrade(), _insert_if_absent() (+1 more)

### Community 39 - "containers"
Cohesion: 0.07
Nodes (30): image, name, ports, readinessProbe, resources, apiVersion, kind, metadata (+22 more)

### Community 40 - "request_logging.py"
Cohesion: 0.08
Nodes (8): get_correlation_id(), set_correlation_id(), CorrelationMiddleware, _is_sensitive(), redact_processor(), clean(), SecurityHeadersMiddleware, test_redaction_processor_masks_sensitive_keys()

### Community 41 - "SupplierRegistrationPage.tsx"
Cohesion: 0.09
Nodes (34): DEFERRED_GATES, GatesTable(), CHANNEL_LABELS, ItsmNoticesCard(), noticeBadge(), ticketBadge(), CaseStatusCard(), gateText() (+26 more)

### Community 42 - "SupplierCaseStatusPage.tsx"
Cohesion: 0.11
Nodes (38): CaseActionsCard(), recordValidated(), requestKyc(), DispositionForm(), submit(), CorrectResubmitForm(), submit(), WHAT (+30 more)

### Community 43 - "compilerOptions"
Cohesion: 0.18
Nodes (10): compilerOptions, lib, module, moduleResolution, noEmit, skipLibCheck, strict, target (+2 more)

### Community 44 - "b3_schemas.py"
Cohesion: 0.19
Nodes (11): assign_owner(), get_exception(), list_exceptions(), manual_fallback(), raise_exception(), resolve_exception(), ExceptionCreate, ExceptionOut (+3 more)

### Community 45 - "submitted_case"
Cohesion: 0.26
Nodes (12): add_participant(), kyc_checks(), permit_sources(), submitted_case(), test_completed_check_has_source_attribution(), test_every_kyc_action_row_has_advances_gate_false(), test_idempotent_request_replays_without_second_check(), test_kyc_access_rules() (+4 more)

### Community 46 - "RegistrationService"
Cohesion: 0.17
Nodes (4): LifecycleGate, RegistrationSubmission, get_corr(), RegistrationService

### Community 48 - "scripts"
Cohesion: 0.29
Nodes (7): scripts, build, dev, e2e, lint, preview, test

### Community 49 - "supplier-api.ts"
Cohesion: 0.09
Nodes (31): Props, Props, IdentifierErrors, IdentifiersCard(), IdentifierValues, Props, CaseBundle, COUNTRIES (+23 more)

### Community 52 - "ReportingService"
Cohesion: 0.08
Nodes (10): ReportMeasureDefinition, AuditEvent, AuditQueryRepository, ReportRepository, get_report_measure(), list_report_measures(), ReportGroup, ReportMeasureResult (+2 more)

### Community 53 - "healthcheck"
Cohesion: 0.08
Nodes (25): PIP_TARGET, build, depends_on, environment, args, context, condition, environment (+17 more)

### Community 54 - "test_reports_acceptance.py"
Cohesion: 0.33
Nodes (8): test_case_flow_counts_seeded_cases(), test_coordinator_report_is_scoped_to_own_cases(), test_definitions_present_with_no_target(), test_each_measure_identifies_definition_and_claims_no_target(), test_evidence_completeness_is_a_share(), test_pagination_and_as_of(), test_pending_age_and_handoffs_and_exceptions_from_seed(), test_roles_and_unknown_measure()

### Community 57 - "conftest.py"
Cohesion: 0.15
Nodes (13): Test fixtures (`tests/conftest.py`), auth_headers(), _headers(), client(), _copy_database(), db_session(), factories(), fake_adapter() (+5 more)

### Community 58 - "backend"
Cohesion: 0.09
Nodes (22): BACKEND_HOST, build, environment, ports, volumes, x-preview-port, args, context (+14 more)

### Community 59 - "routers/registration.py"
Cohesion: 0.26
Nodes (11): list_submissions(), record_validated(), request_correction(), request_validation(), resubmit(), _result(), submit(), IntegrationWorkOut (+3 more)

### Community 60 - "containers"
Cohesion: 0.09
Nodes (22): apiVersion, command, env, envFrom, image, name, kind, app (+14 more)

### Community 61 - "wireframe_03_employee_case_view.spec.ts"
Cohesion: 0.40
Nodes (3): CaseDto, openCase(), openCaseFromHome()

### Community 62 - "uuid"
Cohesion: 0.33
Nodes (16): current_user(), request_kyc(), _actions(), _tasks(), test_approve_creates_no_task_and_no_hold(), test_completed_kyc_action_needs_an_outcome(), test_open_source_permissions_query_no_source(), test_outcome_is_recorded_and_never_validates() (+8 more)

### Community 63 - "journey_supplier_registration_to_validated.spec.ts"
Cohesion: 0.15
Nodes (4): backendDir, Session, venvPython, venvPython

### Community 64 - "login"
Cohesion: 0.39
Nodes (5): test_every_persona_can_log_in(), test_health_liveness(), test_health_readiness(), test_login_through_helper(), test_routes_are_mounted_once_with_prefix()

### Community 65 - "test_templates_service.py"
Cohesion: 0.10
Nodes (20): SupplierMessageTemplate, TemplateRepository, get_supplier_status(), SupplierStatus, assert_template_safe(), SupplierStatusService, wording_violations(), _status() (+12 more)

### Community 67 - "fastapi_testclient"
Cohesion: 0.18
Nodes (9): sha256_of(), sha(), test_confirm_then_correct_chain(), test_constraint_agent_never_advances_gate(), test_constraint_proposed_requires_agent_and_satisfies_requires_confirmation(), test_constraint_validated_gate_needs_recorder(), test_evidence_duplicate_hash_refused_and_metadata_only(), test_seeded_registration_case_shape() (+1 more)

### Community 68 - "TASK-3 handoff: access, case boundaries, supplier registration (PB-001, PB-002)"
Cohesion: 0.33
Nodes (5): Endpoints, Flows started, Seed records and logins (password `ChangeMe!2026Demo`, from SEED_DEFAULT_PASSWORD), Shapes (key fields), TASK-3 handoff: access, case boundaries, supplier registration (PB-001, PB-002)

### Community 69 - "TASK-1 handoff: backend scaffold, database, shared fixtures"
Cohesion: 0.40
Nodes (4): Mounted paths, Personas (password `ChangeMe!2026Demo`, source `app/seed_data/personas.py`), Rules for later tasks, TASK-1 handoff: backend scaffold, database, shared fixtures

### Community 71 - "AuthorizationService"
Cohesion: 0.06
Nodes (17): AuditRepository, CaseRepository, RegistrationRepository, TaskRepository, AgentActionRepository, WorkRepository, AuditService, AuthorizationService (+9 more)

### Community 72 - "CurrentUser"
Cohesion: 0.28
Nodes (8): confirm_item(), correct_item(), create_item(), get_item(), list_items(), request_prefill(), CurrentUser, InformationItemOut

### Community 73 - "OrchestratorAgent"
Cohesion: 0.13
Nodes (9): AgentAction, KycRepository, KycAgent, Endpoints added, Local adapter double (outside production), Outcome routing (what a completed check does), Seed records and logins (password `ChangeMe!2026Demo`, see `backend/dev.env`), Shapes (+1 more)

### Community 74 - "ReviewTaskService"
Cohesion: 0.15
Nodes (3): SupplierTaskOut, CaseScope, ReviewTaskService

### Community 75 - "PolicyService"
Cohesion: 0.19
Nodes (3): PolicyRepository, PolicyService, PolicyView

### Community 76 - "data"
Cohesion: 0.12
Nodes (16): apiVersion, data, ADAPTER_MODE, CORS_ORIGINS, ENVIRONMENT, ITSM_BASE_URL, LOG_LEVEL, MDG_BASE_URL (+8 more)

### Community 77 - "itsm_links.py"
Cohesion: 0.10
Nodes (7): ItsmLink, ItsmRepository, list_itsm_links(), sync_itsm_work(), ItsmLinkOut, ItsmSyncRequest, ItsmService

### Community 78 - "ingress.yaml"
Cohesion: 0.12
Nodes (15): apiVersion, paths, kind, metadata, name, backend, path, pathType (+7 more)

### Community 79 - "test_audit_acceptance.py"
Cohesion: 0.32
Nodes (10): test_every_entry_identifies_case_actor_source_time_and_state(), test_filters(), test_held_case_trail_has_seven_chronological_entries(), test_no_update_or_delete_route_for_audit(), test_pagination_has_limit_and_offset(), test_procurement_coordinator_sees_only_own_cases(), test_single_event_roles_and_not_found(), test_state_changes_write_audit_rows() (+2 more)

### Community 82 - "b3_repository.py"
Cohesion: 0.22
Nodes (4): ControlRoomRepository, ControlRoomRow, IntegrationWorkQueryRepository, ControlRoomService

### Community 83 - "OrchestratorAgent"
Cohesion: 0.20
Nodes (4): OrchestratorAgent, test_actions_never_advance_gate(), test_orchestrator_cannot_resolve_its_own_exception(), test_orchestrator_has_no_gate_or_resolve_reference()

### Community 84 - "test_access_acceptance.py"
Cohesion: 0.35
Nodes (7): test_admin_creates_user_and_assigns_then_revocation_denies_next_request(), test_administrator_has_no_case_access_by_default(), test_cross_supplier_case_is_404_everywhere(), test_non_participant_staff_denied_but_read_wide_may_read(), test_reference_data_endpoints(), test_supplier_view_omits_internal_fields(), test_unauthorized_roles_get_403()

### Community 85 - "kyc_checks.py"
Cohesion: 0.36
Nodes (3): get_kyc_check(), list_kyc_checks(), request_kyc_check()

### Community 86 - "typing"
Cohesion: 0.07
Nodes (17): get_db(), get_current_user(), get_audit_event(), list_audit_events(), login(), logout(), LoginRequest, TokenResponse (+9 more)

### Community 87 - "test_registration_acceptance.py"
Cohesion: 0.44
Nodes (8): _brightline(), test_held_case_refused_naming_open_tasks_and_gate_unchanged(), test_seeded_registration_case_meets_guards_for_named_human(), test_validated_refused_for_each_unmet_guard_then_accepted(), test_validated_refused_with_open_finance_task(), test_validation_request_requeues_work(), _user_id(), _validated()

### Community 88 - ".dispatch"
Cohesion: 0.09
Nodes (11): NotificationDelivery, NotificationRepository, dispatch_notification(), list_notifications(), NotificationOut, SupplierNotificationOut, NotificationService, Endpoints (+3 more)

### Community 89 - "production/kustomization.yaml"
Cohesion: 0.12
Nodes (15): apiVersion, images, name, newName, newTag, kind, patches, patch (+7 more)

### Community 91 - "package.json"
Cohesion: 0.08
Nodes (32): devDependencies, autoprefixer@^10.4.20, eslint@^9.15.0, jsdom@^25.0.1, postcss@^8.4.49, tailwindcss@^3.4.15, @testing-library/dom@^10.4.0, @testing-library/jest-dom@^6.6.3 (+24 more)

### Community 92 - "staging/kustomization.yaml"
Cohesion: 0.12
Nodes (15): apiVersion, images, name, newName, newTag, kind, patches, patch (+7 more)

### Community 94 - "test_control_room_acceptance.py"
Cohesion: 0.47
Nodes (5): _page(), test_filters_and_pagination(), test_lists_four_cases_with_wireframe_ages(), test_omits_sensitive_fields(), test_role_limits()

### Community 95 - "env.py"
Cohesion: 0.47
Nodes (3): run_migrations_offline(), run_migrations_online(), _url()

### Community 96 - "eslint.config.js"
Cohesion: 0.22
Nodes (8): @eslint/js@^9.15.0, eslint-plugin-react-hooks@^5.0.0, globals@^15.12.0, typescript-eslint@^8.16.0, @eslint/js, eslint-plugin-react-hooks, globals, typescript-eslint

### Community 97 - "registration_schemas.py"
Cohesion: 0.18
Nodes (14): CorrectionRequestCreate, EvidenceDocumentCreate, EvidenceReferenceOut, InformationItemCorrection, InformationItemCreate, MessageTemplateOut, PolicyReferenceOut, PrefillRequest (+6 more)

### Community 98 - "base/kustomization.yaml"
Cohesion: 0.25
Nodes (7): apiVersion, kind, labels, pairs, namespace, app.kubernetes.io/part-of, resources

### Community 99 - "@vitejs/plugin-react"
Cohesion: 0.33
Nodes (4): vite@^7.0.0, @vitejs/plugin-react@^4.3.4, vite, @vitejs/plugin-react

### Community 100 - "test_layering.py"
Cohesion: 0.23
Nodes (12): _imports(), _modules(), test_adapters_import_no_domain_layers(), test_http_client_only_in_adapters(), test_models_import_no_higher_layer(), test_no_async_engine_or_forbidden_libs(), test_no_postgres_dialect_import_in_app_or_migrations(), test_repositories_import_no_service_router_or_schema() (+4 more)

### Community 101 - "health.py"
Cohesion: 0.26
Nodes (5): NotReadyError, liveness(), readiness(), HealthStatus, HealthService

### Community 102 - "namespace.yaml"
Cohesion: 0.40
Nodes (4): apiVersion, kind, metadata, name

### Community 107 - "list_integration_work"
Cohesion: 0.21
Nodes (3): get_integration_work(), list_integration_work(), retry_integration_work()

### Community 112 - "policy_references"
Cohesion: 0.47
Nodes (3): message_templates(), policy_references(), registration_fields()

## Knowledge Gaps
- **1 isolated node(s):** `vendor-onboarding-portal-backend`
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 746 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **28 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `CurrentUser` connect `CurrentUser` to `Base`, `test_auth_acceptance.py`, `case_participants.py`, `sqlalchemy_orm`, `.require_case_access`, `Base`, `CaseLifecycleService`, `IntegrationWork`, `ReviewTaskService`, `b3_schemas.py`, `submitted_case`, `RegistrationService`, `ExceptionService`, `ReportingService`, `routers/registration.py`, `uuid`, `test_templates_service.py`, `AuthorizationService`, `OrchestratorAgent`, `ReviewTaskService`, `itsm_links.py`, `evidence.py`, `b3_repository.py`, `kyc_checks.py`, `typing`, `.dispatch`, `UUID`, `list_integration_work`, `PrefillAgent`, `list_control_room_cases`, `policy_references`?**
  _High betweenness centrality (0.069) - this node is a cross-community bridge._
- **Are the 4 inferred relationships involving `CurrentUser` (e.g. with `require_roles()` and `logout()`) actually correct?**
  _`CurrentUser` has 4 INFERRED edges - model-reasoned connections that need verification._
- **What connects `vendor-onboarding-portal-backend` to the rest of the system?**
  _1 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `with` be split into smaller, more focused modules?**
  _Cohesion score 0.05365853658536585 - nodes in this community are weakly interconnected._
- **Why does `utcnow()` connect `utcnow` to `Base`, `test_auth_acceptance.py`, `test_schema_constraints_integration.py`, `case_participants.py`, `sqlalchemy_orm`, `.require_case_access`, `AdapterEvidence`, `Builder`, `CaseLifecycleService`, `IntegrationWork`, `RegistrationService`, `ExceptionService`, `ReportingService`, `conftest.py`, `ReviewTaskService`, `itsm_links.py`, `b3_repository.py`, `typing`, `.begin`?**
  _High betweenness centrality (0.031) - this node is a cross-community bridge._
- **Are the 4 inferred relationships involving `utcnow()` (e.g. with `created_at_col()` and `ts_col()`) actually correct?**
  _`utcnow()` has 4 INFERRED edges - model-reasoned connections that need verification._
- **Should `staff-api.ts` be split into smaller, more focused modules?**
  _Cohesion score 0.06426906426906427 - nodes in this community are weakly interconnected._