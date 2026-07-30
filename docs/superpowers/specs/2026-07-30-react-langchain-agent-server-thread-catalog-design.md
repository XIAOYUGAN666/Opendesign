# OpenDesign react-langchain 自托管 Agent Server 线程目录设计

日期：2026-07-30

状态：设计已批准；官方直接集成兼容性门禁失败，实施暂停

## 0. 执行门禁结论（2026-07-30）

在不修改 assistant-ui 源码、不增加 identity bridge、且只使用 `useStreamRuntime({ unstable_threadListAdapter })` 的约束下，直接黑盒测试失败：`initialize()` 正确创建并返回 `server-thread-1`，但 `@langchain/react` 的首个 `run.start` 仍提交新生成的 UUID，而非该 `externalId`。这会产生两个身份，违反本设计第 2 节的单一 canonical thread ID 决策。

曾验证将 `@assistant-ui/react`、`@assistant-ui/react-langchain`、`@assistant-ui/react-streamdown` 对齐至 0.15.1、0.0.22、0.3.8：依赖树可收敛到一个 core/store 0.3.x，但现有产品代码使用的 `useAssistantRuntime` 在 0.15 中已移除，构建失败。该尝试已回退，未写入产品依赖锁。

因此本文第 4—8 节描述的是已批准的目标，而不是可在当前公开 react-langchain 合同下实现的行为。除非上游修复首个 run 的 thread ID 传递，或用户明确放宽“无桥接 / 不切换 runtime”的约束，否则不得进入生产实现。

## 1. 文档权威性与范围

本文定义 OpenDesign Desktop Host 的跨应用重启任务目录、历史恢复与永久删除行为。它将用户可见的工程任务映射到 LangGraph Agent Server 的持久化 thread，不改变 Agent 的推理、工具执行或 MCP 生命周期。

事实优先级如下：

1. docs/PRODUCT_POSITIONING.md 是产品方向事实源；
2. docs/architecture/windows-desktop-agent-core-loop.md 是当前运行架构事实源；
3. assistant-ui、LangChain React 与 LangGraph Agent Server 的官方文档和已安装 API 定义框架合同；
4. 当前代码和测试证明本地实际行为；
5. 本文描述已批准的目标设计和待实施变更，不是完成声明。

本文覆盖：

- 通过 Agent Server 自身的 Threads API 持久化和枚举任务目录；
- 历史任务的消息、checkpoint 和 interrupt 恢复；
- 标题、归档、未读状态的最小 metadata；
- 永久删除 Agent Server thread；
- 首次发送时的单一 canonical thread ID 合同；
- Desktop Host 的测试、ADR 和架构文档更新。

本文不覆盖：

- AssistantCloud、账号、跨设备同步或前端 Redux/Zustand 线程存储；
- 自定义消息协议、SSE parser、Agent runtime、消息历史数据库或第二个后端服务；
- Agent Graph、Deep Agents、checkpointer、Store、Runtime Context、MCP middleware、Tauri MCP 生命周期或 MCP provider 的修改；
- 自动打开最近任务、自动恢复退出前任务，或自动继续执行历史任务；
- 回收站、软删除、删除后恢复或批量删除。

## 2. 用户决策

已确认的产品决策：

1. Desktop renderer 的唯一主线保持 assistant-ui 加 react-langchain 加 LangGraph Agent Server；
2. Agent Server 是任务目录、运行、checkpoint 和持久化消息的唯一后端事实源；
3. 应用启动时打开空白新任务，同时在侧栏枚举历史；用户点击历史任务才恢复其状态；
4. 所有 metadata.graph_id 等于 agent 的既有 Agent Server threads 都必须显示，即使没有 OpenDesign metadata；
5. 删除是永久删除，不再只是从当前 renderer 列表移除；
6. 首次发送只能产生一个 Agent Server thread；导航层和本地 ID 都不能创建第二条 thread；
7. 不切换到 react-langgraph runtime。

## 3. 当前事实与问题定义

当前 RuntimeProvider 只调用一次 react-langchain 的 useStreamRuntime，且没有 cloud、create、delete 或 thread-list adapter。这个接线保持为唯一 runtime 的基础。

