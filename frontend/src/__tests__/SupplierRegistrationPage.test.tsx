import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { Route, Routes } from 'react-router-dom';
import { SupplierRegistrationPage } from '../pages/SupplierRegistrationPage';
import { jsonResponse, renderWithProviders, signIn } from '../test/render';

const CID = '11111111-1111-1111-1111-111111111111';
const BASE = '/api/v1';

function item(id: string, key: string, state: string, value: string, satisfies: boolean, source = 'Certificate (page 1)') {
  return {
    information_id: id,
    case_id: CID,
    field_key: key,
    information_state: state,
    value_text: value,
    source_type: 'uploaded_document',
    source_reference: source,
    satisfies_required_field: satisfies,
    captured_at: '2026-12-13T09:30:00Z',
  };
}

const IDS = [
  { ...item('i1', 'legal_entity_name', 'supplier_confirmed', 'Northwind Precision Components Pvt Ltd', true), source_type: 'supplier_entry' },
  { ...item('i2', 'tax_identifier', 'supplier_confirmed', 'TAX-1', true), source_type: 'supplier_entry' },
  { ...item('i3', 'country_code', 'supplier_confirmed', 'IN', true), source_type: 'supplier_entry' },
];

let items: ReturnType<typeof item>[];
let gate = 'Submitted';
const fetchMock = vi.fn<(url: string, init?: RequestInit) => Promise<Response>>();

function route(url: string, init?: RequestInit): Response {
  const method = init?.method ?? 'GET';
  const path = url.replace(BASE, '').split('?')[0];
  if (method === 'GET') {
    if (path === `/cases/${CID}`) {
      return jsonResponse({
        case_id: CID,
        case_reference: 'VO-2026-004816',
        case_status: gate === 'Validation Held' ? 'Held' : 'Open',
        current_stage: 'Registration',
        next_action_owner_role: 'supplier_user',
        created_at: '2026-12-13T09:00:00Z',
        updated_at: '2026-12-13T09:45:00Z',
        registration_gate_status: gate,
      });
    }
    if (path.endsWith('/information-items')) return jsonResponse({ items: [...IDS, ...items], total: 9, limit: 200, offset: 0 });
    if (path.endsWith('/evidence')) {
      return jsonResponse({
        items: [{ evidence_id: 'e1', case_id: CID, evidence_type: 'uploaded_document', original_file_name: 'Cancelled_cheque.jpg', source_reference: 'x', observed_at: '2026-12-13T09:20:00Z', created_at: '2026-12-13T09:20:00Z' }],
        total: 1, limit: 200, offset: 0,
      });
    }
    if (path.endsWith('/registration/submissions')) {
      return jsonResponse({
        items: [{ submission_id: 's1', case_id: CID, sequence_number: 1, submission_kind: 'initial', legal_entity_name: 'Northwind Precision Components Pvt Ltd', tax_identifier: 'TAX-1', country_code: 'IN', submitted_at: '2026-12-13T09:10:00Z' }],
        total: 1, limit: 200, offset: 0,
      });
    }
    if (path === '/reference-data/registration-fields') {
      return jsonResponse([
        { field_key: 'registered_address', label: 'Registered address', is_required: false, display_order: 40 },
        { field_key: 'business_type', label: 'Business type', is_required: false, display_order: 50 },
      ]);
    }
    if (path.endsWith('/supplier-status')) {
      return jsonResponse({ case_id: CID, case_reference: 'VO-2026-004816', stage: 'Registration', registration_status_text: 'Received.', deferred_stages_text: 'Later stages are Deferred, not implemented.', updated_at: '2026-12-13T09:45:00Z' });
    }
    if (path.endsWith('/notifications')) return jsonResponse({ items: [], total: 0, limit: 50, offset: 0 });
  }
  if (method === 'POST' && path.includes('/confirm')) {
    const id = path.split('/').slice(-2)[0];
    items = items.map((i) => (i.information_id === id ? { ...i, information_state: 'supplier_confirmed', satisfies_required_field: true } : i));
    return jsonResponse({}, 201);
  }
  if (method === 'POST' && path.endsWith('/registration/resubmissions')) return jsonResponse({ submission: {}, gate: {} }, 201);
  return jsonResponse({ detail: 'unexpected' }, 500);
}

function renderPage() {
  return renderWithProviders(
    <Routes>
      <Route path="/supplier/cases/:caseId/registration" element={<SupplierRegistrationPage />} />
    </Routes>,
    `/supplier/cases/${CID}/registration`,
  );
}

