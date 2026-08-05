# OpenDesign react-langchain + Agent Server 线程目录设计

日期：2026-07-30
修订：2026-07-31
状态：已批准，待实施

## 1. 摘要

OpenDesign Desktop Host 保持 `@assistant-ui/react-langchain` 的 `useStreamRuntime()` 作为唯一 Agent 运行时入口。多任务目录通过它公开的 `unstable_threadListAdapter` 接入一个实现官方 `RemoteThreadListAdapter` 接口的 Agent Server 薄适配层。

这项设计把两种职责分开，但不创建两套运行时：

- `RemoteThreadListAdapter` 管理 Agent Server thread 的目录、创建与 metadata CRUD。
- `useStreamRuntime()` 内部的 react-langchain 单任务 runtime 管理当前选中 thread 的消息、stream、run、checkpoint、interrupt 和 resume。
- LangGraph Agent Server 是 thread、消息与运行状态的唯一持久化事实源。

项目当前锁定的 `@assistant-ui/react-langchain@0.0.17` 已在 `useStreamRuntime()` 内部组合 `useRemoteThreadListRuntime()`。因此应用不得在外层再调用一次 `useRemoteThreadListRuntime()`，也不得用自建 store 或 identity bridge 重复该职责。

## 2. 背景与问题

当前 Desktop Host 已能用 react-langchain 运行单个 Agent Server thread，但任务侧栏主要依赖前端临时状态，不能完整地从 Agent Server 枚举、恢复和管理历史任务。此前尝试把“本地 assistant-ui task ID”和“Agent Server thread ID”分开交接，造成首次发送竞态：同一条用户消息可能触发两个服务端 thread，UI 仍绑定在本地 ID 上，因此出现持续执行但没有消息渲染的现象。

本设计需要解决：

1. 应用重启后从 Agent Server 恢复历史任务目录。
2. 新任务在第一次发送时才创建 Agent Server thread，且只创建一个。
3. 目录选择、当前消息运行和所有 run-scoped 操作使用同一个服务端 ID。
4. rename、custom、archive、unarchive 和 delete 真实写回 Agent Server。
5. 保留 react-langchain 的官方单任务数据流，不复制消息或 checkpoint。

## 3. 目标与非目标

### 3.1 目标

- 使用 `useStreamRuntime({ unstable_threadListAdapter })` 组合目录与单任务运行。
- 使用 `@langchain/langgraph-sdk` 的 `Client.threads` 实现薄适配。
- 启动时分页列出所有 `graph_id: "agent"` 的 Agent Server thread。
- 新任务第一次发送前完成一次 `threads.create()`，随后在相同 ID 上启动首个 run。
- 历史任务可切换、加载最新消息并继续发送。
- 目录 metadata 跨应用重启保留。
- 删除语义明确为永久删除 Agent Server thread 及其持久化状态。
- 用不依赖真实模型、MCP、外网或硬耗时阈值的自动化测试固定身份不变量。

### 3.2 非目标

本次不实现：

- Assistant Cloud 或第二个托管后端；
- react-langgraph runtime；
- 自定义 runtime、Agent Server 私有 HTTP 协议或前端 thread store；
- 前端消息数据库或 checkpoint store；
- `ThreadHistoryAdapter` 或 history `unstable_Provider`；
- checkpoint 时间线和 time-travel UI；
- 多用户鉴权、跨用户过滤、云同步；
- 全文搜索、文件夹、标签、拖拽排序。

## 4. 已评估方案

### 4.1 采用：`useStreamRuntime` + `unstable_threadListAdapter`

生产组合固定为：

```tsx
const runtime = useStreamRuntime({
  apiUrl: AGENT_SERVER_URL,
  assistantId: "agent",
  unstable_threadListAdapter: agentServerThreadListAdapter,
});
```

优点：

- 遵循当前 react-langchain 包已经提供的组合接缝。
- 单任务 graph state 仍由 `@langchain/react` 的 `useStream` 投影。
- 多任务目录只需一个官方 `RemoteThreadListAdapter`。
- 不增加第二个当前任务状态源。

