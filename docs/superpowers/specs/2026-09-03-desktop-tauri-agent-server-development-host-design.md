# Desktop Tauri Agent Server 开发宿主清理设计

状态：对话设计已确认，等待书面 Spec 审阅

日期：2026-09-03

范围：`apps/desktop/src-tauri/**`、直接消费 Agent Server lifecycle IPC 的 Desktop Frontend 文件，以及所有受该运行时边界影响的当前文档、测试和说明
非实施声明：本文定义目标设计和删除边界；在本文获得书面审阅前，不删除或迁移实现代码。

## 1. 决策摘要

本次将 `apps/desktop/src-tauri` 重置为单一职责的 OpenDesign Desktop 开发宿主。目标完成后，Tauri 当前只管理 `apps/backend/agent-server`，暂时不管理 `apps/backend/mcp-providers`。

已确认的具体决策如下：

1. Tauri 当前只负责 Agent Server 的开发态 process lifecycle；MCP Provider lifecycle 暂缓，但不从长期目标架构中永久删除。
2. Agent Server 使用仓库源码和 `uv run langgraph dev` 启动；本阶段不实现 production sidecar 或独立安装包。
3. Next.js 对话页面加载后先查询 lifecycle 状态；状态为 `stopped` 时，Frontend 通过 typed IPC 调用 `start_agent_server`。
4. Tauri 固定绑定 loopback host `127.0.0.1`，首选端口 `2024`；端口占用时选择其他空闲 loopback 端口。
5. Tauri 不复用或接管端口上已有的 Agent Server，只连接自己在本次 lifecycle 中启动的进程。
6. 启用 `langgraph dev` 官方默认 hot reload，删除现有 `--no-reload` 参数。
7. LangGraph CLI 主进程意外退出后不自动重启；Frontend 显示失败状态，由用户点击“重试”。
8. Agent Server 技术日志只输出到 `pnpm tauri dev` 所在开发终端；Frontend 只显示安全、可本地化的错误。
9. 不提供手动停止或重启按钮；删除公开 `stop_agent_server` IPC。Desktop 退出时仍由 Rust 内部清理自己拥有的进程树。
10. 删除 `src-tauri/.env.example` 和 Tauri launcher 的 dotenv 配置；Agent Server 自己的 `.env`、secret 和模型配置仍归 `apps/backend/agent-server`。
11. Tauri 应用名称和窗口标题改为 `OpenDesign`，identifier 改为 `ai.opendesign.desktop`。
12. 删除当前没有产品消费者的 MCP、RFEM、plugin、connector、tool-visibility 和 control-token Tauri 控制面及其测试。

## 2. 事实与依据

### 2.1 当前观察

在本设计形成时，当前代码存在以下事实：

- `apps/desktop/src/app/(chat)/(conversation)/page.tsx` 挂载 `useAgentServerLifecycle()`，并且只有在 lifecycle 进入 `ready` 后才把 `agentServerUrl` 和 `assistantId` 传给 `MyAssistant`。
- `apps/desktop/src/hooks/use-agent-server-lifecycle.ts` 在 mount 后订阅 lifecycle event、查询状态，并在状态为 `stopped` 时调用 lifecycle client 的 `start()`。
- `apps/desktop/src/lib/agent-server/agent-server-lifecycle.ts` 通过 Tauri `invoke("start_agent_server")` 发出启动请求，并对 response、event 和 error 做 runtime validation。
- `apps/desktop/src-tauri/src/lib.rs` 当前除三个 Agent Server command 外，还注册十个没有当前 Frontend 产品调用方的 MCP/plugin command。
- 当前 Agent Server lifecycle 已覆盖并发启动、readiness、意外退出、退出清理和 Windows process tree，但与 MCP control-plane helper 混在通用 `commands/domain/infrastructure/services` 分层中。
- 当前 launcher 函数名含 `production`，实际执行的却是 `uv run langgraph dev`；当前 `tauri.conf.json` 同时设置 `bundle.active: false`，因此它只是开发态 launcher。
- 当前锁文件使用 `langgraph-cli 0.4.30`、`langgraph-api 0.10.0` 和 `langgraph-sdk 0.4.2`。该 CLI 允许自定义 `--port`，当前实现还会在请求端口被占用时自行寻找其他端口；Tauri 不能继续假定实际 URL 永远是 `127.0.0.1:2024`。

