# Windows 桌面智能体架构设计

日期：2026-06-17

## 目标

从零重建一个清晰的 Windows 桌面智能体平台。旧的 OpenDesign 产品状态不作为新架构依据。新系统的定位是一个桌面端 Agent Host，能够通过 MCP Server 和内置插件控制其他 Windows 桌面软件，并以 Deep Agents 作为顶层智能体 harness。

目标技术栈：

- Tauri：Windows 桌面宿主。
- assistant-ui：完整前端聊天和智能体 UI 层。
- 本地 LangGraph Agent Server：运行、thread、stream、interrupt、resume、persistence 协议层。
- Deep Agents：顶层 agent harness，负责规划、subagents、上下文管理、skills、human-in-the-loop。
- LangChain：模型、工具、middleware、MCP adapter 基础层。
- MCP servers 和 native plugins：工具提供者。

## 非目标

- 不继续演进现有 OpenDesign 产品模块。
- 不保留旧的 `backend` / `frontend` 分层作为目标架构。
- 不保留 `integrations`、`connectors`、`capabilities` 作为顶层 agent 概念。
- 不构建通用 coding agent。
- 不让前端直接成为 agent tools 的事实来源。
- 第一版不提供通用本地 shell tool。

## 官方架构依据

- LangGraph 文档将 Deep Agents 定位为 agent harness，LangGraph 定位为 orchestration/runtime，LangChain 定位为 models/tools/middleware。
- LangGraph Agent Server 可以加载 compiled graph，也可以加载 factory function。当每次 run 都要按配置动态选择 tools 或 model 时，factory function 是合适选择。
- 在 Agent Server 模式下，LangGraph Agent Server 管理 persistence；graph 代码里不应手动配置 checkpointer 或 store。
- Deep Agents 支持通过 `langchain-mcp-adapters` 加载 MCP tools，并传给 `create_deep_agent`。
- MCP Streamable HTTP 是第一方本地 MCP server 的主要传输方式。本地 HTTP server 需要绑定 localhost、校验 Origin、使用认证。
- assistant-ui 提供前端 runtime 和组件。`@assistant-ui/react-langgraph` 用于连接 LangGraph Agent Server。`@assistant-ui/react-mcp` 可以用于用户侧 MCP 管理 UI，但桌面宿主仍然是工具事实来源。
- Tauri capabilities 用来限制前端 webview 可以调用哪些本地命令。

关键参考：

- https://docs.langchain.com/oss/python/langgraph/overview
- https://docs.langchain.com/langsmith/agent-server#graph-loading-and-compilation
- https://docs.langchain.com/oss/python/langgraph/persistence#quickstart
- https://docs.langchain.com/oss/python/deepagents/tools#mcp-tools
- https://docs.langchain.com/oss/python/deepagents/human-in-the-loop
- https://docs.langchain.com/oss/python/langchain/human-in-the-loop
- https://modelcontextprotocol.io/specification/2025-11-25/basic/transports
- https://modelcontextprotocol.io/specification/2025-11-25/server/tools
- https://www.assistant-ui.com/docs/runtimes/langgraph/overview
- https://www.assistant-ui.com/docs/tools/user-managed-mcp
- https://www.assistant-ui.com/docs/guides/dictation
- https://v2.tauri.app/security/capabilities/
- https://v2.tauri.app/develop/sidecar/

## 目标仓库结构

```txt
D:/AI/Opendesign/
  apps/
    desktop-host/
    agent-server/

  packages/
    mcp-providers/
    plugins/
    tool-contracts/

  docs/
    architecture/
    specs/

  scripts/
```

## 分层职责

### assistant-ui 前端

前端全部使用 assistant-ui 构建。它负责：

- Chat thread UI。
- Composer UI。
- 语音输入 UI。
- Tool call 渲染。
- Interrupt 和审批 UI。
- MCP 管理页面。
- 设置页面。

前端不负责：

- 工具事实来源。
- MCP 进程生命周期。
- Agent 编排。
- Agent runtime 状态持久化。

连接 LangGraph 时使用 `@assistant-ui/react-langgraph` 和 `useLangGraphRuntime`。MCP 管理页面可以使用 `@assistant-ui/react-mcp`，但它必须调用 Tauri Desktop Host，而不是自己决定最终可用工具。

语音输入属于 assistant-ui composer/dictation 层，不属于 agent tool。

### Tauri Desktop Host

Tauri app 是用户真正安装和打开的 Windows 桌面软件。它负责：

