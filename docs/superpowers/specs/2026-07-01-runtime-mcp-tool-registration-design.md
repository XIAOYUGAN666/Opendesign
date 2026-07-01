# Runtime MCP Tool Registration Design

日期：2026-07-01  
状态：待用户审查确认  
范围：`apps/agent-server`、`apps/desktop-host`、`apps/mcp-servers/dlubal-rfem`、`docs/architecture`

## 1. 背景

OpenDesign 当前 MCP 主线只有一个第一方 provider：`dlubal-rfem` FastMCP server。它不是 Agent Server 内置工具，也不是后台自动启动的长期服务；它依赖用户已经启动 Dlubal RFEM，并由用户在 Desktop/Tauri 控制面显式启动本地 FastMCP server 后才可用。

因此，Agent Server 不能在 `create_deep_agent(...)` 创建阶段预注册 RFEM MCP tools。工具列表、schema、annotations 和可执行状态都必须来自运行时连接到本地 MCP endpoint 后的发现结果。

本设计替换当前 Agent Server 读取 MCP config 并在启动期加载 tools 的策略，改为 LangChain 官方 Runtime tool registration 架构：

```txt
Desktop/Tauri
  用户启动 RFEM
  用户启动 dlubal-rfem FastMCP server
  Tauri 只负责 install / start / stop / health / port / process
  Tauri 展示当前 FastMCP 可见 tools，并通过 FastMCP server-level visibility 开关 tools
  本地 endpoint 固定为 http://127.0.0.1:8765/mcp

Agent Server / Deep Agents
  create_deep_agent 创建时不预注册 RFEM MCP tools
  wrap_model_call 运行时连接固定 endpoint 并注入本次 model call 可用 tools
  wrap_tool_call 运行时解析并执行 MCP tool
  执行前按 FastMCP MCP annotations 触发 LangGraph interrupt

assistant-ui
  发送用户消息
  展示 stream、tool call、interrupt
  提交 approve / edit / reject resume
  不传 MCP endpoint，不执行 MCP tool
```

## 2. 官方依据

- LangChain Runtime tool registration：运行时发现或创建工具时，需要同时使用 `wrap_model_call` 把动态工具加入请求，以及 `wrap_tool_call` 处理动态工具执行。  
  https://docs.langchain.com/oss/python/langchain/tools#runtime-tool-registration
- LangChain MCP quickstart：`langchain-mcp-adapters` 通过 `MultiServerMCPClient` 让 agent 使用一个或多个 MCP server 暴露的 tools。HTTP transport 使用 `{"transport": "http", "url": "http://localhost:8000/mcp"}` 形态。  
  https://docs.langchain.com/oss/python/langchain/mcp#quickstart
- LangChain custom middleware：`AgentMiddleware` 支持 `wrap_model_call` 和 `wrap_tool_call`；wrap-style hooks 可通过 request 访问 runtime。  
  https://docs.langchain.com/oss/python/langchain/middleware/custom
- LangChain / Deep Agents human-in-the-loop：HITL 基于 LangGraph checkpoint 和 interrupt/resume，决策包括 `approve`、`edit`、`reject`、`respond`。  
  https://docs.langchain.com/oss/python/langchain/human-in-the-loop  
  https://docs.langchain.com/oss/python/deepagents/human-in-the-loop
- LangGraph interrupts in tools：可在工具或工具包装执行路径中调用 `interrupt(...)`，并通过 `Command(resume=...)` 恢复。  
  https://docs.langchain.com/oss/python/langgraph/interrupts#interrupts-in-tools
- FastMCP MCP Annotations：FastMCP tool 可通过 `ToolAnnotations` 或 dict 暴露 `title`、`readOnlyHint`、`destructiveHint`、`idempotentHint`、`openWorldHint`，这些 metadata 供客户端 UI 和安全控制使用，并且不消耗 LLM prompt token。  
  https://gofastmcp.com/servers/tools#mcp-annotations
- FastMCP Component Visibility：FastMCP v3 通过 server/provider 层 `enable()` / `disable()` 控制组件可见性；disabled tool 不出现在 `list_tools` 中，也不能被调用。当前实现验证的单工具 toggle 使用 `names={"<name>"}, components={"tool"}`；UI/Tauri snapshot 对外暴露稳定 key `tool:<name>`。FastMCP 还支持 `tags={...}` 和 `only=True` allowlist。
  https://gofastmcp.com/servers/tools#component-visibility  
  https://gofastmcp.com/servers/visibility
- FastMCP v3 breaking changes：组件对象自身 `.enable()` / `.disable()` 已移除，应使用 server/provider 的 visibility API；旧 `include_tags` / `exclude_tags` 迁移为 `server.enable(tags=..., only=True)` / `server.disable(tags=...)`。  
  https://gofastmcp.com/getting-started/upgrading/from-fastmcp-2#breaking-changes
