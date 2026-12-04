/**
 * T-23 (frontend side): canonical fixtures are schema-valid, and the hand-written
 * TS types have exactly the schema's field names (no camelCase, no extras).
 */
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { describe, expect, it } from 'vitest';
import { schemaDefs, validate } from '../test/schemaValidator';
import type * as T from './finflow';

// Vitest runs from frontend/; jsdom rewrites import.meta.url, so resolve from cwd.
const examplesDir = resolve(process.cwd(), '../contracts/examples');
const readExample = (file: string) => JSON.parse(readFileSync(resolve(examplesDir, file), 'utf8'));
const manifest = readExample('manifest.json') as Record<string, string>;

describe('canonical fixtures', () => {
  it.each(Object.entries(manifest))('%s validates as %s', (file, def) => {
    const data = readExample(file);
    expect(validate(def, data)).toEqual([]);
  });

  it('rejects extra fields and float money (validator sanity)', () => {
    const bad = readExample('accounts.json');
    bad.accounts[0].balance_minor = 50000.5;
    bad.accounts[0].balanceMinor = 1;
    const errors = validate('AccountsResponse', bad);
    expect(errors.some((e) => e.includes('balance_minor'))).toBe(true);
    expect(errors.some((e) => e.includes('balanceMinor'))).toBe(true);
  });
});

// Compile-time exhaustive key lists: omitting a TS key is a type error.
type Missing<Tp, A extends readonly PropertyKey[]> = Exclude<keyof Tp, A[number]>;
const keys =
  <Tp>() =>
  <const A extends readonly (keyof Tp)[]>(a: A & ([Missing<Tp, A>] extends [never] ? unknown : { missing: Missing<Tp, A> })) =>
    a as readonly string[];

type UnionKeys<U> = U extends unknown ? keyof U : never;
type PlanActionKeys = { [K in UnionKeys<T.PlanAction>]: unknown };

