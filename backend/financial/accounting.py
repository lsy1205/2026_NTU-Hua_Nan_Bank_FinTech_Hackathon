"""apply_actions: deterministic simulated execution on a deep copy. Pure; no persistence.

All actions are applied in order to a copy, conservation and validate_state are checked at
the end, and any failure raises without touching the input. state_version is NOT changed:
C's repository increments it exactly once at commit.
"""

from __future__ import annotations

import copy
import hashlib
from collections import defaultdict

from .benefits import benefit_ineligibility_reasons, cashback_for
from .errors import (
    ACCOUNTING_INVARIANT_FAILED,
    BUDGET_EXCEEDED,
    DUPLICATE_ACTION,
    HISTORY_LIMIT,
    INELIGIBLE_BENEFIT,
    INSUFFICIENT_FUNDS,
    INVALID_ARGUMENT,
    REPLAN_REQUIRED,
    RESERVED_FUNDS,
    DomainError,
    fail,
)
from .money import MAX_SAFE_INT, format_time, parse_time, require_id, require_int, require_text
from .validation import CHANNELS, open_card_reserves, validate_state

# Upper bound on stored history (DynamoDB item size). The spec names HISTORY_LIMIT but no
# number; 200 is a proposal pending C's confirmation. GET /transactions returns the last 50.
MAX_TRANSACTIONS = 200
MAX_ACTIONS = 10  # FinancialPlan.actions maxItems

_BASE_ACTION_KEYS = {"action_id", "type", "amount_minor"}
# Mirrors the PlanAction oneOf in finflow.schema.json (a test asserts they match).
ACTION_REQUIRED_KEYS = {
    "bank_transfer": {
        "source_account_id", "destination_account_id", "fee_minor", "fee_virtual_account_id",
        "uses_free_transfer", "purpose_moves",
    },
    "card_purchase": {
        "source_account_id", "virtual_account_id", "card_id", "estimated_cashback_minor",
        "benefit_id", "category", "channel", "merchant",
    },
    "card_payment": {"source_account_id", "virtual_account_id", "card_id"},
    "virtual_reallocation": {"source_account_id", "virtual_account_id", "destination_virtual_account_id"},
}


def transaction_id_for(plan_id: str, action_id: str, suffix: str = "") -> str:
    """Deterministic, unique per (plan, action): re-applying the same plan is rejected."""
    candidate = f"tx-{plan_id}-{action_id}{suffix}"
    if len(candidate) <= 96:
        return candidate
    digest = hashlib.sha256(f"{plan_id}\x1f{action_id}\x1f{suffix}".encode("utf-8")).hexdigest()[:40]
    return f"tx-{digest}"