describe('SupplierRegistrationPage', () => {
  beforeEach(() => {
    gate = 'Submitted';
    items = [
      item('p1', 'registered_address', 'proposed', 'Plot 14, Peenya', false),
      item('p2', 'business_type', 'proposed', 'Private limited company', false),
    ];
    fetchMock.mockReset();
    fetchMock.mockImplementation((url: string, init?: RequestInit) => Promise.resolve(route(url, init)));
    vi.stubGlobal('fetch', fetchMock);
    signIn();
  });
  afterEach(() => vi.unstubAllGlobals());

  it('shows the wireframe-1 content from the loaded case', async () => {
    renderPage();
    expect(await screen.findByRole('heading', { level: 1, name: 'Register Northwind Precision Components Pvt Ltd' })).toBeInTheDocument();
    expect(screen.getAllByText('VO-2026-004816').length).toBeGreaterThan(0);
    expect(screen.getByText(/Registration is not qualification, approval, access or work authorization\./)).toBeInTheDocument();
    expect(screen.getByRole('list', { name: 'Registration progress' })).toHaveTextContent('3. Review and confirm pre-filled data (current step)');
    expect(screen.getByText(/review the 2 values proposed/)).toBeInTheDocument();
    expect(screen.getByText('0 of 2 values confirmed.')).toBeInTheDocument();
    expect(screen.getByText('All 2 are required before you can submit.')).toBeInTheDocument();
    expect(screen.getByText('Proposed by Pre-fill Agent')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Request manual support' })).toHaveAttribute('href', `/supplier/cases/${CID}/status#support`);
    expect(screen.getByText('Deferred, not implemented')).toBeInTheDocument();
    expect(screen.getByText(/Cancelled_cheque\.jpg/)).toBeInTheDocument();
  });

  it('keeps Submit disabled until every value is confirmed, then enables it', async () => {
    const user = userEvent.setup();
    renderPage();
    const submit = await screen.findByRole('button', { name: 'Submit confirmed information' });
    expect(submit).toBeDisabled();
    expect(submit).toHaveAttribute('aria-disabled', 'true');

    await user.click(screen.getByLabelText('Confirm registered address'));
    expect(await screen.findByText('1 of 2 values confirmed.')).toBeInTheDocument();
    expect(submit).toBeDisabled();

    await user.click(screen.getByLabelText('Confirm business type'));
    expect(await screen.findByText('2 of 2 values confirmed.')).toBeInTheDocument();
    await waitFor(() => expect(submit).toBeEnabled());

    const confirmCall = fetchMock.mock.calls.find((c) => c[0].includes('/p1/confirm')) as [string, RequestInit];
    expect((confirmCall[1].headers as Record<string, string>)['Idempotency-Key']).toBeTruthy();
    await user.click(submit);
    expect(await screen.findByText('Your confirmed information has been recorded.')).toBeInTheDocument();
  });

  it('resubmits through the resubmissions endpoint when the gate is Resubmission Required', async () => {
    gate = 'Resubmission Required';
    items = [{ ...item('p1', 'registered_address', 'proposed', 'Plot 14', false), information_state: 'supplier_confirmed', satisfies_required_field: true }];
    const user = userEvent.setup();
    renderPage();
    const submit = await screen.findByRole('button', { name: 'Submit confirmed information' });
    await waitFor(() => expect(submit).toBeEnabled());
    await user.click(submit);
    expect(await screen.findByText('Your confirmed information was resubmitted.')).toBeInTheDocument();
    expect(fetchMock.mock.calls.some((c) => c[0].endsWith('/registration/resubmissions'))).toBe(true);
  });

  it('announces the hold text without an internal reason when validation is held', async () => {
    gate = 'Validation Held';
    renderPage();
    const alert = await screen.findByRole('alert');
    expect(alert).toHaveTextContent('We could not complete validation of your tax identifier. Your case is on hold.');
  });

  it('shows a neutral not-found message for a case the supplier cannot see', async () => {
    fetchMock.mockImplementation(() => Promise.resolve(jsonResponse({ detail: 'Case not found' }, 404)));
    renderPage();
    expect(await screen.findByRole('alert')).toHaveTextContent('We could not find that case.');
  });

  it('shows an API error', async () => {
    fetchMock.mockImplementation(() => Promise.resolve(jsonResponse({ detail: 'Service unavailable' }, 503)));
    renderPage();
    expect(await screen.findByRole('alert')).toHaveTextContent('Service unavailable');
  });

  it('shows a loading state first', () => {
    fetchMock.mockImplementation(() => new Promise(() => undefined));
    renderPage();
    expect(screen.getByRole('status')).toHaveTextContent('Loading your registration');
  });
});
