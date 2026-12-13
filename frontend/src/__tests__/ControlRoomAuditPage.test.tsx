import { beforeEach, describe, expect, it, vi } from 'vitest';
import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { Route, Routes } from 'react-router-dom';
import { ControlRoomAuditPage } from '../pages/ControlRoomAuditPage';
import { jsonResponse, makeUser, renderWithProviders, signIn } from '../test/render';

const fetchMock = vi.fn<(url: string, init?: RequestInit) => Promise<Response>>();
let casesMode: 'ok' | 'empty' | 'forbidden' | 'error' = 'ok';
const hoursAgo = (h: number) => new Date(Date.now() - h * 3_600_000).toISOString();

function cr(id: string, ref: string, name: string, gate: string, hold: string, role: string, next: string, h: number) {
  return {
    case_id: id, case_reference: ref, supplier_reference: 'S', supplier_name: name, case_status: 'Held', registration_gate_status: gate,
    hold_reason_code: hold, next_action_text: next, pending_owner_role: role, open_task_count: 1, open_exception_count: 0, oldest_open_item_raised_at: hoursAgo(h),
  };
}

const CASES = [
  cr('c1', 'VO-2026-004817', 'Northwind Precision Components Pvt Ltd', 'Validation Held', 'kyc_pending', 'compliance_risk_reviewer', 'Record disposition', 2),
  cr('c2', 'VO-2026-004809', 'Lakshmi Packaging Works', 'Validation Held', 'tax_conflict', 'finance_tax_reviewer', 'Record disposition', 28),
  cr('c3', 'VO-2026-004802', 'Brightline Logistics LLP', 'Resubmission Required', 'kyc_resubmit', 'supplier_user', 'Resubmit document', 72),
  cr('c4', 'VO-2026-004795', 'Harbor Metals Pvt Ltd', 'Validation Held', 'mdg_unavailable', 'system_owner', 'Reconcile and run manual fallback', 6),
];

function page<T>(items: T[]) {
  return jsonResponse({ items, total: items.length, limit: 200, offset: 0 });
}

function route(url: string): Response {
  const u = new URL(url, 'http://x');
  const path = u.pathname.replace('/api/v1', '');
  if (path === '/control-room/cases') {
    if (casesMode === 'forbidden') return jsonResponse({ detail: 'Forbidden' }, 403);
    if (casesMode === 'error') return jsonResponse({ detail: 'Control room is down' }, 500);
    return page(casesMode === 'empty' ? [] : CASES);
  }
  if (path === '/exceptions') {
    return page([{ exception_id: 'x1', case_id: 'c4', integration_work_id: 'w1', exception_type: 'timeout', failure_class: 'dependency', boundary_type: 'mdg_vendor_master', resolution_status: 'Manual Fallback Active', accountable_queue: 'operations', reconciliation_path: 'Vendor Master Operations check', manual_fallback_reference: 'VMO-1', raised_at: '2026-12-13T08:02:00Z', owner_assigned_at: '2026-12-13T08:04:00Z' }]);
  }
  if (path === '/integration-work') {
    return page([{ integration_work_id: 'w1', case_id: 'c4', boundary_type: 'mdg_vendor_master', work_status: 'Manual Fallback', requested_at: '2026-12-13T08:02:00Z', request_sent_at: '2026-12-13T08:02:00Z', response_received_at: null, is_idempotent: false, attempt_count: 2, max_attempts: 3, manual_fallback_status: 'Active' }]);
  }
  if (path === '/cases/c4/correlation') return jsonResponse({ case_id: 'c4', supplier_reference: 'S', supplier_lifecycle_reference: 'SLP-88197', itsm_ticket_reference: 'ITSM-INC-120911', master_data_reference: null, vendor_code_reference: null, correlation_status: 'Matched' });
  if (path === '/cases/c4/itsm-links') return jsonResponse([{ itsm_link_id: 'l', ticket_reference: 'ITSM-INC-120911', ticket_state: 'Open', is_ticket_status_only: true }]);
  if (path === '/audit-events') {
    const limit = Number(u.searchParams.get('limit'));
    const offset = Number(u.searchParams.get('offset'));
    const all = Array.from({ length: 7 }, (_, i) => ({
      audit_event_id: i + 1, event_type: 'registration.submitted', actor_type: i % 2 ? 'agent' : 'user', agent_type: i % 2 ? 'kyc' : null,
      outcome_class: i % 2 ? 'agent_assistance' : 'system_event', source_reference: 'Portal', reason_reference: `Event ${i + 1}`, occurred_at: `2026-12-13T09:0${i}:00Z`,
    }));
    return jsonResponse({ items: all.slice(offset, offset + limit), total: all.length, limit, offset });
  }
  if (path === '/reports/measures') {
    return jsonResponse([
      { measure_key: 'case_flow', measure_name: 'Case flow', definition_text: 'Cases by registration status.', target_status: 'No approved target' },
      { measure_key: 'pending_age', measure_name: 'Pending age', definition_text: 'Time since the case entered its current hold.', target_status: 'No approved target' },
    ]);
  }
  if (path.startsWith('/reports/measures/')) {
    const key = path.split('/').pop() ?? '';
    return jsonResponse({ definition: { measure_key: key, measure_name: key, definition_text: 'd', target_status: 'No approved target' }, groups: [{ label: key === 'case_flow' ? 'Cases in flight' : 'Oldest pending age', value: 4, unit: null }], total_groups: 1 });
  }
  return jsonResponse({ detail: 'unexpected' }, 500);
}

