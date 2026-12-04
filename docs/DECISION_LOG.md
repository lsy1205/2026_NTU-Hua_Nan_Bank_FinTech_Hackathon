# 決策與證據紀錄

版本：1.0.0；規劃日期：2026-12-04（Asia/Taipei）。本文件的「採用」表示規格預設，不代表已實作或已部署。

| ID | 類型 | 決定／證據 | 理由與變更條件 |
|---|---|---|---|
| DEC-001 | 已觀察 | checkout tracked files 僅 README.md、.gitignore；backend/、labs/ 為空目錄；沒有 frontend/、package.json、部署檔 | 不建立或還原 Lab；不宣稱先前對話中的檔案目前存在 |
| DEC-002 | 使用者提供，待雲端確認 | Amplify、S3、DynamoDB、fintech-lab-function 曾建立；Region us-west-2、Profile hackathon；PK user_id、SK record_id | 本階段沒有 AWS 查詢；不把名稱或權限視為已驗證 |
| DEC-003 | 已觀察 | .env 有 AWS_PROFILE、AWS_REGION、S3_BUCKET_NAME、DYNAMODB_TABLE_NAME 欄位 | 未讀取或記錄其值；不複製到文件 |
| DEC-004 | 採用 | React/Vite/TypeScript 靜態 SPA；A1 負責初始化與共用檔 | 無既有 UI framework 可保留；不在本階段初始化 |
| DEC-005 | 採用 | Python 3.12，單 API Lambda + 單 Agent + 同程序純函式 financial engine | 降低 C 的部署負擔；不新增多代理、AppSync、RDS |
| DEC-006 | 採用 | 小型單使用者 state snapshot + 獨立 plan items，版本 CAS 與 DynamoDB transaction | 單一快照簡化守恆；快照預算 300 KiB，超過即拒絕，不無界增長 |
| DEC-007 | 採用 | TWD integer minor units；1 TWD=100；bps=1/10000 | 與金融正式結算無關，固定 Mock 計算規則；不使用 float 作帳 |
| DEC-008 | 採用 | P0 同時包含存款搬移及一次信用卡推薦／購買；先交付搬移直切流程 | 任一場景未完成應明示縮減，不宣稱完整 P0 |
| DEC-009 | 採用 | 預設先 controlled local loopback demo；cloud live API 必須先有 JWT authorizer 與 user mapping | Cognito／OIDC 未驗證，不能把 CORS 或前端 key 當保護；無驗證就不發布 cloud backend |
| DEC-010 | 採用 | Bedrock max 2 calls/chat、tool loop bounded、team-wide request starts >=1.1s | 1 RPS 是總量；有原子 lease 才允許 cloud inference；模型 ID 留 placeholder |
| DEC-011 | 採用 | 方案有效 10 分鐘；explicit confirm 同步原子執行；confirmed 為邏輯過渡 | 不做長工作佇列；禁止持久化 confirmed 後把執行留給前端 |
| DEC-012 | 採用 | payment reserve 不減銀行 cash；cashback 只記估計與占用額度 | 不把未入帳回饋當資產，不重複計刷卡與繳款支出 |
| DEC-013 | 採用 | 所有優惠虛構，固定 seed 與時鐘；不擷取真實金融商品 | 減少查證、有效期與資料限制風險；公開條款抽取 P1 |
| DEC-014 | 採用 | A2 負責影片、B 負責一頁 PDF 內容，C 最終提交，A1 操作錄影 | 每項交付物有唯一 owner；本階段僅寫內容規格 |

## 待確認（不阻塞文件）

實作進度補充 DEC-015：使用者已明確授權 C 角色開發。C 僅新增 owned backend/scripts、文件與 tests；shared wire contracts 未變。B 尚缺時採用受限 fixture adapter，不在 B 目錄補寫算法；cloud 維持關閉且未操作。詳見 [C handoff](MEMBER_C_HANDOFF.md)。

1. 四人姓名對應 A1/A2/B/C；建議唯一熟練開發者擔任 C，不能按科系推斷其他人能力。
2. 雲端 Table／Bucket／Amplify app／API ID／JWT issuer & audience／Bedrock model ID 與權限；全部由 C 手動驗證。
3. GitHub remote、Amplify branch、domain、build base directory 與 SPA rewrite；目前無 repository 證據。
4. C 是否有時間完成 cloud JWT；15:00 仍不明確就固定 local live backend 路徑，Amplify 僅展示標記的 mock UI。
5. 若剩餘時間不足，C 在範圍文件記錄捨棄付款場景，並更新 Pitch，不默默降低驗收。

## 變更程序

提出 DEC 編號 → C 檢查 schema/API 相容性與帳務影響 → 受影響 owner 明確確認 → 同一 PR 更新 MASTER、契約、examples、測試案例 → 通知全隊。文件無需等待上述 minor unknown 才開始。
