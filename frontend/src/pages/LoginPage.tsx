import { useState, type FormEvent } from 'react';
import { Navigate, useLocation, useNavigate } from 'react-router-dom';
import { Layout } from '../components/layout/Layout';
import { Banner } from '../components/ui/Banner';
import { DataTable } from '../components/ui/DataTable';
import { ApiError } from '../lib/api-client';
import { useAuth } from '../lib/auth-context';
import { DEMO_LOGINS, DEMO_PASSWORD } from '../lib/demo-logins';

export function LoginPage() {
  const { user, login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [loginName, setLoginName] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  if (user) return <Navigate to="/" replace />;

  const from = (location.state as { from?: string } | null)?.from ?? '/';

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await login(loginName.trim(), password);
      navigate(from, { replace: true });
    } catch (e) {
      setError(e instanceof ApiError ? e.detail : 'Sign in failed. Try again.');
    } finally {
      setBusy(false);
    }
  }

  return (
    <Layout>
      <h1>Sign in</h1>
      <p className="mb-4 text-muted">Use your portal account. Registration is not qualification, approval, access or work authorization.</p>
      <div className="grid gap-4 md:grid-cols-[1fr_1.4fr]">
        <section className="card" aria-labelledby="signin">
          <h2 id="signin">Account</h2>
          {error && (
            <Banner kind="warn" role="alert">
              {error}
            </Banner>
          )}
          <form onSubmit={(e) => void onSubmit(e)}>
            <label htmlFor="login_name">Login name</label>
            <input id="login_name" type="text" autoComplete="username" value={loginName} onChange={(e) => setLoginName(e.target.value)} required />
            <label htmlFor="password">Password</label>
            <input id="password" type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} required />
            <div className="mt-3 flex flex-wrap gap-2">
              <button className="btn" type="submit" disabled={busy}>
                {busy ? 'Signing in…' : 'Sign in'}
              </button>
            </div>
          </form>
        </section>
        {import.meta.env.PROD ? null : (
          <section className="card" aria-labelledby="demo">
            <h2 id="demo">Demo logins</h2>
            <p className="hint mb-2">
              Local development data only. Password for every demo login: <strong>{DEMO_PASSWORD}</strong>
            </p>
            <DataTable caption="Seeded demo logins" label="Demo logins">
              <thead>
                <tr>
                  <th scope="col">Login name</th>
                  <th scope="col">Role</th>
                  <th scope="col">Use</th>
                </tr>
              </thead>
              <tbody>
                {DEMO_LOGINS.map((d) => (
                  <tr key={d.loginName}>
                    <th scope="row">{d.loginName}</th>
                    <td>{d.roleLabel}</td>
                    <td>
                      <button
                        type="button"
                        className="btn sec"
                        aria-label={`Fill in ${d.loginName}`}
                        onClick={() => {
                          setLoginName(d.loginName);
                          setPassword(DEMO_PASSWORD);
                        }}
                      >
                        Fill in
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </DataTable>
          </section>
        )}
      </div>
    </Layout>
  );
}
