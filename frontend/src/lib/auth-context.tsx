import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react';
import { apiClient, registerAuthBridge } from './api-client';
import type { TokenResponse, UserAccount } from '../types/auth';

const STORAGE_KEY = 'vendor-portal.session';

interface StoredSession {
  token: string;
  user: UserAccount;
}

interface AuthContextValue {
  user: UserAccount | null;
  token: string | null;
  login: (loginName: string, password: string) => Promise<UserAccount>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

function readStored(): StoredSession | null {
  try {
    const raw = sessionStorage.getItem(STORAGE_KEY);
    return raw ? (JSON.parse(raw) as StoredSession) : null;
  } catch {
    return null;
  }
}

// Token lives in memory (module + React state) and is mirrored to sessionStorage so a reload keeps the session.
let memoryToken: string | null = null;

export function AuthProvider({ children }: { children: ReactNode }) {
  const [session, setSession] = useState<StoredSession | null>(() => {
    const stored = readStored();
    memoryToken = stored?.token ?? null;
    return stored;
  });

  const clear = useCallback(() => {
    memoryToken = null;
    sessionStorage.removeItem(STORAGE_KEY);
    setSession(null);
  }, []);

  useEffect(() => {
    registerAuthBridge({ getToken: () => memoryToken, onUnauthorized: clear });
  }, [clear]);

  // Register synchronously on first render too, so children's first requests carry the token.
  registerAuthBridge({ getToken: () => memoryToken, onUnauthorized: clear });

  const login = useCallback(async (loginName: string, password: string): Promise<UserAccount> => {
    const result = await apiClient.post<TokenResponse>(
      '/auth/login',
      { login_name: loginName, password },
      { skipUnauthorizedHandler: true },
    );
    const next: StoredSession = { token: result.access_token, user: result.user };
    memoryToken = next.token;
    sessionStorage.setItem(STORAGE_KEY, JSON.stringify(next));
    setSession(next);
    return next.user;
  }, []);

  const logout = useCallback(async (): Promise<void> => {
    // Drop the session locally first, so nothing re-requests with a token that is being revoked.
    const token = memoryToken;
    clear();
    if (!token) return;
    try {
      await apiClient.post<void>('/auth/logout', undefined, { skipUnauthorizedHandler: true, token });
    } catch {
      // The session is already dropped locally even when the server cannot be reached or already revoked it.
    }
  }, [clear]);

  const value = useMemo<AuthContextValue>(
    () => ({ user: session?.user ?? null, token: session?.token ?? null, login, logout }),
    [session, login, logout],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider');
  return ctx;
}
