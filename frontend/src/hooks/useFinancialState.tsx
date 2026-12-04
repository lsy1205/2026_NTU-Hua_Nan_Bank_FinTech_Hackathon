import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from 'react';
import type { DashboardResponse } from '../types';
import type { FinFlowApi } from '../services/client';
import { useServices } from './useServices';

export interface FinancialStateValue {
  dashboard: DashboardResponse | null;
  loading: boolean;
  error: unknown;
  /** Re-reads the authoritative snapshot (GET /dashboard). Never applies optimistic math. */
  refresh: () => Promise<void>;
  /** Accepts an authoritative snapshot that arrived with a response (e.g. ConfirmResponse.dashboard). */
  accept: (next: DashboardResponse) => void;
}

const FinancialStateContext = createContext<FinancialStateValue | null>(null);

/**
 * Integration rule: compare (epoch, version). A different epoch means a reset →
 * take the new snapshot wholesale. Same epoch → never let an older version
 * overwrite a newer one that already arrived.
 */
export function shouldAccept(current: DashboardResponse | null, next: DashboardResponse): boolean {
  if (!current) return true;
  if (current.state.demo_epoch !== next.state.demo_epoch) return true;
  return next.state.state_version >= current.state.state_version;
}

export function FinancialStateProvider({ children, api: apiOverride }: { children: ReactNode; api?: FinFlowApi }) {
  const services = useServices();
  const api = apiOverride ?? services.api;
  const [dashboard, setDashboard] = useState<DashboardResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<unknown>(null);
  const currentRef = useRef<DashboardResponse | null>(null);

  const accept = useCallback((next: DashboardResponse) => {
    if (shouldAccept(currentRef.current, next)) {
      currentRef.current = next;
      setDashboard(next);
    }
  }, []);

  const refresh = useCallback(async () => {
    setLoading(true);
    try {
      const next = await api.getDashboard();
      accept(next);
      setError(null);
    } catch (err) {
      setError(err);
    } finally {
      setLoading(false);
    }
  }, [api, accept]);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  const value = useMemo(() => ({ dashboard, loading, error, refresh, accept }), [dashboard, loading, error, refresh, accept]);
  return <FinancialStateContext.Provider value={value}>{children}</FinancialStateContext.Provider>;
}

export function useFinancialState(): FinancialStateValue {
  const ctx = useContext(FinancialStateContext);
  if (!ctx) throw new Error('useFinancialState must be used inside <FinancialStateProvider>');
  return ctx;
}