- FastMCP Custom Routes：HTTP transport 下可用 `@mcp.custom_route(...)` 在 MCP endpoint 旁边增加本地 status/control endpoint；适合 health、status 和简单本地控制 API。  
  https://gofastmcp.com/servers/server#custom-routes

## 3. 目标

第一版目标：

1. RFEM MCP tools 不在 Agent Server 启动期或 `create_deep_agent(...)` 创建期预注册。
2. Agent Server 通过 LangChain middleware 在运行时发现、注入、解析和执行 RFEM MCP tools。
3. Agent Server 固定连接 `http://127.0.0.1:8765/mcp`，不读取 Desktop Host `current.json`，不读取 MCP config，不允许环境变量覆盖默认 endpoint。
4. Tauri 继续只负责本地 FastMCP server 生命周期，不把 tool schema、tool policy、tool execution 或 Agent 编排放进 Tauri。
5. RFEM MCP tool schema 来自 FastMCP/MCP 官方协议：Python 类型标注、Pydantic、docstring 和 MCP tool metadata。
6. RFEM MCP tool HITL 策略来自 FastMCP MCP annotations，不在 Agent Server 里按 RFEM tool name prefix 硬编码 create/update/delete/run 策略。
7. RFEM MCP 动态工具的审批只允许 `approve`、`edit`、`reject` 的受控子集；第一版不为 RFEM MCP tools 提供 `respond`。
8. Endpoint 不可用时不阻断普通聊天 run；本次 model call 不注入 RFEM MCP tools，agent 应明确说明 RFEM MCP server 当前不可用。
9. 前端 RFEM MCP tool 启用/禁用以 FastMCP server-level visibility 为唯一运行时事实源；disabled tool 对 Agent Server 不可见且不可调用。
10. Tauri 只发起本地 visibility control 动作；实际 `mcp.enable()` / `mcp.disable()` 必须在运行中的 `dlubal-rfem` FastMCP server 进程内执行。

## 4. 非目标

本设计明确不做：

- 不实现用户自管理 MCP server 列表。
- 不实现多 MCP endpoint 配置。
- 不通过 assistant-ui run context 传递 MCP endpoint。
- 不通过 Agent Server 环境变量覆盖 RFEM MCP endpoint。
- 不把 `%APPDATA%/OpenDesign/mcp-server-config/current.json` 或任何 Desktop Host runtime 文件作为 Agent Server MCP tools 来源。
- 不维护自定义 MCP manifest、tool-contracts、重复 schema 系统或私有工具协议。
- 不在 Tauri 层执行模型工具、维护 Agent 状态机、实现 HITL 策略或复制 MCP tool schema。
- 不把 RFEM MCP tools 加入 `create_deep_agent(..., tools=[...])` 的静态 tools。
- 不用 `create_deep_agent(..., interrupt_on=...)` 管理 RFEM 动态 MCP tools；静态 Deep Agents 内置工具仍可继续使用 `interrupt_on`。
- 不做跨 run、跨 thread 或长生命周期 MCP tool cache。
- 不做真实 RFEM E2E 自动化验收；真实 RFEM 仍需要本机 RFEM 环境和人工证据。
- 不在 Agent Server 中实现 RFEM MCP tool enabled/disabled 过滤器。
- 不通过 assistant-ui run context 传递 enabled tool 列表。
- 不用 FastMCP per-session visibility 实现前端全局工具开关；per-session visibility 只保留给未来真正的会话级渐进暴露场景。
- 不用重启 FastMCP server 作为单个 tool toggle 的默认机制。

## 5. 架构边界

### 5.1 Desktop/Tauri

Desktop/Tauri 是本地 RFEM FastMCP server 的生命周期控制面：

- install
- start
- stop
- health check
- fixed port/process supervision
- 用户可见状态展示
- 当前可见 MCP tools 展示
- 通过本地控制入口请求 FastMCP server-level visibility 变更

Desktop/Tauri 不负责：

- 读取或生成 LangChain tool schema
- 注册 Agent Server tools
- 执行 RFEM MCP tools
- 计算 HITL policy
- 传递 MCP endpoint 给 Agent Server
- 作为 Agent Server MCP tools source
- 在 Tauri 内保存并执行自定义 tool enabled/disabled 过滤

固定 endpoint 是产品约束：

```txt
http://127.0.0.1:8765/mcp
```

Tauri 必须把 `dlubal-rfem` FastMCP server 绑定到本机 loopback，并在 health UI 中展示是否可用。Agent Server 只探测该固定 endpoint。

前端工具开关流程必须落在 FastMCP server-level visibility：

```txt
assistant-ui toggle
  -> Tauri command
  -> local FastMCP custom route on 127.0.0.1:8765
  -> running dlubal-rfem process calls mcp.enable(names={"<name>"}, components={"tool"})
     or mcp.disable(names={"<name>"}, components={"tool"})
  -> later tools/list and Agent Server get_tools() only see enabled tools
```

