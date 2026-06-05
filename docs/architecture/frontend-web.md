# Web 前端架构（LangGraph useStream + Admin Workbench）

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-06-05
Review Due: 2026-06-15
Scope: frontend

当前 Web 前端包含两个主要表面：聊天工作台和本机管理工作台。聊天工作台通过 `@langchain/react` v1 `useStream` 直连 LangGraph Agent Server；管理工作台通过 auxiliary FastAPI routes 管理 Dlubal 知识库、RFEM MCP 和 thread capability。

## 1. 页面入口

路由入口：[src/main.tsx](../../src/main.tsx)

| 路径 | 组件 | 说明 |
|---|---|---|
| `/` | `ChatLayout` | 主聊天工作台，实际实现位于 `src/features/chat` |
| `/admin` | `AdminPage` | 本机管理入口 |
| `/admin/knowledge` | `KnowledgeAdminPage` | Dlubal 知识来源与索引任务 |
| `/admin/mcp` | `McpAdminPage` | RFEM MCP、工具策略和审计 |

访问 `/admin*` 需要 `localStorage.app_role = "admin"`，否则显示无权访问提示。

## 2. Chat Feature

薄入口：[src/components/ChatLayout.tsx](../../src/components/ChatLayout.tsx)

实现模块：[src/features/chat](../../src/features/chat)

主要区域：

- 左侧：新聊天、Assistant ID、Thread ID、历史会话列表。
- 中间：消息列表、Markdown/GFM/数学公式渲染、输入框。
- 右侧：Persistent Task System 任务看板，可折叠展示 `agent_tasks` 快照。
- 运行事件：run status、运行取消、tool timeline、Current Plan 和 RFEM 高风险审批卡片以内联消息形式出现在对话流中。
- 输入区工具条：联网搜索、Dlubal 知识库、连接 RFEM。

当前模块分工：

- `ChatLayout.tsx`：stateful container，持有 `useStream`、thread lifecycle、capability persistence、approval resume、tool-call grouping。
- `components/ChatShell.tsx`：三栏 shell 和顶部运行状态。
- `components/ThreadSidebar.tsx`：左侧 thread 信息、历史会话刷新和切换。
- `components/ConversationPane.tsx`：空状态、消息列表、每条消息内的 tool timeline、inline run events。
- `components/Composer.tsx`：输入框、发送按钮和 capability toggles。
- `components/RunEventsPanel.tsx`：run status、取消、Current Plan、RFEM approval。
- `components/ToolTimeline.tsx`：`stream.toolCalls`、AI `tool_calls` fallback、Dlubal summary、raw data。
- `components/TaskBoard.tsx`：右侧 Persistent Task Board。

纯逻辑模块：

- `lib/agentState.ts`：`agent_todos` / `agent_tasks` / `background_tasks` normalizer、blocked 推导、筛选和 label。
- `lib/toolCalls.ts`：tool output parsing、Dlubal/web summary、raw data formatting。
- `lib/messages.ts`：message role detection、text extraction、render key。
- `lib/values.ts`：unknown value parsing 和通用格式化。
- `types.ts`：AgentState、interrupt、tool-call view 类型。

`AgentState` 前端投影包含：

- `messages`
- `web_search_enabled`
- `dlubal_knowledge_enabled`
- `rfem_mcp_enabled`
- `last_knowledge_results`
- `pending_tool_approval`
- `agent_todos`
- `agent_tasks`
- `background_tasks`

## 3. useStream 接入

当前核心调用：

```tsx
const stream = useStream<AgentState>({
  apiUrl: AGENT_SERVER_URL,
  assistantId: ASSISTANT_ID,
  transport: "sse",
  threadId,
  initialValues: { messages: [], ...DEFAULT_CAPABILITIES },
  onThreadId: (nextThreadId) => {
    window.localStorage.setItem(THREAD_STORAGE_KEY, nextThreadId);
    setThreadId(nextThreadId);
  },
  onCreated: (run) => {
    setActiveRunId(run.run_id);
  },
});
```

默认配置：

- `VITE_LANGGRAPH_API_URL`，默认 `http://127.0.0.1:2024`
- `VITE_LANGGRAPH_ASSISTANT_ID`，默认 `agent`
- `VITE_LANGGRAPH_USER_ID`，默认 `local-user`
- thread id 存储 key：`opendesign.langgraph.thread_id`
- capability 存储 prefix：`opendesign.thread.capabilities.`

提交消息时，前端会把 capability flags 写入 graph input，并把 `context.user_id` 传给后端长期记忆命名空间：

```tsx
stream.submit(
  {
    messages: [{ type: "human", content }],
    ...capabilitiesRef.current,
  },
  {
    multitaskStrategy: "enqueue",
    context: { user_id: LANGGRAPH_USER_ID },
  },
);
```

## 4. Thread 与能力开关

能力开关类型来自 [src/features/admin/api.ts](../../src/features/admin/api.ts)：

