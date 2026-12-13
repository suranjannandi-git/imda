import { execFileSync } from 'node:child_process';
import { existsSync } from 'node:fs';
import { resolve } from 'node:path';
import { expect, test, type APIRequestContext, type Page } from './_pipeline_guard';

const PASSWORD = 'ChangeMe!2026Demo';
const backendDir = resolve('../backend');
const venvPython = resolve('../backend/.venv/bin/python');
const py = process.env.E2E_PYTHON ?? (existsSync(venvPython) ? venvPython : 'python');

/** The seed leaves kyc.source_permissions an open decision; the journey needs the owner's ratified permission. */
function ratifyKycSourcePermission() {
  const script = [
    'from app.database import build_engine',
    'from app.config import get_settings',
    'from sqlalchemy.orm import Session',
    'from app.models import PolicyReference',
    's = Session(build_engine(get_settings()))',
    'r = s.get(PolicyReference, "kyc.source_permissions")',
    'r.value_status = "Ratified"',
    'r.value_text = "Official identity source, for registration KYC only"',
    's.commit()',
  ].join('\n');
  execFileSync(py, ['-c', script], {
    cwd: backendDir,
    env: { ...process.env, DATABASE_URL: process.env.E2E_DATABASE_URL ?? 'sqlite:///./e2e.db', ENVIRONMENT: 'development' },
  });
}

async function login(page: Page, name: string) {
  await page.goto('/login');
  await page.getByLabel('Login name').fill(name);
  await page.getByLabel('Password').fill(PASSWORD);
  await page.getByRole('button', { name: 'Sign in' }).click();
  await expect(page.getByRole('button', { name: 'Sign out' })).toBeVisible();
}

async function logout(page: Page) {
  await page.getByRole('button', { name: 'Sign out' }).click();
  await expect(page.getByRole('button', { name: 'Sign in' })).toBeVisible();
}

interface Session {
  token: string;
  userId: string;
}

async function apiLogin(request: APIRequestContext, name: string): Promise<Session> {
  const response = await request.post('/api/v1/auth/login', { data: { login_name: name, password: PASSWORD } });
  expect(response.ok()).toBe(true);
  const body = (await response.json()) as { access_token: string; user: { user_id: string } };
  return { token: body.access_token, userId: body.user.user_id };
}

test('supplier registers, staff request KYC, Compliance dispositions, coordinator records Validated, supplier sees status', async ({ page, apiGuard }) => {
  // Step 4 deliberately tries Validated while the Compliance/Risk task is open; the guard refuses with 400.
  apiGuard.allow(400, '/registration/validated');
  ratifyKycSourcePermission();
  const taxId = `TAX-E2E-${Date.now()}`;

  // 1. Supplier starts a new registration and submits the identifiers.
  await login(page, 'anita.rao');
  await page.goto('/supplier/cases/new');
  await expect(page.getByRole('heading', { level: 1, name: 'Start a new registration' })).toBeVisible();
  await page.getByLabel('Legal entity name').fill('Northwind KYC-PENDING Journey Ltd');
  await page.getByLabel('Tax identifier (GSTIN)').fill(taxId);
  await page.getByRole('button', { name: 'Save identifiers' }).click();
  await page.waitForURL(/\/supplier\/cases\/[0-9a-f-]{36}\/registration$/);
  const caseId = /cases\/([0-9a-f-]{36})\//.exec(page.url())?.[1] ?? '';
  expect(caseId).not.toBe('');

  // 2. Supplier confirms every submitted value.
  const confirms = page.getByRole('checkbox', { name: /^Confirm / });
  await expect(confirms.first()).toBeVisible();
  while ((await confirms.count()) > 0) {
    const before = await confirms.count();
    await confirms.first().click();
    await expect(confirms).toHaveCount(before - 1);
  }
  await expect(page.getByText(/(\d+) of \1 values confirmed\./)).toBeVisible();
  await logout(page);

  // 3. The administrator attaches the staff participants through the API (no screen exists for it).
  const admin = await apiLogin(page.request, 'admin');
  for (const [name, role] of [['meera.iyer', 'procurement_coordinator'], ['kiran.shah', 'compliance_risk_reviewer']] as const) {
    const staff = await apiLogin(page.request, name);
    const response = await page.request.post(`/api/v1/cases/${caseId}/participants`, {
      headers: { Authorization: `Bearer ${admin.token}` },
      data: { user_id: staff.userId, participant_role: role },
    });
    expect(response.status()).toBe(201);
  }

  // 4. meera.iyer requests the KYC check; Validated is refused while the Compliance/Risk task is open.
  await login(page, 'meera.iyer');
  await page.goto(`/staff/cases/${caseId}`);
  await expect(page.getByRole('heading', { level: 1, name: /^Case VO-/ })).toBeVisible();
  await page.getByRole('button', { name: 'Request KYC check' }).click();
  await expect(page.getByText('KYC check requested. The result is assistance only and never sets Validated.')).toBeVisible();
  await page.reload();
  const tasks = page.getByRole('region', { name: /^Routed tasks, scrolls/ });
  await expect(tasks.getByRole('row', { name: /Compliance\/Risk queue/ })).toContainText('Open');

  await page.getByLabel('Authoritative reference').fill('MDG-E2E-1');
  await page.getByRole('button', { name: 'Record Validated' }).click();
  await expect(page.getByText('Validated cannot be recorded yet. These conditions are not met:')).toBeVisible();
  await expect(page.getByRole('list', { name: 'Unmet guards' })).toContainText('no_open_compliance_risk_task');
  await logout(page);

  // 5. kiran.shah records the Compliance/Risk disposition.
  await login(page, 'kiran.shah');
  await page.goto(`/staff/cases/${caseId}`);
  await page.getByLabel(/^Disposition for/).selectOption({ index: 1 });
  await page.getByLabel('Reason (kept in the audit history)').fill('Reviewed the Pending KYC result manually');
  await page.getByRole('button', { name: 'Record disposition' }).click();
  await expect(page.getByText(/Disposition recorded: .*The task is now Dispositioned\./)).toBeVisible();
  await logout(page);

  // 6. meera.iyer records Validated now that the guards are met.
  await login(page, 'meera.iyer');
  await page.goto(`/staff/cases/${caseId}`);
  await page.getByLabel('Authoritative reference').fill('MDG-E2E-1');
  await page.getByRole('button', { name: 'Record Validated' }).click();
  await expect(page.getByText('Registration recorded as Validated.')).toBeVisible();
  await logout(page);

  // 7. The supplier status screen shows the registration status the backend holds.
  await login(page, 'anita.rao');
  const supplier = await apiLogin(page.request, 'anita.rao');
  const response = await page.request.get(`/api/v1/cases/${caseId}`, { headers: { Authorization: `Bearer ${supplier.token}` } });
  const caseBody = (await response.json()) as { registration_gate_status: string; case_reference: string };
  expect(caseBody.registration_gate_status).toBe('Validated');
  await page.goto(`/supplier/cases/${caseId}/status`);
  await expect(page.getByRole('heading', { level: 1, name: 'Your case status' })).toBeVisible();
  await expect(page.getByText(caseBody.case_reference).first()).toBeVisible();
  await expect(page.getByText('Validated', { exact: true }).first()).toBeVisible();
});
