# 開發與協作規範

需求 NFR-COLLAB-001；ownership見TEAM_ASSIGNMENTS。Schema/OpenAPI為wire權威、MASTER為scope權威，不能用個人agent的推測替代。

## Repository與branch

當前只有README/.gitignoretracked，尚無package/部署設定，保留現有檔案與空Lab目錄。未來frontend用A1一次bootstrap；backend由C建立共用model/errors與依賴檔；B只寫purefinancial。不要四人各自從空repo初始化四個app。

main保持可demo；短支線codex/dashboard、codex/ai-interaction、codex/financial-engine、codex/agent-backend。每個milestone small PR，由C驗收；不要求新人學複雜GitFlow。只合自己ownedfiles；合併前rebase/merge main並跑相關tests。避免force-push共享branch；不要覆寫他人uncommittedwork。本階段沒有commit/branch操作。

## 契約變更

提出需求ID/受影響fields/相容性/fixture差異 → C+受影響owner確認 → bumpcontractversion（patch不改結構；新增optionalminor；破壞改major，Demo期盡量不破壞）→ 同PR更新machinecontracts、humanexplanation、examples與tests → C通知各owner。只有C可合sharedcontract改動。JSON與TS不能出現不同欄位名。

## Coding與依賴

Python3.12、snake_case、純函式financial無I/O；frontendTS保留wire snake_case。金額integer minor；展示才/100格式化。用注入clock，不在purefunctions隨機取now。IDs測試固定、live由C產生且unique；無隨機金融數值。

A1唯一管理frontend package/lockfile，選一種package manager（預設npm、未安裝）；C唯一管理backendrequirements；依賴變更先說明必要性。優先stdlibunittest與最少UI測試；不要引入solver/agentframework。這次規劃不安裝任何套件。後續安裝不等於授權cloud部署。

## Definition of Done

- 完成assignedP0及acceptance；schema/semantic/計算測試通過；兩條E2E是否完成如實記錄。
- 不含credentials/真個資/真金融資料；AI無執行權；cloud auth未完成不發布。
- 文件同步、envnames有說明、startup/test命令可重現。
- handoff包含files、interfaces、testresults、remainingrisks；影片與PDF需能開啟。

## 本階段邊界

只產文件、machinecontracts、examples；不產品實作、不裝依賴、不deploy、不改AWS/IAM、不commit、不執行舊Lab寫入腳本。新AGENTS也遵守此範圍。
