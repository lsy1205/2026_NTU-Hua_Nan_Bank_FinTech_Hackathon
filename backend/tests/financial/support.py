"""Shared test helpers: canonical fixtures, frozen clock, and a stdlib JSON-Schema subset check.

The schema checker covers exactly the keywords finflow.schema.json uses ($ref, type, const,
enum, pattern, min/max, minLength/maxLength, required, properties, additionalProperties,
items, minItems/maxItems, anyOf, oneOf). It lets B prove outputs are schema-valid without
adding a dependency; C's API-level schema tests remain authoritative.
"""

from __future__ import annotations

import copy
import json
import re
import unittest
from functools import lru_cache
from pathlib import Path

from backend.financial.errors import DomainError

REPO_ROOT = Path(__file__).resolve().parents[3]
EXAMPLES_DIR = REPO_ROOT / "contracts" / "examples"
SCHEMA_PATH = REPO_ROOT / "contracts" / "schemas" / "finflow.schema.json"
FROZEN_NOW = "2026-12-04T06:00:00Z"
CONFIRM_NOW = "2026-12-04T06:01:00Z"
PAYMENT_PLAN_NOW = "2026-12-04T06:02:00Z"
PAYMENT_CONFIRM_NOW = "2026-12-04T06:03:00Z"


@lru_cache(maxsize=None)
def _example(name: str) -> str:
    return (EXAMPLES_DIR / name).read_text(encoding="utf-8")


def load_example(name: str) -> dict:
    return json.loads(_example(name))


def seed_state() -> dict:
    """state_version 0 (dashboard.json)."""
    return load_example("dashboard.json")["state"]


def state_after_deposit() -> dict:
    """state_version 1 (confirm.json)."""
    return load_example("confirm.json")["dashboard"]["state"]


def state_after_payment() -> dict:
    """state_version 2 (payment_confirm.json)."""
    return load_example("payment_confirm.json")["dashboard"]["state"]


def allocation(state: dict, account_id: str, va_id: str) -> dict | None:
    for row in state["allocations"]:
        if row["account_id"] == account_id and row["virtual_account_id"] == va_id:
            return row
    return None


def account(state: dict, account_id: str) -> dict:
    return next(a for a in state["accounts"] if a["account_id"] == account_id)


def card(state: dict, card_id: str) -> dict:
    return next(c for c in state["credit_cards"] if c["card_id"] == card_id)


def va(state: dict, va_id: str) -> dict:
    return next(v for v in state["virtual_accounts"] if v["virtual_account_id"] == va_id)


def benefit(state: dict, benefit_id: str) -> dict:
    return next(b for b in state["benefits"] if b["benefit_id"] == benefit_id)


def purpose_total(state: dict, va_id: str) -> int:
    return sum(r["allocated_minor"] for r in state["allocations"] if r["virtual_account_id"] == va_id)


def cash(state: dict) -> int:
    return sum(a["balance_minor"] for a in state["accounts"])


def set_allocation(state: dict, account_id: str, va_id: str, allocated: int) -> None:
    row = allocation(state, account_id, va_id)
    if row is None:
        state["allocations"].append(
            {"account_id": account_id, "virtual_account_id": va_id, "allocated_minor": allocated, "reserved_minor": 0}
        )
    else:
        row["allocated_minor"] = allocated


def set_balance(state: dict, account_id: str, balance: int) -> None:
    acct = account(state, account_id)
    acct["balance_minor"] = balance
    acct["available_balance_minor"] = balance


class FinancialTestCase(unittest.TestCase):
    maxDiff = None

    def assertDomainError(self, code: str, fn, *args, **kwargs) -> DomainError:
        with self.assertRaises(DomainError) as ctx:
            fn(*args, **kwargs)
        self.assertEqual(ctx.exception.code, code, ctx.exception.message)
        return ctx.exception

    def assertUnchanged(self, fn, state: dict, *args, **kwargs):
        """Call fn(state, ...) and assert the input is deep-equal afterwards."""
        before = copy.deepcopy(state)
        try:
            return fn(state, *args, **kwargs)
        finally:
            self.assertEqual(state, before, "input state was mutated")

    def assertSchemaValid(self, instance, def_name: str) -> None:
        errors = schema_errors(instance, def_name)
        self.assertEqual(errors, [], f"{def_name} schema errors")


# --------------------------------------------------------------------------- schema subset

@lru_cache(maxsize=None)
def schema_defs() -> dict:
    return json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))["$defs"]


def _type_ok(value, expected: str) -> bool:
    return {
        "object": lambda v: isinstance(v, dict),
        "array": lambda v: isinstance(v, list),
        "string": lambda v: isinstance(v, str),
        "integer": lambda v: type(v) is int,
        "number": lambda v: type(v) in (int, float),
        "boolean": lambda v: isinstance(v, bool),
        "null": lambda v: v is None,
    }[expected](value)


def _json_equal(a, b) -> bool:
    return type(a) is type(b) and a == b


def _check(value, schema: dict, path: str, errors: list) -> None:
    if "$ref" in schema:
        _check(value, schema_defs()[schema["$ref"].rsplit("/", 1)[-1]], path, errors)
        return
    if "anyOf" in schema and not any(not _collect(value, s, path) for s in schema["anyOf"]):
        errors.append(f"{path}: matches no anyOf branch")
    if "oneOf" in schema:
        matches = sum(1 for s in schema["oneOf"] if not _collect(value, s, path))
        if matches != 1:
            errors.append(f"{path}: matches {matches} oneOf branches")
    if "const" in schema and not _json_equal(value, schema["const"]):
        errors.append(f"{path}: expected const {schema['const']!r}")
    if "enum" in schema and not any(_json_equal(value, e) for e in schema["enum"]):
        errors.append(f"{path}: {value!r} not in enum")
    expected_type = schema.get("type")
    if expected_type and not _type_ok(value, expected_type):
        errors.append(f"{path}: expected {expected_type}, got {type(value).__name__}")
        return
    if isinstance(value, str):
        if len(value) < schema.get("minLength", 0) or len(value) > schema.get("maxLength", 10**9):
            errors.append(f"{path}: length out of range")
        if "pattern" in schema and not re.search(schema["pattern"], value):
            errors.append(f"{path}: does not match pattern")
    if type(value) in (int, float):
        if "minimum" in schema and value < schema["minimum"]:
            errors.append(f"{path}: below minimum")
        if "maximum" in schema and value > schema["maximum"]:
            errors.append(f"{path}: above maximum")
    if isinstance(value, dict):
        for key in schema.get("required", []):
            if key not in value:
                errors.append(f"{path}: missing {key}")
        props = schema.get("properties", {})
        for key, item in value.items():
            if key in props:
                _check(item, props[key], f"{path}.{key}", errors)
            elif schema.get("additionalProperties") is False:
                errors.append(f"{path}: extra property {key}")
    if isinstance(value, list):
        if len(value) < schema.get("minItems", 0) or len(value) > schema.get("maxItems", 10**9):
            errors.append(f"{path}: item count out of range")
        if "items" in schema:
            for index, item in enumerate(value):
                _check(item, schema["items"], f"{path}[{index}]", errors)


def _collect(value, schema: dict, path: str) -> list:
    errors: list = []
    _check(value, schema, path, errors)
    return errors


def schema_errors(instance, def_name: str) -> list:
    return _collect(instance, {"$ref": f"#/$defs/{def_name}"}, def_name)
