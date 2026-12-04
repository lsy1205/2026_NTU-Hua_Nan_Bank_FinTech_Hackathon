"""Offline tests: all AWS access is replaced with mocks."""

import importlib.util
import io
import json
import os
import unittest
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

from botocore.exceptions import ClientError, NoCredentialsError

import lambda_function as handler

spec = importlib.util.spec_from_file_location(
    "lambda_invoker", Path(__file__).resolve().parents[2] / "labs" / "05_lambda.py"
)
invoker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(invoker)


class HandlerTests(unittest.TestCase):
    def setUp(self):
        self.resource_patch = patch.object(handler.boto3, "resource")
        self.resource = self.resource_patch.start()
        self.addCleanup(self.resource_patch.stop)
        self.env_patch = patch.dict(os.environ, {"DYNAMODB_TABLE_NAME": "mock-lab-table"})
        self.env_patch.start()
        self.addCleanup(self.env_patch.stop)

    def test_hello_and_add_do_not_access_aws(self):
        self.assertEqual(handler.lambda_handler({}, None)["statusCode"], 200)
        result = handler.lambda_handler({"operation": "add", "a": 50, "b": 20}, None)
        self.assertEqual(json.loads(result["body"])["result"], 70)
        self.resource.assert_not_called()

    def test_invalid_inputs(self):
        events = [None, [], {"operation": "unknown"}, {"operation": "get_item"}]
        events += [{"operation": "add", "a": a, "b": 1} for a in [None, True, "2", float("nan"), float("inf")]]
        events += [{"operation": "add", "a": 1e308, "b": 1e308}]
        for event in events:
            with self.subTest(event=event):
                self.assertEqual(handler.lambda_handler(event, None)["statusCode"], 400)
        self.resource.assert_not_called()

    def test_read_keys_and_nested_decimals(self):
        table = self.resource.return_value.Table.return_value
        table.get_item.return_value = {"Item": {
            "user_id": "lab-user001", "record_id": "ACCOUNT#B",
            "count": Decimal("3"), "nested": [Decimal("12.3401")],
        }}
        result = handler.lambda_handler(
            {"operation": "get_item", "user_id": "lab-user001", "record_id": "ACCOUNT#B"}, None
        )
        self.assertEqual(result["statusCode"], 200)
        self.assertEqual(json.loads(result["body"])["item"]["nested"], ["12.3401"])
        self.assertEqual(json.loads(result["body"])["item"]["count"], 3)
        self.resource.assert_called_once_with("dynamodb")
        self.resource.return_value.Table.assert_called_once_with("mock-lab-table")
        table.get_item.assert_called_once_with(
            Key={"user_id": "lab-user001", "record_id": "ACCOUNT#B"}, ConsistentRead=True
        )
        self.assertEqual([call[0] for call in table.method_calls], ["get_item"])

    def test_missing_item_and_sdk_failure(self):
        event = {"operation": "get_item", "user_id": "lab-user001", "record_id": "ACCOUNT#B"}
        table = self.resource.return_value.Table.return_value
        table.get_item.return_value = {}
        self.assertEqual(handler.lambda_handler(event, None)["statusCode"], 404)
        table.get_item.side_effect = ClientError(
            {"Error": {"Code": "AccessDeniedException", "Message": "mock-only-detail"}}, "GetItem"
        )
        with self.assertLogs(handler.logger, level="ERROR"):
            result = handler.lambda_handler(event, None)
        self.assertEqual(result["statusCode"], 502)
        self.assertNotIn("mock-only-detail", result["body"])

    def test_missing_environment_and_unexpected_exception(self):
        event = {"operation": "get_item", "user_id": "lab-user001", "record_id": "ACCOUNT#B"}
        with patch.dict(os.environ, {}, clear=True), self.assertLogs(handler.logger, level="ERROR"):
            self.assertEqual(handler.lambda_handler(event, None)["statusCode"], 500)
        self.resource.assert_not_called()
        self.resource.side_effect = RuntimeError("mock-only-detail")
        with self.assertLogs(handler.logger, level="ERROR"):
            result = handler.lambda_handler(event, None)
        self.assertEqual(result["statusCode"], 500)
        self.assertNotIn("mock-only-detail", result["body"])


class InvokerTests(unittest.TestCase):
    def test_success_runtime_error_application_error_and_bad_json(self):
        cases = [
            ({"statusCode": 200, "body": "{}"}, {}, 0),
            ({"errorMessage": "mock failure"}, {"FunctionError": "Unhandled"}, 1),
            ({"statusCode": 404, "body": "{}"}, {}, 1),
            ("invalid-json", {}, 1),
        ]
        for output, metadata, expected in cases:
            with self.subTest(output=output), patch.object(invoker.boto3, "Session") as session:
                payload = io.BytesIO((output if isinstance(output, str) else json.dumps(output)).encode())
                session.return_value.client.return_value.invoke.return_value = {
                    "StatusCode": 200, "Payload": payload, **metadata,
                }
                with patch("sys.argv", ["05_lambda.py", "add", "--a", "50", "--b", "20"]), patch("sys.stdout", new_callable=io.StringIO), patch.object(invoker, "logger"):
                    self.assertEqual(invoker.main(), expected)
                self.assertTrue(payload.closed)
                session.assert_called_once_with(profile_name="hackathon", region_name="us-west-2")
                kwargs = session.return_value.client.return_value.invoke.call_args.kwargs
                self.assertEqual(kwargs["FunctionName"], "fintech-lab-function")
                self.assertEqual(json.loads(kwargs["Payload"]), {"operation": "add", "a": 50, "b": 20})

    def test_missing_credentials(self):
        with patch.object(invoker.boto3, "Session", side_effect=NoCredentialsError()), patch("sys.argv", ["05_lambda.py"]), patch.object(invoker, "logger"):
            self.assertEqual(invoker.main(), 1)


if __name__ == "__main__":
    unittest.main()
