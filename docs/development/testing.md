# 测试

最后核实：2026-09-12

OpenDesign 的测试按 runtime owner 分层。当前代码、配置和本次实际命令输出高于历史快照或计划。

## Desktop Frontend

在 `apps/desktop` 执行：

```powershell
pnpm run typecheck
pnpm test
pnpm run lint
pnpm run format:check
pnpm run build
pnpm run test:e2e
pnpm run test:e2e:browser
```

- Jest/Testing Library 测试就近放在 `src/**/__tests__/`，覆盖 Root Layout、Typography CSS contract、`(chat)` nested/parallel layouts、conversation/artifact pages、global/chat leaves、`MyAssistant`、next-themes、lifecycle client/hook 和官方组件组合。
- `next build` 必须生成 `out/index.html`、`out/_next/` 与本地 `.woff2`；`out/` 不得保留 Google Fonts 运行时 URL。
- `tests/e2e/chat.spec.ts` 启动 Next dev port `3000` 和 `start_chat_e2e.ps1` 管理的 deterministic LangGraph server port `8123`，验证 landmarks、named slots、键盘分隔条、对话/产物默认比例、官方 Composer 的中文可访问名称、空 draft 发送禁用、Enter/Shift+Enter、`20rem` 理想最小宽度与 `48rem` 最大宽度的居中响应式几何、ModelSelector 位于 Send/Stop 左侧、静态 model/reasoning 选择写入下一次 command configurable context、Send/Stop 切换、取消后再次发送、单次 run 和 Light/Dark/System 浏览器行为；没有 Runtime capability 时附件与听写控件不可见。
- `tests/e2e/todo-list.spec.ts` 通过真实 LangGraph fixture 验证 Todo 状态流、悬停/点击/键盘展开、会话隔离、刷新恢复、取消/失败后的未完成计划，以及箭头左侧定位、窄窗口和长列表滚动。Todo Jest 只验证本项目的状态映射、校验、摘要和 loading/error 行为；浮窗交互及尺寸在真实浏览器验证，不依赖 jsdom 的全局布局 mock。
- `tests/e2e/typography.spec.ts` 验证 Noto Sans SC/Geist Mono computed stack、本地 `_next/static/media` 字体请求、Light/Dark、中英文混排以及宽窄 viewport。
- `tests/e2e/browser-development.spec.ts` 使用独立 `playwright.browser.config.ts`，以 `NEXT_PUBLIC_BROWSER_DEV=1` 和 fixture loopback URL 启动 Next，验证 browser client 的真实 `/ok`/assistant 探测、Thread List 历史加载、Composer 发送与流式回复。它不使用 Tauri IPC，也不替代真实 `pnpm run tauri dev` smoke。

`apps/desktop/public/` 是可选的用户静态资源目录，不属于当前 Phase 2 E2E 门禁。deterministic fixture 只证明 wiring、stream、cancel、主题和 run cardinality，不证明真实 model、credential、Tauri WebView、Provider、RFEM 或 production installer。

### Phase 2/3 Project、Thread 与 execution 路径

`tests/e2e/project-preflight.spec.ts` 和对应 Jest tests 覆盖 managed/linked Project create、native folder intent 的安全摘要、cancel/duplicate-root/relink、empty-Thread preflight、New 清空 draft selection、不可用/busy 的中文 Send disabled reason，以及按 Project 分组的同一 Thread store。`thread-list-adapter` tests 还验证稳定 UUID、不可变 `project_id`/`workspace_binding_version` metadata、stable retry 的远端重读和 mismatch rejection。

`tests/e2e/project-execution.spec.ts` 在 browser-mode 中启动 test-owned api-server/Agent stack，以唯一临时 PostgreSQL database/data dir 和 E2B factory-boundary fake 覆盖真实 HTTP snapshot/lease/ChangeSet/recovery wiring；fake 不能绕过 production path/hash/lease/journal validation。生产 bundle 扫描必须确认不存在 fixture readiness marker 或 runtime/credential 名称。原生 picker raw path、API private storage、lease/sandbox ID 与 runtime credential 不进入 WebView、Thread metadata 或普通日志。

