# Agent Server 架构说明

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-06-22
Scope: `apps/agent-server`

本文档描述 `apps/agent-server` 的开发边界、模块职责和运行流程。它是本地 LangGraph Agent Server 应用，不负责启动桌面进程，也不保存用户桌面软件状态。

> 2026-06-22 更新：RFEM MCP 第一版已接入真实固定 provider `dlubal-rfem-mcp_server`。Agent Server 现在会按运行中的 MCP provider 和单工具 `enabled` 状态双重过滤工具，并把 registry interrupt policy 转换为 Deep Agents `interrupt_on`。RFEM MCP 当前实现细节以 `../current-architecture.md` 为准。

相关文档：

- `windows-desktop-agent-core-loop.md`：主线闭环和跨层边界。
- `desktop-host-frontend-architecture.md`：React / assistant-ui 前端边界。
- `desktop-host-tauri-architecture.md`：Tauri / Rust 本地宿主边界。

## 架构定位

`apps/agent-server` 是 Agent runtime 层。当前 graph id 为 `agent`，由 `langgraph.json` 指向 `app/agent/agent.py:make_agent`。

它负责：

- 作为 `.venvs/agent-server/Scripts/langgraph.exe dev --host 127.0.0.1 --port 2024` 的应用目录。
- 在每次 graph factory 构造时读取 Tool Registry snapshot。
- 将运行中的 MCP provider 转换为 LangChain MCP tools。
- 将 Tool Registry 中的 interrupt policy 转换为 Deep Agents 的 `interrupt_on`。
- 装配模型、系统提示词、工具列表和 Deep Agents harness。

它不负责：

- 启动或停止 Tauri、MCP server、RFEM 或其它本地软件进程。
- 写入 Tool Registry。
- 维护桌面端安装状态、用户设置或密钥。
- 绕过 Tool Registry 直接暴露工具。

## 运行入口

```txt
apps/agent-server/
  langgraph.json
  pyproject.toml
  app/
    agent/
      agent.py
      model.py
      permissions.py
      tool_loader.py
      prompts/system.md
    mcp/client.py
    observability/tracing.py
    tool_registry/
      reader.py
      schema.py
  tests/
```

`langgraph.json` 声明：

```json
{
  "dependencies": ["."],
  "graphs": {
    "agent": "./app/agent/agent.py:make_agent"
  },
  "env": ".env"
}
```

桌面端前端当前通过 LangGraph SDK 连接：

```txt
http://127.0.0.1:2024
assistantId: agent
```

## 模块职责

### `app/agent/agent.py`

Agent graph factory。`make_agent()` 是 LangGraph 入口，顺序为：

1. 调用 `configure_tracing()`。
2. 读取 Tool Registry。
3. 加载当前启用的工具。
4. 根据启用工具生成 interrupt policy。
5. 调用 `create_deep_agent(...)` 返回 graph。

当前装配参数：

- `model`：来自 `get_model_name()`。
- `tools`：来自 `load_enabled_tools(registry)`。
- `instructions`：来自 `app/agent/prompts/system.md`。
- `interrupt_on`：来自 `build_interrupt_policy(registry.enabled_tools())`。

### `app/agent/model.py`

模型名称选择层。当前只读取环境变量：

```txt
OPENDESIGN_MODEL
```

未配置时默认：

```txt
openai:gpt-5.4-mini
```

后续模型选择、provider 切换、按 workspace 配置模型等逻辑应先收敛在这里，再进入 `agent.py`。

### `app/agent/prompts/system.md`

系统提示词约束 Agent 只能使用当前 Tool Registry 暴露的工具，并要求对高风险工具遵守 human-in-the-loop 审批。

这里适合放 Agent 的稳定行为约束，不适合放桌面端 UI 文案、进程启动路径或某个 MCP server 的实现细节。

### `app/tool_registry/schema.py`

Agent Server 内部的 Tool Registry Pydantic 模型。当前核心结构：

- `ToolRegistrySnapshot`
- `ToolProviderSnapshot`
- `ToolSnapshot`
- `InterruptPolicy`

字段与 `packages/tool-contracts/schemas/tool-registry.schema.json` 保持同构：

- provider kind：`mcp`、`native`、`frontend`
- provider status：`installed`、`starting`、`running`、`stopped`、`error`
- risk：`read`、`write`、`execute`、`export`、`external_effect`、`destructive`
- decision：`approve`、`reject`、`edit`、`respond`

### `app/tool_registry/reader.py`

Tool Registry 只读入口。默认读取路径：

```txt
%APPDATA%/OpenDesign/tool-registry/current.json
```

如果设置了 `OPENDESIGN_TOOL_REGISTRY_PATH`，则优先使用该路径。Tauri Desktop Host 启动 Agent Server 时会把 registry path 注入到这个环境变量。

该模块只读取并校验 snapshot，不创建默认 snapshot，也不修改文件。Tool Registry 的创建和写入归 `apps/desktop-host/src-tauri` 负责。

### `app/agent/tool_loader.py`

工具加载适配层。当前只支持运行中的 MCP provider：

1. 遍历 `registry.enabled_mcp_providers()`。
2. 为每个 provider 生成 `MultiServerMCPClient` 配置。
3. 调用 `load_mcp_tools(...)` 返回 LangChain tool 列表。

当前转换规则：

```txt
provider.id       -> server config key
provider.endpoint -> url
transport         -> http
```

注意：Agent Server 在 MCP tools 加载后会按 registry 中运行 provider 的启用工具名再次过滤，禁用的单个 MCP tool 不会进入 Deep Agents。

### `app/mcp/client.py`

MCP client 边界。它延迟导入 `langchain_mcp_adapters.client.MultiServerMCPClient`，并把 MCP server config 转换为 LangChain tools。

