import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react';
import { useServices } from '../../../hooks/useServices';
import {
  browserLedgerStorage,
  newEntryId,
  openingForCurrent,
  STORAGE_KEY,
  walletBalance,
  type LedgerData,
  type LedgerEntry,
  type LedgerPrefs,
  type LedgerStorage,
} from './ledgerModel';

export type NewEntry = Omit<LedgerEntry, 'id' | 'created_at'>;

export interface LedgerValue {
  data: LedgerData;
  /** null until the wallet opening amount is set. */
  wallet: number | null;
  persisted: boolean;
  add(entry: NewEntry): LedgerEntry;
  remove(id: string): LedgerEntry | null;
  restore(entry: LedgerEntry): void;
  clear(): void;
  /** Set what is in the wallet right now; history stays intact. */
  setWalletCurrent(minor: number): void;
  setPrefs(prefs: LedgerPrefs): void;
}

const LedgerContext = createContext<LedgerValue | null>(null);

/** Local-only bookkeeping state shared by the wallet summary card and the 記帳 tab. */
export function LedgerProvider({ children, storage: storageProp, ownerId }: {
  children: ReactNode;
  storage?: LedgerStorage;
  ownerId?: string;
}) {
  const { clock } = useServices();
  const storage = useMemo(() => storageProp ?? (ownerId && ownerId !== 'demo-user'
    ? browserLedgerStorage(`${STORAGE_KEY}:${ownerId}`, null)
    : browserLedgerStorage()), [storageProp, ownerId]);
  const [data, setData] = useState<LedgerData>(() => storage.load());
  const [persisted, setPersisted] = useState(true);

  useEffect(() => {
    setPersisted(storage.save(data));
  }, [data, storage]);

  const add = useCallback(
    (entry: NewEntry) => {
      const full: LedgerEntry = { ...entry, id: newEntryId(), created_at: new Date(clock.now()).toISOString() };
      setData((d) => ({ ...d, entries: [...d.entries, full] }));
      return full;
    },
    [clock],
  );

  const value = useMemo<LedgerValue>(
    () => ({
      data,
      wallet: walletBalance(data),
      persisted,
      add,
      remove(id) {
        const found = data.entries.find((e) => e.id === id) ?? null;
        setData((d) => ({ ...d, entries: d.entries.filter((e) => e.id !== id) }));
        return found;
      },
      restore(entry) {
        setData((d) => (d.entries.some((e) => e.id === entry.id) ? d : { ...d, entries: [...d.entries, entry] }));
      },
      clear() {
        // Keep what is in the wallet now; only the history is cleared.
        setData((d) => ({ ...d, entries: [], wallet_opening_minor: walletBalance(d) }));
      },
      setWalletCurrent(minor) {
        setData((d) => ({ ...d, wallet_opening_minor: openingForCurrent(d.entries, minor) }));
      },
      setPrefs(prefs) {
        setData((d) => ({ ...d, prefs }));
      },
    }),
    [data, persisted, add],
  );

  return <LedgerContext.Provider value={value}>{children}</LedgerContext.Provider>;
}

export function useLedger(): LedgerValue {
  const ctx = useContext(LedgerContext);
  if (!ctx) throw new Error('useLedger must be used inside <LedgerProvider>');
  return ctx;
}
