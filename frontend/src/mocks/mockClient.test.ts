import { beforeEach, describe, expect, it } from 'vitest';
import { createSimulatedClock } from '../services/clock';
import { ApiError } from '../services/errors';
import { validate } from '../test/schemaValidator';
import type { ChatRequest } from '../types';
import { fixtures } from './fixtures';
import { createMockClient } from './mockClient';

const DEPOSIT_Q = '提高利息，保留兩萬元生活流動資金';
const PAYMENT_Q = '買三千元耳機應用哪張卡？';

let fakeNow = 0;
function setup() {
  fakeNow = 0;
  const clock = createSimulatedClock(Date.parse('2026-12-04T06:00:00Z'), () => fakeNow);
  return createMockClient({ clock, latencyMs: 0 });
}
type Mock = ReturnType<typeof setup>;

const chatReq = (message: string, id: string, version: number): ChatRequest => ({
  message,
  client_request_id: id,
  expected_state_version: version,
  demo_epoch: 'demo-001',
});
const confirmReq = (version: number) => ({ approved: true as const, expected_state_version: version, demo_epoch: 'demo-001' });

async function expectApiError(p: Promise<unknown>, status: number, code: string) {
  const err = await p.then(
    () => null,
    (e: unknown) => e,
  );
  expect(err).toBeInstanceOf(ApiError);
  expect((err as ApiError).status).toBe(status);
  expect((err as ApiError).code).toBe(code);
}

let api: Mock;
beforeEach(() => {
  api = setup();
});

describe('mock adapter — reads', () => {
  it('serves canonical v0 snapshot and per-endpoint views that match fixtures', async () => {
    expect(await api.getDashboard()).toEqual(fixtures.dashboard);
    expect(await api.getAccounts()).toEqual(fixtures.accounts);
    expect(await api.getVirtualAccounts()).toEqual(fixtures.virtualAccounts);
    expect(await api.getTransactions()).toEqual(fixtures.transactions);
    expect(await api.getBenefits()).toEqual(fixtures.benefits);
  });
});

describe('mock adapter — deposit vertical slice', () => {
  it('chat creates a schema-valid pending plan without touching state', async () => {
    const res = await api.chat(chatReq(DEPOSIT_Q, 'chat-deposit-001', 0));
    expect(validate('ChatResponse', res)).toEqual([]);
    expect(res.mode).toBe('fallback_demo');
    expect(res.plan?.status).toBe('pending_confirmation');
    expect(res.plan?.expected_benefits.net_benefit_minor).toBe(60_000);
    expect(Date.parse(res.plan!.expires_at) - Date.parse(res.plan!.created_at)).toBe(600_000);
    expect(await api.getDashboard()).toEqual(fixtures.dashboard); // unconfirmed → cash unchanged
  });

  it('same client_request_id + same payload replays; different payload → 409 REQUEST_ID_REUSED', async () => {
    const a = await api.chat(chatReq(DEPOSIT_Q, 'chat-x-001', 0));
    const b = await api.chat(chatReq(DEPOSIT_Q, 'chat-x-001', 0));
    expect(b.plan?.plan_id).toBe(a.plan?.plan_id);
    await expectApiError(api.chat(chatReq(PAYMENT_Q, 'chat-x-001', 0)), 409, 'REQUEST_ID_REUSED');
  });

  it('confirm → v1 snapshot from confirm.json; same key replays the same receipt only once', async () => {
    const { plan } = await api.chat(chatReq(DEPOSIT_Q, 'chat-1', 0));
    const first = await api.confirmPlan(plan!.plan_id, confirmReq(0), 'key-deposit-0001');
    expect(validate('ConfirmResponse', first)).toEqual([]);
    expect(first.plan.status).toBe('executed');
    expect(first.receipt.idempotency_key).toBe('key-deposit-0001');
    expect(first.dashboard).toEqual(fixtures.confirm.dashboard);
    const balances = first.dashboard.state.accounts.map((a) => a.balance_minor);
    expect(balances).toEqual([2_000_000, 8_000_000, 5_000_000]);

    const replay = await api.confirmPlan(plan!.plan_id, confirmReq(0), 'key-deposit-0001');
    expect(replay.receipt).toEqual(first.receipt);
    expect((await api.getDashboard()).state.state_version).toBe(1);
    expect((await api.getTransactions()).transactions).toHaveLength(first.dashboard.state.transactions.length);
  });

  it('T-19 different key on an executed plan → 409 PLAN_ALREADY_EXECUTED', async () => {
    const { plan } = await api.chat(chatReq(DEPOSIT_Q, 'chat-1', 0));
    await api.confirmPlan(plan!.plan_id, confirmReq(0), 'key-deposit-0001');
    await expectApiError(api.confirmPlan(plan!.plan_id, confirmReq(0), 'key-deposit-0002'), 409, 'PLAN_ALREADY_EXECUTED');
  });

  it('T-17 bad key / approved not true → 400, nothing executed', async () => {
    const { plan } = await api.chat(chatReq(DEPOSIT_Q, 'chat-1', 0));
    await expectApiError(api.confirmPlan(plan!.plan_id, confirmReq(0), ''), 400, 'VALIDATION_ERROR');
    await expectApiError(
      api.confirmPlan(plan!.plan_id, { approved: 'true' as unknown as true, expected_state_version: 0, demo_epoch: 'demo-001' }, 'key-deposit-0001'),
      400,
      'VALIDATION_ERROR',
    );
    expect((await api.getDashboard()).state.state_version).toBe(0);
  });

  it('T-20 stale plan → 409 STALE_STATE; expired → 410; GET shows expired', async () => {
    const r1 = await api.chat(chatReq(DEPOSIT_Q, 'chat-1', 0));
    const r2 = await api.chat(chatReq(DEPOSIT_Q, 'chat-2', 0));
    await api.confirmPlan(r1.plan!.plan_id, confirmReq(0), 'key-deposit-0001');
    await expectApiError(api.confirmPlan(r2.plan!.plan_id, confirmReq(1), 'key-deposit-0002'), 409, 'STALE_STATE');

    const api2 = setup();
    const r3 = await api2.chat(chatReq(DEPOSIT_Q, 'chat-3', 0));
    fakeNow += 600_000;
    expect((await api2.getPlan(r3.plan!.plan_id)).status).toBe('expired');
    await expectApiError(api2.confirmPlan(r3.plan!.plan_id, confirmReq(0), 'key-deposit-0003'), 410, 'PLAN_EXPIRED');
    expect((await api2.getDashboard()).state.state_version).toBe(0);
  });

  it('cancel leaves cash unchanged, is repeatable, and blocks confirm', async () => {
    const { plan } = await api.chat(chatReq(DEPOSIT_Q, 'chat-1', 0));
    const cancelled = await api.cancelPlan(plan!.plan_id, { reason: '先不調整' });
    expect(cancelled.status).toBe('cancelled');
    expect(validate('FinancialPlan', cancelled)).toEqual([]);
    expect((await api.cancelPlan(plan!.plan_id, {})).status).toBe('cancelled');
    await expectApiError(api.confirmPlan(plan!.plan_id, confirmReq(0), 'key-deposit-0001'), 409, 'PLAN_NOT_CONFIRMABLE');
    expect(await api.getDashboard()).toEqual(fixtures.dashboard);
  });

  it('unknown plan → 404', async () => {
    await expectApiError(api.getPlan('plan-nope'), 404, 'PLAN_NOT_FOUND');
  });
});

