import { Badge, type BadgeTone } from '../ui/Badge';
import { DataTable } from '../ui/DataTable';
import type { InformationState, ValueRow } from '../../types/supplier';

const STATE: Record<InformationState, { tone: BadgeTone; text: string }> = {
  proposed: { tone: 'agent', text: 'Proposed' },
  supplier_submitted: { tone: 'info', text: 'Submitted by you' },
  supplier_confirmed: { tone: 'ok', text: 'Confirmed by you' },
  corrected: { tone: 'warn', text: 'Corrected by you' },
};

interface Props {
  rows: ValueRow[];
  busyId?: string | null;
  disabled?: boolean;
  onConfirm: (row: ValueRow) => void;
}

/** Wireframe 1 proposed-values table with a per-row confirm checkbox. */
export function ProposedValuesTable({ rows, busyId = null, disabled = false, onConfirm }: Props) {
  return (
    <DataTable caption="Proposed profile values with their source" label="Proposed profile values">
      <thead>
        <tr>
          <th scope="col">Field</th>
          <th scope="col">Value</th>
          <th scope="col">Source</th>
          <th scope="col">State</th>
          <th scope="col">Your action</th>
        </tr>
      </thead>
      <tbody>
        {rows.map((row) => {
          const { item, label, confirmed } = row;
          const state = STATE[item.information_state];
          const cid = `confirm-${item.information_id}`;
          const lower = label.toLowerCase();
          return (
            <tr key={item.information_id}>
              <th scope="row">{label}</th>
              <td>{item.value_text}</td>
              <td>{item.source_reference ?? item.source_type}</td>
              <td>
                <Badge tone={state.tone}>{state.text}</Badge>
              </td>
              <td>
                <div className="flex items-start gap-2">
                  <input
                    id={cid}
                    type="checkbox"
                    className="mt-[5px] h-[18px] w-[18px]"
                    checked={confirmed || busyId === item.information_id}
                    disabled={confirmed || disabled || busyId !== null}
                    onChange={() => onConfirm(row)}
                  />
                  <label htmlFor={cid} className="m-0 inline font-normal">
                    {confirmed ? (item.information_state === 'corrected' ? 'Confirmed after correction' : `Confirmed ${lower}`) : `Confirm ${lower}`}
                  </label>
                </div>
              </td>
            </tr>
          );
        })}
      </tbody>
    </DataTable>
  );
}
