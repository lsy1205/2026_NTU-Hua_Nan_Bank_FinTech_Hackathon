import { useId, useState, type FormEvent } from 'react';
import { Amount, Button } from '../../shared';
import { parseAmountToMinor } from './ledgerModel';
import { useLedger } from './useLedger';

/**
 * 錢包現金：self-recorded cash on hand. Shown beside the server summary but
 * styled differently and labelled 自行記錄 — it is not part of bank balances.
 */
export function WalletCard({ onRecord }: { onRecord: () => void }) {
  const { wallet, setWalletCurrent } = useLedger();
  const [editing, setEditing] = useState(false);
  const [value, setValue] = useState('');
  const [error, setError] = useState<string | null>(null);
  const inputId = useId();

  const startEdit = () => {
    setValue(wallet === null || wallet < 0 ? '' : String(wallet / 100));
    setError(null);
    setEditing(true);
  };

  const onSubmit = (e: FormEvent) => {
    e.preventDefault();
    const minor = parseAmountToMinor(value, { allowZero: true });
    if (minor === null) {
      setError('請輸入有效金額');
      return;
    }
    setWalletCurrent(minor);
    setEditing(false);
  };

  return (
    <div className="rounded-lg border border-dashed border-amber-400 bg-amber-50 p-3" data-testid="wallet-card">
      <div className="flex items-center justify-between gap-1 text-xs text-amber-900">
        <span>錢包現金</span>
        <span className="rounded bg-white px-1 text-[11px] text-amber-800">自行記錄</span>
      </div>
      {editing ? (
        <form onSubmit={onSubmit} className="mt-1 space-y-1">
          <label htmlFor={inputId} className="block text-[11px] text-amber-900">
            目前錢包金額（NT$）
          </label>
          <input
            id={inputId}
            autoFocus
            inputMode="decimal"
            className="w-full rounded border border-amber-300 px-2 py-1 text-base"
            value={value}
            onChange={(e) => setValue(e.target.value)}
          />
          {error && <p role="alert" className="text-[11px] text-rose-700">{error}</p>}
          <div className="flex gap-1">
            <Button type="submit" className="px-2 py-1">儲存</Button>
            <Button variant="ghost" className="px-2 py-1" onClick={() => setEditing(false)}>取消</Button>
          </div>
        </form>
      ) : wallet === null ? (
        <div className="mt-1">
          <Button variant="secondary" className="w-full px-2 py-1" onClick={startEdit}>設定金額</Button>
        </div>
      ) : (
        <>
          <div className={`mt-1 text-xl font-semibold ${wallet < 0 ? 'text-rose-700' : 'text-slate-900'}`} data-testid="wallet-balance">
            <Amount minor={wallet} />
          </div>
          {wallet < 0 && <p className="text-[11px] text-rose-700">低於 0，請檢查紀錄</p>}
          <div className="mt-1 flex gap-1 text-[11px]">
            <button type="button" className="text-amber-900 underline underline-offset-2" onClick={onRecord}>記一筆</button>
            <span className="text-amber-400">·</span>
            <button type="button" className="text-amber-900 underline underline-offset-2" onClick={startEdit}>調整</button>
          </div>
        </>
      )}
    </div>
  );
}
