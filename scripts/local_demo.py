"""Start controlled loopback demo. Memory data resets on process restart."""

import argparse
import logging
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.api.factory import build_api
from backend.api.local_server import DEFAULT_LOCAL_ORIGIN, make_server
from backend.models.errors import DomainError


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--financial-mode", choices=["fixture", "module"], default="module")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    try:
        api = build_api(financial_mode=args.financial_mode)
    except DomainError as exc:
        parser.exit(1, f"{exc.code}: {exc.message}\n")
    server = make_server(api, port=args.port, allowed_origin=os.environ.get("ALLOWED_ORIGIN", DEFAULT_LOCAL_ORIGIN))
    print(f"FinFlow http://127.0.0.1:{server.server_port} / financial={args.financial_mode} / AI={api.application.mode}", flush=True)
    if args.financial_mode == "fixture":
        print("Fixture financial adapter: fixed synthetic scenarios only; not the B engine.", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
