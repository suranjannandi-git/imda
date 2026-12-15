import { useCallback, useEffect, useRef, useState } from 'react';
import { ApiError, apiClient } from '../../lib/api-client';
import type { OnboardingCase } from '../../types/case';
import type { Page } from '../../types/common';
import type {
  AgentAction,
  AuditEvent,
  CaseCorrelation,
  CaseView,
  ControlRoomCase,
  ExceptionItem,
  IntegrationWorkItem,
  ItsmLink,
  MeasureDefinition,
  MeasureResult,
  ReviewTask,
  StaffNotification,
} from '../../types/staff';
import type { Loadable } from '../supplier/supplier-api';

export { newKey } from '../supplier/supplier-api';

export const NOT_PERMITTED = 'Your role is not permitted to view this information.';

export function failure(e: unknown, fallback: string): { status: number; message: string } {
  if (e instanceof ApiError) {
    return { status: e.status, message: e.status === 403 ? NOT_PERMITTED : e.detail };
  }
  return { status: 0, message: fallback };
}

/** A section that may be unavailable to the signed-in role must not break the whole screen. */
async function soft<T>(promise: Promise<T>): Promise<T | null> {
  try {
    return await promise;
  } catch {
    return null;
  }
}

/** Generic loader: runs `fn` on mount and whenever `reload` is called. */
export function useLoad<T>(fn: () => Promise<T>, deps: ReadonlyArray<unknown>): { state: Loadable<T>; reload: () => Promise<void> } {
  const [state, setState] = useState<Loadable<T>>({ kind: 'loading' });
  const fnRef = useRef(fn);
  fnRef.current = fn;
  const key = JSON.stringify(deps);

  const reload = useCallback(async (): Promise<void> => {
    try {
      setState({ kind: 'ready', data: await fnRef.current() });
    } catch (e: unknown) {
      const f = failure(e, 'The information could not be loaded.');
      setState({ kind: 'error', status: f.status, message: f.message });
    }
  }, []);

  useEffect(() => {
    void reload();
  }, [reload, key]);

  return { state, reload };
}

/** Mirrors the backend permission table (correlation.read, audit.read, audit.read_own_cases): other roles would only get a 403. */
const CORRELATION_ROLES = new Set(['system_owner', 'operations_user', 'procurement_coordinator', 'audit_reviewer']);
const AUDIT_LIST_ROLES = new Set(['audit_reviewer', 'system_owner', 'operations_user', 'procurement_coordinator']);

async function loadCaseView(caseId: string, role: string): Promise<CaseView> {
  const kase = await apiClient.get<OnboardingCase>(`/cases/${caseId}`);
  const [tasks, kyc, audit, correlation, itsm, notifications, submissions] = await Promise.all([
    soft(apiClient.get<Page<ReviewTask>>('/review-tasks', { query: { case_id: caseId, limit: 200 } })),
    soft(apiClient.get<Page<AgentAction>>(`/cases/${caseId}/kyc-checks`, { query: { limit: 200 } })),
    AUDIT_LIST_ROLES.has(role) ? soft(apiClient.get<Page<AuditEvent>>('/audit-events', { query: { case_id: caseId, outcome_class: 'agent_assistance', limit: 200 } })) : Promise.resolve(null),
    CORRELATION_ROLES.has(role) ? soft(apiClient.get<CaseCorrelation>(`/cases/${caseId}/correlation`)) : Promise.resolve(null),
    soft(apiClient.get<ItsmLink[]>(`/cases/${caseId}/itsm-links`)),
    soft(apiClient.get<Page<StaffNotification>>(`/cases/${caseId}/notifications`, { query: { limit: 200 } })),
    soft(apiClient.get<Page<{ legal_entity_name: string }>>(`/cases/${caseId}/registration/submissions`, { query: { limit: 200 } })),
  ]);
  const latest = submissions?.items[submissions.items.length - 1];
  return {
    kase,
    supplierName: latest?.legal_entity_name ?? null,
    tasks: tasks?.items ?? null,
    agentActions: kyc?.items ?? null,
    agentEvents: audit?.items.filter((e) => e.actor_type === 'agent' && e.agent_type !== 'kyc') ?? null,
    correlation,
    itsm,
    notifications: notifications?.items ?? null,
  };
}

export function useCaseView(caseId: string | undefined, role: string) {
  return useLoad<CaseView>(() => (caseId ? loadCaseView(caseId, role) : Promise.reject(new ApiError(404, 'Case not found'))), [caseId]);
}

export interface ControlRoomData {
  cases: ControlRoomCase[];
  exceptions: ExceptionItem[] | null;
  work: IntegrationWorkItem[] | null;
}

export function useControlRoom() {
  return useLoad<ControlRoomData>(async () => {
    const cases = await apiClient.get<Page<ControlRoomCase>>('/control-room/cases', { query: { limit: 200 } });
    const [exceptions, work] = await Promise.all([
      soft(apiClient.get<Page<ExceptionItem>>('/exceptions', { query: { limit: 200 } })),
      soft(apiClient.get<Page<IntegrationWorkItem>>('/integration-work', { query: { limit: 200 } })),
    ]);
    return { cases: cases.items, exceptions: exceptions?.items ?? null, work: work?.items ?? null };
  }, []);
}

