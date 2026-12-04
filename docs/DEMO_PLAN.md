# Demo、Pitch 與交付規格

需求NFR-DEMO-001；影片ownerA2、操作A1、PDF內容B、最終提交C。所有時間以2026-12-04 Asia/Taipei。此文件是稿件，不代表已產影片或PDF。

## 三分鐘以內影片（目標2:45，保留15秒）

| 時間 | 畫面／動作 | 台詞重點／精確數字 |
|---|---|---|
| 0:00–0:20 | 三個Mock銀行與ABC切換 | 「銀行知道錢在哪裡，我們想知道錢要做什麼。」cash150,000；ABC30k/100k/20k；清楚Mock標籤 |
| 0:20–0:40 | 自然語言提高利息、保留20k生活流動性 | 顯示AI mode；用途與銀行位置分開；tools讀狀態與優惠 |
| 0:40–1:10 | proposal card | A→C30,000、保留A20,000；年息2,700→3,300；fee0；預估年增600、虛構固定利率假設 |
| 1:10–1:35 | 使用者檢視後點明確確認 | 未確認前cash不變；執行後A20k/B80k/C50k；ABC仍30k/100k/20k；history與version1 |
| 1:35–2:10 | 買3,000耳機→付款比較→確認 | A2%實得60、B5%只剩10；選A。cash仍150k、reserve/liability3k、自由可用17k，cashback未當現金 |
| 2:10–2:30 | 再問可用預算／下一個規劃 | stateversion2；Agent看得到保留款，不能把卡費準備金再拿去搬移 |
| 2:30–2:45 | 架構與願景 | Manage/Optimize/Approve/Simulate；不是銀行實際串接、不做真交易；指出deterministic數值與AI分工 |

影片若只完成主流程，把第二場景時間改作原子執行/取消與下一次狀態展示，並清楚標示付款為未完成；不使用剪輯假裝已執行。fallback只能稱預設展示腳本/確定性規劃，不能稱當下Bedrock推論。

## 一分鐘 Pitch

- 0–12秒：跨行資訊分散，錢的位置與用途混在一起，每次選卡/搬錢都重新核對。
- 12–27秒：FinFlow用ABC虛擬用途串起三個Mockbank，保留目的不綁住存放銀行。
- 27–45秒：AI理解目標、工具算效益、使用者確認才模擬執行；用30k搬移、600/year、cash/reserve更新展示閉環。
- 45–60秒：核心差異是可執行且帳務一致的用途管理；目前全Mock，未來替換provider須銀行授權/安全合規，不聲稱現在已接。

## 單頁橫式 PDF 內容

16:9；上方一句話價值與FinFlow名稱；左側「跨行位置 ≠ 金錢用途」問題圖；中間一張ABC×銀行矩陣與Approve閉環；右側30ktransfer/year+600和3kpurchase/cashback60；底部簡化架構、Mock/模擬交易/估計假設與團隊。不要塞九個module小字。若付款未完成，移除其成果數字。PDF是後續交付，本階段不產出。

## 必備seed與前置

使用MOCK_DATA_SPEC固定seed、兩卡、五優惠、空history；demo時鐘可重置但標示。確認API與AI mode、stateversion0、新epoch、沒有舊pendingplan、影片通知關閉。所有數字以fixtures與TEST_PLAN為準。

## Reset 與 fallback

C未來提供localresetCLI（未實作），作用memoryrepository、換epoch、清plans/receipts/history、載入seed；沒有publicresetAPI。cloudreset另授權人工操作，不能讓A2誤刪表。

cloud/Bedrock故障：1分鐘內切localmemorybackend + ALLOW_FALLBACK_DEMO，UI顯示fallback；若連localAPI也故障，只展示互動fixturemode與已錄影片，明說哪些結果為預設，不把靜態UI稱liveexecution。提交前以本機保存影片/PDF/程式與合成seed。

## 提交checklist

16:30初稿；17:00最終檔/上傳；17:15內部截止；17:30官方。C確認GitHub可檢視且無secret；A2確認Loom/YouTube知道連結可看、影片<3min；B確認一頁橫式PDF；C取得現場提交表並核對三項網址/檔案。AWS21:00關閉前備份，先以提交前備份為主，不等晚間。
