import { useCallback, useRef, useState } from 'react';
import type { ConfirmRequest, ExecutionReceipt, FinancialPlan } from '../../types';
import type { FinFlowApi } from '../../services/client';
import { ApiError } from '../../services/errors';
import { newIdempotencyKey } from '../../services/ids';

export type ConfirmPhase =
  | { kind: 'idle' }
  | { kind: 'submitting' }
  /** Commit outcome unknown (timeout / 5xx); querying GET /plans/{id}. */
  | { kind: 'checking' }
  /** Still unknown after querying; user may retry with the SAME key. */
  | { kind: 'unknown'; error: unknown }
  | { kind: 'done'; receipt: ExecutionReceipt }
  | { kind: 'error'; error: unknown; canRetry: boolean };

interface Options {
  api: FinFlowApi;
  planId: string;
  /** Called with the executed plan once the outcome is known to be success. */
  onExecuted: (plan: FinancialPlan) => Promise<void> | void;
  /** Called when a fresh read shows the plan moved to another status. */
  onPlanUpdate: (plan: FinancialPlan) => void;
}

/**
 * Explicit-confirm state machine for one plan.
 * - The Idempotency-Key is created on the first click and reused for every retry
 *   (network timeout, 5xx, 429) until the outcome is determined.
 * - Re-entrant clicks while a request is in flight are ignored.
 * - An unknown outcome is resolved by reading the plan, never by sending a new key.
 * Disabling buttons is UX only; the server's idempotency is the real guarantee.
 */
export function useConfirmPlan({ api, planId, onExecuted, onPlanUpdate }: Options) {
  const [phase, setPhase] = useState<ConfirmPhase>({ kind: 'idle' });
  const keyRef = useRef<string | null>(null);
  const bodyRef = useRef<ConfirmRequest | null>(null);
  const inflight = useRef(false);

  const settle = () => {
    keyRef.current = null;
    bodyRef.current = null;
  };

  const resolveUnknown = useCallback(
    async (key: string, cause: unknown) => {
      setPhase({ kind: 'checking' });
      try {
        const plan = await api.getPlan(planId);
        if (plan.status === 'executed' && plan.execution?.idempotency_key === key) {
          settle();
          setPhase({ kind: 'done', receipt: plan.execution });
          await onExecuted(plan);
          return;
        }
        if (plan.status === 'pending_confirmation') {
          // Not committed (yet). Keep the key: a retry must reuse it.
          setPhase({ kind: 'unknown', error: cause });
          return;
        }
        settle();
        onPlanUpdate(plan);
        setPhase({
          kind: 'error',
          error: new ApiError(409, {
            code: 'PLAN_NOT_CONFIRMABLE',
            message: plan.status === 'executed' ? '此方案已由其他確認執行' : '方案狀態已改變，請重新規劃',
            request_id: 'client',
            retryable: false,
          }),
          canRetry: false,
        });
      } catch (err) {
        setPhase({ kind: 'unknown', error: err });
      }
    },
    [api, planId, onExecuted, onPlanUpdate],
  );

  const confirm = useCallback(
    async (body: ConfirmRequest) => {
      if (inflight.current) return;
      inflight.current = true;
      if (!keyRef.current) {
        keyRef.current = newIdempotencyKey();
        bodyRef.current = body;
      }
      const key = keyRef.current;
      const sentBody = bodyRef.current ?? body;
      setPhase({ kind: 'submitting' });
      try {
        const res = await api.confirmPlan(planId, sentBody, key);
        settle();
        setPhase({ kind: 'done', receipt: res.receipt });
        await onExecuted(res.plan);
      } catch (err) {
        if (err instanceof ApiError && err.outcomeUnknown) {
          await resolveUnknown(key, err);
        } else if (err instanceof ApiError && err.retryable) {
          setPhase({ kind: 'error', error: err, canRetry: true }); // e.g. 429: keep key
        } else {
          settle();
          setPhase({ kind: 'error', error: err, canRetry: false });
        }
      } finally {
        inflight.current = false;
      }
    },
    [api, planId, onExecuted, resolveUnknown],
  );

  /** Exposed for tests/diagnostics only. */
  const pendingKey = () => keyRef.current;

  return { phase, confirm, pendingKey, reset: () => setPhase({ kind: 'idle' }) };
}
