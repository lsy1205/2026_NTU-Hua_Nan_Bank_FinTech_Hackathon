# Member C 實作交接

日期：2026-12-04（Asia/Taipei）。使用者已明確授權 C 角色開始實作。本文件是實作狀態，不取代 MASTER 或 shared contracts。API／Schema／tools 的 v1.0.0 未變更。

## 本機整合驗收

- 本機入口預設使用 B 引擎，另可明確選 fixture。CORS 預設 origin 與 Vite 的 `http://127.0.0.1:5173` 一致。啟動指令見 [backend README](../backend/README.md)。本次瀏覽器驗收用 API port `8001`，因為 `8000` 已使用。
- Python 3.12.16 的 `python -m unittest discover -s backend/tests -t .` 共 170 個測試通過。B 引擎的 HTTP 測試涵蓋規劃時 snapshot 不變、存款與付款、confirm 同 key 重播、競爭方案回 `STALE_STATE`、dashboard 回讀與預算。`python scripts/backend_smoke.py --financial-mode module` 及 `--financial-mode fixture` 均通過。
- `npm --prefix frontend test` 共 137 個測試通過。`npm --prefix frontend run typecheck` 及 live mode build 通過。
- 瀏覽器以連線模式完成兩次模擬確認。存款年息多 NT$600，付款建議卡 A 回饋 NT$60，卡 B 剩餘上限 NT$10。版本升至 2，現金 NT$150,000，卡費保留與負債各 NT$3,000，淨資產 NT$147,000，自由支出可用 NT$17,000，交易紀錄有 2 筆。
- `GET /transactions` 只回最近 50 筆，持久化快照保留帳務歷史。已測 50→51 筆可提交，以及 200 筆時拒絕新增且快照不變。B 的 seed 在每次啟動換新 epoch，存款及付款後的快照都通過 B 驗證。
- 尚待真 Bedrock、團隊限流、DynamoDB、JWT 與雲端端到端驗證。手續費授權參數維持 Python-only，A2 以 `plan.reasoning` 顯示兩張卡的比較。前端手動記帳維持瀏覽器本機資料。

## C 初版交接紀錄

| 需求 | C 交付 | 現況 |
|---|---|---|
| FR-API-001 | 九個 routes、共用錯誤、嚴格 JSON/Schema validation、local HTTP adapter | 離線／loopback 驗證 |
| FR-PLAN-001 | immutable 提案、request-local candidate registry、10 分鐘期限、取消、chat request 去重 | 已測 pending/expired/cancelled；重送 chat 不再次推論 |
| FR-EXEC-001 | explicit approval、重算候選、版本/epoch、同 key 重播、不同 key 拒絕、提交未知讀回 receipt | Memory 並行與失敗情境已測；DynamoDB 為離線 adapter 測試 |
| FR-AGENT-001 | 十工具白名單、Converse 最多兩輪／四工具、toolResult ID、模型輸出防護、opt-in fallback | fake Converse 與 SDK request model 驗證；未調用真模型 |
| NFR-SEC-001 | local loopback/Origin/Host gate；Lambda 僅接受可信 authorizer claims + issuer/audience/expiry/sub mapping | adapter 行為已測；真 JWT authorizer 尚未配置驗證 |
| NFR-DATA-001 | authoritative JSON Schema、整數 minor、bounded snapshot、atomic Repository 介面 | 不另定 wire models；B 金融守恆引擎待整合 |
| NFR-DEMO-001 | 固定存款→付款→更新預算的 fixture 閉環與無網路 smoke | 可獨立開發；不是一般化金融算法驗證 |

未觸碰 `frontend/`、`backend/financial/`、`data/mock/`、Lab、`.env`、既有 AWS 資源與 IAM；未安裝套件、部署或 commit。沒有建立 user-owned chats／subagents，也未透過工具聯繫隊員。

## 實作檔案與入口

- `backend/models/`：從 shared Schema 驗證、共用 `DomainError(code,message)`、UTC clock。
- `backend/services/application.py`：九端點 use cases、revalidation、批准與原子執行。
- `backend/services/financial_adapter.py`：B module adapter 與受限 FixtureFinancialEngine。
- `backend/repositories/`：Memory lock/CAS、DynamoDB conditional writes/transaction/receipt。
- `backend/agent/`：工具 registry、固定 fallback、Bedrock Converse 與 rate gates。
- `backend/api/`：HTTP dispatcher、loopback server、composition、Lambda HTTP API v2 handler。
- `backend/tests/api/`、`backend/tests/agent/`、`backend/tests/repositories/`：C 測試。
- `scripts/local_demo.py`、`scripts/backend_smoke.py`、`scripts/package_backend.py`：本機展示、無網路 smoke、僅本地 ZIP 打包。
- [backend README](../backend/README.md)：命令、mode 與接入方式。

## 啟動與驗證

本機已有 jsonschema 的系統 Python 可直接啟動：

