"""Local-only HTTP server; no public unauthenticated binding option."""

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit
from uuid import uuid4

from backend.api.http import decode_json, error_response
from backend.models.errors import DomainError

DEFAULT_LOCAL_ORIGIN = "http://127.0.0.1:5173"


def make_server(api, *, port=8000, allowed_origin=DEFAULT_LOCAL_ORIGIN, user_id="demo-user"):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass  # Avoid logging arbitrary request paths or content.

        def _handle(self):
            request_id = f"request-{uuid4().hex}"
            origin = self.headers.get("Origin")
            try:
                host = urlsplit("//" + self.headers.get("Host", "")).hostname
                if host not in ("127.0.0.1", "localhost") or (origin is not None and origin != allowed_origin):
                    raise DomainError("FORBIDDEN", "此 adapter 僅供本機指定來源使用", status=403)
                if self.command == "OPTIONS":
                    self.send_response(204)
                    self.send_header("Access-Control-Allow-Origin", allowed_origin)
                    self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
                    self.send_header("Access-Control-Allow-Headers", "Content-Type, Idempotency-Key")
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                if self.headers.get("Transfer-Encoding"):
                    raise DomainError("VALIDATION_ERROR", "不支援分塊請求", status=400)
                try:
                    length = int(self.headers.get("Content-Length", "0"))
                except ValueError:
                    raise DomainError("VALIDATION_ERROR", "Content-Length 無效", status=400) from None
                if not 0 <= length <= 16384:
                    raise DomainError("VALIDATION_ERROR", "Body 超過限制", status=400)
                self.connection.settimeout(10)
                raw = self.rfile.read(length)
                if length and self.headers.get_content_type() != "application/json":
                    raise DomainError("VALIDATION_ERROR", "需要 application/json", status=400)
                body = decode_json(raw) if length else None
                status, payload = api.handle(self.command, self.path, body, dict(self.headers), user_id=user_id, request_id=request_id)
            except DomainError as exc:
                status, payload = error_response(exc, request_id)
            encoded = json.dumps(payload, ensure_ascii=False, allow_nan=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(encoded)))
            if origin == allowed_origin:
                self.send_header("Access-Control-Allow-Origin", allowed_origin)
                self.send_header("Vary", "Origin")
            self.end_headers()
            self.wfile.write(encoded)

        do_GET = do_POST = do_OPTIONS = do_PUT = do_DELETE = do_PATCH = _handle

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)
