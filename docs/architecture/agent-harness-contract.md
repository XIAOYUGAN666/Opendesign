# Agent Harness Contract

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-06-28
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
enabled_mcp_servers
feature_flags
```

相对日期、实时查询、HITL resume 和 trace 都必须使用 runtime context，不得使用模型知识库截止日期替代当前日期。

## Mainline Assembly

Agent Server 的 `make_agent` 只负责把这些官方参数交给 `create_deep_agent(...)`：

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
response_format
context_schema
```

`apps/agent-server/app/agent/params/` 是唯一的 `create_deep_agent` 参数适配包。`params/assembly.py` 汇总 kwargs，`params/coverage.py` 覆盖官方完整参数签名并标记哪些 active、哪些依赖官方默认、哪些由 LangGraph Agent Server runtime 管理。根目录只允许官方 18 个参数目录；参数目录内部可以有服务该参数的实现文件。该包不得演化成自研配置框架、agent runtime、业务连接器系统、领域选择器或 workflow router。

工具来源只包括 native LangChain tools 和 MCP adapter tools。Deep Agents skills 不是 callable tools；当前内置 skills 位于 `apps/agent-server/skills/<skill-name>/SKILL.md`，由 `CompositeBackend` + `FilesystemBackend` 挂载为 `/skills/`，并通过 filesystem permission 禁止写入 `/skills/**`。Desktop Host 的本地进程信息不进入这些参数。

## MCP Boundary

Agent Server 只读取 official MCP client config。Desktop Host 负责本地 lifecycle，并在 server 就绪后写入：

```json
{
  "servers": {
    "dlubal-rfem-mcp_server": {
      "transport": "http",
      "url": "http://127.0.0.1:<port>/mcp"
    }
  }
}
```

启动命令、工作目录、环境变量、端口分配和进程 id 属于 Desktop Host 私有 runtime state。

## HITL

高风险 tool call 必须通过 Deep Agents / LangGraph interrupt-resume。允许的用户决定：

```txt
approve
edit
reject
respond
```

前端只提交 resume payload；后端根据当前 run 上下文和 tool call 决定是否继续。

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
- 新 MCP server 必须位于 `apps/mcp-servers/<provider>`，提供 FastMCP server、`pyproject.toml`、tests 和 Desktop Host lifecycle adapter。
- Native LangChain tools 的 `tools=` 参数 owner 是 `apps/agent-server/app/agent/params/tools/`；MCP tools 继续由外部 MCP server 暴露，并通过 `app/agent/params/tools/mcp.py` 的 official MCP config loader 加载。
- Deep Agents skills 的唯一内置磁盘入口是 `apps/agent-server/skills/<skill-name>/SKILL.md`；`app/agent/skills` 不使用，skills 不和 callable tools 混放。
- 删除旧字段必须删除 reader/writer/facade/test，不保留静默兼容层。
- Knowledge/RAG、长期记忆和 user-managed MCP 必须由单独计划落地。
