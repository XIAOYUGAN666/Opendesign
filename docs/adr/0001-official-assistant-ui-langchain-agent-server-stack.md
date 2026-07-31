# 采用 assistant-ui、LangChain React Runtime 与 Agent Server 官方主线

## Status

Accepted — 2026-07-30; amended — 2026-07-31

## Context

OpenDesign 的 Windows Desktop Host 需要同时支持流式消息、Deep Agents state、MCP 工具、interrupt/resume，以及应用重启后的任务目录。此前前端导航、assistant-ui runtime 和自定义 LangGraph thread adapter 都参与过 thread 创建与切换，造成临时 UUID、读取时补建 thread、重复切换，以及一个 UI 任务可能映射多个 Agent Server thread 的竞态。

本决策不设计第二套聊天或线程运行时，而是采用 assistant-ui 和 LangGraph Agent Server 已提供的扩展点：react-langchain 保持一个已选线程的消息/运行 runtime；Agent Server 持有持久消息、checkpoint 和 thread catalog；assistant-ui 的 `unstable_threadListAdapter` 连接两者。

## Decision

### 1. 固定官方技术路径

```text
assistant-ui Thread / ThreadList primitives
    -> @assistant-ui/react-langchain useStreamRuntime
    -> @langchain/react useStream + LangGraph SDK
    -> LangGraph Agent Server
    -> globally compiled Deep Agents graph
```

Desktop renderer 不实现自定义消息协议、SSE parser、run 状态机、Agent 状态机、前端 thread store 或应用级 UUID。

### 2. 使用一个 react-langchain runtime 和官方线程列表扩展点

`RuntimeProvider` 只调用一次 `useStreamRuntime()`，并向当前固定版本的官方实验性扩展点传入一个模块稳定的 adapter：

```tsx
const runtime = useStreamRuntime({
  apiUrl: "http://127.0.0.1:2024",
  assistantId: "agent",
  unstable_threadListAdapter: agentServerThreadListAdapter,
});
```

`useStreamRuntime()` 内部管理其 Remote Thread List runtime；OpenDesign 不在外层调用 `useRemoteThreadListRuntime()`、不使用 `unstable_Provider`、不创建 custom runtime，也不 patch `node_modules`。`unstable_threadListAdapter` 是已固定版本的官方 API，升级 assistant-ui 前必须复核其公开 contract。

唯一生产 adapter 为 `apps/desktop-host/src/assistant/agentServerThreadListAdapter.ts`。它只是官方 `RemoteThreadListAdapter` 到 `@langchain/langgraph-sdk` `Client.threads` 的薄映射：

- `search/get/create/update/delete` 对应 Agent Server Threads API；
- `graph_id: "agent"`、OpenDesign namespaced metadata、`pageSize + 1` 及 opaque cursor 构成目录协议；
- 目录操作覆盖 list、fetch、rename、custom、archive、unarchive、永久 delete；
- `generateTitle()` 使用确定性用户首条文本并借助 `assistant-stream` 返回官方标题流，不启动模型 run；
- 404 delete 视为已完成，其他错误继续传播。

### 3. 线程身份和首发顺序

- `ThreadListPrimitive.New` 只创建 assistant-ui 的新 UI 项；应用启动和点击“新建任务”均不得调用 Agent Server `threads.create()`。
- `ThreadListPrimitive.Items` / `LoadMore` 和 `ThreadListItemPrimitive.Trigger` 由官方 runtime 驱动 Agent Server 目录的列出、分页和选择。
- 首次 Enter 或发送按钮通过一个仅协调 in-flight 状态的本地 composer gate 调用 `aui.threadListItem().initialize()`；adapter 再调用一次 `threads.create()`。gate 等待 react-langchain stream 绑定同一个 `externalId` 后才调用官方 composer send。
- 因而第一次有效发送严格为“create → bind → run”：一个 Agent Server thread、一个 run，且两者使用同一 server ID。初始化失败保留 composer 内容并允许重试；重复提交不会创建第二个 thread。
- 选择既有目录项时，adapter 的 `remoteId` 和 `externalId` 都是 Agent Server thread ID；继续发送不再 create。
- `@langchain/react` stream 持有当前 run 的 canonical `threadId`。直接调用 `threads.getState()` 或 `threads.updateState()` 的 Desktop 代码只读取 `useLangChainStream().threadId`，为空就返回；绝不把 assistant-ui 的 `__LOCALID_*`、`mainThreadId`、`remoteId` 或陈旧的 `externalId` 发送给 Agent Server。

### 4. Agent Server 是持久化事实源

Agent Server 是 thread 目录、消息、checkpoint、interrupt 和 resume 的事实源。Desktop/Tauri 不复制消息、不保存私有 thread lifecycle，也不把 thread metadata 写入本地 MCP process state。删除操作调用 adapter 的 `threads.delete()`，因此 UI 文案必须说明这是永久删除 Agent Server 中的任务、消息和持久化状态。

