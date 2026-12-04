import type { DashboardResponse } from '../types';
import { useServices } from '../hooks/useServices';
import { useNow } from '../hooks/useNow';
import { config } from '../services/config';
import { Button, ModeBadge, SimulationBadge, formatTime, versionLabel } from '../components/shared';

export function AppHeader({ dashboard, onRefresh, loading, onLogout }: {
  dashboard: DashboardResponse | null;
  onRefresh: () => void;
  loading: boolean;
  onLogout?: () => void;
}) {
  const { apiMode, clock } = useServices();
  const now = useNow(clock);
  return (
    <header className="border-b border-slate-200 bg-white">
      <div className="mx-auto flex max-w-7xl flex-wrap items-center gap-2 px-4 py-2">
        <h1 className="mr-2 text-lg font-bold text-emerald-800">FinFlow</h1>
        <span className="text-sm text-slate-600">{config.appLabel}</span>
        <SimulationBadge />
        <span
          className={`rounded-full px-2 py-0.5 text-xs font-medium ${apiMode === 'mock' ? 'bg-slate-800 text-white' : 'bg-sky-100 text-sky-900'}`}
          data-testid="api-mode"
        >
          {apiMode === 'mock' ? '離線示範' : '連線模式'}
        </span>
        {dashboard && <ModeBadge mode={dashboard.mode} />}
        <div className="ml-auto flex items-center gap-3 text-xs text-slate-500">
          {dashboard && (
            <span data-testid="state-version">
              {versionLabel(dashboard.state.state_version)} · 場次 {dashboard.state.demo_epoch}
            </span>
          )}
          <span>
            {clock.simulated ? '示範時間' : '台北時間'} {formatTime(now)}
          </span>
          <Button variant="ghost" onClick={onRefresh} disabled={loading}>
            {loading ? '更新中…' : '重新整理'}
          </Button>
          {onLogout && <Button variant="ghost" onClick={onLogout}>登出</Button>}
        </div>
      </div>
    </header>
  );
}
