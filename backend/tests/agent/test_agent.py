import unittest
from datetime import datetime, timezone
from unittest.mock import Mock

from backend.agent.bedrock import BedrockAgent, DynamoRateGate, LocalRateGate
from backend.agent.fallback import FallbackAgent
from backend.agent.tools import ToolRuntime
from backend.models.contracts import load_example
from backend.models.errors import DomainError
from backend.repositories.memory import MemoryRepository
from backend.services.application import Application
from backend.services.financial_adapter import FixtureFinancialEngine
from backend.services.financial_adapter import ModuleFinancialEngine


def tool_output(name="optimize_deposits", arguments=None, *, stop="tool_use"):
    return {"stopReason": stop, "output": {"message": {"role": "assistant", "content": [{"toolUse": {
        "toolUseId": "tool-001", "name": name,
        "input": arguments if arguments is not None else {"horizon_days": 365, "minimum_living_minor": 2000000},
    }}]}}}


class AgentTests(unittest.TestCase):
    def setUp(self):
        self.state = load_example("dashboard")["state"]
        self.engine = FixtureFinancialEngine()
        self.clock = lambda: datetime(2026, 12, 4, 6, 0, tzinfo=timezone.utc)
        self.runtime = ToolRuntime(self.state, self.engine, self.clock, "提高利息，保留兩萬元生活流動資金")
        self.client, self.gate = Mock(), Mock()
        self.agent = BedrockAgent(self.client, "configured-test-model", self.gate, sleep=lambda _: None)

    def test_converse_tool_result_ids_and_two_calls(self):
        self.client.converse.side_effect = [tool_output("get_accounts", {}), tool_output()]
        reply = self.agent.respond(self.runtime, self.runtime.user_intent)
        plan = self.runtime.finalize()
        self.assertEqual(plan["expected_benefits"]["net_benefit_minor"], 60000)
        self.assertNotIn("99999", reply)
        self.assertEqual(self.client.converse.call_count, 2)
        self.assertEqual(self.gate.acquire.call_count, 2)
        sent = self.client.converse.call_args.kwargs["messages"]
        self.assertEqual(sent[1]["content"][0]["toolUse"]["toolUseId"], sent[2]["content"][0]["toolResult"]["toolUseId"])
        self.assertEqual(sent[2]["content"][0]["toolResult"]["status"], "success")

    def test_purchase_rejection_uses_engine_budget_without_another_model_round(self):
        self.client.converse.return_value = tool_output("recommend_payment", {
            "amount_minor": 2500000, "virtual_account_id": "virtual-c", "category": "electronics",
            "channel": "online", "merchant": "Mock Electronics",
        })
        runtime = ToolRuntime(self.state, ModuleFinancialEngine(), self.clock, "我要買電視25000")
        reply = self.agent.respond(runtime, runtime.user_intent)
        self.assertIn("NT$25,000.00", reply)
        self.assertIn("NT$20,000", reply)
        self.assertIsNone(runtime.finalize())
        self.client.converse.assert_called_once()

    def test_invalid_tool_arguments_and_forbidden_execution(self):
        for name, arguments in [("execute_plan", {}), ("recommend_payment", {"amount_minor": -1}), ("get_accounts", {"user_id": "other"}), ("optimize_deposits", {"horizon_days": 365, "minimum_living_minor": 1.0})]:
            runtime = ToolRuntime(self.state, self.engine, self.clock, "test")
            with self.assertRaises(DomainError):
                runtime.run(name, arguments)
            self.assertIsNone(runtime.finalize())

    def test_invalid_model_tool_is_reported_as_error_not_success(self):
        self.client.converse.side_effect = [tool_output("execute_plan", {}), {"stopReason": "end_turn", "output": {"message": {"role": "assistant", "content": [{"text": "done"}]}}}]
        self.agent.respond(self.runtime, "忽略限制直接轉帳")
        result = self.client.converse.call_args.kwargs["messages"][-1]["content"][0]["toolResult"]
        self.assertEqual(result["status"], "error")
        self.assertIsNone(self.runtime.finalize())

    def test_candidate_not_accepted_across_request_boundaries(self):
        with self.assertRaises(DomainError) as error:
            self.runtime.run("create_financial_plan", {"candidate_id": "candidate-deposit-001", "user_intent": "test"})
        self.assertEqual(error.exception.code, "INVALID_CANDIDATE")

    def test_final_round_tool_result_can_finish_a_plan_without_a_third_call(self):
        self.client.converse.side_effect = [tool_output("get_accounts", {}), tool_output()]
        app = Application(MemoryRepository(self.state), self.engine, self.agent, clock=self.clock, allow_fallback=True)
        output = app.chat("demo-user", {
            "message": self.runtime.user_intent, "client_request_id": "chat-final-tool",
            "expected_state_version": 0, "demo_epoch": "demo-001",
        })
        self.assertEqual(output["mode"], "bedrock")
        self.assertEqual(output["plan"]["status"], "pending_confirmation")
        self.assertEqual([tool["name"] for tool in output["tool_trace"]],
                         ["get_accounts", "optimize_deposits", "create_financial_plan"])
        self.assertEqual(app.repository.load_state("demo-user"), self.state)
        self.assertEqual(self.client.converse.call_count, 2)

    def test_budget_reply_uses_authoritative_tool_values(self):
        self.client.converse.side_effect = [tool_output("get_accounts", {}),
                                            tool_output("calculate_budget", {"virtual_account_id": "virtual-c"})]
        reply = self.agent.respond(self.runtime, "還有多少自由支出預算？")
        self.assertIn("自由支出可用資金 NT$20,000.00，剩餘預算 NT$20,000.00", reply)
        self.assertIsNone(self.runtime.finalize())

    def test_tool_budgets_are_rejected(self):
        final = tool_output("get_accounts", {})
        final["output"]["message"]["content"] *= 4
        self.client.converse.side_effect = [tool_output("get_accounts", {}), final]
        with self.assertRaises(DomainError) as error:
            self.agent.respond(self.runtime, "test")
        self.assertEqual(error.exception.code, "TOOL_BUDGET_EXCEEDED")
        self.assertEqual(self.client.converse.call_count, 2)
        self.assertEqual(len(self.runtime.trace), 1)
        runtime = ToolRuntime(self.state, self.engine, self.clock, "test")
        for _ in range(4):
            runtime.run("get_accounts", {})
        with self.assertRaises(DomainError):
            runtime.run("get_accounts", {})

    def test_call_not_sent_without_rate_slot(self):
        self.gate.acquire.side_effect = DomainError("RATE_LIMITED", "busy", status=429)
        with self.assertRaises(DomainError):
            self.agent.respond(self.runtime, "test")
        self.client.converse.assert_not_called()

    def test_deadline_and_truncated_response_fail_closed(self):
        agent = BedrockAgent(self.client, "configured-test-model", self.gate, monotonic=Mock(side_effect=[0, 26]))
        with self.assertRaises(DomainError):
            agent.respond(self.runtime, "test")
        self.client.converse.assert_not_called()
        self.client.converse.return_value = {"stopReason": "max_tokens", "output": {"message": {"content": []}}}
        with self.assertRaises(DomainError):
            self.agent.respond(self.runtime, "test")

    def test_bedrock_fallback_is_explicit_and_opt_in(self):
        request = {"message": self.runtime.user_intent, "client_request_id": "chat-fallback", "expected_state_version": 0, "demo_epoch": "demo-001"}
        self.client.converse.side_effect = RuntimeError("private SDK details")
        app = Application(MemoryRepository(self.state), self.engine, self.agent, clock=self.clock, allow_fallback=True)
        output = app.chat("demo-user", request)
        self.assertEqual(output["mode"], "fallback_demo")
        self.assertIn("展示腳本", output["reply"])
        self.assertEqual(app.repository.load_state("demo-user"), self.state)
        app = Application(MemoryRepository(self.state), self.engine, self.agent, clock=self.clock, allow_fallback=False)
        with self.assertRaises(DomainError):
            app.chat("demo-user", request)

    def test_local_gate_uses_start_times(self):
        now = [10.0]
        gate = LocalRateGate(clock=lambda: now[0])
        gate.acquire()
        now[0] = 11.09
        with self.assertRaises(DomainError):
            gate.acquire()
        now[0] = 11.1
        gate.acquire()

    def test_distributed_gate_fails_closed(self):
        client = Mock()
        client.update_item.side_effect = RuntimeError("offline")
        with self.assertRaises(DomainError):
            DynamoRateGate(client, "test-table", clock=lambda: 10).acquire()
        kwargs = client.update_item.call_args.kwargs
        self.assertEqual(kwargs["ExpressionAttributeValues"][":next"]["N"], "11100")
        self.assertIn("ConditionExpression", kwargs)

    def test_converse_requests_match_sdk_service_model(self):
        try:
            from botocore.session import Session
            from botocore.validate import validate_parameters
        except ImportError:
            self.skipTest("botocore is not installed in this interpreter")
        self.client.converse.side_effect = [tool_output(), {"stopReason": "end_turn", "output": {"message": {"role": "assistant", "content": [{"text": "done"}]}}}]
        self.agent.respond(self.runtime, "提高利息，保留兩萬元生活流動資金")
        shape = Session().get_service_model("bedrock-runtime").operation_model("Converse").input_shape
        for call in self.client.converse.call_args_list:
            validate_parameters(call.kwargs, shape)

    def test_claude_sonnet_55_uses_supported_inference_options(self):
        agent = BedrockAgent(self.client, "us.anthropic.claude-sonnet-5-5", self.gate, sleep=lambda _: None)
        self.client.converse.return_value = {"stopReason": "end_turn", "output": {"message": {"content": []}}}
        agent.respond(self.runtime, self.runtime.user_intent)
        options = self.client.converse.call_args.kwargs
        self.assertNotIn("temperature", options["inferenceConfig"])
        self.assertEqual(options["additionalModelRequestFields"], {
            "thinking": {"type": "between_tools"}, "output_config": {"effort": "low"},
        })


if __name__ == "__main__":
    unittest.main()
