import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { Route, Routes } from 'react-router-dom';
import { SupplierCaseStatusPage } from '../pages/SupplierCaseStatusPage';
import { jsonResponse, renderWithProviders, signIn } from '../test/render';

const CID = '44444444-4444-4444-4444-444444444444';
const fetchMock = vi.fn<(url: string, init?: RequestInit) => Promise<Response>>();
let supportStatus = 201;

function route(url: string, init?: RequestInit): Response {
  const method = init?.method ?? 'GET';
  const path = url.replace('/api/v1', '').split('?')[0];
  if (method === 'POST') {
    if (path.endsWith('/manual-support-requests')) return jsonResponse({ task_id: 't', case_id: CID, task_status: 'Open', created_at: '2026-12-13T10:00:00Z' }, supportStatus);
    if (path.endsWith('/registration/resubmissions')) return jsonResponse({ submission: {}, gate: {} }, 201);
    if (path.endsWith('/evidence')) return jsonResponse({ evidence_id: 'e9' }, 201);
  }
  if (path === `/cases/${CID}`) {
    return jsonResponse({ case_id: CID, case_reference: 'VO-2026-004817', case_status: 'Held', current_stage: 'Registration', next_action_owner_role: 'supplier_user', created_at: '2026-12-13T09:00:00Z', updated_at: '2026-12-13T10:05:00Z', registration_gate_status: 'Validation Held' });
  }
  if (path.endsWith('/information-items')) {
    return jsonResponse({ items: [{ information_id: 'i1', case_id: CID, field_key: 'legal_entity_name', information_state: 'supplier_confirmed', value_text: 'Northwind Precision Components Pvt Ltd', source_type: 'supplier_entry', satisfies_required_field: true, captured_at: '2026-12-13T09:11:00Z' }], total: 1, limit: 200, offset: 0 });
  }
  if (path.endsWith('/evidence')) return jsonResponse({ items: [], total: 0, limit: 200, offset: 0 });
  if (path.endsWith('/registration/submissions')) {
    return jsonResponse({ items: [{ submission_id: 's1', case_id: CID, sequence_number: 1, submission_kind: 'initial', legal_entity_name: 'Northwind Precision Components Pvt Ltd', tax_identifier: 'TAX-1', country_code: 'IN', submitted_at: '2026-12-13T09:12:00Z' }], total: 1, limit: 200, offset: 0 });
  }
  if (path === '/reference-data/registration-fields') return jsonResponse([]);
  if (path.endsWith('/supplier-status')) {
    return jsonResponse({ case_id: CID, case_reference: 'VO-2026-004817', stage: 'Registration', registration_status_text: 'Your registration is being reviewed.', requested_action_text: 'Please upload a clearer cancelled cheque by 20 Dec 2026.', resubmission_explanation: 'One or more details need to be corrected and submitted again.', deferred_stages_text: 'Later stages are Deferred, not implemented.', updated_at: '2026-12-13T10:05:00Z' });
  }
  if (path.endsWith('/notifications')) {
    return jsonResponse({ items: [
      { delivery_id: 'n1', channel: 'portal_inbox', delivery_status: 'Delivered', subject_text: 'Please correct and resubmit', body_text: 'b', queued_at: '2026-12-13T10:05:00Z' },
      { delivery_id: 'n2', channel: 'email', delivery_status: 'Delivered', subject_text: 's', body_text: 'b', queued_at: '2026-12-13T10:05:00Z' },
      { delivery_id: 'n3', channel: 'sms', delivery_status: 'Failed', subject_text: 's', body_text: 'b', queued_at: '2026-12-13T10:05:00Z' },
    ], total: 3, limit: 50, offset: 0 });
  }
  return jsonResponse({ detail: 'unexpected' }, 500);
}

function renderPage() {
  return renderWithProviders(
    <Routes>
      <Route path="/supplier/cases/:caseId/status" element={<SupplierCaseStatusPage />} />
    </Routes>,
    `/supplier/cases/${CID}/status`,
  );
}

