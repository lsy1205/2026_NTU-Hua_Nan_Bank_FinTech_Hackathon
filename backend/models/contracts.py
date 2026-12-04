"""Load authoritative contracts instead of maintaining parallel model classes."""

import json
from functools import lru_cache
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker

from backend.models.errors import DomainError

CONTRACT_ROOT = Path(__file__).resolve().parents[2] / "contracts"


def load_example(name):
    return json.loads((CONTRACT_ROOT / "examples" / f"{name}.json").read_text())


@lru_cache(maxsize=1)
def schema():
    return json.loads((CONTRACT_ROOT / "schemas" / "finflow.schema.json").read_text())


@lru_cache(maxsize=None)
def validator(name):
    root = schema()
    return Draft202012Validator(
        {"$schema": root["$schema"], "$defs": root["$defs"], "$ref": f"#/$defs/{name}"},
        format_checker=FormatChecker(),
    )


def validate(name, value, *, internal=False):
    if next(validator(name).iter_errors(value), None) is not None:
        raise DomainError(
            "INVALID_MODULE_OUTPUT" if internal else "VALIDATION_ERROR",
            "模組輸出不符合共用契約" if internal else "請求不符合共用契約",
            status=500 if internal else 400,
        )
    # JSON Schema considers 1.0 an integer; authoritative minor units require int.
    def check_money(obj):
        if isinstance(obj, dict):
            if "action_id" in obj and "type" in obj:
                action_schema = schema()["$defs"]["PlanAction"]
                variant = next((item for item in action_schema["oneOf"] if item["properties"]["type"]["const"] == obj["type"]), None)
                if variant and set(obj) != set(action_schema["required"]) | set(variant["required"]):
                    raise DomainError("VALIDATION_ERROR", "動作包含不適用的欄位", status=500 if internal else 400)
            for key, item in obj.items():
                if key.endswith("_minor") and type(item) is not int:
                    raise DomainError("VALIDATION_ERROR", "金額必須是整數 minor units", status=500 if internal else 400)
                check_money(item)
        elif isinstance(obj, list):
            for item in obj:
                check_money(item)
    check_money(value)
    # Also rejects non-finite numbers anywhere in incoming or internal JSON.
    try:
        json.dumps(value, allow_nan=False)
    except (ValueError, TypeError):
        raise DomainError("VALIDATION_ERROR", "JSON 數值或型別無效", status=500 if internal else 400) from None
    return value


@lru_cache(maxsize=1)
def tool_specs():
    return json.loads((CONTRACT_ROOT / "agent_tools.json").read_text())["tools"]


def validate_tool(name, arguments):
    specs = {tool["toolSpec"]["name"]: tool["toolSpec"] for tool in tool_specs()}
    if name not in specs:
        raise DomainError("TOOL_NOT_ALLOWED", "工具不在白名單", status=400)
    if next(Draft202012Validator(specs[name]["inputSchema"]["json"]).iter_errors(arguments), None):
        raise DomainError("INVALID_TOOL_ARGUMENTS", "工具參數不符合契約", status=400)
    # Strictly reject booleans/floats masquerading as integer amounts.
    if any(key.endswith("_minor") and type(value) is not int for key, value in arguments.items()):
        raise DomainError("INVALID_TOOL_ARGUMENTS", "工具金額必須為整數", status=400)