class _Book:
    """Indexes into the working copy; all mutation happens on the copy only."""

    def __init__(self, work: dict) -> None:
        self.work = work
        self.accounts = {a["account_id"]: a for a in work["accounts"]}
        self.vas = {v["virtual_account_id"]: v for v in work["virtual_accounts"]}
        self.cards = {c["card_id"]: c for c in work["credit_cards"]}
        self.benefits = {b["benefit_id"]: b for b in work["benefits"]}
        self.allocations = {(r["account_id"], r["virtual_account_id"]): r for r in work["allocations"]}
        self.pending: list[dict] = []

    def account(self, account_id: str, field: str) -> dict:
        require_id(account_id, field)
        if account_id not in self.accounts:
            raise fail(INVALID_ARGUMENT, f"{field} 未知的帳戶 {account_id}")
        return self.accounts[account_id]

    def va(self, va_id: str, field: str) -> dict:
        require_id(va_id, field)
        if va_id not in self.vas:
            raise fail(INVALID_ARGUMENT, f"{field} 未知的虛擬用途 {va_id}")
        return self.vas[va_id]

    def card(self, card_id: str) -> dict:
        require_id(card_id, "card_id")
        if card_id not in self.cards:
            raise fail(INVALID_ARGUMENT, f"未知的信用卡 {card_id}")
        return self.cards[card_id]

    def allocation(self, account_id: str, va_id: str, *, create: bool = False) -> dict | None:
        key = (account_id, va_id)
        row = self.allocations.get(key)
        if row is None and create:
            row = {"account_id": account_id, "virtual_account_id": va_id, "allocated_minor": 0, "reserved_minor": 0}
            self.allocations[key] = row
            self.work["allocations"].append(row)
        return row

    def account_reserved(self, account_id: str) -> int:
        return sum(r["reserved_minor"] for (acct, _), r in self.allocations.items() if acct == account_id)

    def take_unreserved(self, account_id: str, va_id: str, amount: int, what: str) -> dict:
        row = self.allocation(account_id, va_id)
        allocated = row["allocated_minor"] if row else 0
        unreserved = allocated - (row["reserved_minor"] if row else 0)
        if allocated < amount:
            raise fail(INSUFFICIENT_FUNDS, f"{what}: ({account_id}, {va_id}) 只有 {allocated} minor")
        if unreserved < amount:
            raise fail(RESERVED_FUNDS, f"{what}: ({account_id}, {va_id}) 的資金已保留給卡費，不可動用")
        row["allocated_minor"] -= amount
        return row

    def set_balance(self, account: dict, balance: int) -> None:
        if balance < 0 or balance > MAX_SAFE_INT:
            raise fail(INSUFFICIENT_FUNDS, f"帳戶 {account['account_id']} 餘額不足")
        account["balance_minor"] = balance
        account["available_balance_minor"] = balance

    def tx(self, plan_id: str, action: dict, now_text: str, *, kind: str, amount: int, expense: int,
           source: str | None, destination: str | None, va: str | None, card: str | None,
           cashback: int = 0, suffix: str = "") -> dict:
        record = {
            "transaction_id": transaction_id_for(plan_id, action["action_id"], suffix),
            "plan_id": plan_id,
            "action_id": action["action_id"],
            "kind": kind,
            "amount_minor": amount,
            "expense_minor": expense,
            "currency": "TWD",
            "source_account_id": source,
            "destination_account_id": destination,
            "virtual_account_id": va,
            "card_id": card,
            "estimated_cashback_minor": cashback,
            "created_at": now_text,
            "is_mock": True,
        }
        self.pending.append(record)
        return record


# --------------------------------------------------------------------------- action checks

def _check_action_shape(action: object) -> dict:
    if not isinstance(action, dict):
        raise fail(INVALID_ARGUMENT, "action 必須是 object")
    action_type = action.get("type")
    if action_type not in ACTION_REQUIRED_KEYS:
        raise fail(INVALID_ARGUMENT, f"未知的 action type {action_type!r}")
    expected = _BASE_ACTION_KEYS | ACTION_REQUIRED_KEYS[action_type]
    missing = sorted(expected - set(action))
    extra = sorted(set(action) - expected)
    if missing:
        raise fail(INVALID_ARGUMENT, f"{action_type} 缺少欄位 {missing}")
    if extra:
        raise fail(INVALID_ARGUMENT, f"{action_type} 不允許的欄位 {extra}")
    require_id(action["action_id"], "action_id")
    require_int(action["amount_minor"], "amount_minor", minimum=1)
    return action