## Agent Server

```powershell
cd apps\backend\agent-server
uv run python -m pytest -q tests/agent tests/test_langgraph_config.py tests/settings
uv run python -m pytest -q
```

`tests/agent/test_todos.py` 通过真实 Deep Agents 默认 Todo middleware、应用 runtime tool selector 和确定性 model 验证 `write_todos` 的状态流、整表替换、checkpoint 与官方输入/输出 schema。`tests/integration/test_agent_server_persistence.py` 启动标准 LangGraph CLI，创建 thread、执行消息、停止并重启 server，再检查 server-owned messages 和 todos。它证明 Agent Server persistence contract；Frontend 的会话切换与刷新由对应 Playwright 用例单独验证。

`tests/test_langgraph_config.py` 还锁定主 Agent Server 的 browser-development CORS：唯一允许来源是 `http://localhost:3000`，credentials 关闭，且不允许 `https://example.com` 或 `Origin: null`。

Phase 3 deterministic integration 位于 `tests/integration/test_project_bound_run.py`、`test_project_runtime_recovery.py` 及相邻 contract tests。它通过 test-owned HTTP stack 验证 immutable snapshot、不同 Project 并发、同 Project 单写 race、no-op 与 add/modify/delete、conflict export/abandon、cancel/partial transfer、Agent crash、API journal recovery、relink invalidation、credential/provider unavailable、zero secret/path exposure 和 exact cleanup。相同 Project race 与 crash recovery 在一次测试调用内重复至少 20 次，不以任意 sleep 同步。

### Phase 6 approval resume（进行中）

从 `apps/backend/agent-server` 运行
`pwsh -NoProfile -File tests/support/run_phase6_database_tests.ps1`，runner 创建随机命名、
带专用 owner label 的一次性 PostgreSQL 容器；HTTP 测试另建独立数据库、临时 API data
与 provider 代用品状态。不得指定日常数据库。默认 pytest 未提供隔离数据库时跳过这些
跨服务测试，不可把 skip 计为通过。

`tests/live/test_e2b_approval_resume.py` 同时要求 `RUN_E2B_LIVE_TESTS=1`、
`RUN_E2B_APPROVAL_LIVE_TESTS=1` 和 `E2B_API_KEY`，以
`uv run --env-file .env --frozen python -m pytest -q -m live_e2b_approval tests/live/test_e2b_approval_resume.py`
执行。默认零 hosted resource；开启后会计费，并按本次精确 correlation 清理。
它验证生产 middleware/session/gate 与真实离线 E2B，但 API 是测试 port、本地 harness
是重新编译，不能替代独立 HTTP 进程重启或真实 Tauri 证据。

Desktop 的 `tests/e2e/approval-presentation.spec.ts` 同时进入标准与 browser-mode
Playwright suite；`pnpm run test:compatibility:approval` 继续验证官方 hooks/wire protocol。
真实 Tauri 验收尚未执行：现有启动器固定使用仓库内日常 `.langgraph_api`，需先解决
测试状态隔离，不能直接复用或清空该目录。Phase 6 保持部分实现。

### Phase 3 billable offline E2B（显式 opt-in）

`tests/live/test_e2b_project_execution.py` 默认跳过；只有 `RUN_E2B_LIVE_TESTS=1` 与调用进程中的 `E2B_API_KEY` 同时存在时才创建真实 hosted resource。它验证 `secure=true`、creation-time internet deny、无 injected env、官方 `AsyncE2BSandbox` upload/download/execute、逐字节 hash、DNS/HTTP deny、secret absence、connect/is_running/kill 和 owner-specific finally cleanup。不要打印 key、账户信息、sandbox ID 或 Workspace 内容。

```powershell
cd apps\backend\agent-server
$env:RUN_E2B_LIVE_TESTS = "1"
uv run python -m pytest -q -m live_e2b tests/live/test_e2b_project_execution.py
Remove-Item Env:RUN_E2B_LIVE_TESTS
```

### Phase 5 online E2B generation（显式 opt-in）

