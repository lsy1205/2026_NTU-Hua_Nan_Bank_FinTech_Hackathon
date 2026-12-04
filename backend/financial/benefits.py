"""Benefit applicability, cashback and deposit interest. Pure functions."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from .errors import BENEFIT_EXPIRED, fail
from .money import BPS_DENOMINATOR, DAYS_PER_YEAR, div_round_half_up, parse_time

# (preferred_rate_bps, preferred_cap_minor, standard_rate_bps)
RateTier = tuple[int, int, int]


def normalize_category(category: str) -> str:
    return category.strip().casefold()


def benefit_ineligibility_reasons(benefit: dict, context: dict | None, now: Any) -> list[str]:
    """Why a benefit does not apply. Empty list means it applies.

    ``context`` may carry ``category`` and ``channel`` (cashback). Unknown eligibility counts
    as not eligible; registration must be completed; validity is valid_from <= now <= valid_until.
    """
    context = context or {}
    moment = parse_time(now, "now")
    reasons: list[str] = []
    if benefit["source_type"] != "mock":
        reasons.append("來源未驗證")
    if moment < parse_time(benefit["valid_from"], "valid_from"):
        reasons.append(f"優惠尚未生效（{benefit['valid_from']} 起）")
    if moment > parse_time(benefit["valid_until"], "valid_until"):
        reasons.append(f"優惠已過期（{benefit['valid_until']} 止）")
    if benefit["eligible"] is not True:
        reasons.append("資格未確認，視為不符合")
    if benefit["registration_required"] and not benefit["registered"]:
        reasons.append("需登錄但尚未登錄")
    if benefit["kind"] == "cashback":
        category = context.get("category")
        if category is not None:
            allowed = {normalize_category(c) for c in benefit["categories"]}
            if normalize_category(category) not in allowed:
                reasons.append(f"類別 {category} 不適用")
        channel = context.get("channel")
        if channel is not None and channel not in benefit["channels"]:
            reasons.append(f"通路 {channel} 不適用")
    return reasons


def is_benefit_applicable(benefit: dict, context: dict | None, now: Any) -> bool:
    return not benefit_ineligibility_reasons(benefit, context, now)


def cashback_for(amount_minor: int, benefit: dict, cashback_used_minor: int) -> int:
    """min(floor(amount * rate_bps / 10000), max(0, cap - used)). Cap is on cashback, not spend."""
    raw = amount_minor * benefit["cashback_rate_bps"] // BPS_DENOMINATOR
    remaining = max(0, benefit["cashback_cap_minor"] - cashback_used_minor)
    return min(raw, remaining)


def deposit_rate_tiers(
    state: dict,
    now: datetime,
    horizon_days: int,
    *,
    on_short_validity: str = "raise",
) -> tuple[dict[str, RateTier], list[str]]:
    """Known rate tiers per account, plus human-readable notes for excluded accounts.

    Accounts with no applicable benefit, or with more than one (ambiguous), are left out:
    the optimizer neither moves money from nor to them, and they add 0 interest on both sides.
    A benefit that ends before ``now + horizon_days`` is not assumed to renew: by default the
    whole estimate is refused (BENEFIT_EXPIRED); ``on_short_validity="exclude"`` drops the
    account instead (used for informational transfer estimates).
    """
    horizon_end = now + timedelta(days=horizon_days)
    tiers: dict[str, RateTier] = {}
    notes: list[str] = []
    for account in sorted(state["accounts"], key=lambda a: a["account_id"]):
        account_id = account["account_id"]
        candidates = [
            b for b in state["benefits"]
            if b["kind"] == "deposit_rate" and b["account_id"] == account_id
        ]
        applicable = [b for b in candidates if is_benefit_applicable(b, None, now)]
        if not applicable:
            notes.append(f"{account['name']} 無有效且符合資格的存款優惠，不納入搬移")
            continue
        if len(applicable) > 1:
            notes.append(f"{account['name']} 有多筆存款優惠，條件不明確，保守不動")
            continue
        benefit = applicable[0]
        if parse_time(benefit["valid_until"], "valid_until") < horizon_end:
            if on_short_validity == "raise":
                raise fail(
                    BENEFIT_EXPIRED,
                    f"{benefit['benefit_id']} 於 {benefit['valid_until']} 到期，早於 {horizon_days} 天試算期間；不假設續期",
                )
            notes.append(f"{account['name']} 的優惠在試算期間內到期，不納入估計")
            continue
        tiers[account_id] = (
            benefit["preferred_rate_bps"],
            benefit["preferred_cap_minor"],
            benefit["standard_rate_bps"],
        )
    return tiers, notes


def estimate_interest(balances: dict[str, int], tiers: dict[str, RateTier], horizon_days: int) -> int:
    """Simple interest over all accounts with known tiers, summed exactly, then ROUND_HALF_UP once.

    sum(min(balance,cap)*pref_bps + max(balance-cap,0)*std_bps) * days / (10000*365)
    """
    numerator = 0
    for account_id, (pref_bps, cap, std_bps) in tiers.items():
        balance = balances[account_id]
        numerator += min(balance, cap) * pref_bps + max(balance - cap, 0) * std_bps
    return div_round_half_up(numerator * horizon_days, BPS_DENOMINATOR * DAYS_PER_YEAR)