def _bank_transfer(book: _Book, action: dict, plan_id: str, now_text: str) -> None:
    amount = action["amount_minor"]
    source = book.account(action["source_account_id"], "source_account_id")
    destination = book.account(action["destination_account_id"], "destination_account_id")
    if source is destination:
        raise fail(INVALID_ARGUMENT, "來源與目的帳戶相同")
    if source["bank_id"] == destination["bank_id"]:
        raise fail(INVALID_ARGUMENT, "同銀行轉帳不在 P0 範圍")

    moves = action["purpose_moves"]
    if not isinstance(moves, list) or not moves:
        raise fail(INVALID_ARGUMENT, "purpose_moves 必須是非空 array")
    seen: set[str] = set()
    total = 0
    for move in moves:
        if not isinstance(move, dict) or set(move) != {"virtual_account_id", "amount_minor"}:
            raise fail(INVALID_ARGUMENT, "purpose_move 欄位必須是 virtual_account_id 與 amount_minor")
        book.va(move["virtual_account_id"], "purpose_moves.virtual_account_id")
        require_int(move["amount_minor"], "purpose_moves.amount_minor", minimum=1)
        if move["virtual_account_id"] in seen:
            raise fail(INVALID_ARGUMENT, "purpose_moves 有重複用途")
        seen.add(move["virtual_account_id"])
        total += move["amount_minor"]
    if total != amount:
        raise fail(INVALID_ARGUMENT, f"purpose_moves 合計 {total} != amount_minor {amount}")

    fee = require_int(action["fee_minor"], "fee_minor")
    fee_va_id = action["fee_virtual_account_id"]
    free = action["uses_free_transfer"]
    if not isinstance(free, bool):
        raise fail(INVALID_ARGUMENT, "uses_free_transfer 必須是 boolean")
    if free:
        if fee != 0 or fee_va_id is not None:
            raise fail(INVALID_ARGUMENT, "免費轉帳的 fee_minor 必須為 0 且無 fee 用途")
        if source["free_transfers_remaining"] < 1:
            raise fail(REPLAN_REQUIRED, f"{source['account_id']} 已無免費轉帳次數，費用已改變")
        source["free_transfers_remaining"] -= 1
    else:
        if source["free_transfers_remaining"] > 0:
            raise fail(REPLAN_REQUIRED, f"{source['account_id']} 仍有免費轉帳次數，方案費用與現況不符")
        if fee != source["transfer_fee_minor"]:
            raise fail(REPLAN_REQUIRED, f"手續費 {fee} 與目前費率 {source['transfer_fee_minor']} 不符")
        if fee > 0:
            if fee_va_id is None:
                raise fail(INVALID_ARGUMENT, "有手續費時必須指定 fee_virtual_account_id")
            book.va(fee_va_id, "fee_virtual_account_id")
        elif fee_va_id is not None:
            raise fail(INVALID_ARGUMENT, "無手續費時 fee_virtual_account_id 必須為 null")

    if source["balance_minor"] - amount - fee < source["minimum_balance_minor"]:
        raise fail(INSUFFICIENT_FUNDS, f"{source['account_id']} 轉出後會低於最低留存 {source['minimum_balance_minor']}")

    for move in moves:
        va_id = move["virtual_account_id"]
        book.take_unreserved(source["account_id"], va_id, move["amount_minor"], "轉出")
        book.allocation(destination["account_id"], va_id, create=True)["allocated_minor"] += move["amount_minor"]
    if fee > 0:
        book.take_unreserved(source["account_id"], fee_va_id, fee, "手續費")
        book.vas[fee_va_id]["spent_minor"] += fee

    book.set_balance(source, source["balance_minor"] - amount - fee)
    book.set_balance(destination, destination["balance_minor"] + amount)
    book.tx(plan_id, action, now_text, kind="bank_transfer", amount=amount, expense=0,
            source=source["account_id"], destination=destination["account_id"], va=None, card=None)
    if fee > 0:
        book.tx(plan_id, action, now_text, kind="transfer_fee", amount=fee, expense=fee,
                source=source["account_id"], destination=None, va=fee_va_id, card=None, suffix="-fee")


