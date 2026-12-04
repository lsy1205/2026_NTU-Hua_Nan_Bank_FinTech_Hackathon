import base64
import http.client
import json
import os
import threading
import time
import unittest
from copy import deepcopy
from datetime import datetime, timezone
from unittest.mock import patch

from backend.agent.fallback import FallbackAgent
from backend.api import lambda_handler as handler
from backend.api.factory import build_api
from backend.api.http import HttpAPI
from backend.api.local_server import make_server
from backend.models.contracts import load_example, validate
from backend.models.errors import DomainError
from backend.repositories.memory import MemoryRepository
from backend.services.application import Application
from backend.services.financial_adapter import FixtureFinancialEngine


def fake_api():
    return HttpAPI(Application(
        MemoryRepository(load_example("dashboard")["state"]), FixtureFinancialEngine(), FallbackAgent(),
        clock=lambda: datetime(2026, 12, 4, 6, 0, tzinfo=timezone.utc),
    ))


class LocalTransportTests(unittest.TestCase):
    def setUp(self):
        self.server = make_server(fake_api(), port=0)
        self.thread = threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=3)

    def request(self, method, path, body=None, headers=None):
        connection = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=3)
        try:
            connection.request(method, path, body, headers or {})
            response = connection.getresponse()
            raw = response.read()
            return response.status, json.loads(raw) if raw else None, dict(response.getheaders())
        finally:
            connection.close()

    def test_actual_http_get_and_post(self):
        status, dashboard, headers = self.request("GET", "/dashboard")
        self.assertEqual(status, 200)
        validate("DashboardResponse", dashboard)
        status, chat, _ = self.request("POST", "/agent/chat", json.dumps(load_example("chat_request")), {"Content-Type": "application/json", "Origin": "http://localhost:5173"})
        self.assertEqual(status, 200, chat)
        plan_id = chat["plan"]["plan_id"]
        status, result, _ = self.request("POST", f"/plans/{plan_id}/confirm", json.dumps(load_example("confirm_request")), {"Content-Type": "application/json", "Idempotency-Key": "transport-confirm"})
        self.assertEqual(status, 200, result)
        self.assertEqual(result["dashboard"]["state"]["state_version"], 1)

    def test_origin_host_malformed_json_and_preflight(self):
        self.assertEqual(self.request("GET", "/dashboard", headers={"Origin": "https://evil.invalid"})[0], 403)
        self.assertEqual(self.request("GET", "/dashboard", headers={"Host": "evil.invalid"})[0], 403)
        self.assertEqual(self.request("POST", "/agent/chat", "{bad", {"Content-Type": "application/json"})[0], 400)
        self.assertEqual(self.request("GET", "/dashboard?user_id=other")[0], 400)
        status, _, headers = self.request("OPTIONS", "/agent/chat", headers={"Origin": "http://localhost:5173"})
        self.assertEqual(status, 204)
        self.assertEqual(headers["Access-Control-Allow-Origin"], "http://localhost:5173")


class LambdaTests(unittest.TestCase):
    def setUp(self):
        self.env = patch.dict(os.environ, {"JWT_ISSUER": "https://issuer.invalid", "JWT_AUDIENCE": "demo-audience", "JWT_SUBJECT": "synthetic-sub", "DEMO_USER_ID": "demo-user"})
        self.env.start()
        self.addCleanup(self.env.stop)
        self.cache = patch.object(handler, "_api", fake_api())
        self.cache.start()
        self.addCleanup(self.cache.stop)
        self.event = {"version": "2.0", "rawPath": "/dashboard", "headers": {}, "requestContext": {
            "http": {"method": "GET"}, "authorizer": {"jwt": {"claims": {
                "iss": "https://issuer.invalid", "aud": "demo-audience", "sub": "synthetic-sub", "exp": str(int(time.time()) + 300),
            }}},
        }}

    def test_verified_gateway_claims_and_json_http_wrapper(self):
        result = handler.lambda_handler(self.event, None)
        self.assertEqual(result["statusCode"], 200)
        validate("DashboardResponse", json.loads(result["body"]))

    def test_unverified_expired_wrong_subject_rejected_before_factory(self):
        with patch.object(handler, "build_api") as factory:
            event = deepcopy(self.event)
            del event["requestContext"]["authorizer"]
            self.assertEqual(handler.lambda_handler(event, None)["statusCode"], 401)
            self.event["requestContext"]["authorizer"]["jwt"]["claims"]["exp"] = "0"
            self.assertEqual(handler.lambda_handler(self.event, None)["statusCode"], 401)
            self.event["requestContext"]["authorizer"]["jwt"]["claims"].update(exp=str(int(time.time())+300), sub="other")
            self.assertEqual(handler.lambda_handler(self.event, None)["statusCode"], 403)
        factory.assert_not_called()

    def test_base64_chat_body_and_invalid_content_type(self):
        self.event.update(rawPath="/agent/chat", headers={"content-type": "application/json"}, isBase64Encoded=True, body=base64.b64encode(json.dumps(load_example("chat_request")).encode()).decode())
        self.event["requestContext"]["http"]["method"] = "POST"
        result = handler.lambda_handler(self.event, None)
        self.assertEqual(result["statusCode"], 200)
        self.event["headers"] = {"content-type": "text/plain"}
        self.assertEqual(handler.lambda_handler(self.event, None)["statusCode"], 400)

    def test_cloud_configuration_is_fail_closed(self):
        with patch.dict(os.environ, {"REPOSITORY_MODE": "memory", "AUTH_MODE": "local_demo"}):
            with self.assertRaises(DomainError):
                build_api(cloud=True)

    def test_local_factory_has_fresh_epoch_and_never_needs_aws(self):
        with patch.dict(os.environ, {"REPOSITORY_MODE": "memory", "AI_MODE": "fallback_demo", "AUTH_MODE": "local_demo", "ALLOW_FALLBACK_DEMO": "true"}):
            first, second = build_api(), build_api()
        self.assertNotEqual(first.application.state("demo-user")["demo_epoch"], second.application.state("demo-user")["demo_epoch"])


if __name__ == "__main__":
    unittest.main()
