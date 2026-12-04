import type { FinancialState } from '../../types';
import { Amount } from '../shared';
import { nameLookup, virtualRows } from './derive';

const purposeLabel = { living: '生活', savings: '儲蓄', discretionary: '自由支出' } as const;

/** 依用途看：這些錢要拿來做什麼，不管放在哪家銀行。 */
export function VirtualView({ state }: { state: FinancialState }) {
  const rows = virtualRows(state);
  const names = nameLookup(state);
  return (
    <div className="grid gap-3 md:grid-cols-3">
      {rows.map((row) => (
        <article
          key={row.account.virtual_account_id}
          className="rounded-lg border border-slate-200 bg-white p-3"
          data-testid={`virtual-${row.account.virtual_account_id}`}
        >
          <div className="flex items-baseline justify-between">
            <h3 className="font-medium text-slate-800">{row.account.name}</h3>
            <span className="text-xs text-slate-500">
              {purposeLabel[row.account.purpose]}
              {row.account.protected && ' · 受保護'}
            </span>
          </div>
          <div className="mt-1 text-2xl font-semibold" data-testid={`allocated-${row.account.virtual_account_id}`}>
            <Amount minor={row.allocated_minor} />
          </div>
          <dl className="mt-2 grid grid-cols-2 gap-x-2 gap-y-0.5 text-xs text-slate-600">
            <dt>預留卡費</dt>
            <dd className="text-right"><Amount minor={row.reserved_minor} /></dd>
            <dt>可用</dt>
            <dd className="text-right" data-testid={`spendable-${row.account.virtual_account_id}`}>
              <Amount minor={row.spendable_minor} />
            </dd>
            <dt>預算</dt>
            <dd className="text-right"><Amount minor={row.account.budget_minor} /></dd>
            <dt>已支出</dt>
            <dd className="text-right"><Amount minor={row.account.spent_minor} /></dd>
            <dt>剩餘預算</dt>
            <dd className="text-right" data-testid={`budget-remaining-${row.account.virtual_account_id}`}>
              <Amount minor={row.budget_remaining_minor} />
            </dd>
          </dl>
          <ul className="mt-2 space-y-0.5 border-t border-slate-100 pt-2 text-xs">
            {row.byAccount.map((a) => (
              <li key={a.account_id} className="flex justify-between">
                <span className="text-slate-600">{names.account(a.account_id)}</span>
                <Amount minor={a.allocated_minor} />
              </li>
            ))}
          </ul>
        </article>
      ))}
    </div>
  );
}
