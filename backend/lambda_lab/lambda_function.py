"""Minimal lab handler for direct invocation and read-only Mock Data lookup."""

import json
import logging
import math
import os
from decimal import Decimal

import boto3
from botocore.exceptions import BotoCoreError, ClientError

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)


def decimal_default(value):
    """Keep integer Decimals numeric and fractional Decimals exact as strings."""
    if isinstance(value, Decimal):
        if not value.is_finite():
            raise ValueError("Non-finite Decimal is not supported")
        return int(value) if value == value.to_integral_value() else str(value)
    raise TypeError(f"Cannot serialize {type(value).__name__}")


def response(status_code, body):
    return {
        "statusCode": status_code,
        "headers": {"Content-Type": "application/json; charset=utf-8"},
        "body": json.dumps(body, default=decimal_default, ensure_ascii=False, allow_nan=False),
    }


def lambda_handler(event, context):
    request_id = getattr(context, "aws_request_id", "local")
    logger.info("Lab invocation request_id=%s", request_id)
    try:
        if not isinstance(event, dict):
            return response(400, {"error": "Event must be a JSON object"})
        operation = event.get("operation", "hello")
        if operation == "hello":
            return response(200, {"message": "Hello from AWS Lambda", "mock": True})
        if operation == "add":
            a, b = event.get("a"), event.get("b")
            for value in (a, b):
                if (
                    isinstance(value, bool)
                    or not isinstance(value, (int, float))
                    or (isinstance(value, float) and not math.isfinite(value))
                ):
                    return response(400, {"error": "a and b must be finite numbers"})
            result = a + b
            if isinstance(result, float) and not math.isfinite(result):
                return response(400, {"error": "Addition result is not finite"})
            return response(200, {"result": result})
        if operation == "get_item":
            keys = {key: event.get(key) for key in ("user_id", "record_id")}
            if any(not isinstance(value, str) or not value.strip() for value in keys.values()):
                return response(400, {"error": "user_id and record_id must be non-empty strings"})
            table_name = os.environ.get("DYNAMODB_TABLE_NAME", "").strip()
            if not table_name:
                logger.error("Missing DYNAMODB_TABLE_NAME request_id=%s", request_id)
                return response(500, {"error": "DYNAMODB_TABLE_NAME is not configured"})
            # Region and temporary credentials come from the Lambda Execution Role.
            table = boto3.resource("dynamodb").Table(table_name)
            item = table.get_item(Key=keys, ConsistentRead=True).get("Item")
            if item is None:
                return response(404, {"error": "Mock item not found"})
            return response(200, {"item": item})
        return response(400, {"error": "operation must be hello, add, or get_item"})
    except (ClientError, BotoCoreError):
        logger.exception("AWS SDK failure request_id=%s", request_id)
        return response(502, {"error": "AWS service request failed", "request_id": request_id})
    except Exception:
        logger.exception("Unexpected lab failure request_id=%s", request_id)
        return response(500, {"error": "Internal lab error", "request_id": request_id})
