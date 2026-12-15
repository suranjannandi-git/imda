import { describe, expect, it } from 'vitest';
import { screen } from '@testing-library/react';
import { Route, Routes } from 'react-router-dom';
import { RequireAuth } from '../components/auth/RequireAuth';
import { renderWithProviders, signIn } from '../test/render';

function tree() {
  return (
    <Routes>
      <Route path="/login" element={<p>login screen</p>} />
      <Route
        path="/private"
        element={
          <RequireAuth>
            <p>private content</p>
          </RequireAuth>
        }
      />
    </Routes>
  );
}

describe('RequireAuth', () => {
  it('redirects anonymous visitors to /login', () => {
    renderWithProviders(tree(), '/private');
    expect(screen.getByText('login screen')).toBeInTheDocument();
    expect(screen.queryByText('private content')).not.toBeInTheDocument();
  });

  it('renders children for a signed-in user', () => {
    signIn();
    renderWithProviders(tree(), '/private');
    expect(screen.getByText('private content')).toBeInTheDocument();
  });
});
