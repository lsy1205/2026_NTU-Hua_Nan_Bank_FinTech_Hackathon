"""File loading for the synthetic seed. The only module in backend/financial that does I/O.

Kept separate so every calculation module stays pure. C's repository/reset may use
``build_seed_state()`` or read ``data/mock/seed.json`` directly; both are identical.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .providers import MockBankProvider, build_state_from_providers

DEFAULT_MOCK_DIR = Path(__file__).resolve().parents[2] / "data" / "mock"
SEED_VERSION = "seed-1.0.0 (matches contracts/examples/dashboard.json state, contracts 1.0.0)"


def _reject_constant(name: str) -> Any:
    raise ValueError(f"非法 JSON 常數 {name}")


def read_json(path: Path) -> Any:
    """Strict JSON read: NaN/Infinity rejected; floats stay floats so validators reject them."""
    return json.loads(Path(path).read_text(encoding="utf-8"), parse_constant=_reject_constant)


def load_raw_bank_fixtures(mock_dir: Path | None = None) -> dict[str, dict]:
    """{bank_id: raw payload}; bank_id is the file name stem of data/mock/banks/<bank_id>.json."""
    banks_dir = Path(mock_dir or DEFAULT_MOCK_DIR) / "banks"
    return {path.stem: read_json(path) for path in sorted(banks_dir.glob("*.json"))}


def load_profile(mock_dir: Path | None = None) -> dict:
    return read_json(Path(mock_dir or DEFAULT_MOCK_DIR) / "profile.json")


def load_seed(mock_dir: Path | None = None) -> dict:
    return read_json(Path(mock_dir or DEFAULT_MOCK_DIR) / "seed.json")


def build_seed_state(mock_dir: Path | None = None) -> dict:
    """Raw providers + profile -> validated FinancialState (equal to seed.json)."""
    raws = load_raw_bank_fixtures(mock_dir)
    providers = [MockBankProvider(raw, bank_id) for bank_id, raw in raws.items()]
    return build_state_from_providers(providers, load_profile(mock_dir))
