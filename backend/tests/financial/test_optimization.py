"""FR-OPT-001/002/003: optimize_deposits, recommend_payment, plan_transfer (T-04..T-10, T-13)."""

from __future__ import annotations

from backend.financial import apply_actions, optimize_deposits, plan_transfer, recommend_payment
from backend.financial.errors import (
    ALLOCATION_MISMATCH,
    BENEFIT_EXPIRED,
    BUDGET_EXCEEDED,
    INSUFFICIENT_FUNDS,
    INVALID_ARGUMENT,
    RESERVED_FUNDS,
)

from .support import (
    FROZEN_NOW,
    PAYMENT_PLAN_NOW,
    FinancialTestCase,
    account,
    benefit,
    card,
    cash,
    load_example,
    purpose_total,
    seed_state,
    set_allocation,
    set_balance,
    state_after_deposit,
    state_after_payment,
    va,
)


def _transfer(result: dict) -> dict:
    return {a["source_account_id"] + "->" + a["destination_account_id"]: a for a in result["actions"]}


class DepositOptimizationTests(FinancialTestCase):
    def optimize(self, state, horizon=365, living=2_000_000, **kwargs):
        result = self.assertUnchanged(optimize_deposits, state, horizon, living, FROZEN_NOW, **kwargs)
        self.assertSchemaValid(result, "CandidateResult")
        return result

    def test_golden_candidate_matches_fixture(self):
        result = self.optimize(seed_state())
        fixture = load_example("deposit_candidate.json")
        for key in fixture:
            if key not in ("candidate_id", "reasoning"):
                self.assertEqual(result[key], fixture[key], key)
        self.assertTrue(result["candidate_id"].startswith("cand-deposit-"))
        self.assertTrue(any("NT$30,000" in line and "3%" in line for line in result["reasoning"]))

    def test_t04_seed_365_days(self):
        result = self.optimize(seed_state())
        [action] = result["actions"]
        self.assertEqual((action["source_account_id"], action["destination_account_id"]), ("account-a", "account-c"))
        self.assertEqual(action["amount_minor"], 3_000_000)
        self.assertTrue(action["uses_free_transfer"])
        self.assertEqual(action["purpose_moves"], [
            {"virtual_account_id": "virtual-a", "amount_minor": 1_000_000},
            {"virtual_account_id": "virtual-b", "amount_minor": 2_000_000},
        ])
        eb = result["expected_benefits"]
        self.assertEqual(
            (eb["interest_before_minor"], eb["interest_after_minor"], eb["transfer_cost_minor"], eb["net_benefit_minor"]),
            (270_000, 330_000, 0, 60_000),
        )

    def test_t05_seed_30_days(self):
        result = self.optimize(seed_state(), horizon=30)
        self.assertEqual(result["actions"][0]["amount_minor"], 3_000_000)
        eb = result["expected_benefits"]
        self.assertEqual((eb["interest_before_minor"], eb["interest_after_minor"], eb["net_benefit_minor"]),
                         (22_192, 27_123, 4_931))
        self.assertEqual(eb["horizon_days"], 30)

    def test_t06_no_free_quota_with_authorized_living_fee(self):
        state = seed_state()
        account(state, "account-a")["free_transfers_remaining"] = 0
        result = self.optimize(state, max_transfer_cost_minor=1_500, fee_virtual_account_id="virtual-a")
        [action] = result["actions"]
        self.assertEqual(action["amount_minor"], 2_998_500)
        self.assertEqual((action["fee_minor"], action["fee_virtual_account_id"], action["uses_free_transfer"]),
                         (1_500, "virtual-a", False))
        self.assertEqual(action["purpose_moves"], [
            {"virtual_account_id": "virtual-a", "amount_minor": 998_500},
            {"virtual_account_id": "virtual-b", "amount_minor": 2_000_000},
        ])
        eb = result["expected_benefits"]
        self.assertEqual(
            (eb["interest_before_minor"], eb["interest_after_minor"], eb["transfer_cost_minor"], eb["net_benefit_minor"]),
            (270_000, 329_955, 1_500, 58_455),
        )
        self.assertEqual(result["constraints"]["max_transfer_cost_minor"], 1_500)
        new_state = apply_actions(state, result["actions"], "plan-t06", FROZEN_NOW)["new_state"]
        self.assertEqual([a["balance_minor"] for a in new_state["accounts"]], [2_000_000, 8_000_000, 4_998_500])
        self.assertEqual(purpose_total(new_state, "virtual-a"), 2_998_500)

    def test_no_free_quota_and_no_fee_authorization_gives_no_plan(self):
        state = seed_state()
        account(state, "account-a")["free_transfers_remaining"] = 0
        result = self.optimize(state)
        self.assertEqual(result["actions"], [])
        self.assertEqual(result["expected_benefits"]["net_benefit_minor"], 0)

    def test_fee_without_named_purpose_never_taken_from_protected(self):
        state = seed_state()
        account(state, "account-a")["free_transfers_remaining"] = 0
        result = self.optimize(state, max_transfer_cost_minor=1_500)  # A only holds protected purposes
        self.assertEqual(result["actions"], [])

    def test_changed_destination_room(self):
        state = seed_state()
        set_balance(state, "account-c", 4_000_000)
        set_allocation(state, "account-c", "virtual-c", 4_000_000)
        result = self.optimize(state)
        [action] = result["actions"]
        self.assertEqual(action["amount_minor"], 1_000_000)
        self.assertEqual(action["purpose_moves"], [{"virtual_account_id": "virtual-b", "amount_minor": 1_000_000}])
        eb = result["expected_benefits"]
        self.assertEqual((eb["interest_before_minor"], eb["interest_after_minor"], eb["net_benefit_minor"]),
                         (330_000, 350_000, 20_000))

    def test_changed_minimum_balance(self):
        state = seed_state()
        account(state, "account-a")["minimum_balance_minor"] = 4_000_000
        result = self.optimize(state)
        [action] = result["actions"]
        self.assertEqual(action["amount_minor"], 1_000_000)
        self.assertEqual(result["expected_benefits"]["net_benefit_minor"], 20_000)
        self.assertIn("account-a 保留 NT$40,000", result["expected_benefits"]["assumptions"][2])

    def test_reserved_funds_are_never_moved(self):
        state = seed_state()
        purchase = recommend_payment(state, 1_000_000, "virtual-a", "electronics", "online", "Mock Store", FROZEN_NOW)
        self.assertEqual(purchase["actions"][0]["source_account_id"], "account-a")
        state = apply_actions(state, purchase["actions"], "plan-reserve", FROZEN_NOW)["new_state"]
        result = self.optimize(state)
        [action] = result["actions"]
        self.assertEqual(action["amount_minor"], 2_000_000)  # 5M - 2M minimum - 1M reserved
        self.assertEqual(action["purpose_moves"], [{"virtual_account_id": "virtual-b", "amount_minor": 2_000_000}])
        self.assertEqual(result["expected_benefits"]["net_benefit_minor"], 40_000)

    def test_after_payment_state_has_no_further_plan(self):
        result = self.optimize(state_after_payment())
        self.assertEqual(result["actions"], [])
        self.assertEqual(result["base_state_version"], 2)

    def test_expired_destination_benefit_excluded(self):
        state = seed_state()
        benefit(state, "deposit-c")["valid_until"] = "2026-12-03T23:59:59Z"
        result = self.optimize(state)
        self.assertEqual(list(_transfer(result)), ["account-a->account-b"])
        eb = result["expected_benefits"]
        self.assertEqual(result["actions"][0]["amount_minor"], 2_000_000)
        self.assertEqual((eb["interest_before_minor"], eb["interest_after_minor"], eb["net_benefit_minor"]),
                         (210_000, 230_000, 20_000))

    def test_unregistered_destination_benefit_excluded(self):
        state = seed_state()
        benefit(state, "deposit-c").update(registration_required=True, registered=False)
        self.assertEqual(list(_transfer(self.optimize(state))), ["account-a->account-b"])

    def test_horizon_beyond_benefit_validity_refused(self):
        state = seed_state()
        benefit(state, "deposit-c")["valid_until"] = "2027-06-30T00:00:00Z"
        self.assertDomainError(BENEFIT_EXPIRED, optimize_deposits, state, 365, 2_000_000, FROZEN_NOW)
        self.assertEqual(self.optimize(state, horizon=30)["actions"][0]["amount_minor"], 3_000_000)

    def test_living_requirement_above_available(self):
        result = self.optimize(seed_state(), living=3_000_001)
        self.assertEqual(result["actions"], [])

    def test_deterministic_candidate_id(self):
        first = self.optimize(seed_state())
        self.assertEqual(first, self.optimize(seed_state()))
        bumped = seed_state()
        bumped["state_version"] = 7
        self.assertNotEqual(first["candidate_id"], self.optimize(bumped)["candidate_id"])
        self.assertNotEqual(first["candidate_id"], self.optimize(seed_state(), horizon=30)["candidate_id"])

    def test_invalid_arguments(self):
        for horizon in (0, 366, True, "30", 30.0):
            self.assertDomainError(INVALID_ARGUMENT, optimize_deposits, seed_state(), horizon, 2_000_000, FROZEN_NOW)
        self.assertDomainError(INVALID_ARGUMENT, optimize_deposits, seed_state(), 365, -1, FROZEN_NOW)
        self.assertDomainError(INVALID_ARGUMENT, optimize_deposits, seed_state(), 365, 2_000_000, "not-a-time")
        self.assertDomainError(INVALID_ARGUMENT, optimize_deposits, seed_state(), 365, 2_000_000, "2026-12-04T06:00:00")

    def test_unbalanced_state_never_reaches_optimizer(self):
        state = seed_state()
        state["allocations"][1]["allocated_minor"] += 1
        self.assertDomainError(ALLOCATION_MISMATCH, optimize_deposits, state, 365, 2_000_000, FROZEN_NOW)


