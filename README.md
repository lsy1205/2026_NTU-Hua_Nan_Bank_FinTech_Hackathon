# FinFlow｜跨行資金管理與 AI 理財助理

2026 臺大 × 華南銀行 FinTech Hackathon 作品

**[觀看作品講解影片](https://youtu.be/ham8RXUHK0I) · [閱讀一頁簡報（PDF）](docs/assets/finflow-one-page.pdf)**

當存款分散在不同銀行，帳戶餘額很難直接回答「還有多少可以花？」FinFlow 把同一筆資金用銀行帳戶和資金用途兩種視角呈現。使用者可以直接問怎麼提高存款利息、付款該用哪張卡。AI 理解需求，金融引擎試算金額和限制，使用者確認後才更新模擬帳本。全站使用合成銀行、優惠與帳務資料。

## 示範情境

從三家模擬銀行、兩張信用卡和 **NT$150,000** 初始存款開始。生活、儲蓄與自由支出分別分配 NT$30,000、NT$100,000 和 NT$20,000。

| 提問 | 示範結果 |
| --- | --- |
| 提高利息，保留兩萬元生活流動資金 | 從 A 銀行免費轉 NT$30,000 到 C 銀行。各用途總額不變，預估年利息從 NT$2,700 增至 NT$3,300。 |
| 買三千元耳機應用哪張卡？ | 推薦預估回饋 NT$60 的卡 A。卡 B 因剩餘回饋上限最多回 NT$10。確認後預留 NT$3,000 卡費，自由支出剩 NT$17,000。 |
| 想買 NT$25,000 的電視 | 即時助理說明自由支出的剩餘預算不足，並保留原帳務狀態。 |

## 技術架構

- **前端**使用 React、TypeScript、Vite，由 AWS Amplify Hosting 發佈。
- **登入與資料隔離**使用 Amazon Cognito 和 API Gateway JWT 驗證。Lambda 依登入身分讀寫 DynamoDB 中該帳號的快照、方案與交易紀錄。新帳號首次載入 Dashboard 時，系統建立獨立的合成初始資料。
- **規劃與確認**使用 Amazon Bedrock 上的 Claude Sonnet 5.5 判讀意圖。Python 金融引擎負責試算、檢查預算與帳務規則。確認後由後端重新驗證並原子更新，重送同一確認會回傳原收據。
- **手動記帳**保存在瀏覽器，依帳號分開存放。

## 本機啟動

需要 Node.js 22 和 Python 3.12。從專案根目錄準備相依套件：

```bash
npm --prefix frontend ci
python -m pip install -r backend/requirements.txt
```

啟動本機 API，使用金融引擎、記憶體資料庫和固定展示問句：

```bash
REPOSITORY_MODE=memory AI_MODE=fallback_demo AUTH_MODE=local_demo ALLOW_FALLBACK_DEMO=true python scripts/local_demo.py
```

另開一個終端，從專案根目錄啟動前端，再開啟 [本機 FinFlow](http://127.0.0.1:5173)：

```bash
VITE_API_MODE=live VITE_API_BASE_URL=http://127.0.0.1:8000 npm --prefix frontend run dev -- --strictPort
```

本機可使用表中的存款和耳機兩個固定問句，也可以問「我還有多少可用預算」。重啟 API 會回到初始資料。雲端版的登入和即時推論設定見 [AWS 整合手冊](docs/infrastructure/DEPLOYMENT.md)。

## 開發與驗證

```bash
python scripts/backend_smoke.py --financial-mode module
python -m unittest discover -s backend/tests -t .
npm --prefix frontend test
npm --prefix frontend run build
```

- [前端](frontend/README.md) · [後端](backend/README.md) · [API 契約](docs/contracts/API_CONTRACT.md) · [專案文件](docs/README.md)
