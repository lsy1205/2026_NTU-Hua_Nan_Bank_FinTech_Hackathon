"""optimize_deposits: transparent greedy deposit heuristic (not a global optimum). Pure.

Rule (FINANCIAL_OPTIMIZATION §14):
* Rate tiers per account come from its single applicable deposit_rate benefit.
* Repeatedly move money from the lowest marginal-rate source tier to the highest-rate
  destination tier with room left, only when strictly better; ties by account_id.
* Each source keeps its minimum balance and every reserve; purposes are taken in the order
  savings -> discretionary -> living, so purpose totals never change except by fees.
* At most one merged transfer per (source, destination); free quota is used first, in order;
  paid fees need an explicit budget (max_transfer_cost_minor) and fee purpose.
* Interest before/after are rounded separately; net = after - before - fees; net <= 0 means
  no recommendation (empty actions, C returns plan=null).
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .accounting import apply_actions
from .benefits import RateTier, deposit_rate_tiers, estimate_interest
from .candidates import build_constraints, candidate_id, candidate_result
from .errors import ACCOUNTING_INVARIANT_FAILED, DomainError, INVALID_ARGUMENT, fail
from .money import format_ntd, format_rate, parse_time, require_id, require_int
from .validation import validate_state

PURPOSE_ORDER = {"savings": 0, "discretionary": 1, "living": 2}
_MAX_STEPS = 200
_CHECK_PLAN_ID = "candidate-check"


@dataclass
class _Pair:
    source: str
    destination: str
    fee: int
    free: bool
    fee_va: str | None
    source_rate: int
    destination_rate: int
    destination_headroom: int | None
    amount: int = 0
    moves: dict[str, int] = field(default_factory=dict)


class _Greedy:
    def __init__(self, state: dict, tiers: dict[str, RateTier], max_fee: int, fee_va: str | None,
                 living_slack: int) -> None:
        self.accounts = {a["account_id"]: a for a in state["accounts"]}
        self.vas = {v["virtual_account_id"]: v for v in state["virtual_accounts"]}
        self.tiers = tiers
        self.balances = {a: acct["balance_minor"] for a, acct in self.accounts.items()}
        self.quota = {a: acct["free_transfers_remaining"] for a, acct in self.accounts.items()}
        self.unreserved: dict[tuple[str, str], int] = {}
        self.reserved_total: dict[str, int] = {a: 0 for a in self.accounts}
        for row in state["allocations"]:
            key = (row["account_id"], row["virtual_account_id"])
            self.unreserved[key] = row["allocated_minor"] - row["reserved_minor"]
            self.reserved_total[row["account_id"]] += row["reserved_minor"]
        self.fee_budget = max_fee
        self.fee_va = fee_va
        self.living_slack = living_slack
        self.living_fees = 0
        self.pairs: dict[tuple[str, str], _Pair] = {}
        self.blocked: set[tuple[str, str]] = set()
        self.used_as_source: set[str] = set()
        self.used_as_destination: set[str] = set()

    # marginal rates -------------------------------------------------------
    def source_rate(self, a: str) -> int:
        pref, cap, std = self.tiers[a]
        return std if self.balances[a] > cap else pref

    def source_tier_amount(self, a: str) -> int:
        _, cap, _ = self.tiers[a]
        return self.balances[a] - cap if self.balances[a] > cap else self.balances[a]

    def destination_rate(self, a: str) -> int:
        pref, cap, std = self.tiers[a]
        return pref if self.balances[a] < cap else std

    def destination_headroom(self, a: str) -> int | None:
        _, cap, _ = self.tiers[a]
        return cap - self.balances[a] if self.balances[a] < cap else None  # None = unbounded

    def movable(self, a: str) -> int:
        acct = self.accounts[a]
        return self.balances[a] - acct["minimum_balance_minor"] - self.reserved_total[a]

    # steps ------------------------------------------------------------------
    def _choose_fee_va(self, source: str, fee: int) -> str | None:
        if self.fee_va is not None:
            return self.fee_va if self.unreserved.get((source, self.fee_va), 0) >= fee else None
        for va_id in sorted(self.vas):
            if not self.vas[va_id]["protected"] and self.unreserved.get((source, va_id), 0) >= fee:
                return va_id
        return None

    def _open(self, s: str, d: str) -> _Pair | None:
        key = (s, d)
        headroom = self.destination_headroom(d)
        if self.quota[s] > 0:
            self.quota[s] -= 1
            pair = _Pair(s, d, 0, True, None, self.source_rate(s), self.destination_rate(d), headroom)
        else:
            fee = self.accounts[s]["transfer_fee_minor"]
            fee_va = None
            if fee > 0:
                fee_va = self._choose_fee_va(s, fee)
                is_living = fee_va is not None and self.vas[fee_va]["purpose"] == "living"
                if (fee > self.fee_budget or fee_va is None or self.movable(s) - fee <= 0
                        or (is_living and fee > self.living_slack)):
                    self.blocked.add(key)
                    return None
                self.fee_budget -= fee
                self.balances[s] -= fee
                self.unreserved[(s, fee_va)] -= fee
                if is_living:
                    self.living_slack -= fee
                    self.living_fees += fee
            pair = _Pair(s, d, fee, False, fee_va, self.source_rate(s), self.destination_rate(d), headroom)
        self.pairs[key] = pair
        self.used_as_source.add(s)
        self.used_as_destination.add(d)
        return pair

    def _move(self, pair: _Pair, chunk: int) -> None:
        s, d = pair.source, pair.destination
        remaining = chunk
        source_vas = sorted(
            (va for (acct, va) in self.unreserved if acct == s),
            key=lambda va: (PURPOSE_ORDER[self.vas[va]["purpose"]], va),
        )
        for va in source_vas:
            take = min(self.unreserved[(s, va)], remaining)
            if take <= 0:
                continue
            self.unreserved[(s, va)] -= take
            self.unreserved[(d, va)] = self.unreserved.get((d, va), 0) + take
            pair.moves[va] = pair.moves.get(va, 0) + take
            remaining -= take
            if remaining == 0:
                break
        if remaining:
            raise fail(ACCOUNTING_INVARIANT_FAILED, "可搬移資金與用途分配不一致")
        self.balances[s] -= chunk
        self.balances[d] += chunk
        pair.amount += chunk

    def step(self) -> bool:
        sources = sorted(
            (self.source_rate(a), a) for a in self.tiers
            if a not in self.used_as_destination and self.movable(a) > 0
        )
        destinations = sorted(
            (-self.destination_rate(a), a) for a in self.tiers if a not in self.used_as_source
        )
        for s_rate, s in sources:
            for neg_rate, d in destinations:
                if -neg_rate <= s_rate:
                    break
                key = (s, d)
                if d == s or key in self.blocked:
                    continue
                if self.accounts[s]["bank_id"] == self.accounts[d]["bank_id"]:
                    continue
                pair = self.pairs.get(key) or self._open(s, d)
                if pair is None:
                    continue
                headroom = self.destination_headroom(d)
                chunk = min(self.source_tier_amount(s), self.movable(s))
                if headroom is not None:
                    chunk = min(chunk, headroom)
                if chunk <= 0:
                    continue
                self._move(pair, chunk)
                return True
        return False


def _assumptions(horizon_days: int, living_fees: int, sources: list[dict]) -> list[str]:
    living = "生活用途合計不減少" if living_fees == 0 else f"生活用途合計因手續費減少 {format_ntd(living_fees)}"
    for acct in sources:
        if acct["minimum_balance_minor"] > 0:
            living += f"；{acct['account_id']} 保留 {format_ntd(acct['minimum_balance_minor'])}"
    return [
        "所有金額為 TWD minor units",
        f"{horizon_days} 天單利；固定虛構利率；不計稅與複利",
        living,
    ]


def optimize_deposits(
    state: dict,
    horizon_days: int,
    minimum_living_minor: int,
    now: str,
    *,
    max_transfer_cost_minor: int = 0,
    fee_virtual_account_id: str | None = None,
) -> dict:
    """CandidateResult (plan_type deposit_optimization). Does not mutate ``state``.

    Keyword-only extras (not exposed as tool arguments; defaults keep the tool contract):
    max_transfer_cost_minor — total fee the user explicitly authorized (default 0 = free only);
    fee_virtual_account_id — purpose that pays fees (default: first non-protected purpose).
    """
    validate_state(state)
    require_int(horizon_days, "horizon_days", minimum=1, maximum=365)
    require_int(minimum_living_minor, "minimum_living_minor")
    require_int(max_transfer_cost_minor, "max_transfer_cost_minor")
    now_dt = parse_time(now, "now")
    va_index = {v["virtual_account_id"]: v for v in state["virtual_accounts"]}
    if fee_virtual_account_id is not None:
        require_id(fee_virtual_account_id, "fee_virtual_account_id")
        if fee_virtual_account_id not in va_index:
            raise fail(INVALID_ARGUMENT, f"未知的 fee_virtual_account_id {fee_virtual_account_id}")

    tiers, notes = deposit_rate_tiers(state, now_dt, horizon_days)
    balances = {a["account_id"]: a["balance_minor"] for a in state["accounts"]}
    before = estimate_interest(balances, tiers, horizon_days)
    constraints = build_constraints(state, minimum_living_minor, max_transfer_cost_minor)
    params = {
        "horizon_days": horizon_days,
        "minimum_living_minor": minimum_living_minor,
        "max_transfer_cost_minor": max_transfer_cost_minor,
        "fee_virtual_account_id": fee_virtual_account_id,
    }

    def no_plan(reason: str) -> dict:
        expected = {
            "horizon_days": horizon_days,
            "interest_before_minor": before,
            "interest_after_minor": before,
            "transfer_cost_minor": 0,
            "net_benefit_minor": 0,
            "cashback_minor": 0,
            "assumptions": _assumptions(horizon_days, 0, []),
        }
        return candidate_result(
            cid=candidate_id("deposit", params, state, [], expected),
            plan_type="deposit_optimization", state=state, actions=[], expected_benefits=expected,
            constraints=constraints, reasoning=[reason, *notes], alternatives=[],
        )

    living_ids = {v for v, va in va_index.items() if va["purpose"] == "living"}
    living_available = sum(
        row["allocated_minor"] - row["reserved_minor"]
        for row in state["allocations"] if row["virtual_account_id"] in living_ids
    )
    if minimum_living_minor > living_available:
        return no_plan(
            f"生活用途可用資金 {format_ntd(living_available)} 低於要求的 {format_ntd(minimum_living_minor)}，無可行方案"
        )

    greedy = _Greedy(state, tiers, max_transfer_cost_minor, fee_virtual_account_id,
                     living_available - minimum_living_minor)
    for _ in range(_MAX_STEPS):
        if not greedy.step():
            break
    if not greedy.pairs:
        return no_plan("在保留最低留存、保留款與費用限制下，沒有更高利率的可搬移空間")

    accounts = {a["account_id"]: a for a in state["accounts"]}
    actions = []
    for index, pair in enumerate(greedy.pairs.values(), start=1):
        actions.append({
            "action_id": f"action-{index:03d}",
            "type": "bank_transfer",
            "amount_minor": pair.amount,
            "source_account_id": pair.source,
            "destination_account_id": pair.destination,
            "fee_minor": pair.fee,
            "fee_virtual_account_id": pair.fee_va,
            "uses_free_transfer": pair.free,
            "purpose_moves": [
                {"virtual_account_id": va, "amount_minor": amount}
                for va, amount in sorted(pair.moves.items()) if amount > 0
            ],
        })

    # Same rules as execution: the proposal must apply cleanly to the current state.
    try:
        simulated = apply_actions(state, actions, _CHECK_PLAN_ID, now)["new_state"]
    except DomainError as exc:
        raise fail(ACCOUNTING_INVARIANT_FAILED, f"候選方案無法通過帳務驗證：{exc.code}: {exc.message}") from exc
    after_balances = {a["account_id"]: a["balance_minor"] for a in simulated["accounts"]}
    after = estimate_interest(after_balances, tiers, horizon_days)
    fees = sum(p.fee for p in greedy.pairs.values())
    net = after - before - fees
    if net <= 0:
        return no_plan(f"最佳搬移扣除手續費後淨效益 {format_ntd(net)}，不建議執行")

    reasoning = []
    for pair in greedy.pairs.values():
        src, dst = accounts[pair.source], accounts[pair.destination]
        room = (f"優惠額度尚餘 {format_ntd(pair.destination_headroom)}，"
                if pair.destination_headroom is not None else "")
        reasoning.append(
            f"{dst['name']} {room}年利率 {format_rate(pair.destination_rate)} 高於 {src['name']} 的 {format_rate(pair.source_rate)}"
        )
        if pair.free:
            reasoning.append(f"使用 {src['name']} 一次免費轉帳；保留各虛擬用途總額")
        elif pair.fee:
            reasoning.append(
                f"{src['name']} 轉出手續費 {format_ntd(pair.fee)} 由「{va_index[pair.fee_va]['name']}」支付"
                f"（授權上限 {format_ntd(max_transfer_cost_minor)}）"
            )
    reasoning.append(f"{horizon_days} 天預估利息 {format_ntd(before)} → {format_ntd(after)}，淨增 {format_ntd(net)}")
    reasoning.extend(notes)

    expected = {
        "horizon_days": horizon_days,
        "interest_before_minor": before,
        "interest_after_minor": after,
        "transfer_cost_minor": fees,
        "net_benefit_minor": net,
        "cashback_minor": 0,
        "assumptions": _assumptions(
            horizon_days, greedy.living_fees, [accounts[s] for s in sorted(greedy.used_as_source)]
        ),
    }
    return candidate_result(
        cid=candidate_id("deposit", params, state, actions, expected),
        plan_type="deposit_optimization", state=state, actions=actions, expected_benefits=expected,
        constraints=constraints, reasoning=reasoning, alternatives=[],
    )
