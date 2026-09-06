# 当前状态

最后核实：2026-09-07

本页只描述当前代码、配置和实际验证结果。目标架构、设计稿、Spec/Plan、deterministic fixture 与一次性 smoke 不能替代当前证据。

## 状态图例

| 状态           | 含义                              |
| -------------- | --------------------------------- |
| 已实现并接通   | 当前产品路径使用，且有可执行验证  |
| 已实现但未接通 | 代码/测试存在，但不在当前用户路径 |
| 部分实现       | 仅覆盖部分边界，或存在实质限制    |
| 未实现         | 没有可验证的当前实现              |

## 能力矩阵

| 能力                                    | 状态           | 当前证据                                                                         | 限制                                                                                |
| --------------------------------------- | -------------- | -------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------- |
| Next.js Desktop Frontend                | 部分实现       | `apps/desktop/src/app/layout.tsx`、`next.config.mjs`、静态构建脚本               | 当前公开 URL 只有 `/`；Tauri 只加载 `out/`                                          |
| Root Layout 与全局导航                  | 已实现并接通   | `src/app/layout.tsx`、`app-title-bar.tsx`、`app-sidebar.tsx`、Jest               | 主导航当前只有 Chat 入口                                                            |
| Chat nested/parallel layout             | 已实现并接通   | `(chat)/layout.tsx`、conversation/artifact tests                                 | 产物仍是 Empty 占位                                                                 |
| assistant-ui LangGraph runtime          | 已实现并接通   | `src/components/MyAssistant.tsx`、component tests                                | 单一官方 runtime 同时服务 Thread 与 Thread List                                     |
| Agent Server lifecycle                  | 已实现并接通   | `src-tauri/src/lib.rs`、`src-tauri/src/agent_server/`、lifecycle Jest/Rust tests | Tauri setup 启动并持有开发态 server；production packaged sidecar 未实现             |
| 独立完整浏览器开发模式                  | 已实现并接通   | `dev:browser`、browser lifecycle Jest、CORS config test、browser-mode Playwright | 仅开发态；需手工启动固定 `127.0.0.1:2024` server，且不提供原生窗口能力或 Tauri IPC  |
| 确定性流式、取消与再次发送              | 已实现但未接通 | `tests/e2e/chat.spec.ts`（本轮 1 条行为用例通过）、deterministic fixture         | 仅验证确定性 LangGraph fixture；不等同于真实 model/Tauri smoke                      |
| Light/Dark/System theme                 | 已实现并接通   | `theme-provider.tsx`、`mode-toggle.tsx`、Jest；浏览器持久化由 E2E 覆盖           | 无设置页或跨窗口同步                                                                |
| Desktop Typography                      | 已实现并接通   | `src/app/layout.tsx`、`globals.css`、Jest/Playwright                             | Next/Tauri runtime self-host；build time 仍需访问 Google Fonts                      |
| 对话/产物 Resizable                     | 已实现并接通   | shadcn `Resizable`、`ConversationHeader`、route tests                            | 对话 40%–80%、产物 20%–60%；只有基础 resize/可见性开关，无业务产物数据              |
| 真实 public 静态资源                    | 部分实现       | `tests/e2e/chat.spec.ts` 的资源请求测试                                          | 预留路径当前没有用户提供的资源；当前门禁未满足                                      |
| 多会话与 Thread List                    | 已实现并接通   | `app-sidebar.tsx`、`thread-list-adapter.ts`、Jest/Playwright                     | 已支持新建、分页、切换与基于 `metadata.title` 的持久化标题；归档/重命名 UI 尚未实现 |
| 前端恢复桥接                            | 未实现         | 当前没有私有 hydrate/reload bridge                                               | lifecycle retry 不自动重发消息                                                      |
| 主 Composer（官方 Runtime composition） | 已实现并接通   | `thread.aui.tsx`、`tests/e2e/chat.spec.ts`                                       | 居中响应式宽度为理想最小 20rem、最大 48rem；附件与听写仍等待 Runtime adapter        |
| Conversation Map（assistant-ui）         | 已实现并接通   | `conversation-map*.tsx`、`thread.aui.tsx`、focused Playwright `chat.spec.ts`     | 仅在实际 Thread 容器达到 `@4xl`（56rem）时显示；复用现有 message/viewport state     |
| Composer 模型与 Thinking 选择           | 已实现并接通   | `MyAssistant.tsx`、`thread.aui.tsx`、MyAssistant Jest、浏览器实测                | 前后端暂时各自静态维护同一模型/effort 表；仅以 remote thread ID 本机持久化，不跨设备同步 |
| Todo 计划浮窗                           | 已实现并接通   | `todo-list.tsx`、`ThreadViewportControl`、Todo Jest、`test_todos.py`、`todo-list.spec.ts` | 只读当前根 graph 的 `todos`；确定性流式、交互与恢复验证通过，真实 model/Tauri smoke 未验证 |
| Tool/approval 产品 UI                   | 未实现         | Agent backend 有 middleware/tests                                                | Desktop 尚未完成产品呈现与 resume flow                                              |
| Runtime MCP discovery                   | 部分实现       | Agent tests、Agent Server configuration                                          | 当前 Tauri 不管理 Provider process、不写 MCP config；Chat 未验证完整 tool UI        |
| RFEM Provider                           | 已实现但未接通 | `apps/backend/mcp-providers/` contract tests                                     | 本轮 Tauri 不管理 Provider process；无真实 RFEM E2E                                 |
| Windows production packaging            | 未实现         | 当前无 installer evidence                                                        | sidecar、update、migration、recovery 未实现                                         |
| Business API                            | 未实现         | 无 `apps/backend/api-server`                                                     | 无 business database/auth/service boundary                                          |

