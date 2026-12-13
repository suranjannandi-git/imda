import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { API_BASE, ApiError, apiClient, registerAuthBridge } from '../lib/api-client';
import { jsonResponse } from '../test/render';

describe('api-client', () => {
  const fetchMock = vi.fn();
  const onUnauthorized = vi.fn();

  beforeEach(() => {
    fetchMock.mockReset();
    onUnauthorized.mockReset();
    vi.stubGlobal('fetch', fetchMock);
    registerAuthBridge({ getToken: () => 'tok-abc', onUnauthorized });
  });
  afterEach(() => {
    vi.unstubAllGlobals();
    registerAuthBridge({ getToken: () => null, onUnauthorized: () => undefined });
  });

  it('uses /api/v1 as the base and relative call paths', async () => {
    expect(API_BASE).toBe('/api/v1');
    fetchMock.mockResolvedValue(jsonResponse({ items: [], total: 0, limit: 50, offset: 0 }));
    await apiClient.get('/cases', { query: { limit: 50 } });
    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(url).toBe('/api/v1/cases?limit=50');
    expect((init.headers as Record<string, string>).Authorization).toBe('Bearer tok-abc');
  });

  it('sends the Idempotency-Key header and a JSON body on post', async () => {
    fetchMock.mockResolvedValue(jsonResponse({ ok: true }, 201));
    await apiClient.post('/cases', { a: 1 }, { idempotencyKey: 'key-1' });
    const [, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    const headers = init.headers as Record<string, string>;
    expect(headers['Idempotency-Key']).toBe('key-1');
    expect(headers['Content-Type']).toBe('application/json');
    expect(init.method).toBe('POST');
    expect(init.body).toBe('{"a":1}');
  });

  it('throws ApiError carrying status and detail', async () => {
    fetchMock.mockResolvedValue(jsonResponse({ detail: 'Not found' }, 404));
    const err = await apiClient.get('/cases/x').catch((e: unknown) => e);
    expect(err).toBeInstanceOf(ApiError);
    expect((err as ApiError).status).toBe(404);
    expect((err as ApiError).detail).toBe('Not found');
    expect(onUnauthorized).not.toHaveBeenCalled();
  });

  it('triggers logout handling on 401', async () => {
    fetchMock.mockResolvedValue(jsonResponse({ detail: 'Session expired' }, 401));
    await expect(apiClient.get('/cases')).rejects.toMatchObject({ status: 401 });
    expect(onUnauthorized).toHaveBeenCalledTimes(1);
  });

  it('does not trigger logout when the caller opts out (login)', async () => {
    fetchMock.mockResolvedValue(jsonResponse({ detail: 'Invalid login' }, 401));
    await expect(apiClient.post('/auth/login', {}, { skipUnauthorizedHandler: true })).rejects.toBeInstanceOf(ApiError);
    expect(onUnauthorized).not.toHaveBeenCalled();
  });

  it('maps a network failure to ApiError status 0', async () => {
    fetchMock.mockRejectedValue(new TypeError('network'));
    await expect(apiClient.get('/cases')).rejects.toMatchObject({ status: 0 });
  });
});
