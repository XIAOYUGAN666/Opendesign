# 当前状态

最后核实：2026-09-10

本页只描述当前代码、配置和实际验证结果。目标架构、设计稿、Spec/Plan、deterministic fixture 与一次性 smoke 不能替代当前证据。

## 状态图例

| 状态           | 含义                              |
| -------------- | --------------------------------- |
| 已实现并接通   | 当前产品路径使用，且有可执行验证  |
| 已实现但未接通 | 代码/测试存在，但不在当前用户路径 |
| 部分实现       | 仅覆盖部分边界，或存在实质限制    |
| 未实现         | 没有可验证的当前实现              |

## 能力矩阵

| 能力                                    | 状态           | 当前证据                                                                                                                        | 限制                                                                                                              |
| --------------------------------------- | -------------- | ------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------- |
| Next.js Desktop Frontend                | 部分实现       | `apps/desktop/src/app/layout.tsx`、`next.config.mjs`、静态构建脚本                                                              | 当前公开 URL 只有 `/`；Tauri 只加载 `out/`                                                                        |
| Root Layout 与全局导航                  | 已实现并接通   | `src/app/layout.tsx`、`app-title-bar.tsx`、`app-sidebar.tsx`、Jest                                                              | 主导航当前只有 Chat 入口                                                                                          |
| Chat nested/parallel layout             | 已实现并接通   | `(chat)/layout.tsx`、conversation/artifact tests                                                                                | 产物仍是 Empty 占位                                                                                               |
| assistant-ui LangGraph runtime          | 已实现并接通   | `src/components/MyAssistant.tsx`、component tests                                                                               | 单一官方 runtime 同时服务 Thread 与 Thread List                                                                   |
| Agent Server lifecycle                  | 已实现并接通   | `src-tauri/src/lib.rs`、`src-tauri/src/agent_server/`、lifecycle Jest/Rust tests                                                | API ready 时只接收经校验的 `API_SERVER_URL`；production packaged sidecar 未实现                                   |
| Phase 1 API child lifecycle             | 已实现并接通   | `src-tauri/src/api_server/`、`lib.rs`、Rust live smoke                                                                          | 仅开发态固定 `uv` child；没有 installer/production deployment evidence                                            |
| Tauri MCP bridge（开发态）              | 已实现并接通   | `src-tauri/Cargo.toml`、`lib.rs`、`tauri.conf.json`、`capabilities/default.json`、`minimal_ipc_surface`、2026-09-10 Tauri smoke | 仅 debug/localhost；已观察 Composer Project footer，完整产品 WebView 流程仍需单独验证                             |
| Native Workspace folder intent boundary | 已实现但未接通 | `src-tauri/src/workspace/`、`src/lib/desktop/workspace.ts`、native dialog plugin、Rust cancel/live tests                        | Project UI 已调用窄 command；真实 WebView picker secrecy/cancel smoke 尚未由 operator 确认                        |
| Project catalog/selection/preflight UX  | 已实现并接通   | `components/chat/project-*`、`lib/projects/`、Project Jest 与 `project-preflight.spec.ts`                                       | 浏览器 fixture 与 Composer footer 可见布局已验证；真实 Tauri create/link/relink/Send smoke 尚未闭合               |
| Project-bound Thread metadata/migration | 已实现并接通   | Agent Auth/project tests、migration integration、Tauri startup migration 与 adapter tests                                       | 真实 WebView restart/legacy history 可见验证尚待 operator；snapshot/lease 仍未实现                                |
| 独立完整浏览器开发模式                  | 已实现并接通   | `dev:browser`、browser lifecycle Jest、CORS config test、browser-mode Playwright                                                | 仅开发态；需手工启动固定 `127.0.0.1:2024` server，且不提供原生窗口能力或 Tauri IPC                                |
| 确定性流式、取消与再次发送              | 已实现但未接通 | `tests/e2e/chat.spec.ts`（本轮 1 条行为用例通过）、deterministic fixture                                                        | 仅验证确定性 LangGraph fixture；不等同于真实 model/Tauri smoke                                                    |
| Light/Dark/System theme                 | 已实现并接通   | `theme-provider.tsx`、`mode-toggle.tsx`、Jest；浏览器持久化由 E2E 覆盖                                                          | 无设置页或跨窗口同步                                                                                              |
| Desktop Typography                      | 已实现并接通   | `src/app/layout.tsx`、`globals.css`、Jest/Playwright                                                                            | Next/Tauri runtime self-host；build time 仍需访问 Google Fonts                                                    |
| 对话/产物 Resizable                     | 已实现并接通   | shadcn `Resizable`、`ConversationHeader`、route tests                                                                           | 初始空 Thread 隐藏产物区域；非空时对话 40%–80%、产物 20%–60%；只有基础 resize/可见性开关，无业务产物数据          |
| 多会话与 Thread List                    | 已实现并接通   | `app-sidebar.tsx`、`thread-list-adapter.ts`、Jest/Playwright                                                                    | 已支持新建、分页、切换与基于 `metadata.title` 的持久化标题；归档/重命名 UI 尚未实现                               |
| 前端恢复桥接                            | 未实现         | 当前没有私有 hydrate/reload bridge                                                                                              | lifecycle retry 不自动重发消息                                                                                    |
| 主 Composer（官方 Runtime composition） | 已实现并接通   | `thread.aui.tsx`、`tests/e2e/chat.spec.ts`                                                                                      | 居中响应式宽度为理想最小 20rem、最大 48rem；附件与听写仍等待 Runtime adapter                                      |
| Conversation Map（assistant-ui）        | 已实现并接通   | `conversation-map*.tsx`、`thread.aui.tsx`、focused Playwright `chat.spec.ts`                                                    | 仅在实际 Thread 容器达到 `@4xl`（56rem）时显示；复用现有 message/viewport state                                   |
| Composer 模型与 Thinking 选择           | 已实现并接通   | `MyAssistant.tsx`、`thread.aui.tsx`、MyAssistant Jest、浏览器实测                                                               | 前后端暂时各自静态维护同一模型/effort 表；仅以 remote thread ID 本机持久化，不跨设备同步                          |
| Todo 计划浮窗                           | 已实现并接通   | `todo-list.tsx`、`ThreadViewportControl`、Todo Jest、`test_todos.py`、`todo-list.spec.ts`                                       | 只读当前根 graph 的 `todos`；确定性流式、交互与恢复验证通过，真实 model/Tauri smoke 未验证                        |
| Tool/approval 产品 UI                   | 未实现         | Agent backend 有 middleware/tests                                                                                               | Desktop 尚未完成产品呈现与 resume flow                                                                            |
| Runtime MCP discovery                   | 部分实现       | Agent tests、Agent Server configuration                                                                                         | 当前 Tauri 不管理 Provider process、不写 MCP config；Chat 未验证完整 tool UI                                      |
| RFEM Provider                           | 已实现但未接通 | `apps/backend/mcp-providers/` contract tests                                                                                    | 本轮 Tauri 不管理 Provider process；无真实 RFEM E2E                                                               |
| Windows production packaging            | 未实现         | 当前无 installer evidence                                                                                                       | sidecar、update、migration、recovery 未实现                                                                       |
| Business API                            | 已实现并接通   | `apps/backend/api-server/`、Alembic head、真实 PostgreSQL integration、Desktop client 与 API/Tauri startup smoke                | 仅 Project/WorkspaceBinding/FolderIntent/runtime-binding；snapshot/lease/changeset、profile、Approval Card 仍缺失 |

