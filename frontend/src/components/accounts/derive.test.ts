import { describe, expect, it } from 'vitest';
import { fixtures } from '../../mocks/fixtures';
import { physicalRows, virtualRows } from './derive';

const byId = <T extends { account: { virtual_account_id?: string; account_id?: string } }>(rows: T[]) =>
  Object.fromEntries(rows.map((r) => [r.account.virtual_account_id ?? r.account.account_id, r]));

describe('display aggregation over canonical snapshots', () => {
  it('T-02 initial: ABC 30k/100k/20k and each bank column equals its balance', () => {
    const v = byId(virtualRows(fixtures.dashboard.state));
    expect(v['virtual-a'].allocated_minor).toBe(3_000_000);
    expect(v['virtual-b'].allocated_minor).toBe(10_000_000);
    expect(v['virtual-c'].allocated_minor).toBe(2_000_000);
    const p = physicalRows(fixtures.dashboard.state);
    expect(p.map((r) => r.account.balance_minor)).toEqual([5_000_000, 8_000_000, 2_000_000]);
    expect(p.every((r) => r.balanced)).toBe(true);
  });

  it('after deposit: physical 20k/80k/50k, ABC unchanged', () => {
    const state = fixtures.confirm.dashboard.state;
    expect(physicalRows(state).map((r) => r.account.balance_minor)).toEqual([2_000_000, 8_000_000, 5_000_000]);
    expect(physicalRows(state).every((r) => r.balanced)).toBe(true);
    expect(virtualRows(state).map((r) => r.allocated_minor)).toEqual([3_000_000, 10_000_000, 2_000_000]);
  });

  it('after payment: discretionary spendable and budget remaining both 1.7M, allocated 2M (matches budget.json)', () => {
    const v = byId(virtualRows(fixtures.paymentDashboard.state));
    const c = v['virtual-c'];
    expect({
      virtual_account_id: 'virtual-c',
      allocated_minor: c.allocated_minor,
      reserved_minor: c.reserved_minor,
      spendable_minor: c.spendable_minor,
      budget_remaining_minor: c.budget_remaining_minor,
    }).toEqual(fixtures.budget);
  });

  it('flags an allocation that does not sum to balance', () => {
    const state = structuredClone(fixtures.dashboard.state);
    state.allocations[0].allocated_minor += 1;
    expect(physicalRows(state)[0].balanced).toBe(false);
  });
});
