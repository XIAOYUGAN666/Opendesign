# Desktop 当前架构

最后核实：2026-09-07

本文只记录 `apps/desktop` 当前代码、配置和可执行验证。跨 deployable unit 的职责见仓库 [架构总览](../../../docs/architecture/overview.md)，长期演进方向见 [目标架构](../../../docs/architecture/target-architecture.md)。

## 运行拓扑

```text
Tauri v2
  └─ loads Next.js App Router static export from out/
      └─ src/app/layout.tsx (Root Layout)
          ├─ ThemeProvider (next-themes)
          ├─ TitleBar (2.5rem)
          └─ MyAssistantProvider
              └─ SidebarProvider
                  ├─ AppSidebar (fixed below TitleBar, 16rem/3rem icon collapse)
                  └─ SidebarInset
                      └─ (chat)/layout.tsx
                          ├─ (conversation)/layout.tsx → (conversation)/page.tsx
                          │   └─ MyAssistant → assistant-ui Thread
                          └─ @artifact/layout.tsx → @artifact/page.tsx
                              └─ ArtifactHeader + ArtifactEmpty

MyAssistantProvider ── useStreamRuntime + RemoteThreadListAdapter ──> Agent Server
Tauri Builder::setup ── lifecycle state ──> local development Agent Server process
React lifecycle client/hook ── status subscription/query + explicit retry IPC ──> Tauri
Browser dev at localhost:3000 ── /ok + LangGraph SDK assistant search ──> Agent Server at 127.0.0.1:2024
```

`next.config.mjs` 使用 `output: "export"` 与 `images.unoptimized: true`。Tauri development URL 是 `http://localhost:3000`，production `frontendDist` 是 `../out`；当前不运行 Next Node server，因此不使用依赖服务器 runtime 的 route handler、server action、middleware 或运行时图片优化。

Tauri application setup 在每个 Desktop process lifetime 中异步启动一次 `apps/backend/agent-server` 的固定 `uv run langgraph dev`。它优先使用 loopback port `2024`，被占用时回退到 OS 分配的 loopback ephemeral port，并按 LangGraph 官方 health contract 等待 `/ok` 返回 `{ "ok": true }`；同一个 managed lifecycle state 持有 process、实际 URL 与固定 `agent` assistant ID，直到 Tauri 退出时统一清理。React mount/refresh 只先订阅 `agent-server-lifecycle` 再查询状态，不触发正常启动；只有用户明确点击重试时才调用 `retry_agent_server`。

## App Router 组合

- `src/app/layout.tsx` 是唯一 Root Layout，声明 `html`、`body`、metadata、global CSS、`ThemeProvider` 和全局 Desktop shell。
- `src/app/(chat)/layout.tsx` 直接接收隐式 `children` 与 `@artifact` named slot，用 shadcn `ResizablePanelGroup`、`ResizablePanel` 和 `ResizableHandle` 并列呈现两个区域；对话区域默认占 70%，约束在 40%–80%，产物区域默认占 30%，约束在 20%–60%。产物可见性是该 route 的 UI state，由对话 header 的 `PanelRight` 控件切换。
- `TitleBar` 位于全局 `SidebarProvider` 之上；`AppSidebar` 使用 shadcn `Sidebar` 的 `collapsible="icon"`，固定在标题栏下方，展开宽度为 `16rem`、收起宽度为 `3rem`。
- `MyAssistant.tsx` 导出的 `MyAssistantProvider` 使用 `use-agent-server-lifecycle.ts` 观察 lifecycle；ready 后只创建一个带 `RemoteThreadListAdapter` 的官方 `useStreamRuntime`，同时提供给 `AppSidebar` 与对话页面。
- `(chat)/(conversation)/layout.tsx` 提供对话区域 header 和 viewport；`ConversationHeader` 在 lifecycle ready 后从 assistant-ui 当前 `mainThreadId` 对应的 `threads.threadItems[].title` 读取真实历史标题，并控制产物 slot；`page.tsx` 在 Agent Server lifecycle ready 后挂载纯线程界面 `MyAssistant`。
- `(chat)/@artifact/layout.tsx` 提供产物区域 header 和 viewport，并在 viewport 内使用 `18rem` 理想最小宽度、`64rem` 最大宽度的响应式居中内容容器；`page.tsx` 目前只渲染 shadcn `Empty` 占位。
- `(chat)` 是 Route Group，不改变 `/` URL；`@artifact` 是 Parallel Route slot，不形成 URL segment。