`apps/agent-server` 在模块加载时同步组装一次 `create_deep_agent(...)` 并导出编译后的全局 `agent`；Agent Server 注入 checkpointer、Store 和 run lifecycle。每次 model call 的 Runtime Context 选择和每 run MCP discovery 均保持不变。

### 5. 各层只承担自己的控制面职责

- Desktop renderer：用户输入、assistant-ui Thread/ThreadList、运行状态投影、模型选择、MCP 状态和 HITL resume。
- Tauri：本地 MCP 安装、启动、停止、健康检查、进程/端口及官方 MCP 配置写入。
- Agent Server：graph、threads、runs、checkpoint、Store、Runtime Context、interrupt/resume 和 MCP tool loading。
- MCP provider：FastMCP/MCP 官方协议以及由类型标注、Pydantic、docstring 产生的 schema。

### 6. 明确的未实现边界

本决策已实现 Agent Server 目录的跨重启 list/fetch/rename/archive/unarchive/delete，以及选择后的标准 stream 消息 hydrate。没有实现 `ThreadHistoryAdapter`、time travel、branch rehydration、thread 分支创建、用户级授权或多用户隔离。它们必须继续沿 assistant-ui/Agent Server 的官方 API 单独设计，不能以私有 runtime 或前端消息仓库补齐。

## Rejected alternatives

- **由 `AppNavigation` 生成 UUID 并控制 thread**：会形成第二个 thread owner，并把路由生命周期耦合到 Agent Server identity。
- **`fetch()` 遇到 404 自动创建**：会把身份问题伪装成恢复，并产生幽灵 thread。
- **在 `useStreamRuntime` 外再嵌套 `useRemoteThreadListRuntime`**：重复管理 active/new thread 和初始化生命周期。
- **Assistant Cloud**：本地 Agent Server 已是目录、消息和 checkpoint 的事实源，无需引入第二个持久化服务。
- **`ThreadHistoryAdapter` 用于 react-langchain**：该 adapter 不适用于此 runtime 的线程目录职责；当前使用官方 `unstable_threadListAdapter`。
- **前端自研 run/stream REST 层**：绕过 `@langchain/react` 与 assistant-ui 的官方初始化、流式状态和 interrupt 组合。
- **每个 run 调用 graph factory**：模型和 MCP 差异都通过 Runtime Context 与 middleware 处理，不需要重编译 graph。

## Consequences

- 应用重启后，ThreadList 通过 Agent Server `threads.search()` 恢复该 graph 的目录；名称、未读 metadata、归档状态和永久删除由同一后端保存。
- react-langchain 仍只运行一个选中线程；目录 API 不拥有或替代模型运行、消息流、checkpoint 或 resume。
- 首发 gate 是最小的 UI 事件排序协调，不保存 canonical identity；它防止当前 pinned runtime 在初始化尚未完成时把 run 发给本地 UI ID。
- 前端使用 `@assistant-ui/react-langgraph` 或 `@assistant-ui/react-markdown` 仍被禁止；`assistant-stream@0.3.24` 是 adapter 标题流唯一允许的生产使用点。
- 该官方 API 仍标记为 `unstable`，依赖升级需要重新验证目录 CRUD、首发单 ID、历史选择和消息 hydrate。

## Verification

持续覆盖以下行为：

- `RuntimeProvider` 仅有一个稳定的 `unstable_threadListAdapter`，没有外层 remote runtime 或 History Adapter；
- 启动和“新建任务”不 create；首个 Enter/点击恰好 create 一个服务器 thread 并对该 ID 启动一个 run；
- 初始化失败保留输入并可重试；历史选择恢复消息且继续发送不 create；
- list/fetch/rename/custom/archive/unarchive/delete/generateTitle 遵守 adapter contract；
- 列表分页使用 `nextCursor` 与 `ThreadListPrimitive.LoadMore`，不保留第二个 visible-count store；
- 直接 Agent Server 请求不会收到 `__LOCALID_*`；
- ThreadHistoryAdapter、time travel 和 branch rehydration 不被描述为已完成；
- Agent 模块在一个服务器进程中只装配参数并调用一次 `create_deep_agent(...)`，不同 `run_id` 的 MCP registry 隔离，缓存最多保留 128 项。

## References

- [assistant-ui Thread](https://www.assistant-ui.com/docs/ui/thread)
- [assistant-ui Thread List](https://www.assistant-ui.com/docs/ui/thread-list)
- [assistant-ui LangChain React Runtime](https://www.assistant-ui.com/docs/runtimes/langchain)
- [LangSmith Agent Server API](https://docs.langchain.com/langsmith/server-api-ref)
- [LangSmith Agent Server](https://docs.langchain.com/langsmith/agent-server)
