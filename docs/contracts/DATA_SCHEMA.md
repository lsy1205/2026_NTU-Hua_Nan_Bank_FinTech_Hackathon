# 資料契約 v1.0.0

唯一欄位／required／optional 權威：[finflow.schema.json](../../contracts/schemas/finflow.schema.json)，JSON Schema Draft 2020-12。所有 object additionalProperties=false；required 清單就是必填，nullable 不等於可省略。只有 CancelRequest.reason 可省略；PlanAction 依 oneOf 與 type 要求欄位，其餘不相關 optional 欄位由 semantic validator 拒絕。

所有跨模組 payload 使用 snake_case；TS 亦保留 snake_case 不做第二套 model。日期 UTC RFC3339，UI 轉 Asia/Taipei；currency 固定 TWD，所有 *_minor 為 JSON integer，NT$1=100；*_bps 100=1%。上限不超 JS safe integer，Python 使用 int/Decimal，不以 float 作權威。禁止前端自行 round 後送回權威金額。

## Models 與關聯

| Model | 用途與關聯 | 關鍵欄位 |
|---|---|---|
| User | 固定 synthetic 身分 | user_id, is_mock=true, currency |
| Bank | 三個 Mock providers | bank_id, provider=mock, source_url=null |
| PhysicalAccount | 實體 cash，不包含卡負債 | account_id → Bank；balance_minor, available_balance_minor, minimum_balance_minor, quota |
| VirtualAccount | 用途預算與累積 expense | virtual_account_id, budget_minor, spent_minor, protected |
| AccountAllocation | account × purpose 多對多矩陣 | allocated_minor 包含 reserved_minor；每對 key 唯一 |
| CreditCard | 卡額度與尚欠款 | card_id → Bank；outstanding_minor, cashback_used_minor |
| Transaction | 執行結果記錄；不是 state authority | transaction_id, plan_id, action_id, kind, amount_minor, expense_minor, nullable source/destination/card |
| FinancialBenefit | 完整期限、資格、上限與來源 | kind, rates/caps, registered, validity, source_type=mock |
| FinancialGoal | 用途目標與最低流動性 | virtual_account_id, target_minor, minimum_liquid_minor, nullable due_at |
| FinancialPlan | immutable 動作提案與生命週期 | base_state_version, epoch, actions, estimates, expiry, execution |
| PlanAction | 四種 discriminated actions | bank_transfer / card_purchase / card_payment / virtual_reallocation |
| RiskAssessment | P1 合成情境回應 | mode=synthetic_demo, recommendation, limitations, fraud_probability=null |
| FinancialState | 小型單使用者原子快照 | user, banks, accounts, allocations, cards, history, benefits, goals, version, epoch |
| ExecutionReceipt | 可重放的執行憑據 | receipt_id, idempotency_key, state_version, transaction_ids, executed_at |

Source URL 的 null 表示本次全為虛構資料，不要填一個看似真的銀行 URL。User display_name 不使用真人。FinancialBenefit 各 kind 無用的 numeric 欄位填 0，nullable reference 填 null；檢查 kind 與 account/card reference 一致。

## Schema 以外的 semantic validation

- 所有 IDs 在同一 snapshot 唯一，foreign keys 都存在且同 user/currency；amounts nonnegative 且在 safe int 範圍。
- 每個 account 的 allocation sum 等於 balance，reserved <= allocated；available_balance=balance（P0 沒有銀行凍結款），app spendable=balance-sum(reserved)。若未來 available < balance，不可默默沿用 P0 模型。
- Card outstanding 等於綁定該卡未付購買的 reserve；reserve 來源透過未結清 card_purchase transactions 追蹤，P0 不支援刪歷史或未對應的初始負債。
- 總 reserve 不可超 cash；虛擬 spendable=allocation sum-reserved sum；budget_remaining=max(0,budget-spent)，二者不同，UI 分別顯示。
- 支付必須同時滿足 budget_remaining、未保留 cash、卡可用額度與 eligibility，不以信用額度代替現金預算。
- 外部序列化拒絕 NaN/Infinity/Decimal object；DynamoDB number 讀回 Decimal 必須精確驗證 integral 後轉 int，不能直接 float。小數金融計算在後端量化後才成 *_minor。
- snapshot schema_version 固定 1.0.0；state_version 每次成功財務執行 +1；建立/取消方案不增加 state_version；reset 更換 demo_epoch，不重用舊 epoch。

[Mock examples](../../contracts/examples/dashboard.json) 是前後端唯一 seed 依據；[帳務規則](../requirements/ACCOUNTING.md) 定義變更；[Plan](FINANCIAL_PLAN_CONTRACT.md) 定義狀態。
