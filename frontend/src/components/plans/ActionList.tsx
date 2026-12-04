import type { FinancialState, PlanAction } from '../../types';
import { Amount } from '../shared';
import { nameLookup } from '../accounts/derive';

type Names = ReturnType<typeof nameLookup>;

function ActionItem({ action, names }: { action: PlanAction; names: Names }) {
  switch (action.type) {
    case 'bank_transfer':
      return (
        <div>
          <div className="font-medium">
            從 {names.account(action.source_account_id)} 轉 <Amount minor={action.amount_minor} /> 到{' '}
            {names.account(action.destination_account_id)}
          </div>
          <div className="text-xs text-slate-600">
            手續費 <Amount minor={action.fee_minor} />
            {action.uses_free_transfer && '（使用 1 次免費跨行轉帳）'}
            {action.fee_minor > 0 && action.fee_virtual_account_id && `，由「${names.virtual(action.fee_virtual_account_id)}」支付`}
          </div>
          <ul className="mt-0.5 text-xs text-slate-600">
            {action.purpose_moves.map((m) => (
              <li key={m.virtual_account_id}>
                · {names.virtual(m.virtual_account_id)} <Amount minor={m.amount_minor} />
              </li>
            ))}
          </ul>
        </div>
      );
    case 'card_purchase':
      return (
        <div>
          <div className="font-medium">
            以 {names.card(action.card_id)} 在 {action.merchant} 消費 <Amount minor={action.amount_minor} />
          </div>
          <div className="text-xs text-slate-600">
            由「{names.virtual(action.virtual_account_id)}」（{names.account(action.source_account_id)}）預留卡費 ·{' '}
            {action.channel === 'online' ? '網購' : '實體店'}
          </div>
          <div className="text-xs text-slate-600">
            預計回饋 <Amount minor={action.estimated_cashback_minor} />（尚未入帳）
          </div>
        </div>
      );
    case 'card_payment':
      return (
        <div className="font-medium">
          繳 {names.card(action.card_id)} 卡費 <Amount minor={action.amount_minor} />，由「
          {names.virtual(action.virtual_account_id)}」（{names.account(action.source_account_id)}）支付
        </div>
      );
    case 'virtual_reallocation':
      return (
        <div className="font-medium">
          用途調整：{names.virtual(action.virtual_account_id)} → {names.virtual(action.destination_virtual_account_id)}{' '}
          <Amount minor={action.amount_minor} />（{names.account(action.source_account_id)}）
        </div>
      );
  }
}

export function ActionList({ actions, state }: { actions: PlanAction[]; state: FinancialState | null }) {
  const names = state
    ? nameLookup(state)
    : { account: (id?: string | null) => id ?? '—', virtual: (id?: string | null) => id ?? '—', card: (id?: string | null) => id ?? '—', bank: (id?: string | null) => id ?? '—' };
  return (
    <ol className="space-y-2 text-sm" data-testid="plan-actions">
      {actions.map((a, i) => (
        <li key={a.action_id} className="flex gap-2 rounded-md bg-slate-50 p-2">
          <span className="text-xs text-slate-400">{i + 1}.</span>
          <ActionItem action={a} names={names} />
        </li>
      ))}
    </ol>
  );
}
