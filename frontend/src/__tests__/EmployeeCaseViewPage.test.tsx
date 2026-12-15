import { beforeEach, describe, expect, it, vi } from 'vitest';
import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { Route, Routes } from 'react-router-dom';
import { EmployeeCaseViewPage } from '../pages/EmployeeCaseViewPage';
import { jsonResponse, makeUser, renderWithProviders, signIn } from '../test/render';

const CID = '44444444-4444-4444-4444-444444444444';
const fetchMock = vi.fn<(url: string, init?: RequestInit) => Promise<Response>>();
let taskStatus = 'Open';
let caseStatusCode = 200;
let auditStatus = 200;

const KASE = {
  case_id: CID,
  case_reference: 'VO-2026-004817',
  supplier_org_id: 's1',
  case_status: 'Held',
  current_stage: 'Registration',
  hold_reason_code: 'kyc_pending',
  hold_explanation: 'Pending KYC. The KYC Agent recorded Pending for the identity check',
  next_action_text: 'Compliance/Risk reviewer records a disposition',
  next_action_owner_role: 'compliance_risk_reviewer',
  created_by_user_id: 'u1',
  created_at: '2026-12-13T09:12:00Z',
  updated_at: '2026-12-13T10:05:00Z',
  registration_gate_status: 'Validation Held',
};

function task(id: string, route: string, text: string, status: string, supplier = false) {
  return {
    task_id: id, case_id: CID, gate_id: 'g1', review_type: 'x', task_status: status, accountable_route: route,
    required_action_text: text, supplier_visible: supplier, created_at: '2026-12-13T09:41:00Z', updated_at: '2026-12-13T09:41:00Z',
  };
}

function route(url: string, init?: RequestInit): Response {
  const method = init?.method ?? 'GET';
  const path = url.replace('/api/v1', '').split('?')[0];
  if (method === 'POST') {
    if (path.endsWith('/disposition')) {
      taskStatus = 'Dispositioned';
      return jsonResponse(task('t1', 'compliance_risk', 'Review Pending KYC result', 'Dispositioned'));
    }
    if (path.endsWith('/kyc-checks')) return jsonResponse({ queued_work: {}, note: 'n' }, 201);
    if (path.endsWith('/registration/validated')) {
      return jsonResponse({ detail: 'no_open_compliance_risk_task; required_field_not_confirmed:registered_address' }, 400);
    }
  }
  if (path === `/cases/${CID}`) return caseStatusCode === 200 ? jsonResponse(KASE) : jsonResponse({ detail: 'Forbidden' }, caseStatusCode);
  if (path === '/review-tasks') {
    return jsonResponse({
      items: [
        task('t1', 'compliance_risk', 'Review Pending KYC result', taskStatus),
        task('t2', 'finance_tax', 'Bank account holder name unreadable on cheque', 'Open'),
        task('t3', 'supplier', 'Upload clearer cancelled cheque', 'Open', true),
      ],
      total: 3, limit: 200, offset: 0,
    });
  }
  if (path.endsWith('/kyc-checks')) {
    return jsonResponse({ items: [{ agent_action_id: 'a1', case_id: CID, agent_type: 'kyc', action_type: 'check', output_class: 'x', action_status: 'Completed', outcome_status: 'Pending', advances_gate: false, occurred_at: '2026-12-13T09:41:00Z' }], total: 1, limit: 200, offset: 0 });
  }
  if (path === '/audit-events') {
    if (auditStatus !== 200) return jsonResponse({ detail: 'Forbidden' }, auditStatus);
    return jsonResponse({ items: [{ audit_event_id: 5, event_type: 'orchestrator.route_task', actor_type: 'agent', agent_type: 'orchestrator', outcome_class: 'agent_assistance', reason_reference: 'Compliance/Risk task created; ITSM ticket updated', occurred_at: '2026-12-13T09:42:00Z' }], total: 1, limit: 200, offset: 0 });
  }
  if (path.endsWith('/correlation')) {
    return jsonResponse({ case_id: CID, supplier_reference: 'S1', supplier_lifecycle_reference: 'SLP-88231', itsm_ticket_reference: 'ITSM-INC-120934', master_data_reference: null, vendor_code_reference: null, correlation_status: 'Matched' });
  }
  if (path.endsWith('/itsm-links')) return jsonResponse([{ itsm_link_id: 'l1', ticket_reference: 'ITSM-INC-120934', ticket_state: 'Open', is_ticket_status_only: true }]);
  if (path.endsWith('/notifications')) {
    return jsonResponse({ items: [
      { delivery_id: 'n1', channel: 'portal_inbox', delivery_status: 'Delivered' },
      { delivery_id: 'n3', channel: 'sms', delivery_status: 'Failed', followup_task_id: 't9' },
    ], total: 2, limit: 200, offset: 0 });
  }
  if (path.endsWith('/registration/submissions')) {
    return jsonResponse({ items: [{ legal_entity_name: 'Northwind Precision Components Pvt Ltd' }], total: 1, limit: 200, offset: 0 });
  }
  return jsonResponse({ detail: 'unexpected' }, 500);
}

