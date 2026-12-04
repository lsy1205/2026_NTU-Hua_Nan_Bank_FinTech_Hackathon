# 相依導向開發路線圖

2026-12-04 Asia/Taipei；文件開始盤點時約13:38。以下是剩餘競賽時間的規劃，不是已完成狀態；若時間已過，立即依MVP_SCOPE切功能。官方17:30截止，內部17:15。

| Phase / gate | 平行工作與交付 | Blocker / exit criteria |
|---|---|---|
| 0 規格對齊，開工前10分鐘 | 全員讀MASTER+brief；C凍結契約，A1公布types/client，B確認seed | 認同minorunits、reserve、version/epoch；不要把不同unit帶入實作 |
| 1 獨立開發，至14:30目標 | A1mockdashboard/shared；A2fixtureplanconfirm；Bvalidator+transfer；CmemoryAPI+fallback，同時只手動讀取驗證Bedrock | A2可用fakeclient，C可用fakeB；不等cloud |
| 2 Vertical slice，至15:15硬gate | C整合B+UI：chat→plan→explicitconfirm→transfer→refresh | 精確cash/ABC/quota，未確認不變，duplicate不重扣；未通全員只修此路徑 |
| 3 付款，至15:45 | Bcashback/reserve；A2paymentcomparison；C接cardpurchase；A1liability/reserveUI | cardA60/cardB10、cash不減、reserve/liability3k；未通記錄P0scope減項 |
| 4 可選安全，僅前三phase已通 | Bsyntheticassess、A2提示；C審核無claim與核心耦合 | 16:00前仍未完成直接切掉 |
| 5 穩定，16:00featurefreeze | 全員E2E、schema/會計/失敗/模式/權限；Ccloudgate或local固定 | 所有demo數字固定，reset與fallback可重現 |
| 6 提交，16:00–17:15 | A2影片，B單頁PDF，A1操作錄影，CRepo/links/提交 | 16:30初稿，17:00最終檔，17:15內部截止；不能等17:29才上傳 |

cloud部署與UI不是同一條依賴：Amplify mock SPA可獨立；publicliveAPI只有auth已驗證才可公開；otherwise影片錄local live。Bedrock若不可用就labeledfallback，不假裝使用模型。

每個gate由C記錄done/blocked/cut及需求ID；超時先刪P1、再停cloud擴充、再依規定縮第二場景。不要因solver、圖表、心率延誤主故事。
