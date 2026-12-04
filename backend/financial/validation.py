"""validate_state: structural + semantic checks of a FinancialState snapshot.

Field lists below mirror ``contracts/schemas/finflow.schema.json`` (the single
authority). They are not a second model: a unit test asserts they equal the
schema's ``required`` lists, so any contract change fails loudly here.
"""

from __future__ import annotations

from collections import defaultdict
from typing import Any, Iterable

from .errors import (
    ACCOUNTING_INVARIANT_FAILED,
    ALLOCATION_MISMATCH,
    DUPLICATE_ID,
    INVALID_BANK_DATA,
    RESERVE_EXCEEDS_ALLOCATION,
    UNSUPPORTED_CURRENCY,
    fail,
)
from .money import ID_PATTERN, MAX_SAFE_INT, is_int, parse_time

SCHEMA_VERSION = "1.0.0"
CURRENCY = "TWD"

STATE_KEYS = (
    "schema_version", "demo_epoch", "state_version", "as_of", "currency", "user", "banks",
    "accounts", "virtual_accounts", "allocations", "credit_cards", "transactions", "benefits",
    "goals",
)
USER_KEYS = ("user_id", "display_name", "is_mock", "currency")
BANK_KEYS = ("bank_id", "name", "provider", "source_url")
ACCOUNT_KEYS = (
    "account_id", "bank_id", "name", "currency", "balance_minor", "available_balance_minor",
    "minimum_balance_minor", "free_transfers_remaining", "transfer_fee_minor",
)
VIRTUAL_ACCOUNT_KEYS = (
    "virtual_account_id", "name", "purpose", "budget_minor", "spent_minor", "protected",
)
ALLOCATION_KEYS = ("account_id", "virtual_account_id", "allocated_minor", "reserved_minor")
CARD_KEYS = (
    "card_id", "bank_id", "name", "credit_limit_minor", "outstanding_minor", "cashback_used_minor",
)
TRANSACTION_KEYS = (
    "transaction_id", "plan_id", "action_id", "kind", "amount_minor", "expense_minor", "currency",
    "source_account_id", "destination_account_id", "virtual_account_id", "card_id",
    "estimated_cashback_minor", "created_at", "is_mock",
)
BENEFIT_KEYS = (
    "benefit_id", "kind", "bank_id", "account_id", "card_id", "preferred_rate_bps",
    "preferred_cap_minor", "standard_rate_bps", "cashback_rate_bps", "cashback_cap_minor",
    "categories", "channels", "eligible", "registration_required", "registered", "valid_from",
    "valid_until", "source_type", "source_url", "retrieved_at", "conditions",
)
GOAL_KEYS = (
    "goal_id", "virtual_account_id", "name", "target_minor", "due_at", "minimum_liquid_minor",
)

PURPOSES = ("living", "savings", "discretionary")
TRANSACTION_KINDS = (
    "bank_transfer", "card_purchase", "card_payment", "virtual_reallocation", "transfer_fee",
)
BENEFIT_KINDS = ("deposit_rate", "cashback", "free_transfer")
CHANNELS = ("online", "offline")

# Non-null references each transaction kind must carry.
_TX_REQUIRED_REFS = {
    "bank_transfer": ("source_account_id", "destination_account_id"),
    "card_purchase": ("source_account_id", "virtual_account_id", "card_id"),
    "card_payment": ("source_account_id", "virtual_account_id", "card_id"),
    "virtual_reallocation": ("source_account_id", "virtual_account_id"),
    "transfer_fee": ("source_account_id", "virtual_account_id"),
}


# --------------------------------------------------------------------------- field checks

def _bad(where: str, message: str, code: str = INVALID_BANK_DATA):
    return fail(code, f"{where}: {message}")


def _object(value: Any, keys: Iterable[str], where: str) -> dict:
    if not isinstance(value, dict):
        raise _bad(where, "必須是 object")
    expected = set(keys)
    missing = sorted(expected - set(value))
    extra = sorted(set(value) - expected)
    if missing:
        raise _bad(where, f"缺少欄位 {missing}")
    if extra:
        raise _bad(where, f"不允許的欄位 {extra}")
    return value


def _list(value: Any, where: str) -> list:
    if not isinstance(value, list):
        raise _bad(where, "必須是 array")
    return value


def _id(value: Any, where: str) -> str:
    if not isinstance(value, str) or not ID_PATTERN.match(value):
        raise _bad(where, "ID 格式不正確")
    return value


def _nullable_id(value: Any, where: str) -> str | None:
    return None if value is None else _id(value, where)


def _text(value: Any, where: str) -> str:
    if not isinstance(value, str) or not value:
        raise _bad(where, "必須是非空字串")
    return value