function renderPage() {
  return renderWithProviders(
    <Routes>
      <Route path="/staff/cases/:caseId" element={<EmployeeCaseViewPage />} />
    </Routes>,
    `/staff/cases/${CID}`,
  );
}

function asRole(login: string, role: string) {
  signIn(makeUser({ login_name: login, display_name: login, user_type: 'staff', base_role: role, supplier_org_id: null }));
}

describe('EmployeeCaseViewPage', () => {
  beforeEach(() => {
    taskStatus = 'Open';
    caseStatusCode = 200;
    auditStatus = 200;
    fetchMock.mockReset();
    fetchMock.mockImplementation((url: string, init?: RequestInit) => Promise.resolve(route(url, init)));
    vi.stubGlobal('fetch', fetchMock);
  });

  it('shows loading, then the heading, hold banner, gates, tasks and agent actions', async () => {
    asRole('meera.iyer', 'procurement_coordinator');
    renderPage();
    expect(screen.getByRole('status')).toHaveTextContent('Loading the case');
    expect(await screen.findByRole('heading', { level: 1, name: 'Case VO-2026-004817 – Northwind Precision Components Pvt Ltd' })).toBeInTheDocument();
    const banner = screen.getAllByRole('status').find((el) => el.textContent?.includes('Hold reason'));
    expect(banner).toHaveTextContent('Next action: Compliance/Risk reviewer records a disposition');
    expect(banner).toHaveTextContent('Accountable owner: Compliance/Risk queue');

    const gates = within(screen.getByRole('region', { name: /^Lifecycle gates, scrolls/ }));
    expect(gates.getAllByText('Deferred, not implemented')).toHaveLength(5);
    expect(gates.getByText('Validation Held')).toBeInTheDocument();

    const tasks = within(screen.getByRole('region', { name: /^Routed tasks, scrolls/ }));
    expect(tasks.getByText('Review Pending KYC result')).toBeInTheDocument();
    expect(tasks.getByText('Sent')).toBeInTheDocument();
    expect(tasks.getAllByText('Open')).toHaveLength(2);

    const agents = within(screen.getByRole('region', { name: /^Agent actions, scrolls/ }));
    expect(agents.getByText('KYC Agent')).toBeInTheDocument();
    expect(agents.getByText('Orchestrator Agent')).toBeInTheDocument();
    expect(agents.getAllByText('No', { exact: false }).length).toBeGreaterThanOrEqual(2);
  });

  it('shows correlation, ITSM ticket and notices in the aside', async () => {
    asRole('meera.iyer', 'procurement_coordinator');
    renderPage();
    await screen.findByRole('heading', { level: 1 });
    const aside = within(screen.getByRole('complementary'));
    expect(aside.getByText('SLP-88231')).toBeInTheDocument();
    expect(aside.getByText('Not yet assigned')).toBeInTheDocument();
    expect(aside.getByText('None (deferred)')).toBeInTheDocument();
    expect(aside.getByText('Ticket open')).toBeInTheDocument();
    expect(aside.getByText('Delivered')).toBeInTheDocument();
    expect(aside.getByText('Delivery failed')).toBeInTheDocument();
    expect(aside.getByText(/follow-up task open/)).toBeInTheDocument();
    expect(aside.getByRole('heading', { name: 'Sensitive information' })).toBeInTheDocument();
  });

  it('keeps the disposition button disabled for a non-owner role', async () => {
    asRole('meera.iyer', 'procurement_coordinator');
    renderPage();
    await screen.findByRole('heading', { level: 1 });
    const button = screen.getByRole('button', { name: 'Record disposition' });
    expect(button).toBeDisabled();
    expect(button).toHaveAttribute('aria-disabled', 'true');
    expect(screen.getByText(/Only the accountable human records this/)).toBeInTheDocument();
  });

  it('lets the Compliance/Risk reviewer record a disposition and refreshes the task status', async () => {
    asRole('kiran.shah', 'compliance_risk_reviewer');
    renderPage();
    await screen.findByRole('heading', { level: 1 });
    expect(screen.queryByRole('button', { name: 'Record Validated' })).not.toBeInTheDocument();
    const user = userEvent.setup();
    await user.selectOptions(screen.getByLabelText(/Disposition for/), 'Evidence accepted by Compliance/Risk');
    await user.type(screen.getByLabelText(/Reason/), 'Identity verified');
    await user.click(screen.getByRole('button', { name: 'Record disposition' }));
    expect(await screen.findByText(/Disposition recorded: Evidence accepted by Compliance\/Risk/)).toBeInTheDocument();
    await waitFor(() => expect(within(screen.getByRole('region', { name: /^Routed tasks, scrolls/ })).getByText('Dispositioned')).toBeInTheDocument());
  });

  it('offers case actions to the coordinator and lists unmet guards on a 400', async () => {
    asRole('meera.iyer', 'procurement_coordinator');
    renderPage();
    await screen.findByRole('heading', { level: 1 });
    const user = userEvent.setup();
    await user.click(screen.getByRole('button', { name: 'Request KYC check' }));
    expect(await screen.findByText(/KYC check requested/)).toBeInTheDocument();
    await user.type(screen.getByLabelText('Authoritative reference'), 'MDG-1');
    await user.click(screen.getByRole('button', { name: 'Record Validated' }));
    const list = await screen.findByRole('list', { name: 'Unmet guards' });
    expect(within(list).getAllByRole('listitem')).toHaveLength(2);
    expect(within(list).getByText('no_open_compliance_risk_task')).toBeInTheDocument();
  });

  it('shows a neutral message when the role is not permitted (403)', async () => {
    caseStatusCode = 403;
    asRole('farah.khan', 'finance_tax_reviewer');
    renderPage();
    expect(await screen.findByRole('alert')).toHaveTextContent('not permitted');
  });

  it('shows a not-found message for 404 and degrades when agent history is not permitted', async () => {
    caseStatusCode = 404;
    asRole('meera.iyer', 'procurement_coordinator');
    const first = renderPage();
    expect(await screen.findByRole('heading', { name: 'Case not found' })).toBeInTheDocument();
    first.unmount();

    caseStatusCode = 200;
    auditStatus = 403;
    renderPage();
    await screen.findByRole('heading', { level: 1 });
    const agents = within(screen.getByRole('region', { name: /^Agent actions, scrolls/ }));
    expect(agents.getByText('KYC Agent')).toBeInTheDocument();
    expect(agents.queryByText('Orchestrator Agent')).not.toBeInTheDocument();
  });
});