- 启动和停止本地 LangGraph Agent Server。
- 启动和停止第一方 MCP servers。
- 监督 sidecar 进程。
- 分配本地端口。
- 健康检查本地服务。
- 管理本地配置和 secrets。
- 维护 Tool Registry。
- 执行 Tauri capabilities。
- 向前端暴露少量明确的 Rust commands。

它不负责：

- Agent 推理。
- Deep Agent graph 逻辑。
- RFEM 或其他外部软件的领域逻辑，除了启动/停止对应工具提供者。

推荐结构：

```txt
apps/desktop-host/
  src/
    assistant/
      runtime/
      thread/
      composer/
      interrupts/
      tool-ui/

    mcp/
      servers/
      manager/
      components/

    plugins/
      voice/
      screenshot/
      clipboard/

    settings/

  src-tauri/
    src/
      commands/
        agent_server.rs
        mcp_servers.rs
        tool_registry.rs
        permissions.rs

      services/
        process_supervisor.rs
        port_allocator.rs
        health_check.rs
        config_store.rs
        secret_store.rs
        tool_registry_store.rs

      domain/
        mcp_server.rs
        tool_manifest.rs
        permission_policy.rs

    capabilities/
      default.json
```

### 本地 LangGraph Agent Server

Agent Server 是本地智能体运行层。它负责：

- Thread 生命周期。
- Runs。
- Streaming。
- Interrupts。
- Resume。
- Agent Server 模式下的 persistence。
- 加载单个顶层 graph：`agent`。

推荐结构：

```txt
apps/agent-server/
  langgraph.json
  pyproject.toml
  .env.example

  app/
    agent/
      agent.py
      model.py
      tool_loader.py
      permissions.py
      backends.py

      prompts/
        system.md

      skills/

      subagents/

    tool_registry/
      reader.py
      schema.py

    mcp/
      client.py

    observability/
      tracing.py
```

`langgraph.json` 只注册一个 graph：

```json
{
  "dependencies": ["."],
  "graphs": {
    "agent": "./app/agent/agent.py:make_agent"
  },
  "env": ".env"
}
```

这里使用 graph factory function，因为启用的 MCP servers、工具权限、模型设置、用户配置都可能按 run 变化。factory function 必须保持轻量，并按 `registry_revision` 缓存工具元数据。

### Deep Agents

Deep Agents 是顶层 agent harness。它负责：

- 规划。
- 任务分解。
- Subagents。
- Skills。
- 上下文管理。
- 虚拟文件系统或 scratchpad。
- Human-in-the-loop 集成。
- 把 MCP 和 native tools 传给 agent。

不要在它外面再自研一个新的 `AgentOrchestrator`。LangGraph 才是 durable runtime。

### LangChain

LangChain 负责：

- Model 抽象。
- Tool 抽象。
- Middleware。
- MCP adapters。
- Human-in-the-loop middleware。

LangChain 不是桌面进程管理器，也不是产品壳。

### MCP Servers

MCP servers 是工具提供者，不是后端 integrations。第一方 RFEM MCP server 应放在：

```txt
packages/mcp-providers/dlubal-rfem/
  manifest.json
  server.py
  pyproject.toml
  README.md

  rfem/
    client.py
    tools.py
    errors.py
    schemas.py
```

每个 MCP server 负责：

- MCP 协议实现。
- 通过 MCP 暴露 tools。
- 调用外部软件 SDK/API。
- 检查本地外部软件状态。
- 返回结构化错误。
- 声明默认工具权限元数据。

对于 RFEM，server 负责 RFEM SDK / COM / API 集成。它不负责聊天 UI、Agent Server 状态或全局 Tool Registry 存储。

### Native Plugins

Native plugins 放在：

```txt
packages/plugins/
  voice-input/
  screenshot/
  clipboard/
  ocr/
  file-picker/
```

插件分三类：

- Host Plugin：Tauri / 本地系统能力，例如截图、剪贴板。
- Agent Tool Plugin：需要通过 Tool Registry 暴露给 agent 的本地能力。
- UI Plugin：只影响前端体验，例如语音输入。

只有 agent 可以调用的插件才进入 Tool Registry。

### Tool Contracts

跨层契约放在：

```txt
packages/tool-contracts/
  schemas/
    mcp-server-manifest.schema.json
    tool-registry.schema.json
    permission-policy.schema.json
    plugin-manifest.schema.json

  examples/
    dlubal-rfem.manifest.json
```

这些契约用于防止 Tauri、Agent Server、MCP servers 各写各的数据结构。

## Tool Registry

Tool Registry 是当前可用工具的唯一事实来源。它负责：

