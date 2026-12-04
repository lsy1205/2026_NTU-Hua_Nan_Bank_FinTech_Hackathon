import { useCallback, useEffect, useState } from 'react';
import type { FinancialPlan, PlanStatus } from '../../types';
import { useFinancialState } from '../../hooks/useFinancialState';
import { useServices } from '../../hooks/useServices';
import { useNow } from '../../hooks/useNow';
import { ApiError, describeError } from '../../services/errors';
import { Amount, Button, ErrorMessage, ModeBadge, SimulationBadge, Spinner, StatusBadge, formatDateTime, formatRemaining, formatTime, versionLabel } from '../shared';
import { nameLookup } from '../accounts/derive';
import { ActionList } from './ActionList';
import { BenefitSummary } from './BenefitSummary';
import { ConfirmationDialog } from './ConfirmationDialog';
import { PaymentComparison } from './PaymentComparison';
import { planTypeLabel } from './labels';
import { useConfirmPlan } from './useConfirmPlan';

export interface PlanCardProps {
  plan: FinancialPlan;
  /** Awaited after a confirmed execution; A1 passes the snapshot refresh. */
  onConfirmed: () => Promise<void>;
}

export type BlockReason = 'not_pending' | 'expired' | 'stale' | 'epoch' | 'no_snapshot' | null;

/** Pure rule: confirm is enabled only for a pending, unexpired plan matching the current version/epoch. */
export function confirmBlockReason(
  plan: FinancialPlan,
  now: number,
  snapshot: { state_version: number; demo_epoch: string } | null,
): BlockReason {
  if (plan.status !== 'pending_confirmation') return 'not_pending';
  if (now >= Date.parse(plan.expires_at)) return 'expired';
  if (!snapshot) return 'no_snapshot';
  if (snapshot.demo_epoch !== plan.demo_epoch) return 'epoch';
  if (snapshot.state_version !== plan.base_state_version) return 'stale';
  return null;
}

const blockText: Record<Exclude<BlockReason, null | 'not_pending'>, string> = {
  expired: '方案已過期，請重新詢問。',
  stale: '帳戶已有變動，方案失效，請重新詢問。',
  epoch: '示範資料已重設，方案失效。',
  no_snapshot: '讀取帳戶資料中…',
};

