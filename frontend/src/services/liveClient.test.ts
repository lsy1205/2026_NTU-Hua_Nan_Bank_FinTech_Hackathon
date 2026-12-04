import { describe, expect, it, vi } from 'vitest';
import { ApiError, CLIENT_ERROR_CODES } from './errors';
import { createLiveClient, joinUrl } from './liveClient';
import { readConfig } from './config';

const json = (status: number, body: unknown) =>
  new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });

describe('joinUrl', () => {
  it('appends OpenAPI paths exactly once', () => {
    expect(joinUrl('http://127.0.0.1:8000', '/dashboard')).toBe('http://127.0.0.1:8000/dashboard');
    expect(joinUrl('https://x.invalid/prod/api/v1/', '/plans/p1/confirm')).toBe('https://x.invalid/prod/api/v1/plans/p1/confirm');
  });
});

describe('live client', () => {
  it('sends Idempotency-Key, JSON body and bearer token; returns the schema object unwrapped', async () => {
    const fetchImpl = vi.fn(async () => json(200, { plan: {}, receipt: {}, dashboard: {} }));
    const client = createLiveClient({ baseUrl: 'http://127.0.0.1:8000', fetchImpl, getAccessToken: () => 'jwt-in-memory' });
    const body = { approved: true as const, expected_state_version: 0, demo_epoch: 'demo-001' };
    const res = await client.confirmPlan('plan-deposit-001', body, 'key-deposit-0001');
    expect(res).toEqual({ plan: {}, receipt: {}, dashboard: {} });
    const [url, init] = fetchImpl.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toBe('http://127.0.0.1:8000/plans/plan-deposit-001/confirm');
    expect(init.method).toBe('POST');
    const headers = init.headers as Record<string, string>;
    expect(headers['Idempotency-Key']).toBe('key-deposit-0001');
    expect(headers.Authorization).toBe('Bearer jwt-in-memory');
    expect(JSON.parse(init.body as string)).toEqual(body);
  });

  it('maps ErrorResponse to ApiError with code/message/retryable', async () => {
    const fetchImpl = vi.fn(async () =>
      json(409, { error: { code: 'STALE_STATE', message: '狀態已更新，請重新規劃', request_id: 'r-1', retryable: false } }),
    );
    const client = createLiveClient({ baseUrl: 'http://127.0.0.1:8000', fetchImpl });
    const err = await client.chat({ message: 'x', client_request_id: 'chat-1', expected_state_version: 0, demo_epoch: 'demo-001' }).catch((e) => e);
    expect(err).toBeInstanceOf(ApiError);
    expect(err.status).toBe(409);
    expect(err.code).toBe('STALE_STATE');
    expect(err.needsRefresh).toBe(true);
    expect(err.outcomeUnknown).toBe(false);
  });

  it('timeout → CLIENT_TIMEOUT marked outcome-unknown', async () => {
    const fetchImpl = vi.fn(
      (_url: string, init?: RequestInit) =>
        new Promise<Response>((_resolve, reject) => {
          init?.signal?.addEventListener('abort', () => reject(new DOMException('aborted', 'AbortError')));
        }),
    );
    const client = createLiveClient({ baseUrl: 'http://127.0.0.1:8000', fetchImpl: fetchImpl as unknown as typeof fetch, writeTimeoutMs: 10 });
    const err = await client.confirmPlan('plan-1', { approved: true, expected_state_version: 0, demo_epoch: 'demo-001' }, 'key-00000001').catch((e) => e);
    expect(err.code).toBe(CLIENT_ERROR_CODES.TIMEOUT);
    expect(err.outcomeUnknown).toBe(true);
  });

  it('503 EXECUTION_UNKNOWN is outcome-unknown', async () => {
    const fetchImpl = vi.fn(async () =>
      json(503, { error: { code: 'EXECUTION_UNKNOWN', message: 'unknown', request_id: 'r', retryable: true } }),
    );
    const client = createLiveClient({ baseUrl: 'http://127.0.0.1:8000', fetchImpl });
    const err = await client.confirmPlan('plan-1', { approved: true, expected_state_version: 0, demo_epoch: 'demo-001' }, 'key-00000001').catch((e) => e);
    expect(err.outcomeUnknown).toBe(true);
  });

  it('rejects malformed plan ids before any request', async () => {
    const fetchImpl = vi.fn();
    const client = createLiveClient({ baseUrl: 'http://127.0.0.1:8000', fetchImpl: fetchImpl as unknown as typeof fetch });
    await expect(client.getPlan('../dashboard')).rejects.toBeInstanceOf(ApiError);
    expect(fetchImpl).not.toHaveBeenCalled();
  });
});

describe('config', () => {
  it('defaults to mock; only explicit live switches', () => {
    expect(readConfig({}).apiMode).toBe('mock');
    expect(readConfig({ VITE_API_MODE: 'live', VITE_API_BASE_URL: 'http://127.0.0.1:8000' }).apiMode).toBe('live');
  });
});
