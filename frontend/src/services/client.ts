import type {
  AccountsResponse,
  BenefitsResponse,
  CancelRequest,
  ChatRequest,
  ChatResponse,
  ConfirmRequest,
  ConfirmResponse,
  DashboardResponse,
  FinancialPlan,
  TransactionsResponse,
  VirtualAccountsResponse,
} from '../types';

/**
 * The single client interface shared by mock and live implementations.
 * Each method resolves to the schema model directly (no extra `data` envelope)
 * and rejects with ApiError.
 */
export interface FinFlowApi {
  getDashboard(): Promise<DashboardResponse>;
  getAccounts(): Promise<AccountsResponse>;
  getVirtualAccounts(): Promise<VirtualAccountsResponse>;
  getTransactions(): Promise<TransactionsResponse>;
  getBenefits(): Promise<BenefitsResponse>;
  chat(request: ChatRequest): Promise<ChatResponse>;
  getPlan(planId: string): Promise<FinancialPlan>;
  /** `idempotencyKey` is sent as the Idempotency-Key header; reuse it on retries. */
  confirmPlan(planId: string, request: ConfirmRequest, idempotencyKey: string): Promise<ConfirmResponse>;
  cancelPlan(planId: string, request: CancelRequest): Promise<FinancialPlan>;
}
