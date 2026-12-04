"""recommend_payment: compare real cashback (rate, remaining cap, eligibility). Pure.

Ranking is by estimated cashback actually receivable, never by nominal rate; ties by card_id.
Budget is checked before any card: credit limit never substitutes for purpose budget/cash.
"""

from __future__ import annotations

from .accounting import apply_actions
from .benefits import benefit_ineligibility_reasons, cashback_for
from .budgets import budget_for, find_virtual_account
from .candidates import build_constraints, candidate_id, candidate_result, goal_minimum_living
from .errors import BUDGET_EXCEEDED, INSUFFICIENT_FUNDS, INVALID_ARGUMENT, fail
from .money import format_ntd, format_rate, parse_time, require_int, require_text
from .validation import CHANNELS, validate_state

_CHECK_PLAN_ID = "candidate-check"


def _reserve_source(state: dict, virtual_account_id: str, amount: int) -> str | None:
    """First account (by id) whose unreserved purpose cash covers the purchase and keeps the
    account's minimum balance after the reserve. P0 does not split one purchase."""
    accounts = {a["account_id"]: a for a in state["accounts"]}
    reserved_by_account: dict[str, int] = {}
    for row in state["allocations"]:
        reserved_by_account[row["account_id"]] = reserved_by_account.get(row["account_id"], 0) + row["reserved_minor"]
    rows = sorted(
        (r for r in state["allocations"] if r["virtual_account_id"] == virtual_account_id),
        key=lambda r: r["account_id"],
    )
    for row in rows:
        account = accounts[row["account_id"]]
        if row["allocated_minor"] - row["reserved_minor"] < amount:
            continue
        if account["balance_minor"] - reserved_by_account[row["account_id"]] - amount < account["minimum_balance_minor"]:
            continue
        return row["account_id"]
    return None


def _evaluate_card(state: dict, card: dict, amount: int, category: str, channel: str, now: str) -> dict:
    context = {"category": category, "channel": channel}
    reasons: list[str] = []
    best = None
    benefits = sorted(
        (b for b in state["benefits"] if b["kind"] == "cashback" and b["card_id"] == card["card_id"]),
        key=lambda b: b["benefit_id"],
    )
    if not benefits:
        reasons.append("此卡沒有回饋優惠資料")
    for benefit in benefits:
        why_not = benefit_ineligibility_reasons(benefit, context, now)
        if why_not:
            reasons.extend(why_not)
            continue
        value = cashback_for(amount, benefit, card["cashback_used_minor"])
        if best is None or value > best[0]:  # P0: one benefit per card, never stacked
            best = (value, benefit)
    available_credit = card["credit_limit_minor"] - card["outstanding_minor"]
    if available_credit < amount:
        reasons.append(f"可用信用額度 {format_ntd(available_credit)} 不足")
    eligible = best is not None and available_credit >= amount
    result = {
        "card": card,
        "eligible": eligible,
        "cashback": best[0] if eligible else 0,
        "benefit": best[1] if best else None,
        "remaining_cap": None,
        "reasons": reasons,
    }
    if best is not None:
        value, benefit = best
        remaining = max(0, benefit["cashback_cap_minor"] - card["cashback_used_minor"])
        nominal = amount * benefit["cashback_rate_bps"] // 10000
        result["remaining_cap"] = remaining
        result["capped"] = nominal > remaining
        if eligible:
            summary = f"名目 {format_rate(benefit['cashback_rate_bps'])}，實得 {format_ntd(value)}"
            if nominal > remaining:
                summary += f"（剩餘回饋上限僅 {format_ntd(remaining)}）"
            result["reasons"] = [summary, *reasons]
    return result


