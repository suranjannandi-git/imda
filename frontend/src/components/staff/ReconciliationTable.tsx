import type { CaseCorrelation, ExceptionItem, IntegrationWorkItem, ItsmLink } from '../../types/staff';
import { DataTable } from '../ui/DataTable';
import { BOUNDARY_LABELS, capitalise, routeLabel, timeHm } from './staff-api';

export interface ReconRow {
  exception: ExceptionItem;
  caseReference: string;
  work: IntegrationWorkItem | undefined;
}

export function buildRows(exceptions: ExceptionItem[], work: IntegrationWorkItem[], refs: Map<string, string>): ReconRow[] {
  const byId = new Map(work.map((w) => [w.integration_work_id, w]));
  return exceptions
    .filter((x) => x.resolution_status !== 'Resolved')
    .map((x) => ({
      exception: x,
      caseReference: refs.get(x.case_id) ?? x.case_id.slice(0, 8),
      work: x.integration_work_id ? byId.get(x.integration_work_id) : undefined,
    }));
}

function times(r: ReconRow): string {
  const w = r.work;
  if (!w) return `${timeHm(r.exception.raised_at)} / no request recorded`;
  const sent = timeHm(w.request_sent_at ?? w.requested_at);
  return `${sent} / ${w.response_received_at ? timeHm(w.response_received_at) : 'no response'}`;
}

function retries(r: ReconRow): string {
  const w = r.work;
  if (!w) return '–';
  return `${w.attempt_count} of ${w.max_attempts}${w.is_idempotent ? '' : ', ambiguous call not retried'}`;
}

function assignedWithin(rows: ReconRow[], minutes: number): boolean {
  return (
    rows.length > 0 &&
    rows.every((r) => r.exception.owner_assigned_at && new Date(r.exception.owner_assigned_at).getTime() - new Date(r.exception.raised_at).getTime() <= minutes * 60_000)
  );
}

export function ReconciliationTable({
  rows,
  unavailable,
  caseForIds,
  related,
}: {
  rows: ReconRow[];
  unavailable: boolean;
  caseForIds: string | null;
  related: { correlation: CaseCorrelation | null; itsm: ItsmLink[] | null } | null;
}) {
  return (
    <section className="card" aria-labelledby="rec">
      <h2 id="rec">Integration reconciliation</h2>
      {unavailable ? (
        <p className="hint">Integration exceptions are not available for your role.</p>
      ) : rows.length === 0 ? (
        <p role="status">No unresolved integration exceptions.</p>
      ) : (
        <DataTable caption="Exceptions raised by retained-system boundaries" label="Integration reconciliation">
          <thead>
            <tr>
              <th scope="col">Case</th>
              <th scope="col">Boundary</th>
              <th scope="col">Failure</th>
              <th scope="col">Request / response time (UTC)</th>
              <th scope="col">Retries</th>
              <th scope="col">Reconciliation owner</th>
              <th scope="col">Manual fallback</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.exception.exception_id}>
                <th scope="row">{r.caseReference}</th>
                <td>{BOUNDARY_LABELS[r.exception.boundary_type ?? ''] ?? '–'}</td>
                <td>{capitalise(r.exception.exception_type)}</td>
                <td>{times(r)}</td>
                <td>{retries(r)}</td>
                <td>
                  {routeLabel(r.exception.accountable_queue)}
                  {r.exception.owner_assigned_at ? ` (assigned ${timeHm(r.exception.owner_assigned_at)})` : ' (not yet assigned)'}
                </td>
                <td>
                  {r.exception.manual_fallback_reference ? `Active: ${r.exception.manual_fallback_reference}` : `Open: ${r.exception.reconciliation_path}`}
                </td>
              </tr>
            ))}
          </tbody>
        </DataTable>
      )}
      {rows.length > 0 && (
        <p className="hint">
          {assignedWithin(rows, 5) ? 'Exception and owner were assigned within 5 minutes. ' : 'Some exceptions have no owner assigned within 5 minutes. '}
          No result is read as success.
        </p>
      )}
      {caseForIds && related && (
        <p>
          <strong>Related identifiers for {caseForIds}:</strong> Supplier Lifecycle {related.correlation?.supplier_lifecycle_reference ?? 'not available'}; ITSM{' '}
          {related.itsm?.[0]?.ticket_reference ?? related.correlation?.itsm_ticket_reference ?? 'none'}; master-data record{' '}
          {related.correlation?.master_data_reference ?? 'not yet assigned'}; vendor-code reference {related.correlation?.vendor_code_reference ?? 'none'}.
        </p>
      )}
    </section>
  );
}
