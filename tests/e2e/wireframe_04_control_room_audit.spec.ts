import { expect, test, type Page } from './_pipeline_guard';

const PASSWORD = 'ChangeMe!2026Demo';

async function login(page: Page, name: string) {
  await page.goto('/login');
  await page.getByLabel('Login name').fill(name);
  await page.getByLabel('Password').fill(PASSWORD);
  await page.getByRole('button', { name: 'Sign in' }).click();
  await expect(page.getByRole('button', { name: 'Sign out' })).toBeVisible();
}

async function backendHeldCount(page: Page): Promise<number> {
  const login = await page.request.post('/api/v1/auth/login', { data: { login_name: 'rahul.menon', password: PASSWORD } });
  const token = ((await login.json()) as { access_token: string }).access_token;
  const response = await page.request.get('/api/v1/control-room/cases', { headers: { Authorization: `Bearer ${token}` }, params: { limit: 200 } });
  const body = (await response.json()) as { items: Array<{ registration_gate_status: string }> };
  return body.items.filter((c) => c.registration_gate_status === 'Validation Held').length;
}

test('rahul.menon filters the control room, opens a case and reads evidence history and report definitions', async ({ page }) => {
  await login(page, 'rahul.menon');
  await page.goto('/staff/control-room');
  await expect(page.getByRole('heading', { level: 1, name: 'Control room' })).toBeVisible();

  const cases = page.getByRole('region', { name: /^In-flight cases, scrolls/ });
  await expect(cases.getByRole('row')).not.toHaveCount(1);

  await page.getByLabel('Status').selectOption({ label: 'Validation Held' });
  await page.getByRole('button', { name: 'Apply filters' }).click();

  await expect(page.locator('caption', { hasText: /cases shown \(page 1 of 1, 25 per page\)/ })).toBeVisible();
  // Header row plus the cases the backend returned for the filter.
  const held = await backendHeldCount(page);
  expect(held).toBeGreaterThanOrEqual(3);
  await expect(cases.getByRole('row')).toHaveCount(held + 1);
  await expect(page.locator('caption', { hasText: `${held} of ${held} cases shown` })).toBeVisible();
  await expect(cases.getByRole('row', { name: /VO-2026-004795/ })).toContainText('Harbor Metals Co');

  const rec = page.getByRole('region', { name: /^Integration reconciliation, scrolls/ });
  await expect(rec.getByRole('row', { name: /VO-2026-004795/ })).toContainText('MDG');
  await expect(page.locator('p', { hasText: 'Related identifiers for VO-2026-004795' })).toContainText('SLP-88197');

  const history = page.getByRole('region', { name: /^Evidence history, scrolls/ });
  await expect(page.getByRole('heading', { name: /Evidence history – VO-2026-004817/ })).toBeVisible();
  await expect(history.getByText('Agent assistance').first()).toBeVisible();
  await expect(history.getByText('Outcome Pending recorded')).toBeVisible();
  const rowCount = await history.getByRole('row').count();
  expect(rowCount).toBeGreaterThanOrEqual(8);
  await expect(page.getByText(/Showing \d+ of \d+ entries/)).toBeVisible();

  const report = page.getByRole('complementary', { name: 'Reports' });
  await expect(report.getByRole('heading', { name: 'Measure definitions' })).toBeVisible();
  await expect(report.getByText(/Time since the case entered its current hold|pending/i).first()).toBeVisible();
  await expect(report.getByText('No target is shown. Targets await owner-defined baselines.')).toBeVisible();
  expect(await report.getByRole('listitem').count()).toBeGreaterThanOrEqual(5);

  const firstLink = cases.getByRole('link').first();
  const reference = (await firstLink.textContent()) ?? '';
  expect(reference).toMatch(/^VO-\d{4}-\d+$/);
  await firstLink.click();
  await expect(page.getByRole('heading', { level: 1, name: new RegExp(`^Case ${reference}`) })).toBeVisible();
  await expect(page.getByRole('region', { name: /^Routed tasks, scrolls/ })).toBeVisible();
});