## 当前 Frontend 基线

Desktop Frontend 使用 Next.js App Router static export、Jest 和 Playwright。`src/app/layout.tsx` 是唯一 Root Layout；`(chat)/layout.tsx` 用 `children` 和 `@artifact` 组合对话/产物；全局产品组件位于 `src/components/MyAssistant.tsx`、`app-title-bar.tsx`、`app-sidebar.tsx`，route 叶子位于 `src/components/chat`，官方 registry source 位于 `src/components/ui` 和 `src/components/assistant-ui/elements`。`src/app/layout.tsx` 直接定义 Noto Sans SC Variable 与 Geist Mono Variable，并应用其 CSS variables；Tailwind CSS v4 提供 `font-sans`、`font-heading`、`font-mono`。`out/index.html`、`out/_next/` 与本地字体只有在实际 `next build` 后才构成产品 self-host 证据。

`next-themes` 是主题状态 owner。`MyAssistant.tsx` 统一组合一个 `useStreamRuntime → AssistantRuntimeProvider`，并在其中维护 Composer 的静态 model/reasoning 选择；Root Layout 使用其中的 `MyAssistantProvider` 覆盖侧边栏与 route content，对话页将该选择传给官方 Thread。Agent Server 的正常启动在 Tauri `Builder::setup` 发生，React 只观察 lifecycle 并提交显式 retry。`pnpm run dev:browser` 是独立的开发态浏览器路径：它只在已运行的固定 loopback Agent Server 通过 `/ok` 和 SDK assistant query 后创建同一个 runtime，不会调用 Tauri IPC 或接管进程。Figma 不作为当前实现或验收事实源。

