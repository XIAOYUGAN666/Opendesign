# 当前状态

最后核实：2026-09-04

本页只描述当前代码、配置和实际验证结果。目标架构、设计稿、Spec/Plan、deterministic fixture 与一次性 smoke 不能替代当前证据。

## 状态图例

| 状态           | 含义                              |
| -------------- | --------------------------------- |
| 已实现并接通   | 当前产品路径使用，且有可执行验证  |
| 已实现但未接通 | 代码/测试存在，但不在当前用户路径 |
| 部分实现       | 仅覆盖部分边界，或存在实质限制    |
| 未实现         | 没有可验证的当前实现              |

## 能力矩阵

| 能力                           | 状态           | 当前证据                                                                                               | 限制                                                                         |
| ------------------------------ | -------------- | ------------------------------------------------------------------------------------------------------ | ---------------------------------------------------------------------------- |
| Next.js Desktop Frontend       | 部分实现       | `apps/desktop/src/app/layout.tsx`、`next.config.mjs`、静态构建脚本                                     | 当前公开 URL 只有 `/`；Tauri 只加载 `out/`                                   |
| Root Layout 与全局导航         | 已实现并接通   | `src/app/layout.tsx`、`src/components/app/`、Jest                                                      | 主导航当前只有 Chat 入口                                                     |
| Chat nested/parallel layout    | 已实现并接通   | `(chat)/layout.tsx`、conversation/artifact tests                                                       | 产物仍是 Empty 占位                                                          |
| assistant-ui LangGraph runtime | 已实现并接通   | `src/components/MyAssistant.tsx`、component tests                                                      | connection 只来自 Tauri validated props；首阶段单 Thread surface             |
| Agent Server lifecycle         | 已实现并接通   | `apps/desktop/src-tauri/src/agent_server/`、`src/hooks/use-agent-server-lifecycle.ts`、Jest/Rust tests | 仅支持开发态 `uv run langgraph dev`；production packaged sidecar 未实现      |
| 确定性流式、取消与再次发送     | 已实现但未接通 | `tests/e2e/chat.spec.ts`（本轮 1 条行为用例通过）、deterministic fixture                               | 仅验证确定性 LangGraph fixture；不等同于真实 model/Tauri smoke               |
| Light/Dark/System theme        | 已实现并接通   | `theme-provider.tsx`、`mode-toggle.tsx`、Jest；浏览器持久化由 E2E 覆盖                                 | 无设置页或跨窗口同步                                                         |
| Desktop Typography             | 已实现并接通   | `src/app/layout.tsx`、`globals.css`、Jest/Playwright                                      | Next/Tauri runtime self-host；build time 仍需访问 Google Fonts               |
| 对话/产物 Resizable            | 已实现并接通   | shadcn `Resizable`、route tests                                                                        | 只有基础 pointer/keyboard resize，无业务产物数据                             |
| 真实 public 静态资源           | 部分实现       | `apps/desktop/public/` 目录和资源请求测试                                                              | 等待用户加入至少一个真实资源；当前门禁未满足                                 |
| 多会话与 Thread List           | 未实现         | 当前没有产品 Thread List                                                                               | Agent Server thread capability 不等同于产品多会话                            |
| 前端恢复桥接                   | 未实现         | 当前没有私有 hydrate/reload bridge                                                                     | lifecycle retry 不自动重发消息                                               |
| 自定义 Message/Composer        | 未实现         | 当前直接使用官方 Thread                                                                                | 后续先查对应官方 Element/extension point                                     |
| Tool/approval 产品 UI          | 未实现         | Agent backend 有 middleware/tests                                                                      | Desktop 尚未完成产品呈现与 resume flow                                       |
| Runtime MCP discovery          | 部分实现       | Agent tests、Agent Server configuration                                                                | 当前 Tauri 不管理 Provider process、不写 MCP config；Chat 未验证完整 tool UI |
| RFEM Provider                  | 已实现但未接通 | `apps/backend/mcp-providers/` contract tests                                                           | 本轮 Tauri 不管理 Provider process；无真实 RFEM E2E                          |
| Windows production packaging   | 未实现         | 当前无 installer evidence                                                                              | sidecar、update、migration、recovery 未实现                                  |
| Business API                   | 未实现         | 无 `apps/backend/api-server`                                                                           | 无 business database/auth/service boundary                                   |

## 当前 Frontend 基线

Desktop Frontend 使用 Next.js App Router static export、Jest 和 Playwright。`src/app/layout.tsx` 是唯一 Root Layout；`(chat)/layout.tsx` 用 `children` 和 `@artifact` 组合对话/产物；组件位于 `src/components/app`、`src/components/chat`，官方 registry source 位于 `src/components/ui` 和 `src/components/assistant-ui/elements`。`src/app/layout.tsx` 直接定义 Noto Sans SC Variable 与 Geist Mono Variable，并应用其 CSS variables；Tailwind CSS v4 提供 `font-sans`、`font-heading`、`font-mono`。`out/index.html`、`out/_next/` 与本地字体只有在实际 `next build` 后才构成产品 self-host 证据。

`next-themes` 是主题状态 owner，`MyAssistant` 只组合 `useStreamRuntime → AssistantRuntimeProvider → Thread`。Figma 不作为当前实现或验收事实源。

## 验证限制

本轮实际执行：Desktop `format:check`、`lint`、`typecheck`、全量 Jest（20 suites / 54 tests）和 Next static build 均通过。静态产物包含 107 个 `.woff2`、总计 4,585,332 bytes（约 4.37 MiB）和 1 个 font preload，`out/` 不包含 Google Fonts 运行时 URL。首轮通过当前 `HTTPS_PROXY` 下载时有两个 Noto Sans SC 分片连接超时；确认同一 URL 可直连后，仅在 build 子进程移除该变量，真实字体构建通过。Playwright 4 条用例中 3 条通过，包括 Typography 的 computed stack、本地字体请求、Light/Dark、宽窄 viewport 与中英文混排；真实 `public/` 资源用例因用户尚未放入资源而明确失败。文档检查器及其 20 条回归测试通过。Tauri `cargo fmt --check`、`cargo clippy --all-targets -- -D warnings`、`cargo test --all-targets --no-fail-fast`（14 个库测试 + 6 个集成测试）和 `cargo check` 的同日既有记录均通过；真实 `pnpm run tauri dev` smoke 已启动 Agent Server 并确认 `http://127.0.0.1:2024/ok` 返回 200，退出后无残留监听；LangGraph CLI 输出了当前 `langgraph-api 0.10.0` EOL/升级提示。Agent Server backend 全量 pytest、真实 model credential、完整 Tauri WebView 对话、RFEM instance 和 production installer smoke 未在本轮重复/验证。

详见 [当前架构](architecture/overview.md)、[开发环境](development/setup.md)、[测试](development/testing.md) 和 [Desktop 架构](../apps/desktop/docs/architecture.md)。
