import { useState } from 'react';
import type { DashboardResponse } from '../../types';
import { Card } from '../shared';
import { AllocationMatrix } from '../accounts/AllocationMatrix';
import { PhysicalView } from '../accounts/PhysicalView';
import { VirtualView } from '../accounts/VirtualView';
import { BenefitList } from '../benefits/BenefitList';
import { HistoryTable } from './HistoryTable';
import { LedgerView } from './ledger/LedgerView';
import { LedgerProvider } from './ledger/useLedger';
import { WalletCard } from './ledger/WalletCard';
import { SummaryCards } from './SummaryCards';

type Tab = 'virtual' | 'physical' | 'matrix' | 'history' | 'ledger' | 'benefits';

const tabs: { id: Tab; label: string }[] = [
  { id: 'virtual', label: '用途' },
  { id: 'physical', label: '銀行帳戶' },
  { id: 'matrix', label: '分配表' },
  { id: 'history', label: '交易紀錄' },
  { id: 'ledger', label: '記帳' },
  { id: 'benefits', label: '優惠' },
];

export function DashboardView({ dashboard }: { dashboard: DashboardResponse }) {
  const [tab, setTab] = useState<Tab>('virtual');
  const { state } = dashboard;
  return (
    <LedgerProvider key={state.user.user_id} ownerId={state.user.user_id}>
    <div className="space-y-3">
      <SummaryCards dashboard={dashboard} extra={<WalletCard onRecord={() => setTab('ledger')} />} />
      <Card>
        <div role="tablist" aria-label="查看方式" className="mb-3 flex flex-wrap gap-1 border-b border-slate-200">
          {tabs.map((t) => (
            <button
              key={t.id}
              role="tab"
              type="button"
              aria-selected={tab === t.id}
              className={`-mb-px border-b-2 px-3 py-1.5 text-sm ${
                tab === t.id ? 'border-emerald-700 font-medium text-emerald-800' : 'border-transparent text-slate-500 hover:text-slate-800'
              }`}
              onClick={() => setTab(t.id)}
            >
              {t.label}
              {t.id === 'history' && state.transactions.length > 0 && ` (${state.transactions.length})`}
            </button>
          ))}
        </div>
        <div role="tabpanel">
          {tab === 'virtual' && <VirtualView state={state} />}
          {tab === 'physical' && <PhysicalView state={state} />}
          {tab === 'matrix' && <AllocationMatrix state={state} />}
          {tab === 'history' && <HistoryTable state={state} />}
          {tab === 'ledger' && <LedgerView state={state} />}
          {tab === 'benefits' && <BenefitList benefits={state.benefits} state={state} />}
        </div>
      </Card>
    </div>
    </LedgerProvider>
  );
}
