# 2026_NTU-Hua_Nan_Bank_FinTech_Hackathon

## FinFlow 規劃文件

`main` 已包含 A1/A2 前端、B 金融引擎與 C API。本機 API 預設接 B 引擎，已驗證存款及付款的 HTTP 閉環。全程使用合成資料與模擬交易。

- [後端啟動與測試](backend/README.md)
- [前端啟動與測試](frontend/README.md)
- [AWS 整合與 Cognito 登入設定](docs/infrastructure/DEPLOYMENT.md)
- [C 角色交接與限制](docs/MEMBER_C_HANDOFF.md)

- [文件入口](docs/README.md)
- [主需求規格](docs/MASTER_REQUIREMENTS.md)
- [四人分工與任務書](docs/TEAM_ASSIGNMENTS.md)
- [共享 API／資料契約](docs/contracts/API_CONTRACT.md)
- [開發路線圖與截止前切功能規則](docs/TECHNICAL_ROADMAP.md)
- [已觀察現況、假設與待確認](docs/DECISION_LOG.md)
- [AI coding agent 規則](AGENTS.md)

先前提供的 AWS 資源資訊尚未在本階段向雲端驗證；不自動部署或操作 AWS。
