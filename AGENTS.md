## 项目说明与主线约束

OpenDesign 当前主线是 Windows 桌面端 AI 工程应用，整体由 assistant-ui 交互层、Tauri 本地 MCP 控制面、LangGraph Agent Server、LangChain / Deep Agents / MCP 执行层协作组成：

- `apps/desktop-host`：Tauri + assistant-ui 桌面宿主，负责用户界面、运行状态展示、本地 MCP 生命周期控制和本地进程状态。
- `apps/agent-server`：本地 LangGraph Agent Server，只导出 `agent`，通过 Deep Agents / LangChain 官方能力组装主 Agent。
- `apps/mcp-providers`：第一方 MCP provider 目录，每个 provider 都应是独立 FastMCP 包。
- `docs`：当前架构、开发测试、文档治理和历史设计记录。

处理本项目代码时，应以 `docs/PRODUCT_POSITIONING.md` 作为产品方向事实源，以 `docs/architecture/windows-desktop-agent-core-loop.md` 作为当前架构事实源；`docs/current-architecture.md`、`docs/architecture/*.md`、`docs/DEVELOPMENT_TESTING.md`、`docs/development/python-environments.md` 和 `docs/adr/` 作为补充事实源。`docs/superpowers/specs`、`docs/superpowers/plans` 和历史 changelog 可作为背景，但不得优先于正式产品定位、当前代码和当前架构文档。

### 架构边界

- Desktop Host 前端只负责用户意图输入、assistant-ui 线程/消息/运行状态展示、模型选择、MCP 状态展示和 HITL resume 提交；不要在前端执行模型工具、维护自定义 Agent 状态机或私自替代后端工具策略。
- Tauri 层是本地 MCP 生命周期控制平面，负责安装、启动、停止、健康检查、端口/进程管理和官方 MCP 配置写入；不要把推理、工具执行、Agent 编排或 MCP 工具 schema 放到 Tauri 层。
- Agent Server 是 LangGraph 应用边界，只消费官方 MCP 配置，负责 Deep Agents 主线、LangChain 工具、MCP adapter 工具、运行时上下文、checkpoint、interrupt/resume 和模型调用；不要让 Agent Server 管理本地 MCP 进程。
- MCP server 必须走 FastMCP/MCP 官方协议，schema 来自类型标注、Pydantic 和 docstring；不要维护自定义 MCP manifest、tool-contracts、私有工具协议或重复 schema 系统。

### 实现约束

- 新能力应先判断归属：Desktop Host、Tauri MCP 控制面、Agent Server、MCP server，或文档/测试；不要跨层混写。
- `apps/agent-server/app/agent/params/` 只是 `create_deep_agent(...)` 官方参数适配层，不得演变成自研配置框架、Agent runtime、业务 connector、domain selector 或 workflow router。
- 共享 MCP 配置只使用官方 MCP config 形态；Agent Server 不应读取 Desktop Host 的本地 process id、command、cwd、env、port 等私有生命周期状态。
- Knowledge/RAG、长期记忆、用户自管理 MCP、真实 RFEM E2E 等尚未完成或需单独设计的能力，不要在代码或文档中描述为已完成能力。

### 开发与验证

- Python 固定使用 3.12.10，使用 `uv` 管理子项目环境。
- 只使用各子项目自己的 `.venv`；不要创建或依赖根目录 `.venv`、`.venvs`。
- 初始化 Python 环境优先使用 `.\scripts\sync-python-environments.ps1`。
- 常用验证命令：
  - `cd apps\agent-server; uv run python -m pytest -q`
  - `cd apps\mcp-providers\dlubal-rfem; uv run --extra test python -m pytest -q`
  - `cd apps\desktop-host; npm test`
  - `cd apps\desktop-host; npm run build`
  - `cd apps\desktop-host\src-tauri; cargo test`
  - `cd apps\desktop-host\src-tauri; cargo check`
  - `.\scripts\smoke-mainline-local.ps1`

### 文档维护

当修改运行时、架构边界、MCP server/tool 策略、官方配置、模型策略、用户可见行为或验证流程时，应同步更新 `docs` 中的对应文档。文档必须区分“已完成能力”“预留能力”“未完成能力”，并记录实际执行过的验证命令或明确阻塞条件。

