"""HTTP API v2 adapter. Requires upstream verified JWT authorizer claims.

No deployment or resource creation is performed here. SDK clients are lazy.
"""

import base64
import json
import math
import os
import re
import time
from uuid import uuid4

from backend.api.factory import build_api
from backend.api.http import decode_json, error_response
from backend.models.errors import DomainError

_api = None
COGNITO_SUB = re.compile(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}")


def authorized_user(event):
    claims = event.get("requestContext", {}).get("authorizer", {}).get("jwt", {}).get("claims", {})
    issuer, audience = os.environ.get("JWT_ISSUER"), os.environ.get("JWT_AUDIENCE")
    required_scope = os.environ.get("JWT_REQUIRED_SCOPE")
    if not isinstance(claims, dict) or not claims or not all((issuer, audience, required_scope)):
        raise DomainError("UNAUTHENTICATED", "需要已配置的 JWT authorizer", status=401)
    audiences = claims.get("aud", claims.get("client_id"))
    if isinstance(audiences, str):
        audiences = [audiences]
    try:
        expiry = float(claims.get("exp", 0))
        valid = (
            claims.get("iss") == issuer and claims.get("token_use") == "access"
            and claims.get("client_id") == audience and isinstance(audiences, list) and audience in audiences
            and math.isfinite(expiry) and expiry > time.time()
        )
    except (TypeError, ValueError):
        valid = False
    if not valid:
        raise DomainError("UNAUTHENTICATED", "JWT claims 無效或已到期", status=401)
    scopes = claims.get("scope")
    if not isinstance(scopes, str) or required_scope not in scopes.split():
        raise DomainError("FORBIDDEN", "此登入缺少 FinFlow API 權限", status=403)
    subject = claims.get("sub")
    if not isinstance(subject, str) or not COGNITO_SUB.fullmatch(subject):
        raise DomainError("FORBIDDEN", "此登入缺少有效的 Cognito 使用者識別", status=403)
    if subject == os.environ.get("JWT_SUBJECT"):
        return os.environ.get("DEMO_USER_ID", "demo-user")
    return f"cognito-{subject}"


def lambda_handler(event, context):
    global _api
    request_id = f"request-{uuid4().hex}"
    try:
        if not isinstance(event, dict) or event.get("version") != "2.0":
            raise DomainError("VALIDATION_ERROR", "需要 HTTP API payload v2", status=400)
        user_id = authorized_user(event)  # Before SDK construction, state reads or inference.
        raw = event.get("body")
        if raw is not None:
            content_type = {key.lower(): value for key, value in event.get("headers", {}).items()}.get("content-type", "")
            if content_type.split(";", 1)[0].strip().lower() != "application/json":
                raise DomainError("VALIDATION_ERROR", "需要 application/json", status=400)
            try:
                raw = base64.b64decode(raw, validate=True) if event.get("isBase64Encoded") else raw.encode("utf-8")
            except (ValueError, TypeError, AttributeError):
                raise DomainError("VALIDATION_ERROR", "Body 編碼無效", status=400) from None
            if len(raw) > 16384:
                raise DomainError("VALIDATION_ERROR", "Body 超過限制", status=400)
            body = decode_json(raw)
        else:
            body = None
        if _api is None:
            _api = build_api(financial_mode="module", cloud=True)
        path = event.get("rawPath", "")
        if event.get("rawQueryString"):
            path += "?" + event["rawQueryString"]
        method = event.get("requestContext", {}).get("http", {}).get("method", "")
        status, payload = _api.handle(method, path, body, event.get("headers"), user_id=user_id, request_id=request_id)
    except DomainError as exc:
        status, payload = error_response(exc, request_id)
    except Exception:
        status, payload = error_response(DomainError("INTERNAL_ERROR", "服務設定或輸入無效", status=500), request_id)
    return {"statusCode": status, "headers": {"Content-Type": "application/json; charset=utf-8", "Cache-Control": "no-store"}, "body": json.dumps(payload, ensure_ascii=False, allow_nan=False)}
