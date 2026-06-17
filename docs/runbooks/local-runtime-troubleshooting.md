# Runbook: 本地运行排障

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-06-17
Review Due: 2026-06-28
Scope: operations

用于排查本地 Agent Server、Deep Agents stream、MCP、HITL、附件和前端连接问题。

## 1. 基础检查

```powershell
npm run agent:check
npm run agent:dev
```

Agent Server 应监听：

```text
http://127.0.0.1:2024
```

Vite 应监听：

```text
http://127.0.0.1:1420
```

## 2. `/stream/events` 或 `/commands` 不可用

当前项目依赖 LangGraph Agent Server v2 event streaming。

检查：

```powershell
npm run agent:check
```

处理：

1. 重新安装依赖：`npm run agent:deps`
2. 确认没有安装 `langgraph-cli[inmem]`
3. 重启 `npm run agent:dev`

## 3. 前端能提交但没有 token/消息流

检查：

- 浏览器请求是否连到 `VITE_LANGGRAPH_API_URL`。
- 前端是否通过 `@assistant-ui/react-langchain useStreamRuntime` 连接到 `@langchain/react useStream`。
- 后端 stream 是否包含 `messages` 和 `values`。
- 模型 provider 是否支持 token streaming。

验证：

```powershell
$env:OPENDESIGN_AGENT_E2E="1"
npx playwright test e2e/chat-runtime-e2e.spec.ts
```

## 4. Todos 不显示

当前 todos 来自 Deep Agents built-in state：

```text
stream.values.todos
```

排查：

- 后端是否仍使用 `create_deep_agent`。
- 前端 assistant-ui data part `todos` 是否收到数组。
- 不要排查旧 `agent_todos` / `todo_write` 协议；那不是当前主线。

## 5. Subagents 不显示

当前 subagent activity 来自：

```text
stream.subagents
```

排查：

- 前端 assistant-ui data part `subagents` 是否收到 subagent state。
- 后端 `build_subagents(...)` 是否仍传给 `create_deep_agent`。
- 不要查旧 team runtime 或 teammate runner 状态。

## 6. MCP 工具未生效

当前流程不是在聊天里调用 `mcp_connect`。

检查：

1. `/api/mcp/connectors` 是否返回 connector。
2. `/api/mcp/connectors/{connector_id}/discover` 是否成功。
3. `/api/threads/{thread_id}/mcp/storage` 是否保存 assistant-ui storage。
4. storage 中目标 server 是否为 `connected: true`。
5. 下一次 run context 是否包含对应 `enabled_mcp_servers`。
6. 后端 `McpRuntimeService.langchain_mcp_client_config(thread_id)` 是否能生成 `MultiServerMCPClient` config。
7. 如本次 run 传了 `enabled_tool_groups`，确认 canonical tool name/group 命中。

注意：没有 connected server 或没有启用 server id 时，后端按 fail-closed 处理，不暴露任何动态 MCP 工具。

## 7. MCP 工具被拒绝

这是预期保护行为之一。`RunScopedMcpToolsMiddleware` 会拒绝：

- 未启用 server 的工具；
- 未启用 tool/group 的工具；
- graph build 后新出现、未纳入 `RuntimeMcpToolPolicy.known_tool_names` 的工具；
- root/knowledge/attachment subagent 中的动态 MCP 工具。

处理：

1. 重新 discover connector。
2. 在 thread MCP settings 中显式启用 tool。
3. 重启 Agent Server 让 graph build policy 纳入新增工具。

## 8. HITL 不触发

当前审批来自 Deep Agents / LangChain `interrupt_on`。

检查：

- high-risk static tool 是否在 `build_interrupt_policy(...)` 中。
- high-risk MCP tool 是否在 `build_runtime_mcp_interrupt_policy(...)` 中。
- declarative subagent 是否含 `interrupt_on`。
- checkpointer 是否正常打开。

不要实现自定义 approval stream event。

## 9. 附件读不到

检查：

1. 上传是否成功：`POST /api/attachments`
2. assistant-ui `AttachmentAdapter.add()` 是否返回 pending attachment。
3. assistant-ui `AttachmentAdapter.send()` 是否生成 `image` / `file` message parts。
4. agent 是否读取 `/attachments/...`，而不是真实磁盘路径。

`/attachments/` backend 是只读；写入或 edit 返回错误是预期行为。

## 10. Store namespace 异常

当前 namespace：

- memories: `(trusted_user, "memories")`
- project: `(trusted_user, project_id, "project")`

如果项目资料串线，先检查 run context `project_id`，再检查 Agent Server trusted identity。

## 11. Slow graph load

Agent Server 可能记录 slow graph load。常见原因：

- MCP runtime service 初始化；
- SQLite checkpointer/store 打开；
- model/client 初始化；
- connector discovery cache 为空。

若 slow load 影响体验，再把昂贵初始化移动到更稳定的生命周期；不要为绕过 slow load 重新引入旧 graph loop。

## 12. 清理旧临时进程

检查 2024 端口：

```powershell
Get-NetTCPConnection -LocalPort 2024 -State Listen
```

停止旧 Agent Server 后重新启动：

```powershell
npm run agent:dev
```
