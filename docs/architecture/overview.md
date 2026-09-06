# 当前架构

最后核实：2026-09-05

OpenDesign 是由 Desktop Host、Agent Server 与 MCP Providers 协作的本地多进程系统。本页只记录当前职责与通信边界；产品边界见 [产品](../product.md)，长期演进见 [目标架构](target-architecture.md)。

## 运行单元与所有权

| 单元                     | 拥有                                                                                                              | 不拥有                                                                                                                |
| ------------------------ | ----------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------- |
| Next.js Desktop Frontend | 用户意图、App Router/UI composition、assistant-ui presentation、主题与安全 submission                             | model/tool 执行、LangGraph state、Provider process、工程软件 state                                                    |
| Tauri Core               | Windows/webview permission、开发态 Agent Server process lifecycle、loopback readiness、bounded 脱敏 log、退出清理 | Provider/api-server lifecycle、Provider 管理接口、MCP config、Agent orchestration、checkpoint、tool schema、工程 workflow |
| Agent Server             | LangGraph graph、model run、Runtime Context、thread/checkpoint、middleware、tool selection、interrupt/resume      | Provider package/process lifecycle、Desktop UI                                                                        |
| MCP Provider             | 单个工程软件 API 的 typed tool contract、validation、session、risk annotation 与外部软件 error                    | Agent orchestration、业务数据、Desktop state、应用 lifecycle                                                          |

跨单元只使用 runtime-validated Tauri IPC、LangGraph SDK/HTTP 与标准 MCP。禁止跨项目 import、私有文件通信、重复 schema 或复制权威 state。

## Desktop 当前路径

```text
Tauri v2
  └─ Next.js App Router static export (out/)
      └─ src/app/layout.tsx
          ├─ ThemeProvider + TitleBar
          └─ MyAssistantProvider → SidebarProvider
              ├─ AppSidebar → assistant-ui Thread List primitives
              └─ src/app/(chat)/layout.tsx
                  ├─ children → (conversation)/layout.tsx → page.tsx (/)
                  │   └─ MyAssistant → assistant-ui Thread
                  └─ @artifact → layout.tsx → page.tsx
                      └─ ArtifactHeader + ArtifactEmpty

MyAssistantProvider ── official useStreamRuntime + LangGraph SDK/HTTP ──> Agent Server
Tauri Builder::setup ──> local development Agent Server process
React ── lifecycle status subscription/query + explicit retry IPC ──> Tauri
Agent Server ── standard MCP ──> Provider
```

`(chat)` 是 Route Group，`@artifact` 是 Parallel Route slot；它们只组织 composition，不改变公开 `/` URL。`src/app` 只保存 layouts、pages、global CSS 和就近 tests，其他应用代码位于 `src/components`、`src/hooks` 和 `src/lib`。

开发态 bootstrap 顺序是：Tauri `Builder::setup` 在 application process 启动时异步启动 `apps/backend/agent-server` 的固定 `uv run langgraph dev` → 优先 `127.0.0.1:2024`、冲突时回退 ephemeral port → 按 LangGraph 官方 health contract 探测 `/ok` 的 `{ "ok": true }` → managed lifecycle state 持有 process 与校验过的 connection（固定 assistant ID `agent`）。Frontend mount/refresh 只订阅 lifecycle event 并查询 snapshot；只有用户明确重试时才调用 `retry_agent_server`。当前 Tauri 不启动或停止 `apps/backend/mcp-providers`。

## Frontend 与 lifecycle boundary

`src/lib/agent-server/agent-server-lifecycle.ts` 负责 `retry/getStatus/subscribe` Tauri command/event 的 typed validation 和 E2E client selection；`src/hooks/use-agent-server-lifecycle.ts` 负责页面可见的 selecting、booting、readiness、ready、failed 和显式 retry 状态。它们不在 React mount/refresh 时启动进程、不执行 model/tool、不监督进程，也不保存远端 thread/checkpoint 副本。

`src/components/MyAssistant.tsx` 在 lifecycle ready 后使用已校验的 `apiUrl` 与 `assistantId` 创建唯一的官方 assistant-ui LangGraph runtime。它导出的 `MyAssistantProvider` 包裹全局侧边栏与 route content，`MyAssistant` 只渲染官方 Thread；`src/lib/agent-server/thread-list-adapter.ts` 实现官方 remote thread adapter seam，将 `metadata.title` 和 `metadata.archived` 映射到 assistant-ui title/status，而不是另一套 runtime。`app-title-bar.tsx` 与 `app-sidebar.tsx` 拥有全局标题栏和主导航；`components/chat/` 拥有对话与产物区域叶子；`components/ui/` 和 `components/assistant-ui/elements/` 是官方生成源。

## 状态与错误边界

- assistant-ui/React：message、composer、attachment 和 run presentation。
- Agent Server/LangGraph：thread、run、checkpoint、Runtime Context、model call、tool registry、interrupt/resume。
- Tauri：开发态 Agent Server child process、readiness、port、bounded 脱敏 log、内部 graceful/force cleanup 与退出清理。
- Provider：工程软件 session、tool contract、adapter state 与真实软件 error。

错误由实际 owner 表达并转换为安全边界 DTO。不得泄露 secret、raw command、environment value、control token 或不必要 local path；timeout、disconnect 或 unknown result 后向 owner 重新查询。

## 当前 MCP 链

Agent Server 通过 `langchain-mcp-adapters` 在 runtime 发现工具；Provider 以 FastMCP/Pydantic 声明 schema、description、annotation 和软件 error。当前 Tauri 不写 MCP config，也不管理 Provider process；当前只有 Dlubal RFEM Provider，自动测试验证 contract/guardrail，不构成真实 RFEM E2E。

## 已知缺口

- Settings、Plugins、Projects 和 project workspace 尚未实现。
- Thread List 已接入 LangGraph thread API，并使用 `metadata.title` 持久化标题；归档/重命名 UI、前端恢复桥接、tool/approval UI 和真实 Artifact data/preview 尚未实现。
- production packaging、installer、update/recovery、真实 model/Tauri/RFEM smoke 尚未验证。
- Business API 仍是目标单元，没有当前 implementation。

详见 [当前状态](../status.md)、[Desktop 架构](../../apps/desktop/docs/architecture.md) 和 [目标架构](target-architecture.md)。
