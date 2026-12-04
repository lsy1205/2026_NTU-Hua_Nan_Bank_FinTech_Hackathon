"""Explicit composition; local fixture mode never initializes an AWS SDK client."""

import os
from uuid import uuid4

from backend.agent.bedrock import BedrockAgent, DynamoRateGate, LocalRateGate
from backend.agent.fallback import FallbackAgent
from backend.api.http import HttpAPI
from backend.models.contracts import load_example
from backend.models.errors import unavailable
from backend.models.time import timestamp, utc_now
from backend.repositories.dynamodb import DynamoRepository
from backend.repositories.memory import MemoryRepository
from backend.services.application import Application
from backend.services.financial_adapter import FixtureFinancialEngine, ModuleFinancialEngine

# All local Application instances in one process share the same start-slot gate.
LOCAL_RATE_GATE = LocalRateGate()


def build_api(*, financial_mode="fixture", cloud=False):
    repo_mode = os.environ.get("REPOSITORY_MODE", "memory")
    ai_mode = os.environ.get("AI_MODE", "fallback_demo")
    allow_fallback = os.environ.get("ALLOW_FALLBACK_DEMO", "false").lower() == "true"
    if cloud and (repo_mode != "dynamodb" or os.environ.get("AUTH_MODE") != "jwt"
                  or financial_mode != "module" or os.environ.get("AWS_PROFILE")):
        raise unavailable("Lambda 必須使用 JWT、DynamoDB、B 模組及 Execution Role")
    if not cloud and os.environ.get("AUTH_MODE", "local_demo") != "local_demo":
        raise unavailable("本機 adapter 僅提供 loopback local_demo；JWT 由 HTTP API 驗證")
    if financial_mode not in ("fixture", "module") or repo_mode not in ("memory", "dynamodb") or ai_mode not in ("fallback_demo", "bedrock"):
        raise unavailable("執行模式設定無效")
    if financial_mode == "fixture" and repo_mode != "memory":
        raise unavailable("Fixture 金融 adapter 僅允許本機 Memory 模式")
    if ai_mode == "fallback_demo" and not allow_fallback:
        raise unavailable("展示腳本須明確開啟 ALLOW_FALLBACK_DEMO=true")
    try:
        engine = FixtureFinancialEngine() if financial_mode == "fixture" else ModuleFinancialEngine()
    except (ImportError, AttributeError):
        raise unavailable("B 金融模組尚未就緒，不能以 Fixture 冒充正式模組") from None
    session = None
    if repo_mode == "dynamodb" or ai_mode == "bedrock":
        import boto3
        from botocore.config import Config
        region = os.environ.get("AWS_REGION", "us-west-2")
        session = boto3.Session(region_name=region) if cloud else boto3.Session(
            profile_name=os.environ.get("AWS_PROFILE", "hackathon"), region_name=region
        )
        config = Config(connect_timeout=1, read_timeout=11, retries={"total_max_attempts": 1})
    if repo_mode == "dynamodb":
        table = os.environ.get("DYNAMODB_TABLE_NAME")
        if not table:
            raise unavailable("缺少 DYNAMODB_TABLE_NAME")
        ddb = session.client("dynamodb", config=Config(connect_timeout=1, read_timeout=1, retries={"total_max_attempts": 1}))
        def new_user_state(user_id):
            if not user_id.startswith("cognito-"):
                return None
            state = load_example("dashboard")["state"]
            state["user"]["user_id"] = user_id
            state["demo_epoch"] = f"demo-{uuid4().hex}"
            state["as_of"] = timestamp(utc_now())
            engine.validate_state(state)
            return state

        repository = DynamoRepository(ddb, table, initial_state=new_user_state if cloud else None)
        gate = DynamoRateGate(ddb, table)
    else:
        seed = load_example("dashboard")["state"]
        # Prefer B's synthetic seed in module mode, without changing their files.
        if financial_mode == "module":
            import json
            from pathlib import Path
            seed_path = Path(__file__).resolve().parents[2] / "data" / "mock" / "seed.json"
            if seed_path.exists():
                seed = json.loads(seed_path.read_text())
        seed["demo_epoch"] = f"demo-{uuid4().hex}"
        engine.validate_state(seed)
        repository = MemoryRepository(seed)
        gate = LOCAL_RATE_GATE
    if ai_mode == "bedrock":
        model_id = os.environ.get("BEDROCK_MODEL_ID")
        if not model_id:
            raise unavailable("缺少已驗證的 BEDROCK_MODEL_ID")
        agent = BedrockAgent(session.client("bedrock-runtime", config=config), model_id, gate)
    else:
        agent = FallbackAgent()
    return HttpAPI(Application(repository, engine, agent, allow_fallback=allow_fallback))