export interface RelatedIds {
  correlation: CaseCorrelation | null;
  itsm: ItsmLink[] | null;
}

export async function loadRelatedIds(caseId: string): Promise<RelatedIds> {
  const [correlation, itsm] = await Promise.all([
    soft(apiClient.get<CaseCorrelation>(`/cases/${caseId}/correlation`)),
    soft(apiClient.get<ItsmLink[]>(`/cases/${caseId}/itsm-links`)),
  ]);
  return { correlation, itsm };
}

export interface ReportData {
  definitions: MeasureDefinition[];
  results: MeasureResult[];
}

export function useReport() {
  return useLoad<ReportData>(async () => {
    const definitions = await apiClient.get<MeasureDefinition[]>('/reports/measures');
    const results = await Promise.all(definitions.map((d) => soft(apiClient.get<MeasureResult>(`/reports/measures/${d.measure_key}`))));
    return { definitions, results: results.filter((r): r is MeasureResult => r !== null) };
  }, []);
}

/** Evidence history, newest first, paged. Page 0 holds the newest entries. */
export interface HistoryPage {
  items: AuditEvent[];
  total: number;
}

export async function loadHistory(caseId: string, pageIndex: number, pageSize: number): Promise<HistoryPage> {
  const probe = await apiClient.get<Page<AuditEvent>>('/audit-events', { query: { case_id: caseId, limit: 1, offset: 0 } });
  const total = probe.total;
  const end = Math.max(total - pageIndex * pageSize, 0);
  const offset = Math.max(end - pageSize, 0);
  const limit = end - offset;
  if (limit <= 0) return { items: [], total };
  const page = await apiClient.get<Page<AuditEvent>>('/audit-events', { query: { case_id: caseId, limit, offset } });
  return { items: [...page.items].reverse(), total: page.total };
}

/* ---------- display helpers ---------- */

export function timeHm(value: string | null | undefined): string {
  if (!value) return '–';
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return value;
  return d.toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit', timeZone: 'UTC' });
}

export function ageLabel(since: string | null | undefined, now: number = Date.now()): string {
  if (!since) return '–';
  const hours = Math.max(0, Math.floor((now - new Date(since).getTime()) / 3_600_000));
  if (hours < 24) return `${hours} h`;
  const days = Math.floor(hours / 24);
  const rest = hours % 24;
  return rest === 0 || days >= 3 ? `${days} d` : `${days} d ${rest} h`;
}

export function ageHours(since: string | null | undefined, now: number = Date.now()): number {
  if (!since) return 0;
  return Math.max(0, (now - new Date(since).getTime()) / 3_600_000);
}

const ROUTE_LABELS: Record<string, string> = {
  compliance_risk: 'Compliance/Risk queue',
  finance_tax: 'Finance/tax queue',
  procurement_operations: 'Procurement Operations',
  operations: 'Operations',
  system_owner: 'System owner',
  supplier: 'Supplier',
};

const ROLE_OWNER_LABELS: Record<string, string> = {
  compliance_risk_reviewer: 'Compliance/Risk queue',
  finance_tax_reviewer: 'Finance/tax queue',
  procurement_coordinator: 'Procurement Operations',
  operations_user: 'Operations',
  system_owner: 'System owner',
  supplier_user: 'Supplier',
};

export function routeLabel(route: string | null | undefined): string {
  if (!route) return 'Not assigned';
  return ROUTE_LABELS[route] ?? ROLE_OWNER_LABELS[route] ?? route.replace(/_/g, ' ');
}

export function ownerRoleLabel(role: string | null | undefined): string {
  if (!role) return 'Not assigned';
  return ROLE_OWNER_LABELS[role] ?? ROUTE_LABELS[role] ?? role.replace(/_/g, ' ');
}

export const HOLD_REASONS: Record<string, string> = {
  kyc_pending: 'Pending KYC',
  kyc_resubmit: 'KYC resubmission needed',
  tax_conflict: 'Tax result conflict',
  bank_discrepancy: 'Bank discrepancy',
  duplicate_block: 'Duplicate block',
  identity_conflict: 'Identity conflict',
  missing_evidence: 'Missing evidence',
  unconfirmed_proposals: 'Unconfirmed proposals',
  source_unavailable: 'Source unavailable',
  source_conflict: 'Source conflict',
  mdg_unavailable: 'Master-data check unavailable',
};

export function holdLabel(code: string | null | undefined): string {
  if (!code) return 'None';
  return HOLD_REASONS[code] ?? code.replace(/_/g, ' ').replace(/^./, (c) => c.toUpperCase());
}

export const BOUNDARY_LABELS: Record<string, string> = {
  supplier_lifecycle: 'Supplier Lifecycle',
  mdg_vendor_master: 'MDG',
  itsm: 'ITSM',
  official_sources: 'Official sources',
  notification_provider: 'Notification provider',
};

export const AGENT_LABELS: Record<string, string> = {
  orchestrator: 'Orchestrator Agent',
  prefill: 'Pre-fill Agent',
  kyc: 'KYC Agent',
};

export function capitalise(text: string): string {
  const spaced = text.replace(/_/g, ' ');
  return spaced.charAt(0).toUpperCase() + spaced.slice(1);
}