- 已安装的 tool providers。
- 正在运行的 tool providers。
- 已发现的 tools。
- 工具权限策略。
- 工具状态。
- Registry revision。

第一版建议使用 Tauri 写、本地 Agent Server 读的本地 snapshot 文件，例如：

```txt
%APPDATA%/OpenDesign/tool-registry/current.json
```

这样 Agent Server 不需要直接依赖 Tauri API。

Agent Server 在 run 开始时读取当前 snapshot。正在运行中的 run 不热替换工具。如果 run 过程中 registry 变化，UI 显示 tool registry changed 提示，让用户选择取消/重启，或继续使用旧 snapshot。

## 工具提供者命名

目标架构不要再使用这些命名：

```txt
capabilities/
connectors/
integrations/
```

统一使用：

```txt
tool-registry/
tool-providers/
mcp-providers/
plugins/
```

`tool-providers/` 是概念分组：

```txt
tool-providers/
  mcp/
  native/
  frontend/
```

- `mcp/`：MCP server 发现、认证和工具加载。
- `native/`：Tauri / 本地宿主工具提供者。
- `frontend/`：assistant-ui 前端工具，只在 UI 内部使用。

## MCP Server 生命周期

主流程：

```txt
assistant-ui button
  -> Tauri command start_mcp_server("dlubal-rfem")
  -> Tauri process supervisor starts sidecar
  -> MCP server binds 127.0.0.1:{port}/mcp
  -> Tauri health check
  -> Tauri discovers tools through MCP tools/list
  -> Tauri writes Tool Registry snapshot
  -> Registry revision increments
  -> UI shows RFEM tools as available
```

HTTP MCP 是主要模式。Stdio 可以保留给开发或兼容场景，但不是默认用户侧传输方式。

每个本地 HTTP MCP server 必须：

- 绑定 `127.0.0.1`。
- 校验 Origin。
- 使用本地 bearer token 或等效认证。
- 暴露健康检查信息。
- 返回结构化错误。
- 不把 prompt 当成安全边界。

## 权限和 HITL

权限模型分五层。

### Tauri Capability 层

Tauri 控制前端可以调用什么。本地命令必须显式声明：

- `start_mcp_server`
- `stop_mcp_server`
- `list_mcp_servers`
- `get_tool_registry`
- `set_tool_permission`
- `start_agent_server`
- `resume_interrupt`

前端不能执行任意 shell 命令。

### Desktop Host 工具权限层

Tool Registry 给工具分配风险级别：

- `read`：读取状态，不修改外部系统。provider 启用后默认可允许。
- `write`：修改外部 app 或文档。需要审批。
- `execute`：运行计算、自动化或批处理。需要审批。
- `export`：写文件或导出数据。需要审批，路径可以允许编辑。
- `external_effect`：发送、上传、发布或调用外部服务。需要审批。
- `destructive`：删除、覆盖、关闭未保存内容。需要审批。

示例策略：

```json
{
  "tool": "dlubal_rfem_run_calculation",
  "server": "dlubal-rfem",
  "risk": "execute",
  "interrupt": {
    "required": true,
    "allowedDecisions": ["approve", "reject"],
    "description": "Run RFEM calculation on the active RFEM model"
  }
}
```

### MCP Server 执行防线

MCP server 必须校验领域前置条件：

- 外部软件正在运行。
- 当前有打开的模型或文档。
- License 可用。
- 当前软件状态允许执行该操作。
- 对危险操作尽量提供 server-side guardrails。

### Agent Runtime HITL 层

Graph factory 读取 registry policy，并构建 Deep Agents / LangChain HITL 配置：

- `read` tools 可以直接调用。
- `write`、`execute`、`export`、`external_effect`、`destructive` tools 必须 interrupt。
- Deep Agents filesystem permissions 只约束内置 filesystem tools。
- MCP/custom tools 必须单独使用 HITL middleware 或 `interrupt_on` 策略。

### assistant-ui 审批层

Interrupt 需要渲染成审批 UI，而不是普通文本。审批 UI 显示：

- Tool 名称。
- Provider / server 名称。
- 风险级别。
- 参数摘要。
- 当前外部软件状态。
- 可用决策：approve、reject、edit、respond。

Resume 必须使用同一个 LangGraph thread，并发送对应的 `Command(resume=...)` decision payload。

## 端到端任务流

示例：用户要求 agent 检查并计算 RFEM 模型。

