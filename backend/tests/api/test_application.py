import unittest
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from threading import Barrier
from unittest.mock import patch

from backend.agent.fallback import FallbackAgent
from backend.api.http import HttpAPI, decode_json
from backend.models.contracts import load_example, validate
from backend.models.errors import DomainError
from backend.repositories.memory import MemoryRepository
from backend.services.application import Application
from backend.services.financial_adapter import FixtureFinancialEngine, ModuleFinancialEngine


class ApplicationTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 12, 4, 6, 0, tzinfo=timezone.utc)
        self.repo = MemoryRepository(load_example("dashboard")["state"])
        self.engine = FixtureFinancialEngine()
        self.app = Application(self.repo, self.engine, FallbackAgent(), clock=lambda: self.now)
        self.api = HttpAPI(self.app)

    def call(self, method, path, body=None, key=None, user="demo-user"):
        return self.api.handle(method, path, body, {"Idempotency-Key": key} if key else {}, user_id=user)

    def plan(self, request_id="chat-001", message="提高利息，保留兩萬元生活流動資金", version=0):
        request = {"message": message, "client_request_id": request_id, "expected_state_version": version, "demo_epoch": "demo-001"}
        status, output = self.call("POST", "/agent/chat", request)
        self.assertEqual(status, 200, output)
        validate("ChatResponse", output)
        return output

    def confirm(self, plan, key="confirm-001", **overrides):
        request = {"approved": True, "expected_state_version": plan["base_state_version"], "demo_epoch": plan["demo_epoch"], **overrides}
        return self.call("POST", f"/plans/{plan['plan_id']}/confirm", request, key)

    def test_all_read_routes_match_shared_models(self):
        routes = {"/dashboard": "DashboardResponse", "/accounts": "AccountsResponse", "/virtual-accounts": "VirtualAccountsResponse", "/transactions": "TransactionsResponse", "/benefits": "BenefitsResponse"}
        for route, model in routes.items():
            with self.subTest(route=route):
                status, output = self.call("GET", route)
                self.assertEqual(status, 200)
                validate(model, output)

    def test_full_two_scenario_loop_and_budget_feedback(self):
        initial = self.repo.load_state("demo-user")
        output = self.plan()
        self.assertEqual(self.repo.load_state("demo-user"), initial)
        plan = output["plan"]
        self.assertEqual(plan["status"], "pending_confirmation")
        self.assertEqual(plan["expected_benefits"]["net_benefit_minor"], 60000)
        self.assertEqual(plan["expires_at"], "2026-12-04T06:10:00Z")
        status, deposit = self.confirm(plan)
        self.assertEqual(status, 200, deposit)
        validate("ConfirmResponse", deposit)
        state = deposit["dashboard"]["state"]
        self.assertEqual([a["balance_minor"] for a in state["accounts"]], [2000000, 8000000, 5000000])
        self.assertEqual(state["accounts"][0]["free_transfers_remaining"], 0)
        self.assertEqual(state["state_version"], 1)
        for virtual_id, total in [("virtual-a", 3000000), ("virtual-b", 10000000), ("virtual-c", 2000000)]:
            self.assertEqual(sum(row["allocated_minor"] for row in state["allocations"] if row["virtual_account_id"] == virtual_id), total)
        payment_plan = self.plan("chat-002", "買三千元耳機應用哪張卡？", 1)["plan"]
        status, payment = self.confirm(payment_plan, "confirm-002")
        self.assertEqual(status, 200, payment)
        validate("ConfirmResponse", payment)
        self.assertEqual(payment["dashboard"]["summary"], load_example("payment_dashboard")["summary"])
        self.assertEqual(len(payment["dashboard"]["state"]["transactions"]), 2)
        budget = self.plan("chat-003", "我還有多少可用預算", 2)
        self.assertIsNone(budget["plan"])
        self.assertIn("17,000", budget["reply"])

    def test_same_chat_id_deduplicates_inference_even_after_execution(self):
        with patch.object(self.app.agent, "respond", wraps=self.app.agent.respond) as respond:
            first = self.plan()
            self.confirm(first["plan"])
            again = self.plan()
        self.assertEqual(first, again)
        self.assertEqual(respond.call_count, 1)
        request = {"message": "different", "client_request_id": "chat-001", "expected_state_version": 0, "demo_epoch": "demo-001"}
        status, error = self.call("POST", "/agent/chat", request)
        self.assertEqual(status, 409)
        self.assertEqual(error["error"]["code"], "REQUEST_ID_REUSED")

    def test_module_preserves_full_history_and_limits_transactions_response(self):
        seed = load_example("dashboard")["state"]
        template = load_example("confirm")["dashboard"]["state"]["transactions"][0]
        engine = ModuleFinancialEngine()
        for history_size in (50, 200):
            with self.subTest(history_size=history_size):
                state = {**seed, "transactions": [
                    {**template, "transaction_id": f"tx-history-{index:03}", "created_at": "2026-12-03T06:00:00Z"}
                    for index in range(history_size)
                ]}
                self.repo = MemoryRepository(state)
                self.app.repository, self.app.engine = self.repo, engine
                if history_size == 200:
                    status, result = self.call("POST", "/agent/chat", {
                        "message": "買三千元耳機應用哪張卡？", "expected_state_version": 0,
                        "demo_epoch": state["demo_epoch"], "client_request_id": "chat-full-history",
                    })
                    self.assertEqual((status, result["error"]["code"]), (409, "HISTORY_LIMIT"))
                    self.assertEqual(self.repo.load_state("demo-user"), state)
                    continue
                plan = self.plan()["plan"]
                status, result = self.confirm(plan)
                persisted = self.repo.load_state("demo-user")
                self.assertEqual(status, 200, result)
                self.assertEqual(result["dashboard"]["state"], persisted)
                self.assertEqual(persisted["transactions"][:-1], state["transactions"])
                status, response = self.call("GET", "/transactions")
                self.assertEqual(status, 200, response)
                self.assertEqual(len(response["transactions"]), 50)
                self.assertEqual(response["transactions"][0], persisted["transactions"][-1])
                self.assertEqual(response["transactions"][-1]["transaction_id"], "tx-history-001")

    def test_confirm_replay_after_expiry_and_different_key(self):
        plan = self.plan()["plan"]
        status, first = self.confirm(plan)
        self.assertEqual(status, 200)
        self.now += timedelta(hours=1)
        status, replay = self.confirm(plan)
        self.assertEqual(status, 200)
        self.assertEqual(first["receipt"], replay["receipt"])
        self.assertEqual(len(self.repo.load_state("demo-user")["transactions"]), 1)
        self.assertEqual(self.confirm(plan, "different-key")[0], 409)

    def test_parallel_confirmation_same_key_exactly_once(self):
        plan = self.plan()["plan"]
        barrier = Barrier(2)
        original = self.repo.execute_plan
        def race(*args):
            barrier.wait(timeout=5)
            return original(*args)
        with patch.object(self.repo, "execute_plan", side_effect=race):
            with ThreadPoolExecutor(max_workers=2) as pool:
                results = list(pool.map(lambda _: self.confirm(plan), range(2)))
        self.assertEqual([status for status, _ in results], [200, 200])
        self.assertEqual(results[0][1]["receipt"], results[1][1]["receipt"])
        self.assertEqual(self.repo.load_state("demo-user")["state_version"], 1)

    def test_parallel_distinct_plans_have_one_winner(self):
        plans = [self.plan(f"chat-{i}")["plan"] for i in range(2)]
        barrier = Barrier(2)
        original = self.repo.execute_plan
        def race(*args):
            barrier.wait(timeout=5)
            return original(*args)
        with patch.object(self.repo, "execute_plan", side_effect=race), ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda pair: self.confirm(pair[1], f"confirm-{pair[0]}"), enumerate(plans)))
        self.assertEqual(sorted(status for status, _ in results), [200, 409])
        self.assertEqual(len(self.repo.load_state("demo-user")["transactions"]), 1)

    def test_expired_stale_cancel_and_explicit_approval(self):
        plan = self.plan()["plan"]
        for approval in (False, "true", 1, None):
            self.assertEqual(self.confirm(plan, approved=approval)[0], 400)
        self.assertEqual(self.confirm(plan, key=None)[0], 400)
        self.assertEqual(self.confirm(plan, expected_state_version=0.0)[0], 400)
        self.assertEqual(self.confirm(plan, expected_state_version=1)[0], 409)
        self.now += timedelta(minutes=10)
        status, expired = self.call("GET", f"/plans/{plan['plan_id']}")
        self.assertEqual(expired["status"], "expired")
        self.assertEqual(self.confirm(plan)[0], 410)
        self.assertEqual(self.call("POST", f"/plans/{plan['plan_id']}/cancel", {})[0], 410)
        self.assertEqual(self.repo.load_state("demo-user")["state_version"], 0)

    def test_cancel_idempotent_and_confirm_rejected(self):
        plan = self.plan()["plan"]
        route = f"/plans/{plan['plan_id']}/cancel"
        self.assertEqual(self.call("POST", route, {})[1]["status"], "cancelled")
        self.assertEqual(self.call("POST", route, {})[0], 200)
        self.assertEqual(self.confirm(plan)[0], 409)

    def test_confirm_cancel_race_has_one_winner(self):
        plan = self.plan()["plan"]
        barrier = Barrier(2)
        commit, cancel = self.repo.execute_plan, self.repo.cancel_plan
        def race_commit(*args):
            barrier.wait(timeout=5)
            return commit(*args)
        def race_cancel(*args):
            barrier.wait(timeout=5)
            return cancel(*args)
        with patch.object(self.repo, "execute_plan", side_effect=race_commit), patch.object(self.repo, "cancel_plan", side_effect=race_cancel):
            with ThreadPoolExecutor(max_workers=2) as pool:
                execution = pool.submit(self.confirm, plan)
                cancellation = pool.submit(self.call, "POST", f"/plans/{plan['plan_id']}/cancel", {})
                results = [execution.result(), cancellation.result()]
        self.assertEqual(sorted(status for status, _ in results), [200, 409])
        stored = self.repo.load_plan("demo-user", "demo-001", plan["plan_id"])
        state = self.repo.load_state("demo-user")
        self.assertEqual(state["state_version"], 1 if stored["status"] == "executed" else 0)
        self.assertEqual(len(state["transactions"]), state["state_version"])

    def test_failure_before_commit_leaves_state_unchanged(self):
        plan = self.plan()["plan"]
        before = self.repo.load_state("demo-user")
        with patch.object(self.engine, "apply_actions", side_effect=DomainError("INSUFFICIENT_FUNDS", "mock failure")):
            self.assertEqual(self.confirm(plan)[0], 409)
        self.assertEqual(self.repo.load_state("demo-user"), before)

    def test_commit_timeout_recovers_receipt_without_second_write(self):
        plan = self.plan()["plan"]
        commit = self.repo.execute_plan
        def lost_reply(*args):
            commit(*args)
            raise DomainError("EXECUTION_UNKNOWN", "mock timeout", status=503)
        with patch.object(self.repo, "execute_plan", side_effect=lost_reply) as write:
            status, result = self.confirm(plan)
        self.assertEqual(status, 200, result)
        self.assertEqual(write.call_count, 1)
        self.assertEqual(len(self.repo.load_state("demo-user")["transactions"]), 1)

    def test_unknown_commit_without_receipt_is_not_assumed_failed(self):
        plan = self.plan()["plan"]
        with patch.object(self.repo, "execute_plan", side_effect=DomainError("EXECUTION_UNKNOWN", "unknown", status=503)):
            status, result = self.confirm(plan)
        self.assertEqual(status, 503)
        self.assertEqual(result["error"]["code"], "EXECUTION_UNKNOWN")
        self.assertEqual(self.repo.load_plan("demo-user", "demo-001", plan["plan_id"])["status"], "pending_confirmation")
        self.assertEqual(self.confirm(plan)[0], 200)

    def test_auth_and_request_validation_precede_agent(self):
        with patch.object(self.app.agent, "respond") as respond:
            self.assertEqual(self.call("GET", "/dashboard", user=None)[0], 401)
            self.assertEqual(self.call("GET", "/dashboard", user="other-user")[0], 403)
            self.assertEqual(self.call("POST", "/agent/chat", {"user_id": "other-user"})[0], 400)
        respond.assert_not_called()
        for raw in ('{"a":1,"a":2}', '{"a":NaN}', '{bad'):
            with self.assertRaises(DomainError):
                decode_json(raw)

    def test_fixture_fails_closed_on_arbitrary_requests_and_changed_state(self):
        output = self.plan(message="提高利息，保留兩萬元生活流動資金，另外轉走四十萬")
        self.assertIsNone(output["plan"])
        plan = self.plan("chat-real")["plan"]
        self.repo._state["accounts"][0]["balance_minor"] -= 1
        self.assertEqual(self.confirm(plan)[0], 409)
        self.assertEqual(self.repo.load_state("demo-user")["transactions"], [])

    def test_output_failure_is_sanitized(self):
        with patch.object(self.repo, "load_state", side_effect=RuntimeError("private secret detail")):
            status, output = self.call("GET", "/dashboard")
        self.assertEqual(status, 500)
        self.assertNotIn("private", str(output))

    def test_stale_second_plan_and_reset_epoch_are_rejected(self):
        first, second = self.plan("first")["plan"], self.plan("second")["plan"]
        self.confirm(first)
        self.assertEqual(self.confirm(second)[1]["error"]["code"], "STALE_STATE")
        self.repo._state["demo_epoch"] = "demo-reset"
        self.assertEqual(self.confirm(second)[1]["error"]["code"], "DEMO_RESET")

    def test_invalid_engine_output_is_rejected_before_commit(self):
        plan = self.plan()["plan"]
        original = self.engine.apply_actions
        def missing_history(*args):
            output = original(*args)
            output["new_state"]["transactions"] = []
            return output
        with patch.object(self.engine, "apply_actions", side_effect=missing_history):
            self.assertEqual(self.confirm(plan)[0], 500)
        self.assertEqual(self.repo.load_state("demo-user")["state_version"], 0)


if __name__ == "__main__":
    unittest.main()