`tests/live/test_e2b_online_generation.py` 只有在 `RUN_E2B_LIVE_TESTS=1`、
`RUN_E2B_ONLINE_LIVE_TESTS=1` 和调用进程中的 `E2B_API_KEY` 同时存在时才创建真实
hosted resource。它分别验证 offline/online create-time posture、独立 generation、
HTTPS reachability、精确 correlation ownership、online kill-confirm 与下一次运行的
generation rotation；每个用例在 `finally` 中清理，只查询自己的 marker。默认收集不得
创建资源；不要打印 key、账户信息、sandbox ID、raw path 或 Workspace 内容。

```powershell
cd apps\backend\agent-server
$env:RUN_E2B_LIVE_TESTS = "1"
$env:RUN_E2B_ONLINE_LIVE_TESTS = "1"
uv run --frozen python -m pytest -q -m "live_e2b or live_e2b_online" tests/live/test_e2b_project_execution.py tests/live/test_e2b_permission_gate.py tests/live/test_e2b_online_generation.py
Remove-Item Env:RUN_E2B_ONLINE_LIVE_TESTS
Remove-Item Env:RUN_E2B_LIVE_TESTS
```

### E2B hosted compatibility（显式 opt-in）

`tests/live/test_e2b_sandbox.py` 默认跳过，绝不创建远程 sandbox。它只使用调用环境中已有的 `E2B_API_KEY`；不得把 key、sandbox 内环境值或用户 Workspace 内容打印到测试输出。真实 E2B 运行会产生 hosted compute 费用，运行前应在 E2B dashboard 核对当前账户、额度、并发和最长运行时间；完成后确认本轮 `phase0-compatibility` sandbox 均已清理。

```powershell
cd apps\backend\agent-server
uv run pytest tests\live\test_e2b_sandbox.py -q # 默认 SKIP

$env:RUN_E2B_LIVE_TESTS = "1" # 仅在 E2B_API_KEY 已存在时设置
uv run pytest tests\live\test_e2b_sandbox.py -m live_e2b -q
Remove-Item Env:RUN_E2B_LIVE_TESTS
```

动态 network update 和 beta pause 是独立诊断：分别还需 `RUN_E2B_NETWORK_UPDATE_TESTS=1`、`RUN_E2B_BETA_PAUSE_TESTS=1`。它们的跳过或失败不能替代 create/connect/is_running/kill、文件传输和 creation-time network mode 的稳定证据。

#### Phase 0B 闭环记录（2026-09-09，GO）

Phase 0B 使用当前精确锁定行 `langgraph-cli 0.4.31`、`langgraph-api 0.10.0`、`langgraph-runtime-inmem 0.30.0`。运行时 E2B 证据已覆盖两个并发、`timeout=300`、显式离线创建、文件平面、generation/network 与清理：核心 opt-in 命令为 `3 passed, 2 deselected`（exit 0），动态 network update 为 `1 passed`（exit 0），beta pause 诊断为 `1 passed`（exit 0），并且按 `owner=phase0-compatibility` 元数据复查后没有 running 或 paused sandbox。所有命令都必须在只把 `.env` 加载进测试子进程的前提下运行，不能打印 key、账户标识、余额、sandbox 内容或用户 Workspace 内容。

2026-09-09 UTC 的已认证 E2B dashboard 证据显示账户为 Hobby/Free、hosted compute 可用、最大 session length 为 1 小时、最大并发为 20；不得把截图中的账户标识、额度或付款信息写入仓库。Dashboard 没有单列 pause entitlement，因此又以 `REQUIRE_E2B_BETA_PAUSE=1` 严格运行 beta pause 用例，结果为 `1 passed in 7.36s`（exit 0，未跳过），证明该账户在检查日可执行 pause。结合已通过的显式 offline creation、两个并发、`timeout=300` 和零残留清理，Gate 8 为 `PASS`。这些是有日期的账户兼容性证据，不是永久 plan 承诺；v1 正确性仍采用 kill/recreate，不依赖 beta pause。

