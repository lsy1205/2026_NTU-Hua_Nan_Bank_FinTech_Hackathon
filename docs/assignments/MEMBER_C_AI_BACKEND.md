# C — AI、Backend 與整合技術負責人 — 獨立開發任務書

這份 brief 可直接交給該成員的 coding agent。當前產物為規格；後續執行本 brief 才開始產品開發。

## Role and Mission

守住共用介面、執行安全與整合路徑；不承擔其他三人的所有工作。

## Required Reading

- [MASTER_REQUIREMENTS.md](../MASTER_REQUIREMENTS.md)
- [DEVELOPMENT_GUIDELINES.md](../DEVELOPMENT_GUIDELINES.md)
- [SYSTEM_ARCHITECTURE.md](../SYSTEM_ARCHITECTURE.md)
- [API_CONTRACT.md](../contracts/API_CONTRACT.md)
- [DATA_SCHEMA.md](../contracts/DATA_SCHEMA.md)
- [AGENT_TOOL_CONTRACT.md](../contracts/AGENT_TOOL_CONTRACT.md)
- [FINANCIAL_PLAN_CONTRACT.md](../contracts/FINANCIAL_PLAN_CONTRACT.md)
- [SECURITY_AND_PRIVACY.md](../SECURITY_AND_PRIVACY.md)
- [INTEGRATION_PLAN.md](../INTEGRATION_PLAN.md)
- [AWS_SETUP.md](../infrastructure/AWS_SETUP.md)

## Scope of Work

P0models/errors、HTTPservice/localadapter、memory/Dynamorepository、Agent/tools/fallback、approve/idem/CAS、contractgovernance、手動cloud驗證與最後提交；先local再cloud。

## File Ownership — 可寫

backend/api/**、backend/agent/**、backend/repositories/**、backend/services/**、backend/models/**、backend/tests/api,agent,repositories/**；backend依賴檔；contracts/**；scripts/**；rootREADME/AGENTS；infra/docs整合文件。

## File Ownership — 可讀與禁止寫入

B backend/financial/**與data/mock/**；A1/A2frontend檔案；既有labs/**；.env/credentials；未經另行授權不得修改雲端資源/IAM。 所有共用contracts與其他module可讀；上述非owned範圍須先owner協調。

## Inputs

B純函式/seed；A1api client需求；user-providedAWSresourceclaims待驗證；canonicalcontracts。

## Outputs

九endpointlocalAPI、agenttools、explicitconfirmatomicservice、boundedBedrock或明示fallback、測試報告、手動部署步驟與可重現demo。

## Interfaces

以OpenAPI實作HTTP，不直接使用舊Labhandler格式；Bfunctions由toolcontract引用；memory與Dynamo實作同repository interface；C維護唯一DomainError(code,message)。

## Development Sequence

1. 建立schema validation/domainerror與memoryrepo，讓A1 mock對接不需cloud。
2. 接Btransferfunctions，先讓固定問句透過fallback產plan/confirm/refresh閉環。
3. 平行手動驗證Bedrockmodel/toolpermission與>=1.1scoordinator；接Converse，保留fallback。
4. 加入planlifecycle/idem/CAS/取消競態/提交未知讀取；整合付款與accounting。
5. 決定cloudJWTgate是否可完成；不可就local。cloud設定只在使用者另授權後手動操作。
6. featurefreeze、E2E、檢查影片/PDF/GitHub、17:15前提交。

## Task Checklist

- [ ] P0 建立schema validation/domainerror與memoryrepo，讓A1 mock對接不需cloud。
- [ ] P0 接Btransferfunctions，先讓固定問句透過fallback產plan/confirm/refresh閉環。
- [ ] P0 平行手動驗證Bedrockmodel/toolpermission與>=1.1scoordinator；接Converse，保留fallback。
- [ ] P0 加入planlifecycle/idem/CAS/取消競態/提交未知讀取；整合付款與accounting。
- [ ] P0 回報測試與整合限制，完成assignedhandoff。
- [ ] P1 僅在全部P0閉環穩定且C同意時間允許時進行。
- [ ] P2 不在本次交付實作。

## Mocking Strategy

fakeBtools按canonicalfixtures，fakeConverse回tool_use，memoryrepo用lock/CAS；AWSstub不連線；fixtures不是liveAI。

## Acceptance Criteria

不確認不動state；duplicate只執行一次；crossuser拒絕；cancel/confirm一方勝出；失敗無半筆；rate總量受控；localmode不依賴cloud才能運作。

## Testing

unit/schema/API/status/toolvalidation/repoCAS/unknowncommit；integration兩條P0+fallback切換；cloud手動只在另授權後讀取與Mock測試，不偷偷deploy。

## Integration Instructions

C合main但不重寫他人module；每天/各milestone同步契約v1.0.0；本次時間短，以完成一條slice為先；接口變更同PR同步schema/examples/docs。

## Handoff Requirements

可執行命令、envnames（非值）、testresults、實際可用infra證據、auth/modelmode、部署/備份步驟、功能cut與openrisks、submissionlinks由人填入。

## Coding Agent Constraints

1. 先讀 MASTER、此 brief、Schema/OpenAPI/tool/plan契約；只做assignedscope，P0先於P1/P2。
2. 不另定sharedmodels、不靜默修改publicinterface、不覆寫別人的檔案、不做unrelatedrefactor。
3. 不自動建立/修改/刪除AWS資源、不改IAM、不部署；雲端操作需另行明確授權。
4. 僅syntheticdata、無secret、無realfinance/biometrics；不執行真實交易；維持帳務invariants。
5. 跑相關tests，交付完成/未完成清單；回報blockeddependency與specdeviation，不把mock當實際整合。
6. 契約變更先提案給C，與受影響owner確認後同PR更新schema/examples/docs/tests。
