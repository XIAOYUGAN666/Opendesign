# Desktop 当前架构

最后核实：2026-09-04

本文只记录 `apps/desktop` 当前代码、配置和可执行验证。跨 deployable unit 的职责见仓库 [架构总览](../../../docs/architecture/overview.md)，长期演进方向见 [目标架构](../../../docs/architecture/target-architecture.md)。

## 运行拓扑

```text
Tauri v2
  └─ loads Next.js App Router static export from out/
      └─ src/app/layout.tsx (Root Layout)
          ├─ ThemeProvider (next-themes)
          ├─ TitleBar (2.5rem)
          └─ AgentServerRuntimeProvider
              └─ SidebarProvider
                  ├─ AppSidebar (fixed below TitleBar, 16rem/3rem icon collapse)
                  └─ SidebarInset
                      └─ (chat)/layout.tsx
                          ├─ (conversation)/layout.tsx → (conversation)/page.tsx
                          │   └─ MyAssistant → assistant-ui Thread
                          └─ @artifact/layout.tsx → @artifact/page.tsx
                              └─ ArtifactHeader + ArtifactEmpty

AgentServerRuntimeProvider ── useStreamRuntime + RemoteThreadListAdapter ──> Agent Server
Tauri IPC ── lifecycle client/hook ──> local development Agent Server process
```

`next.config.mjs` 使用 `output: "export"` 与 `images.unoptimized: true`。Tauri development URL 是 `http://localhost:3000`，production `frontendDist` 是 `../out`；当前不运行 Next Node server，因此不使用依赖服务器 runtime 的 route handler、server action、middleware 或运行时图片优化。

开发态首次页面 bootstrap 先订阅 `opendesign://agent-server-lifecycle`，再查询状态；只有得到 `stopped` 才调用 `start_agent_server`。Tauri 固定启动 `apps/backend/agent-server` 的 `uv run langgraph dev`，优先 loopback port `2024`，被占用时回退到 OS 分配的 loopback ephemeral port，并按 LangGraph 官方 health contract 等待 `/ok` 返回 `{ "ok": true }` 后把校验过的 URL/固定 `agent` assistant ID 交给 `AgentServerRuntimeProvider`。

## App Router 组合

- `src/app/layout.tsx` 是唯一 Root Layout，声明 `html`、`body`、metadata、global CSS、`ThemeProvider` 和全局 Desktop shell。
- `src/app/(chat)/layout.tsx` 直接接收隐式 `children` 与 `@artifact` named slot，用 shadcn `ResizablePanelGroup`、`ResizablePanel` 和 `ResizableHandle` 并列呈现两个区域。
- `TitleBar` 位于全局 `SidebarProvider` 之上；`AppSidebar` 使用 shadcn `Sidebar` 的 `collapsible="icon"`，固定在标题栏下方，展开宽度为 `16rem`、收起宽度为 `3rem`。
- `AgentServerRuntimeProvider` 使用 `use-agent-server-lifecycle.ts` 管理生命周期；ready 后只创建一个带 `RemoteThreadListAdapter` 的 `useStreamRuntime`，同时提供给 `AppSidebar` 与对话页面。
- `(chat)/(conversation)/layout.tsx` 提供对话区域 header 和 viewport；`page.tsx` 在 Agent Server lifecycle ready 后挂载纯线程界面 `MyAssistant`。
- `(chat)/@artifact/layout.tsx` 提供产物区域 header 和 viewport；`page.tsx` 目前只渲染 shadcn `Empty` 占位。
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

`src/lib/agent-server/agent-server-lifecycle.ts` 是 Tauri typed adapter 与 E2E selection 的窄边界，只保留 `start/getStatus/subscribe` command/event contract，并对 response/event 做 runtime validation。`src/hooks/use-agent-server-lifecycle.ts` 将选择、启动、等待 ready、失败和 retry 转为共享 provider 可呈现状态；它不拥有 process supervision，也不复制 Agent Server state。production connection 由 Tauri 校验后交给 `AgentServerRuntimeProvider`，Playwright 才能使用显式 loopback seam。

当前 Tauri 不管理 `apps/backend/mcp-providers`，也不写 MCP config、持有 control token 或公开 stop/restart/log command；Provider lifecycle 仍是目标架构中的后续能力。

## assistant-ui 与产品区域

`src/components/app/agent-server-runtime-provider.tsx` 是唯一创建 LangGraph `useStreamRuntime` 和 `AssistantRuntimeProvider` 的应用边界。它按 `apiUrl + assistantId` memoize `RemoteThreadListAdapter`，将线程列表请求、分页、metadata 标题/归档映射到 LangGraph SDK；Agent Server 仍然拥有远程 thread/checkpoint 权威状态。

`src/components/MyAssistant.tsx` 是纯线程界面，只渲染官方 `components/assistant-ui/elements/thread.aui.tsx`：

```tsx
export function MyAssistant() {
  return <Thread />;
}
```

`src/components/app-sidebar.tsx` 使用官方 `ThreadListPrimitive.New`、`Items`、`LoadMore` 和 `ThreadListItemPrimitive.Trigger/Title`；当前线程高亮直接来自 assistant-ui active state。历史分组的展开状态是 `localStorage` UI 偏好，不是 Agent state。`src/components/app-title-bar.tsx` 负责全局窗口标题栏 UI，`src/lib/desktop/window.ts` 提供跨组件复用的 Tauri 窗口能力，`components/app/` 只保留共享 runtime provider；对话/产物 route 专属组件位于 `components/chat/conversation/` 与 `components/chat/artifact/`。产物目前没有 data、preview、编辑或 persistence contract；布局只保留基础 pointer/keyboard resize。

## 验证边界

Jest 覆盖 Root Layout、nested layouts/pages、global/chat leaves、主题、lifecycle client/hook、AppSidebar、RemoteThreadListAdapter 和纯 `MyAssistant`。Playwright 使用确定性 LangGraph fixture 验证 shell landmarks、named slots、键盘分隔条、stream、官方 Stop、取消后再次发送、单次 run 和主题浏览器行为；真实 public resource 需要用户提供资源后才可通过。

这些验证不证明真实 model credential、真实 Tauri WebView、真实 RFEM、完整 tool/approval UI、产品多会话或 production installer。

## 相关文档

- [Frontend 工程规范](frontend-engineering.md)
- [Design System](design-system.md)
- [Tauri 工程规范](tauri-engineering.md)
- [仓库当前状态](../../../docs/status.md)
- [测试](../../../docs/development/testing.md)
