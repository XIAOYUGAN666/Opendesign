# Agent Coordinator Package Layout 架构设计

日期：2026-06-14
状态：已确认设计，等待用户审阅
范围：backend/app、backend/tests、docs

## 背景

OpenDesign 后端当前 agent 主线已经切换到 Deep Agents clean core。实际运行路径是
`backend/app/agent/graph.py -> backend/app/agent/deep/__init__.py -> create_deep_agent(...)`。
旧自研 StateGraph agent loop、team/task/todo/compact/load_skill 工具链已经不再是主线。

现有目录仍保留旧语义：

- `app.agent.deep` 是当前主线，但名字看起来像子功能。
- `app.agent.tools` 同时承担工具 catalog、工具分类、MCP 加载、旧工具过滤、runtime registry 构建，职责过宽。
- `app.agent.context`、`app.agent.prompting`、`app.agent.runtime.memory` 仍有测试覆盖，但没有进入 coordinator 运行链路。
- `__pycache__` 中残留大量已删除旧模块名，影响目录判断。

本设计目标是把当前智能体主线剥离干净，以新主线为后续开发对象。

## 官方依据

本设计对齐 LangChain / Deep Agents 官方边界：

- Deep Agents 通过 `create_deep_agent` 接收 custom tools、LangChain tools 和 MCP tools。
- Deep Agents 已内建 todo、filesystem、subagents、skills、summarization、HITL 等 harness 能力。
- runtime context 用于 per-run 静态配置，例如用户、权限、feature flags、API key，并会传给 subagents。
- custom state schema 只放需要 checkpoint、进入 graph state 或 `stream.values` 的可变字段。
- 动态工具有两类：预注册工具用 middleware 过滤；运行期发现的工具用 `wrap_model_call` 注册、`wrap_tool_call` 接管执行。
- MCP 工具由 `langchain-mcp-adapters` 转成 LangChain tools，并可配合 tool interceptors、runtime context、store 和 tracing 使用。

## 目标

- 将 `app.agent.deep` 破坏式改名为 `app.agent.coordinator`。
- 将公共工具能力从 `app.agent.tools` 拆到 `app.capabilities`。
- 删除未接入 coordinator 主线的旧 prompt assembly、context compaction、memory extractor、tool hook/policy。
- 保留 `app.agent.runtime` 中实际服务 graph 运行的 persistence 和 model glue。
- 重组后端测试目录，让测试围绕 coordinator、capabilities 和领域能力，而不是旧自研协议。
- 更新架构文档和新增 ADR，明确新主线边界。

## 非目标

- 不主动修改前端和 e2e，除非后端协议或 import 变化迫使同步。
- 不重建旧 team/task/background/custom streaming 协议。
- 不在本轮增强 long-term memory 逻辑。
- 不新增自研 context compaction。
- 不把 RFEM、attachments、knowledge、mcp_runtime 合并进 agent 包。
- 不保留 `app.agent.deep` 或 `app.agent.tools` 的长期兼容导出。

## 采用方案

采用“主线收缩 + 公共能力拆分”。

`app.agent.coordinator` 只负责 Deep Agents coordinator 编排：

- graph factory 调用
- coordinator factory
- runtime context 和 state schema
- static prompts
- subagents
- CompositeBackend
- HITL policy
- coordinator-specific middleware
- model selection middleware
- capability catalog 到 coordinator/subagents 的工具分配

`app.capabilities` 负责公共 LangChain tool 能力：

- 工具元数据 catalog
- 工具分类
- MCP tool loading 和 canonical name
- web search tools
- read-only / high-risk / confirmation policy

附件、知识、MCP runtime、RFEM integration 仍在各自领域包内。

## 目标目录

```text
backend/app/
  agent/
    graph.py
    state.py
    coordinator/
      __init__.py
      factory.py
      context.py
      state.py
      prompts.py
      subagents.py
      backends.py
      hitl.py
      middleware.py
      modeling.py
      tools.py
    runtime/
      __init__.py
      models.py
      persistence.py

  capabilities/
    __init__.py
    catalog.py
    factory.py
    mcp.py
    policy.py
    web.py

  attachments/
  knowledge/
  mcp_runtime/
  integrations/
  runtime/
  api/
```

## 包职责

### `app.agent.graph`

LangGraph Agent Server 唯一 graph 入口。职责限制为：

1. 从 Agent Server runtime 获取 `thread_id`。
2. 打开 SQLite checkpointer 和 store。
3. 构建 `CapabilityCatalog`。
4. 调用 `build_opendesign_coordinator(...)`。

它不承载工具分类、MCP 过滤、HITL 规则或 subagent 业务逻辑。

### `app.agent.coordinator`

当前后端智能体主线。

`factory.py` 提供 `build_opendesign_coordinator(...)`，内部调用 `create_deep_agent(...)`。

`context.py` 定义 `OpenDesignRunContext`，只放 per-run 静态配置：

```text
user_id
project_id
model
web_search_enabled
dlubal_knowledge_enabled
enabled_mcp_servers
enabled_tool_groups
attachment_refs
```

