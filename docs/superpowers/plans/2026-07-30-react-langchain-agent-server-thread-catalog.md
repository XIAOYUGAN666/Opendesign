# React LangChain + Agent Server 线程目录实施计划

**目标：** 保持 react-langchain 为每个已选 Agent Server thread 的官方运行时；使用外层 `useRemoteThreadListRuntime` 和 Agent Server Threads API 实现跨重启目录、恢复、metadata 操作和永久删除。

**约束：** 不切换到 react-langgraph，不使用 Assistant Cloud，不增加自定义 runtime、ID bridge、前端 UUID、消息/checkpoint store、node_modules patch 或第二个后端。无服务端 thread 的新任务只在用户首次提交时创建服务端记录。

## 任务 1：固定生命周期契约（先测试）

修改 `apps/desktop-host/src/test/reactLangChainDefaultLifecycle.test.tsx`：

- 保留默认单线程首发测试；
- 新增外层 `useRemoteThreadListRuntime`、内层 `useStreamRuntime` 的黑盒测试；
- 先调用 `aui.threadListItem().initialize()`，确认它返回服务端 ID；
- 确认 `useLangChainStream().threadId` 绑定到该 ID 后再发送；
- 断言只出现一次 `run.start`，并且 run 的 `configurable.thread_id` 与 `remoteId`、`externalId` 完全相同；
- 断言流式输出能渲染。

不把“直接 `thread().append()` 绕过初始化门”的旧失败解释为框架不兼容。

## 任务 2：实现官方目录组合

修改 `apps/desktop-host/src/assistant/RuntimeProvider.tsx`：

- 用官方 `useRemoteThreadListRuntime({ runtimeHook, adapter })` 作为唯一目录 runtime；
- `runtimeHook` 内保持正常 `useStreamRuntime({ apiUrl, assistantId })`；
- 用 `@langchain/langgraph-sdk` 的 `Client` 调用 `threads.search/get/create/update/delete`；
- 在内联 `RemoteThreadListAdapter` 中直接映射 list、initialize、fetch、rename、archive、unarchive、delete、generateTitle；
- 不再传 `unstable_threadListAdapter`，不创建独立 adapter 文件。

历史恢复只使用 server `thread_id`；不在前端复制消息或 checkpoint。

## 任务 3：在 composer 中实现首次发送初始化门

修改 `apps/desktop-host/src/components/assistant-ui/thread.tsx`：

- 在 `ComposerPrimitive.Root` 的提交路径调用 `preventDefault()`；
- 对空白项目等待 `aui.threadListItem().initialize()`；
- 观察 `useLangChainStream().threadId` 与新 `externalId` 相等后，再调用官方 `composer.send()`；
- 已有服务端 ID 的任务直接发送；
- 初始化失败时不发送，显示错误并允许同一次文本重试；
- Enter 和发送按钮必须走同一提交路径。

这个小型提交门只负责等待官方初始化完成，不保存或转换 thread ID，也不实现自定义运行时。

## 任务 4：完成 Agent Server 目录映射与 UI 行为

修改 `RuntimeProvider`、`thread-list.tsx`、`thread-action-dialogs.tsx` 及其测试：

- `search({ metadata: { graph_id: "agent" } })` 映射列表与 offset pagination；
- `get()` 映射选择历史任务；
- `update()` 合并 metadata，支持标题和归档；
- `delete()` 永久删除，404 视为成功；
- 删除确认文案明确“永久删除 Agent Server 任务及其持久化状态”；
- 使用 `ThreadListPrimitive` 的 New、Trigger、LoadMore 和 item actions，不让导航层管理 task ID。

## 任务 5：run-scoped 操作与回归测试

- Approval、interrupt、resume 全部使用 `useLangChainStream().threadId`；
- 覆盖列表、分页、切换、恢复、metadata 合并、归档和永久删除；
- 覆盖新任务不创建、首次发送单创建、历史发送不创建；
- 保留模型/MCP 无关的录制 transport 测试；可选本地 Agent Server CRUD smoke 只创建唯一标记的测试 thread 并在 finally 删除它。

## 任务 6：文档与验证

更新 ADR、当前架构、Desktop Host 架构和测试文档，记录本设计已完成的部分及真实执行的验证命令。

最低验证：

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- reactLangChainDefaultLifecycle.test.tsx
npm test
npm run build
```

需要同步运行 `graphify update .`，但不提交或覆盖工作树中与本任务无关的既有改动。
