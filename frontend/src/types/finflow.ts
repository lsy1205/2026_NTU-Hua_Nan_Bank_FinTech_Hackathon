/**
 * FinFlow v1 wire types — a 1:1 mirror of contracts/schemas/finflow.schema.json ($defs).
 * The schema is the only authority; do not add, rename or camelCase fields here.
 * All *_minor values are integer TWD minor units (NT$1 = 100); *_bps 100 = 1%.
 * Parity with the schema is enforced by src/types/schemaParity.test.ts.
 */

export type Id = string;
export type IsoDateTime = string;

export interface User {
  user_id: Id;
  display_name: string;
  is_mock: true;
  currency: 'TWD';
}

export interface Bank {
  bank_id: Id;
  name: string;
  provider: 'mock';
  source_url: string | null;
}

export interface PhysicalAccount {
  account_id: Id;
  bank_id: Id;
  name: string;
  currency: 'TWD';
  balance_minor: number;
  available_balance_minor: number;
  minimum_balance_minor: number;
  free_transfers_remaining: number;
  transfer_fee_minor: number;
}

export type VirtualPurpose = 'living' | 'savings' | 'discretionary';

export interface VirtualAccount {
  virtual_account_id: Id;
  name: string;
  purpose: VirtualPurpose;
  budget_minor: number;
  spent_minor: number;
  protected: boolean;
}

export interface AccountAllocation {
  account_id: Id;
  virtual_account_id: Id;
  allocated_minor: number;
  reserved_minor: number;
}

export interface CreditCard {
  card_id: Id;
  bank_id: Id;
  name: string;
  credit_limit_minor: number;
  outstanding_minor: number;
  cashback_used_minor: number;
}

export type TransactionKind =
  | 'bank_transfer'
  | 'card_purchase'
  | 'card_payment'
  | 'virtual_reallocation'
  | 'transfer_fee';

export interface Transaction {
  transaction_id: Id;
  plan_id: Id;
  action_id: Id;
  kind: TransactionKind;
  amount_minor: number;
  expense_minor: number;
  currency: 'TWD';
  source_account_id: Id | null;
  destination_account_id: Id | null;
  virtual_account_id: Id | null;
  card_id: Id | null;
  estimated_cashback_minor: number;
  created_at: IsoDateTime;
  is_mock: true;
}

export type BenefitKind = 'deposit_rate' | 'cashback' | 'free_transfer';
export type Channel = 'online' | 'offline';

export interface FinancialBenefit {
  benefit_id: Id;
  kind: BenefitKind;
  bank_id: Id;
  account_id: Id | null;
  card_id: Id | null;
  preferred_rate_bps: number;
  preferred_cap_minor: number;
  standard_rate_bps: number;
  cashback_rate_bps: number;
  cashback_cap_minor: number;
  categories: string[];
  channels: Channel[];
  eligible: boolean;
  registration_required: boolean;
  registered: boolean;
  valid_from: IsoDateTime;
  valid_until: IsoDateTime;
  source_type: 'mock';
  source_url: string | null;
  retrieved_at: IsoDateTime;
  conditions: string[];
}

export interface FinancialGoal {
  goal_id: Id;
  virtual_account_id: Id;
  name: string;
  target_minor: number;
  due_at: IsoDateTime | null;
  minimum_liquid_minor: number;
}

export type RiskRecommendation =
  | 'normal_confirmation'
  | 'additional_questions'
  | 'additional_verification'
  | 'cooling_off'
  | 'postpone';

export interface RiskAssessment {
  risk_id: Id;
  mode: 'synthetic_demo';
  recommendation: RiskRecommendation;
  signals: string[];
  limitations: string[];
  fraud_probability: null;
}

export interface FinancialState {
  schema_version: '1.0.0';
  demo_epoch: Id;
  state_version: number;
  as_of: IsoDateTime;
  currency: 'TWD';
  user: User;
  banks: Bank[];
  accounts: PhysicalAccount[];
  virtual_accounts: VirtualAccount[];
  allocations: AccountAllocation[];
  credit_cards: CreditCard[];
  transactions: Transaction[];
  benefits: FinancialBenefit[];
  goals: FinancialGoal[];
}

export interface PurposeMove {
  virtual_account_id: Id;
  amount_minor: number;
}

/** PlanAction is a discriminated union on `type` (schema oneOf). */
interface PlanActionBase {
  action_id: Id;
  amount_minor: number;
}

export interface BankTransferAction extends PlanActionBase {
  type: 'bank_transfer';
  source_account_id: Id;
  destination_account_id: Id;
  fee_minor: number;
  fee_virtual_account_id: Id | null;
  uses_free_transfer: boolean;
  purpose_moves: PurposeMove[];
}

