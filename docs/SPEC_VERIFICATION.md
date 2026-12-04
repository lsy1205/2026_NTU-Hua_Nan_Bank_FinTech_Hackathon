# 規格驗證紀錄

日期：2026-12-04（Asia/Taipei）。本紀錄驗證規劃產物，不代表產品或 AWS 測試通過。

## 已執行與通過

- 使用環境既有的 `jsonschema` 套件檢查 Draft 2020-12 Schema；未安裝新依賴。
- 18 份具名 JSON fixtures 通過對應 Schema 與日期格式驗證；manifest 列出各檔案對應 model。
- 九個 OpenAPI endpoints 的外部 schema references 可解析，內嵌 request/response examples 通過相應 Schema。未使用完整 OpenAPI 專用 validator，不能將此視為完整 OpenAPI conformance 認證。
- 十個 Agent tool input schemas 通過 Schema 結構檢查。
- Markdown 相對連結可解析、code fences 成對、需求 ID 均能回溯 MASTER；九份模組文件各有 22 節，四份任務書包含指定交付項目。
- 直接依 fixtures 核對初始與搬移後 allocation 守恆、最低餘額、reserve 與 liabilities；核對付款後 cash/reserve/spendable/net assets、receipt 與交易 expense。
- 以 Decimal 重算固定案例：年度利息 270,000 → 330,000 minor；30 天 22,192 → 27,123 minor；卡 A 回饋 6,000、卡 B 1,000 minor；付費搬移案例 after interest 329,955 minor。
- 負向 Schema 案例：`approved: "true"` 與非整數 `balance_minor` 被拒絕。
- `git diff --check` 通過；新增文字檔另檢查行尾空白。

## 尚未驗證

產品函式、HTTP server、Agent、UI、repository、實際 concurrency、AWS 身分／資源／權限、Bedrock 模型、JWT、部署、實際效能與錄影均尚未實作或測試。`TEST_PLAN.md` 是後續驗收規格，不能當成已通過的測試報告。

## 範圍稽核

本階段只更新 README、新增 AGENTS、docs、contracts 與 synthetic examples。沒有產品程式、套件安裝、雲端呼叫、資源／IAM 異動、部署或 Git commit。保留既有 `.env`、`.gitignore` 與空 Lab 目錄；只記錄 `.env` 欄位名稱，未公開值。

可重現檢查方式：依 examples/manifest 選取 Schema 的 `$defs` 驗證各 JSON；解析 OpenAPI 的 schema references 並驗證 examples；從 dashboard/confirm/payment fixtures 計算 ACCOUNTING 與 TEST_PLAN 的不變量。產品實作後由各 owner 加入所屬測試，並依 INTEGRATION_PLAN 重新驗收。