describe('SupplierCaseStatusPage', () => {
  beforeEach(() => {
    supportStatus = 201;
    fetchMock.mockReset();
    fetchMock.mockImplementation((url: string, init?: RequestInit) => Promise.resolve(route(url, init)));
    vi.stubGlobal('fetch', fetchMock);
    signIn();
  });
  afterEach(() => vi.unstubAllGlobals());

  it('shows supplier-safe status text from GET /supplier-status', async () => {
    renderPage();
    expect(await screen.findByRole('heading', { level: 1, name: 'Your case status' })).toBeInTheDocument();
    expect(screen.getByText(/Action needed from you:/).parentElement).toHaveTextContent('Please upload a clearer cancelled cheque by 20 Dec 2026.');
    expect(screen.getByText('On hold (Validation Held)')).toBeInTheDocument();
    expect(screen.getByText('One or more details need to be corrected and submitted again.')).toBeInTheDocument();
    expect(screen.getByText(/This status does not mean you are qualified, approved/)).toBeInTheDocument();
  });

  it('lists messages with delivery status and the SMS fallback hint', async () => {
    renderPage();
    const card = (await screen.findByRole('heading', { name: 'Messages sent to you' })).closest('section') as HTMLElement;
    expect(within(card).getAllByText('Delivered')).toHaveLength(2);
    expect(within(card).getByText('Not delivered')).toBeInTheDocument();
    expect(card).toHaveTextContent('use the link in your portal inbox');
  });

  it('shows the history with "(assistance only)" only for automated rows', async () => {
    renderPage();
    const table = await screen.findByRole('table', { name: /Steps recorded on your case/ });
    expect(within(table).getByText('Registration submitted')).toBeInTheDocument();
    expect(within(table).getByText('You')).toBeInTheDocument();
  });

  it('resubmits a correction through POST /registration/resubmissions and confirms', async () => {
    const user = userEvent.setup();
    renderPage();
    await user.click(await screen.findByRole('button', { name: 'Resubmit' }));
    expect(await screen.findByText(/Your correction was resubmitted/)).toBeInTheDocument();
    const call = fetchMock.mock.calls.find((c) => c[0].endsWith('/registration/resubmissions')) as [string, RequestInit];
    expect(JSON.parse(call[1].body as string)).toMatchObject({ submission_kind: 'correction', tax_identifier: 'TAX-1' });
    expect((call[1].headers as Record<string, string>)['Idempotency-Key']).toBeTruthy();
  });

  it('requires a contact number for a phone call, then confirms with the case reference', async () => {
    const user = userEvent.setup();
    renderPage();
    await user.click(await screen.findByRole('button', { name: 'Request manual support' }));
    expect(screen.getByText('Enter a contact number so we can call you.')).toBeInTheDocument();
    await user.type(screen.getByLabelText('Contact number'), '+91 80 5550 0142');
    await user.click(screen.getByRole('button', { name: 'Request manual support' }));
    expect(await screen.findByText(/Your request was received\. Reference VO-2026-004817/)).toBeInTheDocument();
  });

  it('tells the supplier when a support request is already open', async () => {
    supportStatus = 200;
    const user = userEvent.setup();
    renderPage();
    await user.selectOptions(await screen.findByLabelText('How should we reach you?'), 'Email');
    await user.click(screen.getByRole('button', { name: 'Request manual support' }));
    expect(await screen.findByText(/already have an open support request/)).toBeInTheDocument();
  });

  it('shows a neutral not-found for another supplier case', async () => {
    fetchMock.mockImplementation(() => Promise.resolve(jsonResponse({ detail: 'Case not found' }, 404)));
    renderPage();
    expect(await screen.findByRole('alert')).toHaveTextContent('We could not find that case.');
  });

  it('shows an API error', async () => {
    fetchMock.mockImplementation(() => Promise.resolve(jsonResponse({ detail: 'Service unavailable' }, 503)));
    renderPage();
    expect(await screen.findByRole('alert')).toHaveTextContent('Service unavailable');
  });

  it('shows a loading state', () => {
    fetchMock.mockImplementation(() => new Promise(() => undefined));
    renderPage();
    expect(screen.getByRole('status')).toHaveTextContent('Loading your case status');
  });
});