```txt
User starts RFEM MCP server in UI
  -> Tauri starts dlubal-rfem HTTP MCP sidecar
  -> Tauri discovers tools
  -> Tool Registry revision increments

User sends message in assistant-ui
  -> useLangGraphRuntime
  -> Local LangGraph Agent Server
  -> assistant_id "agent"
  -> graph factory make_agent(config)
  -> factory reads Tool Registry snapshot
  -> factory loads MCP tools
  -> factory applies HITL policy
  -> create_deep_agent(...)

Deep Agent plans
  -> calls read tool get_active_model_info
  -> requests execute tool run_calculation
  -> HITL interrupt pauses run

assistant-ui shows approval card
  -> user approves
  -> LangGraph resume with same thread_id
  -> MCP tool executes
  -> RFEM performs calculation
  -> result streams back to UI
```

## 审计和恢复

每次重要工具调用都记录：

- `thread_id`
- `run_id`
- `tool_registry_revision`
- `mcp_server_id`
- `tool_name`
- `risk_level`
- 审批决策
- 参数摘要或脱敏参数 hash
- 结果摘要
- 时间戳

如果 pending approval 引用的是旧 registry revision，UI 必须提醒用户，并要求刷新或重新 run 后再执行。

## 迁移策略

### 阶段 0：冻结旧结构

以下旧结构视为废弃：

```txt
backend/app/integrations/
backend/app/modules/connectors/
backend/app/agent/capabilities/
old frontend/
old product state modules
```

只允许把其中具体实现逻辑当作素材迁移，不保留旧抽象。

### 阶段 1：建立契约

创建 `packages/tool-contracts/`，定义：

- MCP server manifests。
- Tool Registry snapshots。
- Permission policies。
- Plugin manifests。

### 阶段 2：建立 Tauri Desktop Host 骨架

创建新的 desktop host，包含：

- assistant-ui shell。
- Tauri command bridge。
- Agent Server sidecar 管理。
- MCP sidecar 管理。
- Tool Registry snapshot store。
- 基础设置。

### 阶段 3：建立 LangGraph Agent Server

创建本地 Agent Server，包含：

- 单个 graph id：`agent`。
- `make_agent(config)` factory。
- Tool Registry reader。
- MCP tool loader。
- Deep Agents graph。
- 一个测试 MCP tool。
- 一个 HITL interrupt path。

### 阶段 4：把 RFEM 迁移为第一方 MCP Server 包

把 RFEM MCP 逻辑迁移到：

```txt
packages/mcp-providers/dlubal-rfem/
```

这个包只暴露 HTTP MCP tools，只负责 RFEM 相关逻辑。

### 阶段 5：跑通核心闭环

第一条验收链路：

```txt
Start RFEM MCP server
  -> Tool Registry sees RFEM tools
  -> Send message in assistant-ui
  -> Agent Server loads current tools
  -> Deep Agent calls read tool
  -> Dangerous tool triggers approval
  -> User approves
  -> MCP server controls RFEM
  -> Result streams back
```

### 阶段 6：删除旧目录

新闭环验证后删除：

```txt
backend/app/integrations/
backend/app/modules/connectors/
backend/app/agent/capabilities/
old frontend/
```

### 阶段 7：补充体验插件

核心闭环后再补充：

- 语音输入。
- 截图插件。
- OCR 插件。
- 剪贴板插件。
- MCP 管理页面。
- 工具权限设置页。
- 审计日志页。

## 第一版验收标准

- Tauri Desktop Host 可以启动。
- assistant-ui chat 可以打开。
- 本地 LangGraph Agent Server 可以启动。
- assistant-ui 通过 LangGraph runtime 连接 Agent Server。
- 单个 graph id `agent` 可运行。
- Deep Agents graph 可执行。
- Tauri 可以写 Tool Registry snapshot。
- Agent Server 可以读 Tool Registry snapshot。
- UI 可以手动启动 HTTP MCP server。
- 至少一个 MCP tool 出现在 Tool Registry。
- Agent 可以调用 read MCP tool。
- 危险 MCP tool 会触发 HITL 审批。
- 审批后可以 resume 同一个 LangGraph thread。
- 结果可以 stream 回 assistant-ui。
- 新闭环验证后，旧产品状态和旧架构目录被删除。

## 待实现阶段确认的细节

以下是实现选择，不阻塞架构：

- `%APPDATA%` 下的具体 snapshot 路径。
- 第一版 Agent Server 是否纯 Python，还是包含少量 TypeScript helper 用于 UI schemas。
- RFEM MCP server 直接使用官方 MCP Python SDK，还是使用 MCP 生态上的 FastMCP。
- 第一版审计日志存储方式。
- Tauri 打包 Python runtime 和 MCP sidecars 的方式。

这些选择不会改变总体架构。

