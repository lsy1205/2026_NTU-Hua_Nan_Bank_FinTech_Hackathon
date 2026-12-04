"""Print a typed DynamoDB item for the initial synthetic snapshot, without AWS calls."""

import json
import sys
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.financial import validate_state
from backend.models.contracts import validate
from backend.repositories.dynamodb import encode, payload_size


def main():
    state = json.loads((ROOT / "data" / "mock" / "seed.json").read_text(encoding="utf-8"))
    state["demo_epoch"] = f"demo-{uuid4().hex}"
    validate("FinancialState", state, internal=True)
    validate_state(state)
    item = encode({
        "user_id": state["user"]["user_id"], "record_id": "STATE#CURRENT",
        "epoch": state["demo_epoch"], "version": state["state_version"], "payload": payload_size(state),
    })
    print(json.dumps(item, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
