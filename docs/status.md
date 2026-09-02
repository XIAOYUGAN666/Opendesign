# 当前状态

最后核实：2026-09-01

本页只描述当前代码、配置和最近验证过的行为。目标架构、Figma、Spec/Plan、deterministic fixture 与一次性 smoke 不能替代当前证据。

## 状态图例

| 状态           | 含义                              |
| -------------- | --------------------------------- |
| 已实现并接通   | 当前产品路径使用，且有可执行验证  |
| 已实现但未接通 | 代码/测试存在，但不在当前用户路径 |
| 部分实现       | 仅覆盖部分边界，或存在实质限制    |
| 未实现         | 没有可验证的当前实现              |

## 能力矩阵

| 能力                           | 状态           | 当前证据                                                          | 限制                                                             |
| ------------------------------ | -------------- | ----------------------------------------------------------------- | ---------------------------------------------------------------- |
| Next.js Desktop Frontend       | 已实现并接通   | `src/app/layout.tsx`、`page.tsx`、`next.config.mjs`、`next build` | 当前只有 `/`；Tauri 只加载 static export                         |
| AppShell 与 PrimarySidebar     | 已实现并接通   | `_shell/`、Jest、Playwright                                       | Sidebar 当前只显示 Chat；无 Settings/Plugins/Projects            |
| Chat 文本流式交互              | 已实现并接通   | `features/chat/MyAssistant.tsx`、CLI Thread、Playwright           | 仅首阶段单 Thread surface                                        |
| assistant-ui LangChain runtime | 已实现并接通   | `useStreamRuntime({ apiUrl, assistantId })` contract test         | connection 只来自 Tauri validated props；无 Cloud adapter        |
| Agent Server 自动 lifecycle    | 已实现并接通   | Tauri typed commands、Bootstrap tests                             | production installer/packaged sidecar 未实现                     |
| 官方 Thread 取消与再次发送     | 已实现并接通   | deterministic LangGraph browser E2E                               | 不等同于真实 model smoke                                         |
| ArtifactPane split/overlay     | 已实现并接通   | Workbench/Artifact Jest、Playwright resize/close/reopen           | 只有 empty surface，无 preview/data/persistence                  |
| Theme                          | 部分实现       | ThemeProvider/store tests                                         | preference 只在运行内，无 Settings/persistence/multi-window sync |
| 多会话与 Thread List           | 未实现         | 当前无 Thread List 或 thread-history UI                           | Agent Server 的 thread capability不等同于产品多会话              |
| Frontend 恢复/reload bridge    | 未实现         | 旧 bridge 已删除                                                  | retry 只恢复 lifecycle，不自动重发或私有 hydrate                 |
| 自定义 Message/Composer        | 未实现         | 产品直接使用 CLI Thread                                           | 后续必须先查对应官方 Element/extension point                     |
| Tool/approval 产品 UI          | 未实现         | Agent backend 有部分 middleware/tests                             | 当前 Desktop 未完成产品呈现与 resume flow                        |
| Runtime MCP discovery          | 部分实现       | Agent MCP tests、Tauri config validation                          | 当前 Chat 未验证完整 tool UI                                     |
| RFEM Provider                  | 已实现但未接通 | Provider contract tests、Tauri registry                           | 无真实 RFEM E2E                                                  |
| Windows production packaging   | 未实现         | `tauri.conf.json` bundling inactive                               | 无 installer、sidecar、update/migration/recovery                 |
| Business API                   | 未实现         | 无 `apps/backend/api-server`                                      | 无 business database/auth/service boundary                       |

## Frontend 当前基线

Desktop 已从 Vite/React Router/Vitest 迁移到 Next.js App Router static export、Jest 和 Storybook `@storybook/nextjs` Webpack。`out/index.html` 与 `out/_next/` 由 `next build` 生成，Tauri `frontendDist` 指向 `../out`。

Agent UI 基线是 assistant-ui Elements + shadcn Base Nova/Base UI。当前只安装 Thread 及其 registry 传递依赖；没有批量安装 Thread List 或其他产品 Element。`MyAssistant` 只组合 `useStreamRuntime → AssistantRuntimeProvider → Thread`。

Figma 不是当前实现或验收事实源。本阶段不做 Figma 同步、截图对齐或 pixel comparison；旧 `--od-*` token 和 visual-contract E2E 已删除。

## 验证快照

2026-09-01 使用 Node `v22.17.1` 与 pnpm `11.25.0`：Frontend `pnpm run typecheck` 通过，Jest 为 17 suites / 49 tests passed，`pnpm run format:check` 通过，Next 16.3.3 Turbopack build 成功静态生成 `/`，Storybook 10.5.10 Webpack build 成功。`pnpm run lint` 已完成且未输出违规项。当前 `pnpm run test:e2e` 因 `127.0.0.1:3000` 已被占用而未能启动，因此不标记 Playwright 为通过。

真实 `pnpm run tauri dev` + 真实 model smoke 尚未验证，model 标识为 `N/A`。deterministic E2E 不替代真实 Tauri/WebView、credential、model 或 RFEM 结论。

同日 Tauri `cargo fmt --check`、`cargo clippy --all-targets -- -D warnings` 与 `cargo check` 通过。`cargo test` 在先通过 43 个 tests 后，仍于 `mcp_command_tests` binary 启动阶段以 `0xc0000139 STATUS_ENTRYPOINT_NOT_FOUND` 失败，因此完整 Rust suite 不标记通过。文档 checker 的 10 个 fixture cases 与 repository check 均通过。

`pnpm audit --prod` 为 0 known vulnerabilities；development-only 传递依赖告警须以 pnpm 完整 audit 报告为准。

详见 [当前架构](architecture/overview.md)、[开发环境](development/setup.md) 和 [测试](development/testing.md)。
