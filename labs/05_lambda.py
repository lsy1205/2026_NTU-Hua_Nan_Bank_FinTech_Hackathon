"""Invoke the existing lab Lambda without creating or updating AWS resources."""

import argparse
import json
import logging

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

logger = logging.getLogger(__name__)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", nargs="?", default="hello", choices=["hello", "add", "get_item"])
    parser.add_argument("--profile", default="hackathon")
    parser.add_argument("--region", default="us-west-2")
    parser.add_argument("--function-name", default="fintech-lab-function")
    parser.add_argument("--a", type=float, default=50)
    parser.add_argument("--b", type=float, default=20)
    parser.add_argument("--user-id", default="lab-user001")
    parser.add_argument("--record-id", default="ACCOUNT#B")
    args = parser.parse_args()
    event = {"operation": args.operation}
    if args.operation == "add":
        event.update(a=args.a, b=args.b)
    elif args.operation == "get_item":
        event.update(user_id=args.user_id, record_id=args.record_id)
    try:
        payload = json.dumps(event, allow_nan=False).encode("utf-8")
        session = boto3.Session(profile_name=args.profile, region_name=args.region)
        client = session.client(
            "lambda",
            config=Config(connect_timeout=10, read_timeout=70, retries={"total_max_attempts": 1}),
        )
        logger.info("Invoking %s operation=%s region=%s", args.function_name, args.operation, args.region)
        result = client.invoke(
            FunctionName=args.function_name,
            InvocationType="RequestResponse",
            Payload=payload,
        )
        stream = result["Payload"]
        try:
            output = json.loads(stream.read())
        finally:
            stream.close()
        print(json.dumps(output, indent=2, ensure_ascii=False))
        # Invoke success alone does not indicate handler/application success.
        if result.get("FunctionError"):
            logger.error("Lambda runtime reported %s", result["FunctionError"])
            return 1
        if result.get("StatusCode") != 200 or not isinstance(output, dict):
            logger.error("Unexpected Lambda invocation response")
            return 1
        status = output.get("statusCode")
        if not isinstance(status, int) or not 200 <= status < 300:
            logger.error("Handler returned application status=%s", status)
            return 1
        return 0
    except (BotoCoreError, ClientError, ValueError, KeyError, TypeError):
        logger.exception("Lambda lab invocation failed")
        return 1


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    raise SystemExit(main())
