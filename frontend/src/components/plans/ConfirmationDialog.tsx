import { useEffect, useId, useRef, useState } from 'react';
import type { FinancialPlan, FinancialState } from '../../types';
import { Amount, Button, SimulationBadge } from '../shared';
import { ActionList } from './ActionList';

export interface ConfirmationDialogProps {
  plan: FinancialPlan;
  state: FinancialState | null;
  /** False when the plan is expired/stale/not pending — the confirm button stays disabled. */
  confirmable: boolean;
  submitting: boolean;
  onConfirm: () => void;
  onClose: () => void;
}

/**
 * Explicit approval step. The user must acknowledge each required confirmation
 * before the confirm button is enabled. Keyboard: Tab through items, Space to
 * check, Enter on the button to confirm, Escape to close.
 */
export function ConfirmationDialog({ plan, state, confirmable, submitting, onConfirm, onClose }: ConfirmationDialogProps) {
  const [acks, setAcks] = useState<boolean[]>(() => plan.required_confirmations.map(() => false));
  const titleId = useId();
  const firstRef = useRef<HTMLInputElement | HTMLButtonElement | null>(null);

  useEffect(() => {
    firstRef.current?.focus();
  }, []);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape' && !submitting) onClose();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [onClose, submitting]);

  const allAcked = acks.every(Boolean);
  const total = plan.actions.reduce((s, a) => s + a.amount_minor, 0);

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4">
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        className="max-h-[90vh] w-full max-w-lg overflow-y-auto rounded-lg bg-white p-4 shadow-xl"
      >
        <div className="flex items-center justify-between gap-2">
          <h2 id={titleId} className="text-lg font-semibold">確認執行</h2>
          <SimulationBadge />
        </div>
        <p className="mt-1 text-sm text-slate-600">
          以下動作將以虛擬銀行模擬執行，不涉及真實資金。總金額 <Amount minor={total} />。
        </p>
        <div className="mt-3">
          <ActionList actions={plan.actions} state={state} />
        </div>
        {plan.required_confirmations.length > 0 && (
          <fieldset className="mt-3 space-y-1">
            <legend className="text-sm font-medium">請勾選確認：</legend>
            {plan.required_confirmations.map((text, i) => (
              <label key={text} className="flex items-start gap-2 text-sm">
                <input
                  ref={i === 0 ? (el) => { firstRef.current = el; } : undefined}
                  type="checkbox"
                  className="mt-0.5"
                  checked={acks[i]}
                  disabled={submitting}
                  onChange={(e) => setAcks((prev) => prev.map((v, j) => (j === i ? e.target.checked : v)))}
                />
                <span>{text}</span>
              </label>
            ))}
          </fieldset>
        )}
        {!confirmable && (
          <p role="alert" className="mt-2 text-sm text-rose-700">
            方案已失效或帳戶已變動，請重新詢問。
          </p>
        )}
        <div className="mt-4 flex justify-end gap-2">
          <Button
            variant="secondary"
            onClick={onClose}
            disabled={submitting}
            ref={plan.required_confirmations.length === 0 ? (el: HTMLButtonElement | null) => { firstRef.current = el; } : undefined}
          >
            返回
          </Button>
          <Button onClick={onConfirm} disabled={!confirmable || !allAcked || submitting}>
            {submitting ? '執行中…' : '確認執行'}
          </Button>
        </div>
      </div>
    </div>
  );
}
