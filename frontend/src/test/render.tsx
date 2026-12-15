import { render } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { AuthProvider } from '../lib/auth-context';
import type { TokenResponse, UserAccount } from '../types/auth';

export const SESSION_KEY = 'vendor-portal.session';

export function makeUser(overrides: Partial<UserAccount> = {}): UserAccount {
  return {
    user_id: '00000000-0000-0000-0000-000000000001',
    login_name: 'anita.rao',
    display_name: 'Anita Rao',
    user_type: 'supplier',
    base_role: 'supplier_user',
    supplier_org_id: '00000000-0000-0000-0000-0000000000a1',
    access_status: 'active',
    password_changed_at: null,
    last_login_at: null,
    created_at: '2026-12-13T09:00:00Z',
    updated_at: '2026-12-13T09:00:00Z',
    ...overrides,
  };
}

export function makeToken(user: UserAccount = makeUser()): TokenResponse {
  return { access_token: 'tok-123', token_type: 'bearer', expires_at: '2026-12-14T09:00:00Z', inactivity_timeout_seconds: 1800, user };
}

/** Pre-seed a signed-in session the way AuthProvider stores it. */
export function signIn(user: UserAccount = makeUser()): void {
  sessionStorage.setItem(SESSION_KEY, JSON.stringify({ token: 'tok-123', user }));
}

export function jsonResponse(body: unknown, status = 200): Response {
  return new Response(status === 204 ? null : JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });
}

/** The one render helper: same providers as main.tsx, with a memory router. */
export function renderWithProviders(ui: React.ReactElement, route = '/') {
  return render(
    <MemoryRouter initialEntries={[route]}>
      <AuthProvider>{ui}</AuthProvider>
    </MemoryRouter>,
  );
}
