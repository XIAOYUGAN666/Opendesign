# OpenDesign react-langchain + Agent Server 线程目录设计

日期：2026-07-30  
状态：已批准，待实施（已按官方 `RemoteThreadListRuntime` 路径修正）

## 1. 决策

OpenDesign 同时使用两层官方能力，而不是在两者之间二选一：

```text
assistant-ui Thread / ThreadList primitives
  -> useRemoteThreadListRuntime（任务目录与选中任务）
  -> useStreamRuntime（当前选中任务的 react-langchain 运行时）
  -> @langchain/react useStream
  -> LangGraph Agent Server Threads / Runs API
```

- `useStreamRuntime` 负责**一个已选 Agent Server thread**的流式消息、状态投影、取消和 HITL。
- `useRemoteThreadListRuntime` 负责**多个任务的目录**、新建、切换、重命名、归档和删除。
- Agent Server 是 thread、checkpoint、消息、interrupt 和 metadata 的唯一持久化事实源。

这不是自定义运行时或身份桥接。`RemoteThreadListRuntime`、`RemoteThreadListAdapter`、`useStreamRuntime`、`useStream` 和 `Client.threads` 都是各自框架的公开接口。`useStreamRuntime` 的内部 remote-runtime nesting 通过官方 `allowNesting` 行为成为 no-op；外层 `useRemoteThreadListRuntime` 是唯一的目录所有者。

## 2. 首次发送与唯一 ID

点击“新建任务”只创建 assistant-ui 的空白本地项目，**不**创建服务端 thread。

第一次用户提交使用一个官方初始化门：

1. composer 拦截提交，调用并等待 `aui.threadListItem().initialize()`；
2. adapter 的 `initialize()` 调用 `client.threads.create({ graphId: "agent", metadata })`；
3. 返回的 Agent Server `thread_id` 同时作为 `{ remoteId, externalId }`；
4. 等 `useLangChainStream().threadId` 绑定到同一个 `externalId` 后，调用原本的 `composer.send()`；
5. `@langchain/react` 在这个明确的 `threadId` 上启动首个 run。

该初始化属于**同一次首次发送动作**，不是点击新建时的预创建，也不是后端补建。它消除了“adapter 先 create、`useStream` 又自行生成 UUID”的竞态。

不允许前端生成 Agent Server UUID、等待固定时间、重试猜测 ID、在 `fetch()` 404 时补建，或让 AppNavigation 管理 thread ID。

## 3. 目录与 Agent Server API 映射

`RuntimeProvider.tsx` 中提供一个直接的 `RemoteThreadListAdapter` 对象给外层 `useRemoteThreadListRuntime`；不创建 adapter 类、工厂、独立 runtime、消息数据库或自定义 HTTP 协议。

| assistant-ui 操作 | Agent Server SDK 操作 | 规则 |
| --- | --- | --- |
| `list({ after })` | `client.threads.search()` | 查询 `metadata.graph_id === "agent"`，按最近更新排序；将 `after` 映射为 offset cursor。 |
| `initialize()` | `client.threads.create()` | 仅首次发送门调用一次；`remoteId === externalId === thread.thread_id`。 |
| `fetch(remoteId)` | `client.threads.get(remoteId)` | 返回同一 server ID；不得创建。 |
| `rename()` | `client.threads.update(id, { metadata })` | 合并并保留未知 metadata。 |
| `archive()` / `unarchive()` | `client.threads.update(id, { metadata })` | 用 OpenDesign UI metadata 标记归档；不伪造 Agent Server run status。 |
| `delete()` | `client.threads.delete(id)` | 永久删除服务端 thread；404 视为幂等成功。 |
| `generateTitle()` | `client.threads.update(id, { metadata })` | 从首条可见用户文本生成确定性标题；不启动第二个模型 run。 |

`title`、`archived` 等 UI 字段仅写入 OpenDesign 命名的 metadata 键；必须保留 Agent Server 写入的未知 metadata。列表必须显示已有的 `graph_id: "agent"` thread，即使没有 OpenDesign metadata。

## 4. 恢复与运行边界

历史条目的 `remoteId` 与 `externalId` 都是 Agent Server `thread_id`。用户选择条目后，`useStreamRuntime` 使用该 ID hydrate 已有 graph state/messages；后续提交、停止、审批和 resume 复用同一 ID。

Desktop Host 不复制 Agent Server 的消息、checkpoint、run 状态或 MCP 策略。审批、interrupt 和 resume 只读取 `useLangChainStream().threadId`，并拒绝 `__LOCALID_*`。

## 5. 用户可见行为

- 应用启动：打开新的空白任务并加载 Agent Server 历史目录；不自动恢复或续跑历史任务。
- 新建任务：不会产生空的服务端 thread。
- 首次发送：若 thread 创建或绑定失败，消息不发送，显示可重试错误。
- 删除：确认后永久删除 Agent Server thread，而不只是从当前 UI 移除。
- 分页：使用 `ThreadListPrimitive.LoadMore`；Agent Server 的 offset 转换只位于 adapter 的 `list` 映射中。

## 6. 验收

1. 空白新任务不调用 `threads.create()`。
2. 第一次发送只调用一次 `threads.create()` 和一次 `run.start`。
3. `initialize()` 的 `remoteId`、`externalId`、`useLangChainStream().threadId` 与首个 run 的 `configurable.thread_id` 全部相等。
4. 历史条目能从 Agent Server 列表出现、切换并继续发送，且不创建新 thread。
5. rename/archive/unarchive 保留未知 metadata；delete 永久调用 Agent Server `threads.delete`。
6. 不使用模型、MCP、外网 API 或机器耗时阈值验证上述行为。

## 7. 已纠正的错误结论

此前测试直接调用 `thread().append()`，绕过了 `RemoteThreadListRuntime` 所需的 `threadListItem().initialize()` 初始化门，因此错误地得出“react-langchain 无法与 Agent Server 目录组合”的结论。

黑盒复验已证明：外层 `useRemoteThreadListRuntime` + 内层 `useStreamRuntime`，先等待初始化完成再发送时，首个 run 使用 adapter 返回的 Agent Server ID。这是本设计采用的路径。

## 8. 参考

- <https://www.assistant-ui.com/docs/runtimes/concepts/threads>
- <https://www.assistant-ui.com/docs/runtimes/langchain>
- <https://docs.langchain.com/langsmith/agent-server-api/threads/search-threads>
- <https://docs.langchain.com/langsmith/agent-server-api/threads/delete-thread>
