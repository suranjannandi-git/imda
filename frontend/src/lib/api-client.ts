/**
 * The one API client. Base is built here only; call paths are relative to it ('/cases', '/auth/login').
 * The bearer token comes from the auth context through registerAuthBridge().
 */
export const API_BASE: string = import.meta.env.VITE_API_URL ?? '/api/v1';

export class ApiError extends Error {
  readonly status: number;
  readonly detail: string;

  constructor(status: number, detail: string) {
    super(detail);
    this.name = 'ApiError';
    this.status = status;
    this.detail = detail;
  }
}

interface AuthBridge {
  getToken: () => string | null;
  onUnauthorized: () => void;
}

let bridge: AuthBridge = { getToken: () => null, onUnauthorized: () => undefined };

export function registerAuthBridge(next: AuthBridge): void {
  bridge = next;
}

export interface RequestOptions {
  idempotencyKey?: string;
  query?: Record<string, string | number | undefined>;
  /** Login must not trigger the session-expired logout on its own 401. */
  skipUnauthorizedHandler?: boolean;
  /** Bearer token to send instead of the current session's (used to revoke a session already cleared locally). */
  token?: string;
  /** Called with the HTTP status of a successful response (e.g. 201 created vs 200 existing). */
  onStatus?: (status: number) => void;
}

function buildUrl(path: string, query?: RequestOptions['query']): string {
  const url = `${API_BASE}${path}`;
  if (!query) return url;
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(query)) {
    if (value !== undefined) params.set(key, String(value));
  }
  const qs = params.toString();
  return qs ? `${url}?${qs}` : url;
}

function detailFrom(body: unknown, fallback: string): string {
  if (typeof body === 'object' && body !== null && 'detail' in body) {
    const detail = (body as { detail: unknown }).detail;
    if (typeof detail === 'string') return detail;
    if (Array.isArray(detail)) {
      return detail
        .map((d) => (typeof d === 'object' && d !== null && 'msg' in d ? String((d as { msg: unknown }).msg) : ''))
        .filter(Boolean)
        .join('; ') || fallback;
    }
  }
  return fallback;
}

async function request<T>(method: 'GET' | 'POST', path: string, body: unknown, options: RequestOptions = {}): Promise<T> {
  const headers: Record<string, string> = { Accept: 'application/json' };
  const token = options.token ?? bridge.getToken();
  if (token) headers.Authorization = `Bearer ${token}`;
  if (body !== undefined) headers['Content-Type'] = 'application/json';
  if (options.idempotencyKey) headers['Idempotency-Key'] = options.idempotencyKey;

  let response: Response;
  try {
    response = await fetch(buildUrl(path, options.query), {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new ApiError(0, 'The service could not be reached. Try again.');
  }

  if (response.ok) options.onStatus?.(response.status);
  if (response.status === 204) return undefined as T;

  let parsed: unknown = null;
  const text = await response.text();
  if (text) {
    try {
      parsed = JSON.parse(text);
    } catch {
      parsed = null;
    }
  }

  if (!response.ok) {
    if (response.status === 401 && !options.skipUnauthorizedHandler) bridge.onUnauthorized();
    throw new ApiError(response.status, detailFrom(parsed, `Request failed (${response.status}).`));
  }
  return parsed as T;
}

export const apiClient = {
  get: <T>(path: string, options?: RequestOptions): Promise<T> => request<T>('GET', path, undefined, options),
  post: <T>(path: string, body?: unknown, options?: RequestOptions): Promise<T> => request<T>('POST', path, body ?? {}, options),
};
