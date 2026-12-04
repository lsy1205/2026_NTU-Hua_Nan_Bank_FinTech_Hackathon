import type { FinancialState, TransactionKind } from '../../types';
import { Amount, formatDateTime } from '../shared';
import { nameLookup } from '../accounts/derive';

export const transactionKindLabel: Record<TransactionKind, string> = {
  bank_transfer: '跨行轉帳',
  card_purchase: '刷卡消費',
  card_payment: '繳卡費',
  virtual_reallocation: '用途調整',
  transfer_fee: '手續費',
};

export function HistoryTable({ state }: { state: FinancialState }) {
  const names = nameLookup(state);
  const rows = [...state.transactions].sort((a, b) =>
    a.created_at === b.created_at ? b.transaction_id.localeCompare(a.transaction_id) : b.created_at.localeCompare(a.created_at),
  );
  if (rows.length === 0) {
    return <p className="text-sm text-slate-500" data-testid="history-empty">尚無交易紀錄。</p>;
  }
  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[640px] text-sm" data-testid="history">
        <thead>
          <tr className="border-b border-slate-200 text-left text-xs text-slate-500">
            <th className="py-1.5 pr-2 font-medium">時間</th>
            <th className="px-2 py-1.5 font-medium">類型</th>
            <th className="px-2 py-1.5 text-right font-medium">金額</th>
            <th className="px-2 py-1.5 font-medium">從 → 到</th>
            <th className="px-2 py-1.5 font-medium">用途／卡片</th>
            <th className="px-2 py-1.5 text-right font-medium">花費</th>
            <th className="py-1.5 pl-2 text-right font-medium">預計回饋</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((t) => (
            <tr key={t.transaction_id} className="border-b border-slate-100">
              <td className="py-1.5 pr-2 text-slate-600">{formatDateTime(t.created_at)}</td>
              <td className="px-2 py-1.5">
                {transactionKindLabel[t.kind]} <span className="text-[10px] text-rose-700">示範</span>
              </td>
              <td className="px-2 py-1.5 text-right"><Amount minor={t.amount_minor} /></td>
              <td className="px-2 py-1.5 text-slate-600">
                {names.account(t.source_account_id)} → {names.account(t.destination_account_id)}
              </td>
              <td className="px-2 py-1.5 text-slate-600">
                {t.virtual_account_id ? names.virtual(t.virtual_account_id) : ''}
                {t.card_id ? ` ${names.card(t.card_id)}` : ''}
                {!t.virtual_account_id && !t.card_id ? '—' : ''}
              </td>
              <td className="px-2 py-1.5 text-right"><Amount minor={t.expense_minor} /></td>
              <td className="py-1.5 pl-2 text-right"><Amount minor={t.estimated_cashback_minor} /></td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