## 所有权

| 单元                | 当前拥有                                                                                            | 明确不拥有                                                                            |
| ------------------- | --------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------- |
| Next/React Frontend | 用户输入、页面组合、assistant-ui presentation、线程列表 adapter/展示、主题和安全的 retry submission | model/tool 执行、LangGraph 权威 state、Provider process                               |
| Tauri Core          | window permission、开发态 Agent Server process/readiness/log、typed lifecycle IPC、退出清理         | Provider/api-server lifecycle、Agent orchestration、checkpoint、tool schema、业务规则 |
| Agent Server        | graph、model run、Runtime Context、thread/checkpoint、middleware、tool selection、interrupt/resume  | Provider package/process lifecycle、Desktop UI                                        |
| MCP Provider        | 工程软件 API adapter、typed tool contract、validation、session、risk annotation、外部软件 error     | Agent orchestration、Desktop state、应用 lifecycle                                    |

跨单元只使用 runtime-validated Tauri IPC、LangGraph SDK/HTTP 和标准 MCP；Frontend 不保存远端消息/checkpoint 的第二权威副本。

## Lifecycle boundary

`src/lib/agent-server/agent-server-lifecycle.ts` 是 lifecycle client selection 的窄边界，只保留 `retry/getStatus/subscribe` contract，并对 Tauri response/event 做 runtime validation。选择顺序固定为：Tauri runtime 永远使用 typed IPC；非 Tauri 的有效 Playwright E2E 配置使用既有 deterministic seam；非 Tauri、`NODE_ENV=development` 且 `NEXT_PUBLIC_BROWSER_DEV=1` 与严格 loopback URL 有效时使用 browser client；其余普通浏览器返回不可重试的“浏览器完整模式未启用”错误，绝不调用 Tauri IPC。

`browser-agent-server-lifecycle.ts` 只连接一个已运行的 Agent Server：在固定三秒预算内请求 `${url}/ok`，再经 `@langchain/langgraph-sdk` 搜索 graph/name 为 `agent` 的 assistant。它不启动、停止、监管、轮询进程，`subscribe` 是空取消函数，`retry` 只重做探测。浏览器 client-only 错误为 `browserDevelopmentUnavailable`、`browserAgentServerUnavailable` 和 `browserAgentServerUnexpectedResponder`；它们不在 Rust IPC DTO 中，Tauri response 仍只能解析现有 public categories。主 Agent Server `langgraph.json` 的 CORS 只允许 `http://localhost:3000`、禁用 credentials；CORS 不是身份认证。

`src/hooks/use-agent-server-lifecycle.ts` 将 client selection、当前 lifecycle snapshot、失败和显式 retry 转为共享 provider 可呈现状态；mount/refresh 不发启动命令，它也不拥有 process supervision 或复制 Agent Server state。production connection 由 Tauri 校验后交给 `MyAssistantProvider`，Playwright 与 browser development mode 才能使用显式 loopback connection。

当前 Tauri 不管理 `apps/backend/mcp-providers`，也不写 MCP config、持有 control token 或公开 stop/restart/log command；Provider lifecycle 仍是目标架构中的后续能力。

## assistant-ui 与产品区域

`src/components/MyAssistant.tsx` 是唯一创建 LangGraph `useStreamRuntime` 和官方 `AssistantRuntimeProvider` 的应用边界。文件中的 `MyAssistantProvider` 按 `apiUrl + assistantId` memoize `RemoteThreadListAdapter`，将同一个 runtime 提供给全局侧边栏和对话区域；`MyAssistant` 只渲染官方 `components/assistant-ui/elements/thread.aui.tsx`。`src/lib/agent-server/thread-list-adapter.ts` 只是 assistant-ui 官方 `RemoteThreadListAdapter` extension point 的 LangGraph SDK 映射，不是第二个 runtime；Agent Server 仍然拥有远程 thread/checkpoint 权威状态。

