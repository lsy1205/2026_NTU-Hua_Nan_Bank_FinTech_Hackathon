# ACCOUNTING 模組規格

## 1. 模組概述

保持現金、用途、保留款、負債與expense一致，形成下一輪規劃的可信狀態。

## 2. 目的

保持現金、用途、保留款、負債與expense一致，形成下一輪規劃的可信狀態。 對外故事見 [PRODUCT_VISION](../PRODUCT_VISION.md)。

## 3. 主需求 IDs

FR-ACC-001、FR-EXEC-001、NFR-DATA-001；優先級以 [MASTER_REQUIREMENTS](../MASTER_REQUIREMENTS.md) 為準。

## 4. Owner

B（純函式）+ C（原子持久化）

## 5. 職責

B validate/apply；C approval/CAS/atomic commit/receipt。

## 6. 輸入

FinancialState、server-stored PlanAction[]、plan_id、now。

## 7. 輸出

ApplyResult：deep-copy new_state + transactions；不寫AWS，不改原input。

## 8. 資料模型

FinancialState、AccountAllocation、CreditCard、Transaction、ExecutionReceipt；欄位見 [DATA_SCHEMA](../contracts/DATA_SCHEMA.md)，不可另定。

## 9. API／函式介面

validate_state(state)->None；apply_actions(state,actions,plan_id,now)->ApplyResult；C repository.execute_plan需同時保存state與plan。

[API contract](../contracts/API_CONTRACT.md)；[tool contract](../contracts/AGENT_TOOL_CONTRACT.md)。

## 10. 依賴

Plan contract、Schema、B financial validation；不依賴LLM輸出計算。

## 11. 功能需求

bank_transfer保持總cash（扣fee除外）、用途總額（fee除外）；card_purchase現金不動，spent/liability/reserve增加；card_payment扣cash與reserve/liability、不增加spent；virtual_reallocation僅同bank用途轉移。

## 12. 非功能需求

NFR-DATA-001/NFR-SEC-001：相同輸入/時鐘結果可重現、無secret、無真實資料。純函式 <200ms 為測試目標；UI/API需可顯示忙碌與失敗，不無限等待。

## 13. P0／P1／P2

需求ID所列P0先完成；本模組其他等級：P1 refund/部分還款與到期帳單UI；P2正式double-entry ledger/對帳/銀行清算；不宣稱production accounting。 若optional未做，不能阻擋主要閉環。

## 14. 實作方式

未付reserve按card_id/source_account_id/virtual_account_id，以歷史card_purchase減card_payment彙總對應；付款不可任意釋放另一張卡的保留款。P0不剪除尚未結清交易。所有actions先依順序在deep-copy套用，最後統一驗證，不許部分commit；fee另外一筆transfer_fee expense，扣指定fee用途的未保留allocation與cash。免費轉帳只減來源quota一次；同銀行/同帳戶transfer不在P0，明確拒絕。

## 15. 邊界情況

negative、超餘額、reserved資金被轉出、duplicate action_id、同bank到同bank、未知card、cap變動、繳款超reserve、transaction history超上限；全拒絕且不修改原state。

## 16. 錯誤處理

ACCOUNTING_INVARIANT_FAILED、INSUFFICIENT_FUNDS、RESERVED_FUNDS、DUPLICATE_ACTION、HISTORY_LIMIT；API domain轉409、無效payload400。

## 17. 安全考量

沒有real transfer adapter；只有simulate service；data source user mapping與snapshot版本由C檢查。

## 18. 驗收條件

所有account allocation sum=balance；totalreserve=totalcardoutstanding；net=cash-liability。刷卡300000後net少300000但cash不動；繳卡費net不再少。

## 19. 單元測試例

轉帳3000000 fee0:總cash仍15000000；fee1500:cash減1500、spent加1500；刷卡/繳款各300000:expense只記一次；第二action失敗不留下第一action結果。

## 20. 整合測試例

兩個concurrent confirm同base version只有一次commit；duplicate同key回原receipt；timeout後重讀收據而非再扣。 參考 [TEST_PLAN](../TEST_PLAN.md)。

## 21. 明確不做

P1 refund/部分還款與到期帳單UI；P2正式double-entry ledger/對帳/銀行清算；不宣稱production accounting。

## 22. 建議實作檔案

backend/financial/accounting.py；backend/financial/validation.py；backend/repositories/（C）；backend/services/execution.py（C）；backend/tests/financial/test_accounting.py

以上皆為未來路徑；本規劃階段不建立產品程式。請依 [TEAM_ASSIGNMENTS](../TEAM_ASSIGNMENTS.md) ownership 開工。
