import json
import logging
import re
from urllib.parse import unquote, urlsplit
from uuid import uuid4

from backend.models.errors import DomainError

logger = logging.getLogger(__name__)


def error_response(error, request_id):
    return error.status, {"error": {
        "code": error.code, "message": error.message, "request_id": request_id, "retryable": error.retryable,
    }}


def decode_json(raw):
    def reject_constant(_):
        raise ValueError("Non-finite JSON")

    def unique_keys(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("Duplicate JSON field")
            result[key] = value
        return result

    try:
        return json.loads(raw, parse_constant=reject_constant, object_pairs_hook=unique_keys)
    except (ValueError, UnicodeError, RecursionError):
        raise DomainError("VALIDATION_ERROR", "需要有效且無重複欄位的 JSON", status=400) from None


class HttpAPI:
    def __init__(self, application):
        self.application = application

    def handle(self, method, path, body=None, headers=None, *, user_id=None, request_id=None):
        request_id = request_id or f"request-{uuid4().hex}"
        try:
            if not user_id:
                raise DomainError("UNAUTHENTICATED", "需要有效身分", status=401)
            parts = urlsplit(path)
            if parts.query or parts.fragment:
                raise DomainError("VALIDATION_ERROR", "此 API 不接受 query 或 fragment", status=400)
            path = unquote(parts.path, errors="strict")
            headers = {key.lower(): value for key, value in (headers or {}).items()}
            if method == "GET" and body is not None:
                raise DomainError("VALIDATION_ERROR", "GET 不接受 body", status=400)
            app = self.application
            if method == "GET" and path == "/dashboard":
                result = app.dashboard(user_id)
            elif method == "GET" and path in ("/accounts", "/virtual-accounts", "/transactions", "/benefits"):
                name = {"/accounts": "get_accounts", "/virtual-accounts": "get_virtual_accounts", "/transactions": "get_transactions", "/benefits": "get_financial_benefits"}[path]
                result = app.collection(user_id, name)
            elif method == "POST" and path == "/agent/chat":
                result = app.chat(user_id, body)
            else:
                match = re.fullmatch(r"/plans/([a-zA-Z0-9][a-zA-Z0-9_#.-]{0,95})(?:/(confirm|cancel))?", path)
                if not match:
                    raise DomainError("ROUTE_NOT_FOUND", "找不到 API 路徑", status=404)
                plan_id, action = match.groups()
                if method == "GET" and action is None:
                    result = app.get_plan(user_id, plan_id)
                elif method == "POST" and action == "confirm":
                    result = app.confirm(user_id, plan_id, body, headers.get("idempotency-key"))
                elif method == "POST" and action == "cancel":
                    result = app.cancel(user_id, plan_id, body)
                else:
                    raise DomainError("ROUTE_NOT_FOUND", "找不到 API 路徑", status=404)
            return 200, result
        except DomainError as exc:
            logger.info("API outcome request_id=%s code=%s status=%s", request_id, exc.code, exc.status)
            return error_response(exc, request_id)
        except Exception as exc:
            logger.error("API failure request_id=%s type=%s", request_id, type(exc).__name__)
            return error_response(DomainError("INTERNAL_ERROR", "服務發生內部錯誤", status=500), request_id)
