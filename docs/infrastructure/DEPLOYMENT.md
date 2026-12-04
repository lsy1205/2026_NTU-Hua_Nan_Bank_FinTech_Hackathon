# FinFlow AWS 整合手冊

流程為 **Amplify Hosting → API Gateway HTTP API → Lambda → DynamoDB／Bedrock**。Cognito User Pool 負責登入與發 access token。使用競賽環境提供的 `us-west-2`，先在 Console 核對實際資源及權限。沿用現有 Amplify app 的前提是 repo、branch 和網域吻合。FinFlow 需要專用 Lambda 與相容的 DynamoDB table，既有 Lab function 保留原用途。

## 1. Cognito 登入

1. 在 User Pool 建立 **public SPA app client**，選 Cognito 使用者目錄，啟用 **Authorization code grant**。設定 Managed Login 網域，app client 不設 secret。前端會自動送 `code_challenge_method=S256` 與 `state`。
2. 建立 resource server，identifier 填 `finflow`、scope name 填 `access`。App client 允許 `openid` 和 `finflow/access`。
3. 將 `https://<AMPLIFY_HOST>/` 同時列為 **Allowed callback URL** 與 **Allowed sign-out URL**。路徑為根目錄，含尾端 `/`。需要本機對雲端測試時，再加入 `http://localhost:5173/`，並在瀏覽器使用 `localhost`。
4. 使用 Cognito 管理帳號，可使用 Managed Login 註冊或由管理員建立帳號。具備正確 scope 的帳號使用自己的資料分區。已有單一展示帳號時，可保留它的 `sub` 作為 Lambda `JWT_SUBJECT`，延續該帳號的既有資料。完成登入才會載入 dashboard。登出會清除本機 token 並前往 Cognito `/logout`，回到登入頁可換帳號。Access token 只保存在記憶體，重整或到期會回登入頁。展示 app client 可設 15 分鐘有效期。

