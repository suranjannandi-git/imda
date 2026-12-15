import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { Route, Routes } from 'react-router-dom';
import { NewRegistrationPage } from '../pages/NewRegistrationPage';
import { jsonResponse, renderWithProviders, signIn } from '../test/render';

const fetchMock = vi.fn<(url: string, init?: RequestInit) => Promise<Response>>();

function renderPage() {
  return renderWithProviders(
    <Routes>
      <Route path="/supplier/cases/new" element={<NewRegistrationPage />} />
      <Route path="/supplier/cases/:caseId/registration" element={<p>registration screen</p>} />
    </Routes>,
    '/supplier/cases/new',
  );
}

describe('NewRegistrationPage', () => {
  beforeEach(() => {
    fetchMock.mockReset();
    vi.stubGlobal('fetch', fetchMock);
    signIn();
  });
  afterEach(() => vi.unstubAllGlobals());

  it('reuses the wireframe-1 entity identifiers card', () => {
    renderPage();
    expect(screen.getByRole('heading', { name: '1. Entity identifiers' })).toBeInTheDocument();
    expect(screen.getByLabelText('Legal entity name')).toBeInTheDocument();
    expect(screen.getByLabelText('Tax identifier (GSTIN)')).toBeInTheDocument();
    expect(screen.getByLabelText('Country of registration')).toHaveValue('IN');
    expect(screen.getByLabelText('Authorized representative email')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Save identifiers' })).toBeInTheDocument();
  });

  it('shows validation errors and sends nothing when required fields are empty', async () => {
    const user = userEvent.setup();
    renderPage();
    await user.click(screen.getByRole('button', { name: 'Save identifiers' }));
    expect(screen.getByText('Enter the legal entity name.')).toBeInTheDocument();
    expect(screen.getByText('Enter the tax identifier.')).toBeInTheDocument();
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it('creates the case, submits the registration with idempotency keys, then opens the registration screen', async () => {
    fetchMock.mockImplementation((url: string) =>
      Promise.resolve(
        url.endsWith('/cases')
          ? jsonResponse({ case_id: 'abc', case_reference: 'VO-1', registration_gate_status: 'Draft' }, 201)
          : jsonResponse({ submission: {}, gate: {} }, 201),
      ),
    );
    const user = userEvent.setup();
    renderPage();
    await user.type(screen.getByLabelText('Legal entity name'), 'Acme Ltd');
    await user.type(screen.getByLabelText('Tax identifier (GSTIN)'), '29AABCA1111K1ZP');
    await user.click(screen.getByRole('button', { name: 'Save identifiers' }));

    expect(await screen.findByText('registration screen')).toBeInTheDocument();
    const [createUrl, createInit] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(createUrl).toBe('/api/v1/cases');
    expect(JSON.parse(createInit.body as string)).toEqual({ legal_entity_name: 'Acme Ltd', tax_identifier: '29AABCA1111K1ZP', country_code: 'IN' });
    expect((createInit.headers as Record<string, string>)['Idempotency-Key']).toBeTruthy();
    const [submitUrl, submitInit] = fetchMock.mock.calls[1] as [string, RequestInit];
    expect(submitUrl).toBe('/api/v1/cases/abc/registration/submissions');
    expect((submitInit.headers as Record<string, string>)['Idempotency-Key']).toBeTruthy();
  });

  it('shows the API error and retries only the submission, never creating a second case', async () => {
    let submitCalls = 0;
    fetchMock.mockImplementation((url: string) => {
      if (url.endsWith('/cases')) return Promise.resolve(jsonResponse({ case_id: 'abc' }, 201));
      submitCalls += 1;
      return Promise.resolve(submitCalls === 1 ? jsonResponse({ detail: 'Validation failed' }, 422) : jsonResponse({ submission: {}, gate: {} }, 201));
    });
    const user = userEvent.setup();
    renderPage();
    await user.type(screen.getByLabelText('Legal entity name'), 'Acme Ltd');
    await user.type(screen.getByLabelText('Tax identifier (GSTIN)'), 'X1');
    await user.click(screen.getByRole('button', { name: 'Save identifiers' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('Validation failed');
    await user.click(screen.getByRole('button', { name: 'Save identifiers' }));
    expect(await screen.findByText('registration screen')).toBeInTheDocument();
    expect(fetchMock.mock.calls.filter((c) => c[0].endsWith('/cases'))).toHaveLength(1);
  });
});
