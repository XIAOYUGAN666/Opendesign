# Web 前端架构（LangGraph useStream）

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-05-19
Review Due: 2026-06-15
Scope: frontend

当前 Web 前端是单页聊天界面，直接连接 LangGraph Agent Server。旧的自定义 runtime client、WebSocket client、会话 store 和 admin 功能页已不再作为当前主链路。

## 1. 设计目标

1. 使用 LangChain 官方 `@langchain/react` v1 `useStream` 接入 Agent Server。
2. 采用 v2 event streaming 协议，支持 token/message streaming、tool calls 和 thread state。
3. 保持界面接近 assistant-ui 风格：左侧历史会话与 assistant 信息，中间消息流，右侧运行状态与工具调用。
4. 不保留旧 REST/WS 客户端路径，避免协议双轨。

## 2. 页面结构

1. 应用入口

- URL：`http://127.0.0.1:1420/`
- 入口组件：[src/components/ChatLayout.tsx](../../src/components/ChatLayout.tsx)

2. ChatLayout 主要区域

- 左侧：新聊天按钮、Assistant ID、Thread ID、历史会话列表
- 中间：消息列表、Markdown 渲染、输入框
- 右侧：运行状态、streaming/ready 状态、运行中取消、工具调用列表

3. Chat 模块

- [src/features/chat/components/MarkdownMessage.tsx](../../src/features/chat/components/MarkdownMessage.tsx)
- [src/features/chat/README.md](../../src/features/chat/README.md)

当前 `src/features/chat` 只保留消息渲染等轻量能力，不再维护 `runtimeClient`、`wsClient` 或 conversation store。

## 3. useStream 接入

当前核心调用：

```tsx
const stream = useStream<AgentState>({
  apiUrl: AGENT_SERVER_URL,
  assistantId: ASSISTANT_ID,
  transport: "sse",
  threadId,
  initialValues: { messages: [] },
  onThreadId: (nextThreadId) => {
    window.localStorage.setItem(THREAD_STORAGE_KEY, nextThreadId);
    setThreadId(nextThreadId);
  },
});
```

默认配置：

- `VITE_LANGGRAPH_API_URL`，默认 `http://127.0.0.1:2024`
- `VITE_LANGGRAPH_ASSISTANT_ID`，默认 `agent`
- `VITE_LANGGRAPH_USER_ID`，默认 `local-user`，通过 `submit(..., { context })` 传给后端长期记忆命名空间
- thread id 存储 key：`opendesign.langgraph.thread_id`

前端继续消费 `useStream` 的官方投影：

- `stream.messages` 渲染 token/message 视图。
- `stream.toolCalls` 渲染工具参数与结果。
- `stream.client.threads.search(...)` 拉取历史会话列表。
- `stream.client.runs.cancel(threadId, runId, true, "interrupt")` 负责停止当前服务端 run。
- `stream.stop()` 只用于断开当前客户端流，不作为“取消运行”的产品语义。

## 4. Web 协议

前端实际请求 Agent Server v2 endpoints：

- `POST /threads/{thread_id}/commands`
- `POST /threads/{thread_id}/stream/events`

浏览器烟测已确认这两个请求均返回 200。旧协议不再作为主链路：

- 不再请求 `/threads/{thread_id}/runs/stream`
- 不再请求 `/api/v1/chat/*`
- 不再连接 `/ws/v1/chat/*`

## 5. 错误与线程恢复

本地 Agent Server 使用 SQLite checkpoint 保存图状态，但 Agent Server thread 元数据仍可能在清理或迁移后失效。localStorage 中保存的旧 `thread_id` 不存在时，表现为 thread state 404。

当前处理方式：

- `stream.error` 中出现 404 或 not found 时清理 localStorage。
- 将本地 `threadId` 置空。
- 下一次提交由 `useStream` 创建新 thread。

## 6. 运行配置

1. Vite

- 固定端口：1420
- 当前前端直接访问 Agent Server CORS，不依赖 `/api` 或 `/ws` 代理。

2. Agent Server

- 本地端口：2024
- CORS 在 [langgraph.json](../../langgraph.json) 中允许：
  - `http://localhost:1420`
  - `http://127.0.0.1:1420`

3. 依赖

- `@langchain/react==1.0.4`
- `@langchain/core`
- `react-markdown`
- `remark-gfm`
- `lucide-react`
