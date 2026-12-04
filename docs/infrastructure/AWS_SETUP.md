# AWS設定盤點與手動gate

本文件不是執行指令授權。本階段沒有呼叫AWS、部署、修改資源/IAM或寫入DynamoDB。OwnerC後續需依使用者明確授權操作。不要跑既有Lab的put/update/delete當connectivitytest。

| 項目 | 資料來源與目前狀態 | 後續人工確認 |
|---|---|---|
| Region us-west-2/Profile hackathon | 使用者提供 | 身分/到期時間/Region；不把credentials貼出 |
| Ubuntu/Python3.12/condafintech | 使用者提供；本次不安裝依賴 | 實作端確認version，不以host預設python代表conda |
| AmplifyHosting | 使用者稱已部署；repo無frontend/buildconfig | appid/domain/GitHubbranch/base/buildpath/SPAredirect |
| S3 | .env有S3_BUCKET_NAME欄位，未讀值 | private、blockpublicaccess；P0不依賴 |
| DynamoDB | .env有DYNAMODB_TABLE_NAME欄位，未讀值 | PKuser_id/SKrecord_id、Table狀態、允許Mockdata與transaction权限 |
| Lambda fintech-lab-function | 使用者先前提供，未雲端驗證 | 保留Lab；產品另選<FINFLOW_API_FUNCTION_NAME>，不要自動覆蓋 |
| APIGatewayHTTPAPI | 沒有repo或使用者確認證據 | APIID、routes、integration、CORS、JWTauthorizer |
| Bedrock | 沒有可用model/permissions證據 | us-west-2可用Converse/toolcalling的model或profile；記<VERIFIED_BEDROCK_MODEL_ID> |
| JWTidentityprovider | 未建立證據 | issuer/audience/submapping；若不可完成用controlledlocal |
| CloudWatch | 未確認 | 既有rolelogpermissions與loggroup，不自建權限 |

## 後續最小人工驗證順序

1. 競賽Console確認帳號與Region、臨時憑證期限；勿把AccessCode/keys貼到repo。
2. 只讀檢查Table/key、Labfunction、Amplify設定；記錄非機密結果。不要發明resourceARN/APIURL。
3. 手動用完全虛構prompt做一次Bedrockcall（先與全隊停止獨立Lab呼叫或共用ratecoordinator）；確認tooluse能力，不大量enablemodels。
4. 本地memoryclosedloop通過後才考慮cloud；需要seed/mockmutation或部署時另外授權、由人手動執行。
5. 公開backend前驗JWT與ownership；沒有auth就只local，不以CORS補漏洞。

需要的權限列表見IAM_PERMISSIONS；env見ENVIRONMENT_VARIABLES；部署/備份見DEPLOYMENT。
