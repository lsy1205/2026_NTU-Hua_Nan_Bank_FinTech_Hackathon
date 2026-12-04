/**
 * Shared presentational components (A1). A2 and others import from here;
 * Props are kept small and stable.
 */
import type { ComponentPropsWithRef, ReactNode } from 'react';
import type { AiMode, PlanStatus } from '../../types';
import { describeError } from '../../services/errors';
import { formatMinor } from './format';

export { formatMinor, formatBps, formatDateTime, formatTime, formatRemaining, versionLabel } from './format';

type ButtonVariant = 'primary' | 'secondary' | 'danger' | 'ghost';

const buttonStyles: Record<ButtonVariant, string> = {
  primary: 'bg-emerald-700 text-white hover:bg-emerald-800 disabled:bg-slate-300 disabled:text-slate-500',
  secondary: 'bg-white text-slate-800 border border-slate-300 hover:bg-slate-100 disabled:text-slate-400',
  danger: 'bg-white text-rose-700 border border-rose-300 hover:bg-rose-50 disabled:text-slate-400',
  ghost: 'text-slate-600 hover:bg-slate-100 disabled:text-slate-400',
};

export function Button({
  variant = 'primary',
  className = '',
  type = 'button',
  ...props
}: ComponentPropsWithRef<'button'> & { variant?: ButtonVariant }) {
  return (
    <button
      type={type}
      className={`inline-flex items-center justify-center gap-1 rounded-md px-3 py-2 text-sm font-medium transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-emerald-600 focus-visible:ring-offset-1 disabled:cursor-not-allowed ${buttonStyles[variant]} ${className}`}
      {...props}
    />
  );
}

export function Card({
  title,
  actions,
  children,
  className = '',
}: {
  title?: ReactNode;
  actions?: ReactNode;
  children: ReactNode;
  className?: string;
}) {
  return (
    <section className={`rounded-lg border border-slate-200 bg-white p-4 shadow-sm ${className}`}>
      {(title || actions) && (
        <header className="mb-3 flex items-center justify-between gap-2">
          {title && <h2 className="text-base font-semibold text-slate-800">{title}</h2>}
          {actions}
        </header>
      )}
      {children}
    </section>
  );
}

/** Renders integer minor units as NT$ (display only). */
export function Amount({
  minor,
  signed = false,
  className = '',
}: {
  minor: number;
  signed?: boolean;
  className?: string;
}) {
  return <span className={`tabular-nums ${className}`}>{formatMinor(minor, { signed })}</span>;
}

const statusLabels: Record<PlanStatus, string> = {
  draft: '草稿',
  pending_confirmation: '待確認',
  confirmed: '處理中',
  executed: '已執行（示範）',
  cancelled: '已取消',
  failed: '失敗',
  expired: '已失效',
};

const statusStyles: Record<PlanStatus, string> = {
  draft: 'bg-slate-100 text-slate-700',
  pending_confirmation: 'bg-amber-100 text-amber-900',
  confirmed: 'bg-sky-100 text-sky-900',
  executed: 'bg-emerald-100 text-emerald-900',
  cancelled: 'bg-slate-200 text-slate-700',
  failed: 'bg-rose-100 text-rose-900',
  expired: 'bg-slate-200 text-slate-700',
};

export function StatusBadge({ status }: { status: PlanStatus }) {
  return (
    <span className={`rounded-full px-2 py-0.5 text-xs font-medium ${statusStyles[status]}`} data-status={status}>
      {statusLabels[status]}
    </span>
  );
}

/** AI mode badge — fallback_demo must never be presented as live inference. */
export function ModeBadge({ mode }: { mode: AiMode }) {
  return mode === 'bedrock' ? (
    <span className="rounded-full bg-indigo-100 px-2 py-0.5 text-xs font-medium text-indigo-900" data-mode={mode}>
      AI 即時分析
    </span>
  ) : (
    <span className="rounded-full bg-orange-100 px-2 py-0.5 text-xs font-medium text-orange-900" data-mode={mode}>
      示範腳本（非即時 AI）
    </span>
  );
}

export function SimulationBadge() {
  return (
    <span className="rounded-full bg-rose-100 px-2 py-0.5 text-xs font-semibold text-rose-900">
      模擬交易 · 虛擬銀行
    </span>
  );
}

export function ErrorMessage({ error, action }: { error: unknown; action?: ReactNode }) {
  return (
    <div role="alert" className="flex flex-wrap items-center gap-2 rounded-md border border-rose-200 bg-rose-50 p-3 text-sm text-rose-900">
      <span>{describeError(error)}</span>
      {action}
    </div>
  );
}

export function Spinner({ label = '處理中…' }: { label?: string }) {
  return (
    <span role="status" className="inline-flex items-center gap-2 text-sm text-slate-600">
      <span className="h-3 w-3 animate-spin rounded-full border-2 border-slate-300 border-t-emerald-700" aria-hidden />
      {label}
    </span>
  );
}