`state.py` 定义 `OpenDesignCoordinatorState`，只放需要 checkpoint 或进入 `stream.values` 的 OpenDesign 自定义状态：

```text
pending_attachments
attachment_refs
mcp_snapshot
selected_model
model_trace
```

`todos` 不在自定义 state 中重新定义，由 Deep Agents TodoListMiddleware 提供。

`prompts.py` 只放静态 coordinator 和 subagent prompt。它不复制 Deep Agents 内建 planning、filesystem、subagent、HITL 指令。

`subagents.py` 定义 declarative subagents：

- `knowledge-researcher`
- `rfem-docs-researcher`
- `rfem-engineer`
- `attachment-analyst`

`backends.py` 构建 Deep Agents `CompositeBackend`：

- `/memories/` -> `StoreBackend`
- `/project/` -> `StoreBackend`
- `/attachments/` -> read-only attachment backend
- default -> `StateBackend`

`middleware.py` 放 coordinator 专属 middleware：

- runtime context feature flag 工具过滤
- run-scoped MCP dynamic tool registration
- MCP tool call fail-closed execution mapping
- `mcp_snapshot` state update

`hitl.py` 将 capabilities risk policy 转为 Deep Agents 官方 `interrupt_on`。

`tools.py` 将 capability catalog 分配给 coordinator 和 subagents。

### `app.capabilities`

公共能力目录，不知道 Deep Agents coordinator 的存在。

`catalog.py` 定义：

- `CapabilityDescriptor`
- `CapabilityCatalog`
- 工具 source/group/risk/read-only 元数据
- legacy built-in tool name 过滤集合

`factory.py` 构建完整 capability catalog：

- MCP status/control tools
- web search tools
- Dlubal knowledge tool
- attachment tools
- static MCP descriptors

`mcp.py` 负责：

- MCP connector tool loading
- `MultiServerMCPClient`
- canonical tool name
- server/group metadata
- connector-level fail-safe normalization

`policy.py` 负责通用 read-only/high-risk/confirmation 分类。

`web.py` 负责 web search tool construction。

### 领域包

`app.attachments`、`app.knowledge`、`app.mcp_runtime`、`app.integrations` 继续保留领域能力和外部系统适配。coordinator 只消费这些包产出的 tools、stores 或 services。

## 运行数据流

```text
LangGraph Agent Server
  -> app.agent.graph.make_graph(runtime)
  -> build_capability_catalog(settings)
  -> build_opendesign_coordinator(...)
  -> create_deep_agent(...)
```

coordinator factory 的概念接线：

```python
create_deep_agent(
    name="opendesign-coordinator",
    model=build_model(settings.default_model, settings),
    system_prompt=COORDINATOR_SYSTEM_PROMPT,
    tools=grouped.coordinator_tools,
    subagents=build_subagents(...),
    skills=[settings.skills_dir],
    memory=["/memories/preferences.md"],
    backend=build_coordinator_backend(...),
    middleware=[
        configurable_model,
        CapabilityScopedToolsMiddleware(),
        RunScopedMcpToolsMiddleware(...),
    ],
    interrupt_on=interrupt_on,
    state_schema=OpenDesignCoordinatorState,
    context_schema=OpenDesignRunContext,
    checkpointer=checkpointer,
    store=store,
)
```

## MCP 边界

`app.capabilities.mcp` 负责加载和描述 MCP tools，不决定本次 run 是否启用。

`RunScopedMcpToolsMiddleware` 负责本次 run 的启用语义：

- 从 `OpenDesignRunContext.enabled_mcp_servers` 和 `enabled_tool_groups` 读取快照。
- 在 `wrap_model_call` 注入本次可用 MCP tools。
- 在 `wrap_tool_call` 将 dynamic tool call 映射到真实 tool 实例。
- server/group 为空、未知工具、未在 allowlist 中时 fail-closed。
- 写入 `mcp_snapshot` 到 state。

MCP 开关只影响下一次 run。当前 run 的 MCP 工具集冻结。

## HITL 边界

`app.capabilities.policy` 给工具标记：

```text
read_only
risk_level
requires_confirmation
```

`app.agent.coordinator.hitl` 将风险策略转换为 Deep Agents `interrupt_on`。

原则：

- RFEM / MCP mutation 默认 high-risk。
- read-only tools 不进入 interrupt。
- root coordinator 和 declarative subagents 都显式传入 high-risk interrupt policy。
- 不维护自研审批状态机。

## 测试设计

目标测试结构：

```text
backend/tests/agent/
  test_coordinator_factory.py
  test_coordinator_context.py
  test_coordinator_state.py
  test_coordinator_tools.py
  test_coordinator_mcp.py
  test_coordinator_hitl.py
  test_coordinator_backends.py
  test_coordinator_streaming.py

backend/tests/capabilities/
  test_catalog.py
  test_factory.py
  test_mcp.py
  test_policy.py
  test_web.py

backend/tests/attachments/
backend/tests/knowledge/
backend/tests/mcp_runtime/
backend/tests/integrations/
backend/tests/runtime/
backend/tests/api/
```

核心断言：

