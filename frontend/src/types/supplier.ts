import type { Page } from './common';
import type { OnboardingCase } from './case';

export type InformationState = 'proposed' | 'supplier_submitted' | 'supplier_confirmed' | 'corrected';

export interface InformationItem {
  information_id: string;
  case_id: string;
  field_key: string;
  information_state: InformationState;
  value_text: string | null;
  source_type: string;
  source_reference: string | null;
  source_purpose?: string | null;
  supersedes_information_id?: string | null;
  agent_action_id?: string | null;
  actor_user_id?: string | null;
  satisfies_required_field: boolean;
  state_reason?: string | null;
  captured_at: string;
}
export type InformationItemPage = Page<InformationItem>;

export interface EvidenceReference {
  evidence_id: string;
  case_id: string;
  information_id?: string | null;
  evidence_type: string;
  original_file_name: string | null;
  media_type: string | null;
  size_bytes: number | null;
  source_reference: string;
  integrity_reference?: string | null;
  observed_at: string;
  created_at: string;
}
export type EvidencePage = Page<EvidenceReference>;

export interface RegistrationSubmission {
  submission_id: string;
  case_id: string;
  sequence_number: number;
  submission_kind: 'initial' | 'correction' | 'resubmission';
  legal_entity_name: string;
  tax_identifier: string;
  country_code: string;
  correction_reason_code?: string | null;
  submitted_at: string;
}
export type SubmissionPage = Page<RegistrationSubmission>;

export interface SubmissionResult {
  submission: RegistrationSubmission;
  gate: { gate_status: string };
}

export interface RegistrationFieldDefinition {
  field_key: string;
  label: string;
  is_required: boolean;
  display_order: number;
}

export interface SupplierStatus {
  case_id: string;
  case_reference: string;
  stage: 'Registration';
  registration_status_text: string;
  requested_action_text?: string | null;
  resubmission_explanation?: string | null;
  proposals_awaiting_confirmation?: number;
  manual_support_available?: boolean;
  deferred_stages_text: string;
  updated_at?: string | null;
}

export interface SupplierNotification {
  delivery_id: string;
  channel: 'portal_inbox' | 'email' | 'sms' | string;
  delivery_status: string;
  subject_text: string | null;
  body_text: string | null;
  return_link_path?: string | null;
  queued_at: string;
}
export type NotificationPage = Page<SupplierNotification>;

export interface SupplierTask {
  task_id: string;
  case_id: string;
  task_status: string;
  supplier_safe_action_text?: string | null;
  created_at: string;
}

export type SupplierCase = OnboardingCase;

/** One row of the proposed-values table (the current item for a field). */
export interface ValueRow {
  item: InformationItem;
  label: string;
  confirmed: boolean;
}

export const IDENTIFIER_FIELDS: readonly string[] = ['legal_entity_name', 'tax_identifier', 'country_code'];
