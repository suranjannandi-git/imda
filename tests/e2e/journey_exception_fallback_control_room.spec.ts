import { expect, test, type Page } from './_pipeline_guard';

const PASSWORD = 'ChangeMe!2026Demo';
const HARBOR_REF = 'VO-2026-004795';

async function login(page: Page, name: string) {
  await page.goto('/login');
  await page.getByLabel('Login name').fill(name);
  await page.getByLabel('Password').fill(PASSWORD);
  await page.getByRole('button', { name: 'Sign in' }).click();
  await expect(page.getByRole('button', { name: 'Sign out' })).toBeVisible();
}

async function apiToken(page: Page, name: string): Promise<string> {
  const response = await page.request.post('/api/v1/auth/login', { data: { login_name: name, password: PASSWORD } });
  return ((await response.json()) as { access_token: string }).access_token;
}

test('Harbor Metals MDG timeout shows its reconciliation owner and manual fallback; ITSM closed is never approval', async ({ page }) => {
  await login(page, 'rahul.menon');
  await page.goto('/staff/control-room');
  await expect(page.getByRole('heading', { level: 1, name: 'Control room' })).toBeVisible();

  // The in-flight table names the Harbor Metals hold; the reconciliation table shows the MDG boundary exception.
  const cases = page.getByRole('region', { name: /^In-flight cases, scrolls/ });
  const harborRow = cases.getByRole('row', { name: new RegExp(HARBOR_REF) });
  await expect(harborRow).toContainText('Harbor Metals Co');
  const reconciliation = page.getByRole('region', { name: /^Integration reconciliation, scrolls/ });
  const exceptionRow = reconciliation.getByRole('row', { name: new RegExp(HARBOR_REF) });
  await expect(exceptionRow).toContainText('MDG');
  await expect(exceptionRow).toContainText('Timeout');
  await expect(exceptionRow).toContainText(/assigned|not yet assigned/); // reconciliation owner column
  await expect(exceptionRow).toContainText(/Open:|Active:/); // manual fallback column
  await expect(page.getByText(/No result is read as success\./)).toBeVisible();
  await expect(page.locator('p', { hasText: `Related identifiers for ${HARBOR_REF}` })).toContainText('SLP-88197');

  // Evidence history is listed for the control-room case, and the Harbor case opens from the table.
  await expect(page.getByRole('region', { name: /^Evidence history, scrolls/ })).toBeVisible();
  await expect(page.getByText(/Showing \d+ of \d+ entries/)).toBeVisible();
  await harborRow.getByRole('link', { name: HARBOR_REF }).click();
  await expect(page.getByRole('heading', { level: 1, name: new RegExp(`^Case ${HARBOR_REF}`) })).toBeVisible();
  const harborUrl = page.url();
  const caseId = /staff\/cases\/([0-9a-f-]{36})/.exec(harborUrl)?.[1] ?? '';
  expect(caseId).not.toBe('');
  const before = (await page.getByRole('region', { name: /^Lifecycle gates, scrolls/ }).textContent()) ?? '';

  // An ITSM ticket closed for this case is shown as service-management state only; the gate never changes.
  const owner = await apiToken(page, 'sana.owner');
  const closed = await page.request.post(`/api/v1/cases/${caseId}/itsm-links`, {
    headers: { Authorization: `Bearer ${owner}`, 'Idempotency-Key': `e2e-itsm-closed-${Date.now()}` },
    data: { ticket_kind: 'onboarding', update_summary: 'ITSM-CLOSED ticket resolved' },
  });
  expect(closed.status()).toBe(201);
  await page.reload();
  const aside = page.getByRole('complementary', { name: 'Case correlation and coordination' });
  await expect(aside.getByText('Ticket closed')).toBeVisible();
  await expect(aside.getByText('A closed ticket is never shown as supplier approval.')).toBeVisible();
  await expect(page.getByRole('region', { name: /^Lifecycle gates, scrolls/ })).toHaveText(before);
  await expect(page.getByText(/Registration (is )?Validated/)).toHaveCount(0);
});
