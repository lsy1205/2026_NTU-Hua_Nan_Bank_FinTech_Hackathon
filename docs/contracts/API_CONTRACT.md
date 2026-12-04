# API 契約 v1.0.0

機器權威：[openapi.yaml](../../contracts/openapi.yaml)（以 JSON 語法編寫，屬合法 YAML/OpenAPI 3.1）；資料權威：[Schema](../../contracts/schemas/finflow.schema.json)。無 deployed API URL。規劃 prefix `/api/v1` 由 deployment base URL 決定；OpenAPI paths 不含 prefix。local base `http://127.0.0.1:8000`，直接用 paths；cloud `VITE_API_BASE_URL` 若含 stage/prefix，client 只附加一次。

全部九個 endpoint 為 P0、owner C，A1 提供共用 client、A2 消費方案 endpoints。無 public health/reset/admin/write-balance endpoints。請求/回應 Content-Type application/json；回應直接 JSON object，不使用 Lab 的 body 字串包裝；Lambda adapter 才將 object serialize 到 HTTP API body。

## 共通規則

cloud 全端點使用 Authorization Bearer JWT。HTTP API 驗簽章、issuer、audience、expiry 與 scope，backend 從 Cognito `sub` 決定資料分區。部署設定可將原有展示帳號保留在 `demo-user`，其他帳號使用獨立的 `cognito-<sub>` 分區。local 只有受控 loopback demo 可略 auth。CORS 以 allowlist 限制前端來源。

已驗證的新帳號首次讀取快照時，服務會以條件式寫入建立自己的版本 0 合成快照。GET 後續只讀資料，POST chat/cancel 僅動 plan，confirm 才能更新帳務。chat client_request_id 在 (user,epoch) 下識別重送；同 ID+同 message+同 version 重用同 pending plan，不重複 inference；不同 payload 同 ID409 REQUEST_ID_REUSED。C 用 request mapping conditional item 保留至少 Demo session，超時未知先查既有 mapping，不盲目新建。這與 confirm idempotency 是不同用途。

狀態碼：400 VALIDATION_ERROR、401 UNAUTHENTICATED、403 FORBIDDEN、404 PLAN_NOT_FOUND、409 domain/version conflict、410 PLAN_EXPIRED、429 BUSY/RATE_LIMITED、500 INTERNAL_ERROR、503 DEPENDENCY_UNAVAILABLE/EXECUTION_UNKNOWN。error 統一 error.code/message/request_id/retryable；不得帶原始 exception、prompt、憑證。每個 endpoint 具體 HTTP statuses 見 OpenAPI；GET 不需要409/410。

回應不做第二層 data envelope；所有 listed schemas 的 required 欄位皆須存在。前端只送意圖/版本/確認，不送可信 balances/actions。無分頁；transactions 為 bounded 最近50筆，超過需另行擴充契約，不讓 UI 認為完整長期歷史。

## 逐端點契約

### `GET /dashboard`

- 目的／需求：完整快照與衍生合計；FR-OF-001。Responsible module：BACKEND_API / C。
- Request：無 body；不接受額外欄位。
- Response：`DashboardResponse`；[JSON example](../../contracts/examples/dashboard.json)。
- Authorization：共通 JWT／controlled loopback 規則；由 owner user 篩選。
- Side effects：無；GET plan 可呈現 derived expired status。
- Errors：400/401/403/500/503；細項見 OpenAPI 與共通 error codes。
- Acceptance：schema 驗證通過；與同版本 canonical fixture 一致；不觸發未確認財務異動。

### `GET /accounts`

- 目的／需求：實體帳戶；FR-OF-001。Responsible module：BACKEND_API / C。
- Request：無 body；不接受額外欄位。
- Response：`AccountsResponse`；[JSON example](../../contracts/examples/accounts.json)。
- Authorization：共通 JWT／controlled loopback 規則；由 owner user 篩選。
- Side effects：無；GET plan 可呈現 derived expired status。
- Errors：400/401/403/500/503；細項見 OpenAPI 與共通 error codes。
- Acceptance：schema 驗證通過；與同版本 canonical fixture 一致；不觸發未確認財務異動。

### `GET /virtual-accounts`

- 目的／需求：虛擬用途與分配矩陣；FR-VA-001。Responsible module：BACKEND_API / C。
- Request：無 body；不接受額外欄位。
- Response：`VirtualAccountsResponse`；[JSON example](../../contracts/examples/virtual_accounts.json)。
- Authorization：共通 JWT／controlled loopback 規則；由 owner user 篩選。
- Side effects：無；GET plan 可呈現 derived expired status。
- Errors：400/401/403/500/503；細項見 OpenAPI 與共通 error codes。
- Acceptance：schema 驗證通過；與同版本 canonical fixture 一致；不觸發未確認財務異動。

### `GET /transactions`

