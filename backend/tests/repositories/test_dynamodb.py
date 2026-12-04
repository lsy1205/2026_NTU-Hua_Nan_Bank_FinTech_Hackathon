import json
import unittest
from copy import deepcopy
from unittest.mock import Mock

from backend.agent.bedrock import DynamoRateGate
from backend.models.contracts import load_example
from backend.models.errors import DomainError
from backend.repositories.dynamodb import DynamoRepository, encode, payload_size
from backend.repositories.memory import MemoryRepository


class SDKError(Exception):
    def __init__(self, code, reasons=None):
        self.response = {"Error": {"Code": code}, "CancellationReasons": reasons or []}


class DynamoTests(unittest.TestCase):
    def setUp(self):
        self.client = Mock()
        self.repo = DynamoRepository(self.client, "mock-test-table")

    def test_read_is_strongly_consistent_and_numbers_remain_exact(self):
        state = load_example("dashboard")["state"]
        self.client.get_item.return_value = {"Item": {"payload": {"S": json.dumps(state)}}}
        self.assertEqual(self.repo.load_state("demo-user"), state)
        self.assertEqual(type(self.repo.load_state("demo-user")["accounts"][0]["balance_minor"]), int)
        self.assertTrue(self.client.get_item.call_args.kwargs["ConsistentRead"])

    def test_missing_state_does_not_auto_seed(self):
        self.client.get_item.return_value = {}
        with self.assertRaises(DomainError) as error:
            self.repo.load_state("demo-user")
        self.assertEqual(error.exception.status, 503)
        self.client.put_item.assert_not_called()

    def test_concurrent_first_access_returns_existing_state(self):
        initial = load_example("dashboard")["state"]
        winner = {**initial, "demo_epoch": "demo-created-by-other-request"}
        repo = DynamoRepository(self.client, "mock-test-table", initial_state=lambda _: initial)
        self.client.get_item.side_effect = [{}, {"Item": {"payload": {"S": json.dumps(winner)}}}]
        self.client.put_item.side_effect = SDKError("ConditionalCheckFailedException")
        self.assertEqual(repo.load_state("demo-user"), winner)
        self.client.put_item.assert_called_once()

    def test_atomic_commit_is_two_distinct_conditioned_puts(self):
        result = load_example("confirm")
        self.repo.execute_plan("demo-user", "demo-001", result["plan"]["plan_id"], 0, result["dashboard"]["state"], result["plan"])
        actions = self.client.transact_write_items.call_args.kwargs["TransactItems"]
        self.assertEqual(len(actions), 2)
        keys = [action["Put"]["Item"]["record_id"]["S"] for action in actions]
        self.assertEqual(len(set(keys)), 2)
        self.assertTrue(all("ConditionExpression" in action["Put"] for action in actions))
        self.assertEqual(actions[0]["Put"]["ExpressionAttributeValues"][":version"], {"N": "0"})
        self.assertIn("pending_confirmation", str(actions[1]))
        self.client.put_item.assert_not_called()

    def test_transaction_conditional_failure_vs_unknown_commit(self):
        result = load_example("confirm")
        args = ("demo-user", "demo-001", result["plan"]["plan_id"], 0, result["dashboard"]["state"], result["plan"])
        self.client.transact_write_items.side_effect = SDKError("TransactionCanceledException", [{"Code": "ConditionalCheckFailed"}])
        with self.assertRaises(DomainError) as error:
            self.repo.execute_plan(*args)
        self.assertEqual(error.exception.code, "CONCURRENT_UPDATE")
        self.client.transact_write_items.side_effect = TimeoutError("private endpoint detail")
        with self.assertRaises(DomainError) as error:
            self.repo.execute_plan(*args)
        self.assertEqual(error.exception.code, "EXECUTION_UNKNOWN")
        self.assertNotIn("private", error.exception.message)

    def test_chat_claim_and_cached_response(self):
        self.client.get_item.return_value = {}
        self.assertIsNone(self.repo.begin_chat("demo-user", "demo-001", "request-001", "hash"))
        self.assertEqual(self.client.put_item.call_args.kwargs["ConditionExpression"], "attribute_not_exists(record_id)")
        cached = {"fingerprint": "hash", "status": "done", "response": load_example("chat")}
        self.client.get_item.return_value = {"Item": {"payload": {"S": json.dumps(cached)}}}
        self.assertEqual(self.repo.begin_chat("demo-user", "demo-001", "request-001", "hash"), cached["response"])
        with self.assertRaises(DomainError) as error:
            self.repo.begin_chat("demo-user", "demo-001", "request-001", "different")
        self.assertEqual(error.exception.code, "REQUEST_ID_REUSED")

    def test_chat_response_and_plan_are_saved_atomically(self):
        self.client.get_item.return_value = {"Item": {"payload": {"S": json.dumps({"fingerprint": "hash", "status": "pending"})}}}
        self.repo.finish_chat("demo-user", "demo-001", "request-001", load_example("chat"))
        items = self.client.transact_write_items.call_args.kwargs["TransactItems"]
        self.assertEqual(len(items), 2)
        self.assertIn("CHAT#", str(items[0]))
        self.assertIn("PLAN#", str(items[1]))

    def test_cleanup_never_overwrites_completed_chat(self):
        self.client.get_item.return_value = {"Item": {"payload": {"S": '{"status":"done"}'}}}
        self.repo.fail_chat("demo-user", "demo-001", "request-001")
        self.client.put_item.assert_not_called()

    def test_cancel_is_conditional_and_repeated_cancel_is_success(self):
        plan = load_example("plan")
        self.client.get_item.return_value = {"Item": {"payload": {"S": json.dumps(plan)}}}
        result = self.repo.cancel_plan("demo-user", "demo-001", plan["plan_id"])
        self.assertEqual(result["status"], "cancelled")
        self.assertIn("ConditionExpression", self.client.put_item.call_args.kwargs)
        result["status"] = "cancelled"
        self.client.get_item.return_value = {"Item": {"payload": {"S": json.dumps(result)}}}
        self.client.put_item.reset_mock()
        self.assertEqual(self.repo.cancel_plan("demo-user", "demo-001", plan["plan_id"])["status"], "cancelled")
        self.client.put_item.assert_not_called()

    def test_size_guard_and_distributed_gate_busy(self):
        with self.assertRaises(DomainError):
            payload_size({"value": "x" * (300 * 1024)})
        self.client.update_item.side_effect = SDKError("ConditionalCheckFailedException")
        with self.assertRaises(DomainError) as error:
            DynamoRateGate(self.client, "mock-test-table").acquire()
        self.assertEqual(error.exception.status, 429)

    def test_independent_plan_save_is_immutable_in_both_adapters(self):
        plan = load_example("plan")
        memory = MemoryRepository(load_example("dashboard")["state"])
        memory.save_plan("demo-user", plan)
        with self.assertRaises(DomainError):
            memory.save_plan("demo-user", plan)
        self.assertEqual(memory.load_state("demo-user")["state_version"], 0)
        self.repo.save_plan("demo-user", plan)
        self.assertEqual(self.client.put_item.call_args.kwargs["ConditionExpression"], "attribute_not_exists(record_id)")
        self.client.put_item.side_effect = SDKError("ConditionalCheckFailedException")
        with self.assertRaises(DomainError) as error:
            self.repo.save_plan("demo-user", plan)
        self.assertEqual(error.exception.code, "CONCURRENT_UPDATE")

    def test_sdk_request_shapes_when_botocore_is_available(self):
        try:
            from botocore.session import Session
            from botocore.validate import validate_parameters
        except ImportError:
            self.skipTest("botocore is not installed in this interpreter")
        # Service models validate SDK request shapes without clients/credentials/network.
        model = Session().get_service_model("dynamodb")
        calls = []
        self.client.get_item.return_value = {}
        self.repo.begin_chat("demo-user", "demo-001", "request-001", "hash")
        result = load_example("confirm")
        self.repo.execute_plan("demo-user", "demo-001", result["plan"]["plan_id"], 0, result["dashboard"]["state"], result["plan"])
        DynamoRateGate(self.client, "mock-test-table").acquire()
        operations = {"get_item": "GetItem", "put_item": "PutItem", "transact_write_items": "TransactWriteItems", "update_item": "UpdateItem"}
        for call in self.client.method_calls:
            validate_parameters(call.kwargs, model.operation_model(operations[call[0]]).input_shape)


if __name__ == "__main__":
    unittest.main()
