import type { ErrorBody, ErrorResponse } from '../types';

/** Client-side codes for failures that never reached a server ErrorResponse. */
export const CLIENT_ERROR_CODES = {
  TIMEOUT: 'CLIENT_TIMEOUT',
  NETWORK: 'NETWORK_ERROR',
  BAD_RESPONSE: 'BAD_RESPONSE',
} as const;

/**
 * Single error type thrown by every api.* method (mock and live).
 * `status` is the HTTP status, or 0 when the request never got a response.
 */
export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly requestId: string;
  readonly retryable: boolean;

  constructor(status: number, body: ErrorBody) {
    super(body.message);
    this.name = 'ApiError';
    this.status = status;
    this.code = body.code;
    this.requestId = body.request_id;
    this.retryable = body.retryable;
  }

  /**
   * True when a confirm may or may not have been committed: the client must
   * reuse the same Idempotency-Key and/or GET the plan before anything else.
   */
  get outcomeUnknown(): boolean {
    // Plan contract: timeout / 5xx on commit is "unknown", not proof of failure.
    return this.status === 0 || this.status >= 500;
  }

  /** 409 conflicts mean the snapshot moved; UI must refresh / re-plan. */
  get needsRefresh(): boolean {
    return this.status === 409 || this.status === 410;
  }
}

export function isErrorResponse(value: unknown): value is ErrorResponse {
  if (!value || typeof value !== 'object') return false;
  const err = (value as { error?: unknown }).error;
  return (
    !!err &&
    typeof err === 'object' &&
    typeof (err as ErrorBody).code === 'string' &&
    typeof (err as ErrorBody).message === 'string'
  );
}

export function clientError(code: string, message: string, retryable = true): ApiError {
  return new ApiError(0, { code, message, request_id: 'client', retryable });
}

/** Human-facing message; always plain text (never rendered as HTML). */
export function describeError(err: unknown): string {
  if (err instanceof ApiError) return err.message;
  if (err instanceof Error) return err.message;
  if (typeof err === 'string') return err;
  return '發生未知錯誤';
}
