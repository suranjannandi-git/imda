# Frontend (React 18 + TypeScript + Vite)

Node >= 20.19. React Router v6, Tailwind 3 (colour tokens from the wireframe `:root`), vitest + Testing Library, Playwright.

```bash
npm ci
npm run dev            # Vite dev server; /api is proxied to http://localhost:${BACKEND_PORT:-9000}
npm run lint && npx tsc --noEmit
npx vitest --run src/__tests__
npm run build
npx playwright install chromium && npx playwright test e2e/smoke_login.spec.ts
```

- The API base is `import.meta.env.VITE_API_URL ?? '/api/v1'`, built only in `src/lib/api-client.ts`. Leave `VITE_API_URL` unset: the browser calls the same origin and the dev proxy (or nginx) forwards `/api` unchanged.
- `BACKEND_PORT` (optional, default 9000) sets the dev-proxy target; `start.sh` exports it.
- Playwright starts its own throwaway backend (migrate, seed, uvicorn) and Vite on `E2E_BACKEND_PORT` / `E2E_FRONTEND_PORT`; optional `E2E_PYTHON`, `E2E_DATABASE_URL`, `E2E_TEST_TIMEOUT`, `E2E_ACTION_TIMEOUT`, `E2E_NAVIGATION_TIMEOUT`.
- Demo logins (dev builds only) come from `src/lib/demo-logins.ts`, which mirrors `backend/app/seed_data/personas.py` and `SEED_DEFAULT_PASSWORD` in `backend/dev.env`.

## Layout

`src/lib` (api-client, auth-context, utils, demo-logins), `src/components/{auth,layout,ui}`, `src/pages`, `src/types`, `src/__tests__`, `e2e/`.
