import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Layout } from '../components/layout/Layout';
import { GateBadge } from '../components/ui/Badge';
import { Banner } from '../components/ui/Banner';
import { DataTable } from '../components/ui/DataTable';
import { ApiError, apiClient } from '../lib/api-client';
import { useAuth } from '../lib/auth-context';
import { formatUtc, isSupplierRole } from '../lib/utils';
import type { OnboardingCasePage } from '../types/case';

type LoadState = { kind: 'loading' } | { kind: 'error'; message: string } | { kind: 'ready'; page: OnboardingCasePage };

export function HomePage() {
  const { user } = useAuth();
  const [state, setState] = useState<LoadState>({ kind: 'loading' });
  const supplier = user !== null && isSupplierRole(user.base_role);

  useEffect(() => {
    let cancelled = false;
    apiClient
      .get<OnboardingCasePage>('/cases', { query: { limit: 50 } })
      .then((page) => {
        if (!cancelled) setState({ kind: 'ready', page });
      })
      .catch((e: unknown) => {
        if (!cancelled) setState({ kind: 'error', message: e instanceof ApiError ? e.detail : 'Cases could not be loaded.' });
      });
    return () => {
      cancelled = true;
    };
  }, []);

  return (
    <Layout>
      <h1>{supplier ? 'Your registration cases' : 'Cases'}</h1>
      <p className="mb-4 text-muted">
        {supplier
          ? 'Open a case to register, confirm information or see where it stands.'
          : 'Cases you may see. Opening a case shows only what your role may see.'}
      </p>

      <div className="mb-4 flex flex-wrap gap-2">
        {supplier ? (
          <Link className="btn" to="/supplier/cases/new">
            Start a new registration
          </Link>
        ) : (
          <Link className="btn sec" to="/staff/control-room">
            Open control room
          </Link>
        )}
      </div>

      {state.kind === 'loading' && (
        <p role="status" className="hint">
          Loading cases…
        </p>
      )}
      {state.kind === 'error' && (
        <Banner kind="warn" role="alert">
          {state.message}
        </Banner>
      )}
      {state.kind === 'ready' && (
        <section className="card" aria-labelledby="cases">
          <h2 id="cases">Cases</h2>
          {state.page.items.length === 0 ? (
            <p>No cases to show yet.</p>
          ) : (
            <DataTable caption={`${state.page.items.length} of ${state.page.total} cases shown`} label="Cases">
              <thead>
                <tr>
                  <th scope="col">Case</th>
                  <th scope="col">Registration status</th>
                  <th scope="col">Next action</th>
                  <th scope="col">Last updated</th>
                  <th scope="col">Open</th>
                </tr>
              </thead>
              <tbody>
                {state.page.items.map((c) => (
                  <tr key={c.case_id}>
                    <th scope="row">{c.case_reference}</th>
                    <td>
                      <GateBadge status={c.registration_gate_status} />
                    </td>
                    <td>{c.next_action_text ?? '–'}</td>
                    <td>{formatUtc(c.updated_at)}</td>
                    <td>
                      {supplier ? (
                        <span className="flex flex-wrap gap-x-3">
                          <Link to={`/supplier/cases/${c.case_id}/registration`} aria-label={`Registration for ${c.case_reference}`}>
                            Registration
                          </Link>
                          <Link to={`/supplier/cases/${c.case_id}/status`} aria-label={`Status of ${c.case_reference}`}>
                            Status
                          </Link>
                        </span>
                      ) : (
                        <Link to={`/staff/cases/${c.case_id}`} aria-label={`Open case ${c.case_reference}`}>
                          Open case
                        </Link>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </DataTable>
          )}
        </section>
      )}
    </Layout>
  );
}
