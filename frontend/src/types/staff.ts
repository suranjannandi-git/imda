import type { OnboardingCase } from './case';

/** ReviewTask (staff view) from GET /review-tasks. */
export interface ReviewTask {
  task_id: string;
  case_id: string;
  gate_id: string;
  exception_id?: string | null;
  review_type: string;
  task_status: 'Open' | 'In Progress' | 'Dispositioned' | 'Cancelled' | string;
  accountable_route: string;
  owner_user_id?: string | null;
  required_action_text: string;
  supplier_visible: boolean;
  disposition_code?: string | null;
  disposition_note?: string | null;
  created_at: string;
  updated_at: string;
}

export type DispositionCode = 'resolved' | 'resubmission_requested' | 'escalated' | 'fallback_completed' | 'no_action_required';

export interface AgentAction {
  agent_action_id: string;
  case_id: string;
  agent_type: string;
  action_type: string;
  output_class: string;
  action_status: string;
  outcome_status?: string | null;
  advances_gate: boolean;
  occurred_at: string;
}

export interface AuditEvent {
  audit_event_id: number;
  case_id?: string | null;
  event_type: string;
  actor_type: 'user' | 'agent' | 'retained_system' | 'system' | string;
  agent_type?: string | null;
  outcome_class: string;
  source_reference?: string | null;
  purpose?: string | null;
  prior_status?: string | null;
  resulting_status?: string | null;
  reason_reference?: string | null;
  occurred_at: string;
}

export interface CaseCorrelation {
  case_id: string;
  supplier_reference: string;
  supplier_lifecycle_reference?: string | null;
  itsm_ticket_reference?: string | null;
  master_data_reference?: string | null;
  vendor_code_reference?: string | null;
  correlation_status: string;
}

export interface ItsmLink {
  itsm_link_id: string;
  ticket_reference: string;
  ticket_state: 'Open' | 'In Progress' | 'Closed' | 'Unknown' | string;
  is_ticket_status_only: boolean;
}

export interface StaffNotification {
  delivery_id: string;
  channel: string;
  delivery_status: string;
  followup_task_id?: string | null;
}

export interface ControlRoomCase {
  case_id: string;
  case_reference: string;
  supplier_reference: string;
  supplier_name: string;
  case_status: string;
  registration_gate_status?: string | null;
  hold_reason_code?: string | null;
  next_action_text?: string | null;
  pending_owner_role?: string | null;
  open_task_count: number;
  open_exception_count: number;
  oldest_open_item_raised_at?: string | null;
}

export interface ExceptionItem {
  exception_id: string;
  case_id: string;
  integration_work_id?: string | null;
  exception_type: string;
  failure_class: string;
  boundary_type?: string | null;
  resolution_status: string;
  accountable_queue: string;
  reconciliation_path: string;
  manual_fallback_reference?: string | null;
  raised_at: string;
  owner_assigned_at?: string | null;
}

export interface IntegrationWorkItem {
  integration_work_id: string;
  case_id: string;
  boundary_type: string;
  work_status: string;
  requested_at: string;
  request_sent_at?: string | null;
  response_received_at?: string | null;
  is_idempotent: boolean;
  attempt_count: number;
  max_attempts: number;
  manual_fallback_status: string;
}

export interface MeasureDefinition {
  measure_key: string;
  measure_name: string;
  definition_text: string;
  target_status: string;
}

export interface MeasureResult {
  definition: MeasureDefinition;
  groups: Array<{ label: string; value: number; unit?: string | null }>;
}

export interface CaseView {
  kase: OnboardingCase;
  supplierName: string | null;
  tasks: ReviewTask[] | null;
  agentActions: AgentAction[] | null;
  agentEvents: AuditEvent[] | null;
  correlation: CaseCorrelation | null;
  itsm: ItsmLink[] | null;
  notifications: StaffNotification[] | null;
}
