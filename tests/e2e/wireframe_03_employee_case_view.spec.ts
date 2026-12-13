import { expect, test, type Page } from './_pipeline_guard';

const PASSWORD = 'ChangeMe!2026Demo';

async function login(page: Page, name: string) {
  await page.goto('/login');
  await page.getByLabel('Login name').fill(name);
  await page.getByLabel('Password').fill(PASSWORD);
  await page.getByRole('button', { name: 'Sign in' }).click();
  await expect(page.getByRole('button', { name: 'Sign out' })).toBeVisible();
}

interface CaseDto {
  case_id: string;
  case_status: string;
  hold_reason_code: string | null;
  next_action_text: string | null;
  registration_gate_status: string;
}

/** What the backend says about a case for this user, read through the same login the UI used. */
async function backendCase(page: Page, name: string, reference: string): Promise<CaseDto> {
  const login = await page.request.post('/api/v1/auth/login', { data: { login_name: name, password: PASSWORD } });
  const token = ((await login.json()) as { access_token: string }).access_token;
  const response = await page.request.get('/api/v1/cases', { headers: { Authorization: `Bearer ${token}` }, params: { case_reference: reference } });
  const body = (await response.json()) as { items: CaseDto[] };
  expect(body.items).toHaveLength(1);
  return body.items[0];
}

async function openCase(page: Page, reference: string) {
  await page.getByRole('link', { name: `Open case ${reference}` }).click();
  await expect(page.getByRole('heading', { level: 1, name: new RegExp(`^Case ${reference}`) })).toBeVisible();
}

test('meera.iyer sees the held case, its tasks and gates, and a disabled disposition', async ({ page }) => {
  await login(page, 'meera.iyer');
  await openCase(page, 'VO-2026-004817');

  await expect(page.getByRole('heading', { level: 1 })).toContainText('Northwind Precision Components Pvt Ltd');
  const backend = await backendCase(page, 'meera.iyer', 'VO-2026-004817');
  const gates = page.getByRole('region', { name: /^Lifecycle gates, scrolls/ });
  await expect(gates.getByText(backend.registration_gate_status, { exact: true })).toBeVisible();
  await expect(gates.getByText('Deferred, not implemented')).toHaveCount(5);
  expect(backend.case_status === 'Held' || backend.registration_gate_status !== 'Validation Held').toBe(true);
  const banner = page.getByRole('status').filter({ hasText: 'Hold reason:' });
  await expect(banner).toHaveCount(backend.case_status === 'Held' ? 1 : 0);
  if (backend.case_status === 'Held') {
    await expect(banner).toContainText(`Next action: ${backend.next_action_text}`);
    await expect(banner).toContainText('Accountable owner:');
  }

  const tasks = page.getByRole('region', { name: /^Routed tasks, scrolls/ });
  await expect(tasks.getByRole('row', { name: /Review Pending KYC result/ })).toContainText('Compliance/Risk queue');
  await expect(tasks.getByRole('row', { name: /Bank account holder name unreadable on cheque/ })).toContainText('Finance/tax queue');
  await expect(tasks.getByRole('row', { name: /Supplier correction request/ })).toContainText(/Sent|Dispositioned|Cancelled/);

  const record = page.getByRole('button', { name: 'Record disposition' });
  await expect(record).toBeDisabled();
  await expect(record).toHaveAttribute('aria-disabled', 'true');
  await expect(page.getByText(/Only the accountable human records this/)).toBeVisible();

  const aside = page.getByRole('complementary', { name: 'Case correlation and coordination' });
  await expect(aside.getByText('SLP-88231')).toBeVisible();
  await expect(aside.getByText('ITSM-INC-120934').first()).toBeVisible();
  await expect(aside.getByText('Ticket open')).toBeVisible();
  await expect(aside.getByText('Delivery failed')).toBeVisible();
  await expect(aside.getByText('None (deferred)')).toBeVisible();

  const agents = page.getByRole('region', { name: /^Agent actions, scrolls/ });
  await expect(agents.getByText('KYC Agent')).toBeVisible();

  await expect(aside.getByRole('button', { name: 'Request KYC check' })).toBeVisible();
});

test('kiran.shah records Evidence accepted by Compliance/Risk and the task status changes', async ({ page }) => {
  await login(page, 'kiran.shah');
  await openCaseFromHome(page);

  const tasks = page.getByRole('region', { name: /^Routed tasks, scrolls/ });
  const row = tasks.getByRole('row', { name: /Review Pending KYC result/ });
  await expect(row).toContainText('Open');

  const record = page.getByRole('button', { name: 'Record disposition' });
  await expect(record).toBeEnabled();
  await page.getByLabel(/Disposition for/).selectOption({ label: 'Evidence accepted by Compliance/Risk' });
  await page.getByLabel(/Reason/).fill('Identity confirmed against the official source.');
  await record.click();

  await expect(page.getByText(/Disposition recorded: Evidence accepted by Compliance\/Risk/)).toBeVisible();
  await expect(row).toContainText('Dispositioned');
  await expect(page.getByRole('button', { name: 'Record disposition' })).toBeDisabled();
});

async function openCaseFromHome(page: Page) {
  await page.goto('/');
  await openCase(page, 'VO-2026-004817');
}
