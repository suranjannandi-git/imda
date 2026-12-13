import { useCallback, useEffect, useState } from 'react';
import { ApiError, apiClient } from '../../lib/api-client';
import type { OnboardingCase } from '../../types/case';
import type {
  EvidencePage,
  EvidenceReference,
  InformationItem,
  InformationItemPage,
  NotificationPage,
  RegistrationFieldDefinition,
  SubmissionPage,
  SubmissionResult,
  SupplierNotification,
  SupplierStatus,
  RegistrationSubmission,
} from '../../types/supplier';

export const COUNTRIES: ReadonlyArray<{ code: string; name: string }> = [
  { code: 'IN', name: 'India' },
  { code: 'SG', name: 'Singapore' },
  { code: 'AE', name: 'United Arab Emirates' },
  { code: 'GB', name: 'United Kingdom' },
  { code: 'US', name: 'United States' },
];

export function newKey(prefix: string): string {
  const rand =
    typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function'
      ? crypto.randomUUID()
      : `${Date.now()}-${Math.random().toString(16).slice(2)}`;
  return `${prefix}-${rand}`;
}

export function errorMessage(e: unknown, fallback: string): string {
  return e instanceof ApiError ? e.detail : fallback;
}

/** SHA-256 of a file as lowercase hex, computed in the browser. */
export async function sha256Hex(file: Blob): Promise<string> {
  const buffer = await file.arrayBuffer();
  const digest = await crypto.subtle.digest('SHA-256', buffer);
  return Array.from(new Uint8Array(digest))
    .map((b) => b.toString(16).padStart(2, '0'))
    .join('');
}

export async function uploadEvidence(caseId: string, file: File): Promise<EvidenceReference> {
  const integrity_reference = await sha256Hex(file);
  return apiClient.post<EvidenceReference>(`/cases/${caseId}/evidence`, {
    original_file_name: file.name,
    media_type: file.type || 'application/octet-stream',
    size_bytes: file.size,
    integrity_reference,
  });
}

export interface Identifiers {
  legal_entity_name: string;
  tax_identifier: string;
  country_code: string;
}

export function submitRegistration(caseId: string, body: Identifiers, key: string): Promise<SubmissionResult> {
  return apiClient.post<SubmissionResult>(`/cases/${caseId}/registration/submissions`, body, { idempotencyKey: key });
}

export function resubmitRegistration(
  caseId: string,
  body: Identifiers,
  kind: 'correction' | 'resubmission',
  reason: string | undefined,
  key: string,
): Promise<SubmissionResult> {
  return apiClient.post<SubmissionResult>(
    `/cases/${caseId}/registration/resubmissions`,
    { submission_kind: kind, correction_reason_code: reason, ...body },
    { idempotencyKey: key },
  );
}

export function identifiersOf(s: RegistrationSubmission | undefined): Identifiers {
  return {
    legal_entity_name: s?.legal_entity_name ?? '',
    tax_identifier: s?.tax_identifier ?? '',
    country_code: s?.country_code ?? 'IN',
  };
}

export type Loadable<T> = { kind: 'loading' } | { kind: 'error'; status: number; message: string } | { kind: 'ready'; data: T };

export interface CaseBundle {
  kase: OnboardingCase;
  items: InformationItem[];
  evidence: EvidenceReference[];
  submissions: RegistrationSubmission[];
  fields: RegistrationFieldDefinition[];
  status: SupplierStatus | null;
  notifications: SupplierNotification[];
}

async function loadBundle(caseId: string): Promise<CaseBundle> {
  const kase = await apiClient.get<OnboardingCase>(`/cases/${caseId}`);
  const [items, evidence, submissions, fields, status, notifications] = await Promise.all([
    apiClient.get<InformationItemPage>(`/cases/${caseId}/information-items`, { query: { current_only: 'true', limit: 200 } }),
    apiClient.get<EvidencePage>(`/cases/${caseId}/evidence`, { query: { limit: 200 } }),
    apiClient.get<SubmissionPage>(`/cases/${caseId}/registration/submissions`, { query: { limit: 200 } }),
    apiClient.get<RegistrationFieldDefinition[]>('/reference-data/registration-fields'),
    apiClient.get<SupplierStatus>(`/cases/${caseId}/supplier-status`).catch(() => null),
    apiClient.get<NotificationPage>(`/cases/${caseId}/notifications`).catch(() => ({ items: [] as SupplierNotification[] })),
  ]);
  return {
    kase,
    items: items.items,
    evidence: evidence.items,
    submissions: submissions.items,
    fields,
    status,
    notifications: notifications.items,
  };
}

/** Loads everything a supplier screen needs for one case; `reload` refreshes without flashing the loading state. */
export function useCaseBundle(caseId: string | undefined): { state: Loadable<CaseBundle>; reload: () => Promise<void> } {
  const [state, setState] = useState<Loadable<CaseBundle>>({ kind: 'loading' });

  const reload = useCallback(async (): Promise<void> => {
    if (!caseId) {
      setState({ kind: 'error', status: 404, message: 'Case not found' });
      return;
    }
    try {
      setState({ kind: 'ready', data: await loadBundle(caseId) });
    } catch (e: unknown) {
      setState({
        kind: 'error',
        status: e instanceof ApiError ? e.status : 0,
        message: errorMessage(e, 'The case could not be loaded.'),
      });
    }
  }, [caseId]);

  useEffect(() => {
    setState({ kind: 'loading' });
    void reload();
  }, [reload]);

  return { state, reload };
}

export function supplierNameOf(b: CaseBundle): string {
  const legal = b.items.find((i) => i.field_key === 'legal_entity_name');
  return legal?.value_text ?? b.submissions[b.submissions.length - 1]?.legal_entity_name ?? 'your organisation';
}

export function labelFor(fields: RegistrationFieldDefinition[], key: string): string {
  const found = fields.find((f) => f.field_key === key)?.label;
  if (found) return found;
  const text = key.replace(/_/g, ' ');
  return text.charAt(0).toUpperCase() + text.slice(1);
}
