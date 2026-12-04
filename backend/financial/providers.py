"""Mock Open Finance providers: raw bank payloads -> normalized FinancialState parts. Pure.

Raw provider fields may differ from the shared schema (e.g. ``id``/``display_name``); after
normalization only shared-schema fields exist. A future real adapter only replaces the raw
source; nothing here talks to a bank, persists, or invents missing amounts.
"""

from __future__ import annotations

import copy
from typing import Iterable

from .errors import DUPLICATE_ID, INVALID_BANK_DATA, UNSUPPORTED_CURRENCY, fail
from .money import ID_PATTERN, MAX_SAFE_INT, is_int
from .validation import BENEFIT_KEYS, TRANSACTION_KEYS, validate_state

RAW_TOP_KEYS = {"provider", "currency", "bank", "accounts", "cards", "transactions", "benefits"}
RAW_BANK_KEYS = {"bank_id", "name"}
RAW_ACCOUNT_KEYS = {
    "id", "display_name", "currency", "balance_minor", "available_balance_minor",
    "minimum_balance_minor", "free_transfers_remaining", "transfer_fee_minor",
}
RAW_CARD_KEYS = {"id", "display_name", "credit_limit_minor", "outstanding_minor", "cashback_used_minor"}
RAW_BENEFIT_KEYS = set(BENEFIT_KEYS) - {"bank_id"}
PROFILE_KEYS = {
    "schema_version", "demo_epoch", "state_version", "as_of", "currency", "user",
    "virtual_accounts", "allocations", "goals",
}
_BENEFIT_KIND_ORDER = {"deposit_rate": 0, "cashback": 1, "free_transfer": 2}


def _raw_object(value: object, keys: set[str], where: str) -> dict:
    if not isinstance(value, dict):
        raise fail(INVALID_BANK_DATA, f"{where}: 必須是 object")
    missing = sorted(keys - set(value))
    extra = sorted(set(value) - keys)
    if missing:
        raise fail(INVALID_BANK_DATA, f"{where}: 缺少欄位 {missing}")
    if extra:
        raise fail(INVALID_BANK_DATA, f"{where}: 未知欄位 {extra}")
    return value


def _raw_list(value: object, where: str) -> list:
    if not isinstance(value, list):
        raise fail(INVALID_BANK_DATA, f"{where}: 必須是 array（無資料請給空 array）")
    return value


def _raw_amount(value: object, where: str) -> int:
    if not is_int(value):
        raise fail(INVALID_BANK_DATA, f"{where}: 金額必須是整數 minor units")
    if value < 0:
        raise fail(INVALID_BANK_DATA, f"{where}: 金額不可為負")
    if value > MAX_SAFE_INT:
        raise fail(INVALID_BANK_DATA, f"{where}: 金額超過 safe integer")
    return value


def _raw_id(value: object, where: str) -> str:
    if not isinstance(value, str) or not ID_PATTERN.match(value):
        raise fail(INVALID_BANK_DATA, f"{where}: ID 格式不正確")
    return value


def _check_unique(ids: Iterable[str], where: str) -> None:
    seen: set[str] = set()
    for item_id in ids:
        if item_id in seen:
            raise fail(DUPLICATE_ID, f"{where}: 重複的 ID {item_id}")
        seen.add(item_id)


