# FinFlow 主需求規格

版本 1.0.0；日期 2026-12-04（Asia/Taipei）；狀態：可供開發的提案基線，尚未實作。本文為需求權威；wire field/type 以 [JSON Schema](../contracts/schemas/finflow.schema.json) 與 [OpenAPI](../contracts/openapi.yaml) 為唯一技術權威。衝突須走 [變更程序](DEVELOPMENT_GUIDELINES.md)，不可各自解釋。

實作狀態補充：A1/A2 前端、B 金融引擎與 C API 已完成本機存款和付款的瀏覽器閉環。展示使用 Memory repository 與固定問句腳本。真 Bedrock、DynamoDB、JWT 與雲端端到端仍待驗證。需求與契約未變，測試結果見 [C handoff](MEMBER_C_HANDOFF.md)。

## 產品、問題與使用者

FinFlow 將跨銀行資金整理成生活、儲蓄、自由支出三個虛擬用途，使用者以自然語言提出目標，單一 Agent 呼叫確定性工具產生方案，經明確確認才執行模擬交易，更新狀態後供下次規劃。主賽道 Open Finance × AI；輔以 AI Banking Agents。安全為 P1。

目標使用者：有三家銀行、兩張卡、需要管理用途預算的個人；本原型固定一位 synthetic demo-user。所有銀行、優惠、財務資料皆為 Mock，不聲稱 Open Banking 實際串接。競賽截止 12/4 17:30，雲端環境 21:00 關閉；GitHub、<=3 分鐘影片、單頁橫式 PDF、1 分鐘 Pitch 必須預留時間。

## 需求登錄（每列均為需求；P1/P2 不阻塞 P0）

| ID | 優先級 | 需求與可觀察驗收 | 詳細規格／Owner |
|---|---|---|---|
| FR-OF-001 | P0 | 三個 Mock bank providers 統一輸出帳戶、交易、卡、優惠；初始資金 NT$150,000 | [OPEN_FINANCE](requirements/OPEN_FINANCE.md)／B |
| FR-VA-001 | P0 | 實體／虛擬雙視角與 allocation matrix；每筆 cash 恰分配一次 | [VIRTUAL_ACCOUNTS](requirements/VIRTUAL_ACCOUNTS.md)／B+A1 |
| FR-VA-002 | P1 | 客製用途名稱與 allocation 調整；不憑空增資 | 同上／B+A1 |
| FR-OPT-001 | P0 | 存款優化輸出可行 transfer、前後利息、費用、假設；seed 淨年益 NT$600 | [FINANCIAL_OPTIMIZATION](requirements/FINANCIAL_OPTIMIZATION.md)／B |
| FR-OPT-002 | P0 | NT$3,000 耳機推薦實得 NT$60 的卡 A，顯示卡 B NT$10 上限 | 同上／B+A2 |
| FR-OPT-003 | P0 | 每個 transfer 先驗證來源、費用、免費次數、保留款與用途 | 同上／B |
| FR-BEN-001 | P0 | Mock benefits 有期間、條件、上限、資格與來源標記 | [FINANCIAL_BENEFITS](requirements/FINANCIAL_BENEFITS.md)／B |
| FR-BEN-002 | P1 | 公開條款抽取須來源與人工驗證，不覆寫已驗證優惠 | 同上／B+C |
| FR-AGENT-001 | P0 | Bedrock 單 Agent 理解需求、只使用白名單工具；fallback 明示 | [AI_AGENT](requirements/AI_AGENT.md)／C |
| FR-PLAN-001 | P0 | 結構化 immutable plan、10 分鐘期限、版本與 epoch 綁定、取消 | [Plan contract](contracts/FINANCIAL_PLAN_CONTRACT.md)／C+A2 |
| FR-EXEC-001 | P0 | explicit approval、重新驗證、持久化冪等與原子執行；不得由 AI 直接異動 | [ACCOUNTING](requirements/ACCOUNTING.md)／C+B |
| FR-ACC-001 | P0 | 交易、cash、liability、reserve、budget、quota 一致更新；繳卡費不重計支出 | 同上／B+C |
| FR-API-001 | P0 | 九個 v1 endpoints 與共用 error；前後端 fixtures 一致 | [BACKEND_API](requirements/BACKEND_API.md)／C |
| FR-UI-001 | P0 | Dashboard、ABC、聊天、方案、確認、取消、結果刷新；醒目模擬標記 | [FRONTEND](requirements/FRONTEND.md)／A1+A2 |
| FR-SAFE-001 | P1 | synthetic 情境安全提示獨立可停用；不得輸出詐騙機率 | [TRANSACTION_SAFETY](requirements/TRANSACTION_SAFETY.md)／B+A2 |
| FR-FUTURE-001 | P2 | 真銀行、rPPG/wearable/voice、RAG、爬蟲、進階 solver、多 Agent、原生 App | [MVP_SCOPE](MVP_SCOPE.md)；本次不做 |
| NFR-SEC-001 | P0 | synthetic only、無 secrets；planning/execution 邊界；cloud JWT gate 或 local loopback | [SECURITY](SECURITY_AND_PRIVACY.md)／C |
| NFR-DATA-001 | P0 | integer minor units、版本 CAS、資金守恆、seed 與 clock 可重現 | [Data schema](contracts/DATA_SCHEMA.md)／B+C |
| NFR-PERF-001 | P0 | 本地 read p95 <1s、deterministic engine <200ms、chat 25s timeout、有 busy 狀態；團隊 Bedrock starts 間隔 >=1.1s | [Architecture](SYSTEM_ARCHITECTURE.md)／C |
| NFR-DEMO-001 | P0 | 完整存款閉環先通；付款第二；重置與 fallback 可在 1 分鐘內切換 | [DEMO_PLAN](DEMO_PLAN.md)／全員 |
| NFR-COLLAB-001 | P0 | 四份可獨立開工 brief、契約單一來源、目錄 ownership、變更有記錄 | [TEAM_ASSIGNMENTS](TEAM_ASSIGNMENTS.md)／全員 |

