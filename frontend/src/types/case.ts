import type { Page } from './common';

export type CaseStatus = 'Open' | 'Held' | 'Withdrawn';
export type RegistrationGateStatus = 'Draft' | 'Submitted' | 'Validation Held' | 'Validated' | 'Resubmission Required';

/** OnboardingCase in openapi.yaml. Staff-only fields are absent from supplier responses. */
export interface OnboardingCase {
  case_id: string;
  case_reference: string;
  supplier_org_id: string;
  case_status: CaseStatus;
  current_stage: 'Registration';
  hold_reason_code?: string | null;
  hold_explanation?: string | null;
  next_action_text?: string | null;
  next_action_owner_role?: string | null;
  next_action_owner_user_id?: string | null;
  exception_route_summary?: string | null;
  created_by_user_id: string;
  created_at: string;
  updated_at: string;
  registration_gate_status?: RegistrationGateStatus;
}

export type OnboardingCasePage = Page<OnboardingCase>;