### 5.2 Agent Server

Agent Server 是 LangGraph / Deep Agents 应用边界：

- 只导出 `agent`。
- `create_deep_agent(...)` 保持官方参数组装层。
- RFEM MCP tools 通过 middleware 运行时接入。
- 运行时错误和 HITL 均通过 LangChain / LangGraph 官方机制表达。

`apps/agent-server/app/agent/params/` 仍只负责 `create_deep_agent(...)` 官方参数适配，不演变成自研 MCP config framework、connector registry、domain router 或 workflow runtime。

### 5.3 MCP Server

`apps/mcp-servers/dlubal-rfem` 是独立 FastMCP package：

- Tool name、schema、description 由 FastMCP 暴露。
- Tool annotations 由 `@mcp.tool(annotations=...)` 声明。
- Tool tags 由 `@mcp.tool(tags=...)` 声明，用于 UI 分组和未来批量 visibility 操作。
- Tool enable/disable 由 FastMCP server/provider visibility API 管理。
- 本地 visibility control route 由 FastMCP `@mcp.custom_route(...)` 提供，并在 route handler 内调用同一进程内的 `mcp.enable()` / `mcp.disable()`。
- Tool 行为和安全语义尽量用 MCP standard annotations 表达。
- 不维护 OpenDesign 私有 manifest 或重复 schema。

FastMCP annotations 是客户端策略输入，但不是唯一安全边界。Agent Server 必须把缺失或不明确 metadata 按保守规则处理。
FastMCP visibility 是工具启用/禁用的运行时事实源。disabled tool 不应出现在 MCP `tools/list` 中，也不应被 `call_tool` 成功调用。

## 6. 目标运行流程

```mermaid
sequenceDiagram
    participant User as "User"
    participant UI as "assistant-ui"
    participant Tauri as "Tauri"
    participant MCP as "dlubal-rfem FastMCP"
    participant Agent as "Agent Server"
    participant LC as "LangChain Middleware"
    participant LG as "LangGraph HITL"

    User->>Tauri: 启动 RFEM 后启动 FastMCP server
    Tauri->>MCP: start on 127.0.0.1:8765
    Tauri-->>UI: health/status
    User->>UI: 发送 RFEM 任务
    UI->>Agent: LangGraph stream run
    Agent->>LC: wrap_model_call
    LC->>MCP: MultiServerMCPClient.get_tools()
    MCP-->>LC: MCP tools + annotations
    LC->>Agent: request.override(tools = static + MCP tools)
    Agent-->>UI: model emits MCP tool call
    Agent->>LC: wrap_tool_call
    LC->>MCP: re-discover / resolve tool by exact name
    LC->>LG: interrupt if annotations require review
    LG-->>UI: approval request
    UI->>LG: Command(resume=approve/edit/reject)
    LC->>MCP: execute approved MCP tool
    MCP-->>LC: result
    LC-->>Agent: ToolMessage
    Agent-->>UI: final response / more stream
```

前端工具可见性管理流程：

```mermaid
sequenceDiagram
    participant User as "User"
    participant UI as "assistant-ui"
    participant Tauri as "Tauri"
    participant MCP as "dlubal-rfem FastMCP"
    participant Agent as "Agent Server"

    User->>UI: 关闭 dlubal_rfem_run_rfem_script
    UI->>Tauri: set_mcp_tool_visibility(serverId, toolName, enabled=false)
    Tauri->>MCP: POST local custom route with tool key
    MCP->>MCP: mcp.disable(names={"dlubal_rfem_run_rfem_script"}, components={"tool"})
    MCP-->>Tauri: updated visible tools snapshot
    Tauri-->>UI: 展示 run_rfem_script 已禁用
    Agent->>MCP: later MultiServerMCPClient.get_tools()
    MCP-->>Agent: tools/list excludes disabled tool
```

## 7. Agent Server Middleware

新增目标组件：

```txt
RuntimeMCPToolsMiddleware(AgentMiddleware)
```

职责：

- 在 `wrap_model_call` 中运行时发现 RFEM MCP tools。
- 在 `wrap_tool_call` 中运行时识别、审批和执行 RFEM MCP tools。
- 对不可用 endpoint、工具不存在、transport/session 错误生成可恢复的 tool error message，让 agent 能继续解释问题。
- 不持久化 MCP client、MCP session、tool object 或 endpoint state。

### 7.1 固定 server config

Agent Server 内部使用常量：

```python
RFEM_MCP_SERVER_NAME = "dlubal_rfem"
RFEM_MCP_ENDPOINT = "http://127.0.0.1:8765/mcp"
```

连接形态：

