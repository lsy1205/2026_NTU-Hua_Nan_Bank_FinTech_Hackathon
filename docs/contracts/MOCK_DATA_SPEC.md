# Mock seed 與固定預期

關聯 FR-OF-001、FR-BEN-001、NFR-DATA-001。權威 fixture：[dashboard.json](../../contracts/examples/dashboard.json)；其他 fixtures 的 schema 對應見 [manifest](../../contracts/examples/manifest.json)。此處表格以 NT$ 表示，wire 一律乘 100。

## 初始數值

| 項目 | A | B | C |
|---|---:|---:|---:|
| 實體 cash | 50,000 | 80,000 | 20,000 |
| 優惠年率 | 1% | 2% | 3% |
| 優惠本金 cap | 1,000,000 | 100,000 | 50,000 |
| 超 cap 年率 | 1% | 0.5% | 0.5% |
| 最低留存 | 20,000 | 0 | 0 |
| 免費轉出次數 | 1 | 0 | 0 |
| 每次付費轉出費 | 15 | 15 | 15 |

用途矩陣：A/生活 30,000；A/儲蓄 20,000；B/儲蓄 80,000；C/自由 20,000。用途合計生活 30,000、儲蓄 100,000、自由 20,000，cash=net_assets=150,000，reserve=liability=0。交易初始為空；不是缺少 provider 支援。

所有 deposit benefits 在 2026-12-01～2027-12-31 有效、資格已符合；固定 365 天、單利、不計稅、無複利，假設期間利率不變。此為合成未來優惠，不是市場資訊。

兩張卡：A 2% cap 1,000、used 0；B 5% cap 100、used 90；category electronics、online/offline 適用；不須登錄。credit limit 各 100,000、outstanding=0。

## 主故事

問句：「提高利息，保留兩萬元生活流動資金」。預設保護 ABC 用途總額；A 實體留至少 20,000。A→C 30,000，purpose_moves 生活10,000 + 儲蓄20,000，使用 A 一次免費次數。

後狀態 A20,000/B80,000/C50,000；生活 A20,000+C10,000；儲蓄 B80,000+C20,000；自由 C20,000。用途合計不變，A free quota 0。年息 before=500+1,600+600=2,700；after=200+1,600+1,500=3,300；net +600（wire 60,000 minor）。不把 estimated interest 寫入 cash。

fixture [plan.json](../../contracts/examples/plan.json)、[confirm.json](../../contracts/examples/confirm.json) 定義正確 request/response。

## 第二故事

沿用執行後 version=1，買耳機3,000。卡 A cashback=min(3,000×2%,1,000)=60；卡 B=min(3,000×5%,100-90)=10。選 A。C/自由 reserved +3,000、自由 spent +3,000、卡 A outstanding +3,000、cashback_used +60。cash 仍150,000；reserve3,000；spendable147,000；liability3,000；net147,000；自由 budget_remaining=17,000。

完整付款後 fixture：[payment_confirm.json](../../contracts/examples/payment_confirm.json)、[payment_dashboard.json](../../contracts/examples/payment_dashboard.json)、[budget.json](../../contracts/examples/budget.json)。付款確認後 history 同時保留 deposit 與 card_purchase，不刪前一筆。

未來繳款3,000：C cash 減3,000，C/自由 allocation 減3,000，reserve/outstanding 歸零，cash147,000，net仍147,000，spent仍3,000。此繳款是帳務單元驗證，P0 UI 不必提供按鈕。

## 重置與時鐘

fixtures 是文件規格，不表示已寫入 Table。B 未來產出 data/mock/seed.json 必須匹配 dashboard.state；C 的 local CLI reset 僅作用 memory/file demo repository，明確更換 epoch，清除方案／收據與歷史。不得新增公開 reset endpoint。cloud seed/reset 必須由 C 提供 dry-run 與限定 demo-user keys，取得明確授權後才手動操作；本階段不執行。

unit tests 使用 frozen 2026-12-04T06:00:00Z；live plan created/expires 以注入時鐘的當下及 +10min，不把 fixture 固定 expiry 直接當作 live plan。Demo reset 可注入同一天時間，但 UI 必須標示模擬時鐘。