def _card_purchase(book: _Book, action: dict, plan_id: str, now_text: str) -> None:
    amount = action["amount_minor"]
    source = book.account(action["source_account_id"], "source_account_id")
    va = book.va(action["virtual_account_id"], "virtual_account_id")
    card = book.card(action["card_id"])
    category = require_text(action["category"], "category")
    if action["channel"] not in CHANNELS:
        raise fail(INVALID_ARGUMENT, f"channel 必須是 {CHANNELS}")
    require_text(action["merchant"], "merchant")
    estimate = require_int(action["estimated_cashback_minor"], "estimated_cashback_minor")

    if amount > max(0, va["budget_minor"] - va["spent_minor"]):
        raise fail(BUDGET_EXCEEDED, f"超過「{va['name']}」剩餘預算")
    row = book.allocation(source["account_id"], va["virtual_account_id"])
    allocated = row["allocated_minor"] if row else 0
    unreserved = allocated - (row["reserved_minor"] if row else 0)
    if unreserved < amount:
        code = RESERVED_FUNDS if allocated >= amount else INSUFFICIENT_FUNDS
        raise fail(code, f"({source['account_id']}, {va['virtual_account_id']}) 未保留資金不足")
    if source["balance_minor"] - book.account_reserved(source["account_id"]) - amount < source["minimum_balance_minor"]:
        raise fail(INSUFFICIENT_FUNDS, f"{source['account_id']} 保留卡費後會低於最低留存")
    if card["credit_limit_minor"] - card["outstanding_minor"] < amount:
        raise fail(INSUFFICIENT_FUNDS, f"{card['card_id']} 可用信用額度不足")

    require_id(action["benefit_id"], "benefit_id")
    benefit = book.benefits.get(action["benefit_id"])
    if benefit is None or benefit["kind"] != "cashback" or benefit["card_id"] != card["card_id"]:
        raise fail(INELIGIBLE_BENEFIT, f"{action['benefit_id']} 不是 {card['card_id']} 的回饋優惠")
    reasons = benefit_ineligibility_reasons(benefit, {"category": category, "channel": action["channel"]}, now_text)
    if reasons:
        raise fail(INELIGIBLE_BENEFIT, "；".join(reasons))
    expected = cashback_for(amount, benefit, card["cashback_used_minor"])
    if expected != estimate:
        raise fail(REPLAN_REQUIRED, f"回饋估計已改變（方案 {estimate}，現在 {expected}）")

    row["reserved_minor"] += amount
    va["spent_minor"] += amount
    card["outstanding_minor"] += amount
    card["cashback_used_minor"] += expected
    book.tx(plan_id, action, now_text, kind="card_purchase", amount=amount, expense=amount,
            source=source["account_id"], destination=None, va=va["virtual_account_id"],
            card=card["card_id"], cashback=expected)


def _card_payment(book: _Book, action: dict, plan_id: str, now_text: str) -> None:
    amount = action["amount_minor"]
    source = book.account(action["source_account_id"], "source_account_id")
    va = book.va(action["virtual_account_id"], "virtual_account_id")
    card = book.card(action["card_id"])
    key = (card["card_id"], source["account_id"], va["virtual_account_id"])
    open_amount = open_card_reserves(book.work["transactions"] + book.pending).get(key, 0)
    if amount > open_amount:
        raise fail(
            INVALID_ARGUMENT,
            f"繳款 {amount} 超過 {card['card_id']} 在 ({source['account_id']}, {va['virtual_account_id']}) 的未付保留款 {open_amount}",
        )
    row = book.allocation(source["account_id"], va["virtual_account_id"])
    row["allocated_minor"] -= amount
    row["reserved_minor"] -= amount
    card["outstanding_minor"] -= amount
    book.set_balance(source, source["balance_minor"] - amount)
    # Paying the bill is not new spending: expense 0, spent unchanged.
    book.tx(plan_id, action, now_text, kind="card_payment", amount=amount, expense=0,
            source=source["account_id"], destination=None, va=va["virtual_account_id"], card=card["card_id"])


def _virtual_reallocation(book: _Book, action: dict, plan_id: str, now_text: str) -> None:
    raise fail(INVALID_ARGUMENT, "virtual_reallocation 為 P1，尚未支援")


_HANDLERS = {
    "bank_transfer": _bank_transfer,
    "card_purchase": _card_purchase,
    "card_payment": _card_payment,
    "virtual_reallocation": _virtual_reallocation,
}


# --------------------------------------------------------------------------- conservation

