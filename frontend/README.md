# FinFlow frontend (A1 shared foundation + A2 interaction)

React 19 + Vite 7 + TypeScript + Tailwind v4. Synthetic mock data only. No real banks, no real transactions.

## Run

Requires Node 22 (developed with v22.23.5, npm 10.9.9). npm is the only package manager; `package-lock.json` is the single lockfile.

```bash
cd frontend
npm ci                 # install from lockfile
npm run dev            # http://127.0.0.1:5173 (fixture mode by default)
npm test               # vitest (unit + component + fixture-mode E2E)
npm run typecheck
npm run build          # dist/
```

## Modes (`.env.example`; all `VITE_*` values are public, so never put secrets in them)

| Var | Values | Notes |
|---|---|---|
| `VITE_API_MODE` | `mock` (default) / `live` | mock = canonical fixtures in-browser, no network |
| `VITE_API_BASE_URL` | e.g. `http://127.0.0.1:8000` | live only; OpenAPI paths are appended once (a stage/prefix in the base is kept) |
| `VITE_APP_LABEL` | `FinFlow Mock Demo` | header label |
| `VITE_COGNITO_DOMAIN` | `https://<domain-prefix>.auth.us-west-2.amazoncognito.com` | Cognito Managed Login origin for cloud live mode |
| `VITE_COGNITO_CLIENT_ID` | public app client ID | same client ID as the HTTP API audience |
| `VITE_COGNITO_SCOPE` | `finflow/access` | same scope as the HTTP API routes and Lambda |

Cloud live mode uses Cognito authorization code with S256 PKCE. Access tokens stay in memory. Reloading the page or letting the token expire returns to the sign-in screen. Local loopback live mode can run without Cognito. See the [AWS integration guide](../docs/infrastructure/DEPLOYMENT.md).

Fixture mode shows "API：前端 Fixture 模式", "AI：預設展示腳本（非即時推論）" and a **simulated clock** anchored at 2026-12-04T06:00:00Z. It must not be presented as live Bedrock inference.

## Interfaces for other members

- `src/types/finflow.ts`: 1:1 snake_case mirror of `contracts/schemas/finflow.schema.json`. Parity and fixture validity are enforced by `src/types/schemaParity.test.ts`.
- `src/services/api.ts` → `api.getDashboard/getAccounts/getVirtualAccounts/getTransactions/getBenefits/chat/getPlan/confirmPlan(plan_id, ConfirmRequest, key)/cancelPlan`. Each method resolves to the schema model with no envelope and rejects with `ApiError {status, code, message, retryable, outcomeUnknown, needsRefresh}`.
- `src/hooks/useFinancialState.tsx` → `{dashboard, loading, error, refresh, accept}`. Snapshots are accepted by (epoch, version): a newer version or a different epoch replaces the current one; an older version never overwrites a newer one.
- `src/components/shared` → `Button, Card, Amount, StatusBadge, ModeBadge, SimulationBadge, ErrorMessage, Spinner`, plus formatters (display only: minor/100).
- A2: `AgentPanel {dashboard, onStateChanged}`, `PlanCard {plan, onConfirmed}`, `PaymentComparison`, `ConfirmationDialog`, `BenefitList {benefits, state?}`.

## Confirm and retry strategy (A2)

- Confirm requires opening the dialog and ticking every `required_confirmations` item. Sending a chat message never confirms anything.
- The button is enabled only when the plan is `pending_confirmation`, not expired, and its `base_state_version` and `demo_epoch` match the current snapshot.
- The Idempotency-Key is created on the first click and reused for every retry (429, 5xx, timeout) until the outcome is known. Re-entrant clicks are ignored.
- A timeout or 5xx means the outcome is unknown. The UI then runs `GET /plans/{id}`: if the plan is executed with our key, that counts as success. If it is still pending, the user gets "以同一確認重試" (retry with the same key). The UI never creates a new key on its own.
- 409/410 discard the key and offer a refresh or re-plan. After success the UI awaits `onStateChanged()`, which re-reads `/dashboard`. There is no optimistic cash math.

## Mock adapter (`src/mocks/mockClient.ts`)

The mock does no financial computation: v0 `dashboard.json` → v1 `confirm.json` → v2 `payment_confirm.json`. It does enforce the contract rules: 10-minute expiry, STALE_STATE, PLAN_ALREADY_EXECUTED, same-key replay, cancel, REQUEST_ID_REUSED and 404.

The fixture-mode-only "測試工具" panel can:
- reset the in-browser mock (there is no public reset API)
- move the clock forward 11 minutes
- inject 503-unknown, timeout, 429 or chat-503 for the next call

## 記帳 (manual bookkeeping, local only)

Code: `src/components/dashboard/ledger/`. State lives in `useLedger` (`LedgerProvider` wraps the dashboard).

**Storage:** this browser's localStorage, key `finflow.ledger.v2`. v1 arrays are migrated on load. If storage is unavailable, data stays in memory.

**Payment method** (現金 / 銀行帳戶 / 信用卡):
- Only **cash** entries move **錢包現金**: wallet = baseline + cash income − cash expense.
- 錢包現金 has its own card next to the server summary, styled differently and labelled 自行記錄.
- Account and card entries are notes only.

**Input helpers:**
- Quick entry: the user's frequent expenses first, then defaults (早餐/午餐/飲料/捷運), dated today.
- The last-used method, category and purpose are remembered.
- Adding or deleting an entry can be undone.
- Clearing history keeps the current wallet amount.

The ledger **never calls the API and never changes the server-authoritative balances, 可用餘額, budgets or `spent`**. Bringing account/card entries into accounting needs a contract change: `docs/PROPOSAL_MANUAL_EXPENSE.md` (pending C).

## Known limits

- In fixture mode the payment story only works at v1, after the deposit story. That's because only post-deposit payment fixtures exist. At v0 the mock returns `plan=null` with an explanation.
- ChatResponse has no `alternatives` field, so the card comparison uses `plan.reasoning` plus the raw benefit terms. If a structured comparison is wanted, the contract needs to change first (that change belongs to C).
- Local live mode was verified against the B engine and C API. Cognito callback, sign-out and authentication gates have offline tests. The deployed User Pool and API Gateway still need cloud verification.
- P1 (safety, Recharts, custom purposes) and P2 are not implemented.
