/**
 * Stateful mock adapter implementing the same FinFlowApi as the HTTP client.
 *
 * It does NOT compute finance: every post-state comes verbatim from canonical
 * fixtures (v0 dashboard.json → v1 confirm.json → v2 payment_confirm.json).
 * It does enforce the plan/confirm contract rules (pending, expiry, version,
 * epoch, idempotent replay, cancel) so the UI paths can be exercised offline.
 * Replies are labelled as the preset demo script; this is never live inference.
 */
import type {
  ChatResponse,
  ConfirmResponse,
  DashboardResponse,
  ExecutionReceipt,
  FinancialPlan,
  ToolTraceEntry,
} from '../types';
import type { FinFlowApi } from '../services/client';
import type { Clock } from '../services/clock';
import { ApiError, CLIENT_ERROR_CODES, clientError } from '../services/errors';
import { IDEMPOTENCY_KEY_PATTERN } from '../services/ids';
import { cloneFixture, fixtures } from './fixtures';

export type MockFault =
  /** Commit succeeds, response is 503 EXECUTION_UNKNOWN. */
  | 'confirm_unknown_after_commit'
  /** Commit succeeds, client sees a timeout. */
  | 'confirm_timeout_after_commit'
  /** 429 BUSY before commit. */
  | 'confirm_busy'
  /** 503 DEPENDENCY_UNAVAILABLE on chat. */
  | 'chat_unavailable';

export interface MockControls {
  /** Local-only reset of the in-browser mock (there is no public reset endpoint). */
  reset(): void;
  setNextFault(fault: MockFault | null): void;
  readonly nextFault: MockFault | null;
  /** Move the simulated clock forward, e.g. to demonstrate plan expiry. */
  advanceClock(ms: number): void;
}

export interface MockClientOptions {
  clock: Clock & { advance?(ms: number): void; reset?(): void };
  latencyMs?: number;
}

type ScenarioName = 'deposit' | 'payment';

interface Scenario {
  baseVersion: number;
  plan: FinancialPlan;
  confirm: ConfirmResponse;
  tools: ToolTraceEntry[];
  reply: string;
}

const SCENARIOS: Record<ScenarioName, Scenario> = {
  deposit: {
    baseVersion: fixtures.plan.base_state_version,
    plan: fixtures.plan,
    confirm: fixtures.confirm,
    tools: fixtures.chat.tool_trace,
    reply: fixtures.chat.reply,
  },
  payment: {
    baseVersion: fixtures.paymentPlan.base_state_version,
    plan: fixtures.paymentPlan,
    confirm: fixtures.paymentConfirm,
    tools: [
      { name: 'get_financial_benefits', status: 'success' },
      { name: 'recommend_payment', status: 'success' },
      { name: 'create_financial_plan', status: 'success' },
    ],
    reply: `建議使用 Mock Card A。${fixtures.paymentPlan.reasoning.join('；')}。請檢視方案後確認。`,
  },
};

const PLAN_TTL_MS = 10 * 60 * 1000;
const PAYMENT_INTENT = /耳機|刷卡|哪張卡|信用卡|回饋|買|購/;
const DEPOSIT_INTENT = /利息|利率|存款|定存|搬移|生活流動/;

interface StoredPlan {
  plan: FinancialPlan;
  scenario: ScenarioName;
}

interface StoredChat {
  message: string;
  expectedVersion: number;
  response: ChatResponse;
}

