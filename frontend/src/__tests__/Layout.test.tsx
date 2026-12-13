import { describe, expect, it } from 'vitest';
import { screen, within } from '@testing-library/react';
import { Layout } from '../components/layout/Layout';
import { makeUser, renderWithProviders, signIn } from '../test/render';

describe('Layout', () => {
  it('shows supplier shell with skip link, landmarks, nav and footer', () => {
    signIn();
    renderWithProviders(
      <Layout>
        <h1>Page</h1>
      </Layout>,
    );
    expect(screen.getByRole('link', { name: 'Skip to main content' })).toHaveAttribute('href', '#main');
    expect(screen.getByRole('banner')).toHaveTextContent('Vendor Portal');
    expect(screen.getByRole('banner')).not.toHaveTextContent('Staff workspace');
    expect(screen.getByRole('banner')).toHaveTextContent('Signed in: Anita Rao, supplier user');
    expect(screen.getByRole('button', { name: 'Sign out' })).toBeInTheDocument();
    const nav = screen.getByRole('navigation', { name: 'Wireframe screens' });
    expect(within(nav).getAllByRole('link').map((a) => a.textContent)).toEqual([
      '1. Supplier registration',
      '2. Supplier case status',
      '3. Employee case view',
      '4. Control room and audit',
    ]);
    expect(screen.getByRole('main')).toHaveAttribute('id', 'main');
    expect(screen.getByRole('contentinfo')).toHaveTextContent('Release 1 covers the Registration gate only.');
  });

  it('shows the staff workspace brand and role label for staff', () => {
    signIn(makeUser({ display_name: 'Meera Iyer', base_role: 'procurement_coordinator', user_type: 'staff' }));
    renderWithProviders(
      <Layout>
        <h1>Page</h1>
      </Layout>,
    );
    expect(screen.getByRole('banner')).toHaveTextContent('Vendor Portal - Staff workspace');
    expect(screen.getByRole('banner')).toHaveTextContent('Signed in: Meera Iyer, Procurement coordinator');
  });
});
