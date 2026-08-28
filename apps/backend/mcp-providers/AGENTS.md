# MCP Provider instructions

Scope: `apps/backend/mcp-providers/**`

- 每个 Provider 必须保持独立 package：自己的 `pyproject.toml`、`uv.lock`、`.venv`、配置和测试；不得直接导入 Agent Server、其他 Provider 或未来业务 API。
- Provider 只适配真实工程软件 API。它拥有带类型的 tools、Pydantic 输入/输出、docstrings、tags、风险 annotations、session 与真实软件错误；不得维护重复 manifest/schema 或 Agent 侧静态工具清单。
- 不得在 Provider 中实现 Agent 编排、模型调用、approval/HITL、checkpoint/thread/run、OpenDesign 业务数据、用户认证或 Desktop process state。
- Desktop/Tauri 拥有 Provider 安装、启动、健康、停止、端口、日志、control token 和 Agent `.mcp.json` 写入；Provider 只能提供自身健康信息与受控接口，不得反向管理生命周期。
- Agent Server 通过标准 MCP 在运行时发现并调用可见工具。Provider 不得读取 LangGraph state，也不得把 Tauri 私有 command、cwd、env、PID 或日志暴露为工具契约。
- 保留错误所属层的语义。验证、连接、软件 API、worker 和 cleanup 错误由 Provider 处理；不要统一压成通用 OpenDesign error，也不要泄露凭据、脚本正文或敏感路径。
- 修改某个 Provider 时，在该 package 内运行其全部测试。RFEM 当前命令：`uv run --extra test python -m pytest -q`（工作目录 `apps/backend/mcp-providers/dlubal-rfem`）。跨层 lifecycle 或 MCP discovery 变更还必须在其所属 Desktop 或 Agent Server 项目验证。
- 文档必须区分已实现事实与目标。当前只有 `dlubal-rfem`；AST/input checks 与 worker 是 guardrails，不是 OS sandbox，自动化测试没有真实 RFEM E2E。
