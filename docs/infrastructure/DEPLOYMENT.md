# 部署與本地回退（手動規劃）

規劃基線之後已完成 C 後端骨架，現況與啟動見 [backend README](../../backend/README.md) 及 [C handoff](../MEMBER_C_HANDOFF.md)。目前沒有經雲端驗證的可發布版本；B 金融模組尚缺，不要把 Lab 或離線測試當作 FinFlow 部署成功。

## Local先行

A1初始化frontend並記錄npm版本/lockfile/scripts後，提供install/dev/build命令。C 的本地命令已提供於 backend README；Memory fixture 模式可先開工，B 模組需再整合。localbackend只bind127.0.0.1，不開tunnel；frontendmockmode不必啟backend，locallivemode呼同OpenAPI。

## Frontend GitHub→Amplify

C與A1人工核對現有app的repo/branch（<VERIFIED_GITHUB_REPOSITORY>/<VERIFIED_BRANCH>）與frontendbasedirectory。Vite目標outputdist、staticSPA，預計npmci+npmbuild，但以A1實際scripts為準。設定SPA路由rewrite，env僅publicVITE_*；VITE_API_MODE=mock可獨立上線；live必須protectedAPIURL與auth整合已完成。不要自動建立app、更換branch或推commit觸發部署。

## Backend ZIP→Lambda→HTTP API

C未來在專用stagingdirectory打包APIhandler及所需backendpackages；handler實際名稱待C實作後記錄，不沿用Labhandler猜測。Python3.12、相容Linux與architecture；include相容boto3/botocore等依賴或明確使用runtimeSDK，不混裝不相容SDK。ZIProot要包含handler可import的package，不帶.env/.aws/tests/secrets。

由使用者Console手動部署<FINFLOW_API_FUNCTION_NAME>，配置env與既有ExecutionRole；HTTPAPIpayloadv2routes對應OpenAPI，JWTauthorizer、CORS精確origin、timeouts驗證。手動發一筆Mockflow前另確認授權。Labfunction與scripts保持原用途，不覆寫。

## Release gate與rollback

offline schema/unit/E2E過 → local錄影可跑 → auth與private資源已核對 → 人工部署 → read/Mocksmoke。任何gate失敗固定local，不公開未受保護API。保留上一個frontendbuild/backendzip與schema version；若要回退由人操作，不混用新schema舊seed。

## 到期與備份

12/4 17:15前本地保存code/lockfiles/contracts/seed/非機密envnames/影片/PDF與部署設定筆記；GitHub不含credential。21:00competitionAWS關閉清除，不依賴其保存程式或唯一Demo資料。不得備份真實敏感資料，本原型只synthetic。
