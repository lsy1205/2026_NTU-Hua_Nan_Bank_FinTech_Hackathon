import base64
import http.client
import json
import os
import threading
import time
import unittest
from copy import deepcopy
from datetime import datetime, timezone
from unittest.mock import Mock, patch

from backend.agent.fallback import FallbackAgent
from backend.api import lambda_handler as handler
from backend.api.factory import build_api
from backend.api.http import HttpAPI
from backend.api.local_server import make_server
from backend.models.contracts import load_example, validate
from backend.models.errors import DomainError
from backend.repositories.memory import MemoryRepository
from backend.repositories.dynamodb import encode, payload_size
from backend.services.application import Application
from backend.services.financial_adapter import FixtureFinancialEngine


def fake_api():
    return HttpAPI(Application(
        MemoryRepository(load_example("dashboard")["state"]), FixtureFinancialEngine(), FallbackAgent(),
        clock=lambda: datetime(2026, 12, 4, 6, 0, tzinfo=timezone.utc),
    ))


class LocalTransportTests(unittest.TestCase):
    origin = "http://127.0.0.1:5173"

    def setUp(self):
        with patch.dict(os.environ, {"REPOSITORY_MODE": "memory", "AI_MODE": "fallback_demo",
                                     "AUTH_MODE": "local_demo", "ALLOW_FALLBACK_DEMO": "true"}):
            api = build_api(financial_mode="module")
        api.application.clock = lambda: datetime(2026, 12, 4, 6, 0, tzinfo=timezone.utc)
        self.server = make_server(api, port=0)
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

    def test_module_deposit_and_payment_over_http(self):
        status, dashboard, headers = self.request("GET", "/dashboard", headers={"Origin": self.origin})
        self.assertEqual(status, 200)
        self.assertEqual(headers["Access-Control-Allow-Origin"], self.origin)
        validate("DashboardResponse", dashboard)
        epoch = dashboard["state"]["demo_epoch"]
        post_headers = {"Content-Type": "application/json", "Origin": self.origin}

        def chat(message, version, request_id):
            status, response, _ = self.request("POST", "/agent/chat", json.dumps({
                "message": message, "expected_state_version": version,
                "demo_epoch": epoch, "client_request_id": request_id,
            }), post_headers)
            self.assertEqual(status, 200, response)
            self.assertEqual(response["mode"], "fallback_demo")
            return response

        def confirm(plan, key):
            return self.request("POST", f"/plans/{plan['plan_id']}/confirm", json.dumps({
                "approved": True, "expected_state_version": plan["base_state_version"], "demo_epoch": epoch,
            }), {**post_headers, "Idempotency-Key": key})[:2]

        deposit_message = load_example("chat_request")["message"]
        deposit = chat(deposit_message, 0, "transport-deposit")["plan"]
        competing_plan = chat(deposit_message, 0, "transport-competing")["plan"]
        self.assertEqual(self.request("GET", "/dashboard")[1], dashboard)
        self.assertEqual(deposit["expected_benefits"]["net_benefit_minor"], 60_000)
        status, result = confirm(deposit, "transport-confirm-deposit")
        self.assertEqual(status, 200, result)
        self.assertEqual(result["dashboard"]["state"]["state_version"], 1)
        self.assertEqual([account["balance_minor"] for account in result["dashboard"]["state"]["accounts"]],
                         [2_000_000, 8_000_000, 5_000_000])
        self.assertEqual(confirm(deposit, "transport-confirm-deposit")[1]["receipt"], result["receipt"])
        status, stale = confirm(competing_plan, "transport-confirm-competing")
        self.assertEqual((status, stale["error"]["code"]), (409, "STALE_STATE"))

        payment = chat("買三千元耳機應用哪張卡？", 1, "transport-payment")["plan"]
        self.assertEqual(payment["actions"][0]["card_id"], "card-a")
        self.assertEqual(payment["expected_benefits"]["cashback_minor"], 6_000)
        self.assertIn("NT$10", " ".join(payment["reasoning"]))
        status, result = confirm(payment, "transport-confirm-payment")
        self.assertEqual(status, 200, result)
        self.assertEqual(confirm(payment, "transport-confirm-payment")[1]["receipt"], result["receipt"])
        refreshed = self.request("GET", "/dashboard")[1]
        self.assertEqual(refreshed, result["dashboard"])
        self.assertEqual(refreshed["state"]["state_version"], 2)
        self.assertEqual(len(refreshed["state"]["transactions"]), 2)
        self.assertEqual(refreshed["summary"], load_example("payment_dashboard")["summary"])
        budget = chat("我還有多少可用預算", 2, "transport-budget")
        self.assertIsNone(budget["plan"])
        self.assertIn("17,000", budget["reply"])

    def test_origin_host_malformed_json_and_preflight(self):
        self.assertEqual(self.request("GET", "/dashboard", headers={"Origin": "https://evil.invalid"})[0], 403)
        self.assertEqual(self.request("GET", "/dashboard", headers={"Host": "evil.invalid"})[0], 403)
        self.assertEqual(self.request("POST", "/agent/chat", "{bad", {"Content-Type": "application/json"})[0], 400)
        self.assertEqual(self.request("GET", "/dashboard?user_id=other")[0], 400)
        status, _, headers = self.request("OPTIONS", "/agent/chat", headers={"Origin": self.origin})
        self.assertEqual(status, 204)
        self.assertEqual(headers["Access-Control-Allow-Origin"], self.origin)


