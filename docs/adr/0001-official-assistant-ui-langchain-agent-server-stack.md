# 采用 assistant-ui、LangChain React Runtime 与 Agent Server 官方主线

## Status

Accepted — 2026-07-30

## Context

OpenDesign 的桌面端需要同时支持流式消息、Deep Agents 自定义 state、MCP 工具、interrupt/resume 和按次运行的模型配置。此前前端导航、assistant-ui runtime 和自定义 LangGraph thread adapter 都参与了 thread 创建与切换，产生了临时 UUID、读取时补建 thread、重复切换以及同一个 UI 任务可能对应多个 LangGraph thread 的竞态。

本决策的目标不是再设计一套聊天运行时，而是把各层收敛到框架已经提供的职责边界：

- assistant-ui 负责 React 交互、Thread/ThreadList 和前端 runtime 状态；
- `@assistant-ui/react-langchain` 负责把 assistant-ui 接到 `@langchain/react` 的 `useStream`；
- LangGraph SDK 负责 Agent Server 的 assistants、threads 和 runs 协议；
- LangGraph Agent Server 负责 graph 运行、checkpoint、Store 和运行生命周期；
- Deep Agents / LangChain / MCP 负责 Agent 编排、模型调用与工具执行。

## Decision

### 1. 固定官方技术路径

Desktop renderer 使用以下唯一主线：

```text
assistant-ui Thread / ThreadList primitives
    -> @assistant-ui/react-langchain useStreamRuntime
    -> @langchain/react useStream + LangGraph SDK
    -> LangGraph Agent Server
    -> globally compiled Deep Agents graph
```

前端不实现自定义消息协议、SSE parser、run 状态机、Agent 状态机或第二套 thread persistence。

### 2. 使用 react-langchain 官方默认运行时

