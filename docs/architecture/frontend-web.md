# Web 前端架构

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-06-15
Review Due: 2026-06-28
Scope: frontend

当前 Web 前端是 React + Vite 应用。聊天主链路使用 `@langchain/react` `useStream` 连接 LangGraph Agent Server，不维护自研 streaming 协议。

## 入口

- React entry：[src/main.tsx](../../src/main.tsx)
- Chat feature：[src/features/chat/ChatLayout.tsx](../../src/features/chat/ChatLayout.tsx)
- Admin feature：[src/features/admin](../../src/features/admin)
- Connectors feature：[src/features/connectors](../../src/features/connectors)

## Chat 数据流

```mermaid
sequenceDiagram
    participant User
    participant UI as ChatLayout
    participant US as useStream
    participant AS as Agent Server
    participant AUX as Auxiliary API

    User->>UI: submit message
    UI->>AUX: upload attachments if any
    UI->>US: stream.submit(input, { context })
    US->>AS: official LangGraph run stream
    AS-->>US: messages / values / subagents / interrupts
    US-->>UI: stream state
    UI->>UI: render conversation, todos, subagents, run events
```

## Runtime context

`ChatLayout.submitMessage()` passes a context object on every run:

- `user_id`
- `project_id`
- `model`
- `web_search_enabled`
- `dlubal_knowledge_enabled`
- `enabled_mcp_servers`
- `enabled_tool_groups`
- `attachment_refs`

`enabled_mcp_servers` 来自 thread MCP settings 中启用的 connector。`enabled_tool_groups` 当前承载启用的 canonical tool names / group names；后端会用这些值 fail-closed 过滤动态 MCP 工具。空列表表示本次 run 不暴露任何动态 MCP 工具。

## Stream consumers

`src/features/chat/lib/deepAgentStream.ts` 负责归一化 Deep Agents state：

- `normalizeDeepAgentTodos(stream.values.todos)`
- `normalizeMcpRunSnapshot(stream.values.mcp_snapshot)`
- `subagentListFromStream(stream)`

UI 面板：

- `TaskBoard.tsx`：显示 Deep Agents `todos`。
- `SubagentActivityPanel.tsx`：显示 `stream.subagents`。
- `RunEventsPanel.tsx`：显示 MCP run snapshot、subagent 状态和运行事件。
- `ToolTimeline.tsx`：显示 tool call timeline。
- `McpThreadDialog.tsx`：编辑当前 thread 的 MCP connector/tool 设置。

## Attachments

附件扩展位于 `src/features/chat/extensions/attachments`：

- composer 中选择文件。
- submit 前上传到 `/api/threads/{thread_id}/attachments`。
- 上传结果作为 `pending_attachments` 放入 run input。
- `attachment_refs` 放入 run context，供后端 Deep Agents backend 暴露 `/attachments/...` 只读路径。

## Models

模型选择 UI 位于 `src/features/chat/components/model-selector`。模型列表由前端本地
`modelCatalog.ts` 提供，选择结果保存在浏览器 localStorage。submit 时只有手动选择会写入
run context `model`；默认模型模式不发送 `model`，由后端 `DEFAULT_MODEL` 决定。前端不调用
`/api/models` 或 `/api/threads/{thread_id}/model-selection`。

## MCP connectors

前端不再通过聊天工具 `mcp_connect` 连接 server。当前流程是：

1. Connectors/admin UI 查看 `/api/mcp/connectors`。
2. 用户启动/discover connector。
3. `McpThreadDialog` 保存当前 thread 的 enabled connector/tools 到 `/api/threads/{thread_id}/mcp`。
4. 下一次 chat run 的 context 携带 `enabled_mcp_servers` 与 `enabled_tool_groups`。
5. 后端动态加载并按 allowlist 暴露工具。

## 已移除的旧前端概念

- 自研 SSE event parser。
- 旧 `agent_tasks` / team activity / custom todo protocol 作为当前主线。
- 通过 `mcp_connect` 在对话内连接 MCP server 的主流程。
- 旧 StateGraph 特定节点事件 UI。

## 验证

```powershell
npm test
npm run build
```
