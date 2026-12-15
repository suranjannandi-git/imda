import { Link, useParams } from 'react-router-dom';
import { Layout } from '../components/layout/Layout';
import { AgentActionsTable } from '../components/staff/AgentActionsTable';
import { CaseActionsCard } from '../components/staff/CaseActionsCard';
import { CorrelationCard } from '../components/staff/CorrelationCard';
import { DispositionForm } from '../components/staff/DispositionForm';
import { GatesTable } from '../components/staff/GatesTable';
import { ItsmNoticesCard } from '../components/staff/ItsmNoticesCard';
import { RoutedTasksTable } from '../components/staff/RoutedTasksTable';
import { SensitiveInfoCard } from '../components/staff/SensitiveInfoCard';
import { holdLabel, ownerRoleLabel, useCaseView } from '../components/staff/staff-api';
import { GateBadge } from '../components/ui/Badge';
import { Banner } from '../components/ui/Banner';
import { useAuth } from '../lib/auth-context';
import { formatUtc, roleLabel } from '../lib/utils';
import type { ReviewTask } from '../types/staff';

const RECORDERS: Record<string, string> = {
  compliance_risk: 'compliance_risk_reviewer',
  finance_tax: 'finance_tax_reviewer',
};

/** The open task this user may record a disposition on; otherwise the Compliance/Risk task is shown for review. */
function dispositionTarget(tasks: ReviewTask[] | null, role: string): { task: ReviewTask | null; canRecord: boolean } {
  const open = (tasks ?? []).filter((t) => t.task_status === 'Open' || t.task_status === 'In Progress');
  const mine = open.find((t) => role === 'system_owner' || RECORDERS[t.accountable_route] === role);
  if (mine) return { task: mine, canRecord: true };
  return { task: open.find((t) => t.accountable_route === 'compliance_risk') ?? null, canRecord: false };
}

export function EmployeeCaseViewPage() {
  const { caseId } = useParams<{ caseId: string }>();
  const { user } = useAuth();
  const { state, reload } = useCaseView(caseId, user?.base_role ?? '');

  if (state.kind === 'loading') {
    return (
      <Layout>
        <p role="status">Loading the case…</p>
      </Layout>
    );
  }
  if (state.kind === 'error') {
    const forbidden = state.status === 403;
    const notFound = state.status === 404;
    return (
      <Layout>
        <h1>{forbidden ? 'Case not available' : notFound ? 'Case not found' : 'Case'}</h1>
        <p role="alert" className="mb-4">
          {notFound ? 'We could not find that case, or you do not have access to it.' : state.message}
        </p>
        <Link className="btn sec" to="/staff/control-room">
          Back to the control room
        </Link>
      </Layout>
    );
  }

  const { kase, supplierName, tasks, agentActions, agentEvents, correlation, itsm, notifications } = state.data;
  const role = user?.base_role ?? '';
  const target = dispositionTarget(tasks, role);
  const gate = kase.registration_gate_status;
  const held = kase.case_status === 'Held' || gate === 'Validation Held' || Boolean(kase.hold_reason_code);

  return (
    <Layout>
      <h1>
        Case {kase.case_reference}
        {supplierName ? ` – ${supplierName}` : ''}
      </h1>
      <p className="sub">
        Registration gate: <GateBadge status={gate} /> &middot; Opened {formatUtc(kase.created_at)}
      </p>

      {held && (
        <Banner kind="warn">
          <strong>Hold reason:</strong> {kase.hold_explanation ?? holdLabel(kase.hold_reason_code)}. <strong>Next action:</strong>{' '}
          {kase.next_action_text ?? 'Not recorded'}. <strong>Accountable owner:</strong> {ownerRoleLabel(kase.next_action_owner_role)}.
        </Banner>
      )}

      <div className="page-grid">
        <div>
          <GatesTable registrationStatus={gate} />

          <section className="card" aria-labelledby="tasks">
            <h2 id="tasks">Routed tasks</h2>
            <RoutedTasksTable tasks={tasks} />
            <DispositionForm
              task={target.task}
              canRecord={target.canRecord}
              roleName={roleLabel(role)}
              onRecorded={reload}
            />
          </section>

          <AgentActionsTable actions={agentActions} events={agentEvents} />
        </div>

        <aside aria-label="Case correlation and coordination">
          <CorrelationCard caseReference={kase.case_reference} correlation={correlation} />
          <ItsmNoticesCard itsm={itsm} notifications={notifications} />
          <SensitiveInfoCard />
          <CaseActionsCard caseId={kase.case_id} role={role} onChanged={reload} />
        </aside>
      </div>
    </Layout>
  );
}
