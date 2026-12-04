import type { ReactNode } from 'react';
import { render } from '@testing-library/react';
import { vi } from 'vitest';
import { ServicesProvider } from '../hooks/useServices';
import { FinancialStateProvider } from '../hooks/useFinancialState';
import type { FinFlowApi } from '../services/client';
import { createSimulatedClock, type Clock } from '../services/clock';
import { cloneFixture, fixtures } from '../mocks/fixtures';
import { createMockClient } from '../mocks/mockClient';
import type { DashboardResponse } from '../types';

/** A frozen clock at a given ISO instant (tests only). */
export function frozenClock(iso = '2026-12-04T06:00:00Z'): Clock & { set(iso: string): void } {
  let now = Date.parse(iso);
  return { simulated: true, now: () => now, set: (next: string) => (now = Date.parse(next)) };
}

/** A vi.fn()-backed fake api; reads default to the canonical v0 dashboard. */
export function fakeApi(dashboard: DashboardResponse = fixtures.dashboard) {
  const api = {
    getDashboard: vi.fn(async () => cloneFixture(dashboard)),
    getAccounts: vi.fn(),
    getVirtualAccounts: vi.fn(),
    getTransactions: vi.fn(),
    getBenefits: vi.fn(),
    chat: vi.fn(),
    getPlan: vi.fn(),
    confirmPlan: vi.fn(),
    cancelPlan: vi.fn(),
  };
  return api as typeof api & FinFlowApi;
}

/** Real stateful mock adapter, zero latency, simulated clock. */
export function realMock() {
  const clock = createSimulatedClock();
  const mock = createMockClient({ clock, latencyMs: 0 });
  return { mock, clock };
}

export function renderWithServices(ui: ReactNode, opts: { api: FinFlowApi; clock?: Clock; withState?: boolean }) {
  const clock = opts.clock ?? frozenClock();
  const tree = (
    <ServicesProvider value={{ api: opts.api, clock, apiMode: 'mock', mockControls: null }}>
      {opts.withState === false ? ui : <FinancialStateProvider>{ui}</FinancialStateProvider>}
    </ServicesProvider>
  );
  return render(tree);
}
