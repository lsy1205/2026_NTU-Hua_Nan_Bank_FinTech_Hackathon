import type { BenefitEstimate, PlanType } from '../../types';
import { Amount } from '../shared';

/** Shows the deterministic estimate exactly as provided by the plan (no recomputation). */
export function BenefitSummary({ estimate, planType }: { estimate: BenefitEstimate; planType: PlanType }) {
  const isDeposit = planType === 'deposit_optimization' || planType === 'transfer';
  const yearly = estimate.horizon_days === 365;
  const period = yearly ? '年' : `${estimate.horizon_days} 天`;
  return (
    <div className="rounded-md border border-emerald-200 bg-emerald-50 p-2 text-sm" data-testid="plan-benefits">
      <dl className="grid grid-cols-2 gap-x-3 gap-y-0.5">
        {isDeposit && (
          <>
            <dt className="text-slate-600">目前{period}利息</dt>
            <dd className="text-right"><Amount minor={estimate.interest_before_minor} /></dd>
            <dt className="text-slate-600">調整後{period}利息</dt>
            <dd className="text-right"><Amount minor={estimate.interest_after_minor} /></dd>
            <dt className="text-slate-600">手續費</dt>
            <dd className="text-right"><Amount minor={estimate.transfer_cost_minor} /></dd>
          </>
        )}
        {estimate.cashback_minor > 0 && (
          <>
            <dt className="text-slate-600">預計回饋</dt>
            <dd className="text-right"><Amount minor={estimate.cashback_minor} /></dd>
          </>
        )}
        <dt className="font-semibold text-emerald-900">{isDeposit ? (yearly ? '預估每年多賺' : `預估 ${period}多賺`) : '預估回饋'}</dt>
        <dd className="text-right font-semibold text-emerald-900" data-testid="net-benefit">
          <Amount minor={estimate.net_benefit_minor} signed />
        </dd>
      </dl>
      {estimate.assumptions.length > 0 && (
        <ul className="mt-1 list-disc pl-4 text-[11px] text-slate-600">
          {estimate.assumptions.map((a) => (
            <li key={a}>{a}</li>
          ))}
        </ul>
      )}
    </div>
  );
}
