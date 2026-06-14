# ADR 006: 采用 LangGraph Agent Server v2 Event Streaming

Owner: OpenDesign Team
Status: Accepted
Last Updated: 2026-06-14
Review Due: 2026-06-28
Scope: cross-cutting

## 背景

项目原先经历过自定义 REST/WS Chat Runtime、stable Agent Server streaming、以及 `@langchain/react` v1 v2-native client 的混用。混用会导致前端请求 `/threads/{thread_id}/stream/events` 和 `/threads/{thread_id}/commands` 时，后端 stable `langgraph-api==0.8.7` 返回 404。

用户已明确要求当前项目完全走 LangChain 官方流式系统，并明确选择 v2 event streaming。

## 决策

采用 LangGraph Agent Server v2 event streaming 作为唯一前后端运行协议。

ADR-022 在此协议层之上规定当前 agent runtime：后端图节点由 Deep Agents `create_deep_agent` 构建，前端继续通过 `@langchain/react` `useStream` 消费官方事件流。

当前协议栈：

- 前端：`@langchain/react@^1.0.22`
- 后端：`langgraph-api==0.9.0`
- CLI：`langgraph-cli==0.4.26`
- 本地 runtime：`langgraph-runtime-inmem==0.29.0`
- Agent runtime：`deepagents>=0.6.8,<0.7.0`
- 启动 flag：`FF_V2_EVENT_STREAMING=true`
- 前端 transport：`transport: "sse"`
- Auxiliary API：通过 `langgraph.json` `http.app` 挂载，不替代聊天 v2 streaming 协议。

当前主 endpoints：

- `POST /threads/{thread_id}/commands`
- `POST /threads/{thread_id}/stream/events`

## 备选方案

1. 继续使用 stable Agent Server + `@langchain/react@0.3.5`

- 优点：依赖稳定。
- 缺点：不是 v2 event streaming，不满足当前明确目标。

2. 保留自定义 REST/WS runtime

- 优点：完全可控。
- 缺点：与 LangChain 官方前端模式偏离，需要维护自定义协议、断线恢复、工具状态和消息流拼装。

3. 前端用 v2，后端仍 stable

- 结论：不可接受。
- 原因：会稳定复现 `/stream/events` 与 `/commands` 404。

## 后果

1. 正向后果

- 前端使用 LangChain 官方 `useStream` v2-native 协议。
- 工具调用、消息、values、interrupts 等 projection 由 SDK 管理。
- 项目协议面减少，不再维护自定义 chat REST/WS 双轨。

2. 风险

- 版本必须按 `backend/requirements.txt` 和 `package.json` 同步升级，不能只升级前端或后端其中一侧。
- Deep Agents 输出依赖官方事件流 projection，前端不得恢复旧的自研 REST/WS streaming 协议。
- Windows 下仍建议设置 `PYTHONUTF8=1`，避免依赖包元数据或日志输出触发 GBK 解码问题。

3. 迁移影响

- 旧 `/api/v1/chat/*` 与 `/ws/v1/chat/*` 不再作为当前前端主链路。
- 旧 frontend runtimeClient/wsClient/conversationStore 不再作为主链路。
- 文档、runbook、quickstart 均以 Agent Server v2 为准。

## 验证

本次切换后已验证：

- `npm run build` 通过。
- `npm run test` 通过。
- `python -m pytest backend\tests` 通过。
- `langgraph validate --config langgraph.json` 通过。
- 浏览器烟测确认：
  - `POST /threads/{thread_id}/commands` 返回 200。
  - `POST /threads/{thread_id}/stream/events` 返回 200。

## 回滚

若需要回滚到 stable streaming，必须同时回滚前端和后端：

1. `@langchain/react` 回滚到兼容 stable Agent Server 的版本。
2. `langgraph-api` 回滚到 stable。
3. `ChatLayout.tsx` 回滚到 stable `useStream` 接法。
4. 移除 v2 endpoint 假设。

禁止只回滚一侧。
