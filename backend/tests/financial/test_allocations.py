"""FR-VA-001 / NFR-DATA-001: validate_state invariants and calculate_budget (T-02, T-03)."""

from __future__ import annotations

import copy

from backend.financial import calculate_budget, calculate_summary, validate_state
from backend.financial.accounting import ACTION_REQUIRED_KEYS
from backend.financial.errors import (
    ACCOUNTING_INVARIANT_FAILED,
    ALLOCATION_MISMATCH,
    DUPLICATE_ID,
    INVALID_ARGUMENT,
    INVALID_BANK_DATA,
    RESERVE_EXCEEDS_ALLOCATION,
    UNSUPPORTED_CURRENCY,
)
from backend.financial import validation

from .support import (
    FinancialTestCase,
    allocation,
    load_example,
    schema_defs,
    seed_state,
    state_after_deposit,
    state_after_payment,
)


class SchemaMirrorTests(FinancialTestCase):
    """Field lists in validation.py must stay identical to the shared schema."""

    def test_state_model_keys_match_schema_required(self):
        defs = schema_defs()
        pairs = {
            "FinancialState": validation.STATE_KEYS,
            "User": validation.USER_KEYS,
            "Bank": validation.BANK_KEYS,
            "PhysicalAccount": validation.ACCOUNT_KEYS,
            "VirtualAccount": validation.VIRTUAL_ACCOUNT_KEYS,
            "AccountAllocation": validation.ALLOCATION_KEYS,
            "CreditCard": validation.CARD_KEYS,
            "Transaction": validation.TRANSACTION_KEYS,
            "FinancialBenefit": validation.BENEFIT_KEYS,
            "FinancialGoal": validation.GOAL_KEYS,
        }
        for name, keys in pairs.items():
            self.assertEqual(set(defs[name]["required"]), set(keys), name)
            self.assertEqual(set(defs[name]["properties"]), set(keys), name)

    def test_action_keys_match_plan_action_one_of(self):
        branches = {
            b["properties"]["type"]["const"]: set(b["required"]) for b in schema_defs()["PlanAction"]["oneOf"]
        }
        self.assertEqual(branches, ACTION_REQUIRED_KEYS)


class ValidateStateTests(FinancialTestCase):
    def test_all_canonical_states_are_valid(self):
        for state in (seed_state(), state_after_deposit(), state_after_payment(),
                      load_example("payment_dashboard.json")["state"]):
            self.assertIsNone(self.assertUnchanged(validate_state, state))

    def test_t02_initial_allocation(self):
        state = seed_state()
        totals = {}
        for row in state["allocations"]:
            totals[row["virtual_account_id"]] = totals.get(row["virtual_account_id"], 0) + row["allocated_minor"]
        self.assertEqual(totals, {"virtual-a": 3_000_000, "virtual-b": 10_000_000, "virtual-c": 2_000_000})
        for acct in state["accounts"]:
            column = sum(r["allocated_minor"] for r in state["allocations"] if r["account_id"] == acct["account_id"])
            self.assertEqual(column, acct["balance_minor"])

    def test_t03_allocation_one_minor_over_rejected_and_state_unchanged(self):
        for index in range(4):
            state = seed_state()
            state["allocations"][index]["allocated_minor"] += 1
            before = copy.deepcopy(state)
            self.assertDomainError(ALLOCATION_MISMATCH, validate_state, state)
            self.assertEqual(state, before)

    def test_missing_allocation_for_funded_account_rejected(self):
        state = seed_state()
        state["allocations"] = [r for r in state["allocations"] if r["account_id"] != "account-c"]
        self.assertDomainError(ALLOCATION_MISMATCH, validate_state, state)

    def test_reserved_above_allocated_rejected(self):
        state = seed_state()
        allocation(state, "account-c", "virtual-c")["reserved_minor"] = 2_000_001
        self.assertDomainError(RESERVE_EXCEEDS_ALLOCATION, validate_state, state)

    def test_reserve_without_card_purchase_history_rejected(self):
        state = seed_state()
        allocation(state, "account-c", "virtual-c")["reserved_minor"] = 300_000
        self.assertDomainError(ACCOUNTING_INVARIANT_FAILED, validate_state, state)

    def test_outstanding_without_reserve_rejected(self):
        state = seed_state()
        state["credit_cards"][0]["outstanding_minor"] = 300_000
        self.assertDomainError(ACCOUNTING_INVARIANT_FAILED, validate_state, state)

    def test_reserve_must_match_its_own_card_purchase(self):
        state = state_after_payment()
        state["transactions"][1]["card_id"] = "card-b"  # purchase re-attributed to the other card
        self.assertDomainError(ACCOUNTING_INVARIANT_FAILED, validate_state, state)

    def test_float_and_bool_money_rejected(self):
        state = seed_state()
        state["accounts"][0]["balance_minor"] = 5_000_000.0
        self.assertDomainError(INVALID_BANK_DATA, validate_state, state)
        state = seed_state()
        state["accounts"][0]["free_transfers_remaining"] = True
        self.assertDomainError(INVALID_BANK_DATA, validate_state, state)

    def test_duplicate_ids_rejected(self):
        state = seed_state()
        state["accounts"].append(copy.deepcopy(state["accounts"][0]))
        self.assertDomainError(DUPLICATE_ID, validate_state, state)
        state = seed_state()
        state["allocations"].append(dict(state["allocations"][0], allocated_minor=0))
        self.assertDomainError(DUPLICATE_ID, validate_state, state)

    def test_extra_and_missing_fields_rejected(self):
        state = seed_state()
        state["accounts"][0]["iban"] = "x"
        self.assertDomainError(INVALID_BANK_DATA, validate_state, state)
        state = seed_state()
        del state["goals"]
        self.assertDomainError(INVALID_BANK_DATA, validate_state, state)

    def test_currency_and_frozen_funds_rejected(self):
        state = seed_state()
        state["accounts"][0]["currency"] = "USD"
        self.assertDomainError(UNSUPPORTED_CURRENCY, validate_state, state)
        state = seed_state()
        state["accounts"][0]["available_balance_minor"] = 4_000_000
        self.assertDomainError(INVALID_BANK_DATA, validate_state, state)

    def test_unknown_reference_rejected(self):
        state = seed_state()
        state["allocations"][0]["virtual_account_id"] = "virtual-z"
        self.assertDomainError(ACCOUNTING_INVARIANT_FAILED, validate_state, state)

    def test_benefit_kind_reference_consistency(self):
        state = seed_state()
        state["benefits"][3]["account_id"] = "account-a"  # cashback with an account reference
        self.assertDomainError(INVALID_BANK_DATA, validate_state, state)

    def test_real_looking_source_url_rejected(self):
        state = seed_state()
        state["benefits"][0]["source_url"] = "https://bank.example/rates"
        self.assertDomainError(INVALID_BANK_DATA, validate_state, state)