## Phase 1 Project Business vertical slice

`apps/backend/api-server` 现在是独立的 Python 3.12/uv/FastAPI/Alembic deployable unit。它在 operator-managed PostgreSQL 18 上实现 managed Project 的 create/list/detail/rename/sort/archive，Tauri-only WorkspaceFolderIntent 的短 TTL、单次消费与跨 principal 隔离，以及 linked Project create/relink、binding version、失联/恢复状态和 Agent runtime-binding validation。canonical root 与 selected raw path 只存私有列；公开 API、OpenAPI、IPC DTO、日志和 Agent Server 环境不返回它们。开发 migration 使用 `opendesign`，常规 integration test 使用同一实例中一次性的 `api_server_test_*` database，绝不迁移或写入正式 database；显式 live smoke 会短暂创建一个 intent，执行后必须按其精确 ID 清理。

Tauri 在 setup 中先启动 API child，经精确 loopback readiness 成功后只给 Agent Server 传入 API URL；public/internal/agent principals、API data directory 与 `DATABASE_URL` 均不跨该边界。`pick_workspace_folder` 是仅 Rust 侧调用原生 picker 的窄 command，cancel 不创建意图；Frontend 通过 Project catalog、preflight 和 picker dialog 接入该 slice，WebView 只能收到安全 intent summary。两个 child ready 后触发一次受保护、幂等的 legacy Thread migration；有效 Project 的 production run 仍以 `E2B_UNAVAILABLE` 结束。

## Phase 2 Frontend UX 与 Thread migration

Phase 2 已完成实现主线：Desktop 通过 public API catalog 选择 Project，初始空 Thread 的白色 Composer 下方显示低强调的 `ProjectPreflightBar`，它只保留项目选择、类型和紧凑恢复操作；对话开始后不再显示项目选择器。managed/linked create 与 relink 由 `components/chat/project-*` 组合，Thread adapter 创建/重试时写入并验证不可变 `project_id`/`workspace_binding_version`。Project picker 只有“新建项目”入口；创建 dialog 在提交前以零或一个 folder intent 决定默认位置的 managed create 或 linked create，managed create 需要项目名称，linked create 使用所选文件夹的安全 display name 且不再要求重复输入名称，整个流程不支持多文件夹。New 会将 draft selection 重置为空；inactive、unavailable、stale、migrating 或 busy 状态以可访问的中文原因禁用 Send。sidebar 仍投影同一个 assistant-ui Thread store，不创建第二个 history/cache/runtime。

