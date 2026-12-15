import { Link, useLocation, useNavigate, useParams } from 'react-router-dom';
import { useAuth } from '../../lib/auth-context';
import { cx, isSupplierRole, roleLabel } from '../../lib/utils';

interface NavTarget {
  label: string;
  to: string;
  active: boolean;
}

function screens(caseId: string | undefined, pathname: string): NavTarget[] {
  const registration = caseId ? `/supplier/cases/${caseId}/registration` : '/supplier/cases/new';
  const status = caseId ? `/supplier/cases/${caseId}/status` : '/';
  const staffCase = caseId ? `/staff/cases/${caseId}` : '/';
  return [
    { label: '1. Supplier registration', to: registration, active: pathname.endsWith('/registration') || pathname === '/supplier/cases/new' },
    { label: '2. Supplier case status', to: status, active: pathname.endsWith('/status') },
    { label: '3. Employee case view', to: staffCase, active: pathname.startsWith('/staff/cases/') },
    { label: '4. Control room and audit', to: '/staff/control-room', active: pathname === '/staff/control-room' },
  ];
}

/** Page frame from the wireframes: skip link, header, screens nav, main landmark, footer. */
export function Layout({ children }: { children: React.ReactNode }) {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const { pathname } = useLocation();
  const { caseId } = useParams();
  const staff = user !== null && !isSupplierRole(user.base_role);

  async function signOut() {
    await logout();
    navigate('/login', { replace: true });
  }

  return (
    <>
      <a className="skip" href="#main">
        Skip to main content
      </a>
      <header className="flex flex-wrap items-center justify-between gap-x-6 gap-y-2 bg-primary-dark px-4 py-3 text-white">
        <div className="text-[1.1rem] font-bold">{staff ? 'Vendor Portal - Staff workspace' : 'Vendor Portal'}</div>
        {user && (
          <div className="text-[0.9rem]">
            Signed in: {user.display_name}, {roleLabel(user.base_role)} &middot;{' '}
            <button type="button" className="linkbtn" onClick={() => void signOut()}>
              Sign out
            </button>
          </div>
        )}
      </header>
      {user && (
        <nav aria-label="Wireframe screens" className="flex flex-wrap gap-x-4 gap-y-1 border-b border-line bg-white px-4 py-2 text-[0.9rem]">
          {screens(caseId, pathname).map((s) => (
            <Link
              key={s.label}
              to={s.to}
              aria-current={s.active ? 'page' : undefined}
              className={cx(s.active && 'border-b-[3px] border-primary font-bold text-ink no-underline')}
            >
              {s.label}
            </Link>
          ))}
        </nav>
      )}
      <main id="main" className="mx-auto max-w-wrap p-4">
        {children}
      </main>
      <footer className="p-4 text-center text-[0.85rem] text-muted">Release 1 covers the Registration gate only.</footer>
    </>
  );
}
