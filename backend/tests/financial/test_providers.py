"""FR-OF-001 / FR-BEN-001: Mock providers, normalization and the synthetic seed (T-01)."""

from __future__ import annotations

import copy

from backend.financial import MockBankProvider, build_state_from_providers, normalize_bank_data
from backend.financial.errors import (
    ACCOUNTING_INVARIANT_FAILED,
    DUPLICATE_ID,
    INVALID_BANK_DATA,
    UNSUPPORTED_CURRENCY,
)
from backend.financial.mock_loader import build_seed_state, load_profile, load_raw_bank_fixtures, load_seed

from .support import FinancialTestCase, seed_state


class SeedTests(FinancialTestCase):
    def test_built_seed_equals_seed_file_and_canonical_dashboard_state(self):
        built = build_seed_state()
        self.assertEqual(built, load_seed())
        self.assertEqual(built, seed_state())

    def test_seed_is_schema_valid(self):
        self.assertSchemaValid(load_seed(), "FinancialState")

    def test_t01_three_accounts_two_cards_cash_15m(self):
        state = build_seed_state()
        self.assertEqual(len(state["accounts"]), 3)
        self.assertEqual(len(state["credit_cards"]), 2)
        self.assertEqual(sum(a["balance_minor"] for a in state["accounts"]), 15_000_000)
        self.assertEqual(len(state["benefits"]), 5)
        self.assertEqual(state["transactions"], [])

    def test_everything_is_marked_mock(self):
        state = build_seed_state()
        self.assertTrue(state["user"]["is_mock"])
        self.assertTrue(all(b["provider"] == "mock" and b["source_url"] is None for b in state["banks"]))
        self.assertTrue(all(b["source_type"] == "mock" and b["source_url"] is None for b in state["benefits"]))


class NormalizeBankDataTests(FinancialTestCase):
    def setUp(self):
        self.raws = load_raw_bank_fixtures()
        self.raw_a = self.raws["mock-bank-a"]

    def test_three_providers_present(self):
        self.assertEqual(sorted(self.raws), ["mock-bank-a", "mock-bank-b", "mock-bank-c"])

    def test_balance_preserved_and_fields_renamed_to_schema(self):
        normalized = normalize_bank_data(self.raw_a, "mock-bank-a")
        acct = normalized["accounts"][0]
        self.assertEqual(acct["account_id"], "account-a")
        self.assertEqual(acct["bank_id"], "mock-bank-a")
        self.assertEqual(acct["balance_minor"], 5_000_000)
        self.assertNotIn("id", acct)
        for item in normalized["accounts"]:
            self.assertSchemaValid(item, "PhysicalAccount")
        for item in normalized["credit_cards"]:
            self.assertSchemaValid(item, "CreditCard")
        for item in normalized["benefits"]:
            self.assertSchemaValid(item, "FinancialBenefit")
        self.assertSchemaValid(normalized["banks"][0], "Bank")

    def test_raw_input_not_mutated(self):
        before = copy.deepcopy(self.raw_a)
        normalize_bank_data(self.raw_a, "mock-bank-a")
        self.assertEqual(self.raw_a, before)

    def test_empty_card_and_transaction_lists_allowed(self):
        normalized = normalize_bank_data(self.raws["mock-bank-c"], "mock-bank-c")
        self.assertEqual(normalized["credit_cards"], [])
        self.assertEqual(normalized["transactions"], [])

    def test_duplicate_account_rejected(self):
        raw = copy.deepcopy(self.raw_a)
        raw["accounts"].append(copy.deepcopy(raw["accounts"][0]))
        self.assertDomainError(DUPLICATE_ID, normalize_bank_data, raw, "mock-bank-a")

    def test_missing_available_balance_rejected(self):
        raw = copy.deepcopy(self.raw_a)
        del raw["accounts"][0]["available_balance_minor"]
        self.assertDomainError(INVALID_BANK_DATA, normalize_bank_data, raw, "mock-bank-a")

    def test_missing_balance_rejected_not_defaulted_to_zero(self):
        raw = copy.deepcopy(self.raw_a)
        del raw["accounts"][0]["balance_minor"]
        self.assertDomainError(INVALID_BANK_DATA, normalize_bank_data, raw, "mock-bank-a")

    def test_missing_card_list_rejected(self):
        raw = copy.deepcopy(self.raw_a)
        del raw["cards"]
        self.assertDomainError(INVALID_BANK_DATA, normalize_bank_data, raw, "mock-bank-a")

    def test_negative_amount_rejected(self):
        raw = copy.deepcopy(self.raw_a)
        raw["accounts"][0]["balance_minor"] = -1
        raw["accounts"][0]["available_balance_minor"] = -1
        self.assertDomainError(INVALID_BANK_DATA, normalize_bank_data, raw, "mock-bank-a")

    def test_float_amount_rejected(self):
        raw = copy.deepcopy(self.raw_a)
        raw["accounts"][0]["balance_minor"] = 5_000_000.0
        self.assertDomainError(INVALID_BANK_DATA, normalize_bank_data, raw, "mock-bank-a")

    def test_non_twd_rejected(self):
        raw = copy.deepcopy(self.raw_a)
        raw["accounts"][0]["currency"] = "USD"
        self.assertDomainError(UNSUPPORTED_CURRENCY, normalize_bank_data, raw, "mock-bank-a")
        raw = copy.deepcopy(self.raw_a)
        raw["currency"] = "USD"
        self.assertDomainError(UNSUPPORTED_CURRENCY, normalize_bank_data, raw, "mock-bank-a")

    def test_unknown_bank_rejected(self):
        self.assertDomainError(INVALID_BANK_DATA, normalize_bank_data, self.raw_a, "mock-bank-z")

    def test_available_different_from_balance_rejected(self):
        raw = copy.deepcopy(self.raw_a)
        raw["accounts"][0]["available_balance_minor"] = 4_000_000
        self.assertDomainError(INVALID_BANK_DATA, normalize_bank_data, raw, "mock-bank-a")

    def test_unknown_raw_field_rejected(self):
        raw = copy.deepcopy(self.raw_a)
        raw["accounts"][0]["iban"] = "not-allowed"
        self.assertDomainError(INVALID_BANK_DATA, normalize_bank_data, raw, "mock-bank-a")


class ProviderInterfaceTests(FinancialTestCase):
    def test_provider_returns_copies(self):
        provider = MockBankProvider(load_raw_bank_fixtures()["mock-bank-a"], "mock-bank-a")
        accounts = provider.get_accounts()
        accounts[0]["balance_minor"] = 0
        self.assertEqual(provider.get_accounts()[0]["balance_minor"], 5_000_000)
        self.assertEqual([c["card_id"] for c in provider.get_cards()], ["card-a"])
        self.assertEqual(provider.get_transactions(), [])
        self.assertEqual(sorted(b["benefit_id"] for b in provider.get_benefits()), ["cashback-a", "deposit-a"])

    def test_duplicate_provider_rejected(self):
        raw = load_raw_bank_fixtures()["mock-bank-a"]
        providers = [MockBankProvider(raw, "mock-bank-a"), MockBankProvider(raw, "mock-bank-a")]
        self.assertDomainError(DUPLICATE_ID, build_state_from_providers, providers, load_profile())

    def test_missing_provider_breaks_allocation_matrix(self):
        raws = load_raw_bank_fixtures()
        providers = [MockBankProvider(raws[b], b) for b in ("mock-bank-a", "mock-bank-b")]
        # profile still allocates to account-c, which no provider supplied
        self.assertDomainError(ACCOUNTING_INVARIANT_FAILED, build_state_from_providers, providers, load_profile())
