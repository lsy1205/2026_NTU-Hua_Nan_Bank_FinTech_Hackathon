/**
 * T-24 (fixture mode): dashboard → chat → explicit confirm → refreshed snapshot,
 * for both stories, using the real stateful mock adapter (no optimistic math).
 */
import { describe, expect, it } from 'vitest';
import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { ServicesProvider } from '../hooks/useServices';
import { realMock } from '../test/harness';
import { App } from './App';

async function confirmVisiblePlan(user: ReturnType<typeof userEvent.setup>) {
  const cards = await screen.findAllByTestId('plan-card');
  const card = cards[cards.length - 1];
  await user.click(within(card).getByRole('button', { name: '檢視並確認' }));
  const dialog = screen.getByRole('dialog');
  for (const box of within(dialog).getAllByRole('checkbox')) await user.click(box);
  await user.click(within(dialog).getByRole('button', { name: '確認執行' }));
  await within(card).findByTestId('receipt');
}

describe('App end-to-end in fixture mode', () => {
  it('deposit then payment update both views from the authoritative snapshot', async () => {
    const user = userEvent.setup();
    const { mock, clock } = realMock();
    const { controls, ...api } = mock;
    render(
      <ServicesProvider value={{ api, clock, apiMode: 'mock', mockControls: controls }}>
        <App />
      </ServicesProvider>,
    );

    // Initial snapshot v0
    expect(await screen.findByTestId('summary-cash_minor')).toHaveTextContent('NT$150,000');
    expect(screen.getByTestId('state-version')).toHaveTextContent('初始資料');
    expect(screen.getByTestId('allocated-virtual-a')).toHaveTextContent('NT$30,000');
    expect(screen.getByTestId('allocated-virtual-b')).toHaveTextContent('NT$100,000');
    expect(screen.getByTestId('allocated-virtual-c')).toHaveTextContent('NT$20,000');
    expect(screen.getByTestId('api-mode')).toHaveTextContent('離線示範');

    // Story 1: deposit
    await user.click(screen.getByRole('button', { name: '提高利息，保留兩萬元生活流動資金' }));
    await screen.findByTestId('plan-card');
    expect(screen.getByTestId('state-version')).toHaveTextContent('初始資料'); // chat did not move state
    await confirmVisiblePlan(user);
    await waitFor(() => expect(screen.getByTestId('state-version')).toHaveTextContent('第 1 次更新'));
    // ABC unchanged
    expect(screen.getByTestId('allocated-virtual-a')).toHaveTextContent('NT$30,000');
    expect(screen.getByTestId('allocated-virtual-b')).toHaveTextContent('NT$100,000');
    expect(screen.getByTestId('allocated-virtual-c')).toHaveTextContent('NT$20,000');
    // Physical moved
    await user.click(screen.getByRole('tab', { name: '銀行帳戶' }));
    expect(screen.getByTestId('balance-account-a')).toHaveTextContent('NT$20,000');
    expect(screen.getByTestId('balance-account-b')).toHaveTextContent('NT$80,000');
    expect(screen.getByTestId('balance-account-c')).toHaveTextContent('NT$50,000');

    // Story 2: payment
    await user.type(screen.getByLabelText('輸入你的需求'), '買三千元耳機應用哪張卡？');
    await user.click(screen.getByRole('button', { name: '送出' }));
    await screen.findByTestId('payment-comparison');
    await confirmVisiblePlan(user);
    await waitFor(() => expect(screen.getByTestId('state-version')).toHaveTextContent('第 2 次更新'));
    expect(screen.getByTestId('summary-cash_minor')).toHaveTextContent('NT$150,000');
    expect(screen.getByTestId('summary-reserved_minor')).toHaveTextContent('NT$3,000');
    expect(screen.getByTestId('summary-liabilities_minor')).toHaveTextContent('NT$3,000');
    expect(screen.getByTestId('summary-net_assets_minor')).toHaveTextContent('NT$147,000');
    await user.click(screen.getByRole('tab', { name: '用途' }));
    expect(screen.getByTestId('spendable-virtual-c')).toHaveTextContent('NT$17,000');
    expect(screen.getByTestId('budget-remaining-virtual-c')).toHaveTextContent('NT$17,000');
    expect(screen.getByTestId('allocated-virtual-c')).toHaveTextContent('NT$20,000');

    // History keeps both
    await user.click(screen.getByRole('tab', { name: /交易紀錄/ }));
    const history = screen.getByTestId('history');
    expect(history).toHaveTextContent('跨行轉帳');
    expect(history).toHaveTextContent('刷卡消費');

    // The first (deposit) plan card is now stale and cannot be re-confirmed
    const firstCard = screen.getAllByTestId('plan-card')[0];
    expect(within(firstCard).queryByRole('button', { name: '檢視並確認' })).not.toBeInTheDocument();
  });
});
