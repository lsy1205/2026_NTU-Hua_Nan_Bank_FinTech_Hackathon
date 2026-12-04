import type { FinFlowApi } from './client';
import { ApiError, CLIENT_ERROR_CODES, clientError, isErrorResponse } from './errors';

export interface LiveClientOptions {
  baseUrl: string;
  fetchImpl?: typeof fetch;
  /** Read timeout; NFR-PERF-001 local read target is <1s, so 10s is generous. */
  readTimeoutMs?: number;
  /** Chat timeout; NFR-PERF-001 fixes 25s. */
  chatTimeoutMs?: number;
  /** Write (confirm/cancel) timeout. */
  writeTimeoutMs?: number;
  /** Returns a JWT held in memory only (never persisted). Optional for local loopback demo. */
  getAccessToken?: () => string | null;
}

/** Join base URL and an OpenAPI path exactly once (base may already carry a stage/prefix). */
export function joinUrl(baseUrl: string, path: string): string {
  return `${baseUrl.replace(/\/+$/, '')}/${path.replace(/^\/+/, '')}`;
}

const PATH_ID = /^[a-zA-Z0-9][a-zA-Z0-9_#.-]{0,95}$/;

function planPath(planId: string, suffix = ''): string {
  if (!PATH_ID.test(planId)) throw clientError('VALIDATION_ERROR', '方案編號格式不正確', false);
  return `/plans/${encodeURIComponent(planId)}${suffix}`;
}

export function createLiveClient(options: LiveClientOptions): FinFlowApi {
  const fetchImpl = options.fetchImpl ?? globalThis.fetch.bind(globalThis);
  const readTimeout = options.readTimeoutMs ?? 10_000;
  const chatTimeout = options.chatTimeoutMs ?? 25_000;
  const writeTimeout = options.writeTimeoutMs ?? 25_000;

  async function request<T>(
    method: 'GET' | 'POST',
    path: string,
    timeoutMs: number,
    body?: unknown,
    extraHeaders: Record<string, string> = {},
  ): Promise<T> {
    const headers: Record<string, string> = { Accept: 'application/json', ...extraHeaders };
    if (body !== undefined) headers['Content-Type'] = 'application/json';
    const token = options.getAccessToken?.();
    if (token) headers.Authorization = `Bearer ${token}`;

    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), timeoutMs);
    let response: Response;
    try {
      response = await fetchImpl(joinUrl(options.baseUrl, path), {
        method,
        headers,
        body: body === undefined ? undefined : JSON.stringify(body),
        signal: controller.signal,
      });
    } catch (err) {
      if (controller.signal.aborted) {
        throw clientError(CLIENT_ERROR_CODES.TIMEOUT, '伺服器回應逾時，結果尚未確定');
      }
      throw clientError(CLIENT_ERROR_CODES.NETWORK, '無法連線到 FinFlow API');
    } finally {
      clearTimeout(timer);
    }

    let parsed: unknown;
    try {
      parsed = await response.json();
    } catch {
      throw new ApiError(response.status || 0, {
        code: CLIENT_ERROR_CODES.BAD_RESPONSE,
        message: '伺服器回應格式不正確',
        request_id: 'client',
        retryable: response.status >= 500,
      });
    }

    if (!response.ok) {
      if (isErrorResponse(parsed)) throw new ApiError(response.status, parsed.error);
      throw new ApiError(response.status, {
        code: CLIENT_ERROR_CODES.BAD_RESPONSE,
        message: `伺服器錯誤（HTTP ${response.status}）`,
        request_id: 'client',
        retryable: response.status >= 500 || response.status === 429,
      });
    }
    return parsed as T;
  }

  return {
    getDashboard: () => request('GET', '/dashboard', readTimeout),
    getAccounts: () => request('GET', '/accounts', readTimeout),
    getVirtualAccounts: () => request('GET', '/virtual-accounts', readTimeout),
    getTransactions: () => request('GET', '/transactions', readTimeout),
    getBenefits: () => request('GET', '/benefits', readTimeout),
    chat: (req) => request('POST', '/agent/chat', chatTimeout, req),
    getPlan: async (planId) => request('GET', planPath(planId), readTimeout),
    confirmPlan: async (planId, req, idempotencyKey) =>
      request('POST', planPath(planId, '/confirm'), writeTimeout, req, {
        'Idempotency-Key': idempotencyKey,
      }),
    cancelPlan: async (planId, req) => request('POST', planPath(planId, '/cancel'), writeTimeout, req),
  };
}
