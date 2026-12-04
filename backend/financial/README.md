# backend/financial — B 交接（金融資料、優化與帳務）

Owner：B。讀者：C（整合）、A1/A2（數字核對）。狀態：P0 已實作並通過單元測試；尚未與 C 的 API/repository 實際整合，不代表雲端或 E2E 已成功。

## 執行測試

```bash
python -m unittest discover -s backend/tests -v
```

只用 stdlib，不讀 credentials、不連網路、不碰 AWS。在 Python 3.14 與 3.11 均為 121 tests OK（0.2s 內）；團隊目標 3.12 落在兩者之間，請 C 在 3.12 再跑一次。

## 函式（參數/回傳依 AGENT_TOOL_CONTRACT，全部 pure：不改 input、無 I/O、無 float 金額）

```python
from backend.financial import (
    normalize_bank_data, validate_state, calculate_budget, optimize_deposits,
    recommend_payment, plan_transfer, apply_actions, calculate_summary,
)

normalize_bank_data(raw, bank_id) -> {"banks","accounts","credit_cards","transactions","benefits"}
validate_state(state) -> None                       # 失敗 raise DomainError(code, message)
calculate_budget(state, virtual_account_id) -> BudgetResult
optimize_deposits(state, horizon_days, minimum_living_minor, now,
                  *, max_transfer_cost_minor=0, fee_virtual_account_id=None) -> CandidateResult
recommend_payment(state, amount_minor, virtual_account_id, category, channel, merchant, now) -> CandidateResult
plan_transfer(state, source_account_id, destination_account_id, amount_minor, virtual_account_id, now,
              *, max_transfer_cost_minor=0, fee_virtual_account_id=None) -> CandidateResult
apply_actions(state, actions, plan_id, now) -> ApplyResult   # new_state 不加 version，C commit 時 +1
calculate_summary(state) -> FinancialSummary         # 額外 helper，供 dashboard summary
```

Providers：`MockBankProvider(raw, bank_id)`（`get_accounts/get_cards/get_transactions/get_benefits`）、`build_state_from_providers(providers, profile)`。唯一做檔案 I/O 的是 `mock_loader.py`：`build_seed_state()` 或直接讀 `data/mock/seed.json`（兩者相同）。

用法（第一條 slice）：

```python
cand = optimize_deposits(state, 365, 2_000_000, now)        # actions 空 → C 回 plan=null
result = apply_actions(state, plan["actions"], plan["plan_id"], now)
new_state = result["new_state"]; new_state["state_version"] += 1   # 只由 C 加一次
```

## Seed

`data/mock/seed.json` = `contracts/examples/dashboard.json` 的 `state`（contracts 1.0.0，demo-001，version 0）。由 `data/mock/banks/*.json`（三個 raw provider）+ `data/mock/profile.json`（用途、矩陣、目標）組成，測試保證三者一致且 schema-valid。

## 已驗證的精確結果（golden）

- 存款候選 = `deposit_candidate.json`（除 candidate_id/reasoning 文字）；套用後 = `confirm.json` state（除 transaction_id，見下）。
- 付款候選 actions/constraints/數值 = `payment_plan.json`；套用後 = `payment_confirm.json` state；`calculate_budget(v2, virtual-c)` = `budget.json`。
- TEST_PLAN T-01～T-14 全部有對應測試，另含變更餘額/最低留存/費用/保留款/過期/未登錄等非 seed 案例。

## 規則與限制（請 C 知悉）

- 利息：各帳戶 `min(bal,cap)*pref + max(bal-cap,0)*std` 精確整數加總 ×days/(10000×365)，全體一次 ROUND_HALF_UP；before/after 各自 round；net = after − before − fees。
- 存款 heuristic：低利 tier → 高利未滿 tier（嚴格較高才搬），同率依 account_id；來源用途順序 savings → discretionary → living；每對帳戶最多一筆；先用免費次數；不是全域最優。多個 paid transfer 只看總 net，不逐筆剔除。
- `minimum_living_minor` 解讀為「全部生活用途未保留資金合計不得低於此值」（跨行搬移不改合計，只有手續費會減）。
- 沒有適用存款優惠或有多筆優惠的帳戶不參與搬移、雙邊利息皆計 0；試算期超過優惠到期日 → `BENEFIT_EXPIRED`（不假設續期）。
- 刷卡保留款來源：依 account_id 第一個「該用途未保留資金足夠且保留後不低於最低留存」的帳戶；P0 不拆分一筆刷卡。
- 付款排序：實得回饋（扣剩餘上限）高者，同額依 card_id；過期/未登錄/資格未知/類別或通路不符/額度不足 → 不適用；全部不適用 → 空 actions。
- `apply_actions` 對每個 action 重驗費用、免費次數、回饋上限、資格、預算、額度、保留款；不一致回 `REPLAN_REQUIRED`/`INELIGIBLE_BENEFIT` 等，全有或全無。
- 未支援：`virtual_reallocation`（P1，回 `INVALID_ARGUMENT`）、同銀行轉帳、拆分保留款、退款/部分退款、P1 safety。

