from copy import deepcopy
from datetime import timedelta
from uuid import uuid4

from backend.models.contracts import validate, validate_tool
from backend.models.errors import DomainError
from backend.models.time import timestamp


class ToolRuntime:
    """One request's candidate registry; no execution or DB-write tools."""
    def __init__(self, state, engine, clock, user_intent):
        self.state = deepcopy(state)
        self.engine = engine
        self.clock = clock
        self.user_intent = user_intent
        self.candidates = {}
        self.plan = None
        self.trace = []

    def _versioned(self, **data):
        return {**data, "state_version": self.state["state_version"], "demo_epoch": self.state["demo_epoch"]}

    def run(self, name, arguments):
        if len(self.trace) >= 4:
            raise DomainError("TOOL_BUDGET_EXCEEDED", "每個請求至多四個工具", status=503)
        try:
            validate_tool(name, arguments)
            result = self._dispatch(name, deepcopy(arguments))
            self.trace.append({"name": name, "status": "success"})
            return result
        except DomainError:
            self.trace.append({"name": name, "status": "error"})
            raise

    def _dispatch(self, name, args):
        state = deepcopy(self.state)
        recent_transactions = sorted(
            state["transactions"], key=lambda tx: (tx["created_at"], tx["transaction_id"]), reverse=True
        )[:50]
        reads = {
            "get_accounts": ("AccountsResponse", self._versioned(accounts=state["accounts"])),
            "get_virtual_accounts": ("VirtualAccountsResponse", self._versioned(virtual_accounts=state["virtual_accounts"], allocations=state["allocations"])),
            "get_transactions": ("TransactionsResponse", self._versioned(transactions=recent_transactions)),
            "get_financial_benefits": ("BenefitsResponse", self._versioned(benefits=state["benefits"])),
        }
        if name in reads:
            model, result = reads[name]
            return validate(model, result, internal=True)
        if name == "get_financial_goals":
            for goal in state["goals"]:
                validate("FinancialGoal", goal, internal=True)
            return state["goals"]
        if name == "calculate_budget":
            return validate("BudgetResult", self.engine.calculate_budget(state=state, **args), internal=True)
        if name in ("optimize_deposits", "recommend_payment", "plan_transfer"):
            if self.plan is not None:
                raise DomainError("PLAN_LIMIT", "方案建立後不可再加入候選", status=400)
            candidate = getattr(self.engine, name)(state=state, now=timestamp(self.clock()), **args)
            validate("CandidateResult", candidate, internal=True)
            if candidate["base_state_version"] != state["state_version"] or candidate["demo_epoch"] != state["demo_epoch"]:
                raise DomainError("INVALID_MODULE_OUTPUT", "候選版本不正確", status=500)
            self.candidates[candidate["candidate_id"]] = deepcopy(candidate)
            return candidate
        if name == "create_financial_plan":
            if self.plan is not None:
                raise DomainError("PLAN_LIMIT", "每個請求至多一個方案", status=400)
            candidate = self.candidates.get(args["candidate_id"])
            if candidate is None:
                raise DomainError("INVALID_CANDIDATE", "候選只在產生它的請求內有效", status=400)
            if len([item for item in self.candidates.values() if item["actions"]]) != 1:
                raise DomainError("AMBIGUOUS_CANDIDATE", "請先澄清要採用的方案", status=400)
            if not candidate["actions"]:
                raise DomainError("NO_FEASIBLE_PLAN", "沒有需要執行的可行調整")
            now = self.clock()
            plan = {
                "plan_id": f"plan-{uuid4().hex}", "user_id": state["user"]["user_id"],
                "demo_epoch": state["demo_epoch"], "base_state_version": state["state_version"],
                "plan_type": candidate["plan_type"], "user_intent": self.user_intent,
                **{key: deepcopy(candidate[key]) for key in ("actions", "expected_benefits", "constraints", "reasoning")},
                "required_confirmations": ["此為模擬交易；請檢視動作、費用與限制後明確確認"],
                "risk_assessment": None, "created_at": timestamp(now),
                "expires_at": timestamp(now + timedelta(minutes=10)),
                "status": "pending_confirmation", "execution": None,
            }
            validate("FinancialPlan", plan, internal=True)
            self.plan = plan
            return deepcopy(plan)
        raise DomainError("TOOL_NOT_ALLOWED", "工具不在白名單", status=400)

    def finalize(self):
        if any(entry["status"] == "error" for entry in self.trace):
            return None
        if self.plan is not None:
            return self.plan
        candidates = [candidate for candidate in self.candidates.values() if candidate["actions"]]
        if len(candidates) == 1 and not any(entry["status"] == "error" for entry in self.trace):
            return self.run("create_financial_plan", {"candidate_id": candidates[0]["candidate_id"], "user_intent": self.user_intent})
        return None
