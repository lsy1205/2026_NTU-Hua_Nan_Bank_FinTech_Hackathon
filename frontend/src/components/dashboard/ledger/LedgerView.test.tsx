import { describe, expect, it, vi } from 'vitest';
import { screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { cloneFixture, fixtures } from '../../../mocks/fixtures';
import { fakeApi, renderWithServices } from '../../../test/harness';
import { LedgerView } from './LedgerView';
import { LedgerProvider, useLedger } from './useLedger';
import { WalletCard } from './WalletCard';
import {
  emptyLedger,
  browserLedgerStorage,
  STORAGE_KEY,
  monthTotals,
  normalizeLedger,
  openingForCurrent,
  parseAmountToMinor,
  quickItems,
  walletBalance,
  type LedgerData,
  type LedgerEntry,
  type LedgerStorage,
} from './ledgerModel';

function memoryStorage(initial: LedgerData = emptyLedger()): LedgerStorage & { saved: LedgerData } {
  const s = {
    saved: initial,
    load: () => initial,
    save(data: LedgerData) {
      s.saved = data;
      return true;
    },
  };
  return s;
}

const entry = (over: Partial<LedgerEntry>): LedgerEntry => ({
  id: Math.random().toString(36),
  date: '2026-12-01',
  kind: 'expense',
  method: 'cash',
  amount_minor: 1_000,
  category: '餐飲',
  virtual_account_id: null,
  note: '',
  created_at: '2026-12-04T06:00:00Z',
  ...over,
});

function renderLedger(storage = memoryStorage()) {
  const api = fakeApi();
  const state = cloneFixture(fixtures.dashboard.state);
  const onRecord = vi.fn();
  renderWithServices(
    <LedgerProvider storage={storage}>
      <WalletCard onRecord={onRecord} />
      <LedgerView state={state} />
    </LedgerProvider>,
    { api, withState: false },
  );
  return { api, state, storage, onRecord };
}

describe('ledger model', () => {
  it('keeps each signed-in account separate from other and legacy records', () => {
    const keys = [STORAGE_KEY, `${STORAGE_KEY}:cognito-a`, `${STORAGE_KEY}:cognito-b`];
    const owned = { ...emptyLedger(), entries: [entry({ note: 'isolated entry' })] };
    function Count({ owner }: { owner: string }) {
      const { data } = useLedger();
      return <span>{owner} entries {data.entries.length}</span>;
    }
    try {
      browserLedgerStorage().save(owned);
      browserLedgerStorage(keys[1], null).save(owned);
      renderWithServices(<>
        <LedgerProvider ownerId="cognito-a"><Count owner="A" /></LedgerProvider>
        <LedgerProvider ownerId="cognito-b"><Count owner="B" /></LedgerProvider>
      </>, { api: fakeApi(), withState: false });
      expect(screen.getByText('A entries 1')).toBeInTheDocument();
      expect(screen.getByText('B entries 0')).toBeInTheDocument();
    } finally {
      keys.forEach((key) => globalThis.localStorage.removeItem(key));
    }
  });

  it.each([
    ['120', 12_000],
    ['1,280', 128_000],
    ['99.5', 9_950],
    ['0.07', 7],
    ['NT$45', 4_500],
  ])('parseAmountToMinor %s → %i', (input, minor) => expect(parseAmountToMinor(input)).toBe(minor));
  it.each(['', '0', '-5', 'abc', '1.234', '1e3'])('rejects %s', (input) => expect(parseAmountToMinor(input)).toBeNull());
  it('allows zero for wallet amount only when asked', () => expect(parseAmountToMinor('0', { allowZero: true })).toBe(0));

  it('wallet moves only with cash entries', () => {
    const data: LedgerData = {
      ...emptyLedger(),
      wallet_opening_minor: 200_000,
      entries: [
        entry({ amount_minor: 12_000 }),
        entry({ method: 'account', amount_minor: 99_900 }),
        entry({ method: 'card', amount_minor: 50_000 }),
        entry({ kind: 'income', amount_minor: 3_000 }),
      ],
    };
    expect(walletBalance(data)).toBe(191_000);
    expect(walletBalance(emptyLedger())).toBeNull();
  });

  it('setting the current wallet keeps history consistent', () => {
    const entries = [entry({ amount_minor: 12_000 }), entry({ kind: 'income', amount_minor: 2_000 })];
    const opening = openingForCurrent(entries, 50_000);
    expect(walletBalance({ ...emptyLedger(), entries, wallet_opening_minor: opening })).toBe(50_000);
  });

  it('month totals split cash expense', () => {
    const t = monthTotals(
      [entry({ amount_minor: 12_000, virtual_account_id: 'virtual-a' }), entry({ method: 'card', amount_minor: 3_000, category: '購物' }), entry({ date: '2026-11-30', amount_minor: 99_900 })],
      '2026-12',
    );
    expect(t.expense_minor).toBe(15_000);
    expect(t.cash_expense_minor).toBe(12_000);
    expect(t.byPurpose.get('virtual-a')).toBe(12_000);
  });

  it('quick items prefer frequent entries, then defaults', () => {
    const items = quickItems([entry({ note: '便當', amount_minor: 9_000 }), entry({ note: '便當', amount_minor: 9_000 }), entry({ note: '一次', amount_minor: 1 })]);
    expect(items[0]).toMatchObject({ label: '便當', amount_minor: 9_000 });
    expect(items).toHaveLength(4);
    expect(items.some((i) => i.label === '一次')).toBe(false);
  });

  it('migrates v1 arrays: entries without method become non-cash notes', () => {
    const { method: _m, ...legacy } = entry({ amount_minor: 5_000 });
    const data = normalizeLedger([legacy, { bad: true }]);
    expect(data.entries).toHaveLength(1);
    expect(data.entries[0].method).toBe('account');
    expect(data.wallet_opening_minor).toBeNull();
  });
});

describe('ledger UI', () => {
  it('cash expense lowers the wallet; account expense does not; no API calls, no state change', async () => {
    const user = userEvent.setup();
    const { api, state, storage } = renderLedger();

    await user.click(screen.getByRole('button', { name: '設定金額' }));
    await user.type(screen.getByLabelText('目前錢包金額（NT$）'), '2000');
    await user.click(screen.getByRole('button', { name: '儲存' }));
    expect(screen.getByTestId('wallet-balance')).toHaveTextContent('NT$2,000');

    await user.type(screen.getByLabelText('金額（NT$）'), '120');
    await user.type(screen.getByLabelText('備註（選填）'), '<b>午餐</b>');
    await user.click(screen.getByRole('button', { name: '新增' }));
    expect(screen.getByTestId('wallet-balance')).toHaveTextContent('NT$1,880');
    expect(screen.getByTestId('ledger-list')).toHaveTextContent('<b>午餐</b>'); // plain text

    await user.click(within(screen.getByRole('group', { name: '付款方式' })).getByRole('button', { name: '銀行帳戶' }));
    await user.type(screen.getByLabelText('金額（NT$）'), '500');
    await user.click(screen.getByRole('button', { name: '新增' }));
    expect(screen.getByTestId('wallet-balance')).toHaveTextContent('NT$1,880');
    expect(screen.getByTestId('ledger-expense')).toHaveTextContent('NT$620');

    expect(storage.saved.entries).toHaveLength(2);
    expect(state).toEqual(fixtures.dashboard.state);
    for (const fn of Object.values(api)) expect(fn).not.toHaveBeenCalled();
  });

  it('quick entry adds today in one click, remembers the last purpose, and can be undone', async () => {
    const user = userEvent.setup();
    const { storage } = renderLedger(memoryStorage({ ...emptyLedger(), wallet_opening_minor: 100_000 }));

    await user.selectOptions(screen.getByLabelText('用途（選填）'), 'virtual-a');
    await user.type(screen.getByLabelText('金額（NT$）'), '10');
    await user.click(screen.getByRole('button', { name: '新增' }));
    expect(storage.saved.prefs.virtual_account_id).toBe('virtual-a');

    await user.click(screen.getByRole('button', { name: /快速記帳 早餐 NT\$60 現金/ }));
    const last = storage.saved.entries[storage.saved.entries.length - 1];
    expect(last).toMatchObject({ date: '2026-12-04', amount_minor: 6_000, method: 'cash', category: '餐飲', virtual_account_id: 'virtual-a' });
    expect(screen.getByTestId('wallet-balance')).toHaveTextContent('NT$930');

    await user.click(screen.getByRole('button', { name: '復原' }));
    expect(screen.getByTestId('wallet-balance')).toHaveTextContent('NT$990');
  });

  it('delete + undo restores the wallet', async () => {
    const user = userEvent.setup();
    renderLedger(memoryStorage({ ...emptyLedger(), wallet_opening_minor: 10_000, entries: [entry({ date: '2026-12-04', amount_minor: 3_000 })] }));
    expect(screen.getByTestId('wallet-balance')).toHaveTextContent('NT$70');
    await user.click(within(screen.getByTestId('ledger-list')).getByRole('button', { name: /刪除/ }));
    expect(screen.getByTestId('wallet-balance')).toHaveTextContent('NT$100');
    await user.click(screen.getByRole('button', { name: '復原' }));
    expect(screen.getByTestId('wallet-balance')).toHaveTextContent('NT$70');
  });

  it('clearing history keeps the current wallet amount', async () => {
    const user = userEvent.setup();
    renderLedger(memoryStorage({ ...emptyLedger(), wallet_opening_minor: 10_000, entries: [entry({ date: '2026-12-04', amount_minor: 3_000 })] }));
    await user.click(screen.getByRole('button', { name: '清除全部紀錄' }));
    await user.click(screen.getByRole('button', { name: '全部清除' }));
    expect(screen.getByTestId('ledger-empty')).toBeInTheDocument();
    expect(screen.getByTestId('wallet-balance')).toHaveTextContent('NT$70');
  });

  it('rejects invalid amounts; income hides card and purpose', async () => {
    const user = userEvent.setup();
    renderLedger();
    await user.type(screen.getByLabelText('金額（NT$）'), '12.345');
    await user.click(screen.getByRole('button', { name: '新增' }));
    expect(screen.getByRole('alert')).toHaveTextContent('請輸入有效金額');

    await user.click(screen.getByRole('button', { name: '收入' }));
    expect(screen.queryByLabelText('用途（選填）')).not.toBeInTheDocument();
    expect(within(screen.getByRole('group', { name: '付款方式' })).queryByRole('button', { name: '信用卡' })).not.toBeInTheDocument();
  });

  it('wallet card "記一筆" asks to open the ledger tab', async () => {
    const user = userEvent.setup();
    const { onRecord } = renderLedger(memoryStorage({ ...emptyLedger(), wallet_opening_minor: 0 }));
    await user.click(screen.getByRole('button', { name: '記一筆' }));
    expect(onRecord).toHaveBeenCalled();
  });
});
