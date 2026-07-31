# Desktop Host 线程流生命周期修复设计

日期：2026-07-31
状态：已批准，实施中

## 1. 问题与证据

Desktop Host 通过 `useStreamRuntime({ unstable_threadListAdapter })` 恢复 Agent Server 的历史任务。当前 assistant-ui 的 remote thread-list runtime 会为每个被打开过的任务保留一个运行时实例；每个实例中的 `@langchain/react useStream` 都会建立根事件流。

浏览器回归压测已稳定复现：从干净页面连续切换 14 个历史任务后，旧任务的 `/stream/events` 未关闭，`/state`、`/history` 与发送所需的 `/commands` 请求进入 pending。用户消息停在“助手正在处理”，而 Tauri、WebView 和 Agent Server 进程仍然存活。

同一开发会话还记录到 Vite 对 `thread-action-dialogs.tsx` 和 `ArchivedThreadsView.tsx` 的 Fast Refresh 非兼容失效；两者都在组件模块中同时导出了非组件值。该路径会让 Tauri 开发 WebView 处于不可靠的热更新状态并表现为白屏。

## 2. 目标与边界

目标：

- 每次只保留当前任务的浏览器端流订阅，避免同源连接池耗尽。
- 切换离开的任务不取消 Agent Server 上正在运行的任务；再次打开时仍按官方 `useStream` 重新连接、加载状态和恢复运行。
- 消除已记录的 Fast Refresh 非兼容导出边界。
- 保持现有 `useStreamRuntime`、`unstable_threadListAdapter`、Agent Server thread 目录和首次发送门，不引入第二个 runtime、前端 thread store 或私有协议。

非目标：

- 不升级或 patch `node_modules`；已核对当前发布版 assistant-ui core，仍保留历史 thread runtime，升级本身不能消除该问题。
- 不改变 Agent Server、Tauri MCP 生命周期或模型/工具策略。
- 不取消、删除或重建历史任务的服务端 run。

## 3. 设计

### 3.1 活动流生命周期守卫

在 `RuntimeProvider` 的 `AssistantRuntimeProvider` 内挂载一个局部组件，使用 assistant-ui 的公开 AUI state/client API 观察 `threads.mainThreadId`。

当活动任务变更后：

1. 读取上一个任务 ID；首次挂载时只记录，不 detach。
2. 若上一个任务仍不是当前主任务，且其状态为 `regular` 或 `archived`，调用 `aui.threads().item({ id: previousId }).detach()`。
3. `new` 的本地临时任务不 detach，避免触发未初始化任务的 runtime 异常。
4. 再次快速切回的任务在 detach 前重新确认主任务 ID，避免误释放当前任务。

`detach()` 是 assistant-ui remote thread-list runtime 的公开生命周期操作：它卸载旧任务的 hook 实例。由此触发 `useStream` 的清理，客户端断开而不请求服务端取消；LangChain 的 `disconnect()` 语义正是“不取消服务端 run”。

### 3.2 Fast Refresh 模块边界

- 将 `useThreadActions` 移出 `thread-action-dialogs.tsx`，让该组件模块只导出 React 组件。
- 将 `formatArchivedThreadDate` 移出 `ArchivedThreadsView.tsx`，让该组件模块只导出 React 组件。
- 调整消费者和测试导入，不改变动作、归档或日期显示语义。

## 4. 数据流

```mermaid
sequenceDiagram
    participant U as 用户
    participant TL as assistant-ui ThreadList
    participant L as 生命周期守卫
    participant S as useStream
    participant AS as Agent Server

    U->>TL: 选择历史任务 B
    TL->>S: 绑定并加载 B
    TL-->>L: mainThreadId 从 A 变为 B
    L->>L: 确认 A 不是当前任务且已初始化
    L->>S: detach A 的 runtime
    S-->>AS: 断开 A 的客户端事件流（不取消 run）
    U->>S: 在 B 发送消息
    S->>AS: commands / stream
```

## 5. 测试与验收

先编写失败的回归测试，再实现：

1. 使用可控、永不结束的测试 transport 连续切换超过浏览器连接槽数量的任务，断言旧流会被关闭，活动流数量始终为一个。
2. 覆盖快速切换和 `new` 任务，确保不会 detach 当前任务或未初始化任务。
3. 保留并通过现有历史目录、首次发送、归档和删除测试。
4. 使用 Playwright 对实际开发服务连续切换历史任务后发送消息；不应出现“正在加载任务…”常驻或 pending `/commands`。
5. 在 Vite 开发服务中触发相关模块的热更新，页面保持可渲染，不再产生这两个非兼容导出日志。

验收标准：连续打开任意数量的历史任务后，当前任务仍可加载和发送；网络中不累积历史 `/stream/events` 连接；离开任务的服务端 run 不被取消；开发 WebView 不再因这两个模块的 Fast Refresh 边界失效而白屏。

## 6. 文档影响

实现和验证完成后，更新 Desktop Host 运行时架构说明与开发测试记录，明确“历史任务目录保持服务端事实源，但 Desktop Host 只维持活动任务的流连接”。
