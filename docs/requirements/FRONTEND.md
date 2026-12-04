# FRONTEND 模組規格

## 1. 模組概述

讓評審看見用途與實體分離，以及規劃/確認/結果更新的閉環。

## 2. 目的

讓評審看見用途與實體分離，以及規劃/確認/結果更新的閉環。 對外故事見 [PRODUCT_VISION](../PRODUCT_VISION.md)。

## 3. 主需求 IDs

FR-UI-001、FR-VA-001、FR-PLAN-001、NFR-DEMO-001；優先級以 [MASTER_REQUIREMENTS](../MASTER_REQUIREMENTS.md) 為準。

## 4. Owner

A1（共用/首頁）+ A2（互動/方案）

## 5. 職責

A1 app layout、dashboard、accounts、history與sharedclient；A2chat、plan、comparison、confirm/cancel、benefits、錄影。

## 6. 輸入

canonicalfixtures、TypeScript型別、api client、mode/env；不自己新增金融schema。

## 7. 輸出

可獨立mock運行的SPA與live切換；成功confirm後全域snapshotrefresh。

## 8. 資料模型

DashboardResponse、ChatResponse、FinancialPlan、ConfirmResponse；不在component重定義。；欄位見 [DATA_SCHEMA](../contracts/DATA_SCHEMA.md)，不可另定。

## 9. API／函式介面

A1 expose api.getDashboard/getAccounts/getVirtualAccounts/getTransactions/getBenefits/chat/getPlan/confirmPlan/cancelPlan；A2 Props見assignments；wire保持snake_case。

[API contract](../contracts/API_CONTRACT.md)；[tool contract](../contracts/AGENT_TOOL_CONTRACT.md)。

## 10. 依賴

A1bootstrap/共用types與client先提交；A2可先定義components對fixtures，不需等API；C只需符合契約。

## 11. 功能需求

清楚標示Mock銀行/模擬交易/AI模式；proposal呈現動作、費用、年度收益、假設與expiry；confirm只在pending且version/epoch匹配時啟用；不把聊天送出當確認。

## 12. 非功能需求

NFR-DATA-001/NFR-SEC-001：相同輸入/時鐘結果可重現、無secret、無真實資料。純函式 <200ms 為測試目標；UI/API需可顯示忙碌與失敗，不無限等待。

## 13. P0／P1／P2

需求ID所列P0先完成；本模組其他等級：P1customvirtual/richcharts/safety；P2nativeapp/SSR/realbanklogin。 若optional未做，不能阻擋主要閉環。

## 14. 實作方式

React/Vite/TS/Tailwind；A1唯一管理package.json/lockfile/router/types/client；shadcn/Recharts可選，先用表格數字；React Context+hooks即可，不再引入複雜state框架。

## 15. 邊界情況

loading、empty、error、stale、expired、cancelled、429、offline、confirmtimeout；UI禁用按鈕是UX不是冪等保障；狀態不能optimistic扣cash。

## 16. 錯誤處理

顯示ErrorResponse.message，409要求refresh/replan；timeout保留同Idempotency-Key，GETplan查結果；不能另生成key自動再扣。

## 17. 安全考量

VITE_*全部公開；不放AWScreds/APIsharedsecret；JWT只memory，不commit；不注入unsafeHTML原始LLMtext。

## 18. 驗收條件

1280x720可讀主數字、手機可用；mock/live用同client介面；confirm成功後refresh版本一致；unconfirmedcash不變。

## 19. 單元測試例

fixtures渲染；status支配confirmenabled；amountformat minor/100；modebadge；maliciousmarkup只當文字。

## 20. 整合測試例

從dashboard到聊天到confirm到dashboard；mock state transition adapter需真更新到canonicalpoststate而非只切成功toast；404與409路徑可演示。 參考 [TEST_PLAN](../TEST_PLAN.md)。

## 21. 明確不做

P1customvirtual/richcharts/safety；P2nativeapp/SSR/realbanklogin。

## 22. 建議實作檔案

frontend/src/app/、components/dashboard/、components/accounts/（A1）；components/agent/、components/plans/、components/benefits/（A2）；其餘shared見分工

以上皆為未來路徑；本規劃階段不建立產品程式。請依 [TEAM_ASSIGNMENTS](../TEAM_ASSIGNMENTS.md) ownership 開工。
