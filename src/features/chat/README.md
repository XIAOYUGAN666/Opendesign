# Chat Feature

本目录的聊天 UI 已重构为 assistant-ui 官方 runtime/primitives 结构。

## 运行时入口

- `ChatLayout.tsx`：只负责读取当前 thread id，并挂载 assistant-ui runtime provider。
- `runtime/OpenDesignRuntimeProvider.tsx`：创建 `@assistant-ui/react-langchain` 的 `useStreamRuntime`，连接本地 LangGraph Agent Server。
- `runtime/run-context.ts`：集中生成 LangGraph run context 与提交选项。
- `ui/OpenDesignChat.tsx`：组合 `Thread`、`Composer`、`ThreadSidebar`。
- `ui/Thread.tsx`：使用 `ThreadPrimitive` 渲染消息线程。
- `ui/Composer.tsx`：使用 `ComposerPrimitive` 渲染输入、发送、取消、附件和 MCP 入口。
- `ui/Message.tsx`：使用 `MessagePrimitive.Parts` 映射 markdown、tool call fallback 和 data parts。

## assistant-ui 扩展

- `assistant-ui/MarkdownText.tsx`：接入 `@assistant-ui/react-markdown`。
- `assistant-ui/ToolFallback.tsx`：渲染未注册的后端 tool call。
- `assistant-ui/DataParts.tsx`：把 Deep Agents 状态作为 message-local data parts 渲染。
- `assistant-ui/McpConfig.tsx`：提供 composer 内的 MCP 配置入口。
- `assistant-ui/MessageActions.tsx`：保留 assistant-ui 消息操作入口。

## 功能目录

- `features/attachments/OpenDesignAttachmentAdapter.ts`：实现 assistant-ui `AttachmentAdapter`，上传后返回官方 image/file message parts。
- `features/attachments/api.ts`：访问后端 `/api/attachments`。
- `features/mcp/mcp-storage.ts`：把 assistant-ui MCP storage 持久化到 `/api/threads/{thread_id}/mcp/storage`。
- `features/mcp/mcp-connectors.ts`：声明浏览器可见的 MCP connector preset，不暴露后端 token。
- `features/data-parts/`：渲染 `todos`、`mcp_snapshot`、`subagents`。

## 后端协议

后端仍保持：

- Deep Agents 是顶层 agent harness。
- LangGraph 是线程、运行和流式协议层。
- LangChain 是模型、工具和 middleware 基础层。

前端通过 `@assistant-ui/react-langchain` 的 `useStreamRuntime` 与本地 LangGraph server 通信。

## 约束

- 不添加独立右侧 Agent State 面板。
- Agent State 必须通过 assistant-ui message-local data parts 渲染。
- 不恢复 `McpThreadDialog`。
- 不恢复 `useAttachmentDrafts` 或 `AttachmentStrip`。
- 新消息不使用 `additional_kwargs.attachments`。
- 不重新引入 `src/features/chat/components`、`src/features/chat/extensions`、`src/features/chat/lib` 或 `src/features/chat/tools` 下的旧自研聊天 UI/解析层。