如果没有 MCP provider，返回空工具列表。

后续添加 native tools、frontend tools 或 RAG tools 时，不应把它们塞进 `mcp/client.py`；应新增对应 adapter，再由 `tool_loader.py` 统一编排。

### `app/agent/permissions.py`

Human-in-the-loop 策略转换层。当前规则：

- 只处理 `enabled == true` 且 `interrupt.required == true` 的工具。
- 输出 Deep Agents `interrupt_on` 可消费的结构。
- `allowedDecisions` 被转换为 `allowed_decisions`。

风险等级本身不是最终判断条件，最终是否审批以 registry 的 `interrupt.required` 为准。

### `app/observability/tracing.py`

可观测性占位模块。当前 `configure_tracing()` 为空实现。

后续 LangSmith、OpenTelemetry、Langfuse 或本地日志配置应从这里进入，避免把追踪初始化散落到 graph factory 或工具 adapter 中。

## 核心数据流

```mermaid
sequenceDiagram
    participant Host as "Tauri Desktop Host"
    participant File as "Tool Registry current.json"
    participant LG as "LangGraph Agent Server"
    participant Factory as "make_agent"
    participant MCP as "MCP Provider"
    participant Deep as "Deep Agents"

    Host->>File: 写入 provider / endpoint / tools / interrupt
    Host->>LG: langgraph dev + OPENDESIGN_TOOL_REGISTRY_PATH
    LG->>Factory: 构造 graph agent
    Factory->>File: read_tool_registry()
    Factory->>MCP: MultiServerMCPClient(endpoint)
    MCP-->>Factory: LangChain tools
    Factory->>Factory: build_interrupt_policy(enabled tools)
    Factory->>Deep: create_deep_agent(model, tools, instructions, interrupt_on)
```

## Tool Registry 契约

Agent Server 把 Tool Registry 当作唯一能力入口。当前默认 snapshot 形态：

```json
{
  "revision": 1,
  "updatedAt": "2026-06-17T00:00:00Z",
  "providers": [
    {
      "id": "dlubal-rfem-mcp_server",
      "name": "Dlubal RFEM",
      "kind": "mcp",
      "status": "running",
      "endpoint": "http://127.0.0.1:8765/mcp",
      "version": "0.2.0"
    }
  ],
  "tools": [
    {
      "name": "dlubal_rfem_run_calculation",
      "displayName": "运行计算",
      "provider": "dlubal-rfem-mcp_server",
      "kind": "mcp",
      "category": "execute",
      "risk": "execute",
      "enabled": true,
      "source": "manifest",
      "interrupt": {
        "required": true,
        "allowedDecisions": ["approve", "reject"],
        "description": "Run RFEM calculation on the active RFEM model."
      }
    }
  ]
}
```

新增字段要先进入 `packages/tool-contracts/schemas/tool-registry.schema.json`，再同步到：

- `apps/agent-server/app/tool_registry/schema.py`
- `apps/desktop-host/src/lib/toolRegistry.ts`
- `apps/desktop-host/src-tauri/src/domain/tool_manifest.rs`

## 错误与边界处理

当前实现会让以下错误直接向上冒泡：

- registry 文件不存在或 JSON 无效。
- registry 与 Pydantic schema 不匹配。
- MCP endpoint 不可达或 MCP client 初始化失败。
- 模型 provider 缺少 API key。

后续生产化错误处理建议：

- registry 不存在时返回清晰的“请先启动 Desktop Host 或 MCP provider”错误。
- MCP provider 不可达时保留 graph 可用，但禁用对应工具并向用户解释 provider 状态。
- schema 校验失败时记录 revision、路径和具体字段。
- tracing 中记录 graph factory、tool loading、interrupt policy 的关键事件。

## 扩展规则

### 新增 MCP provider

1. 在 `packages/mcp-servers/<provider>` 实现 server 和 manifest。
2. 由 Desktop Host 启动进程并写入 registry。
3. Agent Server 不新增 provider 专用代码，除非该 provider 需要通用 adapter 能力升级。

### 新增 native tool

如果工具需要由 Agent 主动调用桌面原生能力，应先设计 native tool contract，并进入 Tool Registry。Agent Server 侧新增 native adapter，不要把 Tauri command 当成模型可直接调用的任意后门。

### 新增 RAG / knowledge tool

如果检索能力只服务 Agent runtime，可在 `app/agent` 或后续 `app/tools` 下新增 LangChain retriever tool adapter。如果检索服务需要被多个客户端复用，可以做成 MCP provider。两种方式都应进入 Tool Registry。

### 新增审批类型

先扩展 `packages/tool-contracts` 中的 decision schema，再同步 Python、TypeScript、Rust 三套模型。Agent Server 只负责把 registry policy 转换成 Deep Agents policy，不负责决定某类风险是否必须审批。

## 测试入口

Agent Server 当前测试集中在：

```txt
apps/agent-server/tests/
  agent/test_agent_factory.py
  agent/test_permissions.py
  agent/test_tool_loader.py
  tool_registry/test_reader.py
```

常用命令：

```powershell
cd D:\AI\Opendesign\apps\agent-server
python -m pytest
```

涉及跨层闭环时使用：

```powershell
cd D:\AI\Opendesign
.\scripts\smoke-core-loop.ps1
```

## 当前已知缺口

- `observability/tracing.py` 仍为空实现。
- Tool Registry 读取失败时缺少产品化错误消息。
- Agent Server 尚未实现持久化、长期记忆、RAG、错误恢复 middleware。
- interrupt resume 当前由 assistant-ui LangGraph runtime 直接发送 Deep Agents decisions，Tauri 不再提供 `resume_interrupt` command。
