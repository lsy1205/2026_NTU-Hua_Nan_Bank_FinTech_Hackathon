"""Offline synthetic vertical slice; no sockets, SDK clients or AWS calls."""

import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.api.factory import build_api


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--financial-mode", choices=["fixture", "module"], default="fixture")
    args = parser.parse_args()
    # Isolate the local modes from external settings; never loads .env or invokes AWS.
    keys = {"REPOSITORY_MODE": "memory", "AI_MODE": "fallback_demo", "ALLOW_FALLBACK_DEMO": "true", "AUTH_MODE": "local_demo"}
    saved = {key: os.environ.get(key) for key in keys}
    os.environ.update(keys)
    try:
        api = build_api(financial_mode=args.financial_mode)
        state = api.application.state("demo-user")
        epoch = state["demo_epoch"]
        output = {"financial_mode": args.financial_mode, "ai_mode": "fallback_demo", "simulation": True, "scenarios": []}
        for version, message in enumerate(("提高利息，保留兩萬元生活流動資金", "買三千元耳機應用哪張卡？")):
            status, chat = api.handle("POST", "/agent/chat", {"message": message, "client_request_id": f"smoke-chat-{version}", "expected_state_version": version, "demo_epoch": epoch}, user_id="demo-user")
            if status != 200 or chat["plan"] is None:
                raise RuntimeError(f"Smoke planning failed: {status}")
            plan = chat["plan"]
            status, result = api.handle("POST", f"/plans/{plan['plan_id']}/confirm", {"approved": True, "expected_state_version": version, "demo_epoch": epoch}, {"Idempotency-Key": f"smoke-confirm-{version}"}, user_id="demo-user")
            if status != 200:
                raise RuntimeError(f"Smoke confirmation failed: {status}")
            output["scenarios"].append({"plan_type": plan["plan_type"], "state_version": result["receipt"]["state_version"], "summary": result["dashboard"]["summary"]})
        print(json.dumps(output, ensure_ascii=False, indent=2))
    finally:
        for key, value in saved.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value


if __name__ == "__main__":
    main()
