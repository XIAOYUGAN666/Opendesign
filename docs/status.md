# 当前状态

最后核实：2026-08-30

本页只描述当前代码、配置和最近验证过的行为。目标架构、Figma prototype、Spec/Plan 和一次性 smoke 不会被当作已实现能力。

## 状态图例

| 状态           | 含义                              |
| -------------- | --------------------------------- |
| 已实现并接通   | 当前产品路径使用，且有可执行验证  |
| 已实现但未接通 | 代码/测试存在，但不在当前用户路径 |
| 部分实现       | 仅覆盖部分边界，或存在实质限制    |
| 未实现         | 没有可验证的当前实现              |

## 能力矩阵

| 能力                           | 状态           | 当前证据                                                                       | 限制                                                                         |
| ------------------------------ | -------------- | ------------------------------------------------------------------------------ | ---------------------------------------------------------------------------- |
| Desktop Workbench shell        | 已实现并接通   | `src/app/shell/`、`src/app/routes/workbench/`；`npm test`、E2E                 | 当前只有 `/workbench` Route；未来页面尚未实现                                |
| PrimarySidebar                 | 已实现并接通   | `primary-sidebar.tsx`、New Conversation/Thread History tests                   | 没有 Plugins、Settings、Projects 占位入口                                    |
| 普通文本对话                   | 已实现并接通   | `features/conversation/ui/`、assistant-ui integration tests、deterministic E2E | MVP 尚未接入完整工具/审批叙事                                                |
| assistant-ui LangChain runtime | 已实现并接通   | `conversation-runtime-boundary.tsx` 的 `useStreamRuntime`；runtime tests       | 只在 Agent Server ready 时建立 runtime；无 direct Assistant Cloud            |
| Agent Server 自动 lifecycle    | 已实现并接通   | Tauri typed commands、bootstrap tests、Task 14 launch evidence                 | production installer/packaged sidecar 尚未实现                               |
| Thread/message persistence     | 已实现并接通   | `tests/integration/test_workbench_persistence.py` 真实进程重启测试             | 持久化归 LangGraph server；Frontend 只保存 active remote ID，不保存 messages |
| Lifecycle recovery/reload      | 已实现并接通   | recovery integration tests、Task 14 deterministic E2E                          | 真实 model/Tauri 手工 smoke 未验证                                           |
| Model/backend configuration    | 部分实现       | Agent Server local `.env`/config and strict Runtime Context                    | 无 Settings 页面；当前不提供 UI model selector                               |
| Runtime MCP discovery          | 部分实现       | Agent Server runtime MCP tests、Tauri config validation                        | 只接受 loopback HTTP/SSE；当前 Workbench UI 不呈现 tool calls                |
| Approval/HITL backend          | 已实现但未接通 | Agent Server approval middleware/integration tests                             | 当前 Desktop 尚无完整 approval UI                                            |
| RFEM Provider                  | 已实现但未接通 | Provider contract tests、Tauri runtime registry                                | 无真实 RFEM E2E；只有一个 Provider                                           |
| ArtifactPane                   | 部分实现       | `features/artifacts/ui/artifact-pane.tsx`、layout tests/E2E                    | 只有空框架、开合和 resize；无真实 artifact data/preview                      |
| Windows production packaging   | 未实现         | `tauri.conf.json` bundle remains inactive                                      | 无 installer、sidecar、update/migration/recovery                             |
| Business API                   | 未实现         | 当前无 `apps/backend/api-server` implementation                                | 无 business data service/database/auth boundary                              |

## Figma 与实现对齐

Task 2 已验证 9 个 Pattern component sets / 36 variants；Task 3 已验证 6 个 UX Flow Sections、8 个 acceptance Screens（1440×900 与 1024×720）。node IDs、PNG 和 SHA-256 保存在 `.superpowers/sdd/2026-08-29-opendesign-workbench-mvp/figma-task-2-state.json`、`figma-task-3-state.json` 及 screenshot folders。Figma Version History API 在当前执行面不可用，不能提供 machine-returned Version ID；这不改变已保存的设计内容，也不构成 pixel-perfect 实现声明。

## 验证快照

Task 14/15 completion verification 使用 Node `v22.17.1`。最近的确定性产品路径为 `npm run test:e2e`：1 test passed，连续两次；Agent Server 完整 suite 为 233 passed / 4 skipped。Frontend typecheck、Vitest、build、Storybook 和 scoped lint/format 已通过；生产真实 model/Tauri 手工流程仍标记为 NOT VERIFIED，model 为 `N/A`。

Tauri `cargo fmt --check`、`cargo check` 和可运行的 focused tests 以实际输出为准；完整 `cargo test` 在当前机器仍会因 `mcp_command_tests` 的 `0xc0000139 STATUS_ENTRYPOINT_NOT_FOUND` 启动失败而不能标记通过。该限制不被较窄的通过命令替代。

详细命令见[开发环境](development/setup.md)和[测试](development/testing.md)；跨 runtime ownership 见[当前架构](architecture/overview.md)。