class LambdaTests(unittest.TestCase):
    legacy_sub = "11111111-1111-4111-8111-111111111111"
    new_sub = "22222222-2222-4222-8222-222222222222"

    def setUp(self):
        self.env = patch.dict(os.environ, {
            "JWT_ISSUER": "https://issuer.invalid", "JWT_AUDIENCE": "demo-client",
            "JWT_SUBJECT": self.legacy_sub, "JWT_REQUIRED_SCOPE": "finflow/access", "DEMO_USER_ID": "demo-user",
        })
        self.env.start()
        self.addCleanup(self.env.stop)
        self.cache = patch.object(handler, "_api", fake_api())
        self.cache.start()
        self.addCleanup(self.cache.stop)
        self.event = {"version": "2.0", "rawPath": "/dashboard", "headers": {}, "requestContext": {
            "http": {"method": "GET"}, "authorizer": {"jwt": {"claims": {
                "iss": "https://issuer.invalid", "client_id": "demo-client", "sub": self.legacy_sub,
                "exp": str(int(time.time()) + 300), "token_use": "access", "scope": "openid finflow/access",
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

    def test_cognito_token_use_client_and_scope_are_enforced(self):
        for changes, status in (
            ({"token_use": "id", "aud": "demo-client"}, 401),
            ({"client_id": "other-client", "aud": "demo-client"}, 401),
            ({"aud": "other-resource"}, 401),
            ({"scope": "openid finflow/access-other"}, 403),
            ({"iss": "https://other.invalid"}, 401),
        ):
            with self.subTest(changes=changes), patch.object(handler, "build_api") as factory:
                event = deepcopy(self.event)
                event["requestContext"]["authorizer"]["jwt"]["claims"].update(changes)
                self.assertEqual(handler.lambda_handler(event, None)["statusCode"], status)
                factory.assert_not_called()

    def test_cognito_accounts_have_isolated_snapshots_and_plans(self):
        dashboard = load_example("payment_dashboard")
        legacy_state = dashboard["state"]
        legacy_plan = load_example("confirm")["plan"]
        records = {
            ("demo-user", "STATE#CURRENT"): encode({"payload": payload_size(legacy_state)}),
            ("demo-user", f"PLAN#{legacy_state['demo_epoch']}#{legacy_plan['plan_id']}"):
                encode({"payload": payload_size(legacy_plan)}),
        }
        client = Mock()

        def read(*, Key, **kwargs):
            key = (Key["user_id"]["S"], Key["record_id"]["S"])
            return {"Item": records[key]} if key in records else {}

        def create(*, Item, ConditionExpression, **kwargs):
            key = (Item["user_id"]["S"], Item["record_id"]["S"])
            self.assertEqual(ConditionExpression, "attribute_not_exists(record_id)")
            self.assertNotIn(key, records)
            records[key] = Item

        client.get_item.side_effect = read
        client.put_item.side_effect = create
        with patch.dict(os.environ, {"AUTH_MODE": "jwt", "REPOSITORY_MODE": "dynamodb",
                                     "DYNAMODB_TABLE_NAME": "test-table", "AWS_PROFILE": "",
                                     "AI_MODE": "fallback_demo", "ALLOW_FALLBACK_DEMO": "true"}), patch("boto3.Session") as session:
            session.return_value.client.return_value = client
            api = build_api(financial_mode="module", cloud=True)

        with patch.object(handler, "_api", api):
            legacy = handler.lambda_handler(self.event, None)
            self.assertEqual(legacy["statusCode"], 200)
            self.assertEqual(json.loads(legacy["body"])["state"], legacy_state)
            newcomer = deepcopy(self.event)
            newcomer["requestContext"]["authorizer"]["jwt"]["claims"]["sub"] = self.new_sub
            result = handler.lambda_handler(newcomer, None)
            self.assertEqual(result["statusCode"], 200, result)
            state = json.loads(result["body"])["state"]
            self.assertEqual(state["user"]["user_id"], f"cognito-{self.new_sub}")
            self.assertNotEqual(state["demo_epoch"], legacy_state["demo_epoch"])
            self.assertEqual((state["state_version"], state["transactions"]), (0, []))
            again = handler.lambda_handler(newcomer, None)
            self.assertEqual(json.loads(again["body"])["state"], state)
            self.assertEqual(client.put_item.call_count, 1)
            path = f"/plans/{legacy_plan['plan_id']}"
            self.assertEqual(handler.lambda_handler({**self.event, "rawPath": path}, None)["statusCode"], 200)
            self.assertEqual(handler.lambda_handler({**newcomer, "rawPath": path}, None)["statusCode"], 404)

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
