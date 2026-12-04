# FINANCIAL_OPTIMIZATION 模組規格

## 1. 模組概述

以可解釋的確定性工具計算可行存款/付款/transfer 候選，LLM 不計帳。

## 2. 目的

以可解釋的確定性工具計算可行存款/付款/transfer 候選，LLM 不計帳。 對外故事見 [PRODUCT_VISION](../PRODUCT_VISION.md)。

## 3. 主需求 IDs

FR-OPT-001、FR-OPT-002、FR-OPT-003；優先級以 [MASTER_REQUIREMENTS](../MASTER_REQUIREMENTS.md) 為準。

## 4. Owner

B

## 5. 職責

deposit candidates、cashback comparisons、transfer feasibility、fees；只回資料不寫DB。

## 6. 輸入

已驗證 snapshot、工具參數、注入 now；不接 boto3 client。

## 7. 輸出

CandidateResult 含 actions、benefits、constraints、reasoning、alternatives；無淨益回 empty actions 供 C 回plan=null。

## 8. 資料模型

CandidateResult、BenefitEstimate、PlanAction、FinancialBenefit、PaymentAlternative；欄位見 [DATA_SCHEMA](../contracts/DATA_SCHEMA.md)，不可另定。

## 9. API／函式介面

完整 signatures 見 AGENT_TOOL_CONTRACT；optimize_deposits / recommend_payment / plan_transfer；B 使用 backend/models 的共同 DomainError。

[API contract](../contracts/API_CONTRACT.md)；[tool contract](../contracts/AGENT_TOOL_CONTRACT.md)。

## 10. 依賴

OPEN_FINANCE seed、VIRTUAL_ACCOUNTS budget、ACCOUNTING validator、FINANCIAL_BENEFITS applicability。

## 11. 功能需求

P0 存款保留 account minima與生活流動性、有效優惠/期限與免費次數；P0 付款比較實得回饋、剩餘上限與budget；transfer先驗證 source未保留balance、目的ID/fee。

## 12. 非功能需求

NFR-DATA-001/NFR-SEC-001：相同輸入/時鐘結果可重現、無secret、無真實資料。純函式 <200ms 為測試目標；UI/API需可顯示忙碌與失敗，不無限等待。

## 13. P0／P1／P2

需求ID所列P0先完成；本模組其他等級：P1 複雜優惠門檻、多個候選比較；P2 solver全域最優、多幣、股市投資建議。 若optional未做，不能阻擋主要閉環。

## 14. 實作方式

存款使用透明 heuristic：依 account rate tiers 的邊際年率排序，從可移動低利 tier 轉到高利未滿 cap tier；同率按account_id；逐筆保留 minima與reserve。按來源用途先移 savings、再 discretionary、再living（生活實體底線仍受保護），輸出purpose_moves依virtual_id排序。每個來源/目的對最多一筆合併轉帳，免費額度在整個候選中順序扣除；套用精確fee後比較baseline，net<=0不建議。不能宣稱全域最優；閾值/資格有不連續優惠先排除或保守不動。

## 15. 邊界情況

no beneficial transfer、cap已滿、benefit過期、未登錄、free quota不足、生活需求高於cash、fee>收益、credit不足、類別/通路不符。任何保護與費用不可被LLM略過。

## 16. 錯誤處理

NO_FEASIBLE_PLAN（C回200/null plan）、INSUFFICIENT_FUNDS、BUDGET_EXCEEDED、INELIGIBLE_BENEFIT、INVALID_ARGUMENT。

## 17. 安全考量

canonical action 由deterministic工具建立並存candidate registry；LLM傳來的action不用；不查網路、不移動真錢。

## 18. 驗收條件

seed A→C 3,000,000 minor；before270,000、after330,000、fee0、net60,000；付款300,000推薦card-a 6,000而非card-b 1,000。

## 19. 單元測試例

interest以Decimal：sum(min(balance,cap)*pref_bps + max(balance-cap,0)*standard_bps)*days/(10000*365)，全帳戶相加後ROUND_HALF_UP至1minor；before/after分別round，net=after-before-fees。cashback=min(floor(amount*rate_bps/10000),max(0,cap-used))；失資格卡不可排序勝出。

## 20. 整合測試例

C tool runner呼叫B函式→candidate registry→plan→confirm重新計算；任何fee或日期變化回409 REPLAN_REQUIRED。 參考 [TEST_PLAN](../TEST_PLAN.md)。

## 21. 明確不做

P1 複雜優惠門檻、多個候選比較；P2 solver全域最優、多幣、股市投資建議。

## 22. 建議實作檔案

backend/financial/deposits.py；backend/financial/payments.py；backend/financial/transfers.py；backend/tests/financial/test_optimization.py

以上皆為未來路徑；本規劃階段不建立產品程式。請依 [TEAM_ASSIGNMENTS](../TEAM_ASSIGNMENTS.md) ownership 開工。