代价：

- 接缝名称仍为 `unstable_`，升级依赖时必须执行兼容测试。
- 当前锁定版本没有替 react-langchain 自动等待新任务初始化完成，因此首次发送需要一个局部、响应式的顺序门。

### 4.2 不采用：外层再包 `useRemoteThreadListRuntime`

`useStreamRuntime()` 已经在内部调用 `useRemoteThreadListRuntime()`。外层再次包装会产生重复的 thread-list runtime、重复选择状态和不清晰的 ID 所有权，因此禁止。

### 4.3 不采用：`ExternalStoreThreadListAdapter` 或自建前端 store

该方案适合由 Redux、Zustand 等外部前端 store 持有目录状态的应用。OpenDesign 的目录事实源是 Agent Server，另建 store 会复制服务端目录和身份状态，不符合本项目边界。

### 4.4 不采用：`ThreadHistoryAdapter` 管理消息

`ThreadHistoryAdapter` 是消息历史适配器，不是 Agent Server thread 目录适配器。react-langchain 当前任务的消息来自 graph state；额外保存一份消息历史会与 checkpoint、interrupt、edit 和 regenerate 形成双写，因此本次不添加 `ThreadHistoryAdapter`，也不接入 history provider。

## 5. 总体架构

```mermaid
flowchart LR
    UI["assistant-ui Thread 与 ThreadList primitives"]
    Runtime["useStreamRuntime"]
    Catalog["内部 RemoteThreadListRuntime"]
    Adapter["Agent Server RemoteThreadListAdapter"]
    Stream["@langchain/react useStream"]
    Server["LangGraph Agent Server"]

    UI --> Runtime
    Runtime --> Catalog
    Catalog --> Adapter
    Adapter -->|"Threads CRUD 与 metadata"| Server
    Catalog -->|"选中项 externalId"| Stream
    Stream -->|"state、run、stream、interrupt、checkpoint"| Server
```

### 5.1 职责分配

| 能力 | 负责人 | 事实源 |
| --- | --- | --- |
| 任务列表、分页、标题、归档、删除 | `RemoteThreadListAdapter` | Agent Server thread record 与 metadata |
| 新服务端 thread 创建 | adapter `initialize()` | Agent Server `threads.create()` |
| 当前任务消息和运行状态 | `useStreamRuntime` / `useStream` | Agent Server 最新 graph state |
| run、stream、checkpoint、interrupt、resume | react-langchain 与 Agent Server | Agent Server |
| 目录 UI 和交互 | assistant-ui primitives | assistant-ui runtime 投影 |
| 本地 MCP 生命周期 | Tauri 控制面 | Tauri 本地状态 |

Desktop Host 不执行模型工具，不维护 Agent 状态机；Tauri 不拥有 thread 或 run；Agent Server 不管理本地 MCP 进程。

## 6. Thread 身份契约

一个 OpenDesign Engineering Task 一对一映射到一个 Agent Server thread。历史任务和已初始化的新任务必须满足：

```text
RemoteThreadMetadata.remoteId
  == RemoteThreadMetadata.externalId
  == Agent Server thread.thread_id
  == useLangChainStream().threadId
  == run.config.configurable.thread_id
```

assistant-ui 新任务在首次发送前可以暂时持有 `__LOCALID_*`。该 ID 只允许存在于 assistant-ui 内部，不能用于：

- Agent Server Threads、Runs、State 或 History 请求；
- approval、interrupt 或 resume 请求；
- Tauri MCP lifecycle 状态；
- 前端持久化或恢复键。

所有 run-scoped 后端操作以 `useLangChainStream().threadId` 为唯一依据；没有该 ID 时不得发出请求。

## 7. 生命周期与数据流

### 7.1 应用启动

1. assistant-ui 展示一个本地空白新任务。
2. 内部 `RemoteThreadListRuntime` 调用 adapter `list()`。
3. adapter 用 `threads.search()` 分页获取 `graph_id: "agent"` 的 thread。
4. 目录显示普通和归档任务；启动过程不调用 `threads.create()`，也不自动继续任何历史 run。

