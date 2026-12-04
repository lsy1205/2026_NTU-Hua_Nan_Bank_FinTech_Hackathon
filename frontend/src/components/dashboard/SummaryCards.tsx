import type { ReactNode } from 'react';
import type { DashboardResponse } from '../../types';
import { Amount } from '../shared';

const items: { key: keyof DashboardResponse['summary']; label: string }[] = [
  { key: 'cash_minor', label: '存款總額' },
  { key: 'reserved_minor', label: '預留卡費' },
  { key: 'spendable_minor', label: '可用餘額' },
  { key: 'liabilities_minor', label: '待繳卡費' },
  { key: 'net_assets_minor', label: '淨資產' },
];

/** Server-authoritative summary; `extra` renders a self-recorded card after it (e.g. 錢包現金). */
export function SummaryCards({ dashboard, extra }: { dashboard: DashboardResponse; extra?: ReactNode }) {
  const { summary } = dashboard;
  return (
    <div className="grid grid-cols-2 gap-3 md:grid-cols-3" data-testid="summary">
      {items.map((item) => (
        <div key={item.key} className="rounded-lg border border-slate-200 bg-white p-3 shadow-sm">
          <div className="text-xs text-slate-500">{item.label}</div>
          <div className="mt-1 text-xl font-semibold text-slate-900" data-testid={`summary-${item.key}`}>
            <Amount minor={summary[item.key]} />
          </div>
        </div>
      ))}
      {extra}
    </div>
  );
}
