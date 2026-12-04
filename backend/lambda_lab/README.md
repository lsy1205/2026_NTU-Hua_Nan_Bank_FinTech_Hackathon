# Lambda 最小 Lab

僅測試直接呼叫 Lambda、加法及讀取既有 DynamoDB Mock Data。不含正式產品或 API Gateway，不建立、修改或刪除 AWS 資源，也不修改 IAM。

## 本地環境

在專案根目錄執行：

```bash
conda activate fintech
python -c 'import boto3; print(boto3.__version__)'
```

若缺少 boto3，執行 `python -m pip install boto3`。本地腳本使用 `hackathon` Profile、`us-west-2`，不讀取 `.env`。請在本機既有 AWS 設定中管理有效的競賽臨時憑證，不要放進程式、ZIP 或 Git。

## 打包與 Console 手動部署

在專案根目錄執行，覆寫本地 ZIP；只包含 Handler，並放在 ZIP 根目錄：

```bash
python -m zipfile -c backend/lambda_lab/function.zip backend/lambda_lab/lambda_function.py
python -m zipfile -l backend/lambda_lab/function.zip
```

ZIP 應只有 `lambda_function.py`。最小 Lab 使用 Lambda runtime 內建 boto3，沒有其他第三方相依套件。

由你在 AWS Console 手動確認／設定：

1. Region：`us-west-2`，既有函式：`fintech-lab-function`。
2. 上傳 `backend/lambda_lab/function.zip`；Runtime：Python 3.12；Handler：`lambda_function.lambda_handler`。
3. Environment variables：`DYNAMODB_TABLE_NAME` 設成既有測試 Table 名稱。
4. Lambda 使用既有 Execution Role，不設定本地 Profile 或憑證。若 Role 缺少讀取 Table 或寫入 CloudWatch Logs 的權限，記錄錯誤並洽 Lab 管理者；本 Lab 不變更 IAM。

## 三種測試

JSON 直接作為 Console Test event，不包在 API Gateway 的 `body` 裡。本地命令在專案根目錄執行。

```json
{"operation": "hello"}
```

```bash
python labs/05_lambda.py hello
```

預期 200，body 含 `Hello from AWS Lambda`。空 event `{}` 預設 hello。

```json
{"operation": "add", "a": 50, "b": 20}
```

```bash
python labs/05_lambda.py add --a 50 --b 20
```

預期 200，result 為 70；缺少數值、字串、布林或非有限數值回傳 400。

```json
{"operation": "get_item", "user_id": "lab-user001", "record_id": "ACCOUNT#B"}
```

```bash
python labs/05_lambda.py get_item --user-id lab-user001 --record-id 'ACCOUNT#B'
```

只讀取既有 Mock item，不插入資料。只使用已建立的虛構測試資料，不傳入真實個資或交易資料。找不到 item 回傳 404。

注意：現有 `labs/04_dynamodb.py` 最後會刪除它建立的 item，所以這個 key 可能已不存在。404 不一定是設定錯誤；可改用另一個既有 Mock key。不要為此重跑會寫入／刪除資料的腳本。

## 回應與錯誤

Handler 回傳 `statusCode`、`headers` 和 JSON 字串 `body`。整數 Decimal 轉成 JSON 整數；小數 Decimal 轉成字串以保留精度，例如 `Decimal("12.34")` → `"12.34"`，支援巢狀欄位。

400：輸入錯誤；404：item 不存在；500：缺少環境變數或未預期錯誤；502：AWS SDK 呼叫失敗。例外詳細資訊記錄在日誌，回應不暴露內部例外。日誌記錄 request ID，不主動記錄 event、item 或憑證；CloudWatch Logs 需既有 Role 權限。

本地腳本檢查 Invoke 的 `FunctionError` 與 Handler 的 `statusCode`；失敗退出碼為 1。Invoke API 成功不等於 Handler 成功；本地不自動重試呼叫。

## 離線驗證

```bash
python -m unittest discover -s backend/lambda_lab -p 'test_*.py' -v
```

測試使用 Mock，不需要 AWS 憑證或網路，不會操作 AWS 資源。

參考：[Python Handler 與內建 boto3](https://docs.aws.amazon.com/lambda/latest/dg/python-handler.html)、[ZIP 打包規範](https://docs.aws.amazon.com/lambda/latest/dg/python-package.html)、[Invoke 與 FunctionError](https://docs.aws.amazon.com/boto3/latest/reference/services/lambda/client/invoke.html)。