class BudgetTests(FinancialTestCase):
    def test_seed_budgets(self):
        expected = {"virtual-a": 3_000_000, "virtual-b": 10_000_000, "virtual-c": 2_000_000}
        for va_id, amount in expected.items():
            result = self.assertUnchanged(calculate_budget, seed_state(), va_id)
            self.assertSchemaValid(result, "BudgetResult")
            self.assertEqual(result["allocated_minor"], amount)
            self.assertEqual(result["reserved_minor"], 0)
            self.assertEqual(result["spendable_minor"], amount)
            self.assertEqual(result["budget_remaining_minor"], amount)

    def test_budget_after_payment_matches_fixture(self):
        self.assertEqual(calculate_budget(state_after_payment(), "virtual-c"), load_example("budget.json"))

    def test_deposit_move_keeps_purpose_totals(self):
        for va_id, amount in {"virtual-a": 3_000_000, "virtual-b": 10_000_000, "virtual-c": 2_000_000}.items():
            self.assertEqual(calculate_budget(state_after_deposit(), va_id)["allocated_minor"], amount)

    def test_budget_remaining_is_not_spendable(self):
        state = state_after_payment()
        state["virtual_accounts"][2]["budget_minor"] = 1_000_000  # budget below spent+reserve
        result = calculate_budget(state, "virtual-c")
        self.assertEqual(result["spendable_minor"], 1_700_000)
        self.assertEqual(result["budget_remaining_minor"], 700_000)
        state["virtual_accounts"][2]["budget_minor"] = 100_000  # overspent -> clamp at 0
        self.assertEqual(calculate_budget(state, "virtual-c")["budget_remaining_minor"], 0)

    def test_unknown_virtual_account(self):
        self.assertDomainError(INVALID_ARGUMENT, calculate_budget, seed_state(), "virtual-z")

    def test_unbalanced_state_rejected_before_budget(self):
        state = seed_state()
        state["allocations"][0]["allocated_minor"] += 1
        self.assertDomainError(ALLOCATION_MISMATCH, calculate_budget, state, "virtual-a")

    def test_summary_figures(self):
        self.assertEqual(calculate_summary(seed_state()), load_example("dashboard.json")["summary"])
        self.assertEqual(calculate_summary(state_after_deposit()), load_example("confirm.json")["dashboard"]["summary"])
        payment = load_example("payment_confirm.json")["dashboard"]
        self.assertEqual(calculate_summary(payment["state"]), payment["summary"])
