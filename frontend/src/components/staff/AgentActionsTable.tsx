import type { AgentAction, AuditEvent } from '../../types/staff';
import { Badge } from '../ui/Badge';
import { DataTable } from '../ui/DataTable';
import { AGENT_LABELS, capitalise, timeHm } from './staff-api';

interface Row {
  key: string;
  at: string;
  agent: string;
  type: string;
  outcome: string;
  note: string;
}

function rows(actions: AgentAction[], events: AuditEvent[]): Row[] {
  const fromActions: Row[] = actions.map((a) => ({
    key: `a-${a.agent_action_id}`,
    at: a.occurred_at,
    agent: a.agent_type,
    type: 'Official-source check',
    outcome: a.outcome_status ?? capitalise(a.action_status),
    note: a.outcome_status ? `No. Routed to ${a.outcome_status === 'Pending' ? 'Compliance/Risk task' : 'the accountable owner'}.` : 'No.',
  }));
  const fromEvents: Row[] = events.map((e) => ({
    key: `e-${e.audit_event_id}`,
    at: e.occurred_at,
    agent: e.agent_type ?? 'orchestrator',
    type: capitalise(e.event_type.split('.')[0] === 'orchestrator' ? 'Routing and ITSM update' : e.event_type.replace(/\./g, ' ')),
    outcome: e.reason_reference ?? capitalise(e.resulting_status ?? 'Recorded'),
    note: 'No.',
  }));
  return [...fromActions, ...fromEvents].sort((a, b) => b.at.localeCompare(a.at));
}

export function AgentActionsTable({ actions, events }: { actions: AgentAction[] | null; events: AuditEvent[] | null }) {
  const list = rows(actions ?? [], events ?? []);
  return (
    <section className="card" aria-labelledby="agent">
      <h2 id="agent">Agent actions (assistance only)</h2>
      {list.length === 0 ? (
        <p className="hint">No agent actions are recorded for this case{actions === null ? ', or your role cannot view them' : ''}.</p>
      ) : (
        <DataTable caption="What each agent did on this case" label="Agent actions">
          <thead>
            <tr>
              <th scope="col">Time (UTC)</th>
              <th scope="col">Agent</th>
              <th scope="col">Action type</th>
              <th scope="col">Outcome</th>
              <th scope="col">Advances a gate?</th>
            </tr>
          </thead>
          <tbody>
            {list.map((r) => (
              <tr key={r.key}>
                <td>{timeHm(r.at)}</td>
                <td>
                  <Badge tone="agent">{AGENT_LABELS[r.agent] ?? `${capitalise(r.agent)} Agent`}</Badge>
                </td>
                <td>{r.type}</td>
                <td>{r.outcome}</td>
                <td>{r.note}</td>
              </tr>
            ))}
          </tbody>
        </DataTable>
      )}
    </section>
  );
}
