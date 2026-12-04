import { useState } from 'react';
import type { MockFault } from '../mocks/mockClient';
import { useServices } from '../hooks/useServices';
import { Button } from '../components/shared';

const faults: { fault: MockFault; label: string }[] = [
  { fault: 'confirm_unknown_after_commit', label: '下次確認：結果未知 (503)' },
  { fault: 'confirm_timeout_after_commit', label: '下次確認：逾時' },
  { fault: 'confirm_busy', label: '下次確認：系統忙碌 (429)' },
  { fault: 'chat_unavailable', label: '下次提問：服務暫停 (503)' },
];

/**
 * Fixture-mode-only demo controls (never rendered in live mode). Reset here only
 * resets the in-browser mock; there is no public reset API.
 */
export function MockControlsPanel({ onReset }: { onReset: () => Promise<void> }) {
  const { mockControls } = useServices();
  const [armed, setArmed] = useState<MockFault | null>(mockControls?.nextFault ?? null);
  if (!mockControls) return null;
  return (
    <details className="rounded-lg border border-dashed border-slate-300 bg-white p-2 text-xs text-slate-600">
      <summary className="cursor-pointer select-none">示範控制台</summary>
      <div className="mt-2 flex flex-wrap gap-2">
        <Button
          variant="secondary"
          onClick={async () => {
            mockControls.reset();
            setArmed(null);
            await onReset();
          }}
        >
          重設資料
        </Button>
        <Button variant="secondary" onClick={() => mockControls.advanceClock(11 * 60 * 1000)}>
          時間快轉 11 分鐘
        </Button>
        {faults.map((f) => (
          <Button
            key={f.fault}
            variant={armed === f.fault ? 'primary' : 'secondary'}
            onClick={() => {
              const next = armed === f.fault ? null : f.fault;
              mockControls.setNextFault(next);
              setArmed(next);
            }}
          >
            {f.label}
          </Button>
        ))}
      </div>
    </details>
  );
}