`tests/e2e/compatibility/langgraph-protocol.spec.ts` 是只使用公开 JS SDK 的原始 Thread 协议表征：恰好两个 Playwright case，分别覆盖单项 `deny`/`once`/`thread` 和一次批量 parallel response。它在上述后端锁定行通过（`2 passed`，exit 0），因此否定了“升级 `langgraph-api` / `langgraph-runtime-inmem` 才能恢复协议”的原假设，后端 lock 保持不变。

Gate 10 的 RED 基线来自 `@langchain/react 1.0.26` / `@langchain/langgraph-sdk 1.9.25`：原始协议 2 case 通过，但 `langchain-interrupts.spec.ts` 四个 hook case 失败，Server 已保存单项 1 个、parallel 2 个 interrupt，而 UI pending count 为 0。上游 [langgraphjs PR #2722](https://github.com/langchain-ai/langgraphjs/pull/2722) 与 [SDK 1.9.31 release](https://github.com/langchain-ai/langgraphjs/releases/tag/%40langchain%2Flanggraph-sdk%401.9.31) 修复了 submit/hydration 与快速 interrupt replay 的竞态。Desktop 因此精确锁定 `@langchain/react 1.0.32` / `@langchain/langgraph-sdk 1.9.31`，保留 `@assistant-ui/react-langchain 0.0.28` 和单一 production runtime；GREEN 复测 `pnpm run test:compatibility:approval` 为 `6 passed`（exit 0），覆盖三种单项 response 与一次 `respondAll` parallel response。不得用自定义 wire client、第二个 production runtime 或私有 LangGraph API 替代该公开兼容行。

同一最终锁上的 Phase 0B 回归为：Agent Server focused `52 passed`，完整非 live suite `289 passed, 9 skipped`；Desktop typecheck、Jest（26 suites / 102 tests）、focused ESLint、全量 Prettier、static build、browser-development Playwright（1 passed）和 Gate 10（6 passed）通过。广泛 `pnpm run lint` 只复现既有 `MyAssistant.tsx:192` hook 规则错误；标准 `pnpm run test:e2e` 为 `11 passed, 2 failed`，失败仍是既有 model-selector 重复文本和缺少用户提供的 public resource。它们不属于 Phase 0B 改动，也不被误记为通过。

结合 Gate 8 的同日账户/live/cleanup 证据，其余 Gate 1–7、9 的 deterministic 与真实服务回归，以及 Gate 10 的公开协议和 hook-level GREEN，十个 compatibility gate 均为 `PASS`。该 GO 只接受目标 ADR 并允许另写 Phase 1 plan；它不证明 Project/Workspace、生产 E2B、application-global permission profile 或 Approval Card 已实现。

## Tauri Core

```powershell
cd apps\desktop\src-tauri
cargo fmt --check
cargo clippy --all-targets -- -D warnings
cargo test
cargo check
```

从 `apps/desktop` 运行 `pnpm tauri build --no-bundle` 可验证静态导出与 `OpenDesign.exe` 的最终 binary 名称；它不启动真实 Tauri WebView，也不生成 installer。

Rust focused/integration tests 覆盖固定 Agent/API launcher command、typed lifecycle DTO、独立 retry/status、loopback exact readiness、并发 start 的 in-flight 去重、失败后显式 retry、端口冲突、错误分类、API URL-only injection、token/path redaction、picker cancel、minimal IPC surface 与 process-tree cleanup；`cargo check` 同时验证 `Builder::setup` 的 API-then-Agent composition 可编译。应用自有 IPC 只有 `retry_agent_server`、`get_agent_server_status`、`retry_api_server`、`get_api_server_status` 与 `pick_workspace_folder`，没有 stop/restart/log、dialog JS open、filesystem、HTTP 或 shell command；debug-only MCP bridge plugin commands 是单独的本机诊断面。若完整 suite 受 Windows native binary 影响，必须记录精确 command、exit status 和限制，不能用 focused pass 替代。

`tests/minimal_ipc_surface.rs` 的 `mcp_bridge_is_localhost_only_and_debug_only` 还验证 `tauri-plugin-mcp-bridge` 的当前兼容版本、debug-only 注册、`Config::localhost_only()`、`withGlobalTauri` 和 `mcp-bridge:default`。真实 bridge 连接需另行启动 `pnpm run tauri dev`，再由已配置的 `npx -y @hypothesi/tauri-mcp-server` 客户端确认 WebSocket/app connection；本轮已通过该 smoke，并读取 plugin `0.13.0`、backend state、window 和 WebView accessibility snapshot，该证据不等同于 focused Rust test。

## api-server Phase 1

```powershell
cd apps\backend\api-server
uv run --frozen pytest tests/unit -q
# 仅当前 shell：maintenance database，例如 .../postgres；绝不写入 .env。
$env:API_SERVER_TEST_ADMIN_URL = '<maintenance PostgreSQL URL>'
uv run --frozen pytest tests/integration -q
Remove-Item Env:API_SERVER_TEST_ADMIN_URL
uv run --frozen pytest -q
uv run --frozen ruff format --check src tests
uv run --frozen ruff check src tests
uv run --frozen mypy src
uv lock --check
```

真实 integration 只在同一 PostgreSQL 18 instance 创建/删除唯一 `api_server_test_*` database，不能对正式 `opendesign` database 做测试迁移或测试写入。真实 Tauri-owned child smoke 是显式 opt-in：先迁移正式 database，再运行完整 test path，随后核对并删除该 smoke 创建的唯一 short-lived intent；不得按宽泛名称删除任何 user record。

```powershell
cd apps\backend\api-server
uv run --frozen alembic upgrade head
cd ..\..\desktop\src-tauri
$env:API_SERVER_LIVE_SMOKE = '1'
cargo test api_server::lifecycle::tests::real_api_server_lifecycle_creates_a_safe_workspace_intent -- --ignored --exact --nocapture
Remove-Item Env:API_SERVER_LIVE_SMOKE
```

## 真实 smoke 与文档门禁

真实 `pnpm run tauri dev`、真实 model credential、Tauri WebView 和 RFEM instance 需要单独记录，不由 deterministic E2E 替代。Phase 3 使用 `apps/desktop/tests/e2e/project-execution-tauri-checklist.md` 记录隔离 PostgreSQL/data dir、marked OS temp Workspace、安全 hash、测试 Project/Thread ID、人工 native picker 边界、两次 run/revision 与零残留；browser fixture 或截图不能替代。文档变更在仓库根执行：

```powershell
pwsh -NoProfile -File scripts/tests/check-docs.ps1
pwsh -NoProfile -File scripts/check-docs.ps1
git diff --check
```

只把实际运行并通过的命令写成通过；外部服务、端口、资源或凭据缺失必须标记未验证。

## Phase 3 fresh verification（2026-09-11）

- API Server：针对 disposable PostgreSQL 18.6 test instance 的 `uv run --frozen pytest -q` 为 `111 passed, 2 skipped`；`ruff format --check src tests`、`ruff check src tests`、mypy（42 source files）与 `uv lock --check` 通过。测试 fixture 拒绝应用数据库，正式 `opendesign` database 未被测试迁移或写入。
- Agent Server：完整 suite 为 `378 passed, 27 skipped`；另以显式 opt-in 运行 live Phase 3 adapter smoke，为 `1 passed in 55.06s`，finally owner query 为零。项目当前未声明 Ruff/mypy 为 Agent owner gate；一次诊断 overlay 在大量既有文件发现未建立的全仓静态基线，未据此批量改写无关代码。
- Tauri：`cargo fmt --check`、`cargo clippy --all-targets -- -D warnings`、`cargo test`（library `28 passed, 1 ignored`，integration targets 全部通过）与 `cargo check` 通过。
- Desktop：`pnpm run typecheck`、Jest（44 suites / 186 tests）、全量 lint/format、static build、标准 Playwright（15 passed）与 browser-mode Playwright（4 passed）通过；`out` 中 forbidden fixture/runtime/credential marker count 为 0。
- Real Tauri：普通 `pnpm run tauri dev` 启动真实 API/Agent/model/E2B，使用独立 PostgreSQL database、Tauri app-local private data dir 和带 owner marker 的 OS 临时 Workspace。一次人工 Windows native picker 后，debug MCP bridge 完成两次有界运行；`output.txt` 依次为精确 `42\n`、`43\n`，revision `1 → 2 → 3`，empty/nonempty footer 条件与退出/remote/private-blob cleanup 通过。精确安全证据见 [checklist](../../apps/desktop/tests/e2e/project-execution-tauri-checklist.md)。该结果不覆盖 online generation、permission/approval、MCP/RFEM execution 或 installer。

## Phase 4 fresh verification（2026-09-11）

- Agent Server：`uv run python -m pytest -q` 为 `393 passed, 29 skipped`。显式 live structured reviewer 为 `1 passed in 7.41s`；显式 live offline E2B permission + Project execution 为 `2 passed in 74.07s`。这两项只在一次性 shell 中读取既有本地凭据，不输出、落盘或注入凭据；E2B fixture 在 `finally` 清理 owned sandbox。
- api-server：对 disposable PostgreSQL database 的 `uv run --frozen pytest -q` 为 `111 passed, 2 skipped`；Ruff format/check、mypy（42 source files）和 `uv lock --check` 通过。测试创建的 database 和 temporary admin role 均在后续零匹配检查前删除。
- Tauri：`cargo fmt --check`、`cargo clippy --all-targets -- -D warnings`、`cargo test`（`33 passed, 1 ignored`）和 `cargo check` 通过。真实 debug Tauri 使用 test-only DB/data dir、真实 API/Agent child 与 localhost-only MCP bridge；Ask→Auto、restart persistence、Auto→Ask、stale revision conflict 和 disabled Full Access 已通过可见 WebView 验收，且 private test data/database/role 零残留。详见 [Phase 4 checklist](../../apps/desktop/tests/e2e/permission-profile-phase4-tauri-checklist.md)。
- Desktop：typecheck、Jest（`48 suites / 199 tests`）、full lint/format/static build、standard Playwright（`15 passed`）、browser-mode Playwright（`4 passed`）和 approval compatibility（`6 passed`）通过。为维持 browser fail-closed 的产品契约，只有 `NEXT_PUBLIC_E2E=1` 的 deterministic fixture 使用 process-local in-memory permission profile；普通 browser development 不接入 profile control client。
- 该验证仅证明 Phase 4 Ask/Auto 后端 gate 与 selector control path 已接通。Approval Card/user resume（Phase 6）、online generation/Full Access transition（Phase 5）和 MCP/RFEM production execution 仍未实现。

## Phase 5 fresh verification（2026-09-12）

- Agent Server：完整 suite 为 `422 passed, 30 skipped`；显式 live offline/online E2B 与 permission gate 为 `3 passed in 123.30s`，独立 live structured reviewer 为 `1 passed in 6.75s`。live test 使用一次性凭据开关和 test-owned resources，finally cleanup 后没有残留资源。
- api-server：针对单独 disposable PostgreSQL test instance 的 full suite 为 `111 passed, 2 skipped, 2 warnings`；`ruff format --check src tests`、`ruff check src tests`、mypy 与 `uv lock --check` 通过，测试容器/数据库随后移除。
- Tauri：`cargo fmt --check`、`cargo clippy --all-targets -- -D warnings`、`cargo test`（`33 passed, 1 ignored`）和 `cargo check` 通过。真实 debug WebView 另通过 [Phase 5 checklist](../../apps/desktop/tests/e2e/permission-profile-phase5-tauri-checklist.md) 记录 Full warning/Cancel 零 mutation、online E2B Workspace+HTTPS、eager-kill、同一 Project 的第二次 generation、restart persistence 与 Full→Ask。
- Desktop：`pnpm run typecheck`、Jest（`50 suites / 206 tests`）、`pnpm run lint`、production build、标准 Playwright（`16 passed`）、browser-mode Playwright（`5 passed`）和 approval compatibility（`6 passed`）通过。受影响的源码、测试与 Phase 5 checklist 均通过 targeted Prettier；全量 `pnpm run format:check` 只因未改动的 `apps/desktop/AGENTS.md` 失败，未改写该说明文件。
- Real Tauri 的 busy transition 未强制，因为验收 harness 没有 production-safe lease hook；deterministic integration tests 覆盖该边界。没有注入 production bypass，online generation 在 run 完成与退出 Full Access 后均由 lifecycle kill-confirm，最终 test-owned E2B/database/temp workspace/port/child/app-private residue 为零。Approval Card/user resume、MCP/RFEM production execution、Windows host execution 与 installer 仍未验证或未实现。

## Phase 2 fresh verification（2026-09-10）

- PostgreSQL：operator-managed container `postgres_opendesign` 在 `127.0.0.1:5432` 运行；`alembic upgrade head` 成功，服务器版本为 PostgreSQL 18.6；自动化测试未创建业务 smoke Project。
- API Server：`uv run --frozen pytest tests/integration -q` 为 `11 passed`；`uv run --frozen pytest -q` 为 `55 passed`；Ruff format/check、mypy（36 source files）和 `uv lock --check` 均通过。
- Agent Server：完整 `uv run python -m pytest -q` 为 `296 passed, 12 skipped`；Windows process-tree focused regression 为 `4 passed`。此前父进程提前退出的收集竞态已修复；没有把 skipped live E2B 当成通过。
- Tauri：`cargo fmt --check`、`cargo clippy --all-targets -- -D warnings`、`cargo test`（Rust library `28 passed, 1 ignored`，integration targets 通过）和 `cargo check` 均通过；`pnpm tauri build --no-bundle` 生成 `src-tauri/target/release/OpenDesign.exe`。Windows child environment 显式启用 Python UTF-8 mode，以消除中文 locale 下读取 Agent UTF-8 resource 的启动失败。
- Desktop：`pnpm run typecheck`、`pnpm test`（`42 suites, 159 tests passed`）、全量 `pnpm run lint`、`pnpm run format:check`、`pnpm run build` 与 `pnpm run test:e2e:browser`（`3 passed`）通过。移除暂不考虑的 public-resource 用例后，标准 `pnpm run test:e2e` 共运行 14 条，为 `13 passed, 1 failed`；唯一失败是未被 Phase 2 修改的既有 model-selector 重复文本断言。
- 真实 Tauri dev 已观察到 Next、API child、Agent child 按顺序 ready，且 Agent custom auth 加载。Gate 12 的原生 picker secrecy、可见 create/link/New/sidebar/relink/disabled-Send 操作、直接 forged run 和重启幂等性尚未取得 operator 的可见交互结果，因此标记 `UNVERIFIED`，不宣称 Phase 2 全量 `GO`。
- 后续 Tauri MCP 可见性复核确认 `ProjectPreflightBar` 只嵌入初始空 Thread 的白色 Composer 下方，作为不带边框和阴影的低强调承托层；对话开始后不再显示该 footer。选择 linked Project `新建文件夹` 后显示“本地关联”，不可操作状态不再输出可见文字，Send 仍通过无障碍说明提供当前执行环境不可发送的原因。linked create 不再要求额外项目名称，managed create 仍要求项目名称。全量 `pnpm run format:check` 仅因未改动的 `src/AGENTS.md` 报格式问题，受影响文件的 Prettier 检查通过。该复核不替代 Gate 12 对 native picker secrecy、完整 create/link/relink 持久化、重启幂等、直接 forged run 和真实 send 的验证。
- Project Combobox 与一次性 Thread Project 迁移清理复核：Desktop `pnpm run typecheck`、`pnpm run build`、全量 Jest（41 suites / 156 tests）及受影响文件 ESLint/Prettier 通过；全量 ESLint 两分多钟无输出后中断，未取得结论。Agent full 为 `296 passed, 11 skipped`；API full 为 `44 passed, 10 skipped`，PostgreSQL integration 因本轮未提供 shell-only `API_SERVER_TEST_ADMIN_URL` 而跳过；Tauri fmt、Clippy、test（library `24 passed, 1 ignored`，integration targets 通过）与 check 通过。真实浏览器验证弹层等待 3 秒仍展开，滚动区 `clientHeight=144`、`scrollHeight=196`、`overflow-y=auto`，选中第 4 项后仍保持 index 3，Escape 关闭且无页面错误。
