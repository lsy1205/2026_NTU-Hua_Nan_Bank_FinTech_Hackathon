# VIRTUAL_ACCOUNTS 模組規格

## 1. 模組概述

把錢的用途與實體銀行位置解耦，同時維持可追蹤的多對多 allocation。

## 2. 目的

把錢的用途與實體銀行位置解耦，同時維持可追蹤的多對多 allocation。 對外故事見 [PRODUCT_VISION](../PRODUCT_VISION.md)。

## 3. 主需求 IDs

FR-VA-001、FR-VA-002、NFR-DATA-001；優先級以 [MASTER_REQUIREMENTS](../MASTER_REQUIREMENTS.md) 為準。

## 4. Owner

B（logic）+ A1（UI）

## 5. 職責

B 寫矩陣驗證與 budget 計算；A1 顯示實體/用途切換、allocation breakdown、reserved 與 budget remaining。

## 6. 輸入

FinancialState.accounts/virtual_accounts/allocations；P1 reallocation action。

## 7. 輸出

BudgetResult；UI 用途卡與矩陣；不新增資產。

## 8. 資料模型

VirtualAccount、AccountAllocation、FinancialGoal、BudgetResult；欄位見 [DATA_SCHEMA](../contracts/DATA_SCHEMA.md)，不可另定。

## 9. API／函式介面

calculate_budget(state, virtual_account_id) -> BudgetResult；GET /virtual-accounts；P1 virtual_reallocation 經既有 plan confirm 執行，不新建 direct mutation endpoint。

[API contract](../contracts/API_CONTRACT.md)；[tool contract](../contracts/AGENT_TOOL_CONTRACT.md)。

## 10. 依賴

ACCOUNTING invariants、Schema、A1 shared client；無需 live AWS。

## 11. 功能需求

P0 固定 ABC；每 account allocation sum=balance；reserved 是 allocated 子集；可同一 bank 多用途、同一用途多 bank。P1 客製名稱／用途轉分配。

## 12. 非功能需求

NFR-DATA-001/NFR-SEC-001：相同輸入/時鐘結果可重現、無secret、無真實資料。純函式 <200ms 為測試目標；UI/API需可顯示忙碌與失敗，不無限等待。

## 13. P0／P1／P2

需求ID所列P0先完成；本模組其他等級：P1 自訂用途與編輯 UI；P2 多幣別、共同帳戶、投資部位。 若optional未做，不能阻擋主要閉環。

## 14. 實作方式

用(account_id,virtual_account_id)唯一 key；缺組合視為0、零列可省略；UI 顯示「用途調整」與「跨行搬移」不同文字；不可顯示兩者總額相加為資產。

## 15. 邊界情況

轉分配不得移動 reserved；保護用途只有使用者明示才可降低其額度；存款搬移只是變換 allocation 所在銀行、不減用途合計。

## 16. 錯誤處理

ALLOCATION_MISMATCH、RESERVE_EXCEEDS_ALLOCATION、BUDGET_EXCEEDED；不平衡 state 不准進入 optimizer。

## 17. 安全考量

前端 budget 是顯示資料，server 重新計算；不接受 client 任意傳 balances。

## 18. 驗收條件

初始用途3,000,000/10,000,000/2,000,000 minor；存款搬移後三數不變；付款後自由 spendable及budget_remaining均1,700,000、allocated仍2,000,000。

## 19. 單元測試例

生活 A3M 減1M、C加1M →用途不變；allocation比bank多1 minor拒絕；reserved300k不可被reallocation移走。

## 20. 整合測試例

confirm deposit → dashboard/virtual endpoints 用相同state_version刷新，矩陣與實體視角一致。 參考 [TEST_PLAN](../TEST_PLAN.md)。

## 21. 明確不做

P1 自訂用途與編輯 UI；P2 多幣別、共同帳戶、投資部位。

## 22. 建議實作檔案

backend/financial/budgets.py；backend/financial/validation.py；frontend/src/components/accounts/；backend/tests/financial/test_allocations.py

以上皆為未來路徑；本規劃階段不建立產品程式。請依 [TEAM_ASSIGNMENTS](../TEAM_ASSIGNMENTS.md) ownership 開工。