## 当前 Frontend 基线

Desktop Frontend 使用 Next.js App Router static export、Jest 和 Playwright。`src/app/layout.tsx` 是唯一 Root Layout；`(chat)/layout.tsx` 用 `children` 和 `@artifact` 组合对话/产物；全局产品组件位于 `src/components/MyAssistant.tsx`、`app-title-bar.tsx`、`app-sidebar.tsx`，route 叶子位于 `src/components/chat`，官方 registry source 位于 `src/components/ui` 和 `src/components/assistant-ui/elements`。`src/app/layout.tsx` 直接定义 Noto Sans SC Variable 与 Geist Mono Variable，并应用其 CSS variables；Tailwind CSS v4 提供 `font-sans`、`font-heading`、`font-mono`。`out/index.html`、`out/_next/` 与本地字体只有在实际 `next build` 后才构成产品 self-host 证据。

`next-themes` 是主题状态 owner。`MyAssistant.tsx` 统一组合一个 `useStreamRuntime → AssistantRuntimeProvider`，并在其中维护 Composer 的静态 model/reasoning 选择；Root Layout 使用其中的 `MyAssistantProvider` 覆盖侧边栏与 route content，对话页将该选择传给官方 Thread。Agent Server 的正常启动在 Tauri `Builder::setup` 发生，React 只观察 lifecycle 并提交显式 retry。`pnpm run dev:browser` 是独立的开发态浏览器路径：它只在已运行的固定 loopback Agent Server 通过 `/ok` 和 SDK assistant query 后创建同一个 runtime，不会调用 Tauri IPC 或接管进程。Figma 不作为当前实现或验收事实源。

## 验证限制

2026-09-06 开发基线验证：Desktop `typecheck`、全量 Jest（22 suites / 87 tests）、`lint`、`format:check` 和 Next static build 通过；production `out/` 不包含 `http://127.0.0.1:2024`。独立 browser-mode Playwright 通过，验证真实 browser lifecycle client 与 deterministic LangGraph fixture 的历史加载、Composer 和流式回复。标准 `pnpm run test:e2e` 的 5 条 Chat/Typography 用例通过；仅 `apps/desktop/public/` 没有用户提供的真实资源这一既有门禁失败。主 Agent Server CORS 真实预检允许 `http://localhost:3000`，并拒绝 `https://example.com` 与 `Origin: null`；Agent Server focused pytest 为 224 通过，完整 pytest 为 240 通过、4 跳过。真实双终端 `dev:browser` smoke 已加载实际历史并显示可用 Composer，真实 `pnpm run tauri dev` smoke 启动 `desktop.exe` 与 Tauri 管理的 Agent Server，`/ok` 返回 200；两次 smoke 停止后无残留监听。真实 model 消息、完整 Tauri WebView 对话、RFEM instance 和 production installer 未在本轮验证。文档检查与最终 `git diff --check` 在本轮收尾时执行。

2026-09-07 Todo 接入验证：Desktop `typecheck`、全量 Jest（26 suites / 102 tests）、`format:check` 和 Next static build 通过；Agent Server focused pytest 为 225 通过，完整 pytest 为 241 通过、4 跳过，包含 Todo 工具与进程重启后的 checkpoint 恢复。4 条 Todo Playwright 通过，覆盖状态流、悬停/点击/键盘、会话切换、刷新、取消/失败、定位、窄窗口和长列表滚动。

为保留用户正在运行的 3000 服务，Playwright 在忽略目录中的源码副本与 3100/8123 独立服务运行；测试副本仅调整开发 asset origin、Turbopack root 和 Tailwind 扫描 base。全量 13 条用例为 10 通过、3 失败：模型选择用例的精确文本断言、缺少真实 public 资源，以及 Typography 固定要求 3000 origin；使用任务开始时的 Thread 源码复测，模型选择断言同样失败。默认 `lint` 的依赖图预计算长时间未结束，使用官方性能选项 `--rule 'import/no-cycle: [error, {ignoreExternal: true, disableScc: true}]'` 后，全量检查报告已有 `MyAssistant.tsx` 的 `react-hooks/set-state-in-effect` 错误；本次涉及文件的 focused ESLint 为 0 error、2 条官方 Thread 原有图片 alt warning。上述既有代码、门禁和仓库 lint 配置保留，真实 model 与 Tauri WebView Todo smoke 未验证。

详见 [当前架构](architecture/overview.md)、[开发环境](development/setup.md)、[测试](development/testing.md) 和 [Desktop 架构](../apps/desktop/docs/architecture.md)。