```python
client = MultiServerMCPClient(
    {
        RFEM_MCP_SERVER_NAME: {
            "transport": "http",
            "url": RFEM_MCP_ENDPOINT,
        }
    },
    tool_name_prefix=False,
)
```

约束：

- `tool_name_prefix=False`。
- Agent Server 保留 FastMCP 暴露的原始 tool name。
- Server name 只用于 MCP client 内部连接，不参与工具名拼接。
- 工具名冲突第一版不处理为多 server 问题；因为第一版只有一个固定 RFEM MCP endpoint。

### 7.2 `wrap_model_call`

行为：

1. 每次 model call 前创建新的 `MultiServerMCPClient`。
2. 调用 `await client.get_tools()` 发现当前 endpoint 暴露的 tools。
3. 将发现的 MCP tools 追加到本次 `request.tools`。
4. 调用 `handler(request.override(tools=...))`。

FastMCP visibility 语义：

- `get_tools()` 只能返回 FastMCP 当前可见 tools。
- 被用户禁用的 tools 不应被注入模型请求。
- Agent Server 不再额外读取 enabled/disabled 配置，也不做二次过滤。

失败策略：

- 如果 endpoint 未启动、RFEM 未启动、transport 失败、session 建立失败或 tool discovery 失败：
  - 记录结构化日志/trace。
  - 本次 model call 不注入 RFEM MCP tools。
  - 不触发 interrupt。
  - 不让 run 因 discovery 失败整体中断。

这保证用户未启动 RFEM/FastMCP 时仍可普通聊天，agent 可解释“当前 RFEM MCP server 不可用，请在 Desktop/Tauri 中启动”。

### 7.3 `wrap_tool_call`

行为：

1. 读取 `request.tool_call["name"]`。
2. 尝试从固定 endpoint 重新发现 RFEM MCP tools。
3. 若 exact tool name 不属于当前发现的 RFEM MCP tools：
   - 对静态工具调用继续交给 `handler(request)`。
4. 若 exact tool name 属于 RFEM MCP tools：
   - 读取该 tool 的 `metadata` / annotations。
   - 按 annotations 计算 HITL policy。
   - 必要时调用 LangGraph `interrupt(...)`。
   - 根据 resume decision 执行、编辑后执行或拒绝。
   - 返回标准 `ToolMessage` 或 `Command`。

失败策略：

- 如果 model call 阶段曾看到工具，但 tool call 阶段 endpoint 已停止或工具已消失：
  - 返回该 tool call 对应的 error `ToolMessage`。
  - 内容说明 RFEM MCP server/tool 当前不可用、已禁用或已变化，建议用户重新启用、重新启动或重试。
  - 不把本地 process 管理交给 Agent Server。
- 如果工具因 FastMCP visibility 被禁用，Agent Server 不得绕过 `tools/list` 去调用隐藏工具。

### 7.4 缓存策略

第一版不做持久缓存：

- 不跨 run 缓存 tools。
- 不跨 thread 缓存 tools。
- 不把 tools 写入 checkpoint。
- 不把 MCP client/session 保存在全局变量。
- 不依赖 `wrap_model_call` 和 `wrap_tool_call` 之间的可变共享状态保证正确性。

允许实现一个 request-local 或 invocation-local 的短生命周期优化，但必须满足：

- 仅用于减少同一次执行内的重复 discovery。
- 不能成为正确性前提。
- 不暴露给 checkpoint。
- 不导致并发 thread 之间串工具列表。

## 8. HITL Policy

### 8.1 Policy 来源

RFEM MCP dynamic tools 的 policy 来源是 FastMCP MCP annotations，经 `langchain-mcp-adapters` 转换后进入 LangChain tool metadata。

Agent Server 不再使用 RFEM tool name prefix 判断 side-effect/delete：

```txt
dlubal_rfem_create_*
dlubal_rfem_update_*
dlubal_rfem_delete_*
dlubal_rfem_run_*
```

现有 `apps/agent-server/app/agent/params/interrupt_on/policy.py` 中的 RFEM prefix 策略应在实现阶段移除。该文件如继续存在，只能服务静态已知工具，例如 `write_file`、`edit_file` 等 Deep Agents/local tools；RFEM MCP 动态工具不进入这里。

### 8.2 Annotation 字段

第一版使用 MCP standard annotations：

| 字段 | 来源 | 用途 |
| --- | --- | --- |
| `title` | FastMCP annotation | 用户可见标题、审批 UI 展示 |
| `readOnlyHint` | FastMCP annotation | 是否可直接执行 |
| `destructiveHint` | FastMCP annotation | 是否禁止 edit、只允许 approve/reject |
| `idempotentHint` | FastMCP annotation | trace/UI 信息；第一版不跳过 HITL |
| `openWorldHint` | FastMCP annotation | trace/UI 信息；第一版不单独触发 HITL |

保守默认：

```txt
readOnlyHint missing/null -> False
destructiveHint missing/null on non-readonly tool -> True
```