### 7.2 新任务首次发送

点击“新建任务”只调用 assistant-ui 的 `switchToNewThread()`，不请求 Agent Server。

第一次按 Enter 或点击发送按钮时执行同一个初始化门：

```mermaid
sequenceDiagram
    participant C as Composer
    participant TL as ThreadList runtime
    participant A as RemoteThreadListAdapter
    participant S as Agent Server
    participant R as react-langchain useStream

    C->>C: 阻止 new task 的默认发送
    C->>TL: threadListItem.initialize()
    TL->>A: initialize(localId)
    A->>S: threads.create(graphId="agent")
    S-->>A: thread_id
    A-->>TL: remoteId = externalId = thread_id
    TL-->>R: 响应式绑定 externalId
    C->>C: 等待 stream.threadId === externalId
    C->>R: composer.send()
    R->>S: run.start(thread_id)
```

门的约束：

- 只协调一次发送顺序，不保存长期 ID。
- Enter 与发送按钮共用同一个 callback。
- in-flight ref 合并双击、重复 submit 和 Enter/button 并发。
- 不使用轮询、`setTimeout`、硬等待、前端 UUID 或 404 补建。
- 初始化或绑定失败时不发送，不清空 composer，显示可重试错误。
- 失败后允许用户再次提交并重新走官方 `initialize()`。

### 7.3 切换历史任务

1. 用户选择目录项。
2. `RemoteThreadListRuntime` 把该项 `externalId` 交给内部单任务 runtime。
3. `useStream` 用相同 Agent Server thread ID 加载最新 graph state/messages。
4. 后续发送继续在该 ID 上运行，不调用 `threads.create()`。

### 7.4 归档与删除

- 归档只 patch `opendesign_archived: true`，不修改 Agent Server 的 `idle/busy/interrupted/error` 运行状态。
- 取消归档只 patch `opendesign_archived: false`。
- 删除调用 `threads.delete(threadId)`，含义是永久删除服务端 thread 及其持久化状态；404 按幂等成功处理。

## 8. Agent Server 目录适配层

唯一新增生产适配文件：

```text
apps/desktop-host/src/assistant/agentServerThreadListAdapter.ts
```

适配层实现官方 `RemoteThreadListAdapter`，直接依赖 `@langchain/langgraph-sdk` 的 `Client.threads`：

| assistant-ui 方法 | Agent Server SDK | 规则 |
| --- | --- | --- |
| `list({ after })` | `threads.search()` | `graph_id === "agent"`、`updated_at desc`、opaque offset cursor |
| `initialize()` | `threads.create()` | 首次发送门触发，返回相同 `remoteId/externalId` |
| `fetch(remoteId)` | `threads.get(remoteId)` | 只读取；404 不补建 |
| `rename(remoteId, title)` | `threads.update()` | patch `opendesign_title` |
| `updateCustom(remoteId, custom)` | `threads.update()` | replacement patch `opendesign_custom` |
| `archive(remoteId)` | `threads.update()` | patch `opendesign_archived: true` |
| `unarchive(remoteId)` | `threads.update()` | patch `opendesign_archived: false` |
| `delete(remoteId)` | `threads.delete()` | 永久删除；404 幂等成功 |
| `generateTitle(remoteId, messages)` | `threads.update()` + `createAssistantStream()` | 确定性标题，不启动模型 run |

`list()` 每页请求 `pageSize + 1` 项，只返回 `pageSize` 项，并据此产生 `nextCursor`。cursor 是 adapter 的 opaque token，UI 不解析 offset。

适配层不得：

- 缓存目录或当前 thread ID；
- 加载、转换或保存消息/checkpoint；
- 包装第二套 HTTP 客户端或自定义 Threads 协议；
- 隐式启动 run；
- 读取 Tauri MCP 进程状态。

## 9. Metadata 契约

目录 metadata 使用三个项目命名空间键：

