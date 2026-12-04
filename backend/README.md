# Member C Backend

目前可跑九個 API、本地 Memory 模擬閉環、bounded Bedrock adapter、DynamoDB adapter 與 Lambda HTTP API v2 adapter。實際 B 金融模組尚未交付；預設使用受限的 **fixture financial adapter**，只能演示固定案例，不能當成一般金融優化／帳務引擎。

## 環境

Python 3.12。相依清單為 `backend/requirements.txt`，僅 boto3 與 jsonschema；本次沒有安裝套件。請先確認自己的 interpreter 已具備套件：

```bash
conda activate fintech
python -c 'import boto3, jsonschema; print("dependencies ready")'
```

如果缺套件，需由環境擁有者依 requirements 準備；不會由啟動腳本自動安裝。此機 `fintech` 已有 boto3，jsonschema 在系統 Python 的 `/usr/lib/python3/dist-packages`；本次測試重用現有套件，命令見下方，不把此路徑寫進產品 runtime。

## 不需 AWS 的啟動方式

從專案根目錄：

```bash
ALLOW_FALLBACK_DEMO=true python scripts/local_demo.py --financial-mode fixture
```

預設綁定 `127.0.0.1:8000`，只接受本機 Host 與指定 Origin（預設 `http://localhost:5173`）。不載入 `.env`、不建立 SDK client，不建立或修改 AWS 資源。若環境已設定其他執行模式，請明確加上 `REPOSITORY_MODE=memory AI_MODE=fallback_demo AUTH_MODE=local_demo`。前端由 A1 設定 `VITE_API_MODE=live` 與 `VITE_API_BASE_URL=http://127.0.0.1:8000`，保留所有 Mock／fallback 標記。

此機可直接使用已具 jsonschema 的 `/usr/bin/python3`：

```bash
ALLOW_FALLBACK_DEMO=true /usr/bin/python3 scripts/local_demo.py --financial-mode fixture
```

重啟程序即重置 Memory 資料並產生新的 `demo_epoch`；前端需重新 GET `/dashboard`，不能沿用 fixture 的 `demo-001`。沒有公開 reset endpoint。

## 固定測試流程

1. GET `/dashboard`，取得當下 `demo_epoch` 與 `state_version`。
2. POST `/agent/chat`：message=`提高利息，保留兩萬元生活流動資金`，帶唯一 `client_request_id`、上述 epoch/version。
3. 檢視 pending proposal；確認後 POST `/plans/{plan_id}/confirm`，body 為 `approved: true`、epoch/version，header 帶至少八字元的 `Idempotency-Key`。重送必須沿用 key。
4. 預期 A/B/C 變成 20,000/80,000/50,000 元；ABC 用途合計不變；version=1。
5. 再送 `買三千元耳機應用哪張卡？`，version=1、新 client request ID；檢視並確認。預期 cash=150,000、reserve/liability=3,000、net/spendable=147,000 元，version=2。
6. 再問 `我還有多少可用預算`，version=2，回覆自由支出可用 17,000 元。

fixture 模式採精確的展示問句白名單，不忽略額外條件；任意金額、任意轉帳或已改變的 seed 會拒絕。這是 C 的整合 fake，並非 B 模組已完成。

## 離線 smoke 與測試

```bash
python scripts/backend_smoke.py
python -m unittest discover -s backend/tests -t . -v
```

此環境重用既有套件的完整測試命令：

```bash
PYTHONPATH=/usr/lib/python3/dist-packages /home/user/miniconda3/envs/fintech/bin/python -m unittest discover -s backend/tests -t . -v
```

測試使用 Mock／SDK service models；只有 HTTP transport tests 開 loopback socket，完全不連線 AWS。執行環境若禁止 socket，需要在允許 loopback 的環境執行 transport tests。報告見 `docs/MEMBER_C_HANDOFF.md`。

## 接入 B 模組

`ALLOW_FALLBACK_DEMO=true python scripts/local_demo.py --financial-mode module` 改用 `ModuleFinancialEngine`，依既有契約載入：

| 函式 | 待 B 提供的模組 |
|---|---|
| validate_state | backend.financial.validation |
| calculate_budget | backend.financial.budgets |
| optimize_deposits | backend.financial.deposits |
| recommend_payment | backend.financial.payments |
| plan_transfer | backend.financial.transfers |
| apply_actions | backend.financial.accounting |

signatures、Result schemas、`DomainError(code,message)` 完全遵守 shared contracts。`data/mock/seed.json` 若存在則唯讀載入；若不存在使用 canonical dashboard seed。apply_actions 不寫入、不增加版本；版本由 C commit 唯一增加。模組缺失不會偷偷改用 fixture。

## Bedrock／DynamoDB／Lambda

這些 adapter 已編寫及離線測試，**未連線驗證或部署**。選擇 Bedrock 需明確設定 `AI_MODE=bedrock`、`BEDROCK_MODEL_ID`；本機使用 `hackathon` profile／`us-west-2`，不保存憑證。必須停止其他獨立呼叫或統一團隊 gate；單一 local process gate 無法限制其他程序。

Lambda 必須 `REPOSITORY_MODE=dynamodb`、`AUTH_MODE=jwt`、實際 B 模組與有效設定；禁止 fixture、Memory 與本地 AWS Profile。只接受經 HTTP API JWT authorizer 驗證的 requestContext claims，再比對 issuer/audience/expiry 與固定 `JWT_SUBJECT` → `DEMO_USER_ID`。直接傳 Authorization header 不會被當成已驗證身分。HTTP API 的 JWT authorizer 與 Lambda invoke 邊界須由部署者手動確認。

Table 必須已具備服務自己的 synthetic state envelope，並非舊 Lab item：`user_id=demo-user`、`record_id=STATE#CURRENT`、`epoch`、`version`、`payload`（FinancialState JSON 字串）。程式不自動 seed。其他 items 為 PLAN／CHAT 及 SYSTEM RATE；不要把 Lab 的金融數字欄位當服務 snapshot。

本地 ZIP 打包（dependency directory 須由環境擁有者預先備妥完整相容套件，本腳本不安裝）：

```bash
python scripts/package_backend.py --dependencies-dir /tmp/finflow-dependencies --output /tmp/finflow-api.zip
```

Handler：`backend.api.lambda_handler.lambda_handler`。ZIP 含 root backend package、shared contracts 及準備好的 dependencies；不含 tests、Lab、`.env` 或 `.aws`。仍需手動檢查 dependency architecture／版本、雲端安全 gate 與 IAM，才可由使用者 Console 部署。現在不應直接部署：B 模組與雲端驗證尚缺。
