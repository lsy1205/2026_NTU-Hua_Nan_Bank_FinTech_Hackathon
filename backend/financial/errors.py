"""Domain errors raised by the financial engine.

The shared ``DomainError`` class is owned by C (``backend/models/errors.py``).
Until that module exists we use a stand-in with the identical ``(code, message)``
interface, as the B brief allows. It is not a second wire error model: C maps
``code``/``message`` to ``ErrorResponse``. Once C ships the shared class, this
import switches to it automatically and nothing else changes.
"""

from __future__ import annotations

try:  # pragma: no cover - depends on whether C's module exists yet
    from backend.models.errors import DomainError  # type: ignore[import-not-found]
except ImportError:  # pragma: no cover

    class DomainError(Exception):  # type: ignore[no-redef]
        """Temporary stand-in for C's shared DomainError(code, message)."""

        def __init__(self, code: str, message: str) -> None:
            super().__init__(f"{code}: {message}")
            self.code = code
            self.message = message


# Codes are taken from the requirement documents; none are invented here.
# OPEN_FINANCE
INVALID_BANK_DATA = "INVALID_BANK_DATA"
UNSUPPORTED_CURRENCY = "UNSUPPORTED_CURRENCY"
DUPLICATE_ID = "DUPLICATE_ID"
# VIRTUAL_ACCOUNTS
ALLOCATION_MISMATCH = "ALLOCATION_MISMATCH"
RESERVE_EXCEEDS_ALLOCATION = "RESERVE_EXCEEDS_ALLOCATION"
BUDGET_EXCEEDED = "BUDGET_EXCEEDED"
# FINANCIAL_OPTIMIZATION
INSUFFICIENT_FUNDS = "INSUFFICIENT_FUNDS"
INELIGIBLE_BENEFIT = "INELIGIBLE_BENEFIT"
INVALID_ARGUMENT = "INVALID_ARGUMENT"
# FINANCIAL_BENEFITS
BENEFIT_EXPIRED = "BENEFIT_EXPIRED"
# ACCOUNTING
ACCOUNTING_INVARIANT_FAILED = "ACCOUNTING_INVARIANT_FAILED"
RESERVED_FUNDS = "RESERVED_FUNDS"
DUPLICATE_ACTION = "DUPLICATE_ACTION"
HISTORY_LIMIT = "HISTORY_LIMIT"
# FINANCIAL_PLAN_CONTRACT (409 on confirm-time re-verification)
REPLAN_REQUIRED = "REPLAN_REQUIRED"


def fail(code: str, message: str) -> DomainError:
    """Build a DomainError; call sites use ``raise fail(...)``."""
    return DomainError(code, message)
