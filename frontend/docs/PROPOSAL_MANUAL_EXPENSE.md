# 契約變更提案：手動記帳併入帳務（草案，待 C 審核）

- 提案人：前端（A1/A2）· 日期：2026-12-04 · 狀態：**提案中，尚未核准，未改任何 contract**
- 建議需求 ID：**FR-LEDGER-001（P1）**。不影響任何 P0，也不阻擋存款與付款兩條主流程。
- 依據：[DEVELOPMENT_GUIDELINES 契約變更](../../docs/DEVELOPMENT_GUIDELINES.md)。依規範，只有 C 可以合併 shared contract 的改動。

## 1. 要解決什麼

使用者想記下 FinFlow 規劃以外的日常花費（午餐、交通等），並讓這些花費反映在用途的「已花／還能花」。

目前前端已經做了一個**只存在瀏覽器的記帳本**（`frontend/src/components/dashboard/ledger/`）：
- 只記錄，不碰 API。
- 不改 balance、allocation、spent 或 state_version。
- 畫面上清楚寫明「不會改變銀行餘額或預算」。

本提案是讓它在獲准後正式進入帳務。

## 2. 建議做法：沿用 plan → 明確同意 → confirm

不新增可以直接改餘額的端點。手動記帳也走同一套「建立 pending plan → 使用者確認 → server 重新驗證並原子執行」，這樣可以維持現有規則：AI 無執行權、CAS／冪等、帳務 invariants。

差別只在建立方案的方式：由確定性服務直接建立，**不經過 Agent／Bedrock**。

### 2.1 新端點（P1，owner C）

`POST /expenses/plans` → 回 `FinancialPlan`（status=pending_confirmation，10 分鐘期限）

```json
{
  "client_request_id": "expense-20261204-001",
  "expected_state_version": 2,
  "demo_epoch": "demo-001",
  "amount_minor": 12000,
  "source_account_id": "account-c",
  "virtual_account_id": "virtual-c",
  "category": "餐飲",
  "note": "午餐便當",
  "occurred_on": "2026-12-04"
}
```

- 錯誤碼沿用現有：400 VALIDATION_ERROR、409 STALE_STATE / DEMO_RESET / REQUEST_ID_REUSED / INSUFFICIENT_FUNDS / BUDGET_EXCEEDED、429、503。
- `client_request_id` 的重送規則與 chat 相同。
- 執行仍然只走既有的 `POST /plans/{plan_id}/confirm`（需要 Idempotency-Key）。取消走既有的 `/cancel`。

### 2.2 Schema 變更（建議 minor bump 1.0.0 → 1.1.0）

| 位置 | 變更 | 相容性 |
|---|---|---|
| `FinancialPlan.plan_type` enum | 新增 `manual_expense` | 新 enum 值：嚴格比對 enum 的舊 consumer 需要更新（前端已有 fallback 標籤） |
| `PlanAction.type` oneOf | 新增 `manual_expense`，required：`source_account_id, virtual_account_id, category, note, occurred_on` | 新分支；`PlanAction` 增加 optional 欄位 `note`、`occurred_on`（date） |
| `Transaction.kind` enum | 新增 `manual_expense` | 同上 |
| 新 `ManualExpenseRequest` | 見 2.1 | 新 model |
| `Transaction` | 是否新增 nullable `note`／`category`：**待 C 決定**。也可以不加，改從 plan action 追溯 | 若新增，是 required+nullable 的新欄位，會影響所有既有 fixtures |

因為新增了 enum 值，C 可能判定這是 major 變更。請 C 依規範決定版號。

### 2.3 帳務語意（owner B：`apply_actions` + validation）

一筆 `manual_expense` 金額 X、來源帳戶 S、用途 V：

- `S.balance_minor −= X`
- `allocation(S, V).allocated_minor −= X`
- `V.spent_minor += X`
- 現金與淨資產減少 X。reserve 和 liability 不變。
- 新增一筆 Transaction：kind=manual_expense，expense_minor=X。
- 驗證：
  - X > 0
  - `allocation(S,V).allocated − reserved ≥ X`（不能花掉已預留的卡費）
  - `budget_remaining(V) ≥ X`，否則 BUDGET_EXCEEDED
  - S 扣款後仍要 ≥ minimum_balance
  - protected 用途需要使用者明示
- `state_version + 1`，交由 C commit。

### 2.4 Fixtures／測試（同一個 PR 一起更新）

- 新 examples：
  - `manual_expense_request.json`
  - `manual_expense_plan.json`（base v2）
  - `manual_expense_confirm.json`（v3）
  - 更新 `manifest.json`
- 建議測試：

| Test ID | 情境 | 預期 |
|---|---|---|
| T-30 | v2 時從 C／自由支出 記 NT$120 | C 現金 −12,000、自由 spent +12,000、還能花 1,688,000 |
| T-31 | 超過還能花的金額 | BUDGET_EXCEEDED，state 不變 |
| T-32 | 動用預留卡費 | INSUFFICIENT_FUNDS |
| T-33 | 同一把 key 重送 | 只扣一次 |

- 前端：更新 types、`api.createExpensePlan()`，以及 PlanCard 對 `manual_expense` 的顯示，並把記帳本的「送進帳戶」按鈕接上這個流程。

## 3. 受影響的 owner

| Owner | 工作 |
|---|---|
| C | schema／OpenAPI／examples、端點、request mapping、文件 |
| B | apply／validation 純函式與單元測試 |
| A1 | types、client、記帳本串接 |
| A2 | PlanCard 和確認視窗顯示 manual_expense |

## 4. 待決問題

1. 收入也要進帳嗎？建議不要，P2 再說：收入會增加 cash，需要定義它歸入哪個用途。
2. 已執行的記帳要不要能刪除或修改？現有規則沒有 rollback，需要「反向沖銷」action。建議 P2。
3. 類別要固定成 enum，還是自由字串？
4. `occurred_on` 可以是過去的日期嗎？它跟 `created_at` 的關係是什麼？
5. 本地記帳本裡已有的紀錄，要不要提供「一次送進帳戶」的轉換？轉換時每筆都必須由使用者確認。

## 5. 核准前的現況

前端記帳本維持本地筆記模式，不呼叫任何 API，也不修改 schema。核准並合入 contract 1.1.0 之後，再依第 2.4 節切換。
