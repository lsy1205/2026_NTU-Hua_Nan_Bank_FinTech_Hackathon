# 系統架構

關聯：FR-API-001、FR-AGENT-001、FR-EXEC-001、NFR-SEC-001、NFR-PERF-001。

```mermaid
flowchart LR
  UI[React Vite SPA] --> AUTH[HTTP API JWT gate / loopback local adapter]
  AUTH --> API[API service Python 3.12]
  API --> AG[Single Agent orchestrator]
  AG --> BR[Bedrock Converse or labeled fallback]
  AG --> TOOLS[Read and planning tool registry]
  TOOLS --> FIN[Deterministic financial functions]
  API --> EXEC[Approval and execution service]
  EXEC --> FIN
  EXEC --> REPO[Atomic repository interface]
  TOOLS --> REPO
  REPO --> DB[DynamoDB or local memory adapter]
```

## 邊界與部署目標

frontend 為 SPA，Amplify GitHub build 只打包靜態資產。backend 單 API Lambda 使用 HTTP API payload v2 adapter；現有 fintech-lab-function 僅為使用者曾提供的 Lab 名稱，不預設改用為產品函式，保留 Lab。產品 function 名稱 `<FINFLOW_API_FUNCTION_NAME>` 待手動決定。API Gateway、DynamoDB、Bedrock、CloudWatch 為目標；沒有驗證它們已配置。S3 僅 P1 文件原文儲存，private，P0 不必接入。

不得同時引入 AppSync/RDS/EC2/SageMaker/Next.js SSR/多 Agent。本階段沒有建立以上任何服務。

## 本地與獨立開發

規劃的 API adapter 綁定 127.0.0.1:8000；Vite 開發端預計 localhost:5173。memory repository 實作與 DynamoDB repository 相同 load_state/load_plan/save_plan/execute_plan/cancel_plan 介面；不得用 browser localStorage 作權威財務帳本。A1/A2 fixture mode 不呼叫雲端，所有成功／錯誤可重現；C 的 local live mode 可使用 Bedrock 或 fallback。mode 不得自動偽裝成 bedrock。

建議結構（均為待實作路徑）：frontend/src/{app,components/shared,components/dashboard,components/accounts,components/agent,components/plans,components/benefits,hooks,services,types,mocks}；backend/{api,agent,financial,repositories,services,models,safety,tests}；data/mock；scripts。各 owner 詳見分工。不要建立與修改既有 labs 功能。

## 原子狀態與 repository

使用既有 PK user_id / SK record_id 的 schema 作可行性預設，Table 名稱未核實。每個 user：STATE#CURRENT 保存單一 FinancialState；PLAN#<epoch>#<plan_id> 保存方案與 receipt。執行用同一 TransactWriteItems 對兩個不同 items 寫入：state version 條件 Put + plan pending/epoch 條件 Put，receipt 嵌於 plan，history 嵌於 state。從不在同一 transaction 對同一 item 又 ConditionCheck 又 Put。

Snapshot 最多 50 recent transactions，JSON UTF-8 <300 KiB 為預先保守 gate，還需按 DynamoDB item 實際大小計算 <400 KiB；超過拒絕該 action，不能靜默截斷造成 receipt 丟失。P0 Demo 最多 10 executions，不需要長期帳本。正式版須獨立 ledger/outbox、稽核與備援，不適用此 snapshot 設計。

memory adapter 使用每 user lock + 同樣 CAS/rollback，不因 local mode 省略冪等或驗證。不能只依賴 Lambda 記憶體持有狀態。

## Bedrock 速率與延遲

Converse 非串流，max 2 calls/chat、最多 4 個唯讀／規劃 tool uses；第一輪給足金融背景，第二輪回 tool results 並要求結束。若需要更多輪，回明確工具預算錯誤或 labeled fallback，不無限循環。總 chat timeout 25s；HTTP adapter timeout 需覆蓋且不超過實際 HTTP API 限制（由 C 核實）。

所有團隊呼叫（含 Lab）共用 >=1.1 秒 request-start 間隔。local 單程序 mutex；cloud 必須使用同 Table 的 RATE#BEDROCK coordination item conditional lease/next_allowed_at，先原子取得 start slot 再呼叫；失敗不發送 request。此 item 不含 user financial data，不混入 user state version。clock drift 留 100ms 餘裕，SDK 禁止自動連續 retry；退避後重新拿 slot。上線前停止獨立 Lab 呼叫或統一 coordinator。Reserved concurrency=1 只能輔助，不代表滿足每秒限制。

## 來源

[AWS DynamoDB transaction](https://docs.aws.amazon.com/amazondynamodb/latest/APIReference/API_TransactWriteItems.html)：不同 item 的條件式原子更新；[transaction limits](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/transaction-apis.html)：item 400 KiB 等限制。本規格額外採較低 300 KiB gate。

[Bedrock tool use](https://docs.aws.amazon.com/bedrock/latest/userguide/tool-use-client-side.html)：Converse tool_use / toolResult 流程；[HTTP API JWT](https://docs.aws.amazon.com/apigateway/latest/developerguide/http-api-jwt-authorizer.html)：雲端授權部署 gate。未宣稱模型或 permissions 可用。
