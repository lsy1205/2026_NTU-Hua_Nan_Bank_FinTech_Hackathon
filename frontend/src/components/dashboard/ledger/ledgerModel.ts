/**
 * Manual bookkeeping (記帳) — LOCAL ONLY.
 *
 * Entries, the wallet opening balance and input preferences live in this
 * browser's localStorage. They are NOT wire models, are never sent to the API,
 * and never change server-authoritative balances, budgets or spent amounts.
 * Only payment method "cash" moves the self-recorded wallet balance.
 * See frontend/docs/PROPOSAL_MANUAL_EXPENSE.md for bringing account/card
 * entries into accounting. Amounts are integer minor units.
 */

export type LedgerKind = 'expense' | 'income';
/** cash = 錢包現金 (self-recorded); account / card = note only until the contract supports it. */
export type PaymentMethod = 'cash' | 'account' | 'card';

export const METHOD_LABEL: Record<PaymentMethod, string> = { cash: '現金', account: '銀行帳戶', card: '信用卡' };

export interface LedgerEntry {
  id: string;
  /** Local calendar date YYYY-MM-DD (Asia/Taipei). */
  date: string;
  kind: LedgerKind;
  method: PaymentMethod;
  amount_minor: number;
  category: string;
  /** Optional purpose the user associates the entry with (display only). */
  virtual_account_id: string | null;
  note: string;
  created_at: string;
}

export interface LedgerPrefs {
  method: PaymentMethod;
  category: string;
  virtual_account_id: string | null;
}

export interface LedgerData {
  entries: LedgerEntry[];
  /** Baseline so that baseline + cash flows = wallet now; null = not set yet. May be negative after an adjustment. */
  wallet_opening_minor: number | null;
  prefs: LedgerPrefs;
}

export const EXPENSE_CATEGORIES = ['餐飲', '交通', '購物', '生活用品', '娛樂', '醫療', '繳費', '其他'];
export const INCOME_CATEGORIES = ['薪水', '獎金', '利息', '退款', '其他'];

export const DEFAULT_PREFS: LedgerPrefs = { method: 'cash', category: EXPENSE_CATEGORIES[0], virtual_account_id: null };
export const emptyLedger = (): LedgerData => ({ entries: [], wallet_opening_minor: null, prefs: { ...DEFAULT_PREFS } });

export const STORAGE_KEY = 'finflow.ledger.v2';
export const LEGACY_STORAGE_KEY = 'finflow.ledger.v1';
const MAX_MINOR = 100_000_000_00; // NT$100,000,000 sanity cap

/**
 * Parse a user-typed NT$ amount ("120", "1,280", "99.5") into integer minor units
 * using string arithmetic only (no float). Returns null if invalid or <= 0
 * (or < 0 when allowZero).
 */
export function parseAmountToMinor(input: string, { allowZero = false } = {}): number | null {
  const s = input.trim().replace(/,/g, '').replace(/^NT\$/i, '');
  const m = /^(\d{1,9})(?:\.(\d{1,2}))?$/.exec(s);
  if (!m) return null;
  const minor = Number(m[1]) * 100 + Number((m[2] ?? '').padEnd(2, '0'));
  if (!Number.isSafeInteger(minor) || minor > MAX_MINOR) return null;
  if (minor === 0 && !allowZero) return null;
  return minor;
}

export function taipeiDate(ms: number): string {
  // en-CA renders YYYY-MM-DD
  return new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Taipei', year: 'numeric', month: '2-digit', day: '2-digit' }).format(ms);
}

export function sortEntries(entries: LedgerEntry[]): LedgerEntry[] {
  return [...entries].sort((a, b) => (a.date === b.date ? b.created_at.localeCompare(a.created_at) : b.date.localeCompare(a.date)));
}

/** Net cash flow of all cash entries (income − expense). */
export function cashFlow(entries: LedgerEntry[]): number {
  return entries.reduce((sum, e) => (e.method !== 'cash' ? sum : e.kind === 'income' ? sum + e.amount_minor : sum - e.amount_minor), 0);
}

/** Baseline that makes the wallet equal `currentMinor` given existing cash entries. */
export function openingForCurrent(entries: LedgerEntry[], currentMinor: number): number {
  return currentMinor - cashFlow(entries);
}

/** Wallet = opening + cash income − cash expense. null until the opening amount is set. */
export function walletBalance(data: LedgerData): number | null {
  if (data.wallet_opening_minor === null) return null;
  return data.entries.reduce((sum, e) => {
    if (e.method !== 'cash') return sum;
    return e.kind === 'income' ? sum + e.amount_minor : sum - e.amount_minor;
  }, data.wallet_opening_minor);
}

export interface MonthTotals {
  expense_minor: number;
  income_minor: number;
  cash_expense_minor: number;
  byCategory: { category: string; amount_minor: number }[];
  byPurpose: Map<string, number>;
}

/** Totals for one month ("YYYY-MM"); display only. */
export function monthTotals(entries: LedgerEntry[], month: string): MonthTotals {
  const cat = new Map<string, number>();
  const purpose = new Map<string, number>();
  let expense = 0;
  let income = 0;
  let cashExpense = 0;
  for (const e of entries) {
    if (!e.date.startsWith(month)) continue;
    if (e.kind === 'income') {
      income += e.amount_minor;
      continue;
    }
    expense += e.amount_minor;
    if (e.method === 'cash') cashExpense += e.amount_minor;
    cat.set(e.category, (cat.get(e.category) ?? 0) + e.amount_minor);
    if (e.virtual_account_id) purpose.set(e.virtual_account_id, (purpose.get(e.virtual_account_id) ?? 0) + e.amount_minor);
  }
  return {
    expense_minor: expense,
    income_minor: income,
    cash_expense_minor: cashExpense,
    byCategory: [...cat.entries()].map(([category, amount_minor]) => ({ category, amount_minor })).sort((a, b) => b.amount_minor - a.amount_minor),
    byPurpose: purpose,
  };
}

