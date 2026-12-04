"""Adapters only: actual financial logic remains owned by Member B."""

from copy import deepcopy
from importlib import import_module

from backend.models.contracts import load_example, validate
from backend.models.errors import DomainError


class ModuleFinancialEngine:
    """Bind the exact documented B function signatures without changing B files."""
    mode = "module"
    MODULES = {
        "validate_state": "validation", "calculate_budget": "budgets",
        "optimize_deposits": "deposits", "recommend_payment": "payments",
        "plan_transfer": "transfers", "apply_actions": "accounting",
    }

    def __init__(self):
        for name, module in self.MODULES.items():
            setattr(self, name, getattr(import_module(f"backend.financial.{module}"), name))


class FixtureFinancialEngine:
    """Restricted golden-fixture fake, NOT an optimizer or accounting engine.

    Only the documented seed deposit and subsequent NT$3,000 purchase work.
    Changed balances/benefits/constraints fail closed instead of fabricating math.
    """
    mode = "fixture"
    FIELDS = ("accounts", "virtual_accounts", "allocations", "credit_cards", "benefits", "goals", "banks", "user", "currency")

    def __init__(self):
        self.states = [load_example("dashboard")["state"], load_example("confirm")["dashboard"]["state"], load_example("payment_dashboard")["state"]]

    def stage(self, state):
        for stage, expected in enumerate(self.states):
            if state["state_version"] == stage and all(state[field] == expected[field] for field in self.FIELDS):
                return stage
        raise DomainError("MOCK_SCENARIO_UNSUPPORTED", "Fixture 模式只支援固定展示案例；請接入 B 金融模組")

    def validate_state(self, state):
        validate("FinancialState", state, internal=True)
        self.stage(state)

    def calculate_budget(self, state, virtual_account_id):
        self.stage(state)
        if virtual_account_id != "virtual-c":
            raise DomainError("MOCK_SCENARIO_UNSUPPORTED", "Fixture 僅支援自由支出預算查詢")
        if state["state_version"] == 2:
            return load_example("budget")
        return {"virtual_account_id": "virtual-c", "allocated_minor": 2000000, "reserved_minor": 0, "spendable_minor": 2000000, "budget_remaining_minor": 2000000}

    def optimize_deposits(self, state, horizon_days, minimum_living_minor, now):
        stage = self.stage(state)
        if horizon_days != 365 or minimum_living_minor != 2000000:
            raise DomainError("MOCK_SCENARIO_UNSUPPORTED", "Fixture 僅支援365天與保留兩萬元的固定案例")
        candidate = load_example("deposit_candidate")
        candidate.update(base_state_version=state["state_version"], demo_epoch=state["demo_epoch"])
        if stage != 0:
            candidate["actions"] = []
            candidate["reasoning"] = ["固定展示的存款調整已完成；Fixture 不再產生搬移"]
        return candidate

    def recommend_payment(self, state, amount_minor, virtual_account_id, category, channel, merchant, now):
        if (self.stage(state) != 1 or amount_minor != 300000 or virtual_account_id != "virtual-c"
                or category != "electronics" or channel != "online" or merchant != "Mock Electronics"):
            raise DomainError("MOCK_SCENARIO_UNSUPPORTED", "Fixture 僅支援搬移後的三千元耳機展示案例")
        plan = load_example("payment_plan")
        return {
            "candidate_id": "candidate-payment-001", "plan_type": plan["plan_type"],
            "base_state_version": state["state_version"], "demo_epoch": state["demo_epoch"],
            **{key: plan[key] for key in ("actions", "expected_benefits", "constraints", "reasoning")},
            "alternatives": [
                {"card_id": "card-a", "estimated_cashback_minor": 6000, "eligible": True, "reasons": ["2%實得60元"]},
                {"card_id": "card-b", "estimated_cashback_minor": 1000, "eligible": True, "reasons": ["剩餘回饋上限10元"]},
            ],
        }

    def plan_transfer(self, **kwargs):
        raise DomainError("MOCK_SCENARIO_UNSUPPORTED", "任意轉帳規劃須先接入 B 模組")

    def apply_actions(self, state, actions, plan_id, now):
        stage = self.stage(state)
        if stage not in (0, 1):
            raise DomainError("MOCK_SCENARIO_UNSUPPORTED", "固定展示已完成")
        expected = load_example("plan" if stage == 0 else "payment_plan")
        if actions != expected["actions"]:
            raise DomainError("REPLAN_REQUIRED", "Fixture 不接受變更後的動作")
        for benefit in state["benefits"]:
            if not benefit["valid_from"] <= now <= benefit["valid_until"]:
                raise DomainError("REPLAN_REQUIRED", "Mock 優惠已不在有效期間")
        new_state = deepcopy(self.states[stage + 1])
        tx = deepcopy(new_state["transactions"][-1])
        tx.update(plan_id=plan_id, transaction_id=f"tx-{plan_id}", created_at=now)
        new_state.update(
            demo_epoch=state["demo_epoch"], state_version=state["state_version"], as_of=now,
            transactions=deepcopy(state["transactions"]) + [tx],
        )
        return {"new_state": new_state, "transactions": [tx]}
