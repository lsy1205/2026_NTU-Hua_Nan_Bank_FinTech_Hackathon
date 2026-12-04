"""P0 API use cases. Only confirm can commit simulated financial mutations."""

import hashlib
import json
import logging
from copy import deepcopy
from decimal import Decimal
from uuid import uuid4

from jsonschema import Draft202012Validator

from backend.agent.fallback import FallbackAgent
from backend.agent.tools import ToolRuntime
from backend.models.contracts import schema, validate
from backend.models.errors import DomainError
from backend.models.time import parse_time, timestamp, utc_now
from backend.repositories.dynamodb import payload_size

logger = logging.getLogger(__name__)


class Application:
    def __init__(self, repository, engine, agent, *, clock=utc_now, allow_fallback=False):
        self.repository, self.engine, self.agent = repository, engine, agent
        self.clock, self.allow_fallback = clock, allow_fallback
        self.mode = agent.mode

    def state(self, user_id):
        state = self.repository.load_state(user_id)
        validate("FinancialState", state, internal=True)
        if state["user"]["user_id"] != user_id:
            raise DomainError("FORBIDDEN", "無權存取此使用者", status=403)
        return state

    def dashboard(self, user_id, *, state=None):
        state = self.state(user_id) if state is None else state
        cash = sum(account["balance_minor"] for account in state["accounts"])
        reserved = sum(row["reserved_minor"] for row in state["allocations"])
        liabilities = sum(card["outstanding_minor"] for card in state["credit_cards"])
        return validate("DashboardResponse", {
            "state": state, "summary": {
                "cash_minor": cash, "reserved_minor": reserved, "spendable_minor": cash - reserved,
                "liabilities_minor": liabilities, "net_assets_minor": cash - liabilities,
            }, "mode": self.mode, "simulation": True,
        }, internal=True)

    def collection(self, user_id, kind):
        state = self.state(user_id)
        runtime = ToolRuntime(state, self.engine, self.clock, "唯讀查詢")
        return runtime.run(kind, {})

    def chat(self, user_id, request):
        validate("ChatRequest", request)
        if type(request["expected_state_version"]) is not int:
            raise DomainError("VALIDATION_ERROR", "版本必須為整數", status=400)
        state = self.state(user_id)
        if state["demo_epoch"] != request["demo_epoch"]:
            raise DomainError("DEMO_RESET", "展示資料已重置，請重新整理")
        fingerprint = hashlib.sha256(json.dumps(request, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
        epoch, request_id = request["demo_epoch"], request["client_request_id"]
        cached = self.repository.begin_chat(user_id, epoch, request_id, fingerprint)
        if cached is not None:
            return validate("ChatResponse", cached, internal=True)
        try:
            if request["expected_state_version"] != state["state_version"]:
                raise DomainError("STALE_STATE", "狀態已更新，請重新規劃")
            runtime = ToolRuntime(state, self.engine, self.clock, request["message"])
            mode = self.agent.mode
            try:
                reply = self.agent.respond(runtime, request["message"])
            except DomainError as exc:
                if not (self.allow_fallback and self.agent.mode == "bedrock" and exc.status == 503):
                    raise
                logger.warning("AI fallback reason=%s", exc.code)
                runtime = ToolRuntime(state, self.engine, self.clock, request["message"])
                reply = FallbackAgent().respond(runtime, request["message"])
                mode = "fallback_demo"
            plan = runtime.finalize()
            if plan:
                # Never display unverified model prose as the monetary explanation.
                estimate = plan["expected_benefits"]
                reply = ("展示腳本模式。" if mode == "fallback_demo" else "AI 工具規劃完成。") + (
                    f"工具預估淨效益 {Decimal(estimate['net_benefit_minor']) / 100:.2f} 元，"
                    f"試算期間 {estimate['horizon_days']} 天；尚未執行，請檢視方案與假設。"
                )
            elif runtime.candidates and all(not item["actions"] for item in runtime.candidates.values()):
                reply = "目前無需執行調整。" + "；".join(next(iter(runtime.candidates.values()))["reasoning"])
            result = {
                "reply": reply, "mode": mode, "plan": plan, "tool_trace": runtime.trace,
                "state_version": state["state_version"], "demo_epoch": state["demo_epoch"],
            }
            validate("ChatResponse", result, internal=True)
            self.repository.finish_chat(user_id, epoch, request_id, result)
            self.mode = mode
            return result
        except Exception:
            try:
                self.repository.fail_chat(user_id, epoch, request_id)
            except Exception:
                logger.warning("Chat cleanup unavailable")
            raise

    def _load_plan(self, user_id, epoch, plan_id):
        plan = self.repository.load_plan(user_id, epoch, plan_id)
        validate("FinancialPlan", plan, internal=True)
        if plan["user_id"] != user_id:
            raise DomainError("FORBIDDEN", "無權存取此方案", status=403)
        return plan

    def get_plan(self, user_id, plan_id):
        state = self.state(user_id)
        plan = self._load_plan(user_id, state["demo_epoch"], plan_id)
        if plan["status"] == "pending_confirmation" and self.clock() >= parse_time(plan["expires_at"]):
            plan["status"] = "expired"
        return plan

    def cancel(self, user_id, plan_id, request):
        validate("CancelRequest", request)
        plan = self.get_plan(user_id, plan_id)
        if plan["status"] == "expired":
            raise DomainError("PLAN_EXPIRED", "方案已到期", status=410)
        return self.repository.cancel_plan(user_id, plan["demo_epoch"], plan_id)

    def _revalidate(self, state, plan, now):
        args = {"state": deepcopy(state), "now": now}
        if plan["plan_type"] == "deposit_optimization":
            candidate = self.engine.optimize_deposits(
                **args, horizon_days=plan["expected_benefits"]["horizon_days"],
                minimum_living_minor=plan["constraints"]["minimum_living_minor"],
            )
        elif plan["plan_type"] == "payment_recommendation" and len(plan["actions"]) == 1:
            action = plan["actions"][0]
            candidate = self.engine.recommend_payment(**args, **{
                key: action[key] for key in ("amount_minor", "virtual_account_id", "category", "channel", "merchant")
            })
        elif plan["plan_type"] == "transfer" and len(plan["actions"]) == 1:
            action = plan["actions"][0]
            if len(action.get("purpose_moves", [])) != 1:
                raise DomainError("REPLAN_REQUIRED", "請重新規劃轉帳用途")
            candidate = self.engine.plan_transfer(
                **args, **{key: action[key] for key in ("source_account_id", "destination_account_id", "amount_minor")},
                virtual_account_id=action["purpose_moves"][0]["virtual_account_id"],
            )
        else:
            raise DomainError("PLAN_NOT_CONFIRMABLE", "此方案類型尚未開放執行")
        validate("CandidateResult", candidate, internal=True)
        for key in ("actions", "expected_benefits", "constraints"):
            if candidate[key] != plan[key]:
                raise DomainError("REPLAN_REQUIRED", "條件或效益已變更，請重新規劃")

    def _replay(self, user_id, plan, key):
        if plan["execution"] is None or plan["execution"]["idempotency_key"] != key:
            raise DomainError("PLAN_ALREADY_EXECUTED", "方案已以其他確認識別執行")
        return validate("ConfirmResponse", {
            "plan": plan, "receipt": plan["execution"], "dashboard": self.dashboard(user_id),
        }, internal=True)

    def confirm(self, user_id, plan_id, request, idempotency_key):
        validate("ConfirmRequest", request)
        key_schema = schema()["$defs"]["ExecutionReceipt"]["properties"]["idempotency_key"]
        if (type(request["expected_state_version"]) is not int
                or next(Draft202012Validator(key_schema).iter_errors(idempotency_key), None)):
            raise DomainError("VALIDATION_ERROR", "需要有效的版本及 Idempotency-Key", status=400)
        self.state(user_id)  # Authenticate ownership even for a receipt replay.
        plan = self._load_plan(user_id, request["demo_epoch"], plan_id)
        if plan["status"] == "executed":
            return self._replay(user_id, plan, idempotency_key)
        state = self.state(user_id)
        if request["demo_epoch"] != state["demo_epoch"] or plan["demo_epoch"] != state["demo_epoch"]:
            raise DomainError("DEMO_RESET", "展示資料已重置")
        if self.clock() >= parse_time(plan["expires_at"]) or plan["status"] == "expired":
            raise DomainError("PLAN_EXPIRED", "方案已到期", status=410)
        if plan["status"] != "pending_confirmation":
            raise DomainError("PLAN_NOT_CONFIRMABLE", "方案不在待確認狀態")
        if not state["state_version"] == plan["base_state_version"] == request["expected_state_version"]:
            raise DomainError("STALE_STATE", "狀態已更新，請重新規劃")
        self.engine.validate_state(deepcopy(state))
        now = timestamp(self.clock())
        self._revalidate(state, plan, now)
        applied = self.engine.apply_actions(deepcopy(state), deepcopy(plan["actions"]), plan_id, now)
        validate("ApplyResult", applied, internal=True)
        new_state, transactions = applied["new_state"], applied["transactions"]
        if (new_state["state_version"] != state["state_version"] or new_state["demo_epoch"] != state["demo_epoch"]
                or new_state["user"] != state["user"] or not transactions
                or new_state["transactions"] != state["transactions"] + transactions
                or any(tx["plan_id"] != plan_id for tx in transactions)
                or len({tx["transaction_id"] for tx in new_state["transactions"]}) != len(new_state["transactions"])):
            raise DomainError("INVALID_MODULE_OUTPUT", "帳務模組輸出與原子執行契約不一致", status=500)
        if len(new_state["transactions"]) > 50:
            raise DomainError("HISTORY_LIMIT", "Demo 交易記錄超過上限")
        new_state["state_version"] += 1
        new_state["as_of"] = now
        self.engine.validate_state(deepcopy(new_state))
        if self.clock() >= parse_time(plan["expires_at"]):
            raise DomainError("PLAN_EXPIRED", "方案已到期", status=410)
        receipt = {
            "receipt_id": f"receipt-{uuid4().hex}", "plan_id": plan_id, "idempotency_key": idempotency_key,
            "demo_epoch": state["demo_epoch"], "state_version": new_state["state_version"],
            "transaction_ids": [tx["transaction_id"] for tx in transactions], "executed_at": now,
        }
        executed = {**plan, "status": "executed", "execution": receipt}
        validate("FinancialPlan", executed, internal=True)
        payload_size(new_state)
        payload_size(executed)
        # Validate the full success response BEFORE committing any state.
        result = validate("ConfirmResponse", {
            "plan": executed, "receipt": receipt, "dashboard": self.dashboard(user_id, state=new_state),
        }, internal=True)
        try:
            self.repository.execute_plan(user_id, state["demo_epoch"], plan_id, state["state_version"], new_state, executed)
        except DomainError as exc:
            if exc.code not in ("CONCURRENT_UPDATE", "EXECUTION_UNKNOWN"):
                raise
            try:
                latest = self._load_plan(user_id, state["demo_epoch"], plan_id)
                if latest["status"] == "executed":
                    return self._replay(user_id, latest, idempotency_key)
            except DomainError as read_error:
                if read_error.code == "PLAN_ALREADY_EXECUTED":
                    raise
            raise exc
        return result