## P0 邊界與驗收

完整 P0 = 三行資料 + 實體/ABC + 存款方案（含 transfer）+ 付款推薦及模擬購買 + 明確確認/取消 + state 更新 + history + 錯誤/冪等/守恆。先完成第一條存款 vertical slice，再擴充付款。若時間不足縮成單場景，須在 [MVP_SCOPE](MVP_SCOPE.md) 標示「P0 未全數完成」與刪減 ID。

驗收須通過 [TEST_PLAN](TEST_PLAN.md) 的 P0 案例；不能以 UI 能渲染替代數值正確。使用者未確認時 cash/liability/reserve/quota/spent 不變；兩次 confirm 只有一筆結果；正常錯誤不留下半筆狀態。

## 架構、依賴與分工

React/Vite SPA → API service → 單 Agent/確定性 engine → repository。cloud 目標 Amplify + HTTP API + Lambda + DynamoDB + Bedrock；local memory repository 為必備回退。S3 非 P0 必要。未驗證任何雲端資源；參閱 [DECISION_LOG](DECISION_LOG.md)。

A1 管理首頁與共用前端，A2 管理互動/方案與影片，B 管理資料/金融純函式及 PDF，C 管理契約/Agent/API/整合/最後提交。IAM 只提出手動需求，本階段不操作。

關鍵依賴：B 的 snapshot/純函式 → C 的 state repository/Agent；A1 提供 frontend shared types/client → A2 引用；A1/A2 可先使用 canonical fixtures，不必等 cloud。C 擁有唯一後端進入點，不能把所有 UI 與金融邏輯也交給 C。

## 文件入口

- [文件地圖](README.md)、[願景](PRODUCT_VISION.md)、[範圍](MVP_SCOPE.md)、[架構](SYSTEM_ARCHITECTURE.md)、[路線圖](TECHNICAL_ROADMAP.md)
- [API](contracts/API_CONTRACT.md)、[資料](contracts/DATA_SCHEMA.md)、[Agent tools](contracts/AGENT_TOOL_CONTRACT.md)、[Plan](contracts/FINANCIAL_PLAN_CONTRACT.md)、[Mock seed](contracts/MOCK_DATA_SPEC.md)
- [分工](TEAM_ASSIGNMENTS.md)：[A1](assignments/MEMBER_A1_DASHBOARD.md)、[A2](assignments/MEMBER_A2_AI_INTERACTION.md)、[B](assignments/MEMBER_B_FINANCIAL_LOGIC.md)、[C](assignments/MEMBER_C_AI_BACKEND.md)
- [開發規範](DEVELOPMENT_GUIDELINES.md)、[整合](INTEGRATION_PLAN.md)、[測試](TEST_PLAN.md)、[Demo](DEMO_PLAN.md)、[AWS 手動檢查](infrastructure/AWS_SETUP.md)
