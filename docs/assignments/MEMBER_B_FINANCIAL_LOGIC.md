# B — 金融資料、優化與帳務 — 獨立開發任務書

這份 brief 可直接交給該成員的 coding agent。當前產物為規格；後續執行本 brief 才開始產品開發。

## Role and Mission

提供可用精確輸入/輸出驗證的金融工具；不用等AWS或UI即可開發。

## Required Reading

- [MASTER_REQUIREMENTS.md](../MASTER_REQUIREMENTS.md)
- [DEVELOPMENT_GUIDELINES.md](../DEVELOPMENT_GUIDELINES.md)
- [OPEN_FINANCE.md](../requirements/OPEN_FINANCE.md)
- [VIRTUAL_ACCOUNTS.md](../requirements/VIRTUAL_ACCOUNTS.md)
- [FINANCIAL_OPTIMIZATION.md](../requirements/FINANCIAL_OPTIMIZATION.md)
- [FINANCIAL_BENEFITS.md](../requirements/FINANCIAL_BENEFITS.md)
- [ACCOUNTING.md](../requirements/ACCOUNTING.md)
- [AGENT_TOOL_CONTRACT.md](../contracts/AGENT_TOOL_CONTRACT.md)
- [MOCK_DATA_SPEC.md](../contracts/MOCK_DATA_SPEC.md)
- [TEST_PLAN.md](../TEST_PLAN.md)

## Scope of Work

P0 Mockseed/providers、budget/interest/cashback/fee、transfercandidate、validate_state/apply_actions及tests；P1customallocation/safety；單頁PDF內容。

## File Ownership — 可寫

backend/financial/**、backend/tests/financial/**、data/mock/**；docs/requirements對應B模組可提案更新；PDF內容依DEMO_PLAN。

## File Ownership — 可讀與禁止寫入

backend/api,agent,models,repositories,services；contracts/**；frontend/**；AWS/IAM；labs/**；backend依賴檔由C管理。 所有共用contracts與其他module可讀；上述非owned範圍須先owner協調。

## Inputs

sharedschema/fixtures、C共同DomainError契約、注入now；全部為Python dict與integer。

## Outputs

toolcontract的七個purefunctions+providers；schema-validseed；精確unitcases；一頁PDF內容與數值核對。

## Interfaces

normalize_bank_data、validate_state、calculate_budget、optimize_deposits、recommend_payment、plan_transfer、apply_actions，參數/Result逐一遵循AGENT_TOOL_CONTRACT；不得讓apply_actions寫DB或加version。

## Development Sequence

1. 先把dashboard.state轉成seed與三個providerrawfixtures；實作validate_state與budget。
2. 做deposit與transfer，測expectedA→C30k/freequota/yearbenefit600。
3. 做apply_actions bank_transfer，提供C可跑通第一條slice。
4. 做cardrecommendation/cardpurchase/reserve/cardpayment與rollbacktests。
5. 交付functiontest指令、簡短使用範例及PDF確定性數字；P0完成才做P1。

## Task Checklist

- [x] P0 先把dashboard.state轉成seed與三個providerrawfixtures；實作validate_state與budget。
- [x] P0 做deposit與transfer，測expectedA→C30k/freequota/yearbenefit600。
- [x] P0 做apply_actions bank_transfer，提供C可跑通第一條slice。
- [x] P0 做cardrecommendation/cardpurchase/reserve/cardpayment與rollbacktests。
- [x] P0 回報測試與整合限制，完成assignedhandoff（見 backend/financial/README.md；與C的實際整合尚待進行）。
- [ ] P1 僅在全部P0閉環穩定且C同意時間允許時進行。
- [ ] P2 不在本次交付實作。

## Mocking Strategy

stdlibunittest即可，不必裝solver；用固定時鐘與deepcopyseed；C尚未提供DomainError時在teststub使用相同code/message，不發布第二套錯誤model。

## Acceptance Criteria

seed與goldenfixtures一致；所有TEST_PLAN金融案例精確通過；input不被改寫；noI/O；無float帳務；不能只給硬編碼seed答案，changedbalance/fee案例也要過。

## Testing

unit：守恆/費用/上限/資格/預算/額度/保留款/atomicrollback；integration：C呼叫實際functions形成schema-validplan與newstate；比較canonicalresults。

## Integration Instructions

先交validate_state/applytransfer給C，再擴充payment；不自行變更PlanAction欄位；用smallPR按功能合入。

## Handoff Requirements

函式清單與signatures、seedversion、test命令與結果、rounding/heuristic限制、未支援case、PDF內容草稿；noAWS操作。

## Coding Agent Constraints

1. 先讀 MASTER、此 brief、Schema/OpenAPI/tool/plan契約；只做assignedscope，P0先於P1/P2。
2. 不另定sharedmodels、不靜默修改publicinterface、不覆寫別人的檔案、不做unrelatedrefactor。
3. 不自動建立/修改/刪除AWS資源、不改IAM、不部署；雲端操作需另行明確授權。
4. 僅syntheticdata、無secret、無realfinance/biometrics；不執行真實交易；維持帳務invariants。
5. 跑相關tests，交付完成/未完成清單；回報blockeddependency與specdeviation，不把mock當實際整合。
6. 契約變更先提案給C，與受影響owner確認後同PR更新schema/examples/docs/tests。
