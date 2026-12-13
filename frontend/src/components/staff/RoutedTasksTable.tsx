import type { ReviewTask } from '../../types/staff';
import { Badge } from '../ui/Badge';
import { DataTable } from '../ui/DataTable';
import { routeLabel } from './staff-api';

export function TaskStatusBadge({ task }: { task: ReviewTask }) {
  if (task.task_status === 'Dispositioned') return <Badge tone="ok">Dispositioned</Badge>;
  if (task.task_status === 'Cancelled') return <Badge tone="def">Cancelled</Badge>;
  if (task.task_status === 'In Progress') return <Badge tone="info">In progress</Badge>;
  if (task.accountable_route === 'supplier') return <Badge tone="info">Sent</Badge>;
  return <Badge tone="warn">Open</Badge>;
}

function requiredAction(task: ReviewTask): string {
  if (task.accountable_route === 'supplier') return 'Supplier uploads or corrects as requested';
  if (task.task_status === 'Dispositioned') return `Disposition recorded${task.disposition_code ? ` (${task.disposition_code.replace(/_/g, ' ')})` : ''}`;
  return 'Record disposition';
}

export function RoutedTasksTable({ tasks, unavailable }: { tasks: ReviewTask[] | null; unavailable?: boolean }) {
  if (tasks === null || unavailable) {
    return <p className="hint">Routed tasks are not available for your role.</p>;
  }
  if (tasks.length === 0) {
    return <p className="hint">No routed tasks are open or recent for this case.</p>;
  }
  return (
    <DataTable caption="Open and recent tasks for this case" label="Routed tasks">
      <thead>
        <tr>
          <th scope="col">Task</th>
          <th scope="col">Gate</th>
          <th scope="col">Owner</th>
          <th scope="col">Required action</th>
          <th scope="col">Status</th>
        </tr>
      </thead>
      <tbody>
        {tasks.map((t) => (
          <tr key={t.task_id}>
            <th scope="row">{t.accountable_route === 'supplier' ? 'Supplier correction request' : t.required_action_text}</th>
            <td>Registration</td>
            <td>{routeLabel(t.accountable_route)}</td>
            <td>{t.accountable_route === 'supplier' ? t.required_action_text : requiredAction(t)}</td>
            <td>
              <TaskStatusBadge task={t} />
            </td>
          </tr>
        ))}
      </tbody>
    </DataTable>
  );
}