def normalize_bank_data(raw: dict, bank_id: str) -> dict:
    """Normalize one provider payload.

    Returns {"banks": [Bank], "accounts": [...], "credit_cards": [...],
    "transactions": [...], "benefits": [...]} using FinancialState field names.
    Rejects unknown bank, duplicate IDs, missing/negative/float amounts, non-TWD currency and
    available != balance (no frozen-funds model in P0). ``raw`` is never mutated.
    """
    raw = _raw_object(raw, RAW_TOP_KEYS, f"raw[{bank_id}]")
    if raw["provider"] != "mock":
        raise fail(INVALID_BANK_DATA, f"raw[{bank_id}]: P0 只接受 mock provider")
    if raw["currency"] != "TWD":
        raise fail(UNSUPPORTED_CURRENCY, f"raw[{bank_id}]: 只支援 TWD")
    bank = _raw_object(raw["bank"], RAW_BANK_KEYS, f"raw[{bank_id}].bank")
    if bank["bank_id"] != bank_id:
        raise fail(INVALID_BANK_DATA, f"未知銀行：payload 屬於 {bank['bank_id']!r}，不是 {bank_id!r}")
    _raw_id(bank_id, "bank_id")
    if not isinstance(bank["name"], str) or not bank["name"]:
        raise fail(INVALID_BANK_DATA, f"raw[{bank_id}].bank.name 必須是非空字串")

    accounts = []
    for item in _raw_list(raw["accounts"], f"raw[{bank_id}].accounts"):
        where = f"raw[{bank_id}].account"
        item = _raw_object(item, RAW_ACCOUNT_KEYS, where)
        if item["currency"] != "TWD":
            raise fail(UNSUPPORTED_CURRENCY, f"{where} {item['id']}: 只支援 TWD")
        balance = _raw_amount(item["balance_minor"], f"{where}.balance_minor")
        available = _raw_amount(item["available_balance_minor"], f"{where}.available_balance_minor")
        if available != balance:
            raise fail(INVALID_BANK_DATA, f"{where} {item['id']}: 可用餘額不同於餘額，超出 P0 模型")
        accounts.append({
            "account_id": _raw_id(item["id"], f"{where}.id"),
            "bank_id": bank_id,
            "name": item["display_name"],
            "currency": "TWD",
            "balance_minor": balance,
            "available_balance_minor": available,
            "minimum_balance_minor": _raw_amount(item["minimum_balance_minor"], f"{where}.minimum_balance_minor"),
            "free_transfers_remaining": _raw_amount(item["free_transfers_remaining"], f"{where}.free_transfers_remaining"),
            "transfer_fee_minor": _raw_amount(item["transfer_fee_minor"], f"{where}.transfer_fee_minor"),
        })
    _check_unique((a["account_id"] for a in accounts), f"raw[{bank_id}].accounts")

    cards = []
    for item in _raw_list(raw["cards"], f"raw[{bank_id}].cards"):
        where = f"raw[{bank_id}].card"
        item = _raw_object(item, RAW_CARD_KEYS, where)
        cards.append({
            "card_id": _raw_id(item["id"], f"{where}.id"),
            "bank_id": bank_id,
            "name": item["display_name"],
            "credit_limit_minor": _raw_amount(item["credit_limit_minor"], f"{where}.credit_limit_minor"),
            "outstanding_minor": _raw_amount(item["outstanding_minor"], f"{where}.outstanding_minor"),
            "cashback_used_minor": _raw_amount(item["cashback_used_minor"], f"{where}.cashback_used_minor"),
        })
    _check_unique((c["card_id"] for c in cards), f"raw[{bank_id}].cards")

    transactions = []
    for item in _raw_list(raw["transactions"], f"raw[{bank_id}].transactions"):
        item = _raw_object(item, set(TRANSACTION_KEYS), f"raw[{bank_id}].transaction")
        _raw_amount(item["amount_minor"], f"raw[{bank_id}].transaction.amount_minor")
        transactions.append(copy.deepcopy(item))
    _check_unique((t["transaction_id"] for t in transactions), f"raw[{bank_id}].transactions")

    benefits = []
    for item in _raw_list(raw["benefits"], f"raw[{bank_id}].benefits"):
        item = _raw_object(item, RAW_BENEFIT_KEYS, f"raw[{bank_id}].benefit")
        normalized = {"benefit_id": item["benefit_id"], "kind": item["kind"], "bank_id": bank_id}
        normalized.update({k: copy.deepcopy(item[k]) for k in BENEFIT_KEYS if k not in normalized})
        for field in ("preferred_cap_minor", "cashback_cap_minor"):
            _raw_amount(normalized[field], f"raw[{bank_id}].benefit.{field}")
        benefits.append(normalized)
    _check_unique((b["benefit_id"] for b in benefits), f"raw[{bank_id}].benefits")

    return {
        "banks": [{"bank_id": bank_id, "name": bank["name"], "provider": "mock", "source_url": None}],
        "accounts": accounts,
        "credit_cards": cards,
        "transactions": transactions,
        "benefits": benefits,
    }


class MockBankProvider:
    """Provider contract: get_accounts/get_cards/get_transactions/get_benefits -> normalized lists."""

    def __init__(self, raw: dict, bank_id: str) -> None:
        self.bank_id = bank_id
        self._data = normalize_bank_data(raw, bank_id)

    def get_bank(self) -> dict:
        return copy.deepcopy(self._data["banks"][0])

    def get_accounts(self) -> list[dict]:
        return copy.deepcopy(self._data["accounts"])

    def get_cards(self) -> list[dict]:
        return copy.deepcopy(self._data["credit_cards"])

    def get_transactions(self) -> list[dict]:
        return copy.deepcopy(self._data["transactions"])

    def get_benefits(self) -> list[dict]:
        return copy.deepcopy(self._data["benefits"])


def build_state_from_providers(providers: Iterable[MockBankProvider], profile: dict) -> dict:
    """Assemble and validate a FinancialState from providers + the FinFlow profile
    (user, purposes, allocation matrix, goals, version/epoch/as_of)."""
    profile = _raw_object(profile, PROFILE_KEYS, "profile")
    providers = list(providers)
    _check_unique((p.bank_id for p in providers), "providers")
    banks, accounts, cards, transactions, benefits = [], [], [], [], []
    for provider in providers:
        banks.append(provider.get_bank())
        accounts += provider.get_accounts()
        cards += provider.get_cards()
        transactions += provider.get_transactions()
        benefits += provider.get_benefits()
    parts = copy.deepcopy(profile)
    state = {
        "schema_version": parts["schema_version"],
        "demo_epoch": parts["demo_epoch"],
        "state_version": parts["state_version"],
        "as_of": parts["as_of"],
        "currency": parts["currency"],
        "user": parts["user"],
        "banks": sorted(banks, key=lambda b: b["bank_id"]),
        "accounts": sorted(accounts, key=lambda a: a["account_id"]),
        "virtual_accounts": parts["virtual_accounts"],
        "allocations": sorted(parts["allocations"], key=lambda r: (r["account_id"], r["virtual_account_id"])),
        "credit_cards": sorted(cards, key=lambda c: c["card_id"]),
        "transactions": sorted(transactions, key=lambda t: (t["created_at"], t["transaction_id"])),
        "benefits": sorted(
            benefits,
            key=lambda b: (_BENEFIT_KIND_ORDER.get(b["kind"], 99), b["bank_id"], b["benefit_id"]),
        ),
        "goals": parts["goals"],
    }
    validate_state(state)
    return state