Agent Server 由 Auth hook 强制 Project-bound Thread、migration principal 和 runtime binding；所有 UI run 在本阶段都返回 `E2B_UNAVAILABLE`。Tauri 每个 app lifetime 只在受控环境保存五类 memory-only token：API public、Tauri internal、API agent、Agent UI、Agent migration；只有 API public 与 Agent UI token 可通过受控 connection DTO 到达 WebView，token 值和 raw workspace path 不进入文档、日志或 UI。

## 验证限制

2026-09-09 Phase 0B 兼容性闭环为 **GO**。后端精确锁定行保持 `langgraph-cli 0.4.31` / `langgraph-api 0.10.0` / `langgraph-runtime-inmem 0.30.0`；`uv lock --check`、focused Agent Server 回归（52 通过）和完整非 live 回归（289 通过、9 跳过）均通过。公开 JS SDK 的原始 Thread 协议测试在该行一直通过（2 case），因此没有把未被因果证明的 `0.13.4` / `0.33.4` 写入 lock。

Gate 10 的真实失败位于旧前端行 `@langchain/react 1.0.26` / `@langchain/langgraph-sdk 1.9.25` 的 submit/hydration 与快速 interrupt replay 竞态。RED 复测为原始协议 2 通过、assistant-ui hook 4 失败；精确锁定上游已修复的 `@langchain/react 1.0.32` / `@langchain/langgraph-sdk 1.9.31` 后，同一 `pnpm run test:compatibility:approval` 为 6 通过（exit 0）。`@assistant-ui/react-langchain 0.0.28`、生产 `MyAssistant.tsx`、单一 runtime owner 和审批 UI 均未修改。

Gate 8 已转为 `PASS`：2026-09-09 UTC 的已认证 dashboard 证据记录 Hobby/Free、hosted compute 可用、最大 session length 1 小时和最大并发 20；E2B opt-in core probe 为 3 通过、2 deselected，network update 诊断为 1 通过，两个显式 offline sandbox 接受 `timeout=300`。Dashboard 没有单列 pause entitlement，因此使用 `REQUIRE_E2B_BETA_PAUSE=1` 严格复测并取得 1 通过（未跳过）；随后按 `owner=phase0-compatibility` 确认无 running/paused 资源。

| Gate | 最终结果 | 主要证据                                                                                      |
| ---- | -------- | --------------------------------------------------------------------------------------------- |
| 1    | PASS     | exact dependency contract、`uv lock --check`、import/signature 与完整 pytest                  |
| 2    | PASS     | graph factory execution/introspection access-context 与 teardown integration                  |
| 3    | PASS     | public Store/custom `http.app`、auth bypass rejection 与 single-writer/admission tests        |
| 4    | PASS     | public Thread metadata create/read/update integration                                         |
| 5    | PASS     | AsyncE2BSandbox file transfer、partial failure、cancel/timeout tests 与 live file plane       |
| 6    | PASS     | E2B create/connect/is_running/kill、generation recovery 与严格 pause probe                    |
| 7    | PASS     | explicit offline/online creation、network diagnostic、rotation 与 cleanup                     |
| 8    | PASS     | dated authenticated account limits、two-concurrent timeout probe 与 zero residue              |
| 9    | PASS     | conditional HITL、durable grant checkpoint、restart、tamper/replay 与 zero-execution failures |
| 10   | PASS     | public protocol 2 case + assistant-ui hook 4 case，合计 6 passed                              |

Desktop `typecheck`、Jest（26 suites / 102 tests）、focused ESLint、全量 Prettier、static build、browser-development Playwright 和 Gate 10 通过；广泛 `lint` 仅保留既有 `MyAssistant.tsx:192` hook 规则错误，`test:e2e` 为 11 通过、2 个既有失败（model-selector 重复文本、缺少用户提供的 public 资源）。测试结束后 3000、3001、8123 无监听。Phase 0B GO 已接受 ADR 0003–0006，并只授权另写 Phase 1 business vertical-slice plan；上述结果不构成生产 E2B、Project/Workspace、全局权限配置或审批 UI 已实现的证据。

