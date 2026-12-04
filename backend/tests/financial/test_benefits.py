"""FR-BEN-001: applicability, cashback formula and interest rounding."""

from __future__ import annotations

from backend.financial import cashback_for, estimate_interest, is_benefit_applicable
from backend.financial.benefits import benefit_ineligibility_reasons, deposit_rate_tiers
from backend.financial.money import div_round_half_up, format_ntd, format_rate, parse_time

from .support import FROZEN_NOW, FinancialTestCase, benefit, seed_state


def _cashback_benefit(rate: int, cap: int) -> dict:
    return {"cashback_rate_bps": rate, "cashback_cap_minor": cap}


class CashbackTests(FinancialTestCase):
    def test_spec_examples(self):
        self.assertEqual(cashback_for(300_000, _cashback_benefit(500, 10_000), 9_000), 1_000)
        self.assertEqual(cashback_for(300_000, _cashback_benefit(500, 10_000), 10_000), 0)
        self.assertEqual(cashback_for(300_000, _cashback_benefit(200, 100_000), 0), 6_000)

    def test_floor_not_round(self):
        self.assertEqual(cashback_for(333, _cashback_benefit(200, 100_000), 0), 6)  # 6.66 -> 6

    def test_used_above_cap_never_negative(self):
        self.assertEqual(cashback_for(300_000, _cashback_benefit(500, 10_000), 12_000), 0)


class ApplicabilityTests(FinancialTestCase):
    def test_validity_boundaries_inclusive(self):
        item = benefit(seed_state(), "cashback-a")
        self.assertTrue(is_benefit_applicable(item, None, item["valid_from"]))
        self.assertTrue(is_benefit_applicable(item, None, item["valid_until"]))
        self.assertFalse(is_benefit_applicable(item, None, "2028-01-01T00:00:00Z"))
        self.assertFalse(is_benefit_applicable(item, None, "2026-11-30T23:59:59Z"))

    def test_unknown_eligibility_is_not_eligible(self):
        item = dict(benefit(seed_state(), "cashback-a"), eligible=False)
        self.assertFalse(is_benefit_applicable(item, None, FROZEN_NOW))

    def test_registration_required(self):
        item = dict(benefit(seed_state(), "cashback-a"), registration_required=True, registered=False)
        self.assertIn("需登錄但尚未登錄", benefit_ineligibility_reasons(item, None, FROZEN_NOW))
        item["registered"] = True
        self.assertTrue(is_benefit_applicable(item, None, FROZEN_NOW))

    def test_category_and_channel(self):
        item = benefit(seed_state(), "cashback-a")
        self.assertTrue(is_benefit_applicable(item, {"category": "electronics", "channel": "online"}, FROZEN_NOW))
        self.assertTrue(is_benefit_applicable(item, {"category": " Electronics ", "channel": "offline"}, FROZEN_NOW))
        self.assertFalse(is_benefit_applicable(item, {"category": "groceries", "channel": "online"}, FROZEN_NOW))
        narrow = dict(item, channels=["offline"])
        self.assertFalse(is_benefit_applicable(narrow, {"category": "electronics", "channel": "online"}, FROZEN_NOW))


class InterestTests(FinancialTestCase):
    def setUp(self):
        self.tiers, _ = deposit_rate_tiers(seed_state(), parse_time(FROZEN_NOW, "now"), 365)

    def test_seed_annual(self):
        before = {"account-a": 5_000_000, "account-b": 8_000_000, "account-c": 2_000_000}
        after = {"account-a": 2_000_000, "account-b": 8_000_000, "account-c": 5_000_000}
        self.assertEqual(estimate_interest(before, self.tiers, 365), 270_000)
        self.assertEqual(estimate_interest(after, self.tiers, 365), 330_000)

    def test_thirty_days_each_rounded_separately(self):
        before = {"account-a": 5_000_000, "account-b": 8_000_000, "account-c": 2_000_000}
        after = {"account-a": 2_000_000, "account-b": 8_000_000, "account-c": 5_000_000}
        self.assertEqual(estimate_interest(before, self.tiers, 30), 22_192)
        self.assertEqual(estimate_interest(after, self.tiers, 30), 27_123)

    def test_over_cap_uses_standard_rate(self):
        balances = {"account-a": 0, "account-b": 12_000_000, "account-c": 6_000_000}
        # B: 10M*2% + 2M*0.5% = 210,000 ; C: 5M*3% + 1M*0.5% = 155,000
        self.assertEqual(estimate_interest(balances, self.tiers, 365), 365_000)

    def test_round_half_up(self):
        self.assertEqual(div_round_half_up(5, 2), 3)
        self.assertEqual(div_round_half_up(4, 2), 2)
        self.assertEqual(div_round_half_up(7, 4), 2)  # 1.75
        self.assertEqual(div_round_half_up(5, 4), 1)  # 1.25


class FormattingTests(FinancialTestCase):
    def test_display_helpers(self):
        self.assertEqual(format_ntd(3_000_000), "NT$30,000")
        self.assertEqual(format_ntd(1_550), "NT$15.50")
        self.assertEqual(format_ntd(-150), "-NT$1.50")
        self.assertEqual(format_rate(300), "3%")
        self.assertEqual(format_rate(50), "0.5%")
        self.assertEqual(format_rate(125), "1.25%")