当前自定义 `langGraphThreadListAdapter` 已从工作树删除。旧实现把导航层、本地 ID 和 Agent Server 创建职责混在一起，并在 UUID 404 时补建 thread，把身份错误伪装成历史恢复。

当前删除对话框明确表示“从当前列表移除”，并说明 Agent Server 历史不会删除。因此应用重启后无法枚举既有任务，也无法让用户真实删除任务。

Agent Server 提供 threads.search、threads.get、threads.update 和 threads.delete；其 thread metadata 可按 graph_id 筛选。Agent Server 已持有 graph state、checkpoint 与 interrupt，Desktop Host 不需要也不得复制消息历史。

## 4. 目标架构

最终路径固定为：

~~~text
assistant-ui Thread / ThreadList primitives
  -> @assistant-ui/react-langchain useStreamRuntime({
       unstable_threadListAdapter: { ... }
     })
  -> @langchain/react useStream
  -> LangGraph Agent Server
~~~

Desktop Host 只使用 `useStreamRuntime` 的 `unstable_threadListAdapter` 属性。不在 `useStreamRuntime` 外层再包线程 runtime；不引入 adapter 工厂、额外运行时、状态桥接、前端线程 store 或对 assistant-ui / node_modules 的修改。

`unstable_threadListAdapter` 的对象字面量直接写在 `RuntimeProvider.tsx`，只做 Agent Server Threads API 的调用与返回值映射。它不是 OpenDesign 自定义线程框架或通用封装。

### 4.1 职责边界

| 责任 | 唯一所有者 |
| --- | --- |
| 新任务、任务切换、列表与对话框交互 | assistant-ui ThreadList primitives |
| 首次 thread 的创建与 canonical thread_id | unstable_threadListAdapter.initialize → Agent Server Threads API |
| run 提交、流式、消息 hydrate | @langchain/react useStream |
| 消息、graph state、checkpoint、interrupt 与恢复 | LangGraph Agent Server |
| 历史目录、标题、归档、未读和删除 API 映射 | RuntimeProvider 中的 unstable_threadListAdapter 对象 |
| 聊天页、连接器页等产品导航 | AppNavigation，不保存任务 ID |
| 审批、interrupt 等 thread-scoped 请求 | useLangChainStream().threadId |

Desktop Host 不得以 assistant-ui 的 __LOCALID、mainThreadId、remoteId 或 AppNavigation state 替代 Agent Server thread_id。

### 4.2 唯一身份合同

`initialize()` 是首次真实发送触发的唯一创建点。它直接调用 `client.threads.create()`，并将返回的 `thread_id` 同时作为 `remoteId` 与 `externalId` 返回；不在点击“新建任务”时创建。

`useStreamRuntime` 必须将该 `externalId` 用于首个 run。这个要求不新增任何 ID 传递逻辑、前端 UUID、延时、重试猜测或补建线程，而是只验证官方实验属性的直接行为。

历史任务已经有 `externalId`。选择它们时不调用 `initialize()`，而是直接使用同一 `thread_id` hydrate。

### 4.3 不允许的实现

- 不在 `useStreamRuntime` 外层再包线程 runtime；
- 不在 AppNavigation、AssistantShell 或侧栏中生成 UUID；
- 不在 initialize 之外调用 threads.create；
- 不新增状态桥接、adapter 工厂、wrapper 或自定义 runtime；
- 不让 fetch 遇到 404 时创建 thread；
- 不维护前端消息历史、checkpoint 镜像或自定义 run 状态机；
- 不将 Agent Server 的进程、端口、cwd 或 MCP 生命周期字段写入 thread metadata；
- 不改为 react-langgraph runtime。

## 5. unstable_threadListAdapter 的直接 Agent Server 映射

`RuntimeProvider.tsx` 内的 `unstable_threadListAdapter` 对象直接调用 Agent Server Threads API。除这个官方属性的对象值外，不新增任何适配层、类、工厂或抽象。

### 5.1 列表与恢复

list 使用：

~~~ts
client.threads.search({
  metadata: { graph_id: "agent" },
  limit: pageSize,
  offset,
  sortBy: "state_updated_at",
  sortOrder: "desc",
  select: ["thread_id", "created_at", "updated_at", "state_updated_at", "metadata"],
})
~~~

