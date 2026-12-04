import type { FinancialPlan, FinancialState } from '../../types';
import { Amount, formatBps } from '../shared';

/**
 * Card comparison for payment plans. ChatResponse carries no `alternatives`
 * field, so per the A2 brief the comparison numbers come from plan.reasoning
 * (deterministic tool output). Benefit terms are shown as raw facts only; the UI
 * does not compute cashback itself.
 */
export function PaymentComparison({ plan, state }: { plan: FinancialPlan; state: FinancialState | null }) {
  const purchase = plan.actions.find((a) => a.type === 'card_purchase');
  if (!purchase || purchase.type !== 'card_purchase') return null;
  const cashbackTerms = (state?.benefits ?? []).filter((b) => b.kind === 'cashback' && b.card_id);
  const cards = new Map((state?.credit_cards ?? []).map((c) => [c.card_id, c]));

  return (
    <div className="rounded-md border border-sky-200 bg-sky-50 p-2 text-sm" data-testid="payment-comparison">
      <div className="font-medium text-sky-950">
        建議使用 {cards.get(purchase.card_id)?.name ?? purchase.card_id}，預估回饋{' '}
        <Amount minor={purchase.estimated_cashback_minor} />
      </div>
      <ul className="mt-1 text-xs text-sky-950">
        {plan.reasoning.map((r) => (
          <li key={r}>· {r}</li>
        ))}
      </ul>
      {cashbackTerms.length > 0 && (
        <table className="mt-2 w-full text-xs">
          <thead>
            <tr className="text-left text-slate-500">
              <th className="font-medium">卡片</th>
              <th className="text-right font-medium">回饋 %</th>
              <th className="text-right font-medium">回饋上限</th>
              <th className="text-right font-medium">已使用</th>
            </tr>
          </thead>
          <tbody>
            {cashbackTerms.map((b) => {
              const card = b.card_id ? cards.get(b.card_id) : undefined;
              const chosen = b.card_id === purchase.card_id;
              return (
                <tr key={b.benefit_id} className={chosen ? 'font-semibold' : ''}>
                  <td>
                    {card?.name ?? b.card_id}
                    {chosen && ' ✓'}
                  </td>
                  <td className="text-right">{formatBps(b.cashback_rate_bps)}</td>
                  <td className="text-right"><Amount minor={b.cashback_cap_minor} /></td>
                  <td className="text-right">{card ? <Amount minor={card.cashback_used_minor} /> : '—'}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      )}
    </div>
  );
}
