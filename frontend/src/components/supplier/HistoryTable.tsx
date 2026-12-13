import { DataTable } from '../ui/DataTable';
import { formatUtc } from '../../lib/utils';
import type { CaseBundle } from './supplier-api';
import { labelFor } from './supplier-api';

export interface HistoryEntry {
  key: string;
  at: string;
  what: string;
  by: string;
}

/** The supplier history is derived from records the supplier may read; agent-recorded rows carry "(assistance only)". */
export function buildHistory(b: CaseBundle): HistoryEntry[] {
  const out: HistoryEntry[] = [];
  for (const s of b.submissions) {
    out.push({
      key: `s-${s.submission_id}`,
      at: s.submitted_at,
      what: s.submission_kind === 'initial' ? 'Registration submitted' : s.submission_kind === 'correction' ? 'Correction submitted' : 'Registration resubmitted',
      by: 'You',
    });
  }
  const proposedAt = new Map<string, { at: string; n: number }>();
  for (const i of b.items) {
    if (i.information_state === 'proposed') {
      const prev = proposedAt.get(i.captured_at);
      proposedAt.set(i.captured_at, { at: i.captured_at, n: (prev?.n ?? 0) + 1 });
    } else if (i.information_state === 'supplier_confirmed' && i.source_type !== 'supplier_entry') {
      out.push({ key: `c-${i.information_id}`, at: i.captured_at, what: `You confirmed ${labelFor(b.fields, i.field_key)}`, by: 'You' });
    } else if (i.information_state === 'corrected') {
      out.push({ key: `k-${i.information_id}`, at: i.captured_at, what: `You corrected ${labelFor(b.fields, i.field_key)}`, by: 'You' });
    }
  }
  for (const p of proposedAt.values()) {
    out.push({ key: `p-${p.at}`, at: p.at, what: `${p.n} values proposed from your documents`, by: 'Automated pre-fill (assistance only)' });
  }
  for (const e of b.evidence) {
    out.push({ key: `e-${e.evidence_id}`, at: e.created_at, what: `Document uploaded: ${e.original_file_name ?? e.source_reference}`, by: 'You' });
  }
  return out.sort((a, c) => c.at.localeCompare(a.at));
}

/** Wireframe 2 "Your history" table. */
export function HistoryTable({ entries }: { entries: HistoryEntry[] }) {
  return (
    <section className="card" aria-labelledby="hist">
      <h2 id="hist">Your history</h2>
      {entries.length === 0 ? (
        <p>Nothing has been recorded on your case yet.</p>
      ) : (
        <DataTable caption="Steps recorded on your case" label="Case history">
          <thead>
            <tr>
              <th scope="col">Date (UTC)</th>
              <th scope="col">What happened</th>
              <th scope="col">Recorded by</th>
            </tr>
          </thead>
          <tbody>
            {entries.map((e) => (
              <tr key={e.key}>
                <td>{formatUtc(e.at).replace(' UTC', '')}</td>
                <td>{e.what}</td>
                <td>{e.by}</td>
              </tr>
            ))}
          </tbody>
        </DataTable>
      )}
    </section>
  );
}
