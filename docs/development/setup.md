# 开发环境

最后核实：2026-09-24

命令假定在 Windows PowerShell 中执行。默认完整 Desktop 模式由 Tauri 启动 Next dev、开发态 `apps/backend/agent-server` 与已安装的签名插件 Provider；独立完整浏览器模式需要在另一个终端手工启动 Agent Server，且不具备原生插件生命周期。

## 前置条件

- Windows、Git、PowerShell、Rust toolchain、WebView2。
- Node.js `>=22`、Corepack、pnpm `11.25.0`。
- Python 3.12 与 `uv`；每个 Python deployable unit 使用自己的 environment 和 lock。
- 开发 Rhino Provider/native Bridge 时另需 .NET SDK；只有真实 Rhino live acceptance 才需要 Rhino 8 for Windows 及其 bundled Yak。Tauri 不负责启动 Rhino。
- Docker Desktop 中 operator-managed PostgreSQL 18，loopback `127.0.0.1:5432`；正式 `opendesign` database 只由 Alembic migration 使用，integration test 仅在同一实例创建/删除唯一命名的临时 database。
- 真实 Agent run 需要 Agent Server 支持的 model credential。纯回答及本地 `/skills`、`/memories` 读取不需要 E2B；第一次 Workspace 目录文件或 shell 工具调用需要有效 `E2B_API_KEY`，并会使用 billable hosted compute。真实 RFEM adapter 需要 RFEM 6 与 Dlubal Python schema。

## 初始化

```powershell
cd (git rev-parse --show-toplevel)
.\scripts\sync-python-environments.ps1
cd apps\desktop
corepack enable
pnpm install --frozen-lockfile
```

Desktop 使用 pnpm 的 isolated linker；不要创建仓库根 Python environment，也不要混用 deployable unit 的 interpreter。

### Agent 本地开发运行库修补

