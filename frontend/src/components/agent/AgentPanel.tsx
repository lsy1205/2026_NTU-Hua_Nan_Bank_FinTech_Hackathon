import { useRef, useState, type FormEvent } from 'react';
import type { ChatRequest, ChatResponse, DashboardResponse } from '../../types';
import { useServices } from '../../hooks/useServices';
import { ApiError } from '../../services/errors';
import { newClientRequestId } from '../../services/ids';
import { Button, Card, ErrorMessage, ModeBadge, Spinner } from '../shared';
import { PlanCard } from '../plans/PlanCard';
import { ToolTrace } from './ToolTrace';

export interface AgentPanelProps {
  dashboard: DashboardResponse;
  /** Awaited after a confirmed execution; refreshes the full snapshot. */
  onStateChanged: () => Promise<void>;
}

type Entry =
  | { id: string; role: 'user'; text: string }
  | { id: string; role: 'assistant'; response: ChatResponse }
  | { id: string; role: 'error'; error: unknown; request: ChatRequest };

export const SEED_QUESTIONS = ['提高利息，保留兩萬元生活流動資金', '買三千元耳機應用哪張卡？'];

/**
 * Chat with the planning agent. Sending a message only asks for a plan; it can
 * never confirm or execute anything. Replies are rendered as plain text.
 */
export function AgentPanel({ dashboard, onStateChanged }: AgentPanelProps) {
  const { api } = useServices();
  const [entries, setEntries] = useState<Entry[]>([]);
  const [draft, setDraft] = useState('');
  const [busy, setBusy] = useState(false);
  const inflight = useRef(false);

  async function send(request: ChatRequest, echo: boolean) {
    if (inflight.current) return;
    inflight.current = true;
    setBusy(true);
    if (echo) setEntries((e) => [...e, { id: `u-${request.client_request_id}`, role: 'user', text: request.message }]);
    try {
      const response = await api.chat(request);
      setEntries((e) => [
        ...e.filter((x) => !(x.role === 'error' && x.request.client_request_id === request.client_request_id)),
        { id: `a-${request.client_request_id}`, role: 'assistant', response },
      ]);
    } catch (error) {
      setEntries((e) => [
        ...e.filter((x) => !(x.role === 'error' && x.request.client_request_id === request.client_request_id)),
        { id: `e-${request.client_request_id}`, role: 'error', error, request },
      ]);
    } finally {
      inflight.current = false;
      setBusy(false);
    }
  }

  function submit(message: string) {
    const text = message.trim();
    if (!text || busy) return;
    setDraft('');
    void send(
      {
        message: text,
        client_request_id: newClientRequestId(),
        expected_state_version: dashboard.state.state_version,
        demo_epoch: dashboard.state.demo_epoch,
      },
      true,
    );
  }

  const onSubmit = (e: FormEvent) => {
    e.preventDefault();
    submit(draft);
  };

  return (
    <Card title="理財助理" actions={<ModeBadge mode={dashboard.mode} />} className="flex h-full flex-col">
      <p className="mb-2 rounded-md bg-amber-50 p-2 text-xs text-amber-900">
        助理只提供建議，經你確認後才會執行（模擬交易）。
      </p>

      <div className="min-h-[120px] flex-1 space-y-3 overflow-y-auto" aria-live="polite" data-testid="chat-log">
        {entries.length === 0 && (
          <div className="space-y-1 text-sm text-slate-500">
            <p>範例問題：</p>
            {SEED_QUESTIONS.map((q) => (
              <button
                key={q}
                type="button"
                className="block rounded-md border border-slate-200 px-2 py-1 text-left text-slate-700 hover:bg-slate-50"
                onClick={() => submit(q)}
                disabled={busy}
              >
                {q}
              </button>
            ))}
          </div>
        )}
        {entries.map((entry) => {
          if (entry.role === 'user') {
            return (
              <div key={entry.id} className="ml-8 rounded-md bg-emerald-50 p-2 text-sm text-emerald-950">
                {entry.text}
              </div>
            );
          }
          if (entry.role === 'error') {
            const err = entry.error;
            const retryable = err instanceof ApiError ? err.retryable || err.status === 0 : true;
            const stale = err instanceof ApiError && err.status === 409 && err.code !== 'REQUEST_ID_REUSED';
            return (
              <ErrorMessage
                key={entry.id}
                error={err}
                action={
                  stale ? (
                    <Button variant="secondary" onClick={() => void onStateChanged()}>重新整理</Button>
                  ) : retryable ? (
                    <Button variant="secondary" onClick={() => void send(entry.request, false)} disabled={busy}>
                      重試
                    </Button>
                  ) : undefined
                }
              />
            );
          }
          const { response } = entry;
          return (
            <div key={entry.id} className="mr-4 space-y-2" data-testid="assistant-message">
              <div className="rounded-md bg-slate-100 p-2 text-sm">
                <div className="mb-1 flex flex-wrap items-center gap-1">
                  <ModeBadge mode={response.mode} />
                  <ToolTrace trace={response.tool_trace} />
                </div>
                <p className="whitespace-pre-wrap" data-testid="assistant-reply">{response.reply}</p>
                {!response.plan && <p className="mt-1 text-xs text-slate-500">（無建議方案）</p>}
              </div>
              {response.plan && <PlanCard plan={response.plan} onConfirmed={onStateChanged} />}
            </div>
          );
        })}
        {busy && <Spinner label="分析中…" />}
      </div>

      <form onSubmit={onSubmit} className="mt-3 flex gap-2">
        <label className="sr-only" htmlFor="agent-input">輸入你的需求</label>
        <input
          id="agent-input"
          className="min-w-0 flex-1 rounded-md border border-slate-300 px-2 py-2 text-sm focus:outline-none focus-visible:ring-2 focus-visible:ring-emerald-600"
          placeholder="例如：提高利息，生活費保留兩萬"
          value={draft}
          maxLength={500}
          onChange={(e) => setDraft(e.target.value)}
          disabled={busy}
        />
        <Button type="submit" disabled={busy || !draft.trim()}>
          送出
        </Button>
      </form>
    </Card>
  );
}