describe('mock adapter — payment after deposit (version 1 → 2)', () => {
  it('runs the second story to payment_confirm.json with both history rows kept', async () => {
    const d = await api.chat(chatReq(DEPOSIT_Q, 'chat-1', 0));
    await api.confirmPlan(d.plan!.plan_id, confirmReq(0), 'key-deposit-0001');
    const p = await api.chat(chatReq(PAYMENT_Q, 'chat-2', 1));
    expect(p.plan?.plan_type).toBe('payment_recommendation');
    const res = await api.confirmPlan(p.plan!.plan_id, confirmReq(1), 'key-payment-0001');
    expect(res.dashboard).toEqual(fixtures.paymentConfirm.dashboard);
    expect(res.dashboard.summary).toEqual({
      cash_minor: 15_000_000,
      reserved_minor: 300_000,
      spendable_minor: 14_700_000,
      liabilities_minor: 300_000,
      net_assets_minor: 14_700_000,
    });
    const kinds = (await api.getTransactions()).transactions.map((t) => t.kind);
    expect(kinds).toContain('bank_transfer');
    expect(kinds).toContain('card_purchase');
  });

  it('payment before deposit returns plan=null (no invented numbers)', async () => {
    const res = await api.chat(chatReq(PAYMENT_Q, 'chat-1', 0));
    expect(res.plan).toBeNull();
    expect(validate('ChatResponse', res)).toEqual([]);
  });

  it('ambiguous request → clarifying reply, plan=null', async () => {
    const res = await api.chat(chatReq('你好', 'chat-1', 0));
    expect(res.plan).toBeNull();
  });
});

describe('mock adapter — faults', () => {
  it('503 EXECUTION_UNKNOWN after commit: GET plan shows executed with the same key; same-key retry replays', async () => {
    const { plan } = await api.chat(chatReq(DEPOSIT_Q, 'chat-1', 0));
    api.controls.setNextFault('confirm_unknown_after_commit');
    await expectApiError(api.confirmPlan(plan!.plan_id, confirmReq(0), 'key-deposit-0001'), 503, 'EXECUTION_UNKNOWN');
    const read = await api.getPlan(plan!.plan_id);
    expect(read.status).toBe('executed');
    expect(read.execution?.idempotency_key).toBe('key-deposit-0001');
    const replay = await api.confirmPlan(plan!.plan_id, confirmReq(0), 'key-deposit-0001');
    expect(replay.receipt.receipt_id).toBe(read.execution?.receipt_id);
    expect((await api.getDashboard()).state.state_version).toBe(1);
  });

  it('429 BUSY does not commit', async () => {
    const { plan } = await api.chat(chatReq(DEPOSIT_Q, 'chat-1', 0));
    api.controls.setNextFault('confirm_busy');
    await expectApiError(api.confirmPlan(plan!.plan_id, confirmReq(0), 'key-deposit-0001'), 429, 'BUSY');
    expect((await api.getDashboard()).state.state_version).toBe(0);
  });

  it('reset restores v0 and forgets plans', async () => {
    const { plan } = await api.chat(chatReq(DEPOSIT_Q, 'chat-1', 0));
    await api.confirmPlan(plan!.plan_id, confirmReq(0), 'key-deposit-0001');
    api.controls.reset();
    expect(await api.getDashboard()).toEqual(fixtures.dashboard);
    await expectApiError(api.getPlan(plan!.plan_id), 404, 'PLAN_NOT_FOUND');
  });
});