export function createMockClient(options: MockClientOptions): FinFlowApi & { controls: MockControls } {
  const { clock } = options;
  const latencyMs = options.latencyMs ?? 350;

  let dashboard: DashboardResponse;
  let plans: Map<string, StoredPlan>;
  let chats: Map<string, StoredChat>;
  let planCounter: Record<ScenarioName, number>;
  let fault: MockFault | null = null;
  let requestSeq = 0;

  function init() {
    dashboard = cloneFixture(fixtures.dashboard);
    plans = new Map();
    chats = new Map();
    planCounter = { deposit: 0, payment: 0 };
  }
  init();

  const delay = () => (latencyMs > 0 ? new Promise((r) => setTimeout(r, latencyMs)) : Promise.resolve());
  const iso = (ms: number) => new Date(ms).toISOString().replace(/\.\d{3}Z$/, 'Z');
  const fail = (status: number, code: string, message: string, retryable = false) =>
    new ApiError(status, { code, message, request_id: `mock-request-${++requestSeq}`, retryable });
  const takeFault = (...accepted: MockFault[]): MockFault | null => {
    if (fault && accepted.includes(fault)) {
      const f = fault;
      fault = null;
      return f;
    }
    return null;
  };

  const state = () => dashboard.state;

  /** Derived status: pending plans past expires_at read as expired (persisted). */
  function effective(stored: StoredPlan): FinancialPlan {
    const p = stored.plan;
    if (p.status === 'pending_confirmation' && clock.now() >= Date.parse(p.expires_at)) {
      stored.plan = { ...p, status: 'expired' };
    }
    return cloneFixture(stored.plan);
  }

  function lookup(planId: string): StoredPlan {
    const stored = plans.get(planId);
    if (!stored) throw fail(404, 'PLAN_NOT_FOUND', '找不到此方案');
    return stored;
  }

  function newPlan(name: ScenarioName, intent: string): FinancialPlan {
    const scenario = SCENARIOS[name];
    planCounter[name] += 1;
    const n = planCounter[name];
    const now = clock.now();
    const plan: FinancialPlan = {
      ...cloneFixture(scenario.plan),
      plan_id: n === 1 ? scenario.plan.plan_id : `${scenario.plan.plan_id}-r${n}`,
      user_intent: intent,
      created_at: iso(now),
      expires_at: iso(now + PLAN_TTL_MS),
      status: 'pending_confirmation',
      execution: null,
    };
    plans.set(plan.plan_id, { plan, scenario: name });
    return cloneFixture(plan);
  }

  function respondChat(message: string): ChatResponse {
    const version = state().state_version;
    const base = { mode: 'fallback_demo' as const, state_version: version, demo_epoch: state().demo_epoch };
    const wantsPayment = PAYMENT_INTENT.test(message);
    const wantsDeposit = !wantsPayment && DEPOSIT_INTENT.test(message);

    if (wantsDeposit) {
      if (version === SCENARIOS.deposit.baseVersion) {
        return { ...base, reply: SCENARIOS.deposit.reply, plan: newPlan('deposit', message), tool_trace: SCENARIOS.deposit.tools };
      }
      return {
        ...base,
        reply: '（示範腳本）目前沒有更高收益的調整，不提供方案。',
        plan: null,
        tool_trace: [
          { name: 'get_accounts', status: 'success' },
          { name: 'optimize_deposits', status: 'success' },
        ],
      };
    }
    if (wantsPayment) {
      if (version === SCENARIOS.payment.baseVersion) {
        return { ...base, reply: SCENARIOS.payment.reply, plan: newPlan('payment', message), tool_trace: SCENARIOS.payment.tools };
      }
      return {
        ...base,
        reply:
          version < SCENARIOS.payment.baseVersion
            ? '（示範腳本）請先完成存款方案，再進行刷卡推薦。'
            : '（示範腳本）刷卡方案已執行，可在「交易紀錄」查看。',
        plan: null,
        tool_trace: [{ name: 'get_financial_benefits', status: 'success' }],
      };
    }
    return {
      ...base,
      reply: '可協助：提高存款利息、刷卡推薦。例如：「提高利息，保留兩萬元生活流動資金」。',
      plan: null,
      tool_trace: [],
    };
  }

  const api: FinFlowApi = {
    async getDashboard() {
      await delay();
      return cloneFixture(dashboard);
    },
    async getAccounts() {
      await delay();
      const s = state();
      return cloneFixture({ accounts: s.accounts, state_version: s.state_version, demo_epoch: s.demo_epoch });
    },
    async getVirtualAccounts() {
      await delay();
      const s = state();
      return cloneFixture({
        virtual_accounts: s.virtual_accounts,
        allocations: s.allocations,
        state_version: s.state_version,
        demo_epoch: s.demo_epoch,
      });
    },
    async getTransactions() {
      await delay();
      const s = state();
      return cloneFixture({ transactions: s.transactions.slice(-50), state_version: s.state_version, demo_epoch: s.demo_epoch });
    },
    async getBenefits() {
      await delay();
      const s = state();
      return cloneFixture({ benefits: s.benefits, state_version: s.state_version, demo_epoch: s.demo_epoch });
    },

    async chat(req) {
      await delay();
      const message = typeof req.message === 'string' ? req.message.trim() : '';
      if (!message) throw fail(400, 'VALIDATION_ERROR', '請輸入訊息');
      if (takeFault('chat_unavailable')) throw fail(503, 'DEPENDENCY_UNAVAILABLE', 'AI 服務暫時無法使用', true);
      if (req.demo_epoch !== state().demo_epoch) throw fail(409, 'DEMO_RESET', 'Demo 已重置，請重新整理');

      const previous = chats.get(req.client_request_id);
      if (previous) {
        if (previous.message === message && previous.expectedVersion === req.expected_state_version) {
          return cloneFixture(previous.response);
        }
        throw fail(409, 'REQUEST_ID_REUSED', '同一請求編號對應不同內容');
      }
      if (req.expected_state_version !== state().state_version) {
        throw fail(409, 'STALE_STATE', '狀態已更新，請重新整理後再提問');
      }
      const response = respondChat(message);
      chats.set(req.client_request_id, { message, expectedVersion: req.expected_state_version, response });
      return cloneFixture(response);
    },

    async getPlan(planId) {
      await delay();
      return effective(lookup(planId));
    },

    async confirmPlan(planId, req, idempotencyKey) {
      await delay();
      if (!IDEMPOTENCY_KEY_PATTERN.test(idempotencyKey ?? '')) {
        throw fail(400, 'VALIDATION_ERROR', 'Idempotency-Key 缺漏或格式不正確');
      }
      if (req.approved !== true) throw fail(400, 'VALIDATION_ERROR', '必須明確同意 (approved=true)');
      const stored = lookup(planId);
      const plan = effective(stored);

      if (plan.status === 'executed' && plan.execution) {
        if (plan.execution.idempotency_key === idempotencyKey) {
          // Idempotent replay: original receipt + current dashboard.
          return { plan, receipt: cloneFixture(plan.execution), dashboard: cloneFixture(dashboard) };
        }
        throw fail(409, 'PLAN_ALREADY_EXECUTED', '此方案已執行過');
      }
      if (plan.demo_epoch !== state().demo_epoch || req.demo_epoch !== state().demo_epoch) {
        throw fail(409, 'DEMO_RESET', 'Demo 已重置，請重新規劃');
      }
      if (plan.status === 'expired') throw fail(410, 'PLAN_EXPIRED', '方案已過期，請重新規劃');
      if (plan.status !== 'pending_confirmation') throw fail(409, 'PLAN_NOT_CONFIRMABLE', '此方案目前無法確認');
      if (req.expected_state_version !== plan.base_state_version || state().state_version !== plan.base_state_version) {
        throw fail(409, 'STALE_STATE', '狀態已更新，請重新規劃');
      }
      if (takeFault('confirm_busy')) throw fail(429, 'BUSY', '系統忙碌中，請稍後以同一確認重試', true);

      // Atomic "commit": snapshot + executed plan + receipt replaced together from fixtures.
      const template = SCENARIOS[stored.scenario].confirm;
      const receipt: ExecutionReceipt = {
        ...cloneFixture(template.receipt),
        plan_id: plan.plan_id,
        idempotency_key: idempotencyKey,
        executed_at: iso(clock.now()),
      };
      stored.plan = { ...plan, status: 'executed', execution: receipt };
      dashboard = cloneFixture(template.dashboard);

      const f = takeFault('confirm_unknown_after_commit', 'confirm_timeout_after_commit');
      if (f === 'confirm_unknown_after_commit') {
        throw fail(503, 'EXECUTION_UNKNOWN', '執行結果未知，請以同一確認查詢', true);
      }
      if (f === 'confirm_timeout_after_commit') {
        throw clientError(CLIENT_ERROR_CODES.TIMEOUT, '伺服器回應逾時，結果尚未確定');
      }
      return { plan: cloneFixture(stored.plan), receipt: cloneFixture(receipt), dashboard: cloneFixture(dashboard) };
    },

    async cancelPlan(planId) {
      await delay();
      const stored = lookup(planId);
      const plan = effective(stored);
      if (plan.status === 'cancelled') return plan;
      if (plan.status === 'executed') throw fail(409, 'PLAN_ALREADY_EXECUTED', '已執行的方案無法取消');
      if (plan.status === 'expired') throw fail(410, 'PLAN_EXPIRED', '方案已過期');
      if (plan.status !== 'pending_confirmation') throw fail(409, 'PLAN_NOT_CONFIRMABLE', '此方案目前無法取消');
      if (plan.demo_epoch !== state().demo_epoch) throw fail(409, 'DEMO_RESET', 'Demo 已重置');
      stored.plan = { ...plan, status: 'cancelled' };
      return cloneFixture(stored.plan);
    },
  };

  const controls: MockControls = {
    reset() {
      init();
      fault = null;
      clock.reset?.();
    },
    setNextFault(next) {
      fault = next;
    },
    get nextFault() {
      return fault;
    },
    advanceClock(ms) {
      clock.advance?.(ms);
    },
  };

  return { ...api, controls };
}