- 目的／需求：最近至多 50 筆交易，依時間與 ID 排序；FR-ACC-001。Responsible module：BACKEND_API / C。
- Request：無 body；不接受額外欄位。
- Response：`TransactionsResponse`；[JSON example](../../contracts/examples/transactions.json)。
- Authorization：共通 JWT／controlled loopback 規則；由 owner user 篩選。
- Side effects：無；GET plan 可呈現 derived expired status。
- Errors：400/401/403/500/503；細項見 OpenAPI 與共通 error codes。
- Acceptance：schema 驗證通過；與同版本 canonical fixture 一致；不觸發未確認財務異動。

### `GET /benefits`

- 目的／需求：虛構優惠條件；FR-BEN-001。Responsible module：BACKEND_API / C。
- Request：無 body；不接受額外欄位。
- Response：`BenefitsResponse`；[JSON example](../../contracts/examples/benefits.json)。
- Authorization：共通 JWT／controlled loopback 規則；由 owner user 篩選。
- Side effects：無；GET plan 可呈現 derived expired status。
- Errors：400/401/403/500/503；細項見 OpenAPI 與共通 error codes。
- Acceptance：schema 驗證通過；與同版本 canonical fixture 一致；不觸發未確認財務異動。

### `POST /agent/chat`

- 目的／需求：讀取工具與建立待確認方案；不變更資金；FR-AGENT-001。Responsible module：BACKEND_API / C。
- Request：`ChatRequest`，範例見下；不接受額外欄位。
- Response：`ChatResponse`；[JSON example](../../contracts/examples/chat.json)。
- Authorization：共通 JWT／controlled loopback 規則；由 owner user 篩選。
- Side effects：僅建立 plan 與 request mapping，不改財務 state。
- Errors：400/401/403/500/503/409/429；細項見 OpenAPI 與共通 error codes。
- Acceptance：schema 驗證通過；與同版本 canonical fixture 一致；不觸發未確認財務異動。

```json
{
  "message": "提高利息，保留兩萬元生活流動資金",
  "client_request_id": "chat-deposit-001",
  "expected_state_version": 0,
  "demo_epoch": "demo-001"
}
```

### `GET /plans/{plan_id}`

- 目的／需求：讀取使用者所屬方案；FR-PLAN-001。Responsible module：BACKEND_API / C。
- Request：無 body；path plan_id required；不接受額外欄位。
- Response：`FinancialPlan`；[JSON example](../../contracts/examples/plan.json)。
- Authorization：共通 JWT／controlled loopback 規則；由 owner user 篩選。
- Side effects：無；GET plan 可呈現 derived expired status。
- Errors：400/401/403/500/503/404；細項見 OpenAPI 與共通 error codes。
- Acceptance：schema 驗證通過；與同版本 canonical fixture 一致；不觸發未確認財務異動。

### `POST /plans/{plan_id}/confirm`

- 目的／需求：唯一可執行資金異動的 P0 端點；FR-EXEC-001。Responsible module：BACKEND_API / C。
- Request：`ConfirmRequest`，範例見下；path plan_id required；header Idempotency-Key required。
- Response：`ConfirmResponse`；[JSON example](../../contracts/examples/confirm.json)。
- Authorization：共通 JWT／controlled loopback 規則；由 owner user 篩選。
- Side effects：驗證後原子更新 snapshot+plan+receipt+history，完整規則見 Plan contract。
- Errors：400/401/403/500/503/404/409/429/410；細項見 OpenAPI 與共通 error codes。
- Acceptance：同一 key 重送只有一個執行結果，versions/epoch 不合不扣款。

```json
{
  "approved": true,
  "expected_state_version": 0,
  "demo_epoch": "demo-001"
}
```

### `POST /plans/{plan_id}/cancel`

- 目的／需求：取消待確認方案；不影響現金；FR-PLAN-001。Responsible module：BACKEND_API / C。
- Request：`CancelRequest`，範例見下；path plan_id required；不接受額外欄位。
- Response：`FinancialPlan`；[JSON example](../../contracts/examples/cancel.json)。
- Authorization：共通 JWT／controlled loopback 規則；由 owner user 篩選。
- Side effects：僅更新 pending plan.status。
- Errors：400/401/403/500/503/404/409/429/410；細項見 OpenAPI 與共通 error codes。
- Acceptance：schema 驗證通過；與同版本 canonical fixture 一致；不觸發未確認財務異動。

```json
{
  "reason": "先不調整"
}
```

## 可行性、無方案與模式

chat 需求不明確時回200、plan=null、reply 提問；沒有更高淨收益時同樣回200、plan=null、說明無建議，不建立0金額 action。Bedrock 不可用，只有明確開啟 ALLOW_FALLBACK_DEMO 才回 mode=fallback_demo 並告知；否則503。不得悄悄將 UI fixture 表示成 live inference。

P1 safety/extraction endpoints 未納 v1，先完成契約變更才可新增。不能先各自建立不同格式。