[AWS PKCE 指南](https://docs.aws.amazon.com/cognito/latest/developerguide/using-pkce-in-authorization-code.html) · [Cognito scope](https://docs.aws.amazon.com/cognito/latest/developerguide/cognito-user-pools-define-resource-servers.html) · [Cognito 登出](https://docs.aws.amazon.com/cognito/latest/developerguide/logout-endpoint.html)

## 2. DynamoDB 與合成資料

使用 FinFlow 專用 table，partition key 為 `user_id`（String），sort key 為 `record_id`（String）。由專案根目錄產生 typed JSON，這個步驟只讀版本控制內的合成 seed。

```bash
python scripts/prepare_demo_seed.py > /tmp/finflow-demo-seed.json
```

在 DynamoDB Console 用 DynamoDB JSON 格式建立該 item，或由已授權的人使用下列條件式寫入。現有 `demo-user`／`STATE#CURRENT` 若存在，先檢查是否為完整可用的 FinFlow 快照。條件式寫入遇到既有 item 會失敗並保留原快照。

```bash
aws dynamodb put-item --profile hackathon --region us-west-2 \
  --table-name <FINFLOW_TABLE> --item file:///tmp/finflow-demo-seed.json \
  --condition-expression 'attribute_not_exists(record_id)'
```

手動 seed 指令供原本映射到 `demo-user` 的展示帳號使用。新 Cognito 帳號首次存取時會從合成範本建立自己的版本 0 快照，並以條件式寫入保留已存在的資料。Item 的 `epoch`、`version` 及 `user_id` 須和完整 `payload` 一致。

## 3. Lambda 與 Bedrock

在同一 Region 建立 FinFlow 專用 Python 3.12 Lambda。ZIP 依賴必須適用 Amazon Linux 2023，架構要與函式相同。以下以 x86_64 為例，在已授權的打包環境準備依賴，再用現有打包腳本製作 ZIP。arm64 時將兩個 platform 標籤的 `x86_64` 改為 `aarch64`，並使用另一個乾淨的依賴目錄。

```bash
python3.12 -m pip install --requirement backend/requirements.txt \
  --target /tmp/finflow-lambda-deps-x86_64 --platform manylinux_2_28_x86_64 --platform manylinux2014_x86_64 \
  --python-version 3.12 --implementation cp --only-binary=:all:
python3.12 scripts/package_backend.py \
  --dependencies-dir /tmp/finflow-lambda-deps-x86_64 --output /tmp/finflow-api.zip
```

上傳 ZIP，handler 設 `backend.api.lambda_handler.lambda_handler`。函式使用授權的 execution role，限制為 FinFlow table、指定的 Bedrock model／inference profile 和 CloudWatch log 所需權限。DynamoDB transactional `Put` 的 IAM 權限是 `dynamodb:PutItem`。Bedrock 開關可先用 `AI_MODE=fallback_demo` 加 `ALLOW_FALLBACK_DEMO=true` 驗證登入和資金閉環，再切至 `bedrock` 驗證 Converse／tool calling。測真模型前先協調團隊停掉其他直接呼叫，或讓所有展示請求共用同一個 DynamoDB 限流 gate。

| Lambda 變數 | 值 |
|---|---|
| `AUTH_MODE` | `jwt` |
| `REPOSITORY_MODE` | `dynamodb` |
| `DYNAMODB_TABLE_NAME` | FinFlow 專用 table 名稱 |
| `DEMO_USER_ID` | `demo-user` |
| `JWT_ISSUER` | `https://cognito-idp.us-west-2.amazonaws.com/<USER_POOL_ID>` |
| `JWT_AUDIENCE` | Cognito public app client ID |
| `JWT_SUBJECT` | 選填，僅原展示帳號的 Cognito `sub`，用來保留原分區資料 |
| `JWT_REQUIRED_SCOPE` | `finflow/access` |
| `AI_MODE` | `fallback_demo` 或 `bedrock` |
| `ALLOW_FALLBACK_DEMO` | 固定腳本用 `true`。驗證真推論可先用 `false` |
| `BEDROCK_MODEL_ID` | 已確認支援 Converse 與 tool use 的 model ID／inference profile，僅 Bedrock 模式需要 |

[Lambda Python ZIP](https://docs.aws.amazon.com/lambda/latest/dg/python-package.html) · [DynamoDB transaction IAM](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/transaction-apis-iam.html) · [專案 IAM 權限](IAM_PERMISSIONS.md)

## 4. API Gateway HTTP API

使用 HTTP API、Lambda proxy integration、payload format `2.0`，優先用 `$default` **stage** 讓 invoke URL 不含 stage prefix。建立 JWT authorizer，identity source 設 `$request.header.Authorization`，Issuer 與 Audience 使用上表相同值。對這九條 route 各自掛上 authorizer 與 `finflow/access`。Lambda 只信任 API Gateway JWT context，再驗 `token_use=access`、client ID、scope、過期時間與展示用 `sub`。

```text
GET  /dashboard
GET  /accounts
GET  /virtual-accounts
GET  /transactions
GET  /benefits
POST /agent/chat
GET  /plans/{plan_id}
POST /plans/{plan_id}/confirm
POST /plans/{plan_id}/cancel
```

HTTP API 的 CORS origin 填 `https://<AMPLIFY_HOST>`，不含尾端 `/`。本機測雲端時可另列 `http://localhost:5173`。允許 `GET, POST, OPTIONS`，headers 含 `Authorization, Content-Type, Idempotency-Key`。由 API Gateway 處理 preflight。限制 Lambda resource policy 為本 HTTP API 來源，維持 Function URL 關閉，避免直接呼叫繞過 Gateway。對瀏覽器用 invoke URL，AWS 憑證留在 Console、CLI profile 或 execution role。

[HTTP API JWT authorizer](https://docs.aws.amazon.com/apigateway/latest/developerguide/http-api-jwt-authorizer.html) · [HTTP API CORS](https://docs.aws.amazon.com/apigateway/latest/developerguide/http-api-cors.html)

## 5. Amplify Hosting

將 Amplify 的 `AMPLIFY_MONOREPO_APP_ROOT` 設為 `frontend`，並使用 Node 22 build image。部署分支包含根目錄的 [amplify.yml](../../amplify.yml) 時，Amplify 會使用其中的設定。合入前也可以將同一份設定貼到 **Hosting → Build settings**。它從 repo 根目錄執行 build，讓 Vite 能讀取 `contracts/`，並以 `frontend/dist` 為發佈目錄。若產物缺少 `index.html`，build 會直接失敗。

若 log 顯示 `No index.html detected in deploy folder` 且路徑是 `frontend/src/`，先修正 build settings，再重跑前端部署。檢查 log 有 `npm --prefix frontend run build` 和 `dist/index.html`，並確認首頁回 HTTP 200。若先以純前端確認 hosting，可用 `VITE_API_MODE=mock`。驗收 Cognito 前，核對部署來源的 commit 已包含登入和 API 整合。

在 Amplify branch 環境設定公開值，重新 build 才會生效。

```dotenv
VITE_API_MODE=live
VITE_API_BASE_URL=https://<HTTP_API_ID>.execute-api.us-west-2.amazonaws.com
VITE_COGNITO_DOMAIN=https://<DOMAIN_PREFIX>.auth.us-west-2.amazoncognito.com
VITE_COGNITO_CLIENT_ID=<PUBLIC_APP_CLIENT_ID>
VITE_COGNITO_SCOPE=finflow/access
```

[Amplify monorepo 設定](https://docs.aws.amazon.com/amplify/latest/userguide/monorepo-configuration.html) · [Amplify 環境變數](https://docs.aws.amazon.com/amplify/latest/userguide/environment-variables.html)

## 6. 雲端驗收順序

1. 用無登入的 `GET /dashboard` 確認 `401`，用錯 scope 確認拒絕。兩個合法帳號分別讀取自己的初始快照，確認以另一個帳號讀取方案時回 `404`。在 CloudWatch 核對未授權請求沒有觸發金融或 Bedrock 流程。
2. 從 Amplify 網域登入展示帳號，Dashboard 成功取得版號 0。登出後回到 FinFlow 登入畫面。再用展示帳號登入，依序完成 NT$600 存款及 NT$60 付款方案，確認同 key 重送只執行一次。
3. 啟用 Bedrock 後重跑一條 chat，確認由 tool calling 產生待確認方案，且畫面標示與實際 mode 一致。雲端已驗證前，本機回退與啟動命令見 [後端 README](../../backend/README.md)。