def _bool(value: Any, where: str) -> bool:
    if not isinstance(value, bool):
        raise _bad(where, "必須是 boolean")
    return value


def _int(value: Any, where: str) -> int:
    if not is_int(value):
        raise _bad(where, "必須是整數（金額不可為 float/bool）")
    if value < 0 or value > MAX_SAFE_INT:
        raise _bad(where, "必須是 0 到 JS safe integer 之間的整數")
    return value


def _time(value: Any, where: str):
    return parse_time(value, where, code=INVALID_BANK_DATA)


def _unique(items: list, key: str, where: str) -> dict:
    index: dict = {}
    for item in items:
        item_id = item[key]
        if item_id in index:
            raise fail(DUPLICATE_ID, f"{where}: 重複的 {key} {item_id}")
        index[item_id] = item
    return index


def _ref(value: str | None, index: dict, where: str) -> None:
    if value is not None and value not in index:
        raise fail(ACCOUNTING_INVARIANT_FAILED, f"{where}: 參照不存在的 {value}")


# --------------------------------------------------------------------------- reserve ledger

def open_card_reserves(transactions: Iterable[dict]) -> dict[tuple[str, str, str], int]:
    """Unpaid card_purchase - card_payment per (card_id, account_id, virtual_account_id).

    This is the traceable source of every reserve and of every card's outstanding balance.
    """
    ledger: dict[tuple[str, str, str], int] = defaultdict(int)
    for tx in transactions:
        if tx["kind"] == "card_purchase":
            ledger[(tx["card_id"], tx["source_account_id"], tx["virtual_account_id"])] += tx["amount_minor"]
        elif tx["kind"] == "card_payment":
            ledger[(tx["card_id"], tx["source_account_id"], tx["virtual_account_id"])] -= tx["amount_minor"]
    return dict(ledger)


# --------------------------------------------------------------------------- validate_state

