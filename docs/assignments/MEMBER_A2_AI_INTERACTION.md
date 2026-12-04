# A2 — AI 互動與交易體驗 — 獨立開發任務書

這份 brief 可直接交給該成員的 coding agent。當前產物為規格；後續執行本 brief 才開始產品開發。

## Role and Mission

讓使用者看懂方案、主動確認，看到閉環結果；負責影片與Pitch敘事。

## Required Reading

- [MASTER_REQUIREMENTS.md](../MASTER_REQUIREMENTS.md)
- [DEVELOPMENT_GUIDELINES.md](../DEVELOPMENT_GUIDELINES.md)
- [FRONTEND.md](../requirements/FRONTEND.md)
- [AI_AGENT.md](../requirements/AI_AGENT.md)
- [FINANCIAL_PLAN_CONTRACT.md](../contracts/FINANCIAL_PLAN_CONTRACT.md)
- [API_CONTRACT.md](../contracts/API_CONTRACT.md)
- [DEMO_PLAN.md](../DEMO_PLAN.md)

## Scope of Work

P0聊天、toolstatus、方案卡、利息/付款比較、確認/取消、benefitsdisplay、影片script；P1安全提示；不改sharedclient或bootstrap。

## File Ownership — 可寫

frontend/src/components/agent/**、frontend/src/components/plans/**、frontend/src/components/benefits/**；P1 frontend/src/components/safety/**；docs/DEMO_PLAN.md協調。

## File Ownership — 可讀與禁止寫入

frontendpackage/lockfile/app/router/types/services/shared（A1管理）；backend/**；contracts/**；data/mock/**；AWS/IAM；labs/**。 所有共用contracts與其他module可讀；上述非owned範圍須先owner協調。

## Inputs

A1 sharedtypes/client/Button/Card/Amount與onStateChanged；canonicalchat/plan/confirm/errorfixtures。

## Outputs

AgentPanel、PlanCard、PaymentComparison、ConfirmationDialog、BenefitList；<=3分鐘影片與1分鐘Pitch稿。

## Interfaces

AgentPanel props {dashboard:DashboardResponse,onStateChanged:()=>Promise<void>}；PlanCard props {plan:FinancialPlan,onConfirmed:()=>Promise<void>}；從A1 services/api.ts呼叫，不直接fetch第二套API。新增付款比較可從CandidateResult.alternatives取得；若ChatResponse未提供alternatives，P0先以plan.reasoning顯示兩卡確定性比較，不擅自加field。

## Development Sequence

1. 用chat/planfixtures做靜態方案卡，完整列動作、費用、收益、限制與mode。
2. 接A1 client，建立chatpending/error；plan=null顯示澄清或無方案。
3. 實作explicitconfirm與cancel；首次點擊產生一個key，網路重試沿用，結果已確定才清除。
4. 處理expired/stale/unknowncommit；成功後awaitonStateChanged，全頁刷新。
5. 依DEMO_PLAN錄影、核對數字與字幕，保留fallback畫面。

## Task Checklist

- [ ] P0 用chat/planfixtures做靜態方案卡，完整列動作、費用、收益、限制與mode。
- [ ] P0 接A1 client，建立chatpending/error；plan=null顯示澄清或無方案。
- [ ] P0 實作explicitconfirm與cancel；首次點擊產生一個key，網路重試沿用，結果已確定才清除。
- [ ] P0 處理expired/stale/unknowncommit；成功後awaitonStateChanged，全頁刷新。
- [ ] P0 回報測試與整合限制，完成assignedhandoff。
- [ ] P1 僅在全部P0閉環穩定且C同意時間允許時進行。
- [ ] P2 不在本次交付實作。

## Mocking Strategy

直接用canonicalfixtures；向A1提出mockscenario需求，A2不可各自改sharedstate；可在componenttest注入fakeapi。

## Acceptance Criteria

chat不觸發confirm；使用者可取消；重複點擊不重送新key；timeout顯示查詢中；存款收益NT$600/年與付款NT$60來源清楚；所有模擬/模式標示。

## Testing

unit：所有planstatus顯示、approvedtrue、key重用、expired禁用、modebadge；manual：409replan、503unknown、cancel；integration：confirm成功後physical/virtual都刷新。

## Integration Instructions

與A1先鎖Props/client；交付components由A1掛router，A2不改app入口；與C確認timeout後GETplan流程。

## Handoff Requirements

元件exports、Props、畫面狀態清單、重試策略、影片位置與分享權限、剩餘問題；不宣稱尚未連線的AI為真推論。

## Coding Agent Constraints

1. 先讀 MASTER、此 brief、Schema/OpenAPI/tool/plan契約；只做assignedscope，P0先於P1/P2。
2. 不另定sharedmodels、不靜默修改publicinterface、不覆寫別人的檔案、不做unrelatedrefactor。
3. 不自動建立/修改/刪除AWS資源、不改IAM、不部署；雲端操作需另行明確授權。
4. 僅syntheticdata、無secret、無realfinance/biometrics；不執行真實交易；維持帳務invariants。
5. 跑相關tests，交付完成/未完成清單；回報blockeddependency與specdeviation，不把mock當實際整合。
6. 契約變更先提案給C，與受影響owner確認後同PR更新schema/examples/docs/tests。
