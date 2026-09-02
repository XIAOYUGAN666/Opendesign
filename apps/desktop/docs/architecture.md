# Desktop 当前架构

最后核实：2026-09-01

本文只记录 `apps/desktop` 当前代码和可执行验证。未来形态见 [Frontend 目标架构](frontend-target-architecture.md)。

## 运行拓扑

```text
Tauri v2 host
  └─ loads Next.js App Router static export from out/
      └─ RootLayout
          └─ DesktopClientRoot
              └─ AppProviders + AppShell
                  └─ / → WorkbenchPage
                      ├─ Chat → MyAssistant
                      │   └─ useStreamRuntime
                      │       └─ AssistantRuntimeProvider
                      │           └─ CLI Thread
                      └─ ArtifactPane

useStreamRuntime ──LangGraph SDK/HTTP──> Agent Server
```

`next.config.mjs` 使用 `output: "export"` 与 `images.unoptimized: true`。Tauri development URL 是 `http://localhost:3000`，production `frontendDist` 是 `../out`。当前 Desktop 不运行 Next Node server，因此没有 Route Handler、Server Action、Middleware 或 server-only data layer。

## 所有权

| 单元                | 当前拥有                                                                                           | 明确不拥有                                              |
| ------------------- | -------------------------------------------------------------------------------------------------- | ------------------------------------------------------- |
| Next/React Frontend | 用户输入、页面组合、assistant-ui presentation、retry/cancel/resume submission                      | model/tool 执行、LangGraph 权威 state、Provider process |
| Tauri Core          | window permission、Agent Server process/readiness/退出清理、安全 lifecycle error                   | Agent orchestration、checkpoint、tool schema、业务规则  |
| Agent Server        | graph、model run、Runtime Context、thread/checkpoint、middleware、tool selection、interrupt/resume | Provider package/process lifecycle                      |
| MCP Provider        | 工程软件 API adapter、typed tool contract、validation、session、外部软件 error                     | Agent orchestration、Desktop UI、应用级 lifecycle       |

跨单元只使用 runtime-validated Tauri IPC、LangGraph SDK/HTTP 与标准 MCP。Frontend 不保存远端 message/checkpoint 的第二权威副本。

## App Router 与客户端边界

- `src/app/layout.tsx` 导入 `globals.css`、声明静态 metadata，并用 `DesktopClientRoot` 包裹 children。
- `DesktopClientRoot` 在 hydration 后选择 control plane，避免静态预渲染访问 `window` 或 Tauri API。
- production 默认动态创建 Tauri control plane。只有 `NEXT_PUBLIC_OPENDESIGN_E2E=1` 且 URL 通过 loopback runtime validation 时，才加载 Playwright seam。
- `AppProviders` 只组合 Theme 与 `DesktopBootstrapProvider`；没有全局 assistant runtime provider。
- `src/app/page.tsx` 是当前唯一公开 route `/`。`_bootstrap`、`_providers`、`_shell` 和 `_workbench` 是 Next private folders。

Bootstrap 使用窄的 `start/getStatus/stop/subscribe` contract。booting、starting 和 waiting 只显示最小状态；ready 才把 Tauri 校验后的 `agentServerUrl` 与 `assistantId` 传给 Chat；failed 只显示安全错误和可选 retry。

## Chat

`src/features/chat/MyAssistant.tsx` 是唯一 runtime wrapper，其核心组合为：

```tsx
const runtime = useStreamRuntime({ apiUrl, assistantId });

return (
  <AssistantRuntimeProvider runtime={runtime}>
    <Thread />
  </AssistantRuntimeProvider>
);
```

它不传 `messagesKey`、adapter、cloud、thread-list adapter 或 `unstable_*`。当前没有多会话、Thread List、恢复/reload 私有桥接、自定义 Message/Composer 或产品工具 UI。

## Shell 与 Workbench

`AppShell` 直接渲染 App Router children，不包含 `<Outlet>`、前进/后退或手写 route state。PrimarySidebar 当前只显示 Chat navigation。

`WorkbenchPage` 组合 Chat 与 `ArtifactPane`。桌面使用 `react-resizable-panels` 的双 Panel，支持 280–560px resize、关闭/重开和内存宽度记忆；1199px 以下使用 overlay。ArtifactViewport 仍是空 surface，没有 artifact data、preview adapter、编辑或 persistence contract。

## Tauri control plane

Frontend 只在 `agent-server-control-plane.ts` 导入 Tauri core/event API，并对 command response 与 lifecycle event 做 exact-key validation。`src-tauri/src/lib.rs` 是唯一 command registration 点；Agent lifecycle service 负责 readiness、并发操作合并和退出时 process-tree cleanup。

## 当前验证边界

Jest 覆盖 Root Layout/Page、hydration control-plane selection、Bootstrap、Tauri adapter、Theme、AppShell、Workbench、ArtifactPane 与 `MyAssistant` 参数转发。Playwright 启动 Next dev 和真实 deterministic LangGraph server，验证流式中间态、官方取消按钮、取消后再次发送、每次发送单一 run，以及 ArtifactPane 操作。

deterministic E2E 不证明真实 model credential、真实 Tauri window 或真实 RFEM。production bundle/installer 仍未实现。

## 相关文档

- [Design System](design-system.md)
- [Frontend 工程规范](frontend-engineering.md)
- [Frontend 目标架构](frontend-target-architecture.md)
- [仓库当前状态](../../../docs/status.md)
- [测试](../../../docs/development/testing.md)