def validate_state(state: dict) -> None:
    """Return None when the snapshot is valid; raise DomainError(code, message) otherwise.

    Never mutates ``state``.
    """
    _object(state, STATE_KEYS, "state")
    if state["schema_version"] != SCHEMA_VERSION:
        raise _bad("state.schema_version", f"必須是 {SCHEMA_VERSION}")
    _id(state["demo_epoch"], "state.demo_epoch")
    _int(state["state_version"], "state.state_version")
    _time(state["as_of"], "state.as_of")
    if state["currency"] != CURRENCY:
        raise fail(UNSUPPORTED_CURRENCY, "state.currency 必須是 TWD")

    user = _object(state["user"], USER_KEYS, "state.user")
    _id(user["user_id"], "user.user_id")
    _text(user["display_name"], "user.display_name")
    if user["is_mock"] is not True:
        raise _bad("user.is_mock", "必須是 true（僅 synthetic 資料）")
    if user["currency"] != CURRENCY:
        raise fail(UNSUPPORTED_CURRENCY, "user.currency 必須是 TWD")

    banks = _list(state["banks"], "state.banks")
    accounts = _list(state["accounts"], "state.accounts")
    virtual_accounts = _list(state["virtual_accounts"], "state.virtual_accounts")
    allocations = _list(state["allocations"], "state.allocations")
    cards = _list(state["credit_cards"], "state.credit_cards")
    transactions = _list(state["transactions"], "state.transactions")
    benefits = _list(state["benefits"], "state.benefits")
    goals = _list(state["goals"], "state.goals")

    for bank in banks:
        _object(bank, BANK_KEYS, "bank")
        _id(bank["bank_id"], "bank.bank_id")
        _text(bank["name"], "bank.name")
        if bank["provider"] != "mock":
            raise _bad("bank.provider", "P0 只接受 mock provider")
        if bank["source_url"] is not None:
            raise _bad("bank.source_url", "虛構資料的 source_url 必須是 null")
    bank_index = _unique(banks, "bank_id", "banks")

    for account in accounts:
        _object(account, ACCOUNT_KEYS, "account")
        where = f"account {account.get('account_id')}"
        _id(account["account_id"], where)
        _id(account["bank_id"], where)
        _text(account["name"], where)
        if account["currency"] != CURRENCY:
            raise fail(UNSUPPORTED_CURRENCY, f"{where}: currency 必須是 TWD")
        for field in ("balance_minor", "available_balance_minor", "minimum_balance_minor",
                      "free_transfers_remaining", "transfer_fee_minor"):
            _int(account[field], f"{where}.{field}")
        if account["available_balance_minor"] != account["balance_minor"]:
            raise _bad(where, "P0 沒有凍結款模型，available_balance_minor 必須等於 balance_minor")
    account_index = _unique(accounts, "account_id", "accounts")
    for account in accounts:
        _ref(account["bank_id"], bank_index, f"account {account['account_id']}.bank_id")

    for va in virtual_accounts:
        _object(va, VIRTUAL_ACCOUNT_KEYS, "virtual_account")
        where = f"virtual_account {va.get('virtual_account_id')}"
        _id(va["virtual_account_id"], where)
        _text(va["name"], where)
        if va["purpose"] not in PURPOSES:
            raise _bad(where, f"purpose 必須是 {PURPOSES}")
        _int(va["budget_minor"], f"{where}.budget_minor")
        _int(va["spent_minor"], f"{where}.spent_minor")
        _bool(va["protected"], f"{where}.protected")
    va_index = _unique(virtual_accounts, "virtual_account_id", "virtual_accounts")

    pair_index: dict[tuple[str, str], dict] = {}
    allocated_by_account: dict[str, int] = defaultdict(int)
    for row in allocations:
        _object(row, ALLOCATION_KEYS, "allocation")
        where = f"allocation ({row.get('account_id')}, {row.get('virtual_account_id')})"
        _id(row["account_id"], where)
        _id(row["virtual_account_id"], where)
        _int(row["allocated_minor"], f"{where}.allocated_minor")
        _int(row["reserved_minor"], f"{where}.reserved_minor")
        _ref(row["account_id"], account_index, where)
        _ref(row["virtual_account_id"], va_index, where)
        pair = (row["account_id"], row["virtual_account_id"])
        if pair in pair_index:
            raise fail(DUPLICATE_ID, f"{where}: 重複的 allocation key")
        pair_index[pair] = row
        if row["reserved_minor"] > row["allocated_minor"]:
            raise fail(RESERVE_EXCEEDS_ALLOCATION, f"{where}: reserved 超過 allocated")
        allocated_by_account[row["account_id"]] += row["allocated_minor"]
    for account in accounts:
        total = allocated_by_account.get(account["account_id"], 0)
        if total != account["balance_minor"]:
            raise fail(
                ALLOCATION_MISMATCH,
                f"account {account['account_id']}: allocation 合計 {total} != balance {account['balance_minor']}",
            )

    for card in cards:
        _object(card, CARD_KEYS, "credit_card")
        where = f"credit_card {card.get('card_id')}"
        _id(card["card_id"], where)
        _id(card["bank_id"], where)
        _text(card["name"], where)
        for field in ("credit_limit_minor", "outstanding_minor", "cashback_used_minor"):
            _int(card[field], f"{where}.{field}")
        if card["outstanding_minor"] > card["credit_limit_minor"]:
            raise fail(ACCOUNTING_INVARIANT_FAILED, f"{where}: outstanding 超過信用額度")
    card_index = _unique(cards, "card_id", "credit_cards")
    for card in cards:
        _ref(card["bank_id"], bank_index, f"credit_card {card['card_id']}.bank_id")

    expense_by_va: dict[str, int] = defaultdict(int)
    for tx in transactions:
        _object(tx, TRANSACTION_KEYS, "transaction")
        where = f"transaction {tx.get('transaction_id')}"
        _id(tx["transaction_id"], where)
        _id(tx["plan_id"], where)
        _id(tx["action_id"], where)
        if tx["kind"] not in TRANSACTION_KINDS:
            raise _bad(where, f"kind 必須是 {TRANSACTION_KINDS}")
        _int(tx["amount_minor"], f"{where}.amount_minor")
        _int(tx["expense_minor"], f"{where}.expense_minor")
        _int(tx["estimated_cashback_minor"], f"{where}.estimated_cashback_minor")
        if tx["currency"] != CURRENCY:
            raise fail(UNSUPPORTED_CURRENCY, f"{where}: currency 必須是 TWD")
        if tx["is_mock"] is not True:
            raise _bad(where, "is_mock 必須是 true")
        _time(tx["created_at"], f"{where}.created_at")
        for field in ("source_account_id", "destination_account_id"):
            _ref(_nullable_id(tx[field], where), account_index, f"{where}.{field}")
        _ref(_nullable_id(tx["virtual_account_id"], where), va_index, f"{where}.virtual_account_id")
        _ref(_nullable_id(tx["card_id"], where), card_index, f"{where}.card_id")
        for field in _TX_REQUIRED_REFS[tx["kind"]]:
            if tx[field] is None:
                raise _bad(where, f"{tx['kind']} 需要 {field}")
        if tx["virtual_account_id"] is not None:
            expense_by_va[tx["virtual_account_id"]] += tx["expense_minor"]
    _unique(transactions, "transaction_id", "transactions")

    # Reserves must be traceable to unpaid card purchases (DATA_SCHEMA semantic rules).
    ledger = open_card_reserves(transactions)
    reserve_by_pair: dict[tuple[str, str], int] = defaultdict(int)
    outstanding_by_card: dict[str, int] = defaultdict(int)
    for (card_id, account_id, va_id), amount in ledger.items():
        if amount < 0:
            raise fail(ACCOUNTING_INVARIANT_FAILED, f"card {card_id}: 繳款超過對應的未付購買")
        reserve_by_pair[(account_id, va_id)] += amount
        outstanding_by_card[card_id] += amount
    for pair in set(pair_index) | set(reserve_by_pair):
        recorded = pair_index[pair]["reserved_minor"] if pair in pair_index else 0
        if recorded != reserve_by_pair.get(pair, 0):
            raise fail(
                ACCOUNTING_INVARIANT_FAILED,
                f"allocation {pair}: reserved {recorded} 與未結清刷卡 {reserve_by_pair.get(pair, 0)} 不符",
            )
    for card in cards:
        if card["outstanding_minor"] != outstanding_by_card.get(card["card_id"], 0):
            raise fail(
                ACCOUNTING_INVARIANT_FAILED,
                f"card {card['card_id']}: outstanding 與未結清刷卡紀錄不符",
            )
    for va in virtual_accounts:
        if va["spent_minor"] < expense_by_va.get(va["virtual_account_id"], 0):
            raise fail(
                ACCOUNTING_INVARIANT_FAILED,
                f"virtual_account {va['virtual_account_id']}: spent 小於歷史 expense 合計",
            )

    for benefit in benefits:
        _object(benefit, BENEFIT_KEYS, "benefit")
        where = f"benefit {benefit.get('benefit_id')}"
        _id(benefit["benefit_id"], where)
        if benefit["kind"] not in BENEFIT_KINDS:
            raise _bad(where, f"kind 必須是 {BENEFIT_KINDS}")
        _id(benefit["bank_id"], where)
        _ref(benefit["bank_id"], bank_index, f"{where}.bank_id")
        account_id = _nullable_id(benefit["account_id"], where)
        card_id = _nullable_id(benefit["card_id"], where)
        _ref(account_id, account_index, f"{where}.account_id")
        _ref(card_id, card_index, f"{where}.card_id")
        for field in ("preferred_rate_bps", "preferred_cap_minor", "standard_rate_bps",
                      "cashback_rate_bps", "cashback_cap_minor"):
            _int(benefit[field], f"{where}.{field}")
        for field in ("categories", "conditions"):
            for item in _list(benefit[field], f"{where}.{field}"):
                _text(item, f"{where}.{field}")
        for channel in _list(benefit["channels"], f"{where}.channels"):
            if channel not in CHANNELS:
                raise _bad(where, f"channels 只允許 {CHANNELS}")
        for field in ("eligible", "registration_required", "registered"):
            _bool(benefit[field], f"{where}.{field}")
        if benefit["source_type"] != "mock":
            raise _bad(where, "source_type 必須是 mock")
        if benefit["source_url"] is not None:
            raise _bad(where, "虛構優惠的 source_url 必須是 null")
        if _time(benefit["valid_from"], where) > _time(benefit["valid_until"], where):
            raise _bad(where, "valid_from 晚於 valid_until")
        _time(benefit["retrieved_at"], where)
        if benefit["kind"] == "cashback":
            if card_id is None or account_id is not None:
                raise _bad(where, "cashback 需要 card_id 且 account_id 為 null")
            if card_index[card_id]["bank_id"] != benefit["bank_id"]:
                raise _bad(where, "cashback 的 bank_id 與卡片不一致")
        else:
            if account_id is None or card_id is not None:
                raise _bad(where, f"{benefit['kind']} 需要 account_id 且 card_id 為 null")
            if account_index[account_id]["bank_id"] != benefit["bank_id"]:
                raise _bad(where, f"{benefit['kind']} 的 bank_id 與帳戶不一致")
    _unique(benefits, "benefit_id", "benefits")

    for goal in goals:
        _object(goal, GOAL_KEYS, "goal")
        where = f"goal {goal.get('goal_id')}"
        _id(goal["goal_id"], where)
        _id(goal["virtual_account_id"], where)
        _ref(goal["virtual_account_id"], va_index, f"{where}.virtual_account_id")
        _text(goal["name"], where)
        _int(goal["target_minor"], f"{where}.target_minor")
        _int(goal["minimum_liquid_minor"], f"{where}.minimum_liquid_minor")
        if goal["due_at"] is not None:
            _time(goal["due_at"], f"{where}.due_at")
    _unique(goals, "goal_id", "goals")