def recommend_payment(
    state: dict,
    amount_minor: int,
    virtual_account_id: str,
    category: str,
    channel: str,
    merchant: str,
    now: str,
) -> dict:
    """CandidateResult (plan_type payment_recommendation) with every card in alternatives."""
    validate_state(state)
    require_int(amount_minor, "amount_minor", minimum=1)
    va = find_virtual_account(state, virtual_account_id)
    category = require_text(category, "category").strip()
    if channel not in CHANNELS:
        raise fail(INVALID_ARGUMENT, f"channel 必須是 {CHANNELS}")
    merchant = require_text(merchant, "merchant").strip()
    parse_time(now, "now")

    budget = budget_for(state, virtual_account_id)
    if amount_minor > budget["budget_remaining_minor"]:
        raise fail(BUDGET_EXCEEDED, f"「{va['name']}」剩餘預算 {format_ntd(budget['budget_remaining_minor'])} 不足")
    if amount_minor > budget["spendable_minor"]:
        raise fail(INSUFFICIENT_FUNDS, f"「{va['name']}」未保留資金 {format_ntd(budget['spendable_minor'])} 不足")
    source = _reserve_source(state, virtual_account_id, amount_minor)
    if source is None:
        raise fail(INSUFFICIENT_FUNDS, f"沒有單一帳戶的「{va['name']}」未保留資金可支應（P0 不拆分保留款）")

    evaluations = [
        _evaluate_card(state, card, amount_minor, category, channel, now)
        for card in sorted(state["credit_cards"], key=lambda c: c["card_id"])
    ]
    alternatives = [
        {
            "card_id": e["card"]["card_id"],
            "estimated_cashback_minor": e["cashback"],
            "eligible": e["eligible"],
            "reasons": e["reasons"] or ["無說明"],
        }
        for e in evaluations
    ]
    eligible = sorted((e for e in evaluations if e["eligible"]), key=lambda e: (-e["cashback"], e["card"]["card_id"]))
    constraints = build_constraints(state, goal_minimum_living(state), 0)
    params = {
        "amount_minor": amount_minor,
        "virtual_account_id": virtual_account_id,
        "category": category,
        "channel": channel,
        "merchant": merchant,
    }
    base_assumption = "回饋為估計，不立即增加現金；不模擬入帳"

    if not eligible:
        expected = {
            "horizon_days": 1, "interest_before_minor": 0, "interest_after_minor": 0,
            "transfer_cost_minor": 0, "net_benefit_minor": 0, "cashback_minor": 0,
            "assumptions": [base_assumption],
        }
        reasoning = ["沒有符合期限、資格、類別、通路與額度的信用卡，未建立方案"]
        reasoning += [f"{e['card']['name']}：{'；'.join(e['reasons'])}" for e in evaluations]
        return candidate_result(
            cid=candidate_id("payment", params, state, [], expected),
            plan_type="payment_recommendation", state=state, actions=[], expected_benefits=expected,
            constraints=constraints, reasoning=reasoning, alternatives=alternatives,
        )

    chosen = eligible[0]
    card, benefit, cashback = chosen["card"], chosen["benefit"], chosen["cashback"]
    action = {
        "action_id": "action-payment-001",
        "type": "card_purchase",
        "amount_minor": amount_minor,
        "source_account_id": source,
        "virtual_account_id": virtual_account_id,
        "card_id": card["card_id"],
        "estimated_cashback_minor": cashback,
        "benefit_id": benefit["benefit_id"],
        "category": category,
        "channel": channel,
        "merchant": merchant,
    }
    apply_actions(state, [action], _CHECK_PLAN_ID, now)  # same rules as execution

    assumptions = [base_assumption]
    comparison = [f"{card['name']} 實得回饋 {format_ntd(cashback)}"]
    for other in evaluations:
        if other is chosen:
            continue
        name = other["card"]["name"]
        other_benefit = other["benefit"]
        if other["eligible"] and other.get("capped"):
            comparison.append(f"{name} 剩餘上限僅 {format_ntd(other['remaining_cap'])}")
            if other_benefit["cashback_rate_bps"] > benefit["cashback_rate_bps"]:
                assumptions.append(
                    f"{name} 名目 {format_rate(other_benefit['cashback_rate_bps'])}，但剩餘回饋額度僅 {format_ntd(other['remaining_cap'])}"
                )
        elif other["eligible"]:
            comparison.append(f"{name} 實得 {format_ntd(other['cashback'])}")
        else:
            comparison.append(f"{name} 不適用（{'；'.join(other['reasons'])}）")
    reasoning = ["；".join(comparison), "依實得回饋排序，不以名目回饋率排序"]
    if cashback == 0:
        reasoning.append("此卡可用但本次回饋為 NT$0")
    reasoning.append(f"保留 {format_ntd(amount_minor)} 於 {source} 的「{va['name']}」支付未來帳單")

    expected = {
        "horizon_days": 1,
        "interest_before_minor": 0,
        "interest_after_minor": 0,
        "transfer_cost_minor": 0,
        "net_benefit_minor": cashback,
        "cashback_minor": cashback,
        "assumptions": assumptions,
    }
    return candidate_result(
        cid=candidate_id("payment", params, state, [action], expected),
        plan_type="payment_recommendation", state=state, actions=[action], expected_benefits=expected,
        constraints=constraints, reasoning=reasoning, alternatives=alternatives,
    )
