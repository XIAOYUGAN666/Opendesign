# Agent Harness Contract

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-07-30
Scope: Agent Server, Desktop Host, MCP servers, evals

本文档记录当前主线的维护契约。任何新能力、MCP server、tool、middleware 或 UI 控制项，都必须保持在 LangChain OSS mainline 边界内。

## Runtime Context

每次 run 至少维护：

```txt
thread_id
model
reasoning_effort
current_date
timezone
environment
locale
user_id / tenant_id / project_id / workspace_id
enabled_mcp_servers (reserved; not a runtime MCP endpoint source)
feature_flags
```

相对日期、实时查询、HITL resume 和 trace 都必须使用 runtime context，不得使用模型知识库截止日期替代当前日期。

## Mainline Assembly

Agent Server 模块级导出的 `agent` 在服务器进程加载 graph 时同步把这些官方参数交给一次 `create_deep_agent(...)`；它不是每个 run 的 factory：

```txt
model
tools
system_prompt
middleware
subagents
backend
skills
permissions
interrupt_on
context_schema
```

`apps/backend/agent-server/app/agent/params/` 是唯一的 `create_deep_agent` 参数适配包。`params/assembly.py` 汇总 kwargs，`params/coverage.py` 覆盖官方完整参数签名并标记哪些 active、哪些依赖官方默认、哪些由 LangGraph Agent Server runtime 管理。根目录只允许官方 18 个参数目录；参数目录内部可以有服务该参数的实现文件。该包不得演化成自研配置框架、agent runtime、业务连接器系统、领域选择器或 workflow router。

`checkpointer`、`store` 和 run lifecycle 仍由 LangGraph Agent Server 注入；编译图不能接管它们。Runtime Context 的模型选择保持在每次 model call，runtime MCP discovery/execution registry 保持按 run 建立并隔离。

工具来源只包括 native LangChain tools 和 runtime MCP adapter tools。Deep Agents skills 不是 callable tools；当前内置 skills 位于 `apps/backend/agent-server/skills/<skill-name>/SKILL.md`，由 `CompositeBackend` + `FilesystemBackend` 挂载为 `/skills/`，并通过 filesystem permission 禁止写入 `/skills/**`。Desktop Host 的本地进程信息不进入这些参数。

## MCP Boundary

Agent Server 只从本地私有 MCP config 读取 runtime MCP 连接：

```txt
apps/backend/agent-server/.mcp.json
```

Agent Server 通过 runtime MCP middleware 连接 `.mcp.json` 中声明的 loopback `http` / `sse` endpoint，不接受 MCP endpoint 环境变量覆盖，不把 MCP tools 预注册进启动期 `tools=`，也不从 Desktop Host 私有 runtime state 推断 command、cwd、env、port 或 process id。Desktop Host 负责本地 lifecycle，并通过 FastMCP custom route 查询/切换 server-level visible tools；当前不提供 per-session visibility。

已完成：

- Runtime MCP discovery/execution via LangChain middleware and run-scoped registry.
- FastMCP annotations-driven runtime MCP HITL policy.
- Desktop/Tauri visible-tool display and FastMCP server-level visibility control.

未完成：

- 用户自管理任意 MCP servers。
- Remote MCP endpoints。
- Per-session FastMCP visibility。
- 无本机 RFEM 证据的真实 RFEM E2E automation。

## HITL

高风险 tool call 必须通过 Deep Agents / LangGraph interrupt-resume。允许的用户决定：

```txt
approve
edit
reject
respond
```

前端只提交 resume payload；后端根据当前 run 上下文、tool call 和 FastMCP annotations 决定是否继续。

## Eval Contract

当前 canary case 使用结构化 expected output：

```txt
id
input
expected.must_include
expected.must_not_include
```

Eval 断言主线输出结构、禁止项和 LangSmith dataset 导出，不再依赖旧路由分类。

## Versioning Rules

- MCP tool schema、工具列表和调用协议必须来自 FastMCP / MCP 官方机制，不维护自研 manifest 副本。
- 新 MCP server 必须位于 `apps/backend/mcp-providers/<provider>`，提供 FastMCP server、`pyproject.toml`、tests 和 Desktop Host lifecycle adapter。
- Native LangChain tools 的 `tools=` 参数 owner 是 `apps/backend/agent-server/app/agent/params/tools/`；runtime MCP tools 由外部 FastMCP server 暴露，并通过 `apps/backend/agent-server/app/agent/params/middleware/runtime_mcp.py` 在 runtime 注入/执行。新增 Desktop/UI 用户自管理 MCP 或 remote MCP endpoint 必须先单独设计，不得恢复启动期 `params/tools/mcp.py` loader。
- Deep Agents skills 的唯一内置磁盘入口是 `apps/backend/agent-server/skills/<skill-name>/SKILL.md`；`app/agent/skills` 不使用，skills 不和 callable tools 混放。
- 删除旧字段必须删除 reader/writer/facade/test，不保留静默兼容层。
- Knowledge/RAG、长期记忆和 user-managed MCP 必须由单独计划落地。
