"""FR-ACC-001 / FR-EXEC-001 (B side): apply_actions (T-07, T-11, T-12, T-14) and the full chain."""

from __future__ import annotations

import copy
import time

from backend.financial import (
    apply_actions,
    calculate_budget,
    calculate_summary,
    optimize_deposits,
    plan_transfer,
    recommend_payment,
)
from backend.financial import accounting
from backend.financial.errors import (
    BUDGET_EXCEEDED,
    DUPLICATE_ACTION,
    HISTORY_LIMIT,
    INELIGIBLE_BENEFIT,
    INSUFFICIENT_FUNDS,
    INVALID_ARGUMENT,
    REPLAN_REQUIRED,
    RESERVED_FUNDS,
)

from .support import (
    CONFIRM_NOW,
    FROZEN_NOW,
    PAYMENT_CONFIRM_NOW,
    PAYMENT_PLAN_NOW,
    FinancialTestCase,
    account,
    allocation,
    benefit,
    card,
    cash,
    load_example,
    purpose_total,
    seed_state,
    state_after_deposit,
    state_after_payment,
    va,
)

DEPOSIT_ACTION = load_example("deposit_candidate.json")["actions"][0]
PAYMENT_ACTION = load_example("payment_plan.json")["actions"][0]


def card_payment(amount=300_000, action_id="action-card-payment-001", source="account-c", va_id="virtual-c",
                 card_id="card-a") -> dict:
    return {"action_id": action_id, "type": "card_payment", "amount_minor": amount,
            "source_account_id": source, "virtual_account_id": va_id, "card_id": card_id}


def paid_transfer(amount=100_000, fee=1_500, fee_va="virtual-a", action_id="action-001") -> dict:
    return {"action_id": action_id, "type": "bank_transfer", "amount_minor": amount,
            "source_account_id": "account-a", "destination_account_id": "account-c", "fee_minor": fee,
            "fee_virtual_account_id": fee_va, "uses_free_transfer": False,
            "purpose_moves": [{"virtual_account_id": "virtual-a", "amount_minor": amount}]}


