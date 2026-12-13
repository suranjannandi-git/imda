import { expect, test } from './_pipeline_guard';

// Seeded persona (backend/app/seed_data/personas.py) and SEED_DEFAULT_PASSWORD (backend/dev.env).
const LOGIN_NAME = 'anita.rao';
const PASSWORD = 'ChangeMe!2026Demo';

test('anita.rao signs in through the login form', async ({ page }) => {
  await page.goto('/login');
  await page.getByLabel('Login name').fill(LOGIN_NAME);
  await page.getByLabel('Password').fill(PASSWORD);
  await page.getByRole('button', { name: 'Sign in' }).click();

  // The header shows the display name the backend returned from POST /auth/login.
  await expect(page.getByRole('banner')).toContainText('Signed in: Anita Rao, supplier user');
  await expect(page.getByRole('heading', { name: 'Your registration cases' })).toBeVisible();
  await expect(page.getByRole('navigation', { name: 'Wireframe screens' })).toBeVisible();
});