export interface CardPurchaseAction extends PlanActionBase {
  type: 'card_purchase';
  source_account_id: Id;
  virtual_account_id: Id;
  card_id: Id;
  estimated_cashback_minor: number;
  benefit_id: Id;
  category: string;
  channel: Channel;
  merchant: string;
}

export interface CardPaymentAction extends PlanActionBase {
  type: 'card_payment';
  source_account_id: Id;
  virtual_account_id: Id;
  card_id: Id;
}

export interface VirtualReallocationAction extends PlanActionBase {
  type: 'virtual_reallocation';
  source_account_id: Id;
  virtual_account_id: Id;
  destination_virtual_account_id: Id;
}

export type PlanAction =
  | BankTransferAction
  | CardPurchaseAction
  | CardPaymentAction
  | VirtualReallocationAction;

export type PlanActionType = PlanAction['type'];

export interface BenefitEstimate {
  horizon_days: number;
  interest_before_minor: number;
  interest_after_minor: number;
  transfer_cost_minor: number;
  net_benefit_minor: number;
  cashback_minor: number;
  assumptions: string[];
}

export interface PlanConstraints {
  minimum_living_minor: number;
  protected_virtual_accounts: Id[];
  max_transfer_cost_minor: number;
}

export type PlanType =
  | 'deposit_optimization'
  | 'payment_recommendation'
  | 'transfer'
  | 'card_payment'
  | 'reallocation';

export type PlanStatus =
  | 'draft'
  | 'pending_confirmation'
  | 'confirmed'
  | 'executed'
  | 'cancelled'
  | 'failed'
  | 'expired';

export interface ExecutionReceipt {
  receipt_id: Id;
  plan_id: Id;
  idempotency_key: string;
  demo_epoch: Id;
  state_version: number;
  transaction_ids: Id[];
  executed_at: IsoDateTime;
}

export interface FinancialPlan {
  plan_id: Id;
  user_id: Id;
  demo_epoch: Id;
  base_state_version: number;
  plan_type: PlanType;
  user_intent: string;
  actions: PlanAction[];
  expected_benefits: BenefitEstimate;
  constraints: PlanConstraints;
  reasoning: string[];
  required_confirmations: string[];
  risk_assessment: RiskAssessment | null;
  created_at: IsoDateTime;
  expires_at: IsoDateTime;
  status: PlanStatus;
  execution: ExecutionReceipt | null;
}

export interface FinancialSummary {
  cash_minor: number;
  reserved_minor: number;
  spendable_minor: number;
  liabilities_minor: number;
  net_assets_minor: number;
}

export type AiMode = 'bedrock' | 'fallback_demo';

export interface DashboardResponse {
  state: FinancialState;
  summary: FinancialSummary;
  mode: AiMode;
  simulation: true;
}

export interface AccountsResponse {
  accounts: PhysicalAccount[];
  state_version: number;
  demo_epoch: Id;
}

export interface VirtualAccountsResponse {
  virtual_accounts: VirtualAccount[];
  allocations: AccountAllocation[];
  state_version: number;
  demo_epoch: Id;
}

export interface TransactionsResponse {
  transactions: Transaction[];
  state_version: number;
  demo_epoch: Id;
}

export interface BenefitsResponse {
  benefits: FinancialBenefit[];
  state_version: number;
  demo_epoch: Id;
}

export interface ChatRequest {
  message: string;
  client_request_id: Id;
  expected_state_version: number;
  demo_epoch: Id;
}

export interface ToolTraceEntry {
  name: string;
  status: 'success' | 'error';
}

export interface ChatResponse {
  reply: string;
  mode: AiMode;
  plan: FinancialPlan | null;
  tool_trace: ToolTraceEntry[];
  state_version: number;
  demo_epoch: Id;
}

export interface ConfirmRequest {
  approved: true;
  expected_state_version: number;
  demo_epoch: Id;
}

export interface CancelRequest {
  reason?: string;
}

export interface ConfirmResponse {
  plan: FinancialPlan;
  receipt: ExecutionReceipt;
  dashboard: DashboardResponse;
}

export interface ErrorBody {
  code: string;
  message: string;
  request_id: string;
  retryable: boolean;
}

export interface ErrorResponse {
  error: ErrorBody;
}

export interface BudgetResult {
  virtual_account_id: Id;
  allocated_minor: number;
  reserved_minor: number;
  spendable_minor: number;
  budget_remaining_minor: number;
}

export interface PaymentAlternative {
  card_id: Id;
  estimated_cashback_minor: number;
  eligible: boolean;
  reasons: string[];
}

export interface CandidateResult {
  candidate_id: Id;
  plan_type: PlanType;
  base_state_version: number;
  demo_epoch: Id;
  actions: PlanAction[];
  expected_benefits: BenefitEstimate;
  constraints: PlanConstraints;
  reasoning: string[];
  alternatives: PaymentAlternative[];
}

export interface ApplyResult {
  new_state: FinancialState;
  transactions: Transaction[];
}
