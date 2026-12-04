"""plan_transfer: validate one user-directed inter-bank transfer of one purpose. Pure."""

from __future__ import annotations

from .accounting import apply_actions
from .benefits import deposit_rate_tiers, estimate_interest
from .budgets import find_virtual_account
from .candidates import build_constraints, candidate_id, candidate_result, goal_minimum_living
from .errors import INSUFFICIENT_FUNDS, INVALID_ARGUMENT, RESERVED_FUNDS, fail
from .money import format_ntd, parse_time, require_id, require_int
from .validation import validate_state

_CHECK_PLAN_ID = "candidate-check"
_ESTIMATE_DAYS = 365


def _find_account(state: dict, account_id: str, field: str) -> dict:
    require_id(account_id, field)
    for account in state["accounts"]:
        if account["account_id"] == account_id:
            return account
    raise fail(INVALID_ARGUMENT, f"{field} 未知的帳戶 {account_id}")


def plan_transfer(
    state: dict,
    source_account_id: str,
    destination_account_id: str,
    amount_minor: int,
    virtual_account_id: str,
    now: str,
    *,
    max_transfer_cost_minor: int = 0,
    fee_virtual_account_id: str | None = None,
) -> dict:
    """CandidateResult (plan_type transfer) moving one purpose's unreserved funds between banks.

    Fee: free quota first. A paid transfer needs an explicit fee authorization
    (keyword-only, Python-only extras agreed with C; P0 API/Agent keep the defaults):
    max_transfer_cost_minor — default 0, so a paid transfer returns empty actions (plan=null);
    fee_virtual_account_id — purpose paying the fee (default: the moved purpose).
    """
    validate_state(state)
    source = _find_account(state, source_account_id, "source_account_id")
    destination = _find_account(state, destination_account_id, "destination_account_id")
    if source is destination:
        raise fail(INVALID_ARGUMENT, "來源與目的帳戶相同")
    if source["bank_id"] == destination["bank_id"]:
        raise fail(INVALID_ARGUMENT, "同銀行轉帳不在 P0 範圍")
    require_int(amount_minor, "amount_minor", minimum=1)
    require_int(max_transfer_cost_minor, "max_transfer_cost_minor")
    va = find_virtual_account(state, virtual_account_id)
    now_dt = parse_time(now, "now")

    tiers, notes = deposit_rate_tiers(state, now_dt, _ESTIMATE_DAYS, on_short_validity="exclude")
    before = estimate_interest({a["account_id"]: a["balance_minor"] for a in state["accounts"]}, tiers, _ESTIMATE_DAYS)
    constraints = build_constraints(state, goal_minimum_living(state), max_transfer_cost_minor)
    params = {
        "source_account_id": source_account_id,
        "destination_account_id": destination_account_id,
        "amount_minor": amount_minor,
        "virtual_account_id": virtual_account_id,
        "max_transfer_cost_minor": max_transfer_cost_minor,
        "fee_virtual_account_id": fee_virtual_account_id,
    }

    rows = {(r["account_id"], r["virtual_account_id"]): r for r in state["allocations"]}
    row = rows.get((source_account_id, virtual_account_id))
    allocated = row["allocated_minor"] if row else 0
    unreserved = allocated - (row["reserved_minor"] if row else 0)
    if allocated < amount_minor:
        raise fail(INSUFFICIENT_FUNDS, f"「{va['name']}」在 {source_account_id} 只有 {format_ntd(allocated)}")
    if unreserved < amount_minor:
        raise fail(RESERVED_FUNDS, f"「{va['name']}」在 {source_account_id} 的部分資金已保留給卡費")

    if source["free_transfers_remaining"] > 0:
        fee, free, fee_va_id = 0, True, None
    else:
        fee, free = source["transfer_fee_minor"], False
        fee_va_id = None
        if fee > max_transfer_cost_minor:
            expected = {
                "horizon_days": _ESTIMATE_DAYS,
                "interest_before_minor": before,
                "interest_after_minor": before,
                "transfer_cost_minor": 0,
                "net_benefit_minor": 0,
                "cashback_minor": 0,
                "assumptions": ["所有金額為 TWD minor units", "未建立方案，狀態不變"],
            }
            reasoning = [
                f"{source['name']} 免費轉帳次數已用完，需手續費 {format_ntd(fee)}，"
                f"超過授權上限 {format_ntd(max_transfer_cost_minor)}；未建立方案",
                *notes,
            ]
            return candidate_result(
                cid=candidate_id("transfer", params, state, [], expected),
                plan_type="transfer", state=state, actions=[], expected_benefits=expected,
                constraints=constraints, reasoning=reasoning, alternatives=[],
            )
        if fee > 0:
            fee_va_id = fee_virtual_account_id or virtual_account_id
            fee_va = find_virtual_account(state, fee_va_id)
            fee_row = rows.get((source_account_id, fee_va_id))
            fee_room = (fee_row["allocated_minor"] - fee_row["reserved_minor"]) if fee_row else 0
            if fee_va_id == virtual_account_id:
                fee_room -= amount_minor
            if fee_room < fee:
                raise fail(INSUFFICIENT_FUNDS, f"「{fee_va['name']}」在 {source_account_id} 不足支付手續費 {format_ntd(fee)}")
            if fee_va["purpose"] == "living":
                living_ids = {v["virtual_account_id"] for v in state["virtual_accounts"] if v["purpose"] == "living"}
                living_free = sum(r["allocated_minor"] - r["reserved_minor"] for r in state["allocations"]
                                  if r["virtual_account_id"] in living_ids)
                if living_free - fee < goal_minimum_living(state):
                    raise fail(INSUFFICIENT_FUNDS, "手續費會使生活用途低於最低生活流動資金")
    if source["balance_minor"] - amount_minor - fee < source["minimum_balance_minor"]:
        raise fail(
            INSUFFICIENT_FUNDS,
            f"{source_account_id} 轉出後會低於最低留存 {format_ntd(source['minimum_balance_minor'])}",
        )

    action = {
        "action_id": "action-transfer-001",
        "type": "bank_transfer",
        "amount_minor": amount_minor,
        "source_account_id": source_account_id,
        "destination_account_id": destination_account_id,
        "fee_minor": fee,
        "fee_virtual_account_id": fee_va_id,
        "uses_free_transfer": free,
        "purpose_moves": [{"virtual_account_id": virtual_account_id, "amount_minor": amount_minor}],
    }
    simulated = apply_actions(state, [action], _CHECK_PLAN_ID, now)["new_state"]

    after = estimate_interest({a["account_id"]: a["balance_minor"] for a in simulated["accounts"]}, tiers, _ESTIMATE_DAYS)
    net = after - before - fee

    reasoning = [
        f"由 {source['name']} 轉 {format_ntd(amount_minor)} 至 {destination['name']}；「{va['name']}」用途總額不變",
        f"使用 {source['name']} 一次免費轉帳" if free else
        (f"手續費 {format_ntd(fee)} 由「{find_virtual_account(state, fee_va_id)['name']}」支付" if fee else "此轉帳無手續費"),
        f"{_ESTIMATE_DAYS} 天預估利息 {format_ntd(before)} → {format_ntd(after)}，扣費後淨變化 {format_ntd(net)}",
        *notes,
    ]
    expected = {
        "horizon_days": _ESTIMATE_DAYS,
        "interest_before_minor": before,
        "interest_after_minor": after,
        "transfer_cost_minor": fee,
        "net_benefit_minor": net,
        "cashback_minor": 0,
        "assumptions": [
            "所有金額為 TWD minor units",
            f"{_ESTIMATE_DAYS} 天單利；固定虛構利率；不計稅與複利",
            "使用者指定的轉帳；淨效益可能為負，需明確確認",
        ],
    }
    return candidate_result(
        cid=candidate_id("transfer", params, state, [action], expected),
        plan_type="transfer", state=state, actions=[action], expected_benefits=expected,
        constraints=constraints, reasoning=reasoning, alternatives=[],
    )
