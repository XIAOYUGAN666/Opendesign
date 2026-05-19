# Web 前端架构（用户端 + 管理端空壳）

## 1. 设计目标

Web 前端当前分为两类能力：

1. 用户端（默认入口）
- 提交任务与选择模型
- 订阅执行事件流
- 查询状态与执行重试
- 断线恢复订阅

2. 管理端（admin 角色）
- 仅保留 `/admin` 页面空壳
- 暂不开放任何管理功能

3. Chat 模块（Spec 005 US1-US10 已交付模块）
- 多轮消息状态管理
- 追问输入与结果渲染
- 基于 thread 的提交与状态刷新
- 失败后重试（原输入/改写输入）
- 断线重连恢复与连接状态提示

## 2. 页面结构

当前页面按角色与路径隔离：

1. 全局导航（AppNav）

- user 仅显示“助手会话”
- admin 显示“助手会话/管理员”

2. 用户端页面（`/`）

- ChatLayout（主运行态面板，使用 `/api/v1/chat/*` runtime client）

3. 管理端页面（`/admin`）

- `/admin` 渲染预留页面，暂无功能。
- `/admin/*` 暂统一回到管理员空壳页。

4. 角色路由守卫

- 在 `src/main.tsx` 按 `app_role` 与路径做前端守卫
- user 访问 `/admin/*` 统一显示拒绝页面

5. Chat 模块关键能力

- ConversationView：多轮消息展示与追问交互
- RetryPanel：失败重试入口
- ConnectionBanner：断线恢复反馈
- conversationStore：线程内消息/运行状态管理
- runtimeClient：`/api/v1/chat/*` 调用与状态轮询
- wsClient：`/ws/v1/chat/*` 订阅与 resume_ack 恢复

## 3. 代码映射

- [src/components/ChatLayout.tsx](../../src/components/ChatLayout.tsx)
- [src/main.tsx](../../src/main.tsx)
- [src/features/chat/components/AppNav.tsx](../../src/features/chat/components/AppNav.tsx)
- [src/features/chat/components/ConversationView.tsx](../../src/features/chat/components/ConversationView.tsx)
- [src/features/chat/components/RetryPanel.tsx](../../src/features/chat/components/RetryPanel.tsx)
- [src/features/chat/components/ConnectionBanner.tsx](../../src/features/chat/components/ConnectionBanner.tsx)
- [src/features/chat/store/conversationStore.ts](../../src/features/chat/store/conversationStore.ts)
- [src/features/chat/services/runtimeClient.ts](../../src/features/chat/services/runtimeClient.ts)
- [src/features/chat/services/wsClient.ts](../../src/features/chat/services/wsClient.ts)
- [src/features/admin/pages/AdminPage.tsx](../../src/features/admin/pages/AdminPage.tsx)

## 4. Web 协议

1. HTTP

- `POST /api/v1/chat/sessions`
- `POST /api/v1/chat/sessions/{thread_id}/runs`
- `GET /api/v1/chat/sessions/{thread_id}/runs/{run_id}`
- `POST /api/v1/chat/sessions/{thread_id}/runs/{run_id}/retry`
- `POST /api/v1/chat/sessions/{thread_id}/runs/{run_id}/cancel`
- 管理端后端 API 已下线。

2. WebSocket

- 前端连接：`/ws/v1/chat/threads/{thread_id}`
- Vite 代理后端：`/ws/v1/chat/threads/*`
- 支持参数：`last_event_seq`
- 支持恢复确认事件：`resume_ack`

说明：旧 `/api/agent/*` 前端模块已从产品前端删除，前端只保留 Chat Runtime v1 client。

## 5. 运行配置

1. API 相关

- `VITE_CHAT_API_KEY`
- `VITE_CHAT_TENANT_ID`
- `VITE_CHAT_CLIENT_ID`
- `VITE_CHAT_USER_ID`

2. Vite

- 固定端口：1420
- 代理 `/api` 与 `/ws/v1/chat`