### 2.2 官方边界

- Tauri 的标准项目外壳包括 `Cargo.toml`、`Cargo.lock`、`build.rs`、`tauri.conf.json`、`capabilities/`、`src/main.rs` 和 `src/lib.rs`；Tauri 不要求 OpenDesign 当前的四层 Rust 目录。[Tauri Project Structure](https://v2.tauri.app/start/project-structure/)
- Next.js 必须继续使用 static export，由 Tauri 加载 `out/`；Tauri 不启动 Next Node Server。[Tauri + Next.js](https://v2.tauri.app/start/frontend/nextjs/)
- `langgraph dev` 是用于开发和测试的轻量本地 Agent Server，默认 host 为 `127.0.0.1`、默认端口为 `2024`，并支持显式 `--port`。[LangGraph CLI](https://docs.langchain.com/langsmith/cli)
- LangGraph client 使用 Agent Server 的实际 URL；自定义 host/port 时，客户端必须同步使用实际 URL。[Run a local server](https://docs.langchain.com/oss/python/langgraph/local-server)

当前 source、configuration、锁定依赖和实际 CLI help 优先于历史 Spec、Graphify 缓存或目标文档中的实现主张。

## 3. 目标与非目标

### 3.1 目标

- 让 Tauri Core 只有一个当前 runtime owner：本地开发态 Agent Server process。
- 用窄、typed、runtime-validated IPC 把 Agent Server lifecycle 与 Frontend 隔离。
- 让 Tauri 选择并返回实际 loopback URL，不让 Frontend 假设固定端口。
- 保留启动、readiness、并发、失败、重试、hot reload 和退出清理所需的最小实现。
- 删除没有当前调用方、与目标 current scope 不一致或硬编码 RFEM 的 Tauri 代码。
- 让代码、Cargo dependencies、tests、current-state docs、target docs 和 ADR implementation note 一致。
- 保留 dirty-worktree 安全边界；实施时不得覆盖不属于本计划的用户改动。

### 3.2 非目标

本设计不实施或定义：

- MCP Provider 的 install/start/readiness/health/stop；
- RFEM credential、session 或工程软件连接；
- plugin catalog、connector instance registry 或 tool visibility；
- `.mcp.json` 写入；
- Frontend 日志查看器、手动停止按钮或手动重启按钮；
- Agent Server 自动重启；
- production sidecar、installer、signing、updater、autostart、tray 或 single-instance；
- future api-server lifecycle；
- model call、tool execution、LangGraph thread/checkpoint 或 assistant-ui state 的 Tauri 代理；
- `apps/backend/mcp-providers` package 的删除或重构；
- Agent Server graph、middleware、MCP discovery 或 Provider schema ownership 的迁移。

MCP Provider lifecycle 只是当前暂缓。未来若恢复，应单独形成 Spec；不得通过保留当前未接通代码来预留能力。

## 4. 目标职责边界

| Runtime unit | 当前目标职责 | 明确不负责 |
| --- | --- | --- |
| Next.js Desktop Frontend | 页面组合、lifecycle 状态呈现、发出 `start`/retry、接收安全 connection、创建 assistant-ui runtime | spawn process、选择端口、readiness、process cleanup |
| Tauri Core | window/capability、Agent Server process lifecycle、port、readiness、安全 error、开发日志、exit cleanup | model/tool、thread/checkpoint、Provider lifecycle、secret、MCP config |
| Agent Server | graph、model run、thread/checkpoint、middleware、tool discovery、interrupt/resume | Desktop UI、Tauri state、Provider process lifecycle |
| MCP Provider | 保留为独立 backend package；未来继续拥有工程软件 adapter、tool schema 和软件 error | 本轮 Desktop startup path |

Frontend 获得连接后，通过 assistant-ui/LangGraph adapter 直接访问 Agent Server；聊天 stream 不经过 Tauri：

```text
Next.js page
    │ lifecycle command/event
    ▼
Tauri Core ── owns ──> uv / langgraph dev process tree
    │
    │ safe { agentServerUrl, assistantId }
    ▼
assistant-ui runtime ── LangGraph HTTP/stream ──> Agent Server
```

## 5. 启动与连接流程

### 5.1 Tauri 初始化

Tauri `run()` 只完成以下操作：

1. 创建初始为 `stopped` 的 `AgentServerLifecycleState`。
2. 注册 `start_agent_server` 和 `get_agent_server_status`。
3. 注册应用退出时的内部 Agent Server cleanup。
4. 创建主窗口并加载 Next.js static export。

初始化阶段不启动 `uv`，也不访问 Agent Server secret。

### 5.2 Frontend bootstrap

对话页面 mount 后：

1. 创建 Tauri lifecycle client。
2. 先订阅 `opendesign://agent-server-lifecycle`，避免丢失快速状态变化。
3. 调用 `get_agent_server_status`。
4. 若返回 `stopped`，调用 `start_agent_server`。
5. 若已是 `starting` 或 `waitingForReadiness`，只等待当前 operation。
6. 若已是 `ready`，直接使用当前 connection。
7. 若为 `failed`，显示安全错误和用户触发的 retry。

React Strict Mode、route remount 或重复 retry 不得创建重复进程。

### 5.3 Port selection

Port policy 固定为：

1. host 始终为 `127.0.0.1`；不接受 `localhost` 解析差异、remote host、`0.0.0.0` 或用户输入 host。
2. 首选端口为 `2024`。
3. Tauri 在 spawn 前尝试为 `127.0.0.1:2024` 建立临时 listener；成功表示首选端口当前可用，随后释放 listener 并立即启动 CLI。
4. 首选端口不可用时，Tauri 通过 `127.0.0.1:0` 向 OS 请求空闲端口，取得实际端口后释放 listener 并立即启动 CLI。
5. Tauri 把选中的端口显式传给 CLI，并只针对同一个端口进行 readiness 和 connection 构造。
6. 已经被占用的端口永远不进入 external-adoption 流程。
7. 临时 listener 释放与 CLI bind 之间存在不可消除的短竞争窗口。若预期端口在 spawn 后被其他进程抢占，Tauri 清理本次 process tree，重新选端口并重试一次；第二次失败进入 `failed`。
8. 不解析 LangGraph 面向人的 console 文案来发现端口，不依赖未承诺稳定的日志格式。

实际端口只属于当前 lifecycle generation。Frontend、docs 和 tests 不得硬编码连接一定使用 `2024`。

### 5.4 Development launcher

目标命令为：

```text
uv run langgraph dev
  --config langgraph.json
  --no-browser
  --host 127.0.0.1
  --port <selected-port>
```

具体规则：

- cwd 固定为仓库内 `apps/backend/agent-server`。
- 函数使用 `development_agent_server_command` 等诚实命名，不再使用 `production`。
- 不传 `--no-reload`；使用 `langgraph dev` 默认 hot reload。
- 不执行隐式 `uv sync`、dependency installation 或 migration；开发环境准备仍由 setup 文档和 Agent Server package 负责。
- 启动前验证 `uv` 可执行、Agent Server 目录存在且 `langgraph.json` 可读。
- Tauri 不读取 backend `.env`；`langgraph dev` 按 `langgraph.json` 自己加载 Agent Server 环境。

## 6. Lifecycle、状态和并发

### 6.1 公开状态

```text
stopped
starting
waitingForReadiness
ready
failed
```

公开状态转换：

```text
stopped ── start ──> starting
starting ── spawn ok ──> waitingForReadiness
waitingForReadiness ── verified ──> ready
starting ── spawn/early-exit ──> failed
waitingForReadiness ── timeout/exit ──> failed
ready ── CLI main process exit ──> failed
failed ── user retry ──> starting
```

应用退出时的 shutdown 是内部过程，不新增公开 `stopping` 状态。

### 6.2 并发与 ownership

- `start_agent_server` 是幂等 command。
- `ready` 时重复调用直接返回当前 connection。
- `starting`/`waitingForReadiness` 时重复调用订阅并等待同一 generation 完成。
- `stopped`/`failed` 时只有一个 caller 成为启动 leader；其他 caller 等待其结果。
- 每次有效 retry 递增 generation；旧 generation 的迟到事件不得覆盖新状态。
- managed state 只保存 lifecycle snapshot、current generation、operation gate 和 owned process handle。
- Tauri 从不保存 Agent thread、run、checkpoint、message 或 tool state。
- Tauri 只关闭自己 spawn 的 process tree；因为本设计不采用 external server，所以不存在 external stop 判断分支。

### 6.3 Hot reload

- LangGraph CLI 负责监视 Python source 并重载 worker。
- 只要 CLI 主进程仍存活，Tauri 不因 worker 的短暂 reload 把 lifecycle 改成 `failed`。
- Tauri 不在 `ready` 后持续轮询 health；reload 期间的短暂 HTTP/stream 中断由 LangGraph/assistant-ui connection 层表达。
- CLI 主进程退出时，Tauri 清除 owned handle、发送 `failed/serverExited` event，等待用户 retry。
- Tauri 不自动创建第二个 Agent Server，也不执行 background restart loop。

## 7. Readiness 与公开 contract

### 7.1 Readiness

Tauri 只在以下检查全部成立时返回 `ready`：

1. CLI child 尚未退出。
2. `GET /ok` 返回 JSON 且 `ok` 为 `true`，符合 LangGraph 官方 health check contract。

`agent` 是 `langgraph.json` 中的 graph ID，Frontend 将它作为 LangGraph SDK 的 `assistantId` 使用；LangGraph Agent Server 的 `GET /assistants/{assistant_id}` 管理 API 要求 UUID assistant ID，因此 `GET /assistants/agent` 会返回 422，不能作为本地开发态 readiness probe。readiness 不执行 graph/model run，不创建 assistant，也不静默 adoption 外部服务。

Readiness deadline 固定为 30 秒。超时后必须先终止本次 process tree，再发布 `failed/readinessTimeout`；不得留下未知后台进程。

### 7.2 Public IPC

唯一公开 application command：

```text
start_agent_server
get_agent_server_status
```

唯一公开 lifecycle event：

```text
opendesign://agent-server-lifecycle
```

删除：

```text
stop_agent_server
Frontend lifecycle client stop()
所有 MCP/plugin/Provider commands
```

连接 DTO：

```json
{
  "agentServerUrl": "http://127.0.0.1:<actual-port>",
  "assistantId": "agent"
}
```

Frontend 必须继续对 command response 和 event payload 做 exact-key runtime validation，只接受安全 loopback HTTP URL 和合法 assistant ID。

`get_agent_server_status` 的 response 与 lifecycle event 使用同一个 snapshot union：

```ts
type AgentServerLifecycleSnapshot =
  | { phase: "stopped" }
  | { phase: "starting" }
  | { phase: "waitingForReadiness" }
  | { phase: "ready"; connection: AgentServerConnection }
  | { phase: "failed"; error: AgentServerPublicError };
```

`start_agent_server` 成功时返回 `AgentServerConnection`，失败时返回 `AgentServerPublicError`。所有 object 都拒绝额外 key；event 不增加另一套 envelope、timestamp 或 duplicated diagnostics。

### 7.3 Error contract

公开 category：

| Category | 条件 |
| --- | --- |
| `developmentEnvironmentUnavailable` | `uv`、Agent Server 目录或 `langgraph.json` 不可用 |
| `portAllocationFailed` | 无法取得可用 loopback 端口 |
| `spawnFailed` | 无法创建 CLI process |
| `readinessTimeout` | child 存活但未在 deadline 内通过 readiness |
| `serverExited` | child 在启动期间或 ready 后意外退出 |

公开 error 只包含稳定 `category` 与 `retryable`：

```ts
type AgentServerPublicError = {
  category: AgentServerErrorCategory;
  retryable: boolean;
};
```

Retry policy 固定为：

| Category | `retryable` | Frontend 行为 |
| --- | --- | --- |
| `developmentEnvironmentUnavailable` | `false` | 显示开发环境配置提示，不显示 retry；用户修复环境后重新启动 Desktop |
| `portAllocationFailed` | `true` | 显示安全错误并允许 retry |
| `spawnFailed` | `true` | 显示安全错误并允许 retry |
| `readinessTimeout` | `true` | 显示安全错误并允许 retry |
| `serverExited` | `true` | 显示 Agent Server 已退出并允许 retry |

Frontend 根据 category 映射中文文案；Rust 不拥有 UI copy。未知 category 或 malformed payload 由 Frontend 映射为本地 contract error，不显示 Rust diagnostics。

不得通过 IPC 暴露 raw command、cwd、local path、environment、credential、control token、stdout、stderr 或 traceback。退出阶段的 shutdown error 只进入开发终端，不再定义公开 `shutdownFailed` category。

## 8. Process、日志与退出清理

### 8.1 Process tree

- Windows 上使用 Job Object 将 CLI 主进程及其 hot-reload descendants 纳入同一 process tree。
- Job Object error 文案使用 Agent Server/general process 术语，不再出现 MCP Provider。
- spawn 后无法建立可靠 process-tree ownership 时，启动失败并立即清理 child；不得在无 ownership guard 的情况下继续报告 `ready`。
- 非 Windows 编译保持最小兼容实现，但 Windows 是当前 runtime verification 主平台。

### 8.2 Development logs

- child stdout/stderr 通过 Rust line reader 输出到启动 Tauri 的终端。
- 每行设置固定最大字节数，避免无界日志行和内存占用。
- Tauri 不维护可查询日志 buffer，不注册日志 IPC，不新增 Desktop 日志面板。
- 输出带 `agent-server` 和 stdout/stderr channel prefix。
- Tauri自己构造的日志不得包含 raw command、environment value、credential 或 secret。
- 对 child output 至少按已知 secret key 名、Authorization/Bearer 形状和超长行做脱敏/截断；Agent Server 同时继续承担不把 secret 写入自身日志的职责。

### 8.3 Exit cleanup

Desktop 收到 Tauri exit event 时：

1. 阻止新的 start operation。
2. 对 owned CLI process 请求 graceful shutdown。
3. 最多等待 2 秒。
4. 超时后结束完整 Job Object/process tree。
5. 将 cleanup failure 写入开发终端，但不无限阻塞 Desktop 退出。

公开 `stop_agent_server` 不参与此过程。

## 9. Tauri application configuration

`tauri.conf.json` 目标值：

```json
{
  "productName": "OpenDesign",
  "identifier": "ai.opendesign.desktop"
}
```

主窗口 title 同步为 `OpenDesign`。

保持：

- `beforeDevCommand: "pnpm run dev"`
- `devUrl: "http://localhost:3000"`
- `beforeBuildCommand: "pnpm run build"`
- `frontendDist: "../out"`
- 当前 frameless window 尺寸和最小尺寸
- `bundle.active: false`
- `core:default` 及当前 Title Bar 实际使用的 minimize、toggle-maximize、close、start-dragging permission

不增加 shell plugin 或 general process permission。React 只能调用注册的两个 application command。

## 10. 完整目标目录

```text
apps/desktop/src-tauri/
├── AGENTS.md
├── build.rs
├── Cargo.lock
├── Cargo.toml
├── tauri.conf.json
├── capabilities/
│   └── default.json
├── gen/
│   └── schemas/
│       ├── acl-manifests.json
│       ├── capabilities.json
│       ├── desktop-schema.json
│       └── windows-schema.json
├── icons/
│   └── icon.ico
├── src/
│   ├── main.rs
│   ├── lib.rs
│   └── agent_server/
│       ├── mod.rs
│       ├── commands.rs
│       ├── lifecycle.rs
│       ├── launcher.rs
│       ├── port.rs
│       ├── process_tree.rs
│       ├── readiness.rs
│       └── types.rs
└── tests/
    ├── agent_server_commands.rs
    ├── agent_server_launcher.rs
    ├── agent_server_lifecycle.rs
    ├── agent_server_readiness.rs
    └── minimal_ipc_surface.rs
```

职责：

| Module | 唯一职责 |
| --- | --- |
| `commands.rs` | 两个薄 Tauri IPC adapter |
| `types.rs` | connection、snapshot、category 和 safe error DTO |
| `port.rs` | preferred/fallback loopback port selection |
| `launcher.rs` | environment preflight、development command、spawn 和 terminal log wiring |
| `readiness.rs` | LangGraph 官方 `/ok` health validation |
| `process_tree.rs` | Windows Job Object 与 child cleanup |
| `lifecycle.rs` | state machine、generation、operation gate、event 和 exit monitor |
| `lib.rs` | managed state、command registration、window application 和 exit hook |

`gen/schemas` 仍由 Tauri toolchain 生成，不在其中写业务逻辑。

## 11. 删除与迁移边界

### 11.1 删除的 current source

```text
src/commands/mcp_servers.rs

src/domain/mcp_server.rs
src/domain/permission_policy.rs
src/domain/plugin_catalog.rs
src/domain/tool_manifest.rs

src/services/agent_mcp_config.rs
src/services/connector_instance_registry.rs
src/services/health_check.rs
src/services/mcp_server_logs.rs
src/services/mcp_server_runtime.rs
src/services/mcp_server_runtime_registry.rs
src/services/mcp_tool_visibility.rs
src/services/plugin_catalog.rs
src/services/port_allocator.rs
src/services/rfem_runtime.rs
src/services/secret_store.rs
```

在 Agent Server 必需逻辑迁移完成后，同时删除旧的目录 `mod.rs` 和空目录：

```text
src/commands/
src/domain/
src/infrastructure/
src/services/
```

### 11.2 迁移后删除的 mixed/current source

| Current file | 处理 |
| --- | --- |
| `src/commands/agent_server.rs` | contract 迁入 `agent_server/commands.rs` |
| `src/domain/agent_server.rs` | DTO/error 迁入 `agent_server/types.rs` |
| `src/infrastructure/agent_server_launcher_config.rs` | 删除 dotenv/config loader；保留的 preflight/command 进入 `launcher.rs` |
| `src/services/agent_server_lifecycle.rs` | 按 lifecycle/launcher/port/readiness 拆分 |
| `src/services/process_tree.rs` | 泛化错误术语后迁入 `agent_server/process_tree.rs` |
| `src/services/process_supervisor.rs` | Agent cwd helper 迁入 launcher，其余 MCP/Provider process helper 删除 |

### 11.3 删除或替换的 tests

删除：

```text
tests/connector_control_plane_tests.rs
tests/mcp_command_tests.rs
tests/mcp_server_logs_tests.rs
tests/mcp_server_runtime_tests.rs
tests/mcp_tool_visibility_tests.rs
tests/plugin_catalog_tests.rs
tests/rfem_runtime_tests.rs
```

替换：

| Current test | Target test |
| --- | --- |
| `agent_server_command_tests.rs` | `agent_server_commands.rs` |
| `agent_server_config_tests.rs` | `agent_server_launcher.rs` |
| `agent_server_lifecycle_tests.rs` 与 lifecycle inline tests | `agent_server_lifecycle.rs`、`agent_server_readiness.rs` 与就近 unit tests |
| `legacy_desktop_surface_removed_tests.rs` | `minimal_ipc_surface.rs` |

### 11.4 Frontend contract cleanup

更新：

```text
apps/desktop/src/lib/agent-server/agent-server-contract.ts
apps/desktop/src/lib/agent-server/agent-server-lifecycle.ts
apps/desktop/src/hooks/use-agent-server-lifecycle.ts
对应 __tests__
```

删除 `stop()` contract/implementation，并让 Frontend error message 由稳定 category 映射。`ConversationPage`、`MyAssistant` 和 `useStreamRuntime` 的责任关系不变。

### 11.5 Cargo dependency cleanup

- 删除确定只服务于旧 launcher/MCP control plane 的 `dotenvy`、`chrono` 和 `getrandom`。
- `anyhow` 只有在新的 generic process-tree internal error 仍实际使用时才保留；若统一到 scoped internal error，则删除。
- `tempfile` 若只被测试使用，移动到 `[dev-dependencies]`；没有使用则删除。
- `serde`、`serde_json`、`tauri`、`thiserror`、`tokio` 与 Windows Job Object 所需 `windows-sys` 按目标实现保留，并在 compiler evidence 下收窄 feature。
- 只通过 Cargo 正常更新 `Cargo.lock`，不手工编辑 lockfile。

## 12. 测试设计

### 12.1 Rust tests

`agent_server_commands.rs`：

- command registration 只含 `start_agent_server` 与 `get_agent_server_status`；
- safe DTO 使用 camelCase；
- response/error 不暴露 path、command、environment 或 diagnostics；
- 不存在 `stop_agent_server` 和 MCP/plugin command。

`agent_server_launcher.rs`：

- fixed cwd、host、assistant ID 和 30 秒 readiness timeout；
- command 使用 `uv run langgraph dev`、显式 config/host/selected port、`--no-browser`；
- command 不含 `--no-reload`；
- 缺少 `uv`、project directory 或 `langgraph.json` 时返回 `developmentEnvironmentUnavailable`；
- terminal log sanitization/truncation。

`agent_server_readiness.rs`：

- `/ok` 成功才 ready；
- invalid JSON、错误 status、错误 health body、timeout 和 early exit；
- 只访问选定的 loopback address。

`agent_server_lifecycle.rs`：

- stopped → starting → waiting → ready；
- spawn failure、readiness timeout、unexpected exit、retry；
- concurrent start、Strict Mode style duplicate start、generation isolation；
- port 2024 available、occupied fallback、bind race bounded retry；
- 不 adoption 外部 Agent Server；
- graceful/forced shutdown 和 Windows descendant cleanup；
- hot-reload child 变化不被误判为 CLI 主进程退出。

`minimal_ipc_surface.rs`：

- 旧 MCP/RFEM/plugin symbol 和 command 不再出现；
- Frontend 不能获得 general shell/process permission；
- app config 仍只允许当前 Window Controls 所需 capability。

### 12.2 Frontend tests

- mount 后先 subscribe，再 `getStatus`；
- `stopped` 时调用一次 `start`；
- `starting`/`waitingForReadiness` 不创建第二次 start；
- `ready` 后才渲染 `MyAssistant`；
- failed 状态显示 category 对应中文 message；
- retry 只由用户触发且并发去重；
- lifecycle response/event 继续 exact-key validation；
- contract 不再包含 `stop()`。

### 12.3 Verification commands

在 `apps/desktop/src-tauri`：

```powershell
cargo fmt --check
cargo clippy --all-targets -- -D warnings
cargo test
cargo check
```

在 `apps/desktop`：

```powershell
pnpm run format:check
pnpm run lint
pnpm run typecheck
pnpm test
pnpm run build
```

在仓库根：

```powershell
pwsh -NoProfile -File scripts/check-docs.ps1
git diff --check
graphify update .
```

实施后还必须实际运行 `pnpm run tauri dev` smoke，确认窗口加载、动态连接、终端日志、ready 状态和关闭后的 process cleanup。若环境、端口或 WebView 阻止该检查，必须如实记录为未验证，不得用 unit test 或 Next browser E2E 替代。

## 13. 文档迁移

### 13.1 Current-state 与 instruction docs

以下文件必须更新为同一条当前事实：目标完成后，Tauri 当前只管理 `apps/backend/agent-server`，不管理 `apps/backend/mcp-providers`：

```text
AGENTS.md
apps/desktop/AGENTS.md
apps/desktop/src-tauri/AGENTS.md
apps/desktop/docs/architecture.md
apps/desktop/docs/tauri-engineering.md
docs/architecture/overview.md
docs/status.md
docs/development/setup.md
docs/development/testing.md
docs/development/troubleshooting.md
```

同步移除：

- 当前 Tauri 已拥有 Provider lifecycle、control token 或 MCP config writer 的主张；
- 通用 `commands/domain/services/infrastructure` 目录规范；
- Tauri launcher `.env` 说明；
- Agent Server 固定连接 `2024` 的假设；
- `--no-reload` 示例；
- 已删除 MCP tests 的命令、数量和已知 failure；
- production sidecar 已实现的任何暗示。

`docs/status.md` 中的 test count 只按本次实际运行结果更新。

### 13.2 Target architecture

`docs/architecture/target-architecture.md` 继续保留未来可能由 Tauri 管理 Provider lifecycle 和 validated MCP connection write 的方向，但必须紧邻注明：

> 这是目标职责，当前已暂缓且未实现；当前 Tauri 只管理开发态 Agent Server。

这样既不把暂缓写成永久取消，也不把 target 当作当前能力。

### 13.3 ADR

`docs/architecture/adr/0002-use-runtime-mcp-discovery-and-provider-owned-schemas.md` 保持 `Accepted`，不改写历史 Context，不标记 Superseded。追加日期明确的 implementation-status note：

> 2026-09-03：Desktop Provider lifecycle 和 MCP config writer 暂缓；当前 Tauri 仅管理 Agent Server。Runtime MCP discovery 与 Provider schema ownership 的长期决策仍有效。

`0001` 的 runtime boundary 若仍准确则不重写；只在存在当前实现误述时追加同类状态说明。

### 13.4 Historical frontend Spec

`docs/superpowers/specs/2026-09-03-desktop-nextjs-app-router-structure-design.md` 中嵌入的旧 `src-tauri` 树是当时的边界快照。只增加说明，指出其 `src-tauri` 部分已被本文取代；不重写已经批准的 Next.js Frontend 决策。

## 14. Acceptance criteria

只有以下条件全部满足，实施才可称为完成：

1. `src-tauri` 与本文完整目标树一致，没有保留空 layer directory 或未使用 compatibility wrapper。
2. Tauri 注册的 application command 只有 `start_agent_server` 和 `get_agent_server_status`。
3. Frontend 没有 `stop()` contract，也没有 MCP/plugin Tauri invoke。
4. Tauri 不读取自己的 launcher `.env`，不读取 Agent Server secret。
5. Launcher 使用 hot-reload `langgraph dev`，不含 `--no-reload`。
6. Tauri 首选 2024、冲突时使用其他空闲端口，并把实际 URL 交给 Frontend。
7. 端口上已有服务不会被 adoption 或 stop。
8. Agent Server 只有在 CLI child 存活且通过官方 `/ok` health contract 后才进入 `ready`。
9. 意外退出不会自动重启；用户 retry 可恢复。
10. Desktop 退出时清理 Tauri-owned process tree。
11. 技术日志只在开发终端出现；IPC error 不泄露敏感 boundary data。
12. MCP/RFEM/plugin/control-plane source、tests 和 dependencies 已从 Tauri 删除；backend Provider package 保留。
13. Tauri 名称为 `OpenDesign`，identifier 为 `ai.opendesign.desktop`。
14. focused/full Rust、Frontend、docs 和 diff checks 实际通过，或任何 external smoke 限制被明确记录。
15. current docs、target docs、ADR implementation note 和 historical Spec cross-reference 已同步。
16. 代码修改后 Graphify incremental graph 已更新。

## 15. 被拒绝的方案

### 15.1 保留 generic MCP/plugin control plane

拒绝原因：当前 Frontend 无消费者、实现硬编码 RFEM 细节、包含 tool visibility 和 development token 等错误 owner，而且与本轮 Agent-only 范围冲突。未来 Provider lifecycle 应依据真实产品入口重新设计。

### 15.2 永久移除 Tauri 的未来 Provider ownership

拒绝原因：用户确认只是本轮暂缓。永久外部管理会改变目标架构、安装体验和 ADR，需要独立产品决策。

### 15.3 本轮实现 production sidecar

拒绝原因：用户确认只支持仓库开发态。sidecar 需要独立 packaging、resource、installer 和 update 设计。

### 15.4 Tauri 初始化时抢先启动 Agent Server

拒绝原因：已确认由页面 bootstrap 先订阅/查询再调用 `start_agent_server`，这样 UI 可以表达 loading、failure 和 retry；process ownership 仍属于 Tauri。

### 15.5 固定端口失败或自动 adoption

拒绝原因：当前 LangGraph CLI 支持其他端口，Frontend 也可消费实际 URL；自动 fallback 更适合开发态。`GET /assistants/{assistant_id}` 要求 UUID，不能用 graph ID `agent` 做 identity probe；本轮通过保留端口、固定启动 child、loopback 限制和不 adoption 外部服务来界定 ownership。

### 15.6 禁用 hot reload

拒绝原因：本轮明确是开发态，用户确认采用 `langgraph dev` 默认 hot reload。Tauri 已拥有完整 process-tree cleanup，可管理 watcher descendants。

### 15.7 自动重启、日志 UI 和公开 stop command

拒绝原因：这些能力会扩大 state、IPC 和 UI surface。开发错误应在终端可见，恢复由用户显式 retry；应用退出的内部 cleanup 已满足当前停止需求。

## 16. 风险与缓解

| 风险 | 缓解 |
| --- | --- |
| 选定端口在 spawn 前被抢占 | bounded reselect/retry 一次，失败后清理 process tree |
| hot reload 暂时中断 stream | 不误判 CLI 主进程；由 connection 层显示 transient failure |
| `uv` 或依赖缺失 | preflight + `developmentEnvironmentUnavailable` + setup 文档 |
| child log 泄露敏感数据 | no IPC/no buffer、line cap、known-secret redaction、Agent Server logging discipline |
| 删除 Tauri Provider control plane 后文档仍称已接通 | current docs 全量扫描、ADR status note、docs checker |
| 旧 Frontend Spec 展示过时 Tauri tree | 增加被本文 supersede 的明确 cross-reference |
| dirty worktree 中误伤用户改动 | 实施前后检查 status/diff，只操作计划内文件 |

本文没有未决实现问题。进入实施前，用户必须先审阅本文；随后再单独生成 implementation plan。