export interface QuickItem {
  label: string;
  category: string;
  amount_minor: number;
  method: PaymentMethod;
  note: string;
}

export const DEFAULT_QUICK_ITEMS: QuickItem[] = [
  { label: '早餐', category: '餐飲', amount_minor: 6_000, method: 'cash', note: '早餐' },
  { label: '午餐', category: '餐飲', amount_minor: 12_000, method: 'cash', note: '午餐' },
  { label: '飲料', category: '餐飲', amount_minor: 5_000, method: 'cash', note: '飲料' },
  { label: '捷運', category: '交通', amount_minor: 3_000, method: 'cash', note: '捷運' },
];

/**
 * Quick-entry buttons: the user's most frequent expense combinations
 * (note/category/amount/method, used at least twice) first, then defaults.
 */
export function quickItems(entries: LedgerEntry[], limit = 4): QuickItem[] {
  const counts = new Map<string, { item: QuickItem; n: number; last: string }>();
  for (const e of entries) {
    if (e.kind !== 'expense') continue;
    const key = `${e.note}|${e.category}|${e.amount_minor}|${e.method}`;
    const prev = counts.get(key);
    const label = e.note || e.category;
    counts.set(key, {
      item: { label, category: e.category, amount_minor: e.amount_minor, method: e.method, note: e.note },
      n: (prev?.n ?? 0) + 1,
      last: prev && prev.last > e.created_at ? prev.last : e.created_at,
    });
  }
  const frequent = [...counts.values()]
    .filter((c) => c.n >= 2)
    .sort((a, b) => b.n - a.n || b.last.localeCompare(a.last))
    .map((c) => c.item);
  const result: QuickItem[] = [];
  const seen = new Set<string>();
  for (const item of [...frequent, ...DEFAULT_QUICK_ITEMS]) {
    const key = `${item.label}|${item.amount_minor}|${item.method}`;
    if (seen.has(key)) continue;
    seen.add(key);
    result.push(item);
    if (result.length === limit) break;
  }
  return result;
}

const METHODS: PaymentMethod[] = ['cash', 'account', 'card'];

function normalizeEntry(v: unknown): LedgerEntry | null {
  if (!v || typeof v !== 'object') return null;
  const e = v as Record<string, unknown>;
  const ok =
    typeof e.id === 'string' &&
    typeof e.date === 'string' &&
    /^\d{4}-\d{2}-\d{2}$/.test(e.date) &&
    (e.kind === 'expense' || e.kind === 'income') &&
    Number.isSafeInteger(e.amount_minor) &&
    (e.amount_minor as number) > 0 &&
    typeof e.category === 'string' &&
    (e.virtual_account_id === null || typeof e.virtual_account_id === 'string') &&
    typeof e.note === 'string' &&
    typeof e.created_at === 'string';
  if (!ok) return null;
  // v1 entries had no method: treat them as notes (never move the wallet).
  const method = METHODS.includes(e.method as PaymentMethod) ? (e.method as PaymentMethod) : 'account';
  return { ...(e as unknown as LedgerEntry), method };
}

export function normalizeLedger(raw: unknown): LedgerData {
  const base = emptyLedger();
  if (Array.isArray(raw)) {
    return { ...base, entries: raw.map(normalizeEntry).filter((x): x is LedgerEntry => x !== null) };
  }
  if (!raw || typeof raw !== 'object') return base;
  const r = raw as Record<string, unknown>;
  const entries = Array.isArray(r.entries) ? r.entries.map(normalizeEntry).filter((x): x is LedgerEntry => x !== null) : [];
  const opening = Number.isSafeInteger(r.wallet_opening_minor) ? (r.wallet_opening_minor as number) : null;
  const p = (r.prefs ?? {}) as Record<string, unknown>;
  const prefs: LedgerPrefs = {
    method: METHODS.includes(p.method as PaymentMethod) ? (p.method as PaymentMethod) : DEFAULT_PREFS.method,
    category: typeof p.category === 'string' ? p.category : DEFAULT_PREFS.category,
    virtual_account_id: typeof p.virtual_account_id === 'string' ? p.virtual_account_id : null,
  };
  return { entries, wallet_opening_minor: opening, prefs };
}

export interface LedgerStorage {
  load(): LedgerData;
  save(data: LedgerData): boolean;
}

/** localStorage may be missing or throw (private mode, sandboxed frames): degrade to memory. */
export function browserLedgerStorage(key = STORAGE_KEY, legacyKey: string | null = LEGACY_STORAGE_KEY): LedgerStorage {
  return {
    load() {
      try {
        const ls = globalThis.localStorage;
        const raw = ls?.getItem(key) ?? (legacyKey ? ls?.getItem(legacyKey) : null);
        return raw ? normalizeLedger(JSON.parse(raw)) : emptyLedger();
      } catch {
        return emptyLedger();
      }
    },
    save(data) {
      try {
        globalThis.localStorage?.setItem(key, JSON.stringify(data));
        return !!globalThis.localStorage;
      } catch {
        return false;
      }
    },
  };
}

export function newEntryId(): string {
  const c = globalThis.crypto;
  return `ledger-${c?.randomUUID ? c.randomUUID() : Math.random().toString(36).slice(2)}`;
}