初始化脚本在 Agent 的 `uv sync --frozen` 后运行 `scripts.patch_dev_runtime --apply`，仅对锁定的 `langgraph-runtime-inmem==0.34.0` 安装两行写盘登记修补：保留仍存活的空分片，避免临时 state/history reader 替换实际分片的周期写盘登记。脚本校验两个源码文件修改前后完整 SHA-256；版本或源码不匹配时拒绝，不猜测兼容其他版本。依据是[上游问题 #8298](https://github.com/langchain-ai/langgraph/issues/8298)及独立 CLI 回归测试，不改变 checkpoint 格式、审批或 Agent Runtime。

单独重装 Agent 环境后，先停止 Desktop、独立 Agent CLI 和使用该环境的测试，再执行：

```powershell
cd apps\backend\agent-server
uv sync --frozen
.\.venv\Scripts\python.exe -m scripts.patch_dev_runtime --apply
.\.venv\Scripts\python.exe -m scripts.patch_dev_runtime
```

最后一条仅校验。正常启动不修补依赖、不扫描或迁移历史数据；官方版本提供等价修复并通过回归后删除这项安装步骤。该修补保留开发运行库的周期写盘窗口，不承诺任意硬杀零丢失，也不能恢复原本没有写入磁盘的 checkpoint。正常退出仍须等待官方 shutdown 和持久化关闭完成。

## 配置 owner

### 聊天附件提取

API 依赖包含锁定的 MarkItDown；生产转换使用本机 Docker Engine 的受限一次性容器。在 API unit 构建固定 image：

```powershell
cd apps\backend\api-server
docker build --target attachments -t attachments-markitdown:0.1.8 .
```

启动新版本 API 前按既有部署流程运行 `uv run --frozen alembic upgrade head`，其中 `0007` 新增附件表。验收测试只迁移自己的临时数据库，不对日常数据库执行此命令。Docker/image 不可用时提取失败会保留原件，不回退到 Host 上不受限的解析进程。原件默认上限 50 MiB，每消息 10 个/100 MiB，实际限制由 API Settings 和 `/api/v1/attachments/policy` 提供。

Agent Server 的 `apps/backend/agent-server/.env` 只保存 model、可选 LangSmith 配置及 Agent 私有 E2B 配置：

```powershell
cd apps\backend\agent-server
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

`E2B_API_KEY` 留在 Agent Server process，不能放入 Desktop `.env*`、Tauri config、Frontend build variable 或 sandbox env。Tauri 当前不读取 launcher `.env`，也不从环境变量接受任意 command、host、port 或 assistant ID。固定开发命令、cwd、loopback host、assistant ID 与 readiness policy 由 Rust source 管理；Frontend 不读取 model/E2B credential。Agent Server URL 与 assistant ID 由 Tauri runtime validation 后交给 `MyAssistantProvider` 中唯一的官方 runtime；`NEXT_PUBLIC_E2E` 与 `NEXT_PUBLIC_E2E_AGENT_SERVER_URL` 只由 Playwright test seam 使用。

`AGENT_SERVER_TEMPLATE_MANIFEST` 可指向 Agent 私有部署文件；缺失时使用 E2B SDK 默认环境，显式配置无效文件仍拒绝启动。`TASK_SANDBOX_RETENTION_POLICY_JSON` 只能由满足 schema 且基于真实冷/热运行、追问间隔、并发和 Provider 配额测量的配置填入。当前没有通过本机 live E2B 验收的测量 policy，不能填猜测值。缺失或无效时，Agent 不设置额外空闲宽限期，也不自定并发额度；后台在确认安全结算后的下一轮调和中回收。缺少 E2B credential 时，工作区文件/shell tool 仍不能执行。以上设置不进入 WebView、Thread metadata 或 sandbox environment。

`NEXT_PUBLIC_BROWSER_DEV=1` 与 `NEXT_PUBLIC_BROWSER_AGENT_SERVER_URL=http://127.0.0.1:2024` 只由 `dev:browser` 注入开发浏览器 bundle。它们是公开、build-time inline 的 loopback 配置，不能保存 model credential；production static export 不设置这两个值。

API Server 的 `apps/backend/api-server/.env` 是本机忽略文件，保存 operator-managed PostgreSQL URL、三个非空且互异的 API principal placeholder、allowed origins 和 data directory placeholder；启用 Knowledge ingestion 时还由该进程独占 `MINERU_TOKEN`、`OPENAI_API_KEY`、`OPENROUTER_API_KEY`、loopback `QDRANT_URL` 与可选 `QDRANT_API_KEY`。若本机网络使用显式 HTTP 代理，可另设 `KNOWLEDGE_MINERU_PROXY_URL=http://127.0.0.1:<port>`；它只允许无凭据 loopback origin，并只交给 MinerU API/CDN 的 HTTPX client，不能进入 WebView，也不改变公开 URL downloader 的 `trust_env=False` SSRF 边界。若受控网络的 DNS 返回保留地址，可把通过外部权威 DNS 刚刚核验的最多八个公开 CDN IP 写入 `KNOWLEDGE_MINERU_CDN_ADDRESSES`；下载仍使用 MinerU 官方主机名完成 SNI 与 TLS 证书校验，该短期覆盖必须在地址漂移时重新核验或删除。这些值不得提交、复制进 Desktop/Agent Server 或打印。Tauri development launcher 会覆盖 principals，并把 app-local existing directory 作为 `API_SERVER_DATA_DIR`。手工启动 API 时也必须把该变量指向预先创建的 private directory；它保存 opaque workspace blobs 与 `knowledge` artifacts/cache，不得位于用户 Workspace 内。三项 cloud credential 任一缺失时 catalog 仍可用，但 `/ok` 明确报告 ingestion configuration required，且不会构造 provider clients/worker。并发仅由 `KNOWLEDGE_*_CONCURRENCY` server Settings 控制，WebView 无权修改。示例只保留空值：

```powershell
cd apps\backend\api-server
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
uv run --frozen alembic upgrade head
uv run --frozen alembic current
```

Tauri 启动 API child 时会为该 app lifetime 覆盖 principal 并传入 app-local data directory；child 仍从本 API workspace 的 `.env` 读取 PostgreSQL URL。只把受限 API URL/agent principal 交给 Agent Server；不要把 `DATABASE_URL`、data directory、Tauri principal 或 raw workspace path 加入 Frontend/Agent 环境或 Tauri config。

Knowledge 运行前由 operator 单独启动 loopback Qdrant 1.19.1，并把 `QDRANT_URL` 指向该实例。api-server 会校验既有单一 `knowledge` collection 的三 named-vector schema 与 tenant payload indexes；不匹配时 fail closed，不自动删除或重建。Qdrant 官方默认单请求上限为 32 MiB，应用仍使用更保守的 8 MiB/64 points 写入 envelope。首次启动或 migration 变更后先执行 `uv run --frozen alembic upgrade head`，再检查 `/ok` 的 knowledge capability；不得让 Desktop 自动 provision PostgreSQL/Qdrant 或把正式 `knowledge` collection 用作测试资源。

## 启动 Desktop

### Workspace 命名升级

UI 统一称“项目”，业务代码和持久化 contract 统一为 Workspace。数据库必须升级至 `0008_unify_workspace_identity`；正式 Alembic 历史链保留。该版本只重命名表、外键字段和约束，新增默认 true 的 `is_listed`，不移动文件夹、不重建 UUID。

旧 Agent 数据不能仅靠 Alembic 升级：metadata、checkpoint 业务字段、当前授权 scope 与 Store 必须由 Agent owner 在停止运行后一起转换，遇到冲突或待审批任务应停止升级，不能自动决定审批。本机本次一次性迁移已核对空闲线程、消息字节、数据库全字段、绑定版本及升级后历史继续运行；临时工具完成后删除，不随正常服务提供旧字段兼容。迁移前后的历史消息、执行审计与历史 Alembic 文件保持原始内容；新环境只接受 `workspace_id` / `workspaceId`。其他未转换的旧数据部署需单独安排 owner 升级窗口，不能直接混用新版服务。

### 启动命令

```powershell
cd (git rev-parse --show-toplevel)\apps\desktop
pnpm run tauri dev
```

Tauri `beforeDevCommand` 在 `http://localhost:3000` 启动 Next dev。Desktop application `Builder::setup` 先异步启动 API child 并验证 `/ok` 的必需字段 `ok=true`、`service=api-server`、`schemaVersion=1`，再启动 Agent Server；Agent `/ok` ready 后通过 memory-only runtime principal 调固定 reconcile route，完成前不向 Frontend 发布 ready。API failure 不阻断普通 Agent startup，但 Workspace execution fail closed。Frontend hydration 后只做 lifecycle/readiness 观察，ready 后由 `MyAssistantProvider` 创建唯一 assistant-ui runtime。页面刷新不会重新启动 child；用户明确 retry 只重试相应 lifecycle。Tauri 优先使用 `127.0.0.1:2024`，冲突时回退 loopback ephemeral port，并在退出时先清理 Agent、再清理 API process tree。

Workspace UX 的正常路径是：仅在初始空 Thread 的 Composer 下方以轻量 `WorkspacePreflightBar` 选择或创建 managed/linked Workspace；它只显示项目选择、类型和需要用户处理的 Thread 文件冲突/恢复操作。linked Workspace 通过 Tauri native picker 产生一次性 intent 并使用安全 display name，原始路径只在 Rust/API internal boundary 使用。选择会随新 Thread 写入不可变 Workspace/binding metadata；New 清空 draft selection，对话开始后不再显示该栏。Workspace/binding/profile 校验通过即可发送普通消息；只有 Agent 首次调用文件或 shell tool 时才创建或复用该 Thread 的 E2B 工作环境。api-server 保存 Thread overlay，并在 ChangeSet apply 时按路径 hash 处理冲突。前端不显示 E2B 创建、关闭或清理操作，也没有额外沙箱等待文案。Ask/Auto 的执行网络 posture 为 offline，Full Access 为 online；不提供本机 shell fallback。

## Rhino MCP 开发验证

确定性 Provider/native 验证不要求安装或运行 Rhino：

```powershell
cd apps\backend\plugins\rhino
uv lock --check
uv sync --frozen --extra test --python 3.12.10
uv run --frozen --extra test pytest -q
uv run --frozen --extra test ruff format --check rhino_mcp tests
uv run --frozen --extra test ruff check rhino_mcp tests
uv run --frozen --extra test mypy rhino_mcp
dotnet build native/RhinoMcpBridge.sln -c Release
dotnet test native/RhinoMcpBridge.sln -c Release
pwsh -NoProfile -File scripts/build-release.ps1
pwsh -NoProfile -File scripts/verify-release.ps1
```

当前 Rhino 8 Windows Bridge 使用 `net48;net8.0`，遵循 [McNeel 的 multi-target 指引](https://developer.rhino3d.com/guides/rhinocommon/moving-to-dotnet-core/)。v0.1.1 production-signed release 已在本机安装；真实 Tauri Host 与 Agent 能连接，但能力声明返回值违反 Provider 契约，工具调用仍不可用。v0.1.2 已签名公开发布并通过匿名下载复验，仍须完成本机更新和真实工具调用，才可宣称工具可用。Rhino 下次启动时才加载 Yak 安装的 package；Desktop 不自动启动或关闭 Rhino。剩余 live case 见 [Rhino Tauri checklist](../../apps/desktop/tests/e2e/rhino-plugin-tauri-checklist.md)。

Tauri 共享 Host 与 Rhino package 的 Rust gates：

```powershell
cd apps\desktop\src-tauri
cargo fmt --check
cargo clippy --all-targets -- -D warnings
cargo test
cargo check
```

生产构建：

```powershell
cd apps\desktop
pnpm run build
```

该命令生成 `out/`；`apps/desktop/src-tauri/tauri.conf.json` 的 `frontendDist` 为 `../out`。当前不运行 Next Node server。

## 独立 Frontend 与 Agent Server

完整的独立浏览器模式需要两个终端，并固定使用 `2024`：

```powershell
# 终端 1
cd (git rev-parse --show-toplevel)\apps\backend\agent-server
uv run langgraph dev --config langgraph.json --no-browser --host 127.0.0.1 --port 2024
```

```powershell
# 终端 2
cd (git rev-parse --show-toplevel)\apps\desktop
pnpm run dev:browser
```

访问 `http://localhost:3000/`。浏览器 client 先在三秒内验证 `/ok`，再用 LangGraph SDK 查询 graph/name 为 `agent` 的 assistant，成功后才创建真实 assistant-ui runtime、Thread List 和聊天流。`retry` 只重新探测已运行的 server；它不会启动、停止、监管或轮询进程。主 `langgraph.json` 只允许这个 browser origin 的 CORS 访问，Agent Server 仍仅监听 `127.0.0.1`。该模式与 `pnpm run tauri dev` 请依次使用，不能复用 Tauri 可能分配的动态回退端口。

仅预览界面、不连接 Tauri 或 Agent Server 时：

```powershell
cd apps\desktop
pnpm run dev
```

普通浏览器会明确显示“浏览器完整模式未启用”，不会尝试 Tauri IPC；使用 `pnpm run dev:browser` 才能连接本地 Agent Server。完整 browser E2E 使用单独的 `pnpm run test:e2e:browser`。

独立 Agent Server 诊断：

```powershell
cd apps\backend\agent-server
uv run langgraph dev --config langgraph.json --no-browser --host 127.0.0.1 --port 2024
```

探测 readiness：

```powershell
Invoke-WebRequest http://127.0.0.1:2024/ok
```

Phase 6 真实 Tauri approval 验收若需要隔离 LangGraph 文件状态，只能在 debug
build 使用 Rust launcher 的 test seam：`TAURI_TEST_MODE=1`、
`AGENT_SERVER_TEST_STATE_DIR=%TEMP%\\opendesign-phase6-agent-<run-id>` 和同目录内的
`AGENT_SERVER_TEST_CONFIG` 必须同时提供。该目录必须是 `%TEMP%` 的直接子目录，config
必须位于其中；launcher 仍用仓库 Agent workspace 的 `uv` 环境，但以临时目录作为 CWD，
因此不会读取、复制、清空或覆盖仓库 `.langgraph_api`。该 seam 只服务一次性验收，
不是 production configuration；实际结果见 [Phase 6 Tauri checklist](../../apps/desktop/tests/e2e/approval-phase6-tauri-checklist.md)。

## 资源目录

可选的真实静态资源放在 `apps/desktop/public/`，URL 从 `/` 开始。目录不放 generated placeholder；public 资源当前不属于 Phase 2 E2E 门禁。

## 常用验证

```powershell
cd apps\desktop
pnpm run typecheck
pnpm test
pnpm run lint
pnpm run format:check
pnpm run build
pnpm run test:e2e
```

跨 owner 的命令和限制见 [测试](testing.md)、[故障排查](troubleshooting.md) 及 [Desktop 文档](../../apps/desktop/docs/README.md)。

API verification：

```powershell
cd apps\backend\api-server
uv run --frozen pytest tests/unit -q
# API_SERVER_TEST_ADMIN_URL 只在当前 shell 指向 maintenance database；不要写入 .env。
uv run --frozen pytest tests/integration -q
uv run --frozen alembic current
```
