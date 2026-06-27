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
```

相对日期、实时查询、HITL resume 和 trace 都必须使用 runtime context，不得使用模型知识库截止日期替代当前日期。

## Mainline Assembly

Agent Server 的 `make_agent` 只负责把这些官方参数交给 `create_deep_agent(...)`：

```txt
model
tools
instructions
subagents
backend
interrupt_on
state_schema
context_schema
```

工具来源包括 native LangChain tools、MCP adapter tools 和明确加载的 product skills。Desktop Host 的本地进程信息不进入这些参数。

## MCP Boundary

Agent Server 只读取 official MCP client config。Desktop Host 负责本地 lifecycle，并在 server 就绪后写入：

```json
{
  "transport": "http",
  "url": "http://127.0.0.1:<port>/mcp"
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

- schema 变更必须同步 `packages/tool-contracts`、Python、Rust、TypeScript 和当前态文档。
- 新 MCP server 必须提供 manifest、tests 和 Desktop Host lifecycle adapter。
- 删除旧字段必须删除 reader/writer/facade/test，不保留静默兼容层。
- Knowledge/RAG、长期记忆和 user-managed MCP 必须由单独计划落地。
