# FinFlow 規格入口

先讀 [MASTER_REQUIREMENTS](MASTER_REQUIREMENTS.md)，再讀自己的[任務書](TEAM_ASSIGNMENTS.md)。目前是規格基線，未開始產品實作；[現況與假設](DECISION_LOG.md) 不代表雲端驗證。

後續 C 實作現況見 [MEMBER_C_HANDOFF](MEMBER_C_HANDOFF.md)；規格基線仍有效，雲端與其他模組未驗證。

## 產品與規劃

- [PRODUCT_VISION](PRODUCT_VISION.md)：價值與邊界。
- [MVP_SCOPE](MVP_SCOPE.md)：P0/P1/P2與切功能規則。
- [SYSTEM_ARCHITECTURE](SYSTEM_ARCHITECTURE.md)：部署/本地/原子狀態/Bedrock速率。
- [TECHNICAL_ROADMAP](TECHNICAL_ROADMAP.md)：截止前gate。
- [TEAM_ASSIGNMENTS](TEAM_ASSIGNMENTS.md)、[DEVELOPMENT_GUIDELINES](DEVELOPMENT_GUIDELINES.md)、[INTEGRATION_PLAN](INTEGRATION_PLAN.md)。
- [TEST_PLAN](TEST_PLAN.md)、[DEMO_PLAN](DEMO_PLAN.md)、[SECURITY_AND_PRIVACY](SECURITY_AND_PRIVACY.md)、[DECISION_LOG](DECISION_LOG.md)。
- [SPEC_VERIFICATION](SPEC_VERIFICATION.md)：本階段已檢查項目與尚未驗證的界線。

## 共用契約（所有人必讀）

- [API_CONTRACT](contracts/API_CONTRACT.md) / [OpenAPI](../contracts/openapi.yaml)。
- [DATA_SCHEMA](contracts/DATA_SCHEMA.md) / [JSON Schema](../contracts/schemas/finflow.schema.json)。
- [AGENT_TOOL_CONTRACT](contracts/AGENT_TOOL_CONTRACT.md) / [Tool specs](../contracts/agent_tools.json)。
- [FINANCIAL_PLAN_CONTRACT](contracts/FINANCIAL_PLAN_CONTRACT.md)。
- [MOCK_DATA_SPEC](contracts/MOCK_DATA_SPEC.md) / [Examples manifest](../contracts/examples/manifest.json)。

## 各模組

[OPEN_FINANCE](requirements/OPEN_FINANCE.md)、[VIRTUAL_ACCOUNTS](requirements/VIRTUAL_ACCOUNTS.md)、[FINANCIAL_OPTIMIZATION](requirements/FINANCIAL_OPTIMIZATION.md)、[FINANCIAL_BENEFITS](requirements/FINANCIAL_BENEFITS.md)、[ACCOUNTING](requirements/ACCOUNTING.md)、[AI_AGENT](requirements/AI_AGENT.md)、[BACKEND_API](requirements/BACKEND_API.md)、[FRONTEND](requirements/FRONTEND.md)、[TRANSACTION_SAFETY](requirements/TRANSACTION_SAFETY.md)。每份都有owner、input/output、interfaces、22項完整開發規格。

## 四份可直接交給 coding agent 的 brief

- [A1 Dashboard/shared frontend](assignments/MEMBER_A1_DASHBOARD.md)
- [A2 Agent/plan UI/demo](assignments/MEMBER_A2_AI_INTERACTION.md)
- [B Financial logic/data/accounting](assignments/MEMBER_B_FINANCIAL_LOGIC.md)
- [C AI/backend/integration](assignments/MEMBER_C_AI_BACKEND.md)

## 手動基礎設施

[AWS_SETUP](infrastructure/AWS_SETUP.md)、[ENVIRONMENT_VARIABLES](infrastructure/ENVIRONMENT_VARIABLES.md)、[IAM_PERMISSIONS](infrastructure/IAM_PERMISSIONS.md)、[DEPLOYMENT](infrastructure/DEPLOYMENT.md)。不附帶cloud變更授權。

## 閱讀優先順序

1. MASTER + 自己brief（先掌握assignedscope與ownership）。
2. Schema/API/plan/seed（確認units、version、approval、fixtures）。
3. 對應module + TEST_PLAN（據此獨立開發）。
4. integration/roadmap（按gate合入，不等其他所有module完成才測）。