缺失 annotations 的非 read-only tool 默认按 destructive 处理。

### 8.3 Policy 矩阵

| 条件 | 执行策略 | allowed_decisions |
| --- | --- | --- |
| `readOnlyHint == True` | 直接执行 | 无 interrupt |
| `readOnlyHint != True` 且 `destructiveHint == False` | 执行前 interrupt | `approve`, `edit`, `reject` |
| `readOnlyHint != True` 且 `destructiveHint == True` | 执行前 interrupt | `approve`, `reject` |
| metadata 缺失或无法解析 | 执行前 interrupt，按 destructive | `approve`, `reject` |

`respond` 不用于 RFEM MCP tools。`respond` 只保留给未来真正的 `ask_user` / elicitation 类工具。

### 8.4 Resume 语义

审批结果按 LangGraph / LangChain HITL 语义处理：

- `approve`：用原始 tool args 执行。
- `edit`：只在 policy 允许 edit 时接受；用 edited args 执行。
- `reject`：不执行 MCP tool，返回拒绝类 ToolMessage，让模型向用户解释操作已取消。
- `respond`：RFEM MCP tools 不接受；若收到应视为 invalid decision 并拒绝执行。

编辑必须保持工具名不变。第一版不允许通过 edit 把一个 RFEM MCP tool call 改成另一个 tool name。

## 9. FastMCP Server Annotation 与 Visibility 要求

`apps/mcp-servers/dlubal-rfem` 每个 tool 必须声明合适 annotations。

示例形态：

```python
from fastmcp import FastMCP
from mcp.types import ToolAnnotations

mcp = FastMCP("dlubal-rfem")

@mcp.tool(
    annotations=ToolAnnotations(
        title="Read RFEM model summary",
        readOnlyHint=True,
        openWorldHint=True,
    )
)
def read_model_summary() -> dict:
    """Read the current RFEM model summary."""
    ...

@mcp.tool(
    annotations=ToolAnnotations(
        title="Create RFEM member",
        readOnlyHint=False,
        destructiveHint=False,
        idempotentHint=False,
        openWorldHint=True,
    )
)
def create_member(...) -> dict:
    """Create a member in the current RFEM model."""
    ...
```

RFEM tool 分类要求：

| Tool 类别 | annotations | HITL |
| --- | --- | --- |
| 读取模型、读取选择、读取状态 | `readOnlyHint=True` | 不 interrupt |
| 创建对象 | `readOnlyHint=False`, `destructiveHint=False` | approve/edit/reject |
| 更新对象 | `readOnlyHint=False`, `destructiveHint=False` | approve/edit/reject |
| 删除对象 | `readOnlyHint=False`, `destructiveHint=True` | approve/reject |
| 关闭模型、清空模型、重置状态 | `readOnlyHint=False`, `destructiveHint=True` | approve/reject |
| `run_calculation` | `readOnlyHint=False`, `destructiveHint=False` | approve/edit/reject |
| `run_rfem_script` | `readOnlyHint=False`, `destructiveHint=True` | approve/reject |

`run_calculation` 第一版按非只读、非 destructive 执行工具处理，因为它会改变外部系统状态但不应等同于删除/清空/任意脚本。  
`run_rfem_script` 第一版按 destructive/high-risk 执行工具处理，因为它可能绕过结构化参数和可预期操作边界。

### 9.1 Tool tags

每个 RFEM tool 应声明 tags，用于前端分组、批量展示和未来 tag-based visibility。

推荐 tags：

| Tool 类别 | tags |
| --- | --- |
| 读取模型、读取选择、读取状态 | `{"rfem", "read"}` |
| 创建对象 | `{"rfem", "write", "create"}` |
| 更新对象 | `{"rfem", "write", "update"}` |
| 删除对象 | `{"rfem", "destructive", "delete"}` |
| 关闭模型、清空模型、重置状态 | `{"rfem", "destructive"}` |
| `run_calculation` | `{"rfem", "execute", "calculation"}` |
| `run_rfem_script` | `{"rfem", "execute", "script", "destructive"}` |
| schema/catalog tools | `{"rfem", "read", "schema"}` |

第一版单工具开关使用 component key，不使用 tag 批量开关作为默认 UI 行为。

### 9.2 Server-level visibility

`dlubal-rfem` FastMCP server 必须使用 FastMCP v3 server-level visibility API：

```python
mcp.disable(names={"dlubal_rfem_run_rfem_script"}, components={"tool"})
mcp.enable(names={"dlubal_rfem_run_rfem_script"}, components={"tool"})
```

约束：

