# BACKEND_API 模組規格

## 1. 模組概述

以同一HTTP契約服務mock/local/cloud，把auth與execution邊界集中。

## 2. 目的

以同一HTTP契約服務mock/local/cloud，把auth與execution邊界集中。 對外故事見 [PRODUCT_VISION](../PRODUCT_VISION.md)。

## 3. 主需求 IDs

FR-API-001、FR-PLAN-001、FR-EXEC-001、NFR-SEC-001；優先級以 [MASTER_REQUIREMENTS](../MASTER_REQUIREMENTS.md) 為準。

## 4. Owner

C

## 5. 職責

九routes、request validation、auth context、repositories、transaction/idem、HTTP adapter、錯誤與觀測。

## 6. 輸入

HTTP JSON、JWT claims或loopback demo context、version/epoch、server env。

## 7. 輸出

OpenAPI定義的200/error；state改動僅confirm。

## 8. 資料模型

全部API schemas、FinancialState、FinancialPlan、ExecutionReceipt；欄位見 [DATA_SCHEMA](../contracts/DATA_SCHEMA.md)，不可另定。

## 9. API／函式介面

唯一API_CONTRACT與OpenAPI；repository load_state(user_id),load_plan(user_id,epoch,plan_id),save_plan(...),execute_plan(...),cancel_plan(...)；各mutation需condition。

[API contract](../contracts/API_CONTRACT.md)；[tool contract](../contracts/AGENT_TOOL_CONTRACT.md)。

## 10. 依賴

B pure engine；C local memory repo先於cloud；A1 client；手動infra gate。

## 11. 功能需求

GET使用同版本snapshot；chat只存plan；confirm需approved true+key；cancelconditional；403 ownership、400schema、409stale、410expired、503未知commit。

## 12. 非功能需求

NFR-DATA-001/NFR-SEC-001：相同輸入/時鐘結果可重現、無secret、無真實資料。純函式 <200ms 為測試目標；UI/API需可顯示忙碌與失敗，不無限等待。

## 13. P0／P1／P2

需求ID所列P0先完成；本模組其他等級：P1loginUX、productionmultiuser；P2payments/真實金融服務。 若optional未做，不能阻擋主要閉環。

## 14. 實作方式

HTTP API v2 event adapter與domain service分離；local adapter共用同service；DynamoDB numbers精確轉int；transaction見SYSTEM_ARCHITECTURE，不用Lambda globals當DB。

## 15. 邊界情況

nonJSON、額外欄位、missingauth、wrongowner、雙擊、confirm/cancel競態、state被reset、429、超時未知commit。

## 16. 錯誤處理

共通ErrorResponse，不回stack；SDK retry bounded、寫入未知重讀receipt；回應request_id。

## 17. 安全考量

cloud須JWT；loopback noauth限本機；不開公開seed/reset或任意DB端點；CORS非auth。

## 18. 驗收條件

九端點fixtures驗證；相同key重播無新增expense/quota；無權限呼叫不讀userstate、不呼叫Bedrock。

## 19. 單元測試例

request schema、status mapping、idempotency、CAS、error redaction；repo以stub/fake不連AWS。

## 20. 整合測試例

可選手動cloud read、Bedrock單次測試；E2E兩條閉環對精確數字；所有雲端寫入需另行明確授權。 參考 [TEST_PLAN](../TEST_PLAN.md)。

## 21. 明確不做

P1loginUX、productionmultiuser；P2payments/真實金融服務。

## 22. 建議實作檔案

backend/api/；backend/services/；backend/repositories/；backend/models/；backend/tests/api/；scripts/local_demo.py（未實作）

以上皆為未來路徑；本規劃階段不建立產品程式。請依 [TEAM_ASSIGNMENTS](../TEAM_ASSIGNMENTS.md) ownership 開工。
