import { useState } from 'react';
import { FinancialStateProvider, useFinancialState } from '../hooks/useFinancialState';
import { useServices } from '../hooks/useServices';
import { AgentPanel } from '../components/agent/AgentPanel';
import { DashboardView } from '../components/dashboard/DashboardView';
import { Button, ErrorMessage, Spinner } from '../components/shared';
import { AppHeader } from './AppHeader';
import { MockControlsPanel } from './MockControlsPanel';

function Shell({ onLogout }: { onLogout?: () => void }) {
  const { dashboard, loading, error, refresh } = useFinancialState();
  // Bumped on local mock reset; a demo_epoch change also remounts the agent (full UI reset).
  const [resetNonce, setResetNonce] = useState(0);
  const { apiMode } = useServices();

  return (
    <div className="min-h-screen">
      <AppHeader dashboard={dashboard} onRefresh={() => void refresh()} loading={loading} onLogout={onLogout} />
      <main className="mx-auto max-w-7xl space-y-3 p-4">
        {error != null && (
          <ErrorMessage error={error} action={<Button variant="secondary" onClick={() => void refresh()}>重試</Button>} />
        )}
        {!dashboard && loading && <Spinner label="載入帳戶快照…" />}
        {dashboard && (
          <div className="grid gap-4 lg:grid-cols-5">
            <div className="lg:col-span-3">
              <DashboardView dashboard={dashboard} />
            </div>
            <div className="lg:col-span-2">
              <AgentPanel
                key={`${dashboard.state.demo_epoch}-${resetNonce}`}
                dashboard={dashboard}
                onStateChanged={refresh}
              />
            </div>
          </div>
        )}
        {apiMode === 'mock' && (
          <MockControlsPanel
            onReset={async () => {
              setResetNonce((n) => n + 1);
              await refresh();
            }}
          />
        )}
        <footer className="pb-4 text-center text-[11px] text-slate-400">
          所有資料皆為虛構，不連接真實銀行，也不執行真實交易。
        </footer>
      </main>
    </div>
  );
}

export function App({ onLogout }: { onLogout?: () => void }) {
  return (
    <FinancialStateProvider>
      <Shell onLogout={onLogout} />
    </FinancialStateProvider>
  );
}
