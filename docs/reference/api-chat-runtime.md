# LangGraph Agent Server API 参考

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-05-19
Review Due: 2026-06-15
Scope: backend

当前前端运行时 API 是 LangGraph Agent Server，而不是自定义 Chat Runtime。本文保留原文件名以维持文档链接稳定，但内容已更新为当前 Agent Server v2 event streaming 主线。

## 1. 本地入口

- Agent Server：`http://127.0.0.1:2024`
- API 文档：`http://127.0.0.1:2024/docs`
- OpenAPI：`http://127.0.0.1:2024/openapi.json`
- Graph ID / Assistant ID：`agent`

`/docs` 是 Agent Server 自动生成的 API 文档页，用于查看和手动测试后端接口；它不是正式聊天前端。正式前端入口是 `http://127.0.0.1:1420/`。

## 2. v2 Event Streaming

当前前端通过 `@langchain/react` v1 `useStream` 使用以下接口：

### 2.1 命令接口

- 方法：POST
- 路径：`/threads/{thread_id}/commands`
- 用途：向指定 thread 发送协议命令，例如启动 run、响应 interrupt 等。
- 前端来源：`stream.submit(...)`

### 2.2 事件流接口

- 方法：POST
- 路径：`/threads/{thread_id}/stream/events`
- 响应类型：`text/event-stream`
- 用途：订阅 connection-scoped protocol events。
- 当前 transport：SSE

常见 channels 由 SDK 管理，包括：

- `values`
- `messages`
- `tools`
- `lifecycle`
- `input`
- `tasks`

### 2.3 WebSocket

Agent Server v2 同时支持：

- `WS /threads/{thread_id}/stream/events`

当前前端没有启用 WebSocket transport，而是显式使用：

```ts
transport: "sse"
```

## 3. Thread 与 State

常用调试接口：

- `POST /threads`
- `GET /threads/{thread_id}/state`
- `GET /threads/{thread_id}/history`

本地图状态使用 SQLite checkpoint，默认文件为 `.langgraph_api/opendesign-checkpoints.sqlite`。长期记忆使用 SQLite Store，默认文件为 `.langgraph_api/opendesign-memory.sqlite`。如果 Agent Server thread 元数据被清理、迁移或手动删除，浏览器 localStorage 中的旧 `thread_id` 仍可能失效，`GET /threads/{thread_id}/state` 可能返回 404。当前前端会在识别 404/not found 后清理本地 thread id。

## 4. 已废弃的本项目自定义接口

以下接口不再作为当前前端主链路：

- `POST /api/v1/chat/sessions`
- `POST /api/v1/chat/sessions/{thread_id}/runs`
- `GET /api/v1/chat/sessions/{thread_id}/runs/{run_id}`
- `POST /api/v1/chat/sessions/{thread_id}/runs/{run_id}/retry`
- `POST /api/v1/chat/sessions/{thread_id}/runs/{run_id}/cancel`，当前前端改用 Agent Server SDK `client.runs.cancel(..., "interrupt")`
- `WS /ws/v1/chat/threads/{thread_id}`
- `POST /api/agent/*`
- `WS /ws/agent/*`

也不要把前端退回 `/threads/{thread_id}/runs/stream`。当前 `@langchain/react` v1 是 v2-native client，应与 v2 Agent Server endpoints 配套使用。

## 5. 常见错误

- 404 `/stream/events` 或 `/commands`：后端不是 `langgraph-api==0.9.0rc1`，或未设置 `FF_V2_EVENT_STREAMING=true`。
- 404 `/threads/{thread_id}/state`：旧 thread 已失效或被清理，清理 localStorage 后新建会话。
- `UnicodeDecodeError: 'gbk' codec can't decode ...`：Windows 启动 Agent Server 时缺少 `PYTHONUTF8=1`。
- pip 依赖冲突：不要安装 `langgraph-cli[inmem]`，该 extra 会要求 `langgraph-api<0.9.0`。
- 前端突然整段输出而非 token streaming：检查后端是否实际产生 `messages` channel 增量；`values` snapshot 本身会按完整状态更新。
