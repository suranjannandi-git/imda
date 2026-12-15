import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { Route, Routes } from 'react-router-dom';
import { LoginPage } from '../pages/LoginPage';
import { DEMO_LOGINS, DEMO_PASSWORD } from '../lib/demo-logins';
import { jsonResponse, makeToken, renderWithProviders } from '../test/render';

function tree() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route path="/" element={<p>home screen</p>} />
    </Routes>
  );
}

describe('LoginPage', () => {
  const fetchMock = vi.fn();
  beforeEach(() => {
    fetchMock.mockReset();
    vi.stubGlobal('fetch', fetchMock);
  });
  afterEach(() => vi.unstubAllGlobals());

  it('lists the nine seeded demo logins', () => {
    renderWithProviders(tree(), '/login');
    expect(DEMO_LOGINS).toHaveLength(9);
    expect(screen.getByRole('row', { name: /anita\.rao/ })).toBeInTheDocument();
    expect(screen.getByRole('row', { name: /admin/ })).toBeInTheDocument();
  });

  it('signs in through the form and goes home', async () => {
    fetchMock.mockResolvedValue(jsonResponse(makeToken()));
    renderWithProviders(tree(), '/login');
    await userEvent.type(screen.getByLabelText('Login name'), 'anita.rao');
    await userEvent.type(screen.getByLabelText('Password'), DEMO_PASSWORD);
    await userEvent.click(screen.getByRole('button', { name: 'Sign in' }));
    expect(await screen.findByText('home screen')).toBeInTheDocument();
  });

  it('the fill-in button copies a demo login into the form', async () => {
    renderWithProviders(tree(), '/login');
    await userEvent.click(screen.getByRole('button', { name: 'Fill in meera.iyer' }));
    expect(screen.getByLabelText('Login name')).toHaveValue('meera.iyer');
    expect(screen.getByLabelText('Password')).toHaveValue(DEMO_PASSWORD);
  });

  it('shows the server detail on a failed login', async () => {
    fetchMock.mockResolvedValue(jsonResponse({ detail: 'Invalid login name or password.' }, 401));
    renderWithProviders(tree(), '/login');
    await userEvent.type(screen.getByLabelText('Login name'), 'x');
    await userEvent.type(screen.getByLabelText('Password'), 'y');
    await userEvent.click(screen.getByRole('button', { name: 'Sign in' }));
    await waitFor(() => expect(screen.getByRole('alert')).toHaveTextContent('Invalid login name or password.'));
  });
});
