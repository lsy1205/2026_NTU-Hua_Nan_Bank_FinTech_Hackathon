import { useId, useState, type FormEvent } from 'react';
import type { FinancialState } from '../../../types';
import { useServices } from '../../../hooks/useServices';
import { Amount, Button } from '../../shared';
import {
  EXPENSE_CATEGORIES,
  INCOME_CATEGORIES,
  METHOD_LABEL,
  monthTotals,
  parseAmountToMinor,
  quickItems,
  sortEntries,
  taipeiDate,
  type LedgerEntry,
  type LedgerKind,
  type PaymentMethod,
  type QuickItem,
} from './ledgerModel';
import { useLedger } from './useLedger';

const inputCls =
  'w-full rounded-md border border-slate-300 px-2 py-2 text-base focus:outline-none focus-visible:ring-2 focus-visible:ring-emerald-600 md:text-sm';

const METHODS: PaymentMethod[] = ['cash', 'account', 'card'];

type Notice = { kind: 'added' | 'removed'; entry: LedgerEntry } | null;

/**
 * 記帳：手動記錄收支。只存在這台裝置的瀏覽器；只有「現金」會改變錢包現金，
 * 銀行帳戶／信用卡的紀錄不影響帳戶餘額與預算。
 */
export function LedgerView({ state }: { state: FinancialState }) {
  const { clock } = useServices();
  const ledger = useLedger();
  const { data, persisted } = ledger;
  const prefs = data.prefs;

  const today = taipeiDate(clock.now());
  const [kind, setKind] = useState<LedgerKind>('expense');
  const [method, setMethod] = useState<PaymentMethod>(prefs.method);
  const [amount, setAmount] = useState('');
  const [date, setDate] = useState(today);
  const [category, setCategory] = useState(EXPENSE_CATEGORIES.includes(prefs.category) ? prefs.category : EXPENSE_CATEGORIES[0]);
  const [purpose, setPurpose] = useState<string>(prefs.virtual_account_id ?? '');
  const [note, setNote] = useState('');
  const [formError, setFormError] = useState<string | null>(null);
  const [month, setMonth] = useState(today.slice(0, 7));
  const [notice, setNotice] = useState<Notice>(null);
  const [confirmClear, setConfirmClear] = useState(false);
  const ids = { amount: useId(), date: useId(), category: useId(), purpose: useId(), note: useId(), month: useId() };

  const categories = kind === 'expense' ? EXPENSE_CATEGORIES : INCOME_CATEGORIES;
  const purposeName = new Map(state.virtual_accounts.map((v) => [v.virtual_account_id, v.name]));
  const totals = monthTotals(data.entries, month);
  const shown = sortEntries(data.entries.filter((e) => e.date.startsWith(month)));
  const quick = quickItems(data.entries);

  const switchKind = (k: LedgerKind) => {
    setKind(k);
    setCategory(k === 'expense' ? (EXPENSE_CATEGORIES.includes(prefs.category) ? prefs.category : EXPENSE_CATEGORIES[0]) : INCOME_CATEGORIES[0]);
    if (k === 'income') {
      setPurpose('');
      if (method === 'card') setMethod('account');
    }
  };

  const record = (entry: Omit<LedgerEntry, 'id' | 'created_at'>) => {
    const saved = ledger.add(entry);
    if (entry.kind === 'expense') {
      ledger.setPrefs({ method: entry.method, category: entry.category, virtual_account_id: entry.virtual_account_id });
    }
    setMonth(entry.date.slice(0, 7));
    setNotice({ kind: 'added', entry: saved });
  };

  const onSubmit = (e: FormEvent) => {
    e.preventDefault();
    const minor = parseAmountToMinor(amount);
    if (minor === null) {
      setFormError('請輸入有效金額（大於 0，最多兩位小數）');
      return;
    }
    if (!/^\d{4}-\d{2}-\d{2}$/.test(date)) {
      setFormError('請選擇日期');
      return;
    }
    record({
      date,
      kind,
      method,
      amount_minor: minor,
      category,
      virtual_account_id: kind === 'expense' && purpose ? purpose : null,
      note: note.trim().slice(0, 100),
    });
    setAmount('');
    setNote('');
    setFormError(null);
  };

  const quickAdd = (item: QuickItem) =>
    record({
      date: today,
      kind: 'expense',
      method: item.method,
      amount_minor: item.amount_minor,
      category: item.category,
      virtual_account_id: prefs.virtual_account_id,
      note: item.note,
    });

  const undoNotice = () => {
    if (!notice) return;
    if (notice.kind === 'added') ledger.remove(notice.entry.id);
    else ledger.restore(notice.entry);
    setNotice(null);
  };

  return (
    <div className="space-y-4" data-testid="ledger">
      <p className="rounded-md bg-sky-50 p-2 text-xs text-sky-900">
        記帳紀錄僅存於此瀏覽器。「現金」會更新錢包現金；銀行帳戶與信用卡的紀錄不影響帳戶餘額與預算。
        {!persisted && ' 此瀏覽器無法儲存，重新整理後紀錄會消失。'}
      </p>

      <section aria-label="快速記帳">
        <h3 className="mb-1 text-xs text-slate-600">快速記帳（今天{purposeName.get(prefs.virtual_account_id ?? '') ? ` · ${purposeName.get(prefs.virtual_account_id ?? '')}` : ''}）</h3>
        <div className="flex flex-wrap gap-2">
          {quick.map((item) => (
            <Button
              key={`${item.label}-${item.amount_minor}-${item.method}`}
              variant="secondary"
              className="min-h-[40px]"
              aria-label={`快速記帳 ${item.label} NT$${item.amount_minor / 100} ${METHOD_LABEL[item.method]}`}
              onClick={() => quickAdd(item)}
            >
              {item.label} <Amount minor={item.amount_minor} className="text-slate-500" />
              {item.method !== 'cash' && <span className="text-[11px] text-slate-400">{METHOD_LABEL[item.method]}</span>}
            </Button>
          ))}
        </div>
      </section>

      <form onSubmit={onSubmit} className="grid gap-3 rounded-lg border border-slate-200 p-3 md:grid-cols-6" aria-label="新增一筆記帳">
        <div className="flex flex-wrap gap-3 md:col-span-6">
          <fieldset className="flex gap-1">
            <legend className="sr-only">收入或支出</legend>
            {(['expense', 'income'] as const).map((k) => (
              <button
                key={k}
                type="button"
                aria-pressed={kind === k}
                onClick={() => switchKind(k)}
                className={`min-h-[40px] rounded-md px-4 text-sm font-medium ${
                  kind === k ? (k === 'expense' ? 'bg-rose-600 text-white' : 'bg-emerald-700 text-white') : 'bg-slate-100 text-slate-700'
                }`}
              >
                {k === 'expense' ? '支出' : '收入'}
              </button>
            ))}
          </fieldset>
          <fieldset className="flex gap-1" aria-label="付款方式">
            <legend className="sr-only">付款方式</legend>
            {METHODS.filter((m) => kind === 'expense' || m !== 'card').map((m) => (
              <button
                key={m}
                type="button"
                aria-pressed={method === m}
                onClick={() => setMethod(m)}
                className={`min-h-[40px] rounded-md px-3 text-sm ${method === m ? 'bg-slate-800 text-white' : 'bg-slate-100 text-slate-700'}`}
              >
                {METHOD_LABEL[m]}
              </button>
            ))}
          </fieldset>
        </div>
        <div className="md:col-span-2">
          <label htmlFor={ids.amount} className="text-xs text-slate-600">金額（NT$）</label>
          <input id={ids.amount} className={inputCls} inputMode="decimal" placeholder="120" value={amount} onChange={(e) => setAmount(e.target.value)} />
        </div>
        <div className="md:col-span-2">
          <label htmlFor={ids.date} className="text-xs text-slate-600">日期</label>
          <input id={ids.date} type="date" className={inputCls} value={date} onChange={(e) => setDate(e.target.value)} />
        </div>
        <div className="md:col-span-2">
          <label htmlFor={ids.category} className="text-xs text-slate-600">類別</label>
          <select id={ids.category} className={inputCls} value={category} onChange={(e) => setCategory(e.target.value)}>
            {categories.map((c) => (
              <option key={c}>{c}</option>
            ))}
          </select>
        </div>
        {kind === 'expense' && (
          <div className="md:col-span-2">
            <label htmlFor={ids.purpose} className="text-xs text-slate-600">用途（選填）</label>
            <select id={ids.purpose} className={inputCls} value={purpose} onChange={(e) => setPurpose(e.target.value)}>
              <option value="">不指定</option>
              {state.virtual_accounts.map((v) => (
                <option key={v.virtual_account_id} value={v.virtual_account_id}>{v.name}</option>
              ))}
            </select>
          </div>
        )}
        <div className={kind === 'expense' ? 'md:col-span-3' : 'md:col-span-5'}>
          <label htmlFor={ids.note} className="text-xs text-slate-600">備註（選填）</label>
          <input id={ids.note} className={inputCls} maxLength={100} placeholder="例如：午餐" value={note} onChange={(e) => setNote(e.target.value)} />
        </div>
        <div className="flex items-end md:col-span-1">
          <Button type="submit" className="min-h-[40px] w-full">新增</Button>
        </div>
        {formError && (
          <p role="alert" className="text-sm text-rose-700 md:col-span-6">{formError}</p>
        )}
      </form>

      {notice && (
        <div role="status" className="flex flex-wrap items-center gap-2 rounded-md bg-slate-100 p-2 text-sm">
          {notice.kind === 'added' ? '已新增' : '已刪除'}「{notice.entry.note || notice.entry.category} <Amount minor={notice.entry.amount_minor} />」
          <Button variant="secondary" onClick={undoNotice}>復原</Button>
        </div>
      )}

      <section aria-label="本月摘要" className="space-y-2">
        <div className="flex flex-wrap items-end gap-3">
          <div>
            <label htmlFor={ids.month} className="block text-xs text-slate-600">月份</label>
            <input id={ids.month} type="month" className={inputCls} value={month} onChange={(e) => e.target.value && setMonth(e.target.value)} />
          </div>
          <div className="text-sm">
            支出{' '}
            <span data-testid="ledger-expense">
              <Amount minor={totals.expense_minor} className="font-semibold text-rose-700" />
            </span>
            <span className="text-xs text-slate-500">
              （現金 <Amount minor={totals.cash_expense_minor} />）
            </span>{' '}
            · 收入{' '}
            <span data-testid="ledger-income">
              <Amount minor={totals.income_minor} className="font-semibold text-emerald-800" />
            </span>
          </div>
        </div>
        {totals.byCategory.length > 0 && (
          <ul className="space-y-1" aria-label="各類別支出">
            {totals.byCategory.map((c) => (
              <li key={c.category} className="grid grid-cols-[5em_minmax(0,1fr)_7em] items-center gap-2 text-xs">
                <span>{c.category}</span>
                <span className="h-2 rounded bg-slate-100">
                  <span
                    className="block h-2 rounded bg-rose-400"
                    style={{ width: `${Math.max(2, Math.round((c.amount_minor / totals.expense_minor) * 100))}%` }}
                  />
                </span>
                <Amount minor={c.amount_minor} className="text-right" />
              </li>
            ))}
          </ul>
        )}
        {totals.byPurpose.size > 0 && (
          <p className="text-xs text-slate-500">
            依用途：
            {[...totals.byPurpose.entries()].map(([id, minor], i) => (
              <span key={id}>
                {i > 0 && '、'}
                {purposeName.get(id) ?? id} <Amount minor={minor} />
              </span>
            ))}
          </p>
        )}
      </section>

      {shown.length === 0 ? (
        <p className="text-sm text-slate-500" data-testid="ledger-empty">本月尚無紀錄。</p>
      ) : (
        <ul className="divide-y divide-slate-100" data-testid="ledger-list">
          {shown.map((e) => (
            <li key={e.id} className="flex items-center gap-3 py-2 text-sm">
              <span className="w-[5.5em] shrink-0 tabular-nums text-slate-500">{e.date.slice(5).replace('-', '/')}</span>
              <span className="min-w-0 flex-1">
                <span className="font-medium">{e.category}</span>
                <span className={`ml-1 rounded px-1 text-[11px] ${e.method === 'cash' ? 'bg-amber-100 text-amber-900' : 'bg-slate-100 text-slate-600'}`}>
                  {METHOD_LABEL[e.method]}
                </span>
                {e.virtual_account_id && <span className="text-xs text-slate-500"> · {purposeName.get(e.virtual_account_id) ?? e.virtual_account_id}</span>}
                {e.note && <span className="block truncate text-xs text-slate-500">{e.note}</span>}
              </span>
              <span className={`whitespace-nowrap tabular-nums ${e.kind === 'expense' ? 'text-rose-700' : 'text-emerald-800'}`}>
                {e.kind === 'expense' ? '−' : '+'}
                <Amount minor={e.amount_minor} />
              </span>
              <Button
                variant="ghost"
                aria-label={`刪除 ${e.date} ${e.category}`}
                onClick={() => {
                  const removed = ledger.remove(e.id);
                  if (removed) setNotice({ kind: 'removed', entry: removed });
                }}
              >
                刪除
              </Button>
            </li>
          ))}
        </ul>
      )}

      {data.entries.length > 0 && (
        <div className="flex justify-end">
          {confirmClear ? (
            <span className="flex items-center gap-2 text-sm">
              確定要清除全部 {data.entries.length} 筆紀錄？
              <Button
                variant="danger"
                onClick={() => {
                  ledger.clear();
                  setNotice(null);
                  setConfirmClear(false);
                }}
              >
                全部清除
              </Button>
              <Button variant="secondary" onClick={() => setConfirmClear(false)}>取消</Button>
            </span>
          ) : (
            <Button variant="ghost" onClick={() => setConfirmClear(true)}>清除全部紀錄</Button>
          )}
        </div>
      )}
    </div>
  );
}