2026-09-09 Phase 1 fresh evidence：`alembic upgrade head/current` 在 operator-managed PostgreSQL 18 得到 `0002_project_unavailable (head)`；API unit `39 passed`、integration `10 passed`、full `49 passed`（两条第三方弃用 warning），Ruff、mypy（36 source files）和 `uv lock --check` 通过。Tauri `cargo fmt --check`、Clippy、`cargo test`（18 passed、1 ignored）和 `cargo check` 通过；显式 live smoke 使用 Tauri production launcher、临时 app-data、真实 PostgreSQL 和内部 intent client 为 `1 passed`，并在退出后未发现该测试拥有的 Python/Uvicorn child。`pnpm tauri build --no-bundle` 生成 `OpenDesign.exe`；Desktop typecheck、Jest（26 suites / 102 tests）、Prettier 与 browser E2E（1 passed）通过，普通 E2E 仍是 11 passed / 2 known failures（model selector duplicate text、missing user public resource）。全量 `pnpm run lint` 连续两分钟无输出后仅中断本轮任务进程，未取得可报告的 lint 结论。Agent Server focused 为 `254 passed`，full 为 `289 passed, 9 skipped`。这不证明 production PostgreSQL delivery、installer、真实 WebView picker、真实 model、snapshot/E2B run、全局 permission profile 或 Approval Card；Phase 2 仍需单独计划。

2026-09-10 Phase 2 fresh evidence：operator-managed `postgres_opendesign` 已恢复在 `127.0.0.1:5432` 监听；正式 `opendesign` database 为 PostgreSQL 18.6、Alembic head，当前仅有 1 个 `legacy-default` system Project。API integration `11 passed`、full `55 passed`；Agent full `296 passed, 12 skipped`，Windows process-tree regression `4 passed`；Tauri fmt、Clippy、test（library `28 passed, 1 ignored`，integration targets 通过）、check 和 `pnpm tauri build --no-bundle` 通过。Desktop typecheck、Jest（42 suites / 155 tests）、全量 lint、format、static build 和 browser E2E（3 passed）通过；移除暂不考虑的 public-resource 用例后，标准 E2E 共运行 14 条，为 `13 passed, 1 failed`，唯一失败是未被 Phase 2 修改的 model-selector 重复文本。真实 Tauri dev 已观察到 API-then-Agent ready、custom auth、`legacy-default` migration 成功请求和 status 轮询；native picker secrecy、create/link/New/sidebar/relink、直接 forged run、重启幂等性等可见交互尚未取得 operator 结果，因此 Gate 12 为 `UNVERIFIED`，Phase 2 尚不宣称全量 `GO`。

2026-09-10 Tauri MCP bridge smoke：debug `OpenDesign` 通过 `127.0.0.1:9223` 连接已配置的 `@hypothesi/tauri-mcp-server`，应用回报 plugin `0.13.0`；bridge 成功读取 backend state、main window 和 WebView accessibility snapshot。smoke 后已停止 Tauri/MCP session，3000、2024、9223 无残留监听；这只证明开发态 bridge wiring，不证明完整产品 WebView 交互或 release capability。

2026-09-10 Project UX follow-up fresh evidence：同一 debug Tauri WebView 已通过 MCP 验证各 Project folder 可独立展开/关闭；Project picker 在 `focus-out` 后保持打开、在 outside press 后关闭，且操作区只显示“新建项目”。创建 dialog 显示项目名称与单一 folder selector；真实 Windows folder picker 已打开并按精确窗口 handle 取消，取消后 dialog 恢复可用，未选择 folder intent、未创建 Project。Desktop `typecheck`、全量 Jest（42 suites / 159 tests）和受影响文件的 Prettier 通过；`pnpm run lint` 及受影响文件的 ESLint 均持续无输出且高 CPU，已只中断本轮检查进程，未取得 lint 结论。真实选择 folder、create/relink 持久化、New 和有效 Project send 仍未在本轮写入性 Tauri 验证，因此 Gate 12 仍为部分 `UNVERIFIED`。

