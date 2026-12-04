import type { ToolTraceEntry } from '../../types';

const toolLabel: Record<string, string> = {
  get_accounts: '帳戶',
  get_virtual_accounts: '用途',
  get_transactions: '交易紀錄',
  get_financial_benefits: '優惠',
  get_financial_goals: '目標',
  calculate_budget: '預算試算',
  optimize_deposits: '利息試算',
  recommend_payment: '信用卡比較',
  plan_transfer: '轉帳檢查',
  create_financial_plan: '建立方案',
};

/** Tool calls the agent made (names/status only; no model reasoning). */
export function ToolTrace({ trace }: { trace: ToolTraceEntry[] }) {
  if (trace.length === 0) return null;
  return (
    <ul className="flex flex-wrap gap-1" aria-label="查詢項目" data-testid="tool-trace">
      {trace.map((t, i) => (
        <li
          key={`${t.name}-${i}`}
          className={`rounded px-1.5 py-0.5 text-[11px] ${
            t.status === 'success' ? 'bg-white text-slate-700 ring-1 ring-slate-200' : 'bg-rose-100 text-rose-900'
          }`}
        >
          {t.status === 'success' ? '✓' : '✗'} {toolLabel[t.name] ?? t.name}
        </li>
      ))}
    </ul>
  );
}
