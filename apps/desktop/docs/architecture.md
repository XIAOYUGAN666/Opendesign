# Desktop 架构

最后核实：2026-08-30

本文记录 `apps/desktop` 当前已实现的 React/Vite renderer 与 Tauri v2 host。未来完整页面模型仍见 [Frontend 目标架构](frontend-target-architecture.md)，通用规则见 [Frontend 工程规范](frontend-engineering.md)；目标文档不证明当前能力。

## 当前运行拓扑

```text
Tauri v2 host
  └─ owns local Agent Server lifecycle and readiness
       ↓ typed IPC (validated DTOs + lifecycle event)
React/Vite Desktop
  └─ AppShell → PrimarySidebar + RouteViewport
       └─ WorkbenchRoute → ConversationSurface + optional ArtifactPane
            ↓ official assistant-ui LangChain React runtime
Agent Server (LangGraph SDK/HTTP)
```

React 只通过集中 adapter 调用 `start_agent_server`、`get_agent_server_status`、`stop_agent_server`，并订阅 `opendesign://agent-server-lifecycle`。`agent-server-control-plane.ts` 是生产源码中唯一导入 Tauri core/event API 的模块；所有返回值和事件先经 exact-key/runtime validation。Tauri 不是 Agent Server 的业务代理。

## 所有权与状态

| 单元         | 当前拥有                                                                                            | 不拥有                                                                      |
| ------------ | --------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------- |
| React/Vite   | 用户输入、页面组合、assistant-ui thread/message/run 呈现、Retry/Stop 等提交                         | model/tool 执行、LangGraph checkpoint/thread/run 权威状态、Provider process |
| Tauri Core   | 已批准的本地 Agent Server process、readiness、退出清理、安全 public lifecycle error                 | Agent orchestration、LangGraph state、MCP tool schema、业务规则             |
| Agent Server | graph、model run、Runtime Context、thread、checkpoint、middleware、tool selection、interrupt/resume | Provider package 或 Provider process lifecycle                              |
| MCP Provider | 真实工程软件 API 的 typed tool contract、validation、session 和外部软件 error                       | Agent orchestration、Desktop UI、应用级 process lifecycle                   |

thread/message/run/checkpoint 的持久化归 Agent Server 的 LangGraph runtime；Frontend 不建立第二个 message store。当前产品层只把 active remote thread ID 写入 `localStorage`，它不是消息持久化，且不存在时安全降级。Tauri managed state 只保存 lifecycle/control-plane state。

## Frontend 组装

`src/app/app.tsx` 以 Tauri control plane 作为 production default，可在测试注入 contract。Provider 顺序为 `ThemeProvider → DesktopBootstrapProvider → AppConversationRuntimeProvider → AppRouter`。Bootstrap 严格执行 `subscribe → getStatus → stopped 时 start`；ready 之外的状态仍渲染 AppShell。Retry 是异步、可并发合并的 operation，只在 validated Ready 后完成；失败和 unmount 不会自动重新发送消息。

`AppRouter` 当前只有 `/workbench` 完整 Route；根路径重定向到它。`AppShell` 提供长期存在的 `TitleBar`、`PrimarySidebar` 和 `RouteViewport`。PrimarySidebar 当前只组装 New Conversation 与 Thread History；尚未实现的 Plugins、Settings、Projects 不以占位按钮出现在产品中。

Workbench 内部由 `WorkbenchPage` 负责 page-level split view：中间 `ConversationSurface` 使用官方 `@assistant-ui/react` primitives 与 `@assistant-ui/react-langchain` 的 `useStreamRuntime`，右侧 `ArtifactPane` 只提供空框架、开合、resize/compact overlay。任务状态、工具调用、审批和结果摘要属于对话时间线，不能因为视觉上有右侧面板而移入 ArtifactPane。

## assistant-ui 与 OpenDesign 设计系统

assistant-ui 负责交互语义、runtime 和 primitive 行为；OpenDesign token/CSS 与 feature 组合负责视觉。registry source 必须通过精确的 shadcn CLI 安装命令获得，不手动搬移或重建。当前 `shadcn 4.19.0` 的实际 `add` 结果位于 `src/components/`（包含 `thread.aui.tsx`、`streaming-text.tsx` 等）以及 `src/hooks/`、`src/lib/range.ts`；它与 registry `view` 展示的路径差异已按实际 CLI 输出记录。应用 feature 仍放在 `src/features/conversation/`，不把官方 registry source 复制进 feature。

## Tauri control plane

`src-tauri/src/lib.rs` 是唯一 composition root/command registration 点。当前 Agent Server lifecycle 的三条 typed command 和 lifecycle event 使用 `AgentServerLifecycleState`，由 `agent_server_lifecycle.rs` 负责启动、readiness、优雅/强制进程树清理、并发操作合并和应用退出清理。launch configuration 来自本地配置文件；React 不读取模型或后端 Vite env，也不拥有 process path、credential 或 control token。

RFEM Provider 的其他 Tauri command 已实现为 control-plane building blocks，但尚未由当前 Workbench UI 接通。Provider MCP config 只接受校验后的 loopback HTTP/SSE entry；Agent Server 在每次运行发现工具，不复制 Provider schema。

## 当前明确缺口

- Settings、Plugins、Projects 和 project folder workspace 尚未实现。
- Tool-call、approval、task-status/result-summary 的产品 UI 尚未实现；当前 MVP 先完成普通文本回答。
- ArtifactPane 没有 artifact data、preview adapter、文件/代码编辑或持久化 contract。
- 真实 model/Tauri 手工 smoke 未验证（2026-08-30，model `N/A`）；已验证的是 deterministic fixture E2E。
- `tauri.conf.json` 的 production bundle 仍关闭，尚无 installer、sidecar packaging、update/migration/recovery 流程。
- Tauri 全套测试在当前机器仍受 `mcp_command_tests` 的 `0xc0000139 STATUS_ENTRYPOINT_NOT_FOUND` 影响；不能据此宣称完整 Rust suite 通过。

## 相关证据

- [当前状态](../../../docs/status.md)
- [Frontend 工程规范](frontend-engineering.md)
- [Frontend 目标架构](frontend-target-architecture.md)
- [Desktop Design System](design-system.md)
- [Desktop E2E](../tests/e2e/workbench-mvp.spec.ts)