```bash
ALLOW_FALLBACK_DEMO=true /usr/bin/python3 scripts/local_demo.py --financial-mode fixture
```

也可使用已準備相依套件的 Python 3.12 `fintech` 環境。預設只綁定 127.0.0.1:8000，不載入 `.env`，不連線 AWS。

```bash
/usr/bin/python3 scripts/backend_smoke.py
PYTHONPATH=/usr/lib/python3/dist-packages /home/user/miniconda3/envs/fintech/bin/python -m unittest discover -s backend/tests -t . -v
```

測試的 PYTHONPATH 僅重用本機既有 jsonschema；產品程式不硬編碼套件路徑。SDK request shapes 透過 botocore service models 檢查，不建立有憑證的 client。

測試涵蓋固定兩場景、九端點、重複與並行確認、不同方案 CAS、confirm/cancel race、取消、過期、stale/reset、提交未知、錯誤遮蔽、tool argument validation、工具預算、deadline、fallback opt-in、rate gate、DynamoDB transaction request shape、Lambda claims、實際 loopback HTTP 與 ZIP layout。

本次最終結果：上述完整命令執行 **48 tests，全部通過、無 skip**，Python 3.12.16／boto3 1.44.18。由於沙箱禁止建立 socket，loopback transport tests 在經批准的沙箱外環境執行，仍未連線 AWS。另通過 smoke、Python 語法、Markdown 相對連結與 `git diff --check`；shared contracts 與 `.gitignore` 無 diff。

本次 smoke 結果（TWD minor units）：

- 存款執行 version=1：cash=15,000,000、reserve/liability=0，A/B/C=2,000,000/8,000,000/5,000,000；ABC 用途合計不變。
- 刷卡執行 version=2：cash=15,000,000、reserve/liability=300,000、spendable/net=14,700,000；自由預算剩1,700,000。

## 假設與明確限制

1. 單一 synthetic demo-user；local Memory 資料僅存於程序。重啟更換 epoch，不沿用舊方案；前端必須先 GET dashboard。
2. FixtureFinancialEngine 只接受原 seed、固定 deposit 及其後三千元耳機購買；其他條件 fail closed。它沒有實作 B 的利息／回饋／帳務一般算法，不可宣稱 B 已交付。
3. fallback 是精確問句白名單的展示腳本，不推測額外限制。自然語言參數抽取需要 Bedrock + 實際 B tools；若模型不可用，只有 allow flag 才會明示切換 fallback。
4. DynamoDB 對兩個不同 items 做條件式 transaction；plan 內持久化 receipt。只測過 SDK request shapes／Mock 例外，未驗證真 DynamoDB 的整合語意與既有權限。
5. cloud 不自動 seed。Table 必須已有專用 state envelope，`payload` 為 JSON 字串、top-level 有 version/epoch。Lab item 不能直接當 state。
6. chat 同 ID/同 payload 返回原回應；若當時方案之後執行，請用 GET plan 查最新 status。failed/pending tombstone 防止未確認的重新 inference；失敗後由使用者明確送出新 ID，沒有無界自動重試。
7. Bedrock SDK 不自動 retry；local gate 只約束單一程序。團隊必須停止其他 Lab/API 獨立呼叫或統一使用 Dynamo gate；尚無跨所有開發者的實際量測證據。
8. 25 秒規劃 budget 在模型各階段檢查，SDK network timeouts 有限；不是 hard real-time 保證。p95、實際模型延遲與 API Gateway timeout 尚未量測。
9. Lambda 使用 Execution Role，拒絕 Memory/fixture/local profile；JWT signature 由 HTTP API authorizer 驗證，handler 只接受其 context 並加做 claims/subject allowlist。部署者須限制 Lambda invocation 與 Gateway routes，不能把任意 header 當已驗證 claims。
10. ZIP 腳本測過布局與排除規則；尚未建立經驗證的完整 Lambda dependency bundle 或雲端 release。

## C 初版的待整合項目

| ID | Owner / blocker | 下一步 |
|---|---|---|
| C-B-01 | B 金融模組與 seed 已整合 | 已通過本機 API 與 HTTP 測試 |
| C-FE-01 | A1/A2 已接本機 API | 已完成瀏覽器實測 |
| C-AWS-01 | Table、函式、JWT authorizer、model ID／權限未驗證 | 由使用者另授權手動確認；此實作沒有 cloud 操作 |
| C-AUTH-01 | JWT issuer/audience/subject、API Gateway invoke 邊界未確認 | 配置與驗證完成前只 local demo，不開 public write/inference API |
| C-REL-01 | 雲端 E2E、跨程序限流、效能、影片/PDF/提交尚未驗收 | 各 owner 依 release gate 完成驗收 |

沒有改 shared interfaces；新增 `JWT_SUBJECT` 是單一展示者的 server-side allowlist 設定，已補到 env 文件。若 B 的 exports 路徑與任務書建議不同，先協調調整 adapter，不能改函式參數或 wire schema。