pageSize 固定为 50。该官方属性的 `list({ after })` 将 after cursor 编码为 Agent Server offset；仅在结果等于 pageSize 时提供 nextCursor。UI 继续使用 assistant-ui 的加载更多机制。

每个服务器条目映射为：

~~~ts
{
  remoteId: thread.thread_id,
  externalId: thread.thread_id,
  status: metadata.archived === true ? "archived" : "regular",
  title: metadata.title ?? "新任务",
  custom: metadata.custom,
  lastMessageAt: state_updated_at ?? updated_at ?? created_at,
}
~~~

缺少 OpenDesign metadata 的旧 thread 不是异常，也不在读取时回写或迁移。只要 graph_id 为 agent，就应出现在目录中。选择它时由 useStream 对同一 externalId hydrate Agent Server 状态；不添加 ThreadHistoryAdapter。

fetch 只调用 client.threads.get(threadId) 并进行同样映射。404 是不存在或被其他客户端删除，必须向上抛出；绝不创建新资源。

### 5.2 metadata

OpenDesign 只使用以下最小 metadata：

~~~ts
type OpenDesignThreadMetadata = {
  opendesign_thread_list: true;
  title?: string;
  archived?: boolean;
  custom?: { unread?: boolean };
};
~~~

metadata.title、metadata.archived 与 metadata.custom 保持与既有目录兼容。每一次 rename、archive、unarchive、updateCustom 或 generateTitle 通过 threads.update 提交局部变化，保留 graph_id 和其他未知服务器 metadata。第一次写入时补充 opendesign_thread_list: true。

generateTitle 从首条可显示的用户文本得到最多 THREAD_TITLE_MAX_LENGTH 个字符的确定性标题，写入 metadata.title，并按 `unstable_threadListAdapter` 所需结果返回 assistant stream。它不调用模型，不发起第二次 Agent run。

### 5.3 归档与未读

archive 与 unarchive 只切换 metadata.archived。archive 不是 Agent Server thread status，也不取消、暂停或删除运行。

未读状态只使用 metadata.custom.unread。它是目录呈现状态，不进入 LangGraph state、Runtime Context、Tauri state 或 MCP config。

### 5.4 请求状态与恢复

目录请求失败不能渲染为“没有历史”。Desktop Host 提供最小的只读目录请求状态：

- 初次 list 期间显示现有 loading 呈现；
- list 失败时显示“无法加载历史任务”的错误和重试入口；
- 失败不清空已成功加载的目录；
- rename、archive、unread 与 delete 失败由现有操作对话框或菜单显示可重试错误；
- 不增加全局 Agent store、toast 状态机或第二个网络层。

## 6. 用户可见行为

### 6.1 应用启动与历史恢复

应用启动时：

1. assistant-ui 创建空白新任务；
2. 目录适配器并行加载 Agent Server 中 graph_id 为 agent 的 regular 与 archived threads；
3. 侧栏显示历史目录；
4. 不自动选择最近任务，也不恢复退出前任务；
5. 用户点击历史项后才切换并 hydrate 该任务；
6. 若恢复的 state 含 pending interrupt，审批 UI 出现，但不自动 resume 或重跑。

### 6.2 永久删除

删除对话框文案固定为“永久删除此任务？”。正文必须说明该操作会请求删除 Agent Server 保存的任务，不再使用“从当前列表移除”或“历史不会删除”的描述。

删除流程：

1. 用户确认；
2. assistant-ui item.delete 调用 adapter.delete(remoteId)；
3. adapter 调用 client.threads.delete(remoteId)；
4. 成功或 404 时任务从目录移除；
5. 当前任务删除成功后，切换到空白新任务；不自动选择另一条历史；
6. 非当前任务删除成功后，不改变当前任务；
7. 非 404 失败时保留目录项与当前任务，并在对话框中显示错误。

删除运行中的任务不自动调用 cancel。若 Agent Server 拒绝删除 busy thread，界面显示服务器错误并允许用户稍后重试；不会隐式取消运行。

### 6.3 恢复与删除后的边界

选择不存在的历史任务时，fetch 的 404 显示“任务已不存在或已被删除”，并提供返回目录的路径；不得创建同名或新 UUID 的替代任务。

删除完成后重新挂载 RuntimeProvider 或重启应用，threads.search 不得再返回该任务。该验收以 Agent Server 查询为准，而非仅检查本地 DOM。

