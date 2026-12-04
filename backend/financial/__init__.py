"""FinFlow deterministic financial engine (owner: B).

The seven pure functions of docs/contracts/AGENT_TOOL_CONTRACT.md plus the Mock providers.
Inputs are plain dicts with integer minor units and an injected ``now``; nothing here does
I/O, persists, calls AWS, or increments state_version (C commits and adds +1 once).
"""

from .accounting import apply_actions
from .benefits import cashback_for, estimate_interest, is_benefit_applicable
from .budgets import calculate_budget, calculate_summary
from .deposits import optimize_deposits
from .errors import DomainError
from .payments import recommend_payment
from .providers import MockBankProvider, build_state_from_providers, normalize_bank_data
from .transfers import plan_transfer
from .validation import validate_state

__all__ = [
    "normalize_bank_data",
    "validate_state",
    "calculate_budget",
    "optimize_deposits",
    "recommend_payment",
    "plan_transfer",
    "apply_actions",
    "calculate_summary",
    "is_benefit_applicable",
    "cashback_for",
    "estimate_interest",
    "MockBankProvider",
    "build_state_from_providers",
    "DomainError",
]