`RuntimeProvider` 只按 [LangChain React Runtime 官方文档](https://www.assistant-ui.com/docs/runtimes/langchain) 调用一次：

```tsx
const runtime = useStreamRuntime({
  apiUrl: "http://127.0.0.1:2024",
  assistantId: "agent",
});
```

当前主线不传入以下扩展：

- `unstable_threadListAdapter`
- `create` / `delete`
- `cloud`
- 用于应用导航的 `onThreadIdChange`

不在 `useStreamRuntime` 外再嵌套第二个 remote runtime，也不直接调用 LangGraph thread catalog API。

### 3. UI thread 与 Agent Server thread 分别由官方层持有

- assistant-ui 负责当前 renderer session 中的 Thread/ThreadList 状态。新任务通过 `ThreadListPrimitive.New`（或同一 runtime 的 `threads().switchToNewThread()`）切换，列表项通过 `ThreadListItemPrimitive.Trigger` 切换。
- `@langchain/react` 的 `useStream` 是 Agent Server thread identity 的唯一所有者。首次提交时，如果尚未绑定 thread，它生成 canonical `threadId`，并用同一个 ID 提交 run。
- 需要调用 Agent Server thread-scoped API 的前端代码只读取 `useLangChainStream().threadId`；assistant-ui 的内部本地 ID、`mainThreadId`、`remoteId` 和 `externalId` 都不得替代服务器 thread ID。
- `AppNavigation` 只管理 `chat`、`plugins` 等产品 surface 及其前进/后退历史，不保存、创建或恢复 thread ID。
- `AssistantShell` 不根据导航状态调用 `switchToThread()`。

官方默认模式下，assistant-ui 的 ThreadList 是 renderer-session 内的 in-memory catalog。Agent Server 仍持久化已经运行的 graph thread/checkpoint，但应用重启后自动枚举并恢复这些历史任务尚未完成。本 ADR 不用自定义 adapter 掩盖这一缺口；若后续需要跨重启历史目录，必须基于 react-langchain 的官方支持或 Assistant Cloud 单独决策。

### 4. Agent Server 是后端运行与 graph 持久化边界

- `apps/agent-server` 在模块加载时调用一次 `create_deep_agent(...)`，导出编译后的全局 `agent`。
- `langgraph.json` 注册 `./app/agent/agent.py:agent`，不使用每次运行重建 graph 的工厂。
- checkpointer、Store 和运行生命周期由 Agent Server 注入；graph 代码不自行创建服务器级持久化对象。
- 每次 model call 的模型选择继续来自 Runtime Context。
- 每个 run 的 MCP discovery 继续由共享 middleware 按 `run_id` 隔离；共享实例不得把 registry 泄漏到其他 run。

### 5. 各层只承担自己的控制面职责

- Desktop renderer：用户输入、Thread/ThreadList 展示、run 状态投影、模型选择、MCP 状态展示和 HITL resume。
- Tauri：本地 MCP 安装、启动、停止、健康检查、进程/端口和官方 MCP 配置。
- Agent Server：graph、threads、runs、checkpoint、Store、Runtime Context、interrupt/resume 和 MCP tool loading。
- MCP provider：FastMCP/MCP 官方协议与由类型标注、Pydantic、docstring 产生的 schema。

### 6. 不自研 thread catalog 兼容层

OpenDesign 当前不启用 `unstable_threadListAdapter`，也不启用 Assistant Cloud。框架升级时以 react-langchain 官方默认示例和公开 API 为准；若默认模式不能覆盖跨重启历史、远端 rename/archive/delete 或 branch rehydration，应把它们标为未完成能力并另立 ADR，不能在导航或 adapter 中补写第二套生命周期。

## Rejected alternatives

- **由 `AppNavigation` 生成 UUID 并控制 thread**：形成第二个 thread owner，并把路由生命周期耦合到 Agent Server identity。
- **`fetch()` 遇到 404 自动创建**：把身份竞态伪装成恢复逻辑，可能创建幽灵 thread。
- **使用 `unstable_threadListAdapter` 维护 Agent Server thread catalog**：偏离当前选定的 react-langchain 官方默认接入，并再次引入应用侧 thread 生命周期。
- **在 `useStreamRuntime` 外再嵌套 `useRemoteThreadListRuntime`**：重复管理 active/new thread 和初始化生命周期。
- **前端直接调用自研 run/stream REST 层**：绕过 `@langchain/react` 与 assistant-ui 的官方初始化、流式状态和 interrupt 组合。
- **每个 run 调用 graph factory**：当前模型和 MCP 差异都能通过 Runtime Context 与 middleware 处理，不需要重编译 graph。

## Consequences

- Agent Server thread 身份只有 `@langchain/react` `useStream` 一个事实源，首条消息不会因导航或自定义 adapter 再创建第二个 thread。
- UI 导航与会话切换解耦；返回“连接器”等 surface 不会偷偷切换 Agent thread。
- 前端连接代码与官方默认示例保持同形，框架升级不再依赖私有 thread adapter。
- 当前 ThreadList 仅保证 renderer session 内可用；跨应用重启的 Agent Server 历史目录恢复、远端 rename/archive/delete 尚未完成。
- `@assistant-ui/react-langchain` 是较新的薄 runtime，若未来所需能力只存在于另一官方 runtime，应先新增 ADR 评估迁移，不在现有 runtime 内补写私有协议。

## Verification

必须持续覆盖以下行为：

- 点击“新建任务”走 `ThreadListPrimitive.New`，不生成应用级 thread ID；
- 点击历史项走 `ThreadListItemPrimitive.Trigger`，应用导航只切到 chat surface；
- `RuntimeProvider` 只向 `useStreamRuntime` 传入 `apiUrl` 与 `assistantId`；
- 源码和生产 bundle 不再引用 `langGraphThreadListAdapter`、`unstable_threadListAdapter` 或导航 `threadId`；
- 真实首发由 `@langchain/react` 绑定并复用自己的 `stream.threadId`；
- approval/interrupt 的 thread-scoped 请求使用 `useLangChainStream().threadId`，不使用 assistant-ui 本地 ID；
- Agent 模块在一个服务器进程中只装配参数并调用一次 `create_deep_agent(...)`；
- 不同 `run_id` 的 MCP registry 隔离，缓存最多保留 128 项。

## References

- [assistant-ui Thread](https://www.assistant-ui.com/docs/ui/thread)
- [assistant-ui Thread List](https://www.assistant-ui.com/docs/ui/thread-list)
- [assistant-ui LangChain React Runtime](https://www.assistant-ui.com/docs/runtimes/langchain)
- [LangSmith Agent Server](https://docs.langchain.com/langsmith/agent-server)
- [LangGraph application structure](https://docs.langchain.com/langsmith/application-structure)
- [LangSmith threads](https://docs.langchain.com/langsmith/use-threads)