def _check_conservation(before: dict, after: dict, new_txs: list[dict]) -> None:
    fees = defaultdict(int)
    purchases = defaultdict(int)
    payments = defaultdict(int)
    for tx in new_txs:
        if tx["kind"] == "transfer_fee":
            fees[tx["virtual_account_id"]] += tx["amount_minor"]
        elif tx["kind"] == "card_purchase":
            purchases[tx["virtual_account_id"]] += tx["amount_minor"]
        elif tx["kind"] == "card_payment":
            payments[tx["virtual_account_id"]] += tx["amount_minor"]

    def cash(s): return sum(a["balance_minor"] for a in s["accounts"])
    def reserved(s): return sum(a["reserved_minor"] for a in s["allocations"])
    def outstanding(s): return sum(c["outstanding_minor"] for c in s["credit_cards"])

    def by_va(s, field):
        totals = defaultdict(int)
        for row in s["allocations"]:
            totals[row["virtual_account_id"]] += row[field]
        return totals

    checks = [
        ("cash", cash(before) - sum(fees.values()) - sum(payments.values()), cash(after)),
        ("reserve", reserved(before) + sum(purchases.values()) - sum(payments.values()), reserved(after)),
        ("liability", outstanding(before) + sum(purchases.values()) - sum(payments.values()), outstanding(after)),
    ]
    alloc_before, alloc_after = by_va(before, "allocated_minor"), by_va(after, "allocated_minor")
    spent_before = {v["virtual_account_id"]: v["spent_minor"] for v in before["virtual_accounts"]}
    for va in after["virtual_accounts"]:
        va_id = va["virtual_account_id"]
        checks.append((f"purpose {va_id}", alloc_before[va_id] - fees[va_id] - payments[va_id], alloc_after[va_id]))
        checks.append((f"spent {va_id}", spent_before[va_id] + fees[va_id] + purchases[va_id], va["spent_minor"]))
    for name, expected, actual in checks:
        if expected != actual:
            raise fail(ACCOUNTING_INVARIANT_FAILED, f"{name} 不守恆：預期 {expected}，實際 {actual}")


# --------------------------------------------------------------------------- public

def apply_actions(state: dict, actions: list[dict], plan_id: str, now: str) -> dict:
    """ApplyResult {new_state, transactions}. new_state keeps state_version (C adds +1 on commit)."""
    validate_state(state)
    require_id(plan_id, "plan_id")
    now_text = format_time(parse_time(now, "now"))
    if not isinstance(actions, list) or not 1 <= len(actions) <= MAX_ACTIONS:
        raise fail(INVALID_ARGUMENT, f"actions 必須是 1 到 {MAX_ACTIONS} 筆")

    work = copy.deepcopy(state)
    book = _Book(work)
    seen: set[str] = set()
    for action in actions:
        action = _check_action_shape(action)
        if action["action_id"] in seen:
            raise fail(DUPLICATE_ACTION, f"重複的 action_id {action['action_id']}")
        seen.add(action["action_id"])
        _HANDLERS[action["type"]](book, copy.deepcopy(action), plan_id, now_text)

    existing = {tx["transaction_id"] for tx in work["transactions"]}
    for tx in book.pending:
        if tx["transaction_id"] in existing:
            raise fail(DUPLICATE_ACTION, f"{plan_id}/{tx['action_id']} 已執行過")
        existing.add(tx["transaction_id"])
    if len(work["transactions"]) + len(book.pending) > MAX_TRANSACTIONS:
        raise fail(HISTORY_LIMIT, f"交易紀錄超過上限 {MAX_TRANSACTIONS} 筆")

    work["transactions"].extend(copy.deepcopy(book.pending))
    work["allocations"] = sorted(
        (r for r in work["allocations"] if r["allocated_minor"] or r["reserved_minor"]),
        key=lambda r: (r["account_id"], r["virtual_account_id"]),
    )
    work["as_of"] = now_text

    _check_conservation(state, work, book.pending)
    try:
        validate_state(work)
    except DomainError as exc:
        raise fail(ACCOUNTING_INVARIANT_FAILED, f"執行後狀態不合法：{exc.code}: {exc.message}") from exc
    return {"new_state": work, "transactions": copy.deepcopy(book.pending)}