2026-09-10 Composer/linked Project follow-up fresh evidence：完成后续 Jest（42 suites / 159 tests）、`pnpm run typecheck` 与受影响文件 Prettier 检查；Tauri MCP bridge 连接 debug OpenDesign 后，accessibility snapshot、DOM 结构和截图确认初始空 Thread 的 `ProjectPreflightBar` 是白色 Composer 下方的独立、低强调承托层，背景无边框、无阴影，非操作性 gate 不再输出可见文字。选择已有 linked Project `新建文件夹` 后，项目栏显示项目名和“本地关联”；对话开始后不再显示该 footer。全量 `pnpm run format:check` 仅因未改动的 `src/AGENTS.md` 报格式问题，受影响文件 Prettier 通过。该结果确认当前 UI 位置和 linked selection 展示，不等于 Gate 12 全量 `GO`；native picker secrecy、完整 create/link/relink 持久化、重启幂等、直接 forged run 和真实 send 仍待验证。

2026-09-06 开发基线验证：Desktop `typecheck`、全量 Jest（22 suites / 87 tests）、`lint`、`format:check` 和 Next static build 通过；production `out/` 不包含 `http://127.0.0.1:2024`。独立 browser-mode Playwright 通过，验证真实 browser lifecycle client 与 deterministic LangGraph fixture 的历史加载、Composer 和流式回复。标准 `pnpm run test:e2e` 的 5 条 Chat/Typography 用例通过；仅 `apps/desktop/public/` 没有用户提供的真实资源这一既有门禁失败。主 Agent Server CORS 真实预检允许 `http://localhost:3000`，并拒绝 `https://example.com` 与 `Origin: null`；Agent Server focused pytest 为 224 通过，完整 pytest 为 240 通过、4 跳过。真实双终端 `dev:browser` smoke 已加载实际历史并显示可用 Composer，真实 `pnpm run tauri dev` smoke 启动 `desktop.exe` 与 Tauri 管理的 Agent Server，`/ok` 返回 200；两次 smoke 停止后无残留监听。真实 model 消息、完整 Tauri WebView 对话、RFEM instance 和 production installer 未在本轮验证。文档检查与最终 `git diff --check` 在本轮收尾时执行。

2026-09-07 Todo 接入验证：Desktop `typecheck`、全量 Jest（26 suites / 102 tests）、`format:check` 和 Next static build 通过；Agent Server focused pytest 为 225 通过，完整 pytest 为 241 通过、4 跳过，包含 Todo 工具与进程重启后的 checkpoint 恢复。4 条 Todo Playwright 通过，覆盖状态流、悬停/点击/键盘、会话切换、刷新、取消/失败、定位、窄窗口和长列表滚动。

为保留用户正在运行的 3000 服务，Playwright 在忽略目录中的源码副本与 3100/8123 独立服务运行；测试副本仅调整开发 asset origin、Turbopack root 和 Tailwind 扫描 base。全量 13 条用例为 10 通过、3 失败：模型选择用例的精确文本断言、缺少真实 public 资源，以及 Typography 固定要求 3000 origin；使用任务开始时的 Thread 源码复测，模型选择断言同样失败。默认 `lint` 的依赖图预计算长时间未结束，使用官方性能选项 `--rule 'import/no-cycle: [error, {ignoreExternal: true, disableScc: true}]'` 后，全量检查报告已有 `MyAssistant.tsx` 的 `react-hooks/set-state-in-effect` 错误；本次涉及文件的 focused ESLint 为 0 error、2 条官方 Thread 原有图片 alt warning。上述既有代码、门禁和仓库 lint 配置保留，真实 model 与 Tauri WebView Todo smoke 未验证。

详见 [当前架构](architecture/overview.md)、[开发环境](development/setup.md)、[测试](development/testing.md) 和 [Desktop 架构](../apps/desktop/docs/architecture.md)。
