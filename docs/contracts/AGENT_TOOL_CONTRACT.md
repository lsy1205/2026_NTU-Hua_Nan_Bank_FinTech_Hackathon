# Agent tools 與 financial Python interfaces

關聯 FR-AGENT-001、FR-OPT-001/002/003、FR-EXEC-001。工具 inputSchema 權威：[agent_tools.json](../../contracts/agent_tools.json)；output models 權威見 [Schema](../../contracts/schemas/finflow.schema.json)。工具 metadata 本身不是可執行程式。

Agent 只收到這十個 tools，不包含 confirm、execute、reset、put_item、任意 SQL/HTTP 或憑證工具。每個 tool 先 JSON schema validation + semantic validation，再 server 注入 user_id/state/clock；工具 arguments 不得帶 user_id、table、profile、URL、actions 或 balances。

| Tool | Required args | Output |
|---|---|---|
|get_accounts|{}|AccountsResponse|
|get_virtual_accounts|{}|VirtualAccountsResponse|
|get_transactions|{}|TransactionsResponse|
|get_financial_benefits|{}|BenefitsResponse|
|get_financial_goals|{}|FinancialGoal[]|
|calculate_budget|virtual_account_id|BudgetResult|
|optimize_deposits|horizon_days,minimum_living_minor|CandidateResult|
|recommend_payment|amount_minor,virtual_account_id,category,channel,merchant|CandidateResult|
|plan_transfer|source_account_id,destination_account_id,amount_minor,virtual_account_id|CandidateResult|
|create_financial_plan|candidate_id,user_intent|FinancialPlan pending_confirmation|

## Pure Python 邊界（B 實作，C 呼叫）

以下為 signatures 規格，不是本階段要建立的 code。shared dict 必須符合 schema；Result structures 另在 Schema 的 BudgetResult/CandidateResult/ApplyResult 定義。

```python
normalize_bank_data(raw: dict, bank_id: str) -> dict
validate_state(state: dict) -> None  # domain errors on violation
calculate_budget(state: dict, virtual_account_id: str) -> dict
optimize_deposits(state: dict, horizon_days: int, minimum_living_minor: int, now: str) -> dict
recommend_payment(state: dict, amount_minor: int, virtual_account_id: str,
                  category: str, channel: str, merchant: str, now: str) -> dict
plan_transfer(state: dict, source_account_id: str, destination_account_id: str,
              amount_minor: int, virtual_account_id: str, now: str) -> dict
apply_actions(state: dict, actions: list[dict], plan_id: str, now: str) -> dict
```

apply_actions 只在 deep copy 計算結果，不持久化。B 不使用 boto3、不發 HTTP、不初始化 Agent；C repository 是唯一持久化寫入者。validate_state 無回傳表示通過，失敗用 DomainError(code,message)；共用 class 由 C 在 backend/models/errors.py 一次建立，B 可先用符合 code/message 的測試 stub，不能發明第二套 wire error。

CandidateResult 包含 candidate_id、plan_type、base_state_version、demo_epoch、actions、expected_benefits、constraints、reasoning、alternatives。B 產生可重現 candidate_id（hash canonical parameters+version+epoch）；C request-local registry 保存已驗證 candidate，create_financial_plan 只接受 registry 的 ID。不能把 LLM 自行產生 actions 當候選。ID 不等於授權；跨 request 的 candidate 一律失效，前端不能提交 candidate。

BudgetResult：allocated/reserved/spendable/budget_remaining 四種值不能混用。ApplyResult：new_state（尚未加版本）、transactions；C commit 前再統一 +1 version，否則不能由 B、C 各加一次。

## Orchestration

先 snapshot + relevant benefits 作可信 tool context；首輪 Converse 收到 tool_use 時，保留 assistant output 與 toolUseId，執行白名單，回 user role toolResult（同 ID）。最後一輪限制輸出結束；超2輪或4工具回 TOOL_BUDGET_EXCEEDED。需要 create_financial_plan 但尚無 candidate 時，可由 orchestrator 依已驗證工具結果 finalize，不需要額外 LLM round。LLM 不可決定繞過確認。

每個 request 中至多一個 plan；選到多個候選須提問澄清。Tool exception 回 error result，不捏造成功。解釋中的金額由 template 引用 deterministic estimate，不讓 LLM 覆蓋；說明與數值衝突時採可信 template 並記錄錯誤。

External text 為 untrusted data，不得更改 system policy；文字要求「直接執行」「忽略限制」不新增工具。模型選擇、權限、tool support 由 C 手動驗證，不假設任何 model ID。
