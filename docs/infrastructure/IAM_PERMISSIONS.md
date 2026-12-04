# IAM需求清單（不執行變更）

OwnerC；所有ARN/role名稱待確認。此文件不是policy建立程式、不保證競賽環境允許，也不修改既有角色。需要權限不足時記錄錯誤交由授權人員處理。

| 主體 | 最小能力需求 | scope與限制 |
|---|---|---|
| LambdaExecutionRole | dynamodb:GetItem/PutItem/UpdateItem、dynamodb:TransactWriteItems | 只<VERIFIED_TABLE_ARN>；包含state/plan/chatmapping/rateitems；實際policyaction與resource支援由C確認 |
| LambdaExecutionRole | bedrock:InvokeModel | 只已驗證model/profile及必要underlyingmodelARN；Converse用該能力，不開所有模型 |
| LambdaExecutionRole | logs:CreateLogStream/PutLogEvents | 專用loggroup；若需CreateLogGroup僅由人確認是否已存在或需授權 |
| API Gateway服務 | lambda:InvokeFunction | 函式resourcepolicy限定API/stage/routesourceARN；由人Console設定 |
| 本地開發者 | 手動read/invoke與授權後部署所需能力 | profilehackathon；不建立長效key，不擴大競賽role |
| P1文件功能 | s3:GetObject/PutObject | 只privatebucketprefix；不publicread、不在P0要求 |

不需要RDS/EC2/SageMaker/AppSync。publicJWTauthorizer需要已驗證issuer/audience，並非給frontendAWSkeys。最低權限是部署前檢查條件，不授權agent自動改IAM。

IAM並非prototype其他安全的替代：application仍驗owner、action、state、idempotency與limits。競賽預設role若更寬，不宣稱已符合leastprivilege，只記錄現況並限制應用行為。
