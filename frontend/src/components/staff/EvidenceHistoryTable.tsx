import type { AuditEvent } from '../../types/staff';
import { Badge, type BadgeTone } from '../ui/Badge';
import { DataTable } from '../ui/DataTable';
import { AGENT_LABELS, capitalise, timeHm } from './staff-api';

function classify(e: AuditEvent): { tone: BadgeTone; text: string; actor: string } {
  if (e.actor_type === 'agent') {
    return { tone: 'agent', text: 'Agent assistance', actor: AGENT_LABELS[e.agent_type ?? ''] ?? `${capitalise(e.agent_type ?? 'agent')} Agent` };
  }
  if (e.outcome_class === 'accountable_human_outcome') return { tone: 'info', text: 'Accountable human action', actor: 'Staff (accountable human)' };
  if (e.actor_type === 'retained_system' || e.outcome_class === 'retained_system_outcome') {
    return { tone: 'def', text: 'Retained-system outcome', actor: 'Retained system' };
  }
  if (e.actor_type === 'user') return { tone: 'info', text: 'Supplier action', actor: 'Supplier user' };
  return { tone: 'def', text: 'System event', actor: 'System' };
}

function transition(e: AuditEvent): string {
  if (e.prior_status && e.resulting_status) return `${e.prior_status} to ${e.resulting_status}`;
  if (e.resulting_status) return `– to ${e.resulting_status}`;
  return '–';
}

export function EvidenceHistoryTable({
  caseReference,
  events,
  total,
  page,
  pageSize,
  onPage,
}: {
  caseReference: string;
  events: AuditEvent[];
  total: number;
  page: number;
  pageSize: number;
  onPage: (next: number) => void;
}) {
  const pages = Math.max(1, Math.ceil(total / pageSize));
  const first = page === 0;
  const last = page >= pages - 1;
  return (
    <section className="card" aria-labelledby="aud">
      <h2 id="aud">Evidence history – {caseReference}</h2>
      {events.length === 0 ? (
        <p role="status">No history entries are recorded for this case.</p>
      ) : (
        <DataTable caption="Append-only history, newest first. Entries are never edited." label="Evidence history">
          <thead>
            <tr>
              <th scope="col">Time (UTC)</th>
              <th scope="col">Actor</th>
              <th scope="col">Type</th>
              <th scope="col">Event</th>
              <th scope="col">Source</th>
              <th scope="col">Prior to resulting state</th>
            </tr>
          </thead>
          <tbody>
            {events.map((e) => {
              const c = classify(e);
              return (
                <tr key={e.audit_event_id}>
                  <td>{timeHm(e.occurred_at)}</td>
                  <td>{c.actor}</td>
                  <td>
                    <Badge tone={c.tone}>{c.text}</Badge>
                  </td>
                  <td>{e.reason_reference ?? capitalise(e.event_type.replace(/\./g, ' '))}</td>
                  <td>{e.source_reference ?? 'Portal'}</td>
                  <td>{transition(e)}</td>
                </tr>
              );
            })}
          </tbody>
        </DataTable>
      )}
      <div className="row">
        <button type="button" className="btn sec" disabled={first} onClick={() => onPage(page - 1)}>
          Previous page
        </button>
        <button type="button" className="btn sec" disabled={last} onClick={() => onPage(page + 1)}>
          Next page
        </button>
      </div>
      <p className="hint">
        Showing {events.length} of {total} entries. A correction adds a new entry; it never edits an earlier one. History is paged for large cases.
      </p>
    </section>
  );
}