- 单工具 toggle 在 FastMCP server 内使用 `names={"<tool_name>"}, components={"tool"}`；local route 和 UI snapshot 可以继续使用稳定展示 key `tool:<tool_name>`。
- 第一版使用 blocklist 模式；默认所有 tools enabled，用户禁用的 tools 被隐藏。
- 第一版不使用 `only=True` allowlist 作为前端逐项开关机制。
- disabled tool 必须从 `list_tools` / MCP `tools/list` 消失。
- disabled tool 不得被 `call_tool` 成功调用。
- FastMCP visibility state 是运行中 server 的状态；Agent Server 不复制该状态。
- 重新启动 FastMCP server 后是否恢复用户开关属于 Desktop/Tauri 产品状态恢复问题；恢复时也必须通过 `mcp.enable()` / `mcp.disable()` 重新应用到 FastMCP server，而不是让 Agent Server 过滤。

### 9.3 Local visibility control route

`dlubal-rfem` FastMCP server 应提供本地-only custom route 承载 visibility control。该 route：

- 使用 FastMCP 官方 `@mcp.custom_route(...)`。
- 绑定在同一 `127.0.0.1:8765` HTTP server 上。
- 只接受 tool component key 或 tool name，并在 server 进程内归一化为 tool name。
- 只调用 `mcp.enable(names={...}, components={"tool"})` / `mcp.disable(names={...}, components={"tool"})`。
- 返回更新后的 visible tools snapshot，供 Tauri/前端刷新 UI。
- 不是 MCP tool，不进入 `tools/list`，不暴露给 Agent Server tool calling。
- 不执行 RFEM 业务动作。

Custom routes 在 FastMCP 官方文档中主要用于 health、status 和简单 webhook/control 场景。第一版只允许本机 loopback 调用；不支持远程 visibility control。

## 10. Agent Assembly 变化

目标变化：

```txt
create_deep_agent(
  tools = static LangChain / Deep Agents tools only,
  middleware = existing middleware + RuntimeMCPToolsMiddleware(...),
  interrupt_on = static known tools only,
  ...
)
```

需要移除的旧路径：

- Agent Server 启动期读取 MCP config 后 `load_mcp_tools(...)` 并放入 `tools`。
- 用 MCP tool names 生成 `interrupt_on`。
- RFEM side-effect/delete prefix policy。
- Agent Server 对 `%APPDATA%/OpenDesign/mcp-server-config/current.json` 的依赖。
- `OPENDESIGN_MCP_SERVER_CONFIG_PATH` 或类似环境变量作为 Agent Server MCP tools 来源。

保留的路径：

- 静态 native tools。
- Deep Agents 内置 tools。
- 静态工具的 `interrupt_on`。
- Model allowlist/runtime context/checkpointer/response format/subagents/backend/skills 等官方参数。

## 11. assistant-ui / Desktop 行为

assistant-ui 不传 endpoint：

- 不传 `context.mcp_servers`。
- 不传 `http://127.0.0.1:<port>/mcp`。
- 不从 UI run context 改写 Agent Server RFEM MCP endpoint。

assistant-ui 负责：

- 展示 Tauri 提供的本地 RFEM MCP server 状态。
- 展示当前 FastMCP 可见 tools。
- 通过 Tauri command 请求启用/禁用 RFEM MCP tools。
- 发送用户消息到 LangGraph Agent Server。
- 展示 LangChain stream messages/tool calls。
- 展示 HITL interrupt approval UI。
- 提交 `Command(resume=...)` 语义的 approve/edit/reject。

assistant-ui 不负责：

- 直接调用 FastMCP visibility route。
- 将 enabled tool list 传给 Agent Server。
- 在前端过滤 Agent Server tools。
- 复制或持久化 MCP schema。

Tauri 负责：

- 通过 MCP `tools/list` 或本地 visibility route 返回值展示当前可见 tools。
- 把用户 toggle 转换为本地 visibility control 请求。
- 在 FastMCP server 重启后，如产品需要恢复用户开关，则重新调用 visibility control route 应用状态。

Tauri health 状态和 Agent Server runtime discovery 是两个边界：

- Tauri health 用于用户可见状态和启动/停止控制。
- Agent Server 每次 model/tool call 自己探测固定 MCP endpoint。
- UI 显示“已启动”不等于 Agent Server 必须信任缓存；实际工具可用性以运行时 discovery 为准。
- UI 显示“已禁用”来自 FastMCP visibility state；实际 agent 可用工具仍以运行时 discovery 为准。

## 12. Error Handling

### 12.1 Endpoint 不可用

条件：

- RFEM 未启动。
- FastMCP server 未启动。
- 端口未监听。
- `/mcp` transport/session 建立失败。
- discovery 超时。

策略：

- `wrap_model_call` 不注入 RFEM MCP tools。
- 不触发 HITL。
- 不阻断普通 agent run。
- 记录日志/trace。
- agent 应回复用户：当前 RFEM MCP server 不可用，需要先在 Desktop/Tauri 中启动 RFEM 和 FastMCP server。

