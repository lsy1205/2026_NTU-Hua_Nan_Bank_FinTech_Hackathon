# 四人分工與 ownership

2+1+1 安排遵循使用者指定，不按性別或科系推定能力。姓名尚待對應；C 建議由熟練 AWS/Python/整合的開發者擔任。所有人先讀 MASTER、自己的 brief、共用契約。

| 成員 | 主要交付 | 唯一寫入範圍 | 開工入口 |
|---|---|---|---|
| A1 | SPA骨架、dashboard、實體/ABC、history、共用types/client/design | frontend configs、app、shared/dashboard/accounts、hooks、services、types、mocks | [A1 brief](assignments/MEMBER_A1_DASHBOARD.md) |
| A2 | chat、方案、比較、確認、benefits、Demo影片 | frontend components/agent,plans,benefits；P1 safety | [A2 brief](assignments/MEMBER_A2_AI_INTERACTION.md) |
| B | synthetic資料、bankadapter、確定性金融/帳務、單測；一頁PDF內容 | backend/financial、backend/tests/financial、data/mock | [B brief](assignments/MEMBER_B_FINANCIAL_LOGIC.md) |
| C | schema/API governance、Agent、backend、repo、手動cloud整合、提交 | backend/api,agent,repositories,services,models；其他backendtests；contracts、scripts；infra文件 | [C brief](assignments/MEMBER_C_AI_BACKEND.md) |

A1 是 package.json/lockfile/Vite/Tailwind config/router/shared types/API client 唯一 owner。A2 需要修改時提出 patch 建議，由 A1 合入；A2 不各自跑初始化覆蓋 frontend。B 不自創 API，不編 boto3；C 不要求 B 等待雲端。C 維護 backend依賴檔與shared DomainError/schema models，B 可在其未就緒時用 brief 指定的fake，後續一次切換。

契約與 canonical examples 由 C 管；B 提案數值變更須 C 確認並同步兩位前端。根 README/AGENTS 和 docs/MASTER 由 C 維護；每人可更新自己的brief進度與ownedmodule文件，跨文件影響須通知C。docs/DEMO_PLAN.md 由 A2 協調，B 審數值、C 審事實。

影片 owner A2、錄影操作 A1；單頁橫式 PDF owner B（內容/數字），A2可協助排版；GitHub/權限/最終提交 owner C。四人都要參加彩排，17:30–19:30 全體到場（依使用者提供活動信件）。不由本階段自動聯繫任何人。

branch 建議 codex/dashboard、codex/ai-interaction、codex/financial-engine、codex/agent-backend → main，由 C 依契約+測試整合；不在本階段建立分支或commit。
