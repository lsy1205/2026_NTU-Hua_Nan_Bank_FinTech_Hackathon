# 安全、隱私與信任邊界

關聯NFR-SEC-001、FR-EXEC-001、FR-SAFE-001。以下是prototype要求，不能宣稱production合規或銀行授權已完成。

## P0必要

- 僅syntheticbank/user/transaction/benefit資料；不帶真帳號/個資/客戶金融資料/生理與健康資料。此規劃不讀出.env值、不抄憑證。
- 本地C使用AWS_PROFILE=hackathon與providerchain；Lambda只ExecutionRole，不指定profile、不寫credentials。VITE_*為公開build參數，不能塞secret。logs只記requestID/操作類別/status/latency，不記完整prompt、JWT、credentials、financialsnapshot。
- publicAPI所有route需JWTauthorizer與backendsub→demo-user授權mapping。client不可自選user。無auth只允許127.0.0.1controlleddemo，不開LAN/publictunnel。不用前端sharedpassword/APIkey或CORS當authentication。
- cloud部署gate包含privateS3、最小權限與requestthrottling；本階段僅文件，不修改IAM。若現有role權限不足，記錄並交人處理，不自己提權。
- schema與semanticvalidation涵蓋client/LLM/toolargs；權威financialstate由server讀取；Agent沒有execute工具；confirm必須人按且server驗證。
- actionsimmutable、每次execution重算、version/epoch/CAS、原子更新與持久化冪等；失敗不假裝已成功。
- 外部條款與模型輸出當untrusted，不讓其更改systempolicies或呼叫任意URL/code。以tool數值生成解釋，不信LLM心算。
- Bedrock全團隊callstarts>=1.1s；cloud原子ratecoordinator，不能只用每個Lambda的sleep。有限budget/timeouts，依賴不可用明示fallback。
- repo目前.gitignore只有.env/__pycache__；實作時C提案補.env.*（排除安全example）、*.pyc、前端build/node_modules等，先確認沒有需要保留的檔案。本階段保留原檔、不改既有設定。

## P1/P2與限制

P1安全module只合成訊號、不算詐騙機率；心率不是壓力/欺騙證明，正常值也不保證安全；不宣稱首創、醫療或防詐準確率。實際生理感測P2不納入本AWS。

正式金融產品另需bankconsent/法律與資安審查、正式KYC/授權、真實多用戶隔離、資料保留與刪除、完整ledger/稽核/對帳、恢復/監控/滲測、風險與模型評估；不以hackathon原型替代。

## 威脅與驗證

| 威脅 | Prototype控制 | 測試 |
|---|---|---|
| 偽造clientbalance/actions | 不接受權威欄位；serverplan | 額外field400 |
| promptinjection要求轉帳 | 無executiontool+explicitconfirm | 聊天不扣款 |
| 雙擊/網路重送 | serverreceipt+samekey | quota/expense只變一次 |
| staleplan/重置前plan | version+epoch+expiry | 409/410 |
| 任意公網消耗Bedrock | JWTmapping+ratelease | unauth不呼模型 |
| 暴露credentials | providerchain、env不入frontend | 手動檢視gitdiff；不print.env |
| submit未知 | rereadreceipt、同keyretry | 不另扣一筆 |
