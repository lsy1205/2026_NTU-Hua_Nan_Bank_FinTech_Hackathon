# Environment variables

此表只定義名稱與非機密範例；沒有讀取/公開現有.env值。所有placeholder由C手動確認。

| 名稱 | 位置 | 必要性／預設 | 說明 |
|---|---|---|---|
| AWS_PROFILE | 本地backend/Lab | hackathon | 僅本地providerchain；Lambda不得設定profile |
| AWS_REGION | 本地/SDK | us-west-2 | Lambda由runtime提供，不手動覆寫reservedruntimeenv |
| DYNAMODB_TABLE_NAME | backend | cloud必要，<VERIFIED_TABLE_NAME> | memorymode不讀Table |
| S3_BUCKET_NAME | P1 backend | <VERIFIED_PRIVATE_BUCKET> | P0不用 |
| BEDROCK_MODEL_ID | backend | <VERIFIED_BEDROCK_MODEL_ID> | 不猜modelid或可用權限 |
| REPOSITORY_MODE | backend | memory / dynamodb | memory是本地fallback，不得Lambda用processmemory當DB |
| AI_MODE | backend | fallback_demo / bedrock | 回應與UI模式一致；真實bedrock才可標示 |
| ALLOW_FALLBACK_DEMO | backend | false；Demo可明確true | 模型不可用時允許truthfulfallback |
| AUTH_MODE | backend | local_demo / jwt | local_demo只bindloopback；cloud強制jwt |
| DEMO_USER_ID | backend | demo-user | JWTsub由serverallowlistmapping，不能client選 |
| JWT_ISSUER / JWT_AUDIENCE | API Gateway 與 Lambda | Cognito User Pool issuer／public app client ID | 兩端一致。Lambda 再比對 access token 的 `client_id`。 |
| JWT_SUBJECT | Lambda backend | <VERIFIED_SYNTHETIC_DEMO_SUBJECT> | 單一展示身分 allowlist；只信任 HTTP API 已驗證的 JWT claims，映射到 DEMO_USER_ID |
| JWT_REQUIRED_SCOPE | API Gateway 各 route 與 Lambda | `finflow/access` | Cognito resource server 的完整 scope，三方一致。 |
| ALLOWED_ORIGIN | APIinfra/localadapter | <VERIFIED_FRONTEND_ORIGIN> | 精確origin，CORS非auth；不設*給敏感API |
| VITE_API_MODE | frontend public | mock / live | build時固定，mock不呼cloud |
| VITE_API_BASE_URL | frontend public | http://127.0.0.1:8000或<VERIFIED_API_BASE_URL> | publiccloud不能指向評審機器的loopback後端；Amplifymock或錄local |
| VITE_APP_LABEL | frontend public | FinFlow Mock Demo | 醒目synthetic標示 |
| VITE_COGNITO_DOMAIN | frontend public | `https://<domain-prefix>.auth.us-west-2.amazoncognito.com` | Cognito Managed Login 的 HTTPS origin。 |
| VITE_COGNITO_CLIENT_ID | frontend public | public app client ID | 與 `JWT_AUDIENCE` 一致。 |
| VITE_COGNITO_SCOPE | frontend public | `finflow/access` | 與 `JWT_REQUIRED_SCOPE` 一致。 |

不能在frontend放AWS_ACCESS_KEY_ID/AWS_SECRET_ACCESS_KEY/AWS_SESSION_TOKEN，也不能把長效sharedAPIsecret放VITE_*。JWT access token從登入流程進memory，不記入.env或Git；P0local不需要登入。

Clock由service注入；testfrozenclock在testfixture或localdemo啟動參數設定，不把模擬時鐘用於真實credentialexpiry驗證。plan now+10min，UTC傳輸、臺灣時間顯示。未經授權不改現有.env。