export function PlanCard({ plan, onConfirmed }: PlanCardProps) {
  const { api, clock } = useServices();
  const { dashboard, refresh } = useFinancialState();
  const now = useNow(clock);
  const [current, setCurrent] = useState(plan);
  const [dialogOpen, setDialogOpen] = useState(false);
  const [cancelling, setCancelling] = useState(false);
  const [cancelError, setCancelError] = useState<unknown>(null);

  useEffect(() => setCurrent(plan), [plan]);

  const state = dashboard?.state ?? null;
  const reason = confirmBlockReason(current, now, state);
  const displayStatus: PlanStatus = reason === 'expired' ? 'expired' : current.status;

  const onExecuted = useCallback(
    async (executed: FinancialPlan) => {
      setCurrent(executed);
      setDialogOpen(false);
      await onConfirmed();
    },
    [onConfirmed],
  );
  const { phase, confirm } = useConfirmPlan({ api, planId: current.plan_id, onExecuted, onPlanUpdate: setCurrent });
  const busy = phase.kind === 'submitting' || phase.kind === 'checking';

  // Close the dialog when the outcome needs attention so the message is visible on the card.
  useEffect(() => {
    if (phase.kind === 'error' || phase.kind === 'unknown') setDialogOpen(false);
  }, [phase.kind]);

  const doConfirm = () => {
    if (!state) return;
    void confirm({ approved: true, expected_state_version: state.state_version, demo_epoch: state.demo_epoch });
  };

  const doCancel = async () => {
    setCancelling(true);
    setCancelError(null);
    try {
      setCurrent(await api.cancelPlan(current.plan_id, { reason: '使用者取消' }));
    } catch (err) {
      setCancelError(err);
    } finally {
      setCancelling(false);
    }
  };

  const names = state ? nameLookup(state) : null;
  const msLeft = Date.parse(current.expires_at) - now;
  const phaseError = phase.kind === 'error' ? phase.error : null;

  return (
    <article className="rounded-lg border border-slate-300 bg-white p-3 shadow-sm" data-testid="plan-card" data-plan-id={current.plan_id}>
      <header className="flex flex-wrap items-center gap-2">
        <h3 className="font-semibold">{planTypeLabel[current.plan_type]}</h3>
        <StatusBadge status={displayStatus} />
        {dashboard && <ModeBadge mode={dashboard.mode} />}
        <SimulationBadge />
      </header>
      <p className="mt-1 text-xs text-slate-500">需求：{current.user_intent}</p>

      <div className="mt-2 space-y-2">
        <ActionList actions={current.actions} state={state} />
        {current.plan_type === 'payment_recommendation' && <PaymentComparison plan={current} state={state} />}
        <BenefitSummary estimate={current.expected_benefits} planType={current.plan_type} />

        <dl className="grid grid-cols-2 gap-x-3 text-xs text-slate-600">
          <dt>生活費保留</dt>
          <dd className="text-right"><Amount minor={current.constraints.minimum_living_minor} /></dd>
          <dt>受保護用途</dt>
          <dd className="text-right">
            {current.constraints.protected_virtual_accounts.map((id) => names?.virtual(id) ?? id).join('、') || '—'}
          </dd>
          <dt>手續費上限</dt>
          <dd className="text-right"><Amount minor={current.constraints.max_transfer_cost_minor} /></dd>
        </dl>

        {current.plan_type !== 'payment_recommendation' && current.reasoning.length > 0 && (
          <ul className="list-disc pl-4 text-xs text-slate-700">
            {current.reasoning.map((r) => (
              <li key={r}>{r}</li>
            ))}
          </ul>
        )}

        <div className="text-xs text-slate-500" data-testid="plan-expiry">
          {current.status === 'pending_confirmation' ? (
            <>剩餘 {formatRemaining(msLeft)}（{formatDateTime(current.expires_at)} 到期）</>
          ) : (
            <>建立於 {formatDateTime(current.created_at)}</>
          )}
          {clock.simulated && <> · 示範時間 {formatTime(now)}</>}
        </div>
      </div>

      {reason && reason !== 'not_pending' && current.status === 'pending_confirmation' && (
        <p className="mt-2 text-sm text-amber-800" role="status">
          {blockText[reason]}
        </p>
      )}

      {current.status === 'executed' && current.execution && (
        <div className="mt-2 rounded-md bg-emerald-50 p-2 text-xs text-emerald-900" data-testid="receipt">
          已執行（模擬）· {formatDateTime(current.execution.executed_at)} · {versionLabel(current.execution.state_version)}
          <div className="mt-0.5 text-[11px] text-emerald-800">
            確認編號 {current.execution.receipt_id} · 紀錄編號 {current.execution.transaction_ids.join('、')}
          </div>
        </div>
      )}
      {current.status === 'cancelled' && <p className="mt-2 text-sm text-slate-600">已取消，帳戶未變動。</p>}

      {phase.kind === 'checking' && (
        <div className="mt-2">
          <Spinner label="確認執行結果中…" />
        </div>
      )}
      {phase.kind === 'unknown' && (
        <div className="mt-2">
          <ErrorMessage
            error={`尚未確認是否完成（${describeError(phase.error)}）。可重試，不會重複扣款。`}
            action={<Button variant="secondary" onClick={doConfirm}>重試（不會重複扣款）</Button>}
          />
        </div>
      )}
      {phaseError != null && (
        <div className="mt-2">
          <ErrorMessage
            error={phaseError}
            action={
              phase.kind === 'error' && phase.canRetry ? (
                <Button variant="secondary" onClick={doConfirm}>重試</Button>
              ) : phaseError instanceof ApiError && phaseError.needsRefresh ? (
                <Button variant="secondary" onClick={() => void refresh()}>重新整理</Button>
              ) : undefined
            }
          />
        </div>
      )}
      {cancelError != null && (
        <div className="mt-2">
          <ErrorMessage error={cancelError} />
        </div>
      )}

      {current.status === 'pending_confirmation' && (
        <footer className="mt-3 flex justify-end gap-2">
          <Button variant="danger" onClick={() => void doCancel()} disabled={cancelling || busy}>
            {cancelling ? '取消中…' : '取消'}
          </Button>
          <Button onClick={() => setDialogOpen(true)} disabled={reason !== null || busy || cancelling}>
            檢視並確認
          </Button>
        </footer>
      )}

      {dialogOpen && current.status === 'pending_confirmation' && (
        <ConfirmationDialog
          plan={current}
          state={state}
          confirmable={reason === null}
          submitting={busy}
          onConfirm={doConfirm}
          onClose={() => setDialogOpen(false)}
        />
      )}
    </article>
  );
}
