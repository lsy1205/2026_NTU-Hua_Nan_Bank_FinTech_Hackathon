import { describe, expect, it, vi } from 'vitest';
import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { ApiError } from '../../services/errors';
import { IDEMPOTENCY_KEY_PATTERN } from '../../services/ids';
import { cloneFixture, fixtures } from '../../mocks/fixtures';
import { fakeApi, frozenClock, renderWithServices } from '../../test/harness';
import type { FinancialPlan } from '../../types';
import { PlanCard, confirmBlockReason } from './PlanCard';

const plan = () => cloneFixture(fixtures.plan);
const v0 = { state_version: 0, demo_epoch: 'demo-001' };

describe('confirmBlockReason (status dominates confirm enabled)', () => {
  const now = Date.parse('2026-12-04T06:05:00Z');
  it('pending + unexpired + matching version/epoch → enabled', () => {
    expect(confirmBlockReason(plan(), now, v0)).toBeNull();
  });
  it.each(['executed', 'cancelled', 'failed', 'expired', 'draft', 'confirmed'] as const)('status %s → blocked', (status) => {
    expect(confirmBlockReason({ ...plan(), status }, now, v0)).toBe('not_pending');
  });
  it('expired at exactly expires_at', () => {
    expect(confirmBlockReason(plan(), Date.parse('2026-12-04T06:10:00Z'), v0)).toBe('expired');
  });
  it('stale version / different epoch', () => {
    expect(confirmBlockReason(plan(), now, { state_version: 1, demo_epoch: 'demo-001' })).toBe('stale');
    expect(confirmBlockReason(plan(), now, { state_version: 0, demo_epoch: 'demo-002' })).toBe('epoch');
  });
});

async function openAndApprove(user: ReturnType<typeof userEvent.setup>) {
  await user.click(await screen.findByRole('button', { name: '檢視並確認' }));
  const dialog = screen.getByRole('dialog');
  const confirmBtn = within(dialog).getByRole('button', { name: '確認執行' });
  expect(confirmBtn).toBeDisabled(); // explicit acknowledgement first
  for (const box of within(dialog).getAllByRole('checkbox')) await user.click(box);
  expect(confirmBtn).toBeEnabled();
  return confirmBtn;
}

