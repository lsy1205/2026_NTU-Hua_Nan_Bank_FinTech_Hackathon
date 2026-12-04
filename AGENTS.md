# FinFlow coding agents

- 先讀 `docs/MASTER_REQUIREMENTS.md`、自己的 `docs/assignments/` brief，以及 `docs/contracts/` 和根 `contracts/` 的共用資料/API/工具/Plan契約。
- 遵守 `docs/TEAM_ASSIGNMENTS.md` 的目錄ownership；只做assignedrequirements，P0先於P1/P2；不做無關重構，不覆寫他人工作。
- Schema/OpenAPI為欄位唯一權威；不另定sharedmodels、不靜默改publicinterfaces。變更依 `docs/DEVELOPMENT_GUIDELINES.md` 由C協調、更新文件/examples/tests並通知受影響owner。
- 只用syntheticdata；不提交secret/真個資/真金融或生理資料；不讀出/記錄credentials；frontend不可含AWSkeys。
- 永不執行真金融交易；AI僅規劃，使用者explicitapproval後才由deterministicservice模擬執行。保持資金/用途/reserve/liability/integerunit/CAS/idempotencyinvariants。
- 不自動建立/修改/刪除AWS資源、不改IAM、不部署；需另行明確授權。保留既有Lab與設定，不把它們當產品入口覆寫。
- 跑assignedtests並回報命令/結果、完成/未完成、contractchanges與integrationblockers；不能把mockrender視為計算或雲端成功。
- 已依使用者明確指令進入按角色實作階段；只實作該次指派的 scope。不得自動安裝套件、部署、操作雲端或 commit；相關依賴與待整合項目需記錄。C 的現況見 `docs/MEMBER_C_HANDOFF.md`。
