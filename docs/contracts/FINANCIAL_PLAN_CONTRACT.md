# Financial Plan 與執行契約

需求 FR-PLAN-001、FR-EXEC-001、FR-ACC-001。欄位只由 [Schema](../../contracts/schemas/finflow.schema.json) 定義；範例 [plan](../../contracts/examples/plan.json)、[confirm](../../contracts/examples/confirm.json)。Owner C；帳務轉換由 B 提供。

## State machine

```mermaid
stateDiagram-v2
  [*] --> draft
  draft --> pending_confirmation: deterministic validation
  draft --> failed: infeasible
  pending_confirmation --> confirmed: explicit approved true
  confirmed --> executed: atomic commit
  pending_confirmation --> cancelled: cancel
  pending_confirmation --> expired: deadline reached
  pending_confirmation --> failed: stale state or invalidated constraints
```

draft 為 request 內部候選；invalid draft 回 error/null plan，不一定持久化。confirmed 為 confirm request 內邏輯過渡，不單獨落庫；只有 transaction 成功才把 pending_confirmation 原子換成 executed。failed/expired 可由條件式 plan 更新持久化，不改財務 state；若無法持久化終態，讀取時計算 effective status，但不得誤呈 executed。依賴 timeout/未知提交結果不是證明 failed，要先讀 receipt。

建立方案僅保存提案，不動 cash、quota、spent、reserve、liability。body 不允許 user_id、actions 或權威金額覆寫；identity 由服務端 auth context 指定。提案內容/benefits/base version/epoch 建立後 immutable，修改必須另建 plan。預設有效10分鐘；now>=expires_at 就不能新執行；DynamoDB TTL 非及時 expiry 判斷。

## Confirm 固定順序

1. 驗證 auth/ownership、path plan_id、Idempotency-Key（8～96 ASCII alnum/_/-）與 JSON schema。approved 必須 boolean true，不能用 truthy 字串。
2. 強一致讀 plan。若已 executed 且 key 相同，先返回原 receipt 與 executed plan；dashboard 可回目前最新狀態，不保證 byte-identical response。不得因原 plan 後來到期而拒絕成功重播。若 key 不同，409 PLAN_ALREADY_EXECUTED。
3. 驗證 epoch、pending、未 expired、body expected_state_version=plan.base_state_version=current.state_version。相異409 STALE_STATE/DEMO_RESET，要求重新規劃；cancelled/failed 拒絕409；expired410。
4. 從 server-stored actions 重新計算費用、資格與效益、balance/reserve/budget/credit/benefit date、free quota、constraints；若與提案不同，409 REPLAN_REQUIRED，不能修改價格後默默執行。
5. B apply_actions 在 deep-copy state 上產生 proposed_state + transactions，全部 invariants 通過後 state_version+1；任一步失敗原 state 不變。
6. repository transaction CAS STATE version/epoch + PLAN pending/epoch → 一次寫入 new state、executed plan（含 receipt/key）。兩個 item 原子成功或全失敗。plan condition 阻止不同 key 雙重執行。
7. 若 conditional conflict，重讀 plan；同 key 已成功則 return receipt，其他情況409；timeout/5xx提交未知先重讀，不直接再次產生不同 receipt。仍未知回503 EXECUTION_UNKNOWN，UI 使用同一 key 查詢/重試，不另開新方案自動扣款。

冪等 scope=(user,epoch,plan_id)，執行收據持久化在 plan，不僅 SDK token。SDK ClientRequestToken 可輔助但不能取代長期重複防護。confirm receipt.transaction_ids 要與 history 實際 transaction 一致。

## Cancel 與錯誤

pending→cancelled conditional update；重複 cancel 返回相同 cancelled plan。executed 不能取消（409）；沒有 rollback/refund API。confirm/cancel 競態由同一 plan 條件保證只有一方成功。GET expired plan 回200 body status=expired；confirm/cancel expired 回410。

409 codes：STALE_STATE、DEMO_RESET、PLAN_ALREADY_EXECUTED、PLAN_NOT_CONFIRMABLE、REPLAN_REQUIRED、INSUFFICIENT_FUNDS、BUDGET_EXCEEDED、CONCURRENT_UPDATE。403 cross-user 不可讀；可選統一404以防枚舉，P0 固定403，不在不同端點混用。

Action semantics：bank_transfer 的 purpose_moves 合計=amount，fee 另記 expense 且由 fee_virtual_account_id 支付；card_purchase 的 source_account_id 是 reserve 來源；card_payment 來源必須持有該卡指定用途的 reserve；virtual_reallocation 只動同 account 兩個用途的未保留 allocation。P1 action 不對 P0 chat 暴露。