## 官方框架知识与架构策略

当任务涉及 LangChain、LangGraph、Deep Agents、LangSmith、assistant-ui 和 FastMCP 时：

- 优先使用 `D:/AI/Opendesign/.agents/skills` 中的本地工作区技能，而不是依赖记忆。同时遵守活动提示中的 “Skill roots” 表，因为技能位置可能随会话变化。
- 处理 LangChain、LangGraph 和 Deep Agents 工作时，请使用本地存在的相关技能，包括 `ecosystem-primer`、`framework-selection`、`langchain-dependencies`、`langchain-fundamentals`、`langchain-middleware`、`langchain-rag`、`langgraph-cli`、`langgraph-fundamentals`、`langgraph-human-in-the-loop`、`langgraph-persistence`、`deep-agents-core`、`deep-agents-memory`、`deep-agents-orchestration` 和 `managed-deep-agents`。
- 处理 LangSmith 工作时，请使用本地存在的相关技能，包括 `langsmith-trace`、`langsmith-dataset` 和 `langsmith-evaluator`。
- 处理 assistant-ui 工作时，请使用本地存在的相关技能，包括 `assistant-ui`、`setup`、`runtime`、`primitives`、`thread-list`、`tools`、`streaming`、`cloud`、`markdown`、`copilots`、`observability`、`react-mcp` 和 `update`。
- 处理 FastMCP 工作时，由于本项目没有本地 FastMCP 技能，所以直接使用已连接的 `gofastmcp` MCP 文档服务器。
- 获取框架知识时，优先使用已连接的 MCP 文档服务器，而不是通用网页搜索：
  - `assistant-ui`：用于 assistant-ui 文档和示例。
  - `docs-langchain`：用于 LangChain、LangGraph、Deep Agents 和 LangSmith 文档。
  - `gofastmcp`：用于 FastMCP 文档。
  - `reference-langchain`：用于 LangChain、LangGraph、Deep Agents 和 LangSmith 的 API 参考。
- 处理上述框架时，不按记忆、个人偏好或通用经验自研架构；必须先查阅对应本地技能和已连接 MCP 文档服务器，并采用该框架官方推荐的架构、职责边界、组合方式和扩展点。不同框架组合使用时，也以官方集成方式和官方职责分层为准。
- 如果官方技能或文档无法覆盖需求，先暂停改动和实现代码，说明官方路径的缺口、为什么不适用。

--- 项目文档 ---

## graphify

This project has a knowledge graph at graphify-out/ with god nodes, community structure, and cross-file relationships.

When the user types `/graphify`, invoke the `skill` tool with `skill: "graphify"` before doing anything else.

Rules:

- For codebase questions, first run `graphify query "<question>"` when graphify-out/graph.json exists. Use `graphify path "<A>" "<B>"` for relationships and `graphify explain "<concept>"` for focused concepts. These return a scoped subgraph, usually much smaller than GRAPH_REPORT.md or raw grep output.
- Dirty graphify-out/ files are expected after hooks or incremental updates; dirty graph files are not a reason to skip graphify. Only skip graphify if the task is about stale or incorrect graph output, or the user explicitly says not to use it.
- If graphify-out/wiki/index.md exists, use it for broad navigation instead of raw source browsing.
- Read graphify-out/GRAPH_REPORT.md only for broad architecture review or when query/path/explain do not surface enough context.
- After modifying code, run `graphify update .` to keep the graph current (AST-only, no API cost).

## Agent skills

### Issue tracker

Issues 和 PRD 使用 GitHub Issues 跟踪，仓库为 `XIAOYUGAN666/Opendesign`；外部 PR 不作为 triage 请求入口。详见 `docs/agents/issue-tracker.md`。

### Triage labels

使用默认五类 triage 标签：`needs-triage`、`needs-info`、`ready-for-agent`、`ready-for-human`、`wontfix`。详见 `docs/agents/triage-labels.md`。

### Domain docs

使用 multi-context 布局，由根目录 `CONTEXT-MAP.md` 路由到 `apps/desktop-host`、`apps/agent-server` 和 `apps/mcp-providers` 的上下文文档。详见 `docs/agents/domain.md`。
