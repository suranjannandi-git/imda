import { Link } from 'react-router-dom';
import type { ControlRoomCase } from '../../types/staff';
import { GateBadge } from '../ui/Badge';
import { DataTable } from '../ui/DataTable';
import { ageLabel, holdLabel, ownerRoleLabel } from './staff-api';

export const PAGE_SIZE = 25;

export function InFlightCasesTable({
  cases,
  total,
  page,
  onPage,
  pageSize = PAGE_SIZE,
  filtered,
}: {
  cases: ControlRoomCase[];
  total: number;
  page: number;
  onPage: (next: number) => void;
  pageSize?: number;
  filtered: boolean;
}) {
  const pages = Math.max(1, Math.ceil(total / pageSize));
  return (
    <section className="card" aria-labelledby="cases">
      <h2 id="cases">In-flight cases</h2>
      {cases.length === 0 ? (
        <p role="status">{filtered ? 'No cases match these filters. Change the filters and apply them again.' : 'There are no in-flight cases with unresolved actions.'}</p>
      ) : (
        <DataTable caption={`${cases.length} of ${total} cases shown (page ${page + 1} of ${pages}, ${pageSize} per page)`} label="In-flight cases">
          <thead>
            <tr>
              <th scope="col">Case</th>
              <th scope="col">Supplier</th>
              <th scope="col">Registration status</th>
              <th scope="col">Hold reason</th>
              <th scope="col">Pending owner</th>
              <th scope="col">Next action</th>
              <th scope="col">Pending age</th>
            </tr>
          </thead>
          <tbody>
            {cases.map((c) => (
              <tr key={c.case_id}>
                <th scope="row">
                  <Link to={`/staff/cases/${c.case_id}`}>{c.case_reference}</Link>
                </th>
                <td>{c.supplier_name}</td>
                <td>
                  <GateBadge status={c.registration_gate_status ?? undefined} />
                </td>
                <td>{holdLabel(c.hold_reason_code)}</td>
                <td>{ownerRoleLabel(c.pending_owner_role)}</td>
                <td>{c.next_action_text ?? '–'}</td>
                <td>{ageLabel(c.oldest_open_item_raised_at)}</td>
              </tr>
            ))}
          </tbody>
        </DataTable>
      )}
      {pages > 1 && (
        <div className="row">
          <button type="button" className="btn sec" disabled={page === 0} onClick={() => onPage(page - 1)}>
            Previous page
          </button>
          <button type="button" className="btn sec" disabled={page >= pages - 1} onClick={() => onPage(page + 1)}>
            Next page
          </button>
        </div>
      )}
      <p className="hint">Opening a case shows only what your role may see.</p>
    </section>
  );
}