```ts
export type ThreadCapabilities = {
  web_search_enabled: boolean;
  dlubal_knowledge_enabled: boolean;
  rfem_mcp_enabled: boolean;
};
```

当前行为：

- 前端先写 localStorage，保证草稿线程也能保留能力开关。
- 一旦 thread id 可用，同步到 `PUT /api/threads/{thread_id}/capabilities`。
- 切换历史 thread 时，从 auxiliary API 恢复已持久化能力。
- Dlubal 开关会先检查 `GET /api/admin/knowledge/status`，只有状态可用时才允许启用。

## 5. 工具、任务与审批 UI

Tool timeline 来自 `stream.toolCalls`：

- 展示工具名、call id、参数、结果。
- 对 `search_dlubal_knowledge` 结果做结构化摘要，展示 query、status、sources、error。

Current Plan 来自 `stream.values.agent_todos`：

- 显示当前 thread 的 `todo_write` 计划。
- 每项显示 `pending`、`in progress` 或 `completed`。
- 空列表不显示该区域。

Persistent Task Board 来自 `stream.values.agent_tasks`：

- 位于聊天工作台右侧，可折叠为窄 rail。
- 只读展示后端 Persistent Task System 的 graph state 快照，不创建前端-only task list。
- 显示总数、`pending`、`in_progress`、`completed` 与前端推导的 blocked 统计。
- 显示 `failed` 任务状态，以及后端 `worktree` 绑定名。
- blocked 推导规则与后端一致：pending task 的 `blocked_by` 依赖缺失或未完成时显示为“阻塞”。
- 支持按状态筛选和按 subject、id、owner、worktree、dependency 搜索。
- 第一版不提供创建、认领或完成按钮；这些写操作仍由后端 task tools 驱动。

后台任务状态来自 `stream.values.background_tasks`：

- 在 Run Events Panel 内显示后台任务数量、摘要和状态。
- 状态由后端后台任务 runtime 提供，前端只读展示 `running`、`completed`、`failed`。
- 完成通知不会作为用户消息显示；模型通过后端 prompt section 读取 `background_notifications`。

RFEM 高风险工具审批来自 `stream.interrupt` / `stream.interrupts`：

- 显示 tool name、risk level、参数。
- 支持批准、拒绝和 JSON 参数编辑。
- 参数编辑提交 `{ type: "edit", args: ... }`，后端 pre-tool hook 会用修订后的 args 执行原始工具。

## 6. Admin Workbench

入口：[src/features/admin](../../src/features/admin)

API client：

- [src/features/admin/api.ts](../../src/features/admin/api.ts)
- 默认 base URL：`VITE_OPENDESIGN_ADMIN_API_URL` -> `VITE_LANGGRAPH_API_URL` -> `http://127.0.0.1:2024`

页面：

- `AdminPage`：管理入口和系统状态摘要。
- `KnowledgeAdminPage`：知识来源扫描、用户提供来源导入、索引任务、索引状态。
- `McpAdminPage`：RFEM MCP 配置、连接测试、工具风险策略、审计列表。

## 7. Web 协议

聊天主协议：

- `POST /threads/{thread_id}/commands`
- `POST /threads/{thread_id}/stream/events`

管理辅助协议：

- `/api/admin/knowledge/*`
- `/api/admin/mcp/*`
- `/api/threads/{thread_id}/capabilities`

旧协议不再作为主链路：

- `/threads/{thread_id}/runs/stream`
- `/api/v1/chat/*`
- `/ws/v1/chat/*`
- `/api/agent/*`

## 8. 错误与恢复

- stale thread：`stream.error` 出现 404/not found 时清理 localStorage thread id，下次提交创建新 thread。
- 知识库不可用：Dlubal 开关保持关闭，并在输入区显示“索引不可用”。
- run cancel：优先调用 Agent Server SDK `runs.cancel(..., "interrupt")`；`stream.stop()` 仅用于切换线程时断开客户端流。
- auxiliary API 不可用：thread capability 仍保留本地草稿状态，但会显示提交/加载错误。

## 9. 依赖

- `@langchain/react==1.0.4`
- `@langchain/core`
- `react-markdown`
- `remark-gfm`
- `remark-math`
- `rehype-katex`
- `lucide-react`
- `@testing-library/react`
- `vitest`

## 10. 测试分工

聊天工作台测试按功能拆分，公共 mock/setup 位于 [src/test/chat-harness.tsx](../../src/test/chat-harness.tsx)：

- `chat-layout.test.tsx`：主布局、能力开关、提交和恢复能力。
- `thread-sidebar.test.tsx`：历史会话展示和切换。
- `tool-timeline.test.tsx`：assembled tool calls、AI tool_calls fallback、Dlubal/web summary、raw data。
- `task-board.test.tsx`：`agent_tasks` 展示、折叠/展开、blocked、搜索和筛选。
- `run-events.test.tsx`：运行状态、Current Plan、后台任务状态、RFEM approval。
- `admin-ui.test.tsx`：管理页面和知识库/MCP 操作。