class ApplyActionsTests(FinancialTestCase):
    def apply(self, state, actions, plan_id="plan-test", now=FROZEN_NOW):
        result = self.assertUnchanged(apply_actions, state, actions, plan_id, now)
        self.assertSchemaValid(result, "ApplyResult")
        return result

    def assertRejected(self, code, state, actions):
        before = copy.deepcopy(state)
        self.assertDomainError(code, apply_actions, state, actions, "plan-test", FROZEN_NOW)
        self.assertEqual(state, before)

    # --- golden fixtures -----------------------------------------------------------------
    def test_golden_deposit_execution_matches_confirm_fixture(self):
        result = self.apply(seed_state(), [DEPOSIT_ACTION], "plan-deposit-001", CONFIRM_NOW)
        new_state = result["new_state"]
        self.assertEqual(new_state["state_version"], 0, "B must not increment state_version")
        expected = load_example("confirm.json")["dashboard"]["state"]
        self.assertEqual(result["transactions"][0]["transaction_id"], "tx-plan-deposit-001-action-001")
        new_state["state_version"] += 1  # C's single increment at commit
        new_state["transactions"][0]["transaction_id"] = expected["transactions"][0]["transaction_id"]
        self.assertEqual(new_state, expected)

    def test_golden_payment_execution_matches_payment_confirm_fixture(self):
        result = self.apply(state_after_deposit(), [PAYMENT_ACTION], "plan-payment-001", PAYMENT_CONFIRM_NOW)
        new_state = result["new_state"]
        expected = load_example("payment_confirm.json")["dashboard"]["state"]
        new_state["state_version"] += 1
        new_state["transactions"][-1]["transaction_id"] = expected["transactions"][-1]["transaction_id"]
        self.assertEqual(new_state, expected)
        self.assertEqual(len(new_state["transactions"]), 2, "history keeps deposit and card_purchase")

    # --- TEST_PLAN cases -------------------------------------------------------------------
    def test_t07_paid_transfer_fee_is_separate_expense(self):
        state = seed_state()
        account(state, "account-a")["free_transfers_remaining"] = 0
        result = self.apply(state, [paid_transfer()])
        new_state = result["new_state"]
        self.assertEqual(account(new_state, "account-a")["balance_minor"], 4_898_500)
        self.assertEqual(account(new_state, "account-c")["balance_minor"], 2_100_000)
        self.assertEqual(cash(new_state), 14_998_500)
        self.assertEqual(purpose_total(new_state, "virtual-a"), 2_998_500)
        self.assertEqual(va(new_state, "virtual-a")["spent_minor"], 1_500)
        kinds = [(t["kind"], t["amount_minor"], t["expense_minor"]) for t in result["transactions"]]
        self.assertEqual(kinds, [("bank_transfer", 100_000, 0), ("transfer_fee", 1_500, 1_500)])

    def test_t11_card_purchase_after_deposit(self):
        new_state = self.apply(state_after_deposit(), [PAYMENT_ACTION], "plan-payment-001", PAYMENT_CONFIRM_NOW)["new_state"]
        summary = calculate_summary(new_state)
        self.assertEqual(summary, {"cash_minor": 15_000_000, "reserved_minor": 300_000, "spendable_minor": 14_700_000,
                                   "liabilities_minor": 300_000, "net_assets_minor": 14_700_000})
        self.assertEqual(va(new_state, "virtual-c")["spent_minor"], 300_000)
        self.assertEqual(calculate_budget(new_state, "virtual-c")["budget_remaining_minor"], 1_700_000)
        self.assertEqual(card(new_state, "card-a")["cashback_used_minor"], 6_000)

    def test_t12_full_card_payment(self):
        result = self.apply(state_after_payment(), [card_payment()], "plan-card-payment-001")
        new_state = result["new_state"]
        summary = calculate_summary(new_state)
        self.assertEqual(summary["cash_minor"], 14_700_000)
        self.assertEqual((summary["reserved_minor"], summary["liabilities_minor"]), (0, 0))
        self.assertEqual(summary["net_assets_minor"], 14_700_000)
        self.assertEqual(va(new_state, "virtual-c")["spent_minor"], 300_000)
        self.assertEqual(result["transactions"][0]["expense_minor"], 0)
        self.assertEqual(allocation(new_state, "account-c", "virtual-c")["allocated_minor"], 1_700_000)
        self.assertEqual(card(new_state, "card-a")["outstanding_minor"], 0)

    def test_t14_second_action_fails_nothing_applied(self):
        state = seed_state()
        too_big = dict(copy.deepcopy(PAYMENT_ACTION), action_id="action-002", amount_minor=2_000_001)
        first = dict(copy.deepcopy(PAYMENT_ACTION), source_account_id="account-c", amount_minor=100_000,
                     estimated_cashback_minor=2_000)
        self.assertRejected(BUDGET_EXCEEDED, state, [first, too_big])
        self.assertEqual(state["transactions"], [])

    # --- rejections --------------------------------------------------------------------------
    def test_duplicate_action_id(self):
        self.assertRejected(DUPLICATE_ACTION, seed_state(), [DEPOSIT_ACTION, DEPOSIT_ACTION])

    def test_same_plan_applied_twice(self):
        # The second application is otherwise feasible; only the (plan, action) identity blocks it.
        once = apply_actions(state_after_deposit(), [PAYMENT_ACTION], "plan-payment-001", PAYMENT_CONFIRM_NOW)
        self.assertDomainError(DUPLICATE_ACTION, apply_actions, once["new_state"], [PAYMENT_ACTION],
                               "plan-payment-001", PAYMENT_CONFIRM_NOW)

    def test_same_account_transfer(self):
        action = dict(copy.deepcopy(DEPOSIT_ACTION), destination_account_id="account-a")
        self.assertRejected(INVALID_ARGUMENT, seed_state(), [action])

    def test_purpose_moves_must_sum_to_amount(self):
        action = copy.deepcopy(DEPOSIT_ACTION)
        action["purpose_moves"][0]["amount_minor"] -= 1
        self.assertRejected(INVALID_ARGUMENT, seed_state(), [action])

    def test_transfer_below_minimum_balance(self):
        action = copy.deepcopy(DEPOSIT_ACTION)
        action["amount_minor"] = 3_000_001
        action["purpose_moves"][1]["amount_minor"] = 2_000_001
        self.assertRejected(INSUFFICIENT_FUNDS, seed_state(), [action])

    def test_reserved_funds_cannot_be_transferred(self):
        action = {"action_id": "action-001", "type": "bank_transfer", "amount_minor": 1_800_000,
                  "source_account_id": "account-c", "destination_account_id": "account-b", "fee_minor": 1_500,
                  "fee_virtual_account_id": "virtual-a", "uses_free_transfer": False,
                  "purpose_moves": [{"virtual_account_id": "virtual-c", "amount_minor": 1_800_000}]}
        self.assertRejected(RESERVED_FUNDS, state_after_payment(), [action])

    def test_fee_mismatch_requires_replan(self):
        state = seed_state()
        account(state, "account-a")["free_transfers_remaining"] = 0
        self.assertRejected(REPLAN_REQUIRED, state, [paid_transfer(fee=1_000)])
        self.assertRejected(REPLAN_REQUIRED, state, [DEPOSIT_ACTION])  # free quota already used
        self.assertRejected(REPLAN_REQUIRED, seed_state(), [paid_transfer()])  # free quota still available

    def test_paid_transfer_needs_fee_purpose(self):
        state = seed_state()
        account(state, "account-a")["free_transfers_remaining"] = 0
        self.assertRejected(INVALID_ARGUMENT, state, [paid_transfer(fee_va=None)])

    def test_cashback_cap_change_requires_replan(self):
        state = state_after_deposit()
        card(state, "card-a")["cashback_used_minor"] = 98_000
        self.assertRejected(REPLAN_REQUIRED, state, [PAYMENT_ACTION])

    def test_ineligible_benefit_rejected(self):
        state = state_after_deposit()
        benefit(state, "cashback-a")["valid_until"] = "2026-12-03T00:00:00Z"
        self.assertRejected(INELIGIBLE_BENEFIT, state, [PAYMENT_ACTION])
        self.assertRejected(INELIGIBLE_BENEFIT, state_after_deposit(),
                            [dict(PAYMENT_ACTION, benefit_id="cashback-b")])

    def test_purchase_over_credit_limit(self):
        state = state_after_deposit()
        card(state, "card-a")["credit_limit_minor"] = 299_999
        self.assertRejected(INSUFFICIENT_FUNDS, state, [PAYMENT_ACTION])

    def test_card_payment_beyond_reserve_or_wrong_card(self):
        self.assertRejected(INVALID_ARGUMENT, state_after_payment(), [card_payment(amount=300_001)])
        self.assertRejected(INVALID_ARGUMENT, state_after_payment(), [card_payment(card_id="card-b")])
        self.assertRejected(INVALID_ARGUMENT, state_after_payment(), [card_payment(card_id="card-z")])
        self.assertRejected(INVALID_ARGUMENT, state_after_deposit(), [card_payment()])

    def test_partial_card_payment(self):
        new_state = self.apply(state_after_payment(), [card_payment(amount=100_000)])["new_state"]
        self.assertEqual(allocation(new_state, "account-c", "virtual-c")["reserved_minor"], 200_000)
        self.assertEqual(card(new_state, "card-a")["outstanding_minor"], 200_000)

    def test_purchase_and_payment_in_one_plan(self):
        state = state_after_deposit()
        result = self.apply(state, [PAYMENT_ACTION, card_payment()])
        summary = calculate_summary(result["new_state"])
        self.assertEqual((summary["cash_minor"], summary["reserved_minor"], summary["liabilities_minor"]),
                         (14_700_000, 0, 0))
        self.assertEqual(va(result["new_state"], "virtual-c")["spent_minor"], 300_000, "expense counted once")

    def test_malformed_actions(self):
        state = seed_state()
        self.assertRejected(INVALID_ARGUMENT, state, [])
        self.assertRejected(INVALID_ARGUMENT, state, [dict(DEPOSIT_ACTION, card_id="card-a")])  # unrelated field
        missing = {k: v for k, v in DEPOSIT_ACTION.items() if k != "purpose_moves"}
        self.assertRejected(INVALID_ARGUMENT, state, [missing])
        self.assertRejected(INVALID_ARGUMENT, state, [dict(DEPOSIT_ACTION, amount_minor=3_000_000.0)])
        self.assertRejected(INVALID_ARGUMENT, state, [dict(DEPOSIT_ACTION, type="refund")])
        self.assertRejected(INVALID_ARGUMENT, state, [copy.deepcopy(DEPOSIT_ACTION)] * 11)
        realloc = {"action_id": "a", "type": "virtual_reallocation", "amount_minor": 1,
                   "source_account_id": "account-a", "virtual_account_id": "virtual-b",
                   "destination_virtual_account_id": "virtual-a"}
        self.assertRejected(INVALID_ARGUMENT, state, [realloc])  # P1, not supported yet

    def test_history_limit(self):
        state = seed_state()
        original = accounting.MAX_TRANSACTIONS
        accounting.MAX_TRANSACTIONS = 0
        try:
            self.assertRejected(HISTORY_LIMIT, state, [DEPOSIT_ACTION])
        finally:
            accounting.MAX_TRANSACTIONS = original

    def test_invalid_input_state_or_plan_id(self):
        bad = seed_state()
        bad["accounts"][0]["balance_minor"] += 1
        bad["accounts"][0]["available_balance_minor"] += 1
        self.assertRejected("ALLOCATION_MISMATCH", bad, [DEPOSIT_ACTION])
        self.assertDomainError(INVALID_ARGUMENT, apply_actions, seed_state(), [DEPOSIT_ACTION], "bad id!", FROZEN_NOW)

    def test_long_ids_produce_valid_transaction_ids(self):
        plan_id = "p" * 96
        result = self.apply(seed_state(), [DEPOSIT_ACTION], plan_id)
        self.assertLessEqual(len(result["transactions"][0]["transaction_id"]), 96)


