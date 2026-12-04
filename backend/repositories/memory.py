"""Thread-safe local repository with CAS and durable-in-session receipts."""

from copy import deepcopy
from threading import RLock

from backend.models.contracts import validate
from backend.models.errors import DomainError


class MemoryRepository:
    def __init__(self, state):
        self._lock = RLock()
        self._state = deepcopy(state)
        self._plans = {}
        self._chats = {}

    def load_state(self, user_id):
        with self._lock:
            if user_id != self._state["user"]["user_id"]:
                raise DomainError("FORBIDDEN", "無權存取此使用者", status=403)
            return deepcopy(self._state)

    def load_plan(self, user_id, epoch, plan_id):
        with self._lock:
            plan = self._plans.get((user_id, epoch, plan_id))
            if plan is None:
                raise DomainError("PLAN_NOT_FOUND", "找不到方案", status=404)
            return deepcopy(plan)

    def save_plan(self, user_id, plan):
        """Persist an independent pending proposal; chat uses atomic finish_chat."""
        validate("FinancialPlan", plan, internal=True)
        with self._lock:
            self.load_state(user_id)
            if plan["user_id"] != user_id:
                raise DomainError("FORBIDDEN", "無權建立此方案", status=403)
            if plan["status"] != "pending_confirmation" or plan["execution"] is not None:
                raise DomainError("PLAN_NOT_CONFIRMABLE", "只能保存新的待確認方案")
            key = (user_id, plan["demo_epoch"], plan["plan_id"])
            if key in self._plans:
                raise DomainError("CONCURRENT_UPDATE", "方案已存在，不可覆寫")
            self._plans[key] = deepcopy(plan)

    def begin_chat(self, user_id, epoch, request_id, fingerprint):
        with self._lock:
            key = (user_id, epoch, request_id)
            record = self._chats.get(key)
            if record:
                if record["fingerprint"] != fingerprint:
                    raise DomainError("REQUEST_ID_REUSED", "同一請求 ID 不可使用不同內容")
                if record["status"] == "done":
                    return deepcopy(record["response"])
                if record["status"] == "failed":
                    raise DomainError("REQUEST_FAILED", "先前請求失敗，請明確送出新請求", status=503)
                raise DomainError("BUSY", "請求仍在處理，請稍後查詢", status=429, retryable=True)
            self._chats[key] = {"fingerprint": fingerprint, "status": "pending"}
            return None

    def finish_chat(self, user_id, epoch, request_id, response):
        with self._lock:
            record = self._chats[(user_id, epoch, request_id)]
            if record["status"] != "pending":
                raise DomainError("CONCURRENT_UPDATE", "請求狀態已更新")
            plan = response["plan"]
            if plan is not None:
                key = (user_id, epoch, plan["plan_id"])
                if key in self._plans:
                    raise DomainError("CONCURRENT_UPDATE", "方案已存在")
                self._plans[key] = deepcopy(plan)
            record.update(status="done", response=deepcopy(response))

    def fail_chat(self, user_id, epoch, request_id):
        with self._lock:
            record = self._chats.get((user_id, epoch, request_id))
            if record and record["status"] == "pending":
                record["status"] = "failed"

    def execute_plan(self, user_id, epoch, plan_id, expected_version, new_state, executed_plan):
        with self._lock:
            state = self.load_state(user_id)
            plan = self.load_plan(user_id, epoch, plan_id)
            if (state["demo_epoch"] != epoch or state["state_version"] != expected_version
                    or plan["status"] != "pending_confirmation"):
                raise DomainError("CONCURRENT_UPDATE", "狀態或方案已更新")
            self._state = deepcopy(new_state)
            self._plans[(user_id, epoch, plan_id)] = deepcopy(executed_plan)

    def cancel_plan(self, user_id, epoch, plan_id):
        with self._lock:
            plan = self.load_plan(user_id, epoch, plan_id)
            if plan["status"] == "cancelled":
                return plan
            if plan["status"] != "pending_confirmation":
                raise DomainError("PLAN_NOT_CONFIRMABLE", "此方案不能取消")
            plan["status"] = "cancelled"
            self._plans[(user_id, epoch, plan_id)] = deepcopy(plan)
            return plan
