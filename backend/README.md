# Member C Backend

本機入口預設接 B 的金融引擎與 Memory repository，已有存款及付款兩條 HTTP 閉環。九個 API 共用 v1 契約。固定展示問句使用 `fallback_demo`，不呼叫 Bedrock。

## 環境

Python 3.12。相依清單為 `backend/requirements.txt`，僅 boto3 與 jsonschema；本次沒有安裝套件。請先確認自己的 interpreter 已具備套件：

```bash
conda activate finflow
python -c 'import boto3, jsonschema; print("dependencies ready")'
```

整合測試使用本機既有的 `finflow` Conda 環境（Python 3.12.16）。如果缺套件，請依 requirements 準備相依套件，啟動腳本不會自動安裝。

## 不需 AWS 的啟動方式

從專案根目錄：

```bash
REPOSITORY_MODE=memory AI_MODE=fallback_demo AUTH_MODE=local_demo ALLOW_FALLBACK_DEMO=true python scripts/local_demo.py
```

API 綁定 `127.0.0.1:8000`，只接受本機 Host 與指定 Origin（預設 `http://127.0.0.1:5173`）。若前端換埠或使用 `localhost`，請將 `ALLOWED_ORIGIN` 設成瀏覽器網址的精確 origin。

前端相依套件備妥後，在另一個終端從專案根目錄執行，再開啟 `http://127.0.0.1:5173`。

```bash
VITE_API_MODE=live VITE_API_BASE_URL=http://127.0.0.1:8000 npm --prefix frontend run dev -- --strictPort
```

重啟程序即重置 Memory 資料並產生新的 `demo_epoch`；前端需重新 GET `/dashboard`，不能沿用 fixture 的 `demo-001`。沒有公開 reset endpoint。

## 固定測試流程

1. GET `/dashboard`，取得當下 `demo_epoch` 與 `state_version`。
2. POST `/agent/chat`：message=`提高利息，保留兩萬元生活流動資金`，帶唯一 `client_request_id`、上述 epoch/version。
3. 檢視 pending proposal；確認後 POST `/plans/{plan_id}/confirm`，body 為 `approved: true`、epoch/version，header 帶至少八字元的 `Idempotency-Key`。重送必須沿用 key。
4. 預期 A/B/C 變成 20,000/80,000/50,000 元；ABC 用途合計不變；version=1。
5. 再送 `買三千元耳機應用哪張卡？`，version=1、新 client request ID；檢視並確認。預期 cash=150,000、reserve/liability=3,000、net/spendable=147,000 元，version=2。
6. 再問 `我還有多少可用預算`，version=2，回覆自由支出可用 17,000 元。

`fallback_demo` 只解析固定問句。若要重跑 C 的舊測試基準，可在啟動時指定 `--financial-mode fixture`。

## 離線 smoke 與測試

```bash
python scripts/backend_smoke.py --financial-mode module
python scripts/backend_smoke.py --financial-mode fixture
python -m unittest discover -s backend/tests -t . -v
```

測試使用 Mock／SDK service models；只有 HTTP transport tests 開 loopback socket，完全不連線 AWS。執行環境若禁止 socket，需要在允許 loopback 的環境執行 transport tests。報告見 `docs/MEMBER_C_HANDOFF.md`。

## B 模組介面

`ModuleFinancialEngine` 依既有契約載入以下函式。

| 函式 | B 模組 |
|---|---|
| validate_state | backend.financial.validation |
| calculate_budget | backend.financial.budgets |
| optimize_deposits | backend.financial.deposits |
| recommend_payment | backend.financial.payments |
| plan_transfer | backend.financial.transfers |
| apply_actions | backend.financial.accounting |

`data/mock/seed.json` 若存在則唯讀載入，缺檔時使用 canonical dashboard seed。`apply_actions` 計算新快照，由 C 原子提交並加一次版本。`GET /transactions` 顯示最近 50 筆，帳務快照保留完整歷史。引擎的上限為 200 筆，超出就拒絕新增交易並保留原快照。

## Bedrock／DynamoDB／Lambda

這些 adapter 已編寫及離線測試，**未連線驗證或部署**。選擇 Bedrock 需明確設定 `AI_MODE=bedrock`、`BEDROCK_MODEL_ID`；本機使用 `hackathon` profile／`us-west-2`，不保存憑證。必須停止其他獨立呼叫或統一團隊 gate；單一 local process gate 無法限制其他程序。

Lambda 使用 `REPOSITORY_MODE=dynamodb`、`AUTH_MODE=jwt`、B 模組和 Execution Role。API Gateway JWT authorizer 驗證 Cognito 簽章，Lambda 再確認 `token_use=access`、issuer、client ID、scope、到期時間與固定 `JWT_SUBJECT`，映射至 `DEMO_USER_ID`。部署者須限制 Lambda invoke 邊界。設定步驟見 [AWS 整合手冊](../docs/infrastructure/DEPLOYMENT.md)。

Table 必須已具備服務自己的 synthetic state envelope，並非舊 Lab item：`user_id=demo-user`、`record_id=STATE#CURRENT`、`epoch`、`version`、`payload`（FinancialState JSON 字串）。程式不自動 seed。其他 items 為 PLAN／CHAT 及 SYSTEM RATE；不要把 Lab 的金融數字欄位當服務 snapshot。

本地 ZIP 打包（dependency directory 須由環境擁有者預先備妥完整相容套件，本腳本不安裝）：

```bash
python scripts/package_backend.py --dependencies-dir /tmp/finflow-dependencies --output /tmp/finflow-api.zip
```

Handler 為 `backend.api.lambda_handler.lambda_handler`。ZIP 含 root backend package、shared contracts 及準備好的 dependencies。部署前仍需手動驗證 Lambda 相依套件架構、JWT gate、IAM 權限與雲端整合。