- `make_graph` 只接线。
- coordinator factory 调用 `create_deep_agent` 并传入正确 schema、middleware、subagents、backend、interrupt policy。
- `OpenDesignRunContext` 清洗 submit context。
- `OpenDesignCoordinatorState` 不重新定义 `todos`。
- capability catalog 正确标记 web、knowledge、attachment、MCP 和 high-risk。
- coordinator tools 过滤旧 Deep Agents 已内建能力，例如 `write_todos`、`task`、`load_skill`、`compact`。
- MCP middleware fail-closed。
- runtime-registered MCP tools 同时经过 `wrap_model_call` 和 `wrap_tool_call`。
- HITL 覆盖 mutation，read-only 不触发。
- `stream.values.mcp_snapshot` 是唯一 MCP run 快照。
- 不再有 `app.agent.deep`、`app.agent.tools`、旧 prompt/compaction/memory/hook/policy imports。

删除旧主线测试：

```text
test_prompting.py
test_context_compaction.py
test_long_term_memory.py
test_tool_hooks.py
test_tool_policy.py
test_capabilities.py
```

## 文档设计

更新：

```text
docs/architecture/backend.md
docs/architecture/project-structure.md
docs/reference/api-chat-runtime.md
docs/reference/configuration.md
docs/superpowers/specs/2026-06-11-opendesign-deep-agents-clean-core-design.md
docs/superpowers/plans/2026-06-11-opendesign-deep-agents-clean-core-implementation.md
```

新增 ADR：

```text
docs/decisions/20260614-023-agent-coordinator-package-layout.md
```

ADR 必须明确：

- 当前主线是 `app.agent.coordinator`。
- `app.capabilities` 是 LangChain tools / capability catalog 层。
- `app.agent.deep`、`app.agent.tools`、自研 prompt assembly、context compaction、memory extractor、tool hook/policy 不再是主线。
- Deep Agents 官方 todo/filesystem/subagents/skills/summarization/HITL 是基础能力。
- runtime context 与 state schema 的边界。

## 迁移阶段

### 阶段 1：结构重命名

- `agent/deep -> agent/coordinator`
- `agent/deep/__init__.py -> agent/coordinator/factory.py`
- `agent/deep/tools.py -> agent/coordinator/tools.py`
- `agent/deep/mcp.py -> agent/coordinator/middleware.py`
- 更新 imports、测试路径、文档路径。

### 阶段 2：公共能力拆分

- `agent/tools/registry.py -> capabilities/catalog.py + capabilities/factory.py`
- `agent/tools/mcp.py -> capabilities/mcp.py`
- `agent/tools/web_search.py -> capabilities/web.py`
- `agent/tools/policy.py -> capabilities/policy.py`，只迁移仍有用的通用分类逻辑。
- 删除旧 hook/policy 执行体系。

### 阶段 3：旧能力删除

删除：

```text
agent/context.py
agent/prompting.py
agent/runtime/memory.py
agent/runtime/execution_context.py
agent/tools/
agent/deep/
```

清理所有 `__pycache__`。

### 阶段 4：测试与文档固化

- 重组 `backend/tests`。
- 更新架构文档和 ADR。
- 运行后端验证。

验收命令：

```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests -q
npm run agent:check
```

没有前端改动时，`npm test` 和 `npm run build` 作为最终回归可选项。

## 验收标准

- `langgraph.json` 仍暴露 assistant `agent`。
- `backend/app/agent/graph.py:make_graph` 仍是 Agent Server graph factory。
- graph factory 返回由 `create_deep_agent` 构建的 coordinator graph。
- 后端源码没有 `app.agent.deep` import。
- 后端源码没有 `app.agent.tools` import。
- 旧 prompt assembly、context compaction、memory extractor、tool hook/policy 不在主线包内。
- `OpenDesignRunContext` 承载 per-run 配置。
- `OpenDesignCoordinatorState` 不重新定义 Deep Agents built-in `todos`。
- MCP 动态工具按 runtime context fail-closed。
- high-risk tools 进入 official `interrupt_on`。
- 后端测试按新语义目录组织并通过。

## 风险与应对

| 风险 | 应对 |
| --- | --- |
| 批量改名导致 import 漏改 | 迁移后扫描 `app.agent.deep`、`app.agent.tools`、旧模块名 |
| 删除旧 prompt/compaction/memory 后测试缺口变大 | 用 coordinator factory、state/context、streaming、MCP、HITL 测试覆盖主线行为 |
| capabilities 拆分过度抽象 | 第一版只迁移现有能力，不新增插件框架 |
| MCP 动态工具接线被误放到 capabilities | 明确 capabilities 只加载/描述工具，run-scoped 启用逻辑留在 coordinator middleware |
| 文档和实现再次漂移 | 新增 ADR，并更新 backend architecture 与 project structure |

## 设计结论

OpenDesign 后端应将智能体主线收缩为 `app.agent.coordinator`，将公共 LangChain tool 能力拆到 `app.capabilities`，并删除未接入主线的旧自研 prompt/context/memory/tool 执行体系。这样可以让 Deep Agents clean core 成为唯一开发对象，同时保留 attachments、knowledge、mcp_runtime、integrations 等领域包的独立性。

