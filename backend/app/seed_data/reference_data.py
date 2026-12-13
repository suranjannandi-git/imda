"""Reference data mirrored from schema.sql group 8 (policy keys, field catalogue, templates, measures)."""

from __future__ import annotations

# (policy_key, domain, description, value_text, value_status, decision_owner, source_reference)
POLICIES: list[tuple[str, str, str, str | None, str, str, str]] = [
    ("auth.login_rate_limit", "security", "Maximum failed logins per account and source IP in a rolling window, then HTTP 429", "10 failed attempts per rolling 15 minutes", "Proposed Target", "Information Security", "NFR-012"),
    ("auth.session_inactivity_timeout", "security", "Inactivity period after which a session is rejected", None, "Open Decision", "Information Security", "NFR-011"),
    ("auth.session_absolute_lifetime", "security", "Maximum session lifetime regardless of activity", None, "Open Decision", "Information Security", "NFR-011"),
    ("auth.staff_identity_provider", "security", "Enterprise single sign-on for staff, if any", None, "Open Decision", "Identity owner", "NFR-011"),
    ("access.supplier_access_default_duration", "security", "Default end date for time-bounded supplier participation", None, "Open Decision", "Procurement and Security", "FR-004"),
    ("exception.owner_assignment_target", "integration", "Time within which an exception is visible with an assigned reconciliation owner", "5 minutes", "Proposed Target", "Integration owners", "NFR-043"),
    ("integration.retry_parameters", "integration", "Retry count, back-off and claim lease for adapter work", None, "Open Decision", "Integration owners", "NFR-041"),
    ("integration.timeouts", "integration", "Per-boundary request timeouts", None, "Open Decision", "Integration owners", "NFR-041"),
    ("idempotency.retention", "integration", "How long idempotency records are kept", None, "Open Decision", "Records owner", "NFR-041"),
    ("kyc.source_permissions", "compliance", "Which official sources the KYC and Pre-fill Agents may query, and for what purpose", None, "Open Decision", "Compliance/Risk and Legal", "NFR-016"),
    ("kyc.confidence_threshold", "compliance", "Agent confidence level below which a result routes to a human", None, "Open Decision", "Compliance/Risk", "FR-044"),
    ("registration.field_definitions", "registration", "Registration fields, required-ness and evidence list", None, "Open Decision", "Procurement and Finance/tax", "FR-008, REG-C01"),
    ("review.finance_tax_routing", "routing", "Finance/tax routing rules for supplier-master, tax, payment and bank discrepancies", None, "Open Decision", "Finance/tax", "FR-043"),
    ("review.compliance_risk_routing", "routing", "Compliance/Risk routing for Pending KYC and source fallback", None, "Open Decision", "Compliance/Risk", "FR-010"),
    ("notification.channel_consent", "notification", "Consent policy per channel (email, messaging, SMS)", None, "Open Decision", "Privacy", "WFN-C01"),
    ("notification.channel_preference", "notification", "Supplier channel preference policy", None, "Open Decision", "Privacy and Procurement", "WFN-C01"),
    ("notification.failed_delivery_escalation", "notification", "Escalation owner and timing for failed delivery", None, "Open Decision", "Procurement Operations", "WFN-C01"),
    ("retention.audit_events", "records", "Retention period for audit events; automated deletion is blocked until decided", None, "Open Decision", "Records and Legal", "NFR-040"),
    ("retention.case_records", "records", "Retention period for case, information and evidence records", None, "Open Decision", "Records, Legal and Privacy", "ARR-C01"),
    ("retention.notification_deliveries", "records", "Retention period for notification delivery records", None, "Open Decision", "Privacy", "ARR-C01"),
    ("retention.sessions", "records", "Window after expiry before session hashes are purged", None, "Open Decision", "Information Security", "NFR-011"),
    ("data_rights.applicability", "records", "Whether export and deletion obligations apply and the fulfilment period", None, "Open Decision", "Legal, Privacy and Records", "NFR-017"),
    ("evidence.content_storage_location", "records", "Where uploaded evidence content is held", None, "Open Decision", "Records and Security", "ARR-C01"),
    ("reporting.baselines", "reporting", "Baselines and targets for outcome measures", None, "Open Decision", "Accountable report owners", "FR-041, BR-006"),
]