```ts
type OpenDesignThreadMetadata = {
  opendesign_title?: string;
  opendesign_archived?: boolean;
  opendesign_custom?: Record<string, unknown> | null;
};
```

映射规则：

- `remoteId` 和 `externalId` 都取 `thread_id`。
- `status`：`opendesign_archived === true` 时为 `archived`，否则为 `regular`。
- `title`：取 `opendesign_title`；缺失时由 UI 显示 `New Chat`。
- `lastMessageAt`：优先 `state_updated_at`，否则取 `updated_at`。
- `custom`：只接受非数组对象；错误和旧数据降级为 `undefined`。
- rename/archive/unarchive 只 patch 对应顶层键，保留未知 Agent Server metadata。
- `updateCustom()` 遵守 assistant-ui replacement 语义，调用方必须把要保留的未读、模型和工具栏字段合并后整体写入。

所有 `graph_id: "agent"` 的既有 thread 都应列出。没有 OpenDesign metadata 的旧 thread 视为未归档任务，并在第一次 metadata mutation 后渐进补齐。

标题由第一条非空用户可见文本确定：折叠空白、截断到现有 `THREAD_TITLE_MAX_LENGTH`，无文本时使用 `New Chat`。`generateTitle()` 用 `createAssistantStream()` 返回标题，同时 patch metadata，不调用模型。

## 10. “目录历史”与“消息历史”的边界

本次“历史任务”指 Agent Server thread 目录和选中 thread 的最新状态，不等于 checkpoint 时间旅行：

| 用户能力 | 数据路径 |
| --- | --- |
| 查看、分页、重命名、归档、删除任务 | `RemoteThreadListAdapter` -> Threads API |
| 打开任务并恢复消息 | `useStream(threadId)` -> 最新 graph state |
| 继续发送、interrupt/resume | react-langchain -> Runs/State API |
| 查看旧 checkpoint | 本次不实现；未来才使用 `threads.getHistory()` |

正常恢复任务不直接调用 `threads.getHistory()`。如果未来增加 time-travel UI，必须单独设计 checkpoint 选择和恢复语义，不能把它混入目录 adapter。

## 11. UI 行为

- `ThreadList` 和 `ThreadListItem` 继续使用 assistant-ui primitives。
- 分页改用 `ThreadListPrimitive.LoadMore`；是否还有下一页由 runtime 的 `nextCursor` 决定。
- 删除现有“客户端可见数量”分页及其状态模块。
- 现有 rename、archive、unarchive、未读点和 archived view 保留。
- 删除确认文案明确说明“永久删除 Agent Server 任务及其持久化状态”。
- 首次发送错误在 composer 附近显示，输入内容和附件保持不变。

## 12. 错误、并发与兼容性

### 12.1 错误语义

- list/fetch/update 的非 404 错误交给 runtime/UI error boundary 展示或重试。
- fetch 404 不创建替代 thread。
- delete 404 视为目标已达到；其他错误抛出。
- 首次 initialize 失败时不启动 run。
- title 生成不应因模型或网络模型 API 失败，因为它是本地确定性计算加 metadata patch。

### 12.2 并发语义

- 同一个 new task 同时只允许一个 initialize/send in flight。
- thread 切换后 pending UI 状态按 Agent Server thread ID 隔离。
- 旧任务继续发送不得触发 create。
- runtime 或 adapter 不依赖固定时间窗口判定重复请求。

### 12.3 实验性接缝治理

- 精确锁定 assistant-ui/react-langchain 版本，不 patch `node_modules`。
- `assistant-stream` 若被生产代码直接导入，必须声明为直接依赖。
- 升级依赖前运行目录 CRUD、首次发送单 ID、历史切换与消息恢复测试。
- 若上游移除或改变 `unstable_threadListAdapter`，先依据新版官方 API 修订本设计，不建立兼容私有 runtime。

## 13. 文件边界

预期新增的生产文件只有：

```text
apps/desktop-host/src/assistant/agentServerThreadListAdapter.ts
```

现有文件承担现有职责：

