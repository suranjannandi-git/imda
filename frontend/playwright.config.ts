import { readFileSync, existsSync } from 'node:fs';
import { resolve } from 'node:path';
import { defineConfig } from '@playwright/test';

const backendPort = process.env.E2E_BACKEND_PORT ?? '9100';
const frontendPort = process.env.E2E_FRONTEND_PORT ?? '5200';
const venvPython = resolve('../backend/.venv/bin/python');
const py = process.env.E2E_PYTHON ?? (existsSync(venvPython) ? venvPython : 'python');

/** Committed local-development values (backend/dev.env), the defaults for the throwaway backend. */
function devEnv(): Record<string, string> {
  const file = resolve('../backend/dev.env');
  const out: Record<string, string> = {};
  if (!existsSync(file)) return out;
  for (const raw of readFileSync(file, 'utf-8').split(/\r?\n/)) {
    const line = raw.trim();
    if (!line || line.startsWith('#') || !line.includes('=')) continue;
    const idx = line.indexOf('=');
    out[line.slice(0, idx).trim()] = line.slice(idx + 1).trim();
  }
  return out;
}

export default defineConfig({
  testDir: '../tests/e2e',
  retries: 0,
  workers: 1,
  timeout: Number(process.env.E2E_TEST_TIMEOUT ?? 30_000),
  reporter: [['list'], ['junit', { outputFile: '../.verification/playwright.xml' }]],
  use: {
    baseURL: `http://127.0.0.1:${frontendPort}`,
    actionTimeout: Number(process.env.E2E_ACTION_TIMEOUT ?? 10_000),
    navigationTimeout: Number(process.env.E2E_NAVIGATION_TIMEOUT ?? 15_000),
  },
  webServer: [
    {
      command: `"${py}" -c "import os; os.path.exists('e2e.db') and os.remove('e2e.db')" && "${py}" -m alembic upgrade head && "${py}" -m app.seed && "${py}" -m uvicorn app.main:app --host 127.0.0.1 --port ${backendPort}`,
      cwd: '../backend',
      url: `http://127.0.0.1:${backendPort}/health`,
      reuseExistingServer: false,
      timeout: 180_000,
      stdout: 'pipe',
      stderr: 'pipe',
      env: {
        ...devEnv(),
        DATABASE_URL: process.env.E2E_DATABASE_URL ?? 'sqlite:///./e2e.db',
        ENVIRONMENT: 'development',
      },
    },
    {
      command: `npm run dev -- --host 127.0.0.1 --port ${frontendPort} --strictPort`,
      url: `http://127.0.0.1:${frontendPort}`,
      reuseExistingServer: false,
      timeout: 180_000,
      stdout: 'pipe',
      stderr: 'pipe',
      env: { BACKEND_PORT: backendPort },
    },
  ],
});
