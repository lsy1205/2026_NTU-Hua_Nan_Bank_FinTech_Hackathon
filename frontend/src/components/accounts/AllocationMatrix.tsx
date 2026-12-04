import type { FinancialState } from '../../types';
import { Amount } from '../shared';
import { cell, physicalRows, virtualRows } from './derive';

/**
 * Account × purpose matrix (FR-VA-001). Rows = purposes, columns = physical
 * accounts. Each column must sum to that account's balance; each cash unit is
 * allocated exactly once. Missing pairs read as 0.
 */
export function AllocationMatrix({ state }: { state: FinancialState }) {
  const vRows = virtualRows(state);
  const pRows = physicalRows(state);
  const total = state.accounts.reduce((s, a) => s + a.balance_minor, 0);
  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[560px] text-sm" data-testid="allocation-matrix">
        <caption className="sr-only">每個用途的錢分別放在哪家銀行</caption>
        <thead>
          <tr className="border-b border-slate-200 text-left text-xs text-slate-500">
            <th scope="col" className="py-1.5 pr-2 font-medium">用途 ＼ 銀行</th>
            {pRows.map((p) => (
              <th key={p.account.account_id} scope="col" className="px-2 py-1.5 text-right font-medium">
                {p.account.name}
              </th>
            ))}
            <th scope="col" className="py-1.5 pl-2 text-right font-medium">合計</th>
          </tr>
        </thead>
        <tbody>
          {vRows.map((v) => (
            <tr key={v.account.virtual_account_id} className="border-b border-slate-100">
              <th scope="row" className="py-1.5 pr-2 text-left font-medium text-slate-700">
                {v.account.name}
              </th>
              {pRows.map((p) => {
                const c = cell(state, p.account.account_id, v.account.virtual_account_id);
                const allocated = c?.allocated_minor ?? 0;
                const reserved = c?.reserved_minor ?? 0;
                return (
                  <td key={p.account.account_id} className={`px-2 py-1.5 text-right ${allocated ? '' : 'text-slate-300'}`}>
                    <Amount minor={allocated} />
                    {reserved > 0 && (
                      <div className="text-[11px] text-amber-700">
                        預留卡費 <Amount minor={reserved} />
                      </div>
                    )}
                  </td>
                );
              })}
              <td className="py-1.5 pl-2 text-right font-semibold">
                <Amount minor={v.allocated_minor} />
              </td>
            </tr>
          ))}
        </tbody>
        <tfoot>
          <tr className="text-xs text-slate-600">
            <th scope="row" className="py-1.5 pr-2 text-left font-medium">銀行餘額</th>
            {pRows.map((p) => (
              <td key={p.account.account_id} className={`px-2 py-1.5 text-right ${p.balanced ? '' : 'text-rose-700'}`}>
                <Amount minor={p.account.balance_minor} />
                {p.balanced ? ' ✓' : ' ✗'}
              </td>
            ))}
            <td className="py-1.5 pl-2 text-right font-semibold">
              <Amount minor={total} />
            </td>
          </tr>
        </tfoot>
      </table>
    </div>
  );
}