# (field_key, label, is_required, classification, display_order)
FIELD_DEFINITIONS: list[tuple[str, str, bool, str, int]] = [
    ("legal_entity_name", "Legal entity name", True, "Confidential", 10),
    ("tax_identifier", "Tax identifier", True, "Confidential", 20),
    ("country_code", "Country of registration", True, "Confidential", 30),
    ("business_registration_number", "Business registration number", False, "Confidential", 40),
    ("registered_address", "Registered address", False, "Confidential", 50),
    ("contact_name", "Primary contact name", False, "Confidential", 60),
    ("contact_email", "Primary contact email", False, "Confidential", 70),
    ("bank_account_holder", "Bank account holder", False, "Confidential", 80),
    ("bank_account_reference", "Bank account reference", False, "Confidential", 90),
]

# (template_key, channel_scope, hold_reason_code, subject_text, body_text, requested_action_text)
MESSAGE_TEMPLATES: list[tuple[str, str, str | None, str, str, str]] = [
    ("registration_received", "any", None, "We have received your registration", "Your registration details have been received and your case reference is shown in the portal. This is not an approval.", "Sign in to review the status of your case."),
    ("registration_in_progress", "any", "identity_conflict", "More time is needed for your registration", "Your registration is being checked. We will tell you if anything is needed from you.", "No action is needed now."),
    ("registration_source_delay", "any", "source_unavailable", "Your registration check is taking longer", "A check on your registration is taking longer than expected. Your submission is safe.", "No action is needed now."),
    ("registration_confirm_proposals", "any", "unconfirmed_proposals", "Please confirm your details", "Some values were suggested from your documents. They count only after you confirm them.", "Sign in and confirm or correct the suggested values."),
    ("registration_more_evidence", "any", "missing_evidence", "More information is needed", "We need an additional document or detail to continue your registration.", "Sign in and upload the requested item."),
    ("registration_correction_requested", "any", "kyc_resubmit", "Please correct and resubmit", "One or more details need to be corrected and submitted again.", "Sign in, correct the flagged details and resubmit."),
    ("registration_under_review", "any", "kyc_pending", "Your registration is under review", "Your registration is being reviewed. We will contact you if anything is needed from you.", "No action is needed now."),
    ("registration_manual_support", "any", None, "Help is available", "If you cannot complete a step online, you can ask for help. Your case reference stays with your request.", "Use the manual support option in the portal."),
]

# (measure_key, measure_name, definition_text, source_entities, definition_owner)
REPORT_MEASURES: list[tuple[str, str, str, str, str]] = [
    ("case_flow", "Case flow", "Count of cases by case status and registration gate status at the report date, from onboarding_cases and lifecycle_gates.", "onboarding_cases, lifecycle_gates", "Procurement Operations"),
    ("pending_age", "Pending age", "Elapsed time from the creation of each open review task or exception to the report date, from review_tasks and exception_reconciliations.", "review_tasks, exception_reconciliations", "Procurement Operations"),
    ("handoff_count", "Handoffs", "Number of review tasks created per case, by accountable route.", "review_tasks", "Procurement Operations"),
    ("evidence_completeness", "Evidence completeness", "Share of required registration fields with a supplier-confirmed, corrected, verified or authoritative information item, from registration_field_definitions and information_items.", "registration_field_definitions, information_items", "Procurement Operations"),
    ("exception_patterns", "Exception patterns", "Count of exceptions by exception type, boundary and failure class.", "exception_reconciliations", "Integration owners"),
]
