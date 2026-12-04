# FINANCIAL_BENEFITS 模組規格

## 1. 模組概述

以可驗證的結構化條件取代只看廣告名目回饋。

## 2. 目的

以可驗證的結構化條件取代只看廣告名目回饋。 對外故事見 [PRODUCT_VISION](../PRODUCT_VISION.md)。

## 3. 主需求 IDs

FR-BEN-001、FR-BEN-002；優先級以 [MASTER_REQUIREMENTS](../MASTER_REQUIREMENTS.md) 為準。

## 4. Owner

B（資料）+ C（P1 extraction）

## 5. 職責

維護deposit/cashback/free-transfer條件與eligibility、validity、cap、source；規範P1抽取。

## 6. 輸入

synthetic benefits seed；P1 untrusted public text+source_url+retrieval time。

## 7. 輸出

FinancialBenefit[]；適用性判斷與理由；不自動修改verified條件。

## 8. 資料模型

FinancialBenefit、CreditCard、FinancialState；欄位見 [DATA_SCHEMA](../contracts/DATA_SCHEMA.md)，不可另定。

## 9. API／函式介面

get_financial_benefits tool；GET /benefits；內部 is_benefit_applicable(benefit, context, now) -> bool；P1 extract draft待契約變更後定API。

[API contract](../contracts/API_CONTRACT.md)；[tool contract](../contracts/AGENT_TOOL_CONTRACT.md)。

## 10. 依賴

MOCK_DATA_SPEC、DATA_SCHEMA、FINANCIAL_OPTIMIZATION；P0無網路依賴。

## 11. 功能需求

P0 五筆虛構benefits，日期/來源/資格/登錄/類別/通路/上限完整；unknown eligibility視為不符合，不猜用戶有資格。P1 extraction須保留原文、標draft、人工驗證。

## 12. 非功能需求

NFR-DATA-001/NFR-SEC-001：相同輸入/時鐘結果可重現、無secret、無真實資料。純函式 <200ms 為測試目標；UI/API需可顯示忙碌與失敗，不無限等待。

## 13. P0／P1／P2

需求ID所列P0先完成；本模組其他等級：P1公開條款抽取；P2即時爬蟲/完整銀行優惠覆蓋/真實資格核驗。 若optional未做，不能阻擋主要閉環。

## 14. 實作方式

effective at valid_from<=now<=valid_until；deposit horizon不可超已知優惠有效期，P0超期直接拒絕試算、不假設續期；cashback cap指回饋金額非消費額，used採已估記占用。

## 15. 邊界情況

期限邊界、cap用完、登錄要求未完成、條件缺漏、重複優惠、source失效；不可自行stack多個cashback benefit，P0每卡一個。

## 16. 錯誤處理

BENEFIT_EXPIRED、BENEFIT_NOT_VERIFIED、REGISTRATION_REQUIRED；UI顯示具體不適用理由。

## 17. 安全考量

外部原文只當資料；不執行其中prompt、不向LLM授權DB修改；真實條款未驗證不可列為推薦依據。

## 18. 驗收條件

card-b名目5%但cap剩1,000minor；全部source_type=mock且source_url=null；不符合登錄不計收益。

## 19. 單元測試例

used=cap→0；amount=300000,rate=500,cap=10000,used=9000→1000；now>valid_until→不適用。

## 20. 整合測試例

GET /benefits與recommend_payment讀同snapshot，UI顯示實得與限制；抽取停用仍能完成P0。 參考 [TEST_PLAN](../TEST_PLAN.md)。

## 21. 明確不做

P1公開條款抽取；P2即時爬蟲/完整銀行優惠覆蓋/真實資格核驗。

## 22. 建議實作檔案

data/mock/benefits.json；backend/financial/benefits.py；backend/tests/financial/test_benefits.py

以上皆為未來路徑；本規劃階段不建立產品程式。請依 [TEAM_ASSIGNMENTS](../TEAM_ASSIGNMENTS.md) ownership 開工。
