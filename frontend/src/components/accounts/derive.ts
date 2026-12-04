/**
 * Pure view-model helpers over a FinancialState for display. These aggregate
 * server-provided allocations; they are not an authority (server recomputes
 * BudgetResult) and never feed values back to the API.
 */
import type { AccountAllocation, FinancialState, PhysicalAccount, VirtualAccount } from '../../types';

export interface VirtualRow {
  account: VirtualAccount;
  allocated_minor: number;
  reserved_minor: number;
  /** allocation sum - reserved sum */
  spendable_minor: number;
  /** max(0, budget - spent); a different number from spendable. */
  budget_remaining_minor: number;
  byAccount: AccountAllocation[];
}

export interface PhysicalRow {
  account: PhysicalAccount;
  bankName: string;
  reserved_minor: number;
  allocation_sum_minor: number;
  /** allocation sum must equal balance (FR-VA-001). */
  balanced: boolean;
  byPurpose: AccountAllocation[];
}

export function cell(state: FinancialState, accountId: string, virtualId: string): AccountAllocation | undefined {
  return state.allocations.find((a) => a.account_id === accountId && a.virtual_account_id === virtualId);
}

export function virtualRows(state: FinancialState): VirtualRow[] {
  return state.virtual_accounts.map((va) => {
    const byAccount = state.allocations.filter((a) => a.virtual_account_id === va.virtual_account_id);
    const allocated = byAccount.reduce((s, a) => s + a.allocated_minor, 0);
    const reserved = byAccount.reduce((s, a) => s + a.reserved_minor, 0);
    return {
      account: va,
      allocated_minor: allocated,
      reserved_minor: reserved,
      spendable_minor: allocated - reserved,
      budget_remaining_minor: Math.max(0, va.budget_minor - va.spent_minor),
      byAccount,
    };
  });
}

export function physicalRows(state: FinancialState): PhysicalRow[] {
  const bankNames = new Map(state.banks.map((b) => [b.bank_id, b.name]));
  return state.accounts.map((acc) => {
    const byPurpose = state.allocations.filter((a) => a.account_id === acc.account_id);
    const sum = byPurpose.reduce((s, a) => s + a.allocated_minor, 0);
    return {
      account: acc,
      bankName: bankNames.get(acc.bank_id) ?? acc.bank_id,
      reserved_minor: byPurpose.reduce((s, a) => s + a.reserved_minor, 0),
      allocation_sum_minor: sum,
      balanced: sum === acc.balance_minor,
      byPurpose,
    };
  });
}

export function nameLookup(state: FinancialState) {
  const accounts = new Map(state.accounts.map((a) => [a.account_id, a.name]));
  const virtuals = new Map(state.virtual_accounts.map((v) => [v.virtual_account_id, v.name]));
  const cards = new Map(state.credit_cards.map((c) => [c.card_id, c.name]));
  const banks = new Map(state.banks.map((b) => [b.bank_id, b.name]));
  return {
    account: (id: string | null | undefined) => (id ? accounts.get(id) ?? id : '—'),
    virtual: (id: string | null | undefined) => (id ? virtuals.get(id) ?? id : '—'),
    card: (id: string | null | undefined) => (id ? cards.get(id) ?? id : '—'),
    bank: (id: string | null | undefined) => (id ? banks.get(id) ?? id : '—'),
  };
}
