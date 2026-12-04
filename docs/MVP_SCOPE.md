# 範圍、依賴與切功能規則

權威需求 ID：[MASTER_REQUIREMENTS](MASTER_REQUIREMENTS.md)。本文件僅細化交付順序，不改變優先級。

## P0

1. 固定 synthetic user、三家銀行、兩張卡、ABC、多對多分配、交易與優惠。
2. Deposit flow：dashboard → 自然語言 → tools → immutable proposal → explicit confirm → 模擬跨行搬移 → 更新狀態／下一次建議。
3. Payment flow：同一狀態買 NT$3,000 耳機 → 比較實得回饋 → 確認購買 → liability/reserve/budget 更新，cash 不變。
4. 取消、過期、stale state、並行確認、冪等、依賴失敗、無可行方案皆有明確結果。
5. 可測的 local memory repository 與標記 fallback；公開 inference/寫入 API 必須有 auth，否則只 local demo。

## P1

自訂用途、條款抽取、額外 transfer/繳卡費 UI、synthetic 安全提示、心率情境圖、進階視覺。基礎繳卡費帳務規則與單元案例仍屬 P0 設計驗證；不要求 P0 UI 提供繳卡費流程。可把 demo login UI 列 P1，但 cloud API 的 auth gate 始終 P0，不因 login UI 刪除而免除。

## P2

真實銀行/支付/生理感測、公開爬蟲、完整 RAG、solver、多 Agent、週期任務、原生 App；不建立 stub UI 假裝完成。

## 相依順序與切除條件

schema+seed → 純函式+mock UI → deterministic local 閉環 → Bedrock → 第二付款閉環 → cloud → P1。cloud 整合與 Bedrock 可平行驗證，但不能阻擋 local slice。

- 15:00 前 cloud auth 或 model permission 不可用：固定 local live demo，Amplify 僅 mock frontend，顯示模式；不降低安全要求。
- 15:15 存款仍未閉環：全部停 P1、停 cloud 擴充，只修存款。
- 15:45 付款尚未閉環：刪除 FR-OPT-002 的可操作展示，保留 truthful 規格；C 記錄 DELTA、更新 MASTER 的實作狀態與 Pitch，不能聲稱 full P0。
- 16:00 feature freeze：只修阻止錄影、數值或安全的問題。
- 16:30 前完成影片與 PDF 草稿；17:00 打包提交；17:15 內部截止；17:30 官方截止。

以上為 12/4 臺灣時間規劃；若啟動已晚於某 gate，立即套用該 gate，不把整段時程往後推過截止。
