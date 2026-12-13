import { Navigate, useLocation } from 'react-router-dom';
import { useAuth } from '../../lib/auth-context';

/** Sends anonymous visitors to /login and remembers where they were going. */
export function RequireAuth({ children }: { children: React.ReactNode }) {
  const { user } = useAuth();
  const location = useLocation();
  if (!user) return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  return <>{children}</>;
}