- `RuntimeProvider.tsx`：创建稳定 SDK Client/adapter，并传入 `useStreamRuntime()`。
- `thread.tsx`：在现有 composer 内增加局部首次发送门。
- `thread-list.tsx`：改用官方 `LoadMore` primitive。
- `thread-action-dialogs.tsx`：修正永久删除文案。
- `threadCatalogMetadata.ts`：集中 metadata key、解析与标题规范化。

不得新增 `threadIdentityHandoff.ts`、custom runtime、repository、message store 或自定义 Threads client。

## 14. 测试策略

### 14.1 适配层合同测试

- list 搜索条件、排序、`pageSize + 1` 和 cursor。
- legacy metadata 安全映射。
- initialize/fetch/rename/custom/archive/unarchive/delete/generateTitle 的 SDK 调用。
- metadata patch 不覆盖未知键。
- delete 只吞掉 404。

### 14.2 Runtime 组合测试

- `useStreamRuntime()` 收到稳定的 `unstable_threadListAdapter`。
- 生产代码没有外层 `useRemoteThreadListRuntime()`。
- 不注入 History Adapter。

### 14.3 首次发送黑盒测试

- mount/New 不 create。
- Enter 和按钮都严格先 initialize、绑定 ID，再启动一次 run。
- 双击或并发 submit 只有一次 create 和一次 run。
- 四处 thread ID 相等。
- create 失败时无 run、composer 保留；重试成功。
- 历史任务继续发送不 create，服务端消息可渲染。

测试使用可控 Promise、录制 SDK stub 和 transport 推进状态，不使用真实模型、MCP、外网、`sleep` 或硬耗时阈值。

## 15. 发布与文档收敛

实现顺序为：metadata 合同 -> adapter -> runtime 接线 -> 首次发送门 -> 原生分页和删除文案 -> run-scoped ID 审计 -> 全量验证。

只有代码、测试和 build 真实通过后，才把正式架构文档中的历史任务目录标记为“已完成”。未执行的真实 Agent Server smoke 不得写成成功。

## 16. 验收标准

1. 启动和点击“新建任务”都不调用 `threads.create()`。
2. 第一次 Enter 或点击发送只调用一次 `threads.create()` 和一次 `run.start`。
3. `remoteId`、`externalId`、`useLangChainStream().threadId` 与首个 run 的 `configurable.thread_id` 完全相同。
4. 初始化失败不提交 run、不清空 composer；重试成功后只有一个有效服务端 thread。
5. 历史任务可分页列出、切换、加载消息并继续发送，且不调用 `threads.create()`。
6. rename/archive/unarchive/updateCustom 跨重新加载保留，并且不覆盖未知 metadata。
7. delete 调用 Agent Server `threads.delete()`，确认文案准确说明永久删除。
8. 分页使用 `nextCursor` 和 `ThreadListPrimitive.LoadMore`，当前响应页无重复或遗漏。
9. 生产代码没有外层 `useRemoteThreadListRuntime()`、identity handoff、History Adapter 或 `node_modules` patch。
10. approval、interrupt、resume 和 state refresh 永不请求 `__LOCALID_*`。
11. 测试不依赖真实模型、MCP、外网 API、固定等待或机器硬耗时阈值。

## 17. 参考资料

- <https://www.assistant-ui.com/docs/runtimes/concepts/threads>
- <https://www.assistant-ui.com/docs/runtimes/concepts/adapters#history-adapter>
- <https://www.assistant-ui.com/docs/runtimes/langchain>
- <https://docs.langchain.com/oss/javascript/langgraph-sdk/react-stream>
- <https://docs.langchain.com/langsmith/agent-server-api/threads/create-thread>
- <https://docs.langchain.com/langsmith/agent-server-api/threads/search-threads>
- <https://docs.langchain.com/langsmith/agent-server-api/threads/get-thread-state>
- <https://docs.langchain.com/langsmith/agent-server-api/threads/get-thread-history>
- <https://docs.langchain.com/langsmith/agent-server-api/threads/patch-thread>
- <https://docs.langchain.com/langsmith/agent-server-api/threads/delete-thread>
