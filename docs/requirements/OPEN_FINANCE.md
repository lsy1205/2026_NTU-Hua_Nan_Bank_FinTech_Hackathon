# OPEN_FINANCE 模組規格

## 1. 模組概述

三個 Mock financial providers 匯入同一 FinancialState，讓 Agent 不依賴各銀行欄位。

## 2. 目的

三個 Mock financial providers 匯入同一 FinancialState，讓 Agent 不依賴各銀行欄位。 對外故事見 [PRODUCT_VISION](../PRODUCT_VISION.md)。

## 3. 主需求 IDs

FR-OF-001、FR-BEN-001；優先級以 [MASTER_REQUIREMENTS](../MASTER_REQUIREMENTS.md) 為準。

## 4. Owner

B

## 5. 職責

維護銀行、實體帳戶、卡、交易與優惠的 normalization；不串真銀行、不持久化。

## 6. 輸入

三個 provider raw dictionaries 與固定 clock；以 contracts/examples/dashboard.json 為權威 seed。

## 7. 輸出

FinancialState 中的 banks/accounts/credit_cards/transactions/benefits；validate_state 通過。

## 8. 資料模型

User、Bank、PhysicalAccount、CreditCard、Transaction、FinancialBenefit、FinancialState；欄位見 [DATA_SCHEMA](../contracts/DATA_SCHEMA.md)，不可另定。

## 9. API／函式介面

normalize_bank_data(raw: dict, bank_id: str) -> dict；Provider contract：get_accounts()、get_cards()、get_transactions()、get_benefits()，回 normalized list[dict]；未來 real adapter 只替換 provider。

[API contract](../contracts/API_CONTRACT.md)；[tool contract](../contracts/AGENT_TOOL_CONTRACT.md)。

## 10. 依賴

DATA_SCHEMA、MOCK_DATA_SPEC；C 的 repository 僅消費 normalized state。

## 11. 功能需求

P0：A/B/C 各一帳戶；A/B 各一卡；unknown bank、duplicate IDs、missing balance、negative amount 或 currency 非 TWD 要拒絕；已有交易可為空 list。

## 12. 非功能需求

NFR-DATA-001/NFR-SEC-001：相同輸入/時鐘結果可重現、無secret、無真實資料。純函式 <200ms 為測試目標；UI/API需可顯示忙碌與失敗，不無限等待。

## 13. P0／P1／P2

需求ID所列P0先完成；本模組其他等級：P2 真 Open Banking、OAuth bank consent、銀行 scraping；P1 更多 Mock providers。 若optional未做，不能阻擋主要閉環。

## 14. 實作方式

以三個小型 raw fixtures 實作一致 provider interface；raw 欄位可不同，但 normalization 後只准 shared schema；組裝 seed 再驗證 references，不在 provider 直接存 DB。

## 15. 邊界情況

同一帳號重複、缺卡、沒有優惠、可用餘額不同於 balance（超出 P0 凍結款模型）都要明確拒絕或回空，不以0悄悄補缺必要金額。

## 16. 錯誤處理

INVALID_BANK_DATA、UNSUPPORTED_CURRENCY、DUPLICATE_ID；C 轉400或內部seed錯誤500。

## 17. 安全考量

只用 Mock names/IDs，不寫真銀行帳號或交易；raw fixture 不含 credentials。

## 18. 驗收條件

三行 cash 合計15,000,000 minor；allocation 與各銀行餘額相符；所有 source_type=mock；raw input 未被改寫。

## 19. 單元測試例

A raw balance=5,000,000 → normalized balance 同值；duplicate account-a 拒絕；缺 available_balance_minor 拒絕。

## 20. 整合測試例

B seed → C memory repo → GET /accounts 恰3筆，GET /dashboard summary.cash_minor=15,000,000。 參考 [TEST_PLAN](../TEST_PLAN.md)。

## 21. 明確不做

P2 真 Open Banking、OAuth bank consent、銀行 scraping；P1 更多 Mock providers。

## 22. 建議實作檔案

backend/financial/providers.py；data/mock/banks/*.json；data/mock/seed.json；backend/tests/financial/test_providers.py

以上皆為未來路徑；本規劃階段不建立產品程式。請依 [TEAM_ASSIGNMENTS](../TEAM_ASSIGNMENTS.md) ownership 開工。