class EndToEndTests(FinancialTestCase):
    """Deposit -> payment -> card payment through the real functions, plus re-planning at v2."""

    def test_full_chain_matches_fixtures_and_rules(self):
        seed = seed_state()
        deposit = optimize_deposits(seed, 365, 2_000_000, FROZEN_NOW)
        state1 = apply_actions(seed, deposit["actions"], "plan-deposit-001", CONFIRM_NOW)["new_state"]
        state1["state_version"] += 1
        payment = recommend_payment(state1, 300_000, "virtual-c", "electronics", "online", "Mock Electronics",
                                    PAYMENT_PLAN_NOW)
        self.assertEqual(payment["base_state_version"], 1)
        state2 = apply_actions(state1, payment["actions"], "plan-payment-001", PAYMENT_CONFIRM_NOW)["new_state"]
        state2["state_version"] += 1
        self.assertEqual(calculate_summary(state2), load_example("payment_confirm.json")["dashboard"]["summary"])

        # Re-planning at version 2 sees the reserve and cannot move it.
        again = optimize_deposits(state2, 365, 2_000_000, PAYMENT_CONFIRM_NOW)
        self.assertEqual(again["actions"], [])
        self.assertDomainError(RESERVED_FUNDS, plan_transfer, state2, "account-c", "account-b", 2_000_000,
                               "virtual-c", PAYMENT_CONFIRM_NOW)

        state3 = apply_actions(state2, [card_payment()], "plan-card-payment-001", PAYMENT_CONFIRM_NOW)["new_state"]
        summary = calculate_summary(state3)
        self.assertEqual((summary["cash_minor"], summary["net_assets_minor"], summary["liabilities_minor"]),
                         (14_700_000, 14_700_000, 0))

    def test_engine_under_200ms(self):
        seed = seed_state()
        state1 = state_after_deposit()
        calls = [
            lambda: optimize_deposits(seed, 365, 2_000_000, FROZEN_NOW),
            lambda: recommend_payment(state1, 300_000, "virtual-c", "electronics", "online", "m", FROZEN_NOW),
            lambda: plan_transfer(seed, "account-a", "account-c", 100_000, "virtual-b", FROZEN_NOW),
            lambda: apply_actions(seed, [DEPOSIT_ACTION], "plan-x", FROZEN_NOW),
            lambda: calculate_budget(seed, "virtual-c"),
        ]
        for call in calls:
            start = time.perf_counter()
            call()
            self.assertLess(time.perf_counter() - start, 0.2)
