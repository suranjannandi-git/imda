import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { screen, within } from '@testing-library/react';
import { HomePage } from '../pages/HomePage';
import type { OnboardingCase } from '../types/case';
import { jsonResponse, makeUser, renderWithProviders, signIn } from '../test/render';

const CASE: OnboardingCase = {
  case_id: '11111111-1111-1111-1111-111111111111',
  case_reference: 'VO-2026-004817',
  supplier_org_id: '22222222-2222-2222-2222-222222222222',
  case_status: 'Held',
  current_stage: 'Registration',
  next_action_text: 'Confirm values',
  created_by_user_id: '33333333-3333-3333-3333-333333333333',
  created_at: '2026-12-13T09:12:00Z',
  updated_at: '2026-12-13T10:05:00Z',
  registration_gate_status: 'Validation Held',
};

describe('HomePage', () => {
  const fetchMock = vi.fn();
  beforeEach(() => {
    fetchMock.mockReset();
    vi.stubGlobal('fetch', fetchMock);
  });
  afterEach(() => vi.unstubAllGlobals());

  it('supplier: calls GET /cases and links to registration and status', async () => {
    signIn();
    fetchMock.mockResolvedValue(jsonResponse({ items: [CASE], total: 1, limit: 50, offset: 0 }));
    renderWithProviders(<HomePage />);
    const table = await screen.findByRole('table');
    expect((fetchMock.mock.calls[0] as [string])[0]).toBe('/api/v1/cases?limit=50');
    expect(within(table).getByText('VO-2026-004817')).toBeInTheDocument();
    expect(within(table).getByText('Validation Held')).toBeInTheDocument();
    expect(within(table).getByRole('link', { name: 'Registration for VO-2026-004817' })).toHaveAttribute(
      'href',
      `/supplier/cases/${CASE.case_id}/registration`,
    );
    expect(within(table).getByRole('link', { name: 'Status of VO-2026-004817' })).toHaveAttribute('href', `/supplier/cases/${CASE.case_id}/status`);
    expect(screen.getByRole('link', { name: 'Start a new registration' })).toHaveAttribute('href', '/supplier/cases/new');
  });

  it('staff: links to the case view and the control room', async () => {
    signIn(makeUser({ display_name: 'Meera Iyer', base_role: 'procurement_coordinator', user_type: 'staff' }));
    fetchMock.mockResolvedValue(jsonResponse({ items: [CASE], total: 1, limit: 50, offset: 0 }));
    renderWithProviders(<HomePage />);
    expect(await screen.findByRole('link', { name: 'Open case VO-2026-004817' })).toHaveAttribute('href', `/staff/cases/${CASE.case_id}`);
    expect(screen.getByRole('link', { name: 'Open control room' })).toHaveAttribute('href', '/staff/control-room');
  });

  it('shows an empty state', async () => {
    signIn();
    fetchMock.mockResolvedValue(jsonResponse({ items: [], total: 0, limit: 50, offset: 0 }));
    renderWithProviders(<HomePage />);
    expect(await screen.findByText('No cases to show yet.')).toBeInTheDocument();
  });

  it('shows an alert when the list cannot be loaded', async () => {
    signIn();
    fetchMock.mockResolvedValue(jsonResponse({ detail: 'Server error' }, 500));
    renderWithProviders(<HomePage />);
    expect(await screen.findByRole('alert')).toHaveTextContent('Server error');
  });
});
