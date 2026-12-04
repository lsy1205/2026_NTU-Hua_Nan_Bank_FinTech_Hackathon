/**
 * Client-generated identifiers. These are request/replay identifiers only —
 * never financial values. Idempotency-Key must match ^[a-zA-Z0-9_-]{8,96}$.
 */
function randomToken(): string {
  const c = globalThis.crypto;
  if (c && typeof c.randomUUID === 'function') return c.randomUUID().replace(/-/g, '');
  if (c && typeof c.getRandomValues === 'function') {
    const bytes = c.getRandomValues(new Uint8Array(16));
    return Array.from(bytes, (b) => b.toString(16).padStart(2, '0')).join('');
  }
  throw new Error('crypto API unavailable; cannot create a safe idempotency key');
}

export const IDEMPOTENCY_KEY_PATTERN = /^[a-zA-Z0-9_-]{8,96}$/;

export function newIdempotencyKey(): string {
  return `confirm-${randomToken()}`;
}

export function newClientRequestId(): string {
  return `chat-${randomToken()}`;
}