class PaymentRecommendationTests(FinancialTestCase):
    def recommend(self, state, amount=300_000, va_id="virtual-c", category="electronics", channel="online",
                  merchant="Mock Electronics", now=FROZEN_NOW):
        result = self.assertUnchanged(recommend_payment, state, amount, va_id, category, channel, merchant, now)
        self.assertSchemaValid(result, "CandidateResult")
        return result

    def test_golden_payment_matches_fixture(self):
        result = self.recommend(state_after_deposit(), now=PAYMENT_PLAN_NOW)
        plan = load_example("payment_plan.json")
        self.assertEqual(result["actions"], plan["actions"])
        self.assertEqual(result["constraints"], plan["constraints"])
        self.assertEqual(result["base_state_version"], plan["base_state_version"])
        expected = {k: v for k, v in plan["expected_benefits"].items() if k != "assumptions"}
        self.assertEqual({k: v for k, v in result["expected_benefits"].items() if k != "assumptions"}, expected)

    def test_t09_real_cashback_beats_nominal_rate(self):
        result = self.recommend(seed_state())
        self.assertEqual(result["actions"][0]["card_id"], "card-a")
        self.assertEqual(result["expected_benefits"]["cashback_minor"], 6_000)
        alternatives = {a["card_id"]: a for a in result["alternatives"]}
        self.assertEqual(alternatives["card-a"]["estimated_cashback_minor"], 6_000)
        self.assertEqual(alternatives["card-b"]["estimated_cashback_minor"], 1_000)
        self.assertTrue(all(a["eligible"] for a in alternatives.values()))
        self.assertTrue(any("NT$60" in r and "NT$10" in r for r in result["reasoning"]))

    def test_t10_expired_card_and_exhausted_cap(self):
        state = seed_state()
        benefit(state, "cashback-a").update(valid_from="2026-11-01T00:00:00Z", valid_until="2026-11-30T23:59:59Z")
        card(state, "card-b")["cashback_used_minor"] = 10_000
        result = self.recommend(state)
        alternatives = {a["card_id"]: a for a in result["alternatives"]}
        self.assertFalse(alternatives["card-a"]["eligible"])
        self.assertTrue(any("過期" in r for r in alternatives["card-a"]["reasons"]))
        self.assertTrue(alternatives["card-b"]["eligible"])
        self.assertEqual(alternatives["card-b"]["estimated_cashback_minor"], 0)
        self.assertEqual(result["actions"][0]["card_id"], "card-b")
        self.assertEqual(result["expected_benefits"]["cashback_minor"], 0)

    def test_no_eligible_card_gives_no_plan(self):
        result = self.recommend(seed_state(), category="groceries")
        self.assertEqual(result["actions"], [])
        self.assertFalse(any(a["eligible"] for a in result["alternatives"]))

    def test_t13_budget_exceeded_even_with_large_credit(self):
        state = seed_state()
        for item in state["credit_cards"]:
            item["credit_limit_minor"] = 1_000_000_000
        self.assertDomainError(BUDGET_EXCEEDED, recommend_payment, state, 2_000_001, "virtual-c",
                               "electronics", "online", "Mock Electronics", FROZEN_NOW)

    def test_budget_ok_but_cash_short(self):
        state = seed_state()
        va(state, "virtual-c")["budget_minor"] = 5_000_000
        self.assertDomainError(INSUFFICIENT_FUNDS, recommend_payment, state, 2_000_001, "virtual-c",
                               "electronics", "online", "Mock Electronics", FROZEN_NOW)

    def test_reserved_cash_not_reused(self):
        state = state_after_payment()
        self.assertDomainError(BUDGET_EXCEEDED, recommend_payment, state, 1_700_001, "virtual-c",
                               "electronics", "online", "Mock Electronics", FROZEN_NOW)
        self.assertEqual(self.recommend(state, amount=1_700_000)["actions"][0]["amount_minor"], 1_700_000)

    def test_changed_cap_flips_choice(self):
        state = seed_state()
        card(state, "card-b")["cashback_used_minor"] = 0
        result = self.recommend(state)
        self.assertEqual(result["actions"][0]["card_id"], "card-b")
        self.assertEqual(result["expected_benefits"]["cashback_minor"], 10_000)

    def test_insufficient_credit_makes_card_ineligible(self):
        state = seed_state()
        card(state, "card-a")["credit_limit_minor"] = 200_000
        result = self.recommend(state)
        self.assertEqual(result["actions"][0]["card_id"], "card-b")
        self.assertFalse({a["card_id"]: a for a in result["alternatives"]}["card-a"]["eligible"])

    def test_registration_required_card_ineligible(self):
        state = seed_state()
        benefit(state, "cashback-a").update(registration_required=True, registered=False)
        self.assertEqual(self.recommend(state)["actions"][0]["card_id"], "card-b")

    def test_invalid_arguments(self):
        cases = [
            (0, "virtual-c", "electronics", "online", "m"),
            (300_000.0, "virtual-c", "electronics", "online", "m"),
            (300_000, "virtual-z", "electronics", "online", "m"),
            (300_000, "virtual-c", "electronics", "phone", "m"),
            (300_000, "virtual-c", "", "online", "m"),
            (300_000, "virtual-c", "electronics", "online", " "),
        ]
        for args in cases:
            self.assertDomainError(INVALID_ARGUMENT, recommend_payment, seed_state(), *args, FROZEN_NOW)