const tsKeys: Record<string, readonly string[]> = {
  User: keys<T.User>()(['user_id', 'display_name', 'is_mock', 'currency']),
  Bank: keys<T.Bank>()(['bank_id', 'name', 'provider', 'source_url']),
  PhysicalAccount: keys<T.PhysicalAccount>()([
    'account_id', 'bank_id', 'name', 'currency', 'balance_minor', 'available_balance_minor',
    'minimum_balance_minor', 'free_transfers_remaining', 'transfer_fee_minor',
  ]),
  VirtualAccount: keys<T.VirtualAccount>()(['virtual_account_id', 'name', 'purpose', 'budget_minor', 'spent_minor', 'protected']),
  AccountAllocation: keys<T.AccountAllocation>()(['account_id', 'virtual_account_id', 'allocated_minor', 'reserved_minor']),
  CreditCard: keys<T.CreditCard>()(['card_id', 'bank_id', 'name', 'credit_limit_minor', 'outstanding_minor', 'cashback_used_minor']),
  Transaction: keys<T.Transaction>()([
    'transaction_id', 'plan_id', 'action_id', 'kind', 'amount_minor', 'expense_minor', 'currency',
    'source_account_id', 'destination_account_id', 'virtual_account_id', 'card_id',
    'estimated_cashback_minor', 'created_at', 'is_mock',
  ]),
  FinancialBenefit: keys<T.FinancialBenefit>()([
    'benefit_id', 'kind', 'bank_id', 'account_id', 'card_id', 'preferred_rate_bps', 'preferred_cap_minor',
    'standard_rate_bps', 'cashback_rate_bps', 'cashback_cap_minor', 'categories', 'channels', 'eligible',
    'registration_required', 'registered', 'valid_from', 'valid_until', 'source_type', 'source_url',
    'retrieved_at', 'conditions',
  ]),
  FinancialGoal: keys<T.FinancialGoal>()(['goal_id', 'virtual_account_id', 'name', 'target_minor', 'due_at', 'minimum_liquid_minor']),
  RiskAssessment: keys<T.RiskAssessment>()(['risk_id', 'mode', 'recommendation', 'signals', 'limitations', 'fraud_probability']),
  FinancialState: keys<T.FinancialState>()([
    'schema_version', 'demo_epoch', 'state_version', 'as_of', 'currency', 'user', 'banks', 'accounts',
    'virtual_accounts', 'allocations', 'credit_cards', 'transactions', 'benefits', 'goals',
  ]),
  PurposeMove: keys<T.PurposeMove>()(['virtual_account_id', 'amount_minor']),
  PlanAction: keys<PlanActionKeys>()([
    'action_id', 'type', 'amount_minor', 'source_account_id', 'destination_account_id', 'virtual_account_id',
    'destination_virtual_account_id', 'card_id', 'fee_minor', 'fee_virtual_account_id', 'uses_free_transfer',
    'purpose_moves', 'estimated_cashback_minor', 'benefit_id', 'category', 'channel', 'merchant',
  ]),
  BenefitEstimate: keys<T.BenefitEstimate>()([
    'horizon_days', 'interest_before_minor', 'interest_after_minor', 'transfer_cost_minor',
    'net_benefit_minor', 'cashback_minor', 'assumptions',
  ]),
  PlanConstraints: keys<T.PlanConstraints>()(['minimum_living_minor', 'protected_virtual_accounts', 'max_transfer_cost_minor']),
  FinancialPlan: keys<T.FinancialPlan>()([
    'plan_id', 'user_id', 'demo_epoch', 'base_state_version', 'plan_type', 'user_intent', 'actions',
    'expected_benefits', 'constraints', 'reasoning', 'required_confirmations', 'risk_assessment',
    'created_at', 'expires_at', 'status', 'execution',
  ]),
  ExecutionReceipt: keys<T.ExecutionReceipt>()([
    'receipt_id', 'plan_id', 'idempotency_key', 'demo_epoch', 'state_version', 'transaction_ids', 'executed_at',
  ]),
  FinancialSummary: keys<T.FinancialSummary>()(['cash_minor', 'reserved_minor', 'spendable_minor', 'liabilities_minor', 'net_assets_minor']),
  DashboardResponse: keys<T.DashboardResponse>()(['state', 'summary', 'mode', 'simulation']),
  AccountsResponse: keys<T.AccountsResponse>()(['accounts', 'state_version', 'demo_epoch']),
  VirtualAccountsResponse: keys<T.VirtualAccountsResponse>()(['virtual_accounts', 'allocations', 'state_version', 'demo_epoch']),
  TransactionsResponse: keys<T.TransactionsResponse>()(['transactions', 'state_version', 'demo_epoch']),
  BenefitsResponse: keys<T.BenefitsResponse>()(['benefits', 'state_version', 'demo_epoch']),
  ChatRequest: keys<T.ChatRequest>()(['message', 'client_request_id', 'expected_state_version', 'demo_epoch']),
  ChatResponse: keys<T.ChatResponse>()(['reply', 'mode', 'plan', 'tool_trace', 'state_version', 'demo_epoch']),
  ConfirmRequest: keys<T.ConfirmRequest>()(['approved', 'expected_state_version', 'demo_epoch']),
  CancelRequest: keys<T.CancelRequest>()(['reason']),
  ConfirmResponse: keys<T.ConfirmResponse>()(['plan', 'receipt', 'dashboard']),
  ErrorResponse: keys<T.ErrorResponse>()(['error']),
  BudgetResult: keys<T.BudgetResult>()([
    'virtual_account_id', 'allocated_minor', 'reserved_minor', 'spendable_minor', 'budget_remaining_minor',
  ]),
  PaymentAlternative: keys<T.PaymentAlternative>()(['card_id', 'estimated_cashback_minor', 'eligible', 'reasons']),
  CandidateResult: keys<T.CandidateResult>()([
    'candidate_id', 'plan_type', 'base_state_version', 'demo_epoch', 'actions', 'expected_benefits',
    'constraints', 'reasoning', 'alternatives',
  ]),
  ApplyResult: keys<T.ApplyResult>()(['new_state', 'transactions']),
};

describe('TS types ↔ schema parity', () => {
  it('covers every schema $def', () => {
    expect(Object.keys(tsKeys).sort()).toEqual(Object.keys(schemaDefs()).sort());
  });

  it.each(Object.keys(tsKeys))('%s has exactly the schema field names', (name) => {
    const props = Object.keys((schemaDefs()[name].properties ?? {}) as object).sort();
    expect([...tsKeys[name]].sort()).toEqual(props);
  });
});
