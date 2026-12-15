import { useState } from 'react';
import { Layout } from '../components/layout/Layout';
import { ControlRoomFilters, NO_FILTERS, type Filters } from '../components/staff/ControlRoomFilters';
import { EvidenceHistoryTable } from '../components/staff/EvidenceHistoryTable';
import { InFlightCasesTable, PAGE_SIZE } from '../components/staff/InFlightCasesTable';
import { OutcomeReportCard } from '../components/staff/OutcomeReportCard';
import { ReconciliationTable, buildRows } from '../components/staff/ReconciliationTable';
import { ageHours, loadHistory, loadRelatedIds, ownerRoleLabel, useControlRoom, useLoad, useReport } from '../components/staff/staff-api';

const HISTORY_PAGE_SIZE = 25;
const DEFAULT_CASE = 'VO-2026-004817';

export function ControlRoomAuditPage() {
  const room = useControlRoom();
  const report = useReport();
  const [draft, setDraft] = useState<Filters>(NO_FILTERS);
  const [applied, setApplied] = useState<Filters>(NO_FILTERS);
  const [page, setPage] = useState(0);
  const [selected, setSelected] = useState<string | null>(null);
  const [historyPage, setHistoryPage] = useState(0);

  const data = room.state.kind === 'ready' ? room.state.data : null;
  const cases = data?.cases ?? [];
  const chosen = cases.find((c) => c.case_id === selected) ?? cases.find((c) => c.case_reference === DEFAULT_CASE) ?? cases[0] ?? null;
  const chosenId = chosen?.case_id ?? null;

  const history = useLoad(() => (chosenId ? loadHistory(chosenId, historyPage, HISTORY_PAGE_SIZE) : Promise.resolve({ items: [], total: 0 })), [chosenId, historyPage]);

  const refs = new Map(cases.map((c) => [c.case_id, c.case_reference]));
  const reconRows = data && data.exceptions ? buildRows(data.exceptions, data.work ?? [], refs) : [];
  const relatedRow = reconRows.find((r) => r.exception.boundary_type === 'mdg_vendor_master') ?? reconRows[0] ?? null;
  const relatedCaseId = relatedRow?.exception.case_id ?? null;
  const related = useLoad(() => (relatedCaseId ? loadRelatedIds(relatedCaseId) : Promise.resolve(null)), [relatedCaseId]);

  if (room.state.kind === 'loading') {
    return (
      <Layout>
        <h1>Control room</h1>
        <p role="status">Loading the control room…</p>
      </Layout>
    );
  }
  if (room.state.kind === 'error') {
    return (
      <Layout>
        <h1>Control room</h1>
        <p role="alert">{room.state.message}</p>
      </Layout>
    );
  }

  const now = Date.now();
  const filtered = cases.filter(
    (c) =>
      (!applied.status || c.registration_gate_status === applied.status) &&
      (!applied.owner || ownerRoleLabel(c.pending_owner_role) === applied.owner) &&
      (!applied.olderThanHours || ageHours(c.oldest_open_item_raised_at, now) > applied.olderThanHours),
  );
  const pages = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE));
  const safePage = Math.min(page, pages - 1);
  const shown = filtered.slice(safePage * PAGE_SIZE, safePage * PAGE_SIZE + PAGE_SIZE);
  const isFiltered = applied.status !== '' || applied.owner !== '' || applied.olderThanHours !== 0;
  const relatedData = related.state.kind === 'ready' ? related.state.data : null;
  const hist = history.state.kind === 'ready' ? history.state.data : { items: [], total: 0 };

  async function apply() {
    setApplied(draft);
    setPage(0);
    await room.reload();
  }

  return (
    <Layout>
      <h1>Control room</h1>
      <p className="sub">In-flight Registration cases with unresolved actions. Shows metadata only: no HR, risk deliberation or other protected detail.</p>

      <ControlRoomFilters value={draft} onChange={setDraft} onApply={() => void apply()} />

      <InFlightCasesTable cases={shown} total={filtered.length} page={safePage} onPage={setPage} filtered={isFiltered} />

      <div className="page-grid">
        <div>
          <ReconciliationTable
            rows={reconRows}
            unavailable={data?.exceptions === null}
            caseForIds={relatedRow?.caseReference ?? null}
            related={relatedData}
          />

          {chosen && (
            <div className="card">
              <label htmlFor="hist-case">Case for evidence history</label>
              <select
                id="hist-case"
                value={chosen.case_id}
                onChange={(e) => {
                  setSelected(e.target.value);
                  setHistoryPage(0);
                }}
              >
                {cases.map((c) => (
                  <option key={c.case_id} value={c.case_id}>
                    {c.case_reference}
                  </option>
                ))}
              </select>
            </div>
          )}
          {chosen && history.state.kind === 'error' && <p role="alert">{history.state.message}</p>}
          {chosen && history.state.kind !== 'error' && (
            <EvidenceHistoryTable
              caseReference={chosen.case_reference}
              events={hist.items}
              total={hist.total}
              page={historyPage}
              pageSize={HISTORY_PAGE_SIZE}
              onPage={setHistoryPage}
            />
          )}
        </div>

        <aside aria-label="Reports">
          <OutcomeReportCard report={report.state.kind === 'ready' ? report.state.data : null} />
        </aside>
      </div>
    </Layout>
  );
}