class TransferPlanTests(FinancialTestCase):
    def plan(self, state, src="account-a", dst="account-c", amount=1_000_000, va_id="virtual-b", **kwargs):
        result = self.assertUnchanged(plan_transfer, state, src, dst, amount, va_id, FROZEN_NOW, **kwargs)
        self.assertSchemaValid(result, "CandidateResult")
        return result

    def test_free_transfer(self):
        result = self.plan(seed_state())
        [action] = result["actions"]
        self.assertTrue(action["uses_free_transfer"])
        self.assertEqual(action["fee_minor"], 0)
        self.assertEqual(action["purpose_moves"], [{"virtual_account_id": "virtual-b", "amount_minor": 1_000_000}])
        self.assertEqual(result["plan_type"], "transfer")
        self.assertEqual(result["expected_benefits"]["net_benefit_minor"], 20_000)

    def test_t07_paid_transfer_fee_from_living(self):
        state = seed_state()
        account(state, "account-a")["free_transfers_remaining"] = 0
        result = self.plan(state, amount=100_000, va_id="virtual-a", max_transfer_cost_minor=1_500)
        [action] = result["actions"]
        self.assertEqual((action["fee_minor"], action["fee_virtual_account_id"]), (1_500, "virtual-a"))
        self.assertEqual(result["constraints"]["max_transfer_cost_minor"], 1_500)
        applied = apply_actions(state, result["actions"], "plan-t07", FROZEN_NOW)
        new_state = applied["new_state"]
        self.assertEqual(account(new_state, "account-a")["balance_minor"], 4_898_500)
        self.assertEqual(account(new_state, "account-c")["balance_minor"], 2_100_000)
        self.assertEqual(cash(new_state), 14_998_500)
        self.assertEqual(purpose_total(new_state, "virtual-a"), 2_998_500)
        self.assertEqual(sum(t["expense_minor"] for t in applied["transactions"]), 1_500)

    def test_t08_insufficient_or_unknown(self):
        self.assertDomainError(INSUFFICIENT_FUNDS, plan_transfer, seed_state(), "account-a", "account-c",
                               5_000_001, "virtual-a", FROZEN_NOW)
        self.assertDomainError(INVALID_ARGUMENT, plan_transfer, seed_state(), "account-a", "account-x",
                               100_000, "virtual-a", FROZEN_NOW)
        state = seed_state()
        before = seed_state()
        self.assertDomainError(INSUFFICIENT_FUNDS, plan_transfer, state, "account-a", "account-c",
                               5_000_001, "virtual-a", FROZEN_NOW)
        self.assertEqual(state, before)

    def test_minimum_balance_enforced(self):
        state = seed_state()
        account(state, "account-a")["minimum_balance_minor"] = 3_000_000
        self.assertDomainError(INSUFFICIENT_FUNDS, plan_transfer, state, "account-a", "account-c",
                               2_500_000, "virtual-a", FROZEN_NOW)

    def test_paid_transfer_without_authorization_gives_no_plan(self):
        # P0 API/Agent keep the default (no fee authorization), as agreed with C.
        state = seed_state()
        account(state, "account-a")["free_transfers_remaining"] = 0
        result = self.plan(state, amount=100_000, va_id="virtual-a")
        self.assertEqual(result["actions"], [])
        self.assertEqual(result["expected_benefits"]["net_benefit_minor"], 0)
        self.assertEqual(result["constraints"]["max_transfer_cost_minor"], 0)
        self.assertIn("NT$15", result["reasoning"][0])
        too_low = self.plan(state, amount=100_000, va_id="virtual-a", max_transfer_cost_minor=1_499)
        self.assertEqual(too_low["actions"], [])

    def test_demo_state_after_deposit_has_no_paid_transfer(self):
        result = self.plan(state_after_deposit(), src="account-c", dst="account-b", amount=100_000,
                           va_id="virtual-c")
        self.assertEqual(result["actions"], [])

    def test_fee_needs_room_in_fee_purpose(self):
        state = seed_state()
        account(state, "account-a")["free_transfers_remaining"] = 0
        self.assertDomainError(INSUFFICIENT_FUNDS, plan_transfer, state, "account-a", "account-c",
                               3_000_000, "virtual-a", FROZEN_NOW, max_transfer_cost_minor=1_500)

    def test_reserved_funds_cannot_be_transferred(self):
        self.assertDomainError(RESERVED_FUNDS, plan_transfer, state_after_payment(), "account-c", "account-b",
                               2_000_000, "virtual-c", FROZEN_NOW)

    def test_same_account_and_same_bank_rejected(self):
        self.assertDomainError(INVALID_ARGUMENT, plan_transfer, seed_state(), "account-a", "account-a",
                               100_000, "virtual-a", FROZEN_NOW)
        state = seed_state()
        state["accounts"].append(dict(account(state, "account-a"), account_id="account-a2", balance_minor=0,
                                      available_balance_minor=0))
        self.assertDomainError(INVALID_ARGUMENT, plan_transfer, state, "account-a", "account-a2",
                               100_000, "virtual-a", FROZEN_NOW)

    def test_invalid_amount(self):
        for amount in (0, -1, 1.5, True):
            self.assertDomainError(INVALID_ARGUMENT, plan_transfer, seed_state(), "account-a", "account-c",
                                   amount, "virtual-a", FROZEN_NOW)
        self.assertDomainError(INVALID_ARGUMENT, plan_transfer, seed_state(), "account-a", "account-c",
                               100_000, "virtual-a", FROZEN_NOW, max_transfer_cost_minor=-1)
