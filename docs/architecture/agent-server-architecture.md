# Agent Server 架构说明

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-06-25
Scope: `apps/agent-server`

Agent Server 是 OpenDesign 的 LangGraph 应用边界。它不再把旧 Tool Registry 当作最高控制面，而是读取 Capability Registry、Tool Runtime State、Harness Policy 和 Workflow Profile，构建 Governance Graph，并把 Deep Agent 作为复杂开放式任务 route。

## 分层职责

Agent Server 负责：

- 读取 `OPENDESIGN_CAPABILITY_REGISTRY_PATH` 指向的 Capability Registry。
- 读取 `OPENDESIGN_TOOL_RUNTIME_STATE_PATH` 指向的 Tool Runtime State。
- 构建统一 Tool Inventory，把 metadata、runtime 状态和 handler 分离。
- 用 Governance Graph 执行 normalize、classify、capability detection、policy resolution、tool visibility、workflow route、HITL、trace。
- 用 LangChain middleware 执行动态 prompt、工具选择、动态能力工具、预算、错误策略、final interrupt。
- 通过 MCP session manager 加载 running provider 的 MCP tools。
- 加载产品内置 Deep Agents skills。

Agent Server 不负责：

- 启动或停止桌面软件、MCP server 或 Tauri 进程。
- 写 Capability Registry 或 Tool Runtime State。
- 把前端开关当作最终授权。
- 在普通 node 内部手动调用裸 Deep Agent 并绕过 Governance Graph。
- 读取用户本地 `.agents/skills` 作为产品内置技能。

## 关键模块

```txt
apps/agent-server/app/
  agent/
    agent.py                         # graph factory
    governance/                      # 顶层 Governance Graph
    policy/                          # Harness Policy 与 interrupt resolver
    tools/                           # inventory / visibility / executor / dynamic runtime
    workflows/                       # deterministic workflows
    middleware/                      # LangChain middleware stack
    deep_agent/factory.py            # Deep Agent run contract
  capability_runtime/                # Capability Registry reader/schema
  tool_runtime/                      # Tool Runtime State reader/schema
  mcp/session_manager.py             # MCP session 生命周期
  evals/                             # trace-based eval runner
```

## Source Of Truth

```txt
Capability Registry = 已安装或内置的能力资产目录
Tool Runtime State  = provider status、endpoint、sessionMode、tool enabled、runtime revision、tool action/risk
Harness Policy      = 当前任务允许的 domain/action/risk、预算、错误策略、审批策略、route
Workflow Profile    = 确定性 workflow 的组合步骤
Tool Inventory      = 运行时可治理工具索引，不是持久控制面
```

Tool Runtime State 的工具级 `action` 和 `risks` 必须来自 provider manifest 或内置工具定义。后端不得从工具名猜风险，也不得只取 capability 的第一个 action 作为工具 action。

## Graph Factory

`langgraph.json` 指向：

```txt
app/agent/agent.py:make_agent
```

创建流程：

```txt
make_agent()
  -> load_settings()
  -> configure_observability()
  -> create_model_catalog()
  -> read_capability_registry()
  -> read_tool_runtime_state()
  -> load_tool_inventory(capability_registry, runtime_state)
  -> create_governed_deep_agent(...)
  -> create_governance_graph(
       default_capability_registry,
       default_tool_runtime_state,
       default_inventory
     )
```

LangGraph Agent Server 运行环境提供 thread/run/stream/checkpoint persistence。生产部署在 Agent Server 下不手动绑定 `InMemorySaver`；只有直接 Python invoke 的单元测试才注入 `InMemorySaver`。

## Tool Loading

工具加载分两类：

- Mode A：schema 在 graph 创建时已知。native、frontend 和 manifest 工具进入初始 Tool Inventory，模型调用前由 visibility/policy 过滤。
- Mode B：工具在运行时才发现。`DynamicCapabilityToolsMiddleware` 使用 `wrap_model_call` 注入工具 schema，并用 `wrap_tool_call` 绑定 handler。动态工具缺少 capability metadata 时不可见。

所有工具执行前都必须重新校验：

- provider running；
- tool enabled；
- capability exists；
- policy allows domain/action/risk；
- budget available；
- approval decision valid。

## MCP Session

`app/mcp/session_manager.py` 接收 `McpRuntimeProviderSpec`：

```txt
providerId
endpoint
sessionMode
runtimeRevision
```

stateless provider 使用 `MultiServerMCPClient(...).get_tools()`；stateful provider 使用持久 session，并在 provider 停止、endpoint 变化或 revision 变化时关闭旧 session。

## HITL

Final interrupt 不复用旧 `interrupt_on` map。运行时合成：

```txt
Capability Registry metadata
Tool Runtime State
Harness Policy
runtime environment
tool action/risk
provider/resource profiles
```

执行顺序：

```txt
revalidate runtime/policy/budget
-> interrupt(payload)
-> validate resume decision and edited args
-> revalidate runtime/policy/budget
-> execute or reject/respond
```

`approve`、`edit`、`reject`、`respond` 都由后端最终裁决；前端只提交用户决定，不能直接执行工具。

## Trace And Eval

每次 run 需要形成 OpenDesign trace record，至少能回答：

- 为什么这样分类；
- 为什么需要这些能力；
- 为什么某工具可见或隐藏；
- 为什么选择 deterministic workflow 或 Deep Agent；
- 为什么需要审批；
- 为什么错误后停止、重试或返回。

`app/evals/runner.py` 的 canary 基于 trace 断言行为，不只比对最终文本。

## Skills

产品内置 Deep Agents skills 只从 `apps/agent-server/app/agent/skills/` 加载。用户本地技能目录不是 Agent Server 产品技能来源。

## Knowledge / RAG

Knowledge 是保留 domain，但 Knowledge / RAG 子系统未在当前主计划实现。当前代码不得假装存在 retriever、vector store 或 knowledge workflow。未来接入时必须通过 Capability Registry、Tool Runtime State、Harness Policy、Workflow Profile 和 trace/eval 同一套治理入口。

## 验证

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest -q
```
