"""calculate_budget and the dashboard summary figures. Pure functions."""

from __future__ import annotations

from .errors import INVALID_ARGUMENT, fail
from .money import require_id
from .validation import validate_state


def find_virtual_account(state: dict, virtual_account_id: str) -> dict:
    require_id(virtual_account_id, "virtual_account_id")
    for va in state["virtual_accounts"]:
        if va["virtual_account_id"] == virtual_account_id:
            return va
    raise fail(INVALID_ARGUMENT, f"未知的 virtual_account_id {virtual_account_id}")


def budget_for(state: dict, virtual_account_id: str) -> dict:
    """BudgetResult for an already validated state.

    allocated: cash earmarked for the purpose (includes reserved)
    reserved: part of allocated held for unpaid card bills
    spendable: allocated - reserved
    budget_remaining: max(0, budget - spent) — a different quantity; never mix them.
    """
    va = find_virtual_account(state, virtual_account_id)
    rows = [a for a in state["allocations"] if a["virtual_account_id"] == virtual_account_id]
    allocated = sum(a["allocated_minor"] for a in rows)
    reserved = sum(a["reserved_minor"] for a in rows)
    return {
        "virtual_account_id": virtual_account_id,
        "allocated_minor": allocated,
        "reserved_minor": reserved,
        "spendable_minor": allocated - reserved,
        "budget_remaining_minor": max(0, va["budget_minor"] - va["spent_minor"]),
    }


def calculate_budget(state: dict, virtual_account_id: str) -> dict:
    validate_state(state)
    return budget_for(state, virtual_account_id)


def calculate_summary(state: dict) -> dict:
    """FinancialSummary figures (helper for C's dashboard; same rules as DATA_SCHEMA).

    net_assets = cash - liabilities; spendable = cash - reserved.
    """
    validate_state(state)
    cash = sum(a["balance_minor"] for a in state["accounts"])
    reserved = sum(a["reserved_minor"] for a in state["allocations"])
    liabilities = sum(c["outstanding_minor"] for c in state["credit_cards"])
    return {
        "cash_minor": cash,
        "reserved_minor": reserved,
        "spendable_minor": cash - reserved,
        "liabilities_minor": liabilities,
        "net_assets_minor": cash - liabilities,
    }