### 12.2 Tool call 时不可用

条件：

- model call 阶段工具可见，但执行前 server 停止。
- 工具在执行前消失或 schema 改变。
- 用户在 model call 后、tool call 前禁用了该工具。
- MCP transport/session 执行失败。

策略：

- 返回 error `ToolMessage`。
- 让模型继续生成可读解释。
- 不自动启动 server。
- 不读取 Tauri process state。
- 不绕过 FastMCP visibility 调用隐藏工具。

### 12.3 Tool execution error

MCP tool 自身返回业务错误时：

- 按 `langchain-mcp-adapters` 标准 tool error 语义返回给模型。
- Agent Server 不把业务错误改写成成功。
- 需要在 trace 中记录 tool name、args 摘要、annotations、decision 和错误类型。

## 13. 安全约束

- RFEM FastMCP endpoint 必须绑定 `127.0.0.1`。
- 第一版不支持远程 MCP endpoint。
- 第一版不支持用户输入 endpoint。
- 第一版不支持环境变量覆盖 endpoint。
- 缺失 annotations 的非 read-only tool 按 destructive 审批。
- `run_rfem_script` 不允许 edit，只允许 approve/reject。
- `respond` 不用于 RFEM MCP tools。
- Agent Server 不启动、停止、kill 或重启 RFEM/FastMCP 进程。
- Agent Server 不读取 Desktop Host 私有 process id、cwd、env、command、port registry。
- Agent Server 不绕过 FastMCP `tools/list` 调用 disabled tools。
- Visibility control route 只绑定本机 loopback，不支持远程调用。
- Visibility control route 不接收 arbitrary command、Python code、process id、cwd、env 或 endpoint。

## 14. Trace / Observability

每次 runtime discovery 和 MCP tool execution 应记录结构化信息：

- endpoint key：固定 `dlubal_rfem`
- endpoint url：`http://127.0.0.1:8765/mcp`
- discovery success/failure
- discovered tool names
- selected tool name
- annotations snapshot
- normalized policy decision
- allowed decisions
- user decision
- edited args 是否发生
- execution success/failure
- transport/session/tool error 类型
- visibility snapshot revision 或 visible tool names 摘要
- tool unavailable 原因是否为 endpoint unavailable、tool missing 或 likely disabled

不得在 trace 中记录敏感本地 process env、RFEM license 信息或不必要的大型模型数据。

## 15. 验收标准

### 15.1 Agent Server 单元测试

需要覆盖：

1. `wrap_model_call` 在 endpoint 不可用时不抛出，且不注入 MCP tools。
2. `wrap_model_call` 在 fake MCP endpoint 可用时注入 tools。
3. 注入工具保留 FastMCP 原始 tool name，不加 server prefix。
4. `readOnlyHint=True` 工具不 interrupt。
5. `readOnlyHint=False, destructiveHint=False` 工具 interrupt，允许 `approve/edit/reject`。
6. `readOnlyHint=False, destructiveHint=True` 工具 interrupt，只允许 `approve/reject`。
7. metadata 缺失工具按 destructive 处理，只允许 `approve/reject`。
8. `respond` 对 RFEM MCP tools 无效。
9. `edit` 不能改变 tool name。
10. tool call 阶段 endpoint 消失时返回 error ToolMessage，而不是让 Agent Server 管理进程。
11. 静态 tools 仍交给原有 handler。
12. Agent assembly 不再把 RFEM MCP tools 加入 `create_deep_agent(..., tools=...)`。
13. Agent assembly 不再用 MCP tool names 生成 `interrupt_on`。
14. Agent Server 不读取 `current.json` 或 MCP config 作为 RFEM MCP tools 来源。
15. Agent Server 不接受环境变量覆盖 RFEM MCP endpoint。
16. Agent Server 对已被 FastMCP visibility 隐藏的 tool 不做二次恢复或绕过调用。

### 15.2 FastMCP Server 测试

需要覆盖：

1. 每个 RFEM tool 都有 annotations。
2. read tools 标记 `readOnlyHint=True`。
3. create/update tools 标记 `readOnlyHint=False, destructiveHint=False`。
4. delete/close/reset tools 标记 `readOnlyHint=False, destructiveHint=True`。
5. `run_calculation` 标记 `readOnlyHint=False, destructiveHint=False`。
6. `run_rfem_script` 标记 `readOnlyHint=False, destructiveHint=True`。
7. FastMCP 暴露的 tool metadata 能被 `langchain-mcp-adapters` 转入 LangChain tool metadata。
8. 每个 RFEM tool 都有 tags。
9. `mcp.disable(names={"<name>"}, components={"tool"})` 后该 tool 不出现在 `list_tools`。
10. `mcp.disable(names={"<name>"}, components={"tool"})` 后该 tool 不能被 `call_tool` 成功调用。
11. `mcp.enable(names={"<name>"}, components={"tool"})` 后该 tool 重新出现在 `list_tools`。
12. 第一版不使用 `only=True` 作为单工具 toggle 默认路径。
13. Local visibility control route 调用的是同一进程内 `mcp.enable()` / `mcp.disable()`。
14. Local visibility control route 不进入 MCP `tools/list`。

