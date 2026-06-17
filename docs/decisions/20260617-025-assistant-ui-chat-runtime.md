# ADR-025: assistant-ui Chat Runtime

Owner: OpenDesign Team
Status: Accepted
Last Updated: 2026-06-17
Review Due: 2026-07-01
Scope: frontend/backend

## 背景

ADR-022 确立了 Deep Agents clean core：Deep Agents 是顶层 agent harness，LangGraph 是线程、运行、流式和持久化协议层，LangChain 是模型、工具与 middleware 基础层。前端在该阶段直接消费 `@langchain/react useStream`，并保留了一批本地自研 UI 状态层，例如右侧 Agent State panels、MCP thread dialog、附件 draft/strip 和 Deep Agents state normalization。

项目现在需要让聊天前端完全接入 assistant-ui 的 runtime/primitives 模型，同时保留现有后端框架边界。

## 决策

当前聊天前端采用 assistant-ui 作为唯一 UI runtime/primitives 层。

前端：

- 使用 `@assistant-ui/react-langchain` `useStreamRuntime` 包装 `@langchain/react` `useStream`。
- 使用 `AssistantRuntimeProvider` 承载 runtime。
- 使用 `ThreadPrimitive`、`MessagePrimitive`、`ComposerPrimitive` 组合聊天界面。
- 使用 assistant-ui `AttachmentAdapter` 处理附件选择、上传和 message parts。
- 使用 assistant-ui message-local data parts 渲染 `todos`、`subagents`、`mcp_snapshot`。
- 使用 assistant-ui tool fallback 渲染后端 tool calls。
- MCP 配置入口位于 composer 内，并通过 assistant-ui storage bridge 持久化。

后端：

- 继续保持 Deep Agents + LangGraph + LangChain 的框架边界。
- 新增 `/api/attachments` 供 assistant-ui attachment adapter 上传、读取和删除文件。
- 新增 `/api/threads/{thread_id}/mcp/storage` 供 assistant-ui MCP storage 读写。
- `McpRuntimeService.langchain_mcp_client_config(thread_id)` 将 connected servers 转为 LangChain MCP client config。
- `RunScopedMcpToolsMiddleware` 通过 `load_tools_for_thread(...)` 动态注入 MCP tools，并继续按 `enabled_mcp_servers`、可选 tool/group allowlist、graph-build policy 和 subagent policy fail-closed。

## 取代内容

以下前端实现不再作为当前主线：

- 右侧 Agent State panels。
- `TaskBoard`、`RunEventsPanel`、`ToolTimeline` 作为独立主面板。
- `McpThreadDialog`。
- `useAttachmentDrafts`、`AttachmentStrip`。
- `src/features/chat/lib/deepAgentStream.ts`。
- `additional_kwargs.attachments`。

旧 `/api/threads/{thread_id}/mcp` settings API 可以保留给兼容和管理面；聊天 composer 的主入口是 assistant-ui MCP storage。

## 后果

收益：

- 前端目录结构与 assistant-ui runtime/primitives 模型一致，后续添加 Thread List、tool UI、MCP dialog、attachments 等能力更容易。
- Agent State 与 tool calls 回到 message-local 扩展点，减少并行自研 panel 状态。
- 后端仍保留现有 Deep Agents / LangGraph / LangChain 边界，不切换到 AI SDK 或自研 stream 协议。

代价：

- 旧聊天 UI 测试、旧面板路径和旧附件/MCP 文档需要清理。
- 后续若要恢复更复杂的 Agent State，需要作为 assistant-ui data/tool parts 实现，而不是重建右侧状态面板。

## 验证

```powershell
npm test
npm run build
backend\.venv\Scripts\python.exe -m pytest backend\tests -q
```

真实 Agent Server smoke：

```powershell
$env:OPENDESIGN_AGENT_E2E="1"
npx playwright test e2e/chat-runtime-e2e.spec.ts
```

## 回滚

不建议恢复旧自研聊天 UI。若 assistant-ui runtime 出现阻断，应优先：

1. 保持后端 Deep Agents / LangGraph / LangChain 框架不变。
2. 缩小到 `OpenDesignRuntimeProvider`、AttachmentAdapter 或 MCP storage bridge 的具体故障点。
3. 暂时禁用受影响的 composer capability。
4. 保持 MCP fail-closed 与 high-risk HITL。
