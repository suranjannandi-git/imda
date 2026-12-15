import { expect, test, type Page } from './_pipeline_guard';

const PASSWORD = 'ChangeMe!2026Demo';

async function login(page: Page, name: string) {
  await page.goto('/login');
  await page.getByLabel('Login name').fill(name);
  await page.getByLabel('Password').fill(PASSWORD);
  await page.getByRole('button', { name: 'Sign in' }).click();
  await expect(page.getByRole('heading', { name: 'Your registration cases' })).toBeVisible();
}

test('anita.rao reads the held case status, resubmits and requests manual support', async ({ page }) => {
  await login(page, 'anita.rao');

  const row = page.getByRole('row', { name: /VO-2026-004817/ });
  await expect(row).toBeVisible();
  await row.getByRole('link', { name: 'Status of VO-2026-004817' }).click();

  await expect(page.getByRole('heading', { level: 1, name: 'Your case status' })).toBeVisible();
  // Text below comes from GET /supplier-status (approved templates), not from the page.
  await expect(page.getByText('Action needed from you:')).toBeVisible();
  await expect(page.getByText('Please upload a clearer cancelled cheque by 20 Dec 2026.').first()).toBeVisible();
  await expect(page.getByText('On hold (Validation Held)')).toBeVisible();
  await expect(page.getByText('One or more details need to be corrected and submitted again.')).toBeVisible();
  await expect(page.getByText('This status does not mean you are qualified, approved')).toBeVisible();

  const messages = page.getByRole('region', { name: 'Notices and support' }).or(page.getByRole('complementary', { name: 'Notices and support' }));
  await expect(messages).toContainText('Portal inbox');
  await expect(messages).toContainText('use the link in your portal inbox');

  // Upload a corrected document (metadata, SHA-256 computed in the browser) and resubmit.
  const unique = `Cancelled_cheque_clear_${Date.now()}.txt`;
  await page.getByLabel('Upload corrected document').setInputFiles({ name: unique, mimeType: 'text/plain', buffer: Buffer.from(`clear copy ${Date.now()}`) });
  await page.getByRole('button', { name: 'Resubmit' }).click();
  await expect(page.getByText(/Your correction was resubmitted/)).toBeVisible();
  await expect(page.getByRole('table', { name: /Steps recorded on your case/ })).toContainText(unique);
  await expect(page.getByRole('table', { name: /Steps recorded on your case/ })).toContainText('Correction submitted');

  // Manual support: confirmation shows the case reference.
  await page.getByLabel('Contact number').fill('+91 80 5550 0142');
  await page.getByRole('button', { name: 'Request manual support' }).click();
  await expect(page.getByText(/Reference VO-2026-004817 is attached to it\./)).toBeVisible();
});

test('ravi.kulkarni cannot see another supplier case', async ({ page, apiGuard }) => {
  apiGuard.allow(404, '/api/v1/cases/');
  await login(page, 'anita.rao');
  const href = await page.getByRole('link', { name: 'Status of VO-2026-004817' }).getAttribute('href');
  expect(href).toBeTruthy();
  await page.getByRole('button', { name: 'Sign out' }).click();

  await page.goto('/login');
  await page.getByLabel('Login name').fill('ravi.kulkarni');
  await page.getByLabel('Password').fill(PASSWORD);
  await page.getByRole('button', { name: 'Sign in' }).click();
  await expect(page.getByRole('heading', { name: 'Your registration cases' })).toBeVisible();
  await page.goto(href ?? '/');
  await expect(page.getByRole('alert')).toContainText('We could not find that case.');
});
