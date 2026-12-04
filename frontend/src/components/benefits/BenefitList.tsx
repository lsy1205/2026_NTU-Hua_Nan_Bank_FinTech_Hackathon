import type { FinancialBenefit, FinancialState } from '../../types';
import { Amount, formatBps, formatDateTime } from '../shared';
import { nameLookup } from '../accounts/derive';

const categoryLabel: Record<string, string> = { electronics: '3C 電子' };

export interface BenefitListProps {
  benefits: FinancialBenefit[];
  state?: FinancialState | null;
}

/** Fictional benefit terms with period, conditions, caps, eligibility and source (FR-BEN-001). */
export function BenefitList({ benefits, state }: BenefitListProps) {
  const names = state ? nameLookup(state) : null;
  const deposit = benefits.filter((b) => b.kind === 'deposit_rate');
  const cashback = benefits.filter((b) => b.kind === 'cashback');
  const other = benefits.filter((b) => b.kind !== 'deposit_rate' && b.kind !== 'cashback');

  if (benefits.length === 0) return <p className="text-sm text-slate-500">目前沒有優惠資料。</p>;

  const meta = (b: FinancialBenefit) => (
    <div className="text-[11px] text-slate-500">
      {formatDateTime(b.valid_from)} ～ {formatDateTime(b.valid_until)} · {b.eligible ? '符合資格' : '不符資格'} ·{' '}
      {b.registration_required ? (b.registered ? '已登錄' : '需登錄（未登錄）') : '免登錄'} ·{' '}
      <span className="rounded bg-rose-50 px-1 text-rose-800">{b.source_type === 'mock' ? '虛構優惠' : `來源：${b.source_type}`}</span>
      {b.conditions.length > 0 && <> · {b.conditions.join('；')}</>}
    </div>
  );

  return (
    <div className="space-y-4 text-sm" data-testid="benefit-list">
      {deposit.length > 0 && (
        <section>
          <h3 className="mb-1 font-medium">存款利息</h3>
          <ul className="space-y-2">
            {deposit.map((b) => (
              <li key={b.benefit_id} className="rounded-md border border-slate-200 p-2">
                <div className="flex flex-wrap justify-between gap-2">
                  <span>{names?.account(b.account_id) ?? b.account_id}（{names?.bank(b.bank_id) ?? b.bank_id}）</span>
                  <span>
                    年利率 {formatBps(b.preferred_rate_bps)}（上限 <Amount minor={b.preferred_cap_minor} />，超過部分{' '}
                    {formatBps(b.standard_rate_bps)}）
                  </span>
                </div>
                {meta(b)}
              </li>
            ))}
          </ul>
        </section>
      )}
      {cashback.length > 0 && (
        <section>
          <h3 className="mb-1 font-medium">刷卡回饋</h3>
          <ul className="space-y-2">
            {cashback.map((b) => (
              <li key={b.benefit_id} className="rounded-md border border-slate-200 p-2">
                <div className="flex flex-wrap justify-between gap-2">
                  <span>{names?.card(b.card_id) ?? b.card_id}</span>
                  <span>
                    回饋 {formatBps(b.cashback_rate_bps)}，上限 <Amount minor={b.cashback_cap_minor} /> ·{' '}
                    {b.categories.map((c) => categoryLabel[c] ?? c).join('/') || '不限類別'} ·{' '}
                    {b.channels.map((c) => (c === 'online' ? '網購' : '實體店')).join('/')}
                  </span>
                </div>
                {meta(b)}
              </li>
            ))}
          </ul>
        </section>
      )}
      {other.length > 0 && (
        <section>
          <h3 className="mb-1 font-medium">其他</h3>
          <ul className="space-y-2">
            {other.map((b) => (
              <li key={b.benefit_id} className="rounded-md border border-slate-200 p-2">
                {b.benefit_id}
                {meta(b)}
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}