## 7. 稳定性与版本门禁

unstable_threadListAdapter 是本期唯一的框架不稳定依赖。它不允许被无测试地升级、替换或移除。

实施时：

- 将 @assistant-ui/react 固定升级到 0.15.1、@assistant-ui/react-langchain 固定升级到 0.0.22、@assistant-ui/react-streamdown 固定升级到 0.3.8；三者必须解析为同一 @assistant-ui/core / @assistant-ui/store 0.3.x 代际，并锁定 package-lock.json 中实际解析的版本；
- 不将 assistant-ui 其他大版本迁移混入本功能；
- 新增对真实 useStreamRuntime 和 unstable_threadListAdapter 的兼容性集成测试；
- 每次依赖升级前后都执行该测试；
- 若当前官方扩展点无法保证第 4.2 节的单一 ID 合同，停止实施并记录最小复现及上游缺口；不得回退到私有 runtime、node_modules patch 或导航层 thread owner。

## 8. 测试设计

实施采用 TDD：每个 unstable_threadListAdapter 行为与 identity 合同先有失败测试，再有最小生产实现。

### 8.1 unstable_threadListAdapter 契约测试

至少覆盖：

1. list 只返回 graph_id 为 agent 的 threads，并按 state_updated_at 降序映射；
2. initialize 只在首次真实发送时调用 client.threads.create，并返回该 thread_id 作为 remoteId 和 externalId；
3. 无 OpenDesign metadata 的 legacy thread 使用标题“新任务”、regular 状态和未定义 custom；
4. after cursor 正确转换 offset 与 nextCursor；
5. fetch 成功映射，404 不调用 create；
6. rename、archive、unarchive 与 updateCustom 只 patch 目标 metadata 字段，保留未知字段；
7. generateTitle 截断首条可显示用户文本，不调用模型；
8. delete 调用 threads.delete；404 成功，其他错误向上抛出。

### 8.2 首次发送 runtime 集成测试

测试必须使用真实 `useStreamRuntime`，并仅 mock Agent Server 网络 I/O；不得手工模拟 assistant-ui `ThreadList` 状态。

至少覆盖：

1. 点击新建任务不调用 threads.create；
2. 首条消息只调用一次 threads.create；
3. run.start 的 configurable.thread_id、stream.threadId、initialize 返回的 remoteId 与 externalId 全部相同；
4. 运行中不存在第二条服务器 thread；
5. approval 与 interrupt 路径只请求 stream.threadId；
6. 不使用 sleep、固定毫秒等待或外部 API 性能阈值。

### 8.3 恢复、目录与删除集成测试

至少覆盖：

1. RuntimeProvider 卸载并重新挂载后可重新 list 历史；
2. 点击 legacy 历史项后用既有 externalId hydrate 消息；
3. 含 interrupt 的历史项恢复审批 UI，提交审批仍使用该 ID；
4. rename、archive、unarchive 与 unread 在重新挂载后保持；
5. 当前任务永久删除后进入空白新任务；
6. 非当前任务删除不切换当前任务；
7. 删除后重新 list 不再出现；
8. delete 或 list 失败显示错误并保留可恢复 UI 状态。

### 8.4 本地 Agent Server smoke

使用实际的 client.threads.create、search、update 与 delete 创建带唯一测试标记的临时 thread。创建请求必须传入 `metadata.graph_id: "agent"` 和只属于该次 smoke 的 metadata 标记；不调用模型或外部 MCP。验证应用级重启后的 list，然后删除该测试 thread。

测试只能处理它自己创建并带有唯一标记的 thread，不得枚举后批量删除用户已有历史。

### 8.5 验证命令

~~~powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test
npm run build

cd D:\AI\Opendesign
graphify update .
~~~

Agent Server 与 Tauri/MCP 未被修改时，不要求为本功能重复运行其全部专项测试；真实 local Agent Server smoke 的结果必须记录在开发测试文档中。

## 9. 预期代码归属

~~~text
apps/desktop-host/src/
├── assistant/
│   └── RuntimeProvider.tsx
├── components/assistant-ui/
│   ├── thread-list.tsx
│   └── thread-action-dialogs.tsx
└── test/
    ├── reactLangChainThreadCatalogLifecycle.test.tsx
    ├── threadActionDialogs.test.tsx
    └── thread-list.test.tsx