adapter 只将 LangGraph `metadata.title` 映射为 assistant-ui thread title，并将 `metadata.archived` 映射为 `regular`/`archived`，不改写 LangGraph `Thread.status`。`新对话…` 仅是无标题 UI fallback，不会保存到远端。新 thread 使用 assistant-ui 的自动命名操作；已加载、有消息、未运行且无标题的旧 thread 在打开时通过同一官方操作补名。已有 `metadata.title` 不覆盖，也不读取已废弃的品牌字段。

对话叶子保持：

```tsx
export function MyAssistant() {
  return <Thread />;
}
```

`src/components/app-sidebar.tsx` 使用官方 `ThreadListPrimitive.New`、`Items`、`LoadMore` 和 `ThreadListItemPrimitive.Trigger/Title`；当前线程高亮直接来自 assistant-ui active state。历史分组的展开状态与每个 remote thread 的 Composer model/reasoning 选择都是 localStorage UI 偏好，不是 Agent state；后者只保存 remote ID、model ID 与 effort，当前选择作为下一次消息的 `runConfig.custom` 发送。`src/components/app-title-bar.tsx` 负责全局窗口标题栏 UI，`src/lib/desktop/window.ts` 提供跨组件复用的 Tauri 窗口能力；对话/产物 route 专属组件位于 `components/chat/conversation/` 与 `components/chat/artifact/`。`SidebarHeader`、`ConversationHeader` 和 `ArtifactHeader` 统一为 `h-12`；Thread 内容列最大 `50rem`，主 Composer 使用 `20rem` 理想最小宽度和 `48rem` 最大宽度，并在可用宽度不足时随对话区域安全收缩。产物目前没有 data、preview、编辑或 persistence contract，布局只保留基础 pointer/keyboard resize，开关也只是 route-local UI state。

## 验证边界

Jest 覆盖 Root Layout、nested layouts/pages、global/chat leaves、主题、lifecycle client/hook、AppSidebar、RemoteThreadListAdapter 和 `MyAssistantProvider` 的单一 runtime composition；browser lifecycle tests 覆盖严格 loopback URL、`/ok`、assistant query、三秒超时、错误 responder、retry、Tauri 优先级与错误类别。Rust tests 覆盖 retry 从 failed 重新进入 ready、并发操作共享 in-flight process 和退出清理。标准 Playwright 使用确定性 LangGraph fixture 验证 shell landmarks、named slots、键盘分隔条、stream、官方 Stop、取消后再次发送、Thread List、新建/切换线程和主题浏览器行为；独立 browser-mode Playwright 还验证真实 browser client、历史加载、Composer 和流式回复。预留的 `public/` 路径必须由用户提供真实资源后，其资源请求用例才可通过。

这些验证不证明真实 model credential、真实 Tauri WebView、真实 RFEM、完整 tool/approval UI、产品多会话或 production installer。

## 任务计划浮窗

`components/assistant-ui/elements/todo-list.tsx` 在同一个文件保留官方 `TodoList` 与本地 `TodoListPopover` 组合。后者通过现有 `useStreamRuntime` 下的 `useLangChainState("todos")` 订阅当前线程的 graph state，校验官方 `content/status` 输出并将 `pending/in_progress/completed` 转为列表的 `pending/active/done`。文本与重复项序号只用于稳定 React row key，不形成后端任务 ID；前端不保存 Todo 副本，不注册第二个写计划工具。

`thread.aui.tsx` 的 `ThreadViewportControl` 将 Todo 摘要放在原居中箭头/等待指示器左侧。复用现有 Base UI Popover 的点击、悬停、键盘与 portal 定位；线程切换关闭浮窗，history hydration 期间隐藏旧值，空计划不显示入口。全部完成的计划仍可查看；取消、失败与 interrupt 不改写完成状态，错误只显示安全状态文本。完整 tool/approval UI 仍是独立缺口。

## 相关文档

- [Frontend 工程规范](frontend-engineering.md)
- [Design System](design-system.md)
- [Tauri 工程规范](tauri-engineering.md)
- [仓库当前状态](../../../docs/status.md)
- [测试](../../../docs/development/testing.md)