function renderPage() {
  return renderWithProviders(
    <Routes>
      <Route path="/staff/control-room" element={<ControlRoomAuditPage />} />
    </Routes>,
    '/staff/control-room',
  );
}

describe('ControlRoomAuditPage', () => {
  beforeEach(() => {
    casesMode = 'ok';
    fetchMock.mockReset();
    fetchMock.mockImplementation((url: string) => Promise.resolve(route(url)));
    vi.stubGlobal('fetch', fetchMock);
    signIn(makeUser({ login_name: 'rahul.menon', display_name: 'Rahul Menon', user_type: 'staff', base_role: 'operations_user', supplier_org_id: null }));
  });

  it('shows loading, then in-flight cases, reconciliation, evidence history and the report', async () => {
    renderPage();
    expect(screen.getByRole('status')).toHaveTextContent('Loading the control room');
    const cases = within(await screen.findByRole('region', { name: /^In-flight cases, scrolls/ }));
    expect(cases.getByText('4 of 4 cases shown (page 1 of 1, 25 per page)')).toBeInTheDocument();
    expect(cases.getByRole('link', { name: 'VO-2026-004817' })).toHaveAttribute('href', '/staff/cases/c1');
    expect(cases.getByText('Pending KYC')).toBeInTheDocument();
    expect(cases.getByText('2 h')).toBeInTheDocument();
    expect(cases.getByText('1 d 4 h')).toBeInTheDocument();
    expect(cases.getByText('3 d')).toBeInTheDocument();

    const rec = within(await screen.findByRole('region', { name: /^Integration reconciliation, scrolls/ }));
    expect(rec.getByText('MDG')).toBeInTheDocument();
    expect(rec.getByText('Timeout')).toBeInTheDocument();
    expect(rec.getByText('08:02 / no response')).toBeInTheDocument();
    expect(rec.getByText('2 of 3, ambiguous call not retried')).toBeInTheDocument();
    expect(screen.getByText(/exceptions were assigned|Exception and owner were assigned within 5 minutes/)).toBeInTheDocument();
    await waitFor(() => expect(screen.getByText(/SLP-88197/)).toBeInTheDocument());
    expect(screen.getByText(/ITSM-INC-120911/)).toBeInTheDocument();

    expect(await screen.findByRole('heading', { name: /Evidence history – VO-2026-004817/ })).toBeInTheDocument();
    const history = within(await screen.findByRole('region', { name: /^Evidence history, scrolls/ }));
    await waitFor(() => expect(history.getAllByRole('row')).toHaveLength(8));
    expect(screen.getByText(/Showing 7 of 7 entries/)).toBeInTheDocument();

    const report = within(screen.getByRole('complementary', { name: 'Reports' }));
    expect(await report.findByText('Cases in flight')).toBeInTheDocument();
    expect(report.getByText(/Time since the case entered its current hold/)).toBeInTheDocument();
    expect(report.getByText('No target is shown. Targets await owner-defined baselines.')).toBeInTheDocument();
  });

  it('applies a status filter and shows a filter-empty state', async () => {
    renderPage();
    await screen.findByRole('region', { name: /^In-flight cases, scrolls/ });
    const user = userEvent.setup();
    await user.selectOptions(screen.getByLabelText('Status'), 'Validation Held');
    await user.click(screen.getByRole('button', { name: 'Apply filters' }));
    await waitFor(() => expect(screen.getByText('3 of 3 cases shown (page 1 of 1, 25 per page)')).toBeInTheDocument());
    expect(screen.queryByRole('link', { name: 'VO-2026-004802' })).not.toBeInTheDocument();

    await user.selectOptions(screen.getByLabelText('Pending owner'), 'Supplier');
    await user.click(screen.getByRole('button', { name: 'Apply filters' }));
    expect(await screen.findByText(/No cases match these filters/)).toBeInTheDocument();
  });

  it('filters by pending age', async () => {
    renderPage();
    await screen.findByRole('region', { name: /^In-flight cases, scrolls/ });
    const user = userEvent.setup();
    await user.selectOptions(screen.getByLabelText('Pending longer than'), '1 day');
    await user.click(screen.getByRole('button', { name: 'Apply filters' }));
    await waitFor(() => expect(screen.getByText('2 of 2 cases shown (page 1 of 1, 25 per page)')).toBeInTheDocument());
  });

  it('shows an empty state when there are no in-flight cases', async () => {
    casesMode = 'empty';
    renderPage();
    expect(await screen.findByText(/no in-flight cases/)).toBeInTheDocument();
  });

  it('shows a neutral message for 403 and the API message for other errors', async () => {
    casesMode = 'forbidden';
    const first = renderPage();
    expect(await screen.findByRole('alert')).toHaveTextContent('not permitted');
    first.unmount();
    casesMode = 'error';
    renderPage();
    expect(await screen.findByRole('alert')).toHaveTextContent('Control room is down');
  });
});
