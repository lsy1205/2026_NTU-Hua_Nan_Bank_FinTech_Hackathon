"""Integer money, rate, ID and clock helpers. Pure; no floats in any amount path."""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any

from .errors import INVALID_ARGUMENT, fail

MAX_SAFE_INT = 9007199254740991
ID_PATTERN = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9_#.-]{0,95}$")
DAYS_PER_YEAR = 365
BPS_DENOMINATOR = 10000


def is_int(value: Any) -> bool:
    """True only for real ints (bool is rejected even though it subclasses int)."""
    return type(value) is int


def require_int(
    value: Any,
    name: str,
    *,
    minimum: int = 0,
    maximum: int = MAX_SAFE_INT,
    code: str = INVALID_ARGUMENT,
) -> int:
    if not is_int(value):
        raise fail(code, f"{name} 必須是整數（不接受 float/bool/字串）")
    if value < minimum or value > maximum:
        raise fail(code, f"{name} 必須介於 {minimum} 與 {maximum} 之間")
    return value


def require_id(value: Any, name: str, *, code: str = INVALID_ARGUMENT) -> str:
    if not isinstance(value, str) or not ID_PATTERN.match(value):
        raise fail(code, f"{name} 格式不正確")
    return value


def require_text(value: Any, name: str, *, code: str = INVALID_ARGUMENT) -> str:
    if not isinstance(value, str) or not value.strip():
        raise fail(code, f"{name} 必須是非空字串")
    return value


def div_round_half_up(numerator: int, denominator: int) -> int:
    """Exact integer division rounded half-up (same result as Decimal ROUND_HALF_UP)."""
    if denominator <= 0 or numerator < 0:
        raise ValueError("div_round_half_up expects numerator >= 0 and denominator > 0")
    quotient, remainder = divmod(numerator, denominator)
    if remainder * 2 >= denominator:
        quotient += 1
    return quotient


def parse_time(value: Any, name: str, *, code: str = INVALID_ARGUMENT) -> datetime:
    """Parse an RFC3339 timestamp into an aware UTC datetime."""
    if isinstance(value, datetime):
        parsed = value
    elif isinstance(value, str):
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError as exc:
            raise fail(code, f"{name} 不是合法的 RFC3339 時間") from exc
    else:
        raise fail(code, f"{name} 必須是 RFC3339 時間字串")
    if parsed.tzinfo is None:
        raise fail(code, f"{name} 必須帶時區（UTC）")
    return parsed.astimezone(timezone.utc)


def format_time(moment: datetime) -> str:
    """Canonical UTC form used in fixtures, e.g. 2026-12-04T06:01:00Z."""
    moment = moment.astimezone(timezone.utc)
    if moment.microsecond:
        return moment.strftime("%Y-%m-%dT%H:%M:%S.%fZ")
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


def format_ntd(minor: int) -> str:
    """Display helper for reasoning text only: 3000000 -> 'NT$30,000'."""
    sign = "-" if minor < 0 else ""
    whole, cents = divmod(abs(minor), 100)
    if cents:
        return f"{sign}NT${whole:,}.{cents:02d}"
    return f"{sign}NT${whole:,}"


def format_rate(bps: int) -> str:
    """Display helper: 300 -> '3%', 50 -> '0.5%'."""
    whole, frac = divmod(bps, 100)
    if not frac:
        return f"{whole}%"
    return f"{whole}.{frac:02d}".rstrip("0") + "%"
