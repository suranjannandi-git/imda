import { expect, test, type Page } from './_pipeline_guard';

const PASSWORD = 'ChangeMe!2026Demo';

async function login(page: Page, name: string) {
  await page.goto('/login');
  await page.getByLabel('Login name').fill(name);
  await page.getByLabel('Password').fill(PASSWORD);
  await page.getByRole('button', { name: 'Sign in' }).click();
  await expect(page.getByRole('button', { name: 'Sign out' })).toBeVisible();
}

async function token(page: Page, name: string): Promise<string> {
  const response = await page.request.post('/api/v1/auth/login', { data: { login_name: name, password: PASSWORD } });
  return ((await response.json()) as { access_token: string }).access_token;
}

test('ravi.kulkarni cannot open a Northwind case and receives no protected content', async ({ page, apiGuard }) => {
  apiGuard.allow(404, '/api/v1/cases/');
  const anita = await token(page, 'anita.rao');
  const list = await page.request.get('/api/v1/cases', { headers: { Authorization: `Bearer ${anita}` }, params: { case_reference: 'VO-2026-004816' } });
  const northwind = ((await list.json()) as { items: Array<{ case_id: string }> }).items[0];
  expect(northwind).toBeTruthy();

  await login(page, 'ravi.kulkarni');
  const rows = page.getByRole('row', { name: /VO-2026-004816/ });
  await expect(rows).toHaveCount(0);

  for (const path of [`/supplier/cases/${northwind.case_id}/registration`, `/supplier/cases/${northwind.case_id}/status`]) {
    await page.goto(path);
    await expect(page.getByText(/not found|could not be found|not available/i).first()).toBeVisible();
    await expect(page.getByText('Northwind Precision Components Pvt Ltd')).toHaveCount(0);
  }

  const direct = await page.request.get(`/api/v1/cases/${northwind.case_id}`, { headers: { Authorization: `Bearer ${await token(page, 'ravi.kulkarni')}` } });
  expect(direct.status()).toBe(404);
});

test('after logout a protected route redirects to login', async ({ page }) => {
  await login(page, 'anita.rao');
  await page.goto('/supplier/cases/new');
  await expect(page.getByRole('heading', { level: 1, name: 'Start a new registration' })).toBeVisible();

  await page.getByRole('button', { name: 'Sign out' }).click();
  await expect(page.getByRole('button', { name: 'Sign in' })).toBeVisible();

  await page.goto('/supplier/cases/new');
  await expect(page).toHaveURL(/\/login/);
  await expect(page.getByRole('heading', { level: 1, name: 'Start a new registration' })).toHaveCount(0);
  await page.goto('/staff/control-room');
  await expect(page).toHaveURL(/\/login/);
});
