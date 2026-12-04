/**
 * Canonical fixture loader. Reads contracts/examples/*.json (owned by C) read-only.
 * JSON imports widen literal types, so they are cast to the schema models here once;
 * schema conformance is verified at test time (src/types/schemaParity.test.ts).
 */
import dashboardJson from '@contracts/examples/dashboard.json';
import accountsJson from '@contracts/examples/accounts.json';
import virtualAccountsJson from '@contracts/examples/virtual_accounts.json';
import transactionsJson from '@contracts/examples/transactions.json';
import benefitsJson from '@contracts/examples/benefits.json';
import chatJson from '@contracts/examples/chat.json';
import planJson from '@contracts/examples/plan.json';
import confirmJson from '@contracts/examples/confirm.json';
import cancelJson from '@contracts/examples/cancel.json';
import errorJson from '@contracts/examples/error.json';
import paymentPlanJson from '@contracts/examples/payment_plan.json';
import paymentConfirmJson from '@contracts/examples/payment_confirm.json';
import paymentDashboardJson from '@contracts/examples/payment_dashboard.json';
import budgetJson from '@contracts/examples/budget.json';
import type {
  AccountsResponse,
  BenefitsResponse,
  BudgetResult,
  ChatResponse,
  ConfirmResponse,
  DashboardResponse,
  ErrorResponse,
  FinancialPlan,
  TransactionsResponse,
  VirtualAccountsResponse,
} from '../types';

export const fixtures = {
  dashboard: dashboardJson as unknown as DashboardResponse,
  accounts: accountsJson as unknown as AccountsResponse,
  virtualAccounts: virtualAccountsJson as unknown as VirtualAccountsResponse,
  transactions: transactionsJson as unknown as TransactionsResponse,
  benefits: benefitsJson as unknown as BenefitsResponse,
  chat: chatJson as unknown as ChatResponse,
  plan: planJson as unknown as FinancialPlan,
  confirm: confirmJson as unknown as ConfirmResponse,
  cancel: cancelJson as unknown as FinancialPlan,
  error: errorJson as unknown as ErrorResponse,
  paymentPlan: paymentPlanJson as unknown as FinancialPlan,
  paymentConfirm: paymentConfirmJson as unknown as ConfirmResponse,
  paymentDashboard: paymentDashboardJson as unknown as DashboardResponse,
  budget: budgetJson as unknown as BudgetResult,
} as const;

export type FixtureName = keyof typeof fixtures;

/** Fixtures are shared module singletons: always hand out deep copies. */
export function cloneFixture<T>(value: T): T {
  return JSON.parse(JSON.stringify(value)) as T;
}