## 與 C 的決議（2026-12-04）

C 回覆：P0 可以開始串接。

已定案：
1. **DomainError**：共用類別介面為 `DomainError(code, message)`，C 會在 `backend/models/errors.py` 對齊。`errors.py` 會優先 import C 的類別；C 建好前先用介面相同的暫代 class，建好後自動切換。
2. **手續費授權**：`max_transfer_cost_minor`、`fee_virtual_account_id` 保留為 Python-only keyword 參數，tool schema 不變。P0 的 API 和 Agent 都用預設值，也就是不開放付費轉帳。因此 `plan_transfer` 也加上 `max_transfer_cost_minor=0`：免費次數用完、又沒有授權手續費時，回空 actions（C 回 plan=null），不會自動產生付費方案。存款執行後 A 的免費次數就是 0，所以這條路徑在 Demo 中可能真的會走到。
3. **transaction_id**：沿用 `tx-{plan_id}-{action_id}`，手續費交易加 `-fee`，超過 96 字改用 hash。同一個 plan 再套用一次會回 `DUPLICATE_ACTION`。fixture 裡的 ID 只是示意，整合測試以生成規則為準。
5. **錯誤碼**：繳款超過保留款回 `INVALID_ARGUMENT`，信用額度不足回 `INSUFFICIENT_FUNDS`。
6. **minimum_living_minor**：定義為所有生活用途的未保留資金合計。跨行搬移不影響合計，只有從生活用途扣手續費時才會降低。
8. **virtual_reallocation（P1）**：延後，目前維持回 `INVALID_ARGUMENT`。
9. **分支 / PR**：依本階段 no-commit 指示，先不提交、不發 PR。
10. **付款比較**：P0 由 `plan.reasoning` 顯示卡片差異，第一行格式為「Mock Card A 實得回饋 NT$60；Mock Card B 剩餘上限僅 NT$10」。若 A2 需要逐卡顯示，C 會評估 API 能否直接提供 `CandidateResult.alternatives`。

待 C 用 API 的 state 驗證後再定案：
4. **HISTORY_LIMIT**：暫定 200 筆（`accounting.MAX_TRANSACTIONS`）。B 這邊從不截斷歷史，超過上限時 `apply_actions` 會整筆拒絕（`HISTORY_LIMIT`），不會刪掉舊紀錄。`GET /transactions` 回傳最近 50 筆只是顯示用，存回 state 的歷史必須完整。
   - C 已確認：持久化的 state 保留完整歷史，不寫回截斷結果；遇到 HISTORY_LIMIT 整筆拒絕、原 state 不變；C 端先不做歷史裁剪。200 這個數字仍是暫定。C 也會檢查既有的 50 筆限制和完整歷史有沒有衝突。
   - C 也確認了 `plan_transfer` 的做法：未授權手續費時維持 `max_transfer_cost_minor=0`，空 actions 回 plan=null，tool schema 不變。
   - B 的 121 tests 和 C 的本機整合驗證分開記錄：B 的測試通過不代表整合已驗證。
7. **validate_state 的三條額外限制**：
   - banks 和 benefits 的 `source_url` 必須是 null
   - reserve 和 outstanding 必須能從未結清的 card_purchase − card_payment 追溯
   - `spent_minor` 要 ≥ 該用途歷史 expense 合計

   如果日後需要截斷歷史，唯一安全的刪法是保留所有未結清刷卡紀錄和對應的繳款，只刪轉帳、手續費和已全額結清的刷卡/繳款組；`spent` 用的是 ≥，刪掉 expense 紀錄不會違反。

## 單頁 PDF 數字（皆由上述測試驗證）

| 項目 | 數字 |
|---|---|
| 初始 | 三家 Mock 銀行現金 NT$150,000；生活 30,000／儲蓄 100,000／自由 20,000 |
| 存款方案 | A→C 轉 NT$30,000（生活 10,000＋儲蓄 20,000），A 保留 NT$20,000，使用免費次數、手續費 0 |
| 效益 | 年息 NT$2,700 → NT$3,300，**每年 +NT$600**（365 天單利、虛構固定利率、不計稅） |
| 執行後 | A 20,000／B 80,000／C 50,000；用途合計不變；version 1 |
| 付款 | 耳機 NT$3,000：卡 A 2% 實得 **NT$60**；卡 B 名目 5% 但剩餘上限僅 NT$10 → 選卡 A |
| 付款後 | 現金仍 NT$150,000；保留款＝負債 NT$3,000；淨資產 NT$147,000；自由用途可用／剩餘預算 NT$17,000；回饋不計入現金 |

標示：全部為 Mock 資料與模擬交易，利息與回饋皆為估計；付款若最終未在 Demo 跑通，PDF 須移除付款數字。