describe('PlanCard', () => {
  it('lists action, fee, benefit, assumptions, expiry and mode', async () => {
    const api = fakeApi();
    renderWithServices(<PlanCard plan={plan()} onConfirmed={vi.fn(async () => {})} />, { api });
    const actions = await screen.findByTestId('plan-actions');
    expect(actions).toHaveTextContent('從 Mock Account A 轉 NT$30,000 到 Mock Account C');
    expect(actions).toHaveTextContent('使用 1 次免費跨行轉帳');
    expect(screen.getByTestId('plan-benefits')).toHaveTextContent('預估每年多賺');
    expect(screen.getByTestId('net-benefit')).toHaveTextContent('+NT$600');
    expect(screen.getByText('NT$2,700')).toBeInTheDocument();
    expect(screen.getByText('NT$3,300')).toBeInTheDocument();
    expect(screen.getByText(/365 天單利/)).toBeInTheDocument();
    expect(screen.getByTestId('plan-expiry')).toHaveTextContent('剩餘 10:00');
    expect(screen.getByTestId('plan-expiry')).toHaveTextContent('示範時間');
    expect(screen.getAllByText('示範腳本（非即時 AI）').length).toBeGreaterThan(0);
  });

  it('expired plan cannot be confirmed', async () => {
    const api = fakeApi();
    renderWithServices(<PlanCard plan={plan()} onConfirmed={vi.fn()} />, { api, clock: frozenClock('2026-12-04T06:10:01Z') });
    expect(await screen.findByText(/方案已過期/)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: '檢視並確認' })).toBeDisabled();
  });

  it('stale plan (snapshot already v1) cannot be confirmed', async () => {
    const api = fakeApi(fixtures.confirm.dashboard);
    renderWithServices(<PlanCard plan={plan()} onConfirmed={vi.fn()} />, { api });
    expect(await screen.findByText(/帳戶已有變動/)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: '檢視並確認' })).toBeDisabled();
  });

  it('double-click sends exactly one confirm with one valid key, then awaits onConfirmed', async () => {
    const user = userEvent.setup();
    const api = fakeApi();
    let resolve!: (v: unknown) => void;
    api.confirmPlan.mockImplementation(() => new Promise((r) => (resolve = r)));
    const onConfirmed = vi.fn(async () => {});
    renderWithServices(<PlanCard plan={plan()} onConfirmed={onConfirmed} />, { api });

    const btn = await openAndApprove(user);
    await user.click(btn);
    await user.click(btn);
    expect(api.confirmPlan).toHaveBeenCalledTimes(1);
    const [planId, body, key] = api.confirmPlan.mock.calls[0];
    expect(planId).toBe('plan-deposit-001');
    expect(body).toEqual({ approved: true, expected_state_version: 0, demo_epoch: 'demo-001' });
    expect(key).toMatch(IDEMPOTENCY_KEY_PATTERN);

    resolve(cloneFixture(fixtures.confirm));
    await waitFor(() => expect(onConfirmed).toHaveBeenCalledTimes(1));
    expect(await screen.findByTestId('receipt')).toHaveTextContent(fixtures.confirm.receipt.receipt_id);
  });

  it('503 unknown → reads plan; still pending → retry reuses the SAME key', async () => {
    const user = userEvent.setup();
    const api = fakeApi();
    api.confirmPlan
      .mockRejectedValueOnce(new ApiError(503, { code: 'EXECUTION_UNKNOWN', message: '執行結果未知', request_id: 'r', retryable: true }))
      .mockResolvedValueOnce(cloneFixture(fixtures.confirm));
    api.getPlan.mockResolvedValueOnce(plan());
    const onConfirmed = vi.fn(async () => {});
    renderWithServices(<PlanCard plan={plan()} onConfirmed={onConfirmed} />, { api });

    await user.click(await openAndApprove(user));
    await user.click(await screen.findByRole('button', { name: '重試（不會重複扣款）' }));
    await waitFor(() => expect(onConfirmed).toHaveBeenCalledTimes(1));
    expect(api.getPlan).toHaveBeenCalledWith('plan-deposit-001');
    expect(api.confirmPlan).toHaveBeenCalledTimes(2);
    expect(api.confirmPlan.mock.calls[1][2]).toBe(api.confirmPlan.mock.calls[0][2]);
  });

  it('timeout but committed → GET shows executed with our key → success without re-sending', async () => {
    const user = userEvent.setup();
    const api = fakeApi();
    let sentKey = '';
    api.confirmPlan.mockImplementationOnce(async (_id: string, _b: unknown, key: string) => {
      sentKey = key;
      throw new ApiError(0, { code: 'CLIENT_TIMEOUT', message: 'timeout', request_id: 'client', retryable: true });
    });
    api.getPlan.mockImplementationOnce(async (): Promise<FinancialPlan> => ({
      ...plan(),
      status: 'executed',
      execution: { ...fixtures.confirm.receipt, idempotency_key: sentKey },
    }));
    const onConfirmed = vi.fn(async () => {});
    renderWithServices(<PlanCard plan={plan()} onConfirmed={onConfirmed} />, { api });

    await user.click(await openAndApprove(user));
    await waitFor(() => expect(onConfirmed).toHaveBeenCalledTimes(1));
    expect(api.confirmPlan).toHaveBeenCalledTimes(1);
  });

  it('409 stale on confirm shows message and refresh action; key is discarded', async () => {
    const user = userEvent.setup();
    const api = fakeApi();
    api.confirmPlan.mockRejectedValueOnce(new ApiError(409, fixtures.error.error));
    renderWithServices(<PlanCard plan={plan()} onConfirmed={vi.fn()} />, { api });
    await user.click(await openAndApprove(user));
    expect(await screen.findByText('狀態已更新，請重新規劃')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: '重新整理' })).toBeInTheDocument();
  });

  it('cancel calls cancelPlan only and shows the cancelled state', async () => {
    const user = userEvent.setup();
    const api = fakeApi();
    api.cancelPlan.mockResolvedValueOnce(cloneFixture(fixtures.cancel));
    renderWithServices(<PlanCard plan={plan()} onConfirmed={vi.fn()} />, { api });
    await user.click(await screen.findByRole('button', { name: '取消' }));
    expect(await screen.findByText('已取消，帳戶未變動。')).toBeInTheDocument();
    expect(api.confirmPlan).not.toHaveBeenCalled();
    expect(screen.queryByRole('button', { name: '檢視並確認' })).not.toBeInTheDocument();
  });

  it('payment plan shows card comparison from reasoning (A NT$60 vs B cap NT$10)', async () => {
    const api = fakeApi(fixtures.confirm.dashboard);
    renderWithServices(<PlanCard plan={cloneFixture(fixtures.paymentPlan)} onConfirmed={vi.fn()} />, { api });
    const cmp = await screen.findByTestId('payment-comparison');
    expect(cmp).toHaveTextContent('建議使用 Mock Card A，預估回饋 NT$60');
    expect(cmp).toHaveTextContent('B 剩餘上限僅 NT$10');
    expect(cmp).toHaveTextContent('5%');
  });
});
