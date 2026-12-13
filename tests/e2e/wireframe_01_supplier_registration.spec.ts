import { expect, test, type Page } from './_pipeline_guard';

const PASSWORD = 'ChangeMe!2026Demo';

async function login(page: Page, name: string) {
  await page.goto('/login');
  await page.getByLabel('Login name').fill(name);
  await page.getByLabel('Password').fill(PASSWORD);
  await page.getByRole('button', { name: 'Sign in' }).click();
  await expect(page.getByRole('heading', { name: 'Your registration cases' })).toBeVisible();
}

test('anita.rao confirms the six proposed values and submits', async ({ page }) => {
  await login(page, 'anita.rao');

  // The Northwind registration case in Submitted state (VO-2026-004816) comes from GET /cases.
  const row = page.getByRole('row', { name: /VO-2026-004816/ });
  await expect(row).toBeVisible();
  await row.getByRole('link', { name: 'Registration for VO-2026-004816' }).click();

  await expect(page.getByRole('heading', { level: 1, name: 'Register Northwind Precision Components Pvt Ltd' })).toBeVisible();
  await expect(page.getByText('Registration is not qualification, approval, access or work authorization.')).toBeVisible();
  await expect(page.getByRole('list', { name: 'Registration progress' })).toContainText('3. Review and confirm pre-filled data (current step)');
  await expect(page.getByText('Proposed by Pre-fill Agent')).toBeVisible();
  await expect(page.getByText('1 of 6 values confirmed.')).toBeVisible();

  const submit = page.getByRole('button', { name: 'Submit confirmed information' });
  await expect(submit).toBeDisabled();

  const fields = ['registered address', 'date of incorporation', 'business type', 'small-business status', 'bank account holder'];
  for (const field of fields) {
    await page.getByLabel(`Confirm ${field}`).click();
    const done = page.getByLabel(`Confirmed ${field}`);
    await expect(done).toBeChecked();
    await expect(done).toBeDisabled();
  }

  await expect(page.getByText('6 of 6 values confirmed.')).toBeVisible();
  await expect(submit).toBeEnabled();

  await submit.click();
  await expect(page.getByText('Your confirmed information has been recorded.')).toBeVisible();

  // The status page shows backend data: the same case reference and the registration gate.
  await page.getByRole('link', { name: 'Request manual support' }).click();
  await expect(page.getByRole('heading', { level: 1, name: 'Your case status' })).toBeVisible();
  await expect(page.getByText('VO-2026-004816').first()).toBeVisible();
  await expect(page.getByText('Submitted', { exact: true })).toBeVisible();
});
