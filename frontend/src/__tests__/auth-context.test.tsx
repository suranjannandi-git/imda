import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { act, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { useAuth } from '../lib/auth-context';
import { SESSION_KEY, jsonResponse, makeToken, renderWithProviders, signIn } from '../test/render';

function Probe() {
  const { user, token, login, logout } = useAuth();
  return (
    <div>
      <p data-testid="who">{user ? `${user.display_name}|${token}` : 'anonymous'}</p>
      <button onClick={() => void login('anita.rao', 'pw').catch(() => undefined)}>do login</button>
      <button onClick={() => void logout()}>do logout</button>
    </div>
  );
}

describe('auth-context', () => {
  const fetchMock = vi.fn();
  beforeEach(() => {
    fetchMock.mockReset();
    vi.stubGlobal('fetch', fetchMock);
  });
  afterEach(() => vi.unstubAllGlobals());

  it('logs in via POST /auth/login and stores the session', async () => {
    fetchMock.mockResolvedValue(jsonResponse(makeToken()));
    renderWithProviders(<Probe />);
    await userEvent.click(screen.getByRole('button', { name: 'do login' }));
    await waitFor(() => expect(screen.getByTestId('who')).toHaveTextContent('Anita Rao|tok-123'));
    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(url).toBe('/api/v1/auth/login');
    expect(JSON.parse(init.body as string)).toEqual({ login_name: 'anita.rao', password: 'pw' });
    expect(sessionStorage.getItem(SESSION_KEY)).toContain('tok-123');
  });

  it('restores a session from sessionStorage', () => {
    signIn();
    renderWithProviders(<Probe />);
    expect(screen.getByTestId('who')).toHaveTextContent('Anita Rao|tok-123');
  });

  it('logout calls POST /auth/logout with the bearer token and clears the session', async () => {
    signIn();
    fetchMock.mockResolvedValue(jsonResponse(null, 204));
    renderWithProviders(<Probe />);
    await userEvent.click(screen.getByRole('button', { name: 'do logout' }));
    await waitFor(() => expect(screen.getByTestId('who')).toHaveTextContent('anonymous'));
    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(url).toBe('/api/v1/auth/logout');
    expect((init.headers as Record<string, string>).Authorization).toBe('Bearer tok-123');
    expect(sessionStorage.getItem(SESSION_KEY)).toBeNull();
  });

  it('a 401 on any other call signs the user out', async () => {
    signIn();
    fetchMock.mockResolvedValue(jsonResponse({ detail: 'expired' }, 401));
    const { apiClient } = await import('../lib/api-client');
    renderWithProviders(<Probe />);
    await act(async () => {
      await apiClient.get('/cases').catch(() => undefined);
    });
    expect(screen.getByTestId('who')).toHaveTextContent('anonymous');
  });
});