~~~

职责不得混合：

- RuntimeProvider 只组合一个 useStreamRuntime，并以内联 unstable_threadListAdapter 直接映射 Agent Server Threads API 和 metadata；
- UI 文件只呈现官方 ThreadList primitives 与错误/确认文案；
- 测试不依赖真实模型或外部 API 耗时。

## 10. 文档变更

实施完成后同步更新：

- 新建 docs/adr/0002-react-langchain-agent-server-thread-catalog.md，部分取代 ADR 0001 的 renderer-session-only 目录结论；
- docs/architecture/desktop-host-frontend-architecture.md；
- docs/architecture/windows-desktop-agent-core-loop.md；
- docs/current-architecture.md；
- docs/DEVELOPMENT_TESTING.md；
- apps/desktop-host/CONTEXT.md。

文档必须区分：

- 已完成：本地 Agent Server thread 目录、选择恢复、metadata、永久删除；
- 预留：生产部署使用的持久化数据库、身份认证、跨设备同步；
- 未完成：AssistantCloud、回收站、自动恢复最后任务、批量管理。

## 11. 验收标准

- [ ] 应用启动为空白新任务，同时显示 Agent Server 历史目录。
- [ ] metadata.graph_id 为 agent 的 legacy thread 不因缺少 OpenDesign metadata 被隐藏。
- [ ] 点击历史项仅恢复，不自动运行。
- [ ] 历史 interrupt 能恢复审批 UI，且审批使用同一个 canonical thread_id。
- [ ] 首条消息只产生一个 Agent Server thread，并以相同 ID 提交 run。
- [ ] 代码中不再存在 fetch 404 自动创建或导航层 thread 创建。
- [ ] rename、archive、unarchive、unread 在重新挂载后保留。
- [ ] 删除对话框准确描述永久删除。
- [ ] 删除调用 Agent Server Threads API；删除后重新查询不出现该任务。
- [ ] 删除失败不丢失 UI 项，404 删除幂等成功。
- [ ] 目录加载失败不伪装为空列表，并能重试。
- [ ] RuntimeProvider 仍只有一个 useStreamRuntime，Agent Server、Tauri 与 MCP 边界未被扩张。
- [ ] Desktop Host 测试、构建和 graphify 更新通过，真实 smoke 不调用模型。

## 12. 官方参考

- assistant-ui Threads：<https://www.assistant-ui.com/docs/runtimes/concepts/threads>
- assistant-ui LangChain React Runtime：<https://www.assistant-ui.com/docs/runtimes/langchain>
- assistant-ui Agent Server 线程目录示例（采用其公开的 `unstable_threadListAdapter` 合同，不采用其 react-langgraph runtime）：<https://www.assistant-ui.com/docs/runtimes/langgraph/threads>
- assistant-ui `react-langchain` 0.0.22 的公开实现：<https://github.com/assistant-ui/assistant-ui/blob/60dc75685ef54da96825001332def621e045f3cb/packages/react-langchain/src/useStreamRuntime.ts>
- assistant-ui Thread List：<https://www.assistant-ui.com/docs/ui/thread-list>
- LangSmith Agent Server Threads：<https://docs.langchain.com/langsmith/use-threads>
- LangSmith Agent Server Delete Thread：<https://docs.langchain.com/langsmith/agent-server-api/threads/delete-thread>
- LangSmith local development and persistence：<https://docs.langchain.com/langsmith/local-dev-testing>

## 13. 已关闭问题

- 采用 useStreamRuntime 的自托管目录扩展，而不是 AssistantCloud、前端外部 store 或第二个后端；
- 启动时显示空白新任务，不自动打开最近或退出前任务；
- legacy threads 全部显示并按需补写 metadata；
- 删除为永久删除，没有回收站；
- canonical thread ID 只能由 unstable_threadListAdapter.initialize 调用 Agent Server 创建；
- 本期不升级到 react-langgraph；直接依赖变更为将 `@assistant-ui/react` 精确升级到 `0.15.1`、`@assistant-ui/react-langchain` 精确升级到 `0.0.22`、`@assistant-ui/react-streamdown` 精确升级到 `0.3.8`，三者必须共享同一 assistant-ui core/store 代际。