### 15.3 Desktop/Tauri 测试

需要覆盖：

1. Tauri 启动 `dlubal-rfem` FastMCP server 时使用固定端口 `8765`。
2. Health UI 展示 server 可用/不可用。
3. Desktop/Tauri 不把 endpoint 作为 assistant-ui run context 传给 Agent Server。
4. Desktop/Tauri 不执行 RFEM MCP tool。
5. Desktop/Tauri 不复制 MCP tool schema。
6. Desktop/Tauri 可以展示 FastMCP 当前可见 tools。
7. Desktop/Tauri tool toggle 通过 local FastMCP visibility control route 生效。
8. 禁用 tool 后刷新 `tools/list` 不再返回该 tool。
9. 启用 tool 后刷新 `tools/list` 重新返回该 tool。
10. Desktop/Tauri 不把 enabled tool list 传给 Agent Server。

## 16. 推荐验证命令

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest -q

cd D:\AI\Opendesign\apps\mcp-servers\dlubal-rfem
uv run --extra test python -m pytest -q

cd D:\AI\Opendesign\apps\desktop-host
npm test
npm run build

cd D:\AI\Opendesign\apps\desktop-host\src-tauri
cargo test
cargo check
```

实现完成后再运行：

```powershell
cd D:\AI\Opendesign
.\scripts\smoke-mainline-local.ps1
```

## 17. 迁移影响

需要更新或废弃的当前实现点：

- `apps/agent-server/app/agent/params/tools/mcp.py`
  - 不再作为 RFEM MCP tools 启动期加载入口。
  - 如保留，只能用于未来静态 MCP config 场景，不能用于本 spec 的 RFEM runtime path。
- `apps/agent-server/app/agent/params/assembly.py`
  - 不再传入 `mcp_server_config` 作为 RFEM MCP tools source。
  - `tools` 只包含静态 tools。
  - `middleware` 添加 `RuntimeMCPToolsMiddleware`。
  - `interrupt_on` 只覆盖静态已知 tools。
- `apps/agent-server/app/agent/params/interrupt_on/policy.py`
  - 移除 RFEM prefix hardcode。
  - RFEM dynamic tools 改由 runtime middleware + annotations policy 管理。
- Desktop/Tauri `current.json` / MCP config 写入路径
  - 不再作为 Agent Server RFEM MCP tools source。
  - 若保留，只能作为 Desktop/Tauri 私有状态或未来外部客户端配置能力；本 spec 不依赖它。
- `apps/mcp-servers/dlubal-rfem/dlubal_rfem_mcp_server/app.py`
  - 每个 tool 增加 `annotations` 和 `tags`。
  - 新增本地 visibility control custom route，route 内部调用 `mcp.enable()` / `mcp.disable()`。
- Desktop/Tauri MCP commands
  - 新增 list visible tools / set tool visibility 相关 command。
  - command 通过本地 FastMCP custom route 改变 server-level visibility。
  - 不在 Tauri 自建 tool schema 或执行过滤器。
- 架构文档
  - 需要同步更新“Agent Server 读取 official MCP config”的旧描述。
  - 新事实源应写为：RFEM 第一方 MCP provider 使用固定 local endpoint + runtime discovery + FastMCP server-level visibility。

## 18. 待确认后续事项

本 spec 已确认第一版路线：

- 固定 endpoint：`http://127.0.0.1:8765/mcp`
- 无 Agent Server 环境变量覆盖
- 无 `current.json` / MCP config source
- 无 assistant-ui endpoint context
- 无预注册 RFEM MCP tools
- `tool_name_prefix=False`
- 每次运行时探测，不做持久缓存
- FastMCP annotations 驱动 RFEM MCP HITL
- FastMCP server-level visibility 作为 RFEM MCP tool 启用/禁用事实源
- 前端单工具开关通过 local route 传入 tool name 或稳定 UI key `tool:<tool_name>`；FastMCP server 内部调用 `mcp.enable()` / `mcp.disable()` 时使用 `names={"<tool_name>"}, components={"tool"}`
- Tauri 通过 FastMCP local custom route 请求 visibility 变更
- Agent Server 不做 enabled/disabled 二次过滤
- `run_calculation` 为非 read-only、非 destructive
- `run_rfem_script` 为非 read-only、destructive/high-risk
- RFEM MCP tools 不支持 `respond`

后续如要支持多 MCP server、用户自定义 MCP、远程 MCP、auth、stateful MCP session、per-session visibility 或工具缓存，需要另写 spec，不混入本第一版。
