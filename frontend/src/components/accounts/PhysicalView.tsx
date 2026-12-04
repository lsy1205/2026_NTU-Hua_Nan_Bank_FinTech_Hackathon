import type { FinancialState } from '../../types';
import { Amount } from '../shared';
import { nameLookup, physicalRows } from './derive';

/** 依銀行看：錢放在哪家銀行，以及每個帳戶裡的錢各是什麼用途。 */
export function PhysicalView({ state }: { state: FinancialState }) {
  const rows = physicalRows(state);
  const names = nameLookup(state);
  return (
    <div className="space-y-3">
      <div className="grid gap-3 md:grid-cols-3">
        {rows.map((row) => (
          <article
            key={row.account.account_id}
            className="rounded-lg border border-slate-200 bg-white p-3"
            data-testid={`physical-${row.account.account_id}`}
          >
            <div className="flex items-baseline justify-between">
              <h3 className="font-medium text-slate-800">{row.bankName}</h3>
              <span className="text-xs text-slate-500">{row.account.name}</span>
            </div>
            <div className="mt-1 text-2xl font-semibold" data-testid={`balance-${row.account.account_id}`}>
              <Amount minor={row.account.balance_minor} />
            </div>
            <dl className="mt-2 grid grid-cols-2 gap-x-2 gap-y-0.5 text-xs text-slate-600">
              <dt>最低餘額</dt>
              <dd className="text-right"><Amount minor={row.account.minimum_balance_minor} /></dd>
              <dt>免費跨行轉帳</dt>
              <dd className="text-right">{row.account.free_transfers_remaining} 次</dd>
              <dt>跨行手續費</dt>
              <dd className="text-right"><Amount minor={row.account.transfer_fee_minor} /></dd>
              <dt>預留卡費</dt>
              <dd className="text-right"><Amount minor={row.reserved_minor} /></dd>
            </dl>
            <ul className="mt-2 space-y-0.5 border-t border-slate-100 pt-2 text-xs">
              {row.byPurpose.map((a) => (
                <li key={a.virtual_account_id} className="flex justify-between">
                  <span className="text-slate-600">{names.virtual(a.virtual_account_id)}</span>
                  <Amount minor={a.allocated_minor} />
                </li>
              ))}
            </ul>
            {!row.balanced && (
              <p role="alert" className="mt-2 text-xs text-rose-700">
                用途合計與餘額不符
              </p>
            )}
          </article>
        ))}
      </div>
      <div className="grid gap-3 md:grid-cols-2">
        {state.credit_cards.map((card) => (
          <article key={card.card_id} className="rounded-lg border border-slate-200 bg-white p-3 text-sm" data-testid={`card-${card.card_id}`}>
            <div className="flex items-baseline justify-between">
              <h3 className="font-medium text-slate-800">{card.name}</h3>
              <span className="text-xs text-slate-500">{names.bank(card.bank_id)}</span>
            </div>
            <dl className="mt-1 grid grid-cols-2 gap-x-2 text-xs text-slate-600">
              <dt>待繳卡費</dt>
              <dd className="text-right"><Amount minor={card.outstanding_minor} /></dd>
              <dt>信用額度</dt>
              <dd className="text-right"><Amount minor={card.credit_limit_minor} /></dd>
              <dt>已用回饋</dt>
              <dd className="text-right"><Amount minor={card.cashback_used_minor} /></dd>
            </dl>
          </article>
        ))}
      </div>
    </div>
  );
}
