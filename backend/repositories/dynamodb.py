"""Conditional DynamoDB adapter. Construction makes no AWS calls.

All data is stored as bounded JSON payloads, avoiding lossy Decimal conversions.
Tests inject a fake low-level client; this module never creates AWS resources.
"""

import json

from backend.models.contracts import validate
from backend.models.errors import DomainError, unavailable


def encode(item):
    return {key: ({"N": str(value)} if type(value) is int else {"S": value}) for key, value in item.items()}


def payload_size(value):
    text = json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    if len(text.encode("utf-8")) >= 300 * 1024:
        raise DomainError("HISTORY_LIMIT", "Demo 狀態或方案超過大小限制")
    return text


class DynamoRepository:
    def __init__(self, client, table_name, *, initial_state=None):
        if not table_name:
            raise ValueError("DYNAMODB_TABLE_NAME is required")
        self.client = client
        self.table = table_name
        self.initial_state = initial_state

    @staticmethod
    def key(user_id, record_id):
        return encode({"user_id": user_id, "record_id": record_id})

    def _get(self, user_id, record_id):
        try:
            result = self.client.get_item(
                TableName=self.table, Key=self.key(user_id, record_id), ConsistentRead=True
            )
        except Exception:
            raise unavailable() from None
        item = result.get("Item")
        return json.loads(item["payload"]["S"]) if item else None

    def load_state(self, user_id):
        state = self._get(user_id, "STATE#CURRENT")
        if state is not None:
            return state
        state = self.initial_state(user_id) if self.initial_state else None
        if state is None:
            raise unavailable("尚未配置此使用者的合成初始資料")
        validate("FinancialState", state, internal=True)
        if state["user"]["user_id"] != user_id or state["state_version"] != 0 or state["transactions"]:
            raise DomainError("INVALID_MODULE_OUTPUT", "合成初始資料不符合使用者及版本規則", status=500)
        item = encode({"user_id": user_id, "record_id": "STATE#CURRENT", "epoch": state["demo_epoch"],
                       "version": 0, "payload": payload_size(state)})
        try:
            self.client.put_item(TableName=self.table, Item=item, ConditionExpression="attribute_not_exists(record_id)")
            return state
        except Exception as exc:
            if self._error_code(exc) == "ConditionalCheckFailedException":
                existing = self._get(user_id, "STATE#CURRENT")
                if existing is not None:
                    return existing
            raise unavailable("無法建立此使用者的合成初始資料") from None

    def load_plan(self, user_id, epoch, plan_id):
        plan = self._get(user_id, f"PLAN#{epoch}#{plan_id}")
        if plan is None:
            raise DomainError("PLAN_NOT_FOUND", "找不到方案", status=404)
        return plan

    def save_plan(self, user_id, plan):
        validate("FinancialPlan", plan, internal=True)
        if plan["user_id"] != user_id:
            raise DomainError("FORBIDDEN", "無權建立此方案", status=403)
        if plan["status"] != "pending_confirmation" or plan["execution"] is not None:
            raise DomainError("PLAN_NOT_CONFIRMABLE", "只能保存新的待確認方案")
        item = {
            "user_id": user_id, "record_id": f"PLAN#{plan['demo_epoch']}#{plan['plan_id']}",
            "epoch": plan["demo_epoch"], "status": plan["status"], "payload": payload_size(plan),
        }
        try:
            self.client.put_item(TableName=self.table, Item=encode(item), ConditionExpression="attribute_not_exists(record_id)")
        except Exception as exc:
            if self._error_code(exc) == "ConditionalCheckFailedException":
                raise DomainError("CONCURRENT_UPDATE", "方案已存在，不可覆寫") from None
            raise unavailable() from None

    @staticmethod
    def _error_code(exc):
        return getattr(exc, "response", {}).get("Error", {}).get("Code")

    def _transact(self, items):
        try:
            self.client.transact_write_items(TransactItems=items)
        except Exception as exc:
            details = getattr(exc, "response", {})
            conditional = self._error_code(exc) == "ConditionalCheckFailedException" or any(
                reason.get("Code") == "ConditionalCheckFailed"
                for reason in details.get("CancellationReasons", [])
            )
            if conditional:
                raise DomainError("CONCURRENT_UPDATE", "狀態或方案已更新") from None
            raise DomainError("EXECUTION_UNKNOWN", "寫入結果待確認，請使用同一請求識別重試", status=503, retryable=True) from None

    def begin_chat(self, user_id, epoch, request_id, fingerprint):
        record_id = f"CHAT#{epoch}#{request_id}"
        existing = self._get(user_id, record_id)
        if existing is not None:
            if existing["fingerprint"] != fingerprint:
                raise DomainError("REQUEST_ID_REUSED", "同一請求 ID 不可使用不同內容")
            if existing["status"] == "done":
                return existing["response"]
            if existing["status"] == "failed":
                raise DomainError("REQUEST_FAILED", "先前請求失敗，請明確送出新請求", status=503)
            raise DomainError("BUSY", "請求仍在處理", status=429, retryable=True)
        record = {"fingerprint": fingerprint, "status": "pending"}
        try:
            self.client.put_item(
                TableName=self.table,
                Item=encode({"user_id": user_id, "record_id": record_id, "status": "pending", "payload": payload_size(record)}),
                ConditionExpression="attribute_not_exists(record_id)",
            )
        except Exception as exc:
            if self._error_code(exc) == "ConditionalCheckFailedException":
                raise DomainError("BUSY", "請求已由另一執行緒處理", status=429, retryable=True) from None
            raise unavailable() from None
        return None

    def finish_chat(self, user_id, epoch, request_id, response):
        record_id = f"CHAT#{epoch}#{request_id}"
        existing = self._get(user_id, record_id)
        if existing is None:
            raise DomainError("CONCURRENT_UPDATE", "找不到請求記錄")
        record = {**existing, "status": "done", "response": response}
        items = [{"Put": {
            "TableName": self.table,
            "Item": encode({"user_id": user_id, "record_id": record_id, "status": "done", "payload": payload_size(record)}),
            "ConditionExpression": "#s = :pending", "ExpressionAttributeNames": {"#s": "status"},
            "ExpressionAttributeValues": encode({":pending": "pending"}),
        }}]
        plan = response["plan"]
        if plan is not None:
            items.append({"Put": {
                "TableName": self.table,
                "Item": encode({"user_id": user_id, "record_id": f"PLAN#{epoch}#{plan['plan_id']}", "status": plan["status"], "epoch": epoch, "payload": payload_size(plan)}),
                "ConditionExpression": "attribute_not_exists(record_id)",
            }})
        self._transact(items)

    def fail_chat(self, user_id, epoch, request_id):
        existing = self._get(user_id, f"CHAT#{epoch}#{request_id}")
        if not existing or existing["status"] != "pending":
            return
        existing["status"] = "failed"
        try:
            self.client.put_item(
                TableName=self.table,
                Item=encode({"user_id": user_id, "record_id": f"CHAT#{epoch}#{request_id}", "status": "failed", "payload": payload_size(existing)}),
                ConditionExpression="#s = :pending", ExpressionAttributeNames={"#s": "status"},
                ExpressionAttributeValues=encode({":pending": "pending"}),
            )
        except Exception:
            # A failed/unknown cleanup must never overwrite a completed response.
            return

    def execute_plan(self, user_id, epoch, plan_id, expected_version, new_state, executed_plan):
        self._transact([
            {"Put": {
                "TableName": self.table,
                "Item": encode({"user_id": user_id, "record_id": "STATE#CURRENT", "epoch": epoch, "version": new_state["state_version"], "payload": payload_size(new_state)}),
                "ConditionExpression": "#v = :version AND epoch = :epoch",
                "ExpressionAttributeNames": {"#v": "version"},
                "ExpressionAttributeValues": encode({":version": expected_version, ":epoch": epoch}),
            }},
            {"Put": {
                "TableName": self.table,
                "Item": encode({"user_id": user_id, "record_id": f"PLAN#{epoch}#{plan_id}", "epoch": epoch, "status": "executed", "payload": payload_size(executed_plan)}),
                "ConditionExpression": "#s = :pending AND epoch = :epoch",
                "ExpressionAttributeNames": {"#s": "status"},
                "ExpressionAttributeValues": encode({":pending": "pending_confirmation", ":epoch": epoch}),
            }},
        ])

    def cancel_plan(self, user_id, epoch, plan_id):
        plan = self.load_plan(user_id, epoch, plan_id)
        if plan["status"] == "cancelled":
            return plan
        if plan["status"] != "pending_confirmation":
            raise DomainError("PLAN_NOT_CONFIRMABLE", "此方案不能取消")
        plan["status"] = "cancelled"
        try:
            self.client.put_item(
                TableName=self.table,
                Item=encode({"user_id": user_id, "record_id": f"PLAN#{epoch}#{plan_id}", "epoch": epoch, "status": "cancelled", "payload": payload_size(plan)}),
                ConditionExpression="#s = :pending", ExpressionAttributeNames={"#s": "status"},
                ExpressionAttributeValues=encode({":pending": "pending_confirmation"}),
            )
        except Exception as exc:
            if self._error_code(exc) == "ConditionalCheckFailedException":
                latest = self.load_plan(user_id, epoch, plan_id)
                if latest["status"] == "cancelled":
                    return latest
                raise DomainError("CONCURRENT_UPDATE", "方案狀態已更新") from None
            raise unavailable() from None
        return plan
