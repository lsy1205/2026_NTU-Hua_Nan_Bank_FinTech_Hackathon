# A1 — Dashboard 與共用前端 — 獨立開發任務書

這份 brief 可直接交給該成員的 coding agent。當前產物為規格；後續執行本 brief 才開始產品開發。

## Role and Mission

把跨行現金與用途矩陣呈現清楚，提供 A2 可直接引用的共用前端基礎。

## Required Reading

- [MASTER_REQUIREMENTS.md](../MASTER_REQUIREMENTS.md)
- [DEVELOPMENT_GUIDELINES.md](../DEVELOPMENT_GUIDELINES.md)
- [FRONTEND.md](../requirements/FRONTEND.md)
- [VIRTUAL_ACCOUNTS.md](../requirements/VIRTUAL_ACCOUNTS.md)
- [API_CONTRACT.md](../contracts/API_CONTRACT.md)
- [DATA_SCHEMA.md](../contracts/DATA_SCHEMA.md)
- [MOCK_DATA_SPEC.md](../contracts/MOCK_DATA_SPEC.md)

## Scope of Work

P0 初始化 React/Vite/TypeScript/Tailwind；首頁/帳戶/ABC/history；shared types/client、mode切換與snapshotrefresh。P1 Recharts與可編用途。P2不做SSR或mobile。

## File Ownership — 可寫

frontend/package.json、frontend唯一lockfile、index.html、vite/tsconfig/tailwind configs；frontend/src/app/**、components/shared/**、components/dashboard/**、components/accounts/**、hooks/**、services/**、types/**、mocks/**。

## File Ownership — 可讀與禁止寫入

A2 的 components/agent,plans,benefits,safety；backend/**；contracts/**；AWS設定；labs/**；.env；root docs（需C協調）。 所有共用contracts與其他module可讀；上述非owned範圍須先owner協調。

## Inputs

contracts/examples/*.json；C 的API_CONTRACT；A2元件輸出。

## Outputs

可mock啟動SPA；shared Button/Card/Amount/StatusBadge；singleapi client；共享snapshotcontext；給A2的穩定Props與types。

## Interfaces

services/api.ts export api.getDashboard(),getAccounts(),getVirtualAccounts(),getTransactions(),getBenefits(),chat(ChatRequest),getPlan(plan_id),confirmPlan(plan_id,ConfirmRequest,key),cancelPlan(plan_id,CancelRequest)；每個Promise回對應schema model，不另包data。hooks/useFinancialState.ts expose {dashboard,loading,error,refresh}；A1傳 onStateChanged:()=>Promise<void> 給A2。

## Development Sequence

1. 先從schema建立types與canonical fixture loader，交A2最小shared元件與client interface。
2. 建立app/router/layout與mock dashboard，顯示NT$150,000及ABC。
3. 增加allocationbreakdown/reserve/budget/history；處理空、loading、error。
4. 整合A2 AgentPanel，confirm後用refresh取得完整snapshot，不在UI手工扣款。
5. 切livebaseURL；驗證mode標籤、409重新整理及錄影尺寸。

## Task Checklist

- [ ] P0 先從schema建立types與canonical fixture loader，交A2最小shared元件與client interface。
- [ ] P0 建立app/router/layout與mock dashboard，顯示NT$150,000及ABC。
- [ ] P0 增加allocationbreakdown/reserve/budget/history；處理空、loading、error。
- [ ] P0 整合A2 AgentPanel，confirm後用refresh取得完整snapshot，不在UI手工扣款。
- [ ] P0 回報測試與整合限制，完成assignedhandoff。
- [ ] P1 僅在全部P0閉環穩定且C同意時間允許時進行。
- [ ] P2 不在本次交付實作。

## Mocking Strategy

所有fixtures由sharedmock client讀；depositconfirm切到confirm.dashboard、version=1；payment mock需依同帳務預期產生version=2，不只顯示成功toast；不得假裝fixture是Bedrock。

## Acceptance Criteria

初始實體A50k/B80k/C20k、ABC30k/100k/20k；deposit後20k/80k/50k但ABC不變；1280x720看清；無secret；A2不必重定義types。

## Testing

unit：minor格式、allocations、empty/error、versionrefresh；manual：mode切換、keyboard可確認、過期不可confirm；integration：C API替換mock後UI無介面變更。

## Integration Instructions

先合sharedfoundation，再掛A2元件；只有A1改router/package/lockfile。每次整合回報fixture版本與clientmethod差異。

## Handoff Requirements

啟動/build命令、node/npm版本與實際lockfile、ownedfiles、已測畫面、API_BASE_URL範例（無secret）、mode限制、尚未實作項目。

## Coding Agent Constraints

1. 先讀 MASTER、此 brief、Schema/OpenAPI/tool/plan契約；只做assignedscope，P0先於P1/P2。
2. 不另定sharedmodels、不靜默修改publicinterface、不覆寫別人的檔案、不做unrelatedrefactor。
3. 不自動建立/修改/刪除AWS資源、不改IAM、不部署；雲端操作需另行明確授權。
4. 僅syntheticdata、無secret、無realfinance/biometrics；不執行真實交易；維持帳務invariants。
5. 跑相關tests，交付完成/未完成清單；回報blockeddependency與specdeviation，不把mock當實際整合。
6. 契約變更先提案給C，與受影響owner確認後同PR更新schema/examples/docs/tests。
