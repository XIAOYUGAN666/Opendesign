# Desktop Tauri Agent Server Development Host Cleanup Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 将 `apps/desktop/src-tauri` 收敛为只管理开发态 Agent Server 的最小 Tauri Core，保留安全、可验证的 Frontend 连接链路，并删除当前未接通的 MCP Provider/RFEM/plugin control plane 及其依赖、测试和过时说明。

**Architecture:** 新的 Rust source 按单一 feature 收敛到 `src/agent_server/`：`types` 定义 IPC DTO，`port` 分配 loopback 端口，`launcher` 固定启动 `uv run langgraph dev` 并输出安全终端日志，`readiness` 验证 LangGraph 官方 `/ok` health contract，`process_tree` 管理 Windows Job Object，`lifecycle` 拥有 generation、并发启动、exit monitor 和内部退出清理。Next.js Frontend 继续通过集中 typed client 和 lifecycle hook 调用两个 Tauri command，获得实际 URL 后由 `MyAssistant` 直接连接 Agent Server；聊天 stream 不经过 Tauri。

**Tech Stack:** Tauri 2、Rust 2021、Tokio、serde/serde_json、thiserror、Windows Job Objects、Next.js 16 App Router static export、React 19、TypeScript 6、pnpm 11、Jest/Testing Library、LangGraph CLI 0.4.30 / Agent Server API 0.10.0。

**Spec:** [`../specs/2026-09-03-desktop-tauri-agent-server-development-host-design.md`](../specs/2026-09-03-desktop-tauri-agent-server-development-host-design.md)

> **执行记录（2026-09-04）：** 已按本计划在当前分支直接实施，未使用子智能体；所有 commit checkpoint 均因未获得提交授权而跳过。最终验证结果以实际命令输出和 `docs/status.md` 为准。

## Global Constraints

- 每次实施前重新读取仓库根、`apps/desktop`、`apps/desktop/src-tauri` 和 `apps/desktop/src` 的适用 `AGENTS.md`；规则变化时以最新文件为准。
- 当前 source、configuration 和新近执行的 test 高于本计划。若事实与计划不一致，先停止并修订已批准 Spec 与本计划，不得静默改变产品边界。
- 实施会话开始时执行 `git status --short` 和 `git diff --cached --name-only`。所有已有 tracked/untracked change 都属于用户；不得 reset、restore、覆盖、格式化、stage 或 commit 无关文件。
- 每个任务只用 `apply_patch` 修改或删除计划列出的文件。Cargo、rustfmt、Prettier 和 Graphify 产生的机械更新除外，但仍须逐项审查 diff。
- 全程使用 pnpm；不得运行 npm 或 npx，不得创建 `package-lock.json` 或 `node_modules/.package-lock.json`。
- 当前只支持仓库开发态 Agent Server。不得增加 production sidecar、installer、Tauri shell plugin、general process permission、autostart、updater、tray 或 single-instance。
- Tauri 不读取 `apps/desktop/src-tauri/.env`，也不读取、复制或记录 Agent Server `.env`、model credential、LangSmith credential 或 Provider secret。
- Agent Server command 固定为 `uv run langgraph dev --config langgraph.json --no-browser --host 127.0.0.1 --port <selected-port>`；不得传 `--no-reload`，不得运行隐式 `uv sync`。
- Agent Server host 固定 `127.0.0.1`，LangGraph graph/assistant ID 固定 `agent`，readiness deadline 固定 30 秒，退出 graceful deadline 固定 2 秒，首选端口固定 2024。
- Tauri 不 adoption、复用或停止已经占用端口的外部服务。第一次 launch attempt 检测到意外 responder 时必须先清理自己的 process tree，再改用新的 ephemeral port，整个 generation 最多两次 attempt。
- Tauri 初始化不自动启动 Agent Server。Conversation page 必须先 subscribe，再 get status；只有 `stopped` 才调用 `start_agent_server`。
- 公开 application command 只有 `start_agent_server` 和 `get_agent_server_status`；唯一 lifecycle event 是 `opendesign://agent-server-lifecycle`。不得保留公开 stop/restart/log/MCP/plugin command。
- 公开 error object 只有 `category` 与 `retryable`，不得包含 `message`、raw command、cwd、path、environment、stdout/stderr、traceback、credential 或 control token。中文 UI copy 只由 Frontend category map 拥有。
- `developmentEnvironmentUnavailable` 为 non-retryable；`portAllocationFailed`、`spawnFailed`、`readinessTimeout` 与 `serverExited` 为 retryable。Frontend 自己的 malformed-boundary error 使用 wire allowlist 之外的 `contractViolation`，不得让 Rust 发送该 category。
- Agent Server stdout/stderr 只进入 `pnpm run tauri dev` 所在终端；每行最多保留 4096 bytes 的 child payload（固定 `[agent-server][stdout|stderr]` prefix 不计入该上限），包含已知 secret key、Authorization/Bearer、password 或 token 形状的整行替换为 `[REDACTED]`。不得建立日志 buffer、IPC 或 Desktop log UI。
- Windows 是 runtime verification 主平台。Windows child 及 hot-reload descendants 必须进入 kill-on-close Job Object；非 Windows 只要求编译和最小 process cleanup 行为。
- Frontend 继续使用 Next static export、现有 assistant-ui LangGraph runtime 和 browser-only E2E seam；不得启动 Next Node server，不得让 Tauri 代理 LangGraph stream。
- `apps/backend/mcp-providers/**` 和 `apps/backend/agent-server/**` 的业务实现不在本计划修改范围内。Provider lifecycle 只是暂缓，不是永久从目标架构删除。
- 每项行为先写失败测试，再写最小实现，再运行 focused test。纯删除、Cargo lock 更新和文档同步使用明确的 pre-change audit 作为红灯证据。
- 下文 commit checkpoint 只在实施会话已获得提交授权时执行；否则跳过 commit 命令，但不能跳过测试、diff 审查或任务边界。每次 commit 前只 stage 当前任务列出的路径。

## Official Contracts Used by This Plan

- [Tauri Project Structure](https://v2.tauri.app/start/project-structure/)
- [Tauri + Next.js](https://v2.tauri.app/start/frontend/nextjs/)
- [LangGraph CLI](https://docs.langchain.com/langsmith/cli)
- [Run a local Agent Server](https://docs.langchain.com/oss/python/langgraph/local-server)

`langgraph dev` 是 hot-reload development server；`langgraph.json` 自己声明 graph 与 `.env`。本计划不将 `langgraph build`、`langgraph up` 或 deployment command 混入 Desktop lifecycle。

## Final Source Ownership Map

```text
apps/desktop/src-tauri/
├── AGENTS.md
├── build.rs
├── Cargo.lock
├── Cargo.toml
├── tauri.conf.json
├── capabilities/
│   └── default.json
├── gen/schemas/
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

apps/desktop/src/
├── app/(chat)/(conversation)/
│   ├── page.tsx
│   └── __tests__/page.test.tsx
├── hooks/
│   ├── use-agent-server-lifecycle.ts
│   └── __tests__/use-agent-server-lifecycle.test.tsx
└── lib/agent-server/
    ├── agent-server-contract.ts
    ├── agent-server-lifecycle.ts
    ├── e2e-agent-server-lifecycle.ts
    └── __tests__/
        ├── agent-server-lifecycle.test.ts
        ├── agent-server-lifecycle-selection.test.ts
        └── e2e-agent-server-lifecycle.test.ts
```

The five Rust responsibilities remain one feature module. `lib.rs` is the composition root; no compatibility wrapper re-creates the removed `commands/domain/infrastructure/services` layers.

---

### Task 1: Define the Safe Rust Lifecycle Contract

**Files:**

- Create: `apps/desktop/src-tauri/src/agent_server/mod.rs`
- Create: `apps/desktop/src-tauri/src/agent_server/types.rs`
- Create: `apps/desktop/src-tauri/tests/agent_server_commands.rs`
- Modify: `apps/desktop/src-tauri/src/lib.rs:1-4`

**Interfaces:**

- Produces `AgentServerConnection { agent_server_url, assistant_id }` serialized as `agentServerUrl` and `assistantId`.
- Produces `AgentServerErrorCategory::{DevelopmentEnvironmentUnavailable, PortAllocationFailed, SpawnFailed, ReadinessTimeout, ServerExited}` serialized with camelCase.
- Produces `AgentServerPublicError { category, retryable }`; it has no public message or diagnostic field.
- Produces the tagged `AgentServerLifecycleSnapshot::{Stopped, Starting, WaitingForReadiness, Ready, Failed}` union.
- Produces crate-private `AgentServerInternalError` variants for detailed terminal diagnostics; conversion to public errors discards sources and paths.
- Later tasks consume `AgentServerConnection::loopback(port)`, `AgentServerPublicError::for_category(category)` and `AgentServerInternalError::to_public_error()`.

- [ ] **Step 1: Add the failing serialization contract tests.**

Create `tests/agent_server_commands.rs` with tests that require the new module and exact JSON:

```rust
use opendesign_desktop_host::agent_server::{
    AgentServerConnection, AgentServerErrorCategory, AgentServerLifecycleSnapshot,
    AgentServerPublicError,
};
use serde_json::json;

#[test]
fn lifecycle_values_use_the_exact_safe_camel_case_contract() {
    let ready = AgentServerLifecycleSnapshot::Ready {
        connection: AgentServerConnection::loopback(8123),
    };
    assert_eq!(
        serde_json::to_value(ready).expect("serialize ready"),
        json!({
            "phase": "ready",
            "connection": {
                "agentServerUrl": "http://127.0.0.1:8123",
                "assistantId": "agent"
            }
        })
    );
}

#[test]
fn public_errors_have_only_category_and_retryable() {
    let cases = [
        (AgentServerErrorCategory::DevelopmentEnvironmentUnavailable, false),
        (AgentServerErrorCategory::PortAllocationFailed, true),
        (AgentServerErrorCategory::SpawnFailed, true),
        (AgentServerErrorCategory::ReadinessTimeout, true),
        (AgentServerErrorCategory::ServerExited, true),
    ];
    for (category, retryable) in cases {
        let value = serde_json::to_value(AgentServerPublicError::for_category(category))
            .expect("serialize public error");
        assert_eq!(value.as_object().expect("error object").len(), 2);
        assert_eq!(value["retryable"], retryable);
        assert!(value.get("message").is_none());
    }
}
```

- [ ] **Step 2: Run the focused test and verify the contract is absent.**

Run from `apps/desktop/src-tauri`:

```powershell
cargo test --test agent_server_commands
```

Expected: FAIL because `opendesign_desktop_host::agent_server` and the new types do not exist.

- [ ] **Step 3: Create `agent_server/types.rs` and expose only the target DTOs.**

Implement the public shape and fixed values:

```rust
use std::io;

use serde::Serialize;

pub const AGENT_SERVER_HOST: &str = "127.0.0.1";
pub const AGENT_SERVER_ASSISTANT_ID: &str = "agent";
pub const PREFERRED_AGENT_SERVER_PORT: u16 = 2024;

#[derive(Debug, Clone, Serialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase")]
pub struct AgentServerConnection {
    pub agent_server_url: String,
    pub assistant_id: String,
}

impl AgentServerConnection {
    pub fn loopback(port: u16) -> Self {
        Self {
            agent_server_url: format!("http://{AGENT_SERVER_HOST}:{port}"),
            assistant_id: AGENT_SERVER_ASSISTANT_ID.to_string(),
        }
    }
}

#[derive(Debug, Clone, Copy, Serialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase")]
pub enum AgentServerErrorCategory {
    DevelopmentEnvironmentUnavailable,
    PortAllocationFailed,
    SpawnFailed,
    ReadinessTimeout,
    ServerExited,
}

#[derive(Debug, Clone, Serialize, thiserror::Error, PartialEq, Eq)]
#[serde(rename_all = "camelCase")]
#[error("Agent Server lifecycle failed")]
pub struct AgentServerPublicError {
    pub category: AgentServerErrorCategory,
    pub retryable: bool,
}

impl AgentServerPublicError {
    pub fn for_category(category: AgentServerErrorCategory) -> Self {
        Self {
            retryable: !matches!(
                category,
                AgentServerErrorCategory::DevelopmentEnvironmentUnavailable
            ),
            category,
        }
    }
}

#[derive(Debug, Clone, Serialize, PartialEq, Eq)]
#[serde(tag = "phase", rename_all = "camelCase")]
pub enum AgentServerLifecycleSnapshot {
    Stopped,
    Starting,
    WaitingForReadiness,
    Ready { connection: AgentServerConnection },
    Failed { error: AgentServerPublicError },
}
```

Add a crate-private `AgentServerInternalError` using `thiserror` with exactly these variants and mappings:

```rust
#[derive(Debug, thiserror::Error)]
pub(crate) enum AgentServerInternalError {
    #[error("development environment unavailable: {0}")]
    DevelopmentEnvironment(&'static str),
    #[error("loopback port allocation failed: {0}")]
    PortAllocation(#[source] io::Error),
    #[error("Agent Server spawn failed: {0}")]
    Spawn(#[source] io::Error),
    #[error("Agent Server process supervision failed: {0}")]
    Process(#[source] io::Error),
    #[error("Agent Server shutdown failed: {0}")]
    Shutdown(#[source] io::Error),
}

impl AgentServerInternalError {
    pub(crate) fn to_public_error(&self) -> AgentServerPublicError {
        let category = match self {
            Self::DevelopmentEnvironment(_) => {
                AgentServerErrorCategory::DevelopmentEnvironmentUnavailable
            }
            Self::PortAllocation(_) => AgentServerErrorCategory::PortAllocationFailed,
            Self::Spawn(_) => AgentServerErrorCategory::SpawnFailed,
            Self::Process(_) | Self::Shutdown(_) => AgentServerErrorCategory::ServerExited,
        };
        AgentServerPublicError::for_category(category)
    }
}
```

Create `agent_server/mod.rs` with `mod types;` and public re-exports for the four DTO types. Add `pub mod agent_server;` to `src/lib.rs` while leaving the old modules registered until Task 6.

- [ ] **Step 4: Run focused tests and formatting.**

```powershell
cargo test --test agent_server_commands
cargo fmt --check
cargo check
```

Expected: all three commands PASS. Inspect serialized JSON once with `cargo test --test agent_server_commands -- --nocapture`; it must contain neither `message` nor an internal error string.

- [ ] **Step 5: Review and commit the contract task.**

```powershell
git diff -- apps/desktop/src-tauri/src/lib.rs apps/desktop/src-tauri/src/agent_server apps/desktop/src-tauri/tests/agent_server_commands.rs
git diff --check
git add -- apps/desktop/src-tauri/src/lib.rs apps/desktop/src-tauri/src/agent_server/mod.rs apps/desktop/src-tauri/src/agent_server/types.rs apps/desktop/src-tauri/tests/agent_server_commands.rs
git commit -m "refactor(tauri): define agent server lifecycle contract"
```

### Task 2: Add Loopback Port Allocation and Process-Tree Ownership

**Files:**

- Create: `apps/desktop/src-tauri/src/agent_server/port.rs`
- Create: `apps/desktop/src-tauri/src/agent_server/process_tree.rs`
- Modify: `apps/desktop/src-tauri/src/agent_server/mod.rs`

**Interfaces:**

- Produces crate-private `AgentServerPortAllocator::reserve(preferred)` and its production `LoopbackPortAllocator` implementation:

```rust
pub(crate) trait AgentServerPortAllocator: Send + Sync + 'static {
    fn reserve(
        &self,
        preferred: Option<u16>,
    ) -> Result<ReservedPort, AgentServerInternalError>;
}
```
- `ReservedPort` owns a bound `std::net::TcpListener` until `release()` returns its `SocketAddr`, minimizing the allocation-to-spawn race.
- First attempt passes `Some(2024)`; a retry passes `None` and therefore asks the OS for an ephemeral port.
- Produces `ProcessTreeGuard::attach(pid: u32) -> io::Result<ProcessTreeGuard>`; dropping the Windows guard kills the complete job.
- Later launcher/lifecycle tasks consume these interfaces; neither type is exposed over IPC.

- [ ] **Step 1: Add red unit tests for preferred and fallback allocation.**

Declare the two new modules in `agent_server/mod.rs`. In `port.rs`, add tests before the implementation:

```rust
#[cfg(test)]
mod tests {
    use std::net::{Ipv4Addr, TcpListener};

    use super::LoopbackPortAllocator;

    #[test]
    fn uses_an_available_preferred_loopback_port() {
        let probe = TcpListener::bind((Ipv4Addr::LOCALHOST, 0)).expect("probe port");
        let preferred = probe.local_addr().expect("probe address").port();
        drop(probe);

        let reservation = LoopbackPortAllocator
            .reserve(Some(preferred))
            .expect("preferred reservation");
        assert_eq!(reservation.address().ip(), Ipv4Addr::LOCALHOST);
        assert_eq!(reservation.address().port(), preferred);
    }

    #[test]
    fn keeps_an_occupied_preferred_port_external() {
        let occupied = TcpListener::bind((Ipv4Addr::LOCALHOST, 0)).expect("occupied port");
        let preferred = occupied.local_addr().expect("occupied address").port();

        let reservation = LoopbackPortAllocator
            .reserve(Some(preferred))
            .expect("fallback reservation");
        assert_ne!(reservation.address().port(), preferred);
        assert_eq!(reservation.address().ip(), Ipv4Addr::LOCALHOST);
    }
}
```

- [ ] **Step 2: Run the port test and verify it fails.**

```powershell
cargo test agent_server::port::tests
```

Expected: FAIL because `LoopbackPortAllocator`, `reserve`, and `ReservedPort` are not defined.

- [ ] **Step 3: Implement reservation without probing or adopting an existing HTTP server.**

Use `TcpListener::bind((Ipv4Addr::LOCALHOST, preferred))`; only `AddrInUse` falls back to `127.0.0.1:0`. Other bind errors become `AgentServerInternalError::PortAllocation`. `ReservedPort::release(self)` must drop the listener and return the selected address; do not make an HTTP request in this module.

```rust
pub(crate) struct ReservedPort {
    listener: TcpListener,
    address: SocketAddr,
}

impl ReservedPort {
    pub(crate) fn address(&self) -> SocketAddr {
        self.address
    }

    pub(crate) fn release(self) -> SocketAddr {
        drop(self.listener);
        self.address
    }
}
```

- [ ] **Step 4: Migrate the Job Object implementation and prove descendant cleanup.**

Move the behavior from `src/services/process_tree.rs` into the new feature module, replacing `anyhow::Result` with `std::io::Result` and replacing every MCP-specific context string with Agent Server/process-tree terminology. Retain `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE`, `CreateJobObjectW`, `SetInformationJobObject`, `OpenProcess` and `AssignProcessToJobObject`.

Add a Windows-only unit test that:

1. starts a hidden PowerShell parent that waits 500 ms, launches a hidden PowerShell `Start-Sleep -Seconds 30` descendant, prints the descendant PID and waits for it;
2. attaches the parent PID to `ProcessTreeGuard` before the 500 ms gate elapses;
3. reads the descendant PID from the parent stdout;
4. drops the guard;
5. polls both PIDs for no more than 5 seconds and asserts both processes have exited;
6. uses a local RAII `ChildCleanup` test helper implementing `Drop` to call `start_kill` on the parent if any assertion fails; do not add a `scopeguard` dependency.

The test command is:

```powershell
cargo test agent_server::process_tree::tests -- --nocapture
```

Expected on Windows: PASS and no remaining helper process. Expected on non-Windows: the compile-only no-op guard test PASS.

- [ ] **Step 5: Run the focused module checks and commit.**

```powershell
cargo test agent_server::port::tests
cargo test agent_server::process_tree::tests -- --nocapture
cargo fmt --check
cargo clippy --lib -- -D warnings
git diff --check
git add -- apps/desktop/src-tauri/src/agent_server/mod.rs apps/desktop/src-tauri/src/agent_server/port.rs apps/desktop/src-tauri/src/agent_server/process_tree.rs
git commit -m "feat(tauri): add loopback port and process ownership"
```

### Task 3: Build the Fixed Development Launcher and Safe Terminal Logs

**Files:**

- Create: `apps/desktop/src-tauri/src/agent_server/launcher.rs`
- Create: `apps/desktop/src-tauri/tests/agent_server_launcher.rs`
- Modify: `apps/desktop/src-tauri/src/agent_server/mod.rs`

**Interfaces:**

- Produces `development_agent_server_command(port: u16) -> AgentServerCommand` with fixed program, args and repository cwd.
- Produces `DevelopmentAgentServerLauncher`, implementing crate-private `AgentServerLauncher` with `preflight()` and `spawn(address)`.
- Produces `AgentServerChild::{pid, has_exited, request_graceful_shutdown, force_shutdown}` for lifecycle tests, smoke evidence and production process ownership.
- Production spawn uses piped stdout/stderr, a Windows process group, `ProcessTreeGuard`, and terminal-only line readers.
- `sanitize_agent_server_log_line(channel, line)` truncates to 4096 bytes at a UTF-8 boundary and replaces a sensitive line with `[REDACTED]`.

Define one shared `pub(crate) type AgentServerFuture<'a, T>` in `agent_server/mod.rs`, then use these exact object-safe seams so lifecycle/readiness fakes do not require another dependency:

```rust
pub(crate) type AgentServerFuture<'a, T> =
    Pin<Box<dyn Future<Output = T> + Send + 'a>>;

pub(crate) trait AgentServerChild: Send + 'static {
    fn pid(&self) -> u32;
    fn has_exited(
        &mut self,
    ) -> AgentServerFuture<'_, Result<bool, AgentServerInternalError>>;
    fn request_graceful_shutdown(
        &mut self,
    ) -> AgentServerFuture<'_, Result<(), AgentServerInternalError>>;
    fn force_shutdown(
        &mut self,
    ) -> AgentServerFuture<'_, Result<(), AgentServerInternalError>>;
}

pub(crate) trait AgentServerLauncher: Send + Sync + 'static {
    fn preflight(
        &self,
    ) -> AgentServerFuture<'_, Result<(), AgentServerInternalError>>;
    fn spawn(
        &self,
        address: SocketAddr,
    ) -> AgentServerFuture<
        '_,
        Result<Box<dyn AgentServerChild>, AgentServerInternalError>,
    >;
}
```

- [ ] **Step 1: Write the failing launcher contract tests.**

Create `tests/agent_server_launcher.rs`:

```rust
use opendesign_desktop_host::agent_server::{
    development_agent_server_command, sanitize_agent_server_log_line,
};

#[test]
fn development_launcher_is_fixed_and_keeps_hot_reload_enabled() {
    let command = development_agent_server_command(8123);
    assert_eq!(command.program, "uv");
    assert_eq!(
        command.args,
        [
            "run", "langgraph", "dev", "--config", "langgraph.json",
            "--no-browser", "--host", "127.0.0.1", "--port", "8123",
        ]
    );
    assert!(!command.args.iter().any(|argument| argument == "--no-reload"));
    assert!(command.cwd.ends_with("apps/backend/agent-server"));
}

#[test]
fn terminal_log_lines_are_bounded_and_sensitive_lines_are_replaced() {
    assert_eq!(
        sanitize_agent_server_log_line("stderr", "Authorization: Bearer abc"),
        "[agent-server][stderr] [REDACTED]"
    );
    let long = "界".repeat(2000);
    assert!(sanitize_agent_server_log_line("stdout", &long).len() <= 4140);
}
```

- [ ] **Step 2: Run the launcher test and verify it fails.**

```powershell
cargo test --test agent_server_launcher
```

Expected: FAIL because the launcher exports are absent.

- [ ] **Step 3: Implement the fixed command and development-environment preflight.**

Build the cwd from `env!("CARGO_MANIFEST_DIR")/../../..` plus `apps/backend/agent-server`; do not accept environment overrides. Put the injectable seam in the private helper `validate_development_environment(project_dir: &Path, uv_program: &OsStr)`; production `preflight()` passes the fixed path and `OsStr::new("uv")`. The helper must:

1. require the resolved Agent Server path to be a directory;
2. require `langgraph.json` to be a readable regular file;
3. execute `uv --version` with stdin/stdout/stderr set to null under a 5-second timeout;
4. map missing executable, timeout, non-zero exit, directory error and config error to `DevelopmentEnvironmentUnavailable` without putting the path in the public DTO.

The command builder must be exactly:

```rust
pub fn development_agent_server_command(port: u16) -> AgentServerCommand {
    AgentServerCommand {
        program: "uv",
        args: [
            "run",
            "langgraph",
            "dev",
            "--config",
            "langgraph.json",
            "--no-browser",
            "--host",
            "127.0.0.1",
            "--port",
            &port.to_string(),
        ]
        .into_iter()
        .map(str::to_string)
        .collect(),
        cwd: default_agent_server_cwd(),
    }
}
```

- [ ] **Step 4: Implement owned spawn, logging and shutdown.**

Spawn only the builder output. On Windows apply `CREATE_NEW_PROCESS_GROUP`; immediately require a PID and attach the Job Object. If attach fails, call `start_kill`, await the child, and return `Spawn`. Hold `ProcessTreeGuard` until the child is confirmed exited or force shutdown completes.

For each piped channel, use `tokio::io::AsyncBufReadExt::fill_buf` plus `consume`, not `lines()` or `read_until()` (both can allocate an unbounded line). Retain at most the first 4096 payload bytes in a fixed-capacity `Vec`; continue consuming and discarding the rest of the physical line until newline. While consuming the entire line, maintain only a rolling suffix as long as the longest marker so a marker split across chunks—or appearing after byte 4096—still marks the whole line sensitive. Match these ASCII markers case-insensitively:

```rust
const SENSITIVE_LOG_MARKERS: [&str; 8] = [
    "authorization",
    "bearer ",
    "api_key",
    "api-key",
    "apikey",
    "password",
    "secret",
    "token",
];
```

Convert only the retained prefix with `String::from_utf8_lossy`, trim it to a valid UTF-8 boundary, and then sanitize. Print only `println!("{safe_line}")` for stdout and `eprintln!("{safe_line}")` for stderr. Do not store a `VecDeque`, channel or queryable buffer. The launcher test must assert the payload after the fixed prefix is at most 4096 bytes, not use a loose whole-line length.

On Windows, graceful shutdown sends `CTRL_BREAK_EVENT` to the child process group; non-Windows uses `start_kill`. `force_shutdown` must terminate the child, await it, and release the Job Object. Internal failures may be printed to the terminal but are converted to the fixed public category by lifecycle.

- [ ] **Step 5: Add private preflight and child-cleanup tests.**

Inside `launcher.rs`, test a missing program name and missing `langgraph.json` through injected test values; neither test may mutate process environment. Test that a fake child whose graceful path does not exit receives one force shutdown after a short test-only deadline.

```powershell
cargo test agent_server::launcher::tests
cargo test --test agent_server_launcher
```

Expected: PASS; test output must not print the fake secret values.

- [ ] **Step 6: Review and commit the launcher task.**

```powershell
cargo fmt --check
cargo clippy --lib --tests -- -D warnings
git diff --check
git add -- apps/desktop/src-tauri/src/agent_server/mod.rs apps/desktop/src-tauri/src/agent_server/launcher.rs apps/desktop/src-tauri/tests/agent_server_launcher.rs
git commit -m "feat(tauri): add development agent server launcher"
```

### Task 4: Isolate LangGraph Readiness Verification

**Files:**

- Create: `apps/desktop/src-tauri/src/agent_server/readiness.rs`
- Create: `apps/desktop/src-tauri/tests/agent_server_readiness.rs`
- Modify: `apps/desktop/src-tauri/src/agent_server/mod.rs`

**Interfaces:**

- Produces `ReadinessObservation::{NotReady, Ready, UnexpectedResponder}`.
- Produces `probe_langgraph_server(address: SocketAddr) -> ReadinessObservation` for black-box integration tests.
- Produces this crate-private seam and `LangGraphReadinessPort` implementation for lifecycle:

```rust
pub(crate) trait AgentServerReadinessPort: Send + Sync + 'static {
    fn probe(
        &self,
        address: SocketAddr,
    ) -> AgentServerFuture<'_, ReadinessObservation>;
}
```
- `Ready` requires the CLI child to be alive and HTTP 200 JSON `{ "ok": true }` from LangGraph's official `/ok` health endpoint. The connection DTO still carries graph/assistant ID `agent` for the SDK run contract; it is not probed through `/assistants/agent` because that management endpoint requires a UUID assistant ID.
- A refused connection, HTTP 404 or HTTP 503 is `NotReady`; HTTP 200 with an invalid `/ok` body is `UnexpectedResponder` and triggers the bounded port-race retry in Task 5.

- [ ] **Step 1: Write failing TCP fixture tests.**

Create a fixture that binds `127.0.0.1:0`, serves one deterministic HTTP response, and records request paths. Add these cases:

```rust
#[test]
fn accepts_the_official_ok_health_check() {
    let server = serve([response(200, r#"{"ok":true}"#)]);
    assert_eq!(probe_langgraph_server(server.address), ReadinessObservation::Ready);
    assert_eq!(server.paths(), ["/ok"]);
}

#[test]
fn rejects_an_invalid_ok_body_as_an_unexpected_responder() {
    let server = serve([response(200, r#"{"ok":false}"#)]);
    assert_eq!(
        probe_langgraph_server(server.address),
        ReadinessObservation::UnexpectedResponder
    );
}
```

Also cover refused connection, invalid JSON and non-200 `/ok`.

- [ ] **Step 2: Run the readiness target and verify it fails.**

```powershell
cargo test --test agent_server_readiness
```

Expected: FAIL because the readiness API does not exist.

- [ ] **Step 3: Implement bounded local HTTP reads and exact health checks.**

Use a 500 ms connect/read/write timeout. Limit each response to 64 KiB with `Read::take`; accept only `HTTP/1.0 200` or `HTTP/1.1 200`, split headers/body once, and parse with `serde_json`. Never follow redirects and never construct a non-loopback address.

The central decision must remain explicit and limited to the official health endpoint:

```text
GET /ok
  unavailable, 404 or 503 -> NotReady
  200 JSON with ok == true -> Ready
  every other response -> UnexpectedResponder
```

Run the blocking probe through `tokio::task::spawn_blocking`; join failure becomes `NotReady`, not a leaked runtime diagnostic.

- [ ] **Step 4: Run the focused checks and commit.**

```powershell
cargo test --test agent_server_readiness
cargo test agent_server::readiness::tests
cargo fmt --check
cargo clippy --lib --tests -- -D warnings
git diff --check
git add -- apps/desktop/src-tauri/src/agent_server/mod.rs apps/desktop/src-tauri/src/agent_server/readiness.rs apps/desktop/src-tauri/tests/agent_server_readiness.rs
git commit -m "feat(tauri): validate agent server readiness"
```

### Task 5: Implement the Generation-Safe Lifecycle and Thin Commands

**Files:**

- Create: `apps/desktop/src-tauri/src/agent_server/lifecycle.rs`
- Create: `apps/desktop/src-tauri/src/agent_server/commands.rs`
- Create: `apps/desktop/src-tauri/tests/agent_server_lifecycle.rs`
- Modify: `apps/desktop/src-tauri/src/agent_server/mod.rs`
- Modify: `apps/desktop/src-tauri/tests/agent_server_commands.rs`

**Interfaces:**

- Produces `AgentServerLifecycleState::new()`, `start(app)`, `snapshot()` and internal `shutdown_for_exit()`.
- `start()` is idempotent: `ready` returns the existing connection; concurrent callers subscribe to one in-flight completion and receive the same generation result, including the same failure.
- `LifecycleInner` contains only snapshot, generation, owned child, optional in-flight completion sender, event sink and `exiting`; no thread/run/checkpoint/message/tool state.
- Produces `start_agent_server` and `get_agent_server_status` Tauri commands plus `AGENT_SERVER_LIFECYCLE_EVENT`.
- Does not produce public stop/restart/log commands.

- [ ] **Step 1: Add red state-machine tests with fake ports.**

In `lifecycle.rs`, define test fakes for the three existing interfaces: port allocator returns reserved addresses, launcher records spawn count and returns a controllable fake child, readiness returns a queue of observations. Add tests for:

```rust
#[tokio::test]
async fn one_owned_process_moves_stopped_starting_waiting_ready() {
    let fixture = Fixture::new()
        .with_ports([8123])
        .with_readiness([ReadinessObservation::NotReady, ReadinessObservation::Ready]);
    let lifecycle = fixture.lifecycle();

    let connection = lifecycle.start(None).await.expect("ready");

    assert_eq!(connection, AgentServerConnection::loopback(8123));
    assert_eq!(fixture.spawn_count().await, 1);
    assert_eq!(
        fixture.phases().await,
        ["stopped", "starting", "waitingForReadiness", "ready"]
    );
}

#[tokio::test]
async fn occupied_preferred_service_is_never_probed_or_stopped() {
    let fixture = Fixture::new()
        .with_external_preferred_port(2024)
        .with_ports([8123])
        .with_readiness([ReadinessObservation::Ready]);
    let lifecycle = fixture.lifecycle();

    lifecycle.start(None).await.expect("ready");

    assert_eq!(fixture.probed_ports().await, [8123]);
    assert_eq!(fixture.external_stop_count().await, 0);
}
```

Also add tests for spawn failure, timeout cleanup, early main-process exit, ready main-process exit, retry from failed, two concurrent successful starts, two concurrent failed starts, stale generation isolation, unexpected responder then one ephemeral retry, second unexpected responder failure, exit cleanup during in-flight start, graceful shutdown, forced shutdown, and hot-reload descendant change while main child remains alive. Both concurrent tests assert one spawn/generation and equal returned results.

- [ ] **Step 2: Run the lifecycle tests and verify compilation fails.**

```powershell
cargo test agent_server::lifecycle::tests
cargo test --test agent_server_lifecycle
```

Expected: FAIL because `LifecycleCore`, state methods and commands are absent.

- [ ] **Step 3: Implement the state machine without the old external-health shortcut.**

Do not copy the current pre-spawn branch that calls `health.is_ready(address)` and returns an external connection. The new start sequence is always:

```text
short state-lock leader election
  -> generation += 1; create in-flight channel; store/emit starting
  -> leader: preflight
  -> reserve preferred/fallback loopback port
  -> release reservation immediately before spawn
  -> own child/process tree; emit waitingForReadiness
  -> poll child main-process status and readiness until the generation's one 30-second deadline
  -> Ready: store actual connection and start exit monitor
  -> UnexpectedResponder on first attempt: reap owned tree, reserve ephemeral, retry once
  -> UnexpectedResponder on second attempt: reap tree, failed/portAllocationFailed
  -> deadline: reap tree, failed/readinessTimeout
  -> main child exit: release tree, failed/serverExited

short state-lock follower path
  -> starting/waiting: subscribe to the existing in-flight watch result
  -> await that exact generation result outside the lock
  -> return the leader's cloned connection/error; never elect a second generation automatically
```

Under the short state mutex, check `inflight` first and choose exactly one of three roles: if it exists, subscribe as a follower regardless of the transitional snapshot; otherwise return the stored connection for `Ready`; otherwise elect a leader for `Stopped`/`Failed`, increment generation, create/store the channel and set `Starting` before releasing the lock. `Starting`/`WaitingForReadiness` without an in-flight sender is an internal invariant failure and must be finalized safely rather than launch another process. The channel is:

```rust
inflight: Option<
    tokio::sync::watch::Sender<
        Option<Result<AgentServerConnection, AgentServerPublicError>>,
    >,
>,
```

Followers call `sender.subscribe()` under the lock, then `wait_for(|result| result.is_some())` outside it. The leader performs preflight, both possible launch attempts and cleanup without holding the state mutex. On every terminal path it first publishes the final snapshot for the matching generation, then sends a cloned `Some(result)` and clears `inflight`. A leader failure therefore cannot cause waiting callers to create a surprise second process. Use one 30-second `Instant` computed before the first launch; the optional second attempt consumes the remaining time rather than resetting the deadline.

After a successful spawn, print only safe ownership evidence such as `[agent-server][lifecycle] started pid={pid} url={url}`. On readiness print a fixed ready line; on exit print PID/category without command, cwd, environment or raw child output. These lines support the Task 9 cleanup smoke without creating another API.

The production constructor is parameterless:

```rust
impl AgentServerLifecycleState {
    pub fn new() -> Self {
        Self {
            core: LifecycleCore::production(),
        }
    }

    pub async fn snapshot(&self) -> AgentServerLifecycleSnapshot {
        self.core.snapshot().await
    }
}
```

Each successful user retry increments generation. An exit monitor captures its generation and may publish `serverExited` only when the stored generation still matches and the snapshot is `Ready`.

- [ ] **Step 4: Implement bounded internal exit cleanup.**

`shutdown_for_exit()` must not wait for a leader. Under the short state lock it sets `exiting = true`, increments generation, closes the event sink, takes the current child, and completes any in-flight watch with retryable `serverExited` so every waiting command is unblocked. It then requests graceful shutdown and waits at most 2 seconds before force shutdown. A start that finishes spawning after exit began observes the stale generation/exiting flag and reaps its own child before returning.

Shutdown error is printed only as:

```rust
eprintln!("[agent-server][shutdown] {error}");
```

It must not construct `shutdownFailed` or emit another lifecycle event while the app is exiting.

- [ ] **Step 5: Add the two thin Tauri command adapters.**

`commands.rs` contains exactly:

```rust
pub const AGENT_SERVER_LIFECYCLE_EVENT: &str =
    "opendesign://agent-server-lifecycle";

#[tauri::command]
pub async fn start_agent_server(
    app: tauri::AppHandle,
    state: tauri::State<'_, AgentServerLifecycleState>,
) -> Result<AgentServerConnection, AgentServerPublicError> {
    state.start(Some(&app)).await
}

#[tauri::command]
pub async fn get_agent_server_status(
    state: tauri::State<'_, AgentServerLifecycleState>,
) -> Result<AgentServerLifecycleSnapshot, AgentServerPublicError> {
    Ok(state.snapshot().await)
}
```

The event payload is the snapshot itself. Do not add an event envelope, timestamp, diagnostic or local path.

- [ ] **Step 6: Run the focused lifecycle and command tests.**

```powershell
cargo test agent_server::lifecycle::tests
cargo test --test agent_server_lifecycle
cargo test --test agent_server_commands
cargo fmt --check
cargo clippy --lib --tests -- -D warnings
```

Expected: PASS. The test for two concurrent starts must report one spawn. The external-port test must report no probe and no stop against 2024.

- [ ] **Step 7: Review and commit the lifecycle task.**

```powershell
git diff -- apps/desktop/src-tauri/src/agent_server apps/desktop/src-tauri/tests/agent_server_commands.rs apps/desktop/src-tauri/tests/agent_server_lifecycle.rs
git diff --check
git add -- apps/desktop/src-tauri/src/agent_server/mod.rs apps/desktop/src-tauri/src/agent_server/lifecycle.rs apps/desktop/src-tauri/src/agent_server/commands.rs apps/desktop/src-tauri/tests/agent_server_commands.rs apps/desktop/src-tauri/tests/agent_server_lifecycle.rs
git commit -m "refactor(tauri): add generation safe agent lifecycle"
```

### Task 6: Switch the Composition Root and Delete the Legacy Control Plane

**Files:**

- Modify: `apps/desktop/src-tauri/src/lib.rs:1-50`
- Modify: `apps/desktop/src-tauri/Cargo.toml:12-32`
- Modify mechanically through Cargo: `apps/desktop/src-tauri/Cargo.lock`
- Modify: `apps/desktop/src-tauri/tauri.conf.json`
- Modify: `apps/desktop/src-tauri/capabilities/default.json`
- Create: `apps/desktop/src-tauri/tests/minimal_ipc_surface.rs`
- Modify: `apps/desktop/src-tauri/tests/agent_server_commands.rs`
- Delete: `apps/desktop/src-tauri/.env.example`
- Delete: `apps/desktop/src-tauri/src/commands/agent_server.rs`
- Delete: `apps/desktop/src-tauri/src/commands/mcp_servers.rs`
- Delete: `apps/desktop/src-tauri/src/commands/mod.rs`
- Delete: `apps/desktop/src-tauri/src/domain/agent_server.rs`
- Delete: `apps/desktop/src-tauri/src/domain/mcp_server.rs`
- Delete: `apps/desktop/src-tauri/src/domain/permission_policy.rs`
- Delete: `apps/desktop/src-tauri/src/domain/plugin_catalog.rs`
- Delete: `apps/desktop/src-tauri/src/domain/tool_manifest.rs`
- Delete: `apps/desktop/src-tauri/src/domain/mod.rs`
- Delete: `apps/desktop/src-tauri/src/infrastructure/agent_server_launcher_config.rs`
- Delete: `apps/desktop/src-tauri/src/infrastructure/mod.rs`
- Delete: `apps/desktop/src-tauri/src/services/agent_mcp_config.rs`
- Delete: `apps/desktop/src-tauri/src/services/agent_server_lifecycle.rs`
- Delete: `apps/desktop/src-tauri/src/services/connector_instance_registry.rs`
- Delete: `apps/desktop/src-tauri/src/services/health_check.rs`
- Delete: `apps/desktop/src-tauri/src/services/mcp_server_logs.rs`
- Delete: `apps/desktop/src-tauri/src/services/mcp_server_runtime.rs`
- Delete: `apps/desktop/src-tauri/src/services/mcp_server_runtime_registry.rs`
- Delete: `apps/desktop/src-tauri/src/services/mcp_tool_visibility.rs`
- Delete: `apps/desktop/src-tauri/src/services/plugin_catalog.rs`
- Delete: `apps/desktop/src-tauri/src/services/port_allocator.rs`
- Delete: `apps/desktop/src-tauri/src/services/process_supervisor.rs`
- Delete: `apps/desktop/src-tauri/src/services/process_tree.rs`
- Delete: `apps/desktop/src-tauri/src/services/rfem_runtime.rs`
- Delete: `apps/desktop/src-tauri/src/services/secret_store.rs`
- Delete: `apps/desktop/src-tauri/src/services/mod.rs`
- Delete: `apps/desktop/src-tauri/tests/agent_server_command_tests.rs`
- Delete: `apps/desktop/src-tauri/tests/agent_server_config_tests.rs`
- Delete: `apps/desktop/src-tauri/tests/agent_server_lifecycle_tests.rs`
- Delete: `apps/desktop/src-tauri/tests/connector_control_plane_tests.rs`
- Delete: `apps/desktop/src-tauri/tests/legacy_desktop_surface_removed_tests.rs`
- Delete: `apps/desktop/src-tauri/tests/mcp_command_tests.rs`
- Delete: `apps/desktop/src-tauri/tests/mcp_server_logs_tests.rs`
- Delete: `apps/desktop/src-tauri/tests/mcp_server_runtime_tests.rs`
- Delete: `apps/desktop/src-tauri/tests/mcp_tool_visibility_tests.rs`
- Delete: `apps/desktop/src-tauri/tests/plugin_catalog_tests.rs`
- Delete: `apps/desktop/src-tauri/tests/rfem_runtime_tests.rs`

**Interfaces:**

- `lib.rs` manages one `AgentServerLifecycleState`, registers two commands and calls internal cleanup only on Tauri exit.
- Tauri app product name/title becomes `OpenDesign`; identifier becomes `ai.opendesign.desktop`.
- Capability permission list stays exactly `core:default` plus minimize, toggle-maximize, close and start-dragging.
- Direct dependencies become serde, serde_json, tauri, thiserror and tokio; Windows retains windows-sys. `tempfile` moves to dev-dependencies for lifecycle/process tests.
- No compatibility module or empty old directory remains.

- [ ] **Step 1: Add the red minimal-surface test before deleting anything.**

`tests/minimal_ipc_surface.rs` must recursively compare Rust source paths against this exact set:

```rust
const ALLOWED_RUST_SOURCE: [&str; 10] = [
    "src/agent_server/commands.rs",
    "src/agent_server/launcher.rs",
    "src/agent_server/lifecycle.rs",
    "src/agent_server/mod.rs",
    "src/agent_server/port.rs",
    "src/agent_server/process_tree.rs",
    "src/agent_server/readiness.rs",
    "src/agent_server/types.rs",
    "src/lib.rs",
    "src/main.rs",
];
```

The same test parses `tauri.conf.json` and `capabilities/default.json` with `serde_json`, and reads `Cargo.toml` as text for exact direct-dependency assertions; do not add a TOML parser only for this test. Normalize recursive source paths to `/` before comparing them with `ALLOWED_RUST_SOURCE`. Assert the new names, exact permission set, absent `.env.example`, absent old direct dependencies, and no source token matching `stop_agent_server`, `mcp_server`, `rfem`, `plugin_catalog`, `control_token`, `dotenvy` or `--no-reload`.

- [ ] **Step 2: Run the surface test and verify it fails on the current cohort.**

```powershell
cargo test --test minimal_ipc_surface
```

Expected: FAIL and name at least the existing `src/commands/mcp_servers.rs`, old tests/config name or `.env.example` as extra surface.

- [ ] **Step 3: Replace `lib.rs` with the minimal composition root.**

Use the new feature module only:

```rust
pub mod agent_server;

use agent_server::{
    commands::{get_agent_server_status, start_agent_server},
    AgentServerLifecycleState,
};
use tauri::Manager;

fn cleanup_agent_server_on_exit(app: &tauri::AppHandle) {
    let lifecycle = app.state::<AgentServerLifecycleState>();
    if let Err(error) = tauri::async_runtime::block_on(lifecycle.shutdown_for_exit()) {
        eprintln!("[agent-server][shutdown] {error}");
    }
}

pub fn run() {
    let app = tauri::Builder::default()
        .manage(AgentServerLifecycleState::new())
        .invoke_handler(tauri::generate_handler![
            start_agent_server,
            get_agent_server_status
        ])
        .build(tauri::generate_context!())
        .expect("failed to build OpenDesign");

    app.run(|app, event| {
        if matches!(event, tauri::RunEvent::Exit) {
            cleanup_agent_server_on_exit(app);
        }
    });
}
```

Keep initialization side-effect free: no `uv`, port bind, HTTP request or secret read before the Frontend command.

- [ ] **Step 4: Delete the complete old source/test cohort with `apply_patch`.**

Delete every path listed in this task. After deletion, verify directories are gone and Provider packages remain:

```powershell
rg --files apps/desktop/src-tauri/src | Sort-Object
rg --files apps/desktop/src-tauri/tests | Sort-Object
Test-Path -LiteralPath 'apps/backend/mcp-providers'
```

Expected: source/test lists exactly match the target tree and the final command prints `True`.

- [ ] **Step 5: Narrow Cargo dependencies and regenerate the lockfile normally.**

Set the dependency sections to:

```toml
[dependencies]
serde = { version = "1", features = ["derive"] }
serde_json = "1"
tauri = { version = "2", features = [] }
thiserror = "1"
tokio = { version = "1", features = ["process", "rt-multi-thread", "macros", "time", "sync", "io-util"] }

[dev-dependencies]
tempfile = "3"

[target.'cfg(windows)'.dependencies]
windows-sys = { version = "0.61", features = [
  "Win32_Foundation",
  "Win32_Security",
  "Win32_System_JobObjects",
  "Win32_System_Threading",
] }
```

Remove direct `anyhow`, `chrono`, `dotenvy`, `getrandom` and Tokio `net`. Run `cargo check` to update `Cargo.lock`; do not edit the lockfile by hand. If Cargo retains one of these crates transitively, record that it is no longer direct rather than deleting another crate's transitive dependency.

- [ ] **Step 6: Update Tauri identity and preserve least privilege.**

Set `productName` and window `title` to `OpenDesign`, capability description exactly to `Default permissions for OpenDesign.`, and `identifier` to `ai.opendesign.desktop`. Preserve `beforeDevCommand`, `devUrl`, `beforeBuildCommand`, `frontendDist`, window dimensions, frameless setting and `bundle.active: false` exactly. Do not add permission entries.

- [ ] **Step 7: Make command registration tests exact and run the full Rust gate.**

Extend `agent_server_commands.rs` to parse the only `tauri::generate_handler!` block and assert:

```rust
assert_eq!(registered, ["start_agent_server", "get_agent_server_status"]);
assert_eq!(source.matches(".manage(AgentServerLifecycleState::new())").count(), 1);
assert!(!source.contains("stop_agent_server"));
```

Then run:

```powershell
cargo fmt --check
cargo clippy --all-targets -- -D warnings
cargo test
cargo check
```

Expected: all commands PASS. The deleted `mcp_command_tests` executable must no longer be built or reported as a known failure.

- [ ] **Step 8: Review the destructive boundary and commit only intended files.**

```powershell
git status --short
git diff --stat -- apps/desktop/src-tauri
git diff -- apps/desktop/src-tauri/Cargo.toml apps/desktop/src-tauri/tauri.conf.json apps/desktop/src-tauri/capabilities/default.json apps/desktop/src-tauri/src/lib.rs
git diff --check
git add -u -- apps/desktop/src-tauri/.env.example apps/desktop/src-tauri/src/commands apps/desktop/src-tauri/src/domain apps/desktop/src-tauri/src/infrastructure apps/desktop/src-tauri/src/services
git add -u -- apps/desktop/src-tauri/tests/agent_server_command_tests.rs apps/desktop/src-tauri/tests/agent_server_config_tests.rs apps/desktop/src-tauri/tests/agent_server_lifecycle_tests.rs apps/desktop/src-tauri/tests/connector_control_plane_tests.rs apps/desktop/src-tauri/tests/legacy_desktop_surface_removed_tests.rs apps/desktop/src-tauri/tests/mcp_command_tests.rs apps/desktop/src-tauri/tests/mcp_server_logs_tests.rs apps/desktop/src-tauri/tests/mcp_server_runtime_tests.rs apps/desktop/src-tauri/tests/mcp_tool_visibility_tests.rs apps/desktop/src-tauri/tests/plugin_catalog_tests.rs apps/desktop/src-tauri/tests/rfem_runtime_tests.rs
git add -- apps/desktop/src-tauri/Cargo.toml apps/desktop/src-tauri/Cargo.lock apps/desktop/src-tauri/tauri.conf.json apps/desktop/src-tauri/capabilities/default.json apps/desktop/src-tauri/src/lib.rs apps/desktop/src-tauri/src/agent_server/commands.rs apps/desktop/src-tauri/src/agent_server/launcher.rs apps/desktop/src-tauri/src/agent_server/lifecycle.rs apps/desktop/src-tauri/src/agent_server/mod.rs apps/desktop/src-tauri/src/agent_server/port.rs apps/desktop/src-tauri/src/agent_server/process_tree.rs apps/desktop/src-tauri/src/agent_server/readiness.rs apps/desktop/src-tauri/src/agent_server/types.rs apps/desktop/src-tauri/tests/agent_server_commands.rs apps/desktop/src-tauri/tests/agent_server_launcher.rs apps/desktop/src-tauri/tests/agent_server_lifecycle.rs apps/desktop/src-tauri/tests/agent_server_readiness.rs apps/desktop/src-tauri/tests/minimal_ipc_surface.rs
git diff --cached --name-status
git commit -m "refactor(tauri): remove legacy provider control plane"
```

The staged name-status list must contain no path under `apps/backend/mcp-providers` and no unrelated Desktop Frontend file.

### Task 7: Narrow the TypeScript IPC and E2E Client Contract

**Files:**

- Modify: `apps/desktop/src/lib/agent-server/agent-server-contract.ts:1-170`
- Modify: `apps/desktop/src/lib/agent-server/agent-server-lifecycle.ts:1-128`
- Modify: `apps/desktop/src/lib/agent-server/e2e-agent-server-lifecycle.ts:1-79`
- Modify: `apps/desktop/src/lib/agent-server/__tests__/agent-server-lifecycle.test.ts:1-137`
- Modify: `apps/desktop/src/lib/agent-server/__tests__/agent-server-lifecycle-selection.test.ts`
- Modify: `apps/desktop/src/lib/agent-server/__tests__/e2e-agent-server-lifecycle.test.ts`

**Interfaces:**

- Wire categories are the same five Rust categories; parser rejects every extra key and every unknown category.
- `AgentServerPublicError` has only `category` and `retryable`.
- Frontend-only `AgentServerClientError` adds `{ category: "contractViolation", retryable: true }`; the wire parser never accepts it from Rust.
- Connection validation accepts only `http://127.0.0.1:<1-65535>` and assistant ID exactly `agent`.
- `AgentServerLifecycleClient` exposes only `start`, `getStatus` and `subscribe`.
- Tauri client invokes only `start_agent_server` and `get_agent_server_status`; E2E client still supplies a validated already-running loopback connection without process ownership.

- [ ] **Step 1: Rewrite tests to the target contract before implementation.**

Change lifecycle test fixtures to:

```ts
const publicError = {
  category: "readinessTimeout" as const,
  retryable: true,
};
```

Assert that `{ ...publicError, message: "Unsafe" }` is rejected, `localhost` is rejected, an assistant ID other than `agent` is rejected, and the client invokes exactly:

```ts
expect(mockTauri.invoke.mock.calls.map(([command]) => command)).toEqual([
  "start_agent_server",
  "get_agent_server_status",
]);
expect("stop" in lifecycle).toBe(false);
```

Update selection/E2E fake clients to omit `stop`. Assert a malformed command error or event becomes `{ category: "contractViolation", retryable: true }` and does not preserve attacker-controlled fields.

- [ ] **Step 2: Run focused Jest and verify the old contract fails.**

Run from `apps/desktop`:

```powershell
pnpm test -- "src/lib/agent-server/__tests__/agent-server-lifecycle.test.ts" "src/lib/agent-server/__tests__/agent-server-lifecycle-selection.test.ts" "src/lib/agent-server/__tests__/e2e-agent-server-lifecycle.test.ts"
```

Expected: FAIL because the parser still requires `message`, accepts `localhost`/other legal IDs, and clients still expose `stop()`.

- [ ] **Step 3: Implement separate wire and local error types.**

Use these exact categories:

```ts
export type AgentServerPublicErrorCategory =
  | "developmentEnvironmentUnavailable"
  | "portAllocationFailed"
  | "spawnFailed"
  | "readinessTimeout"
  | "serverExited";

export type AgentServerPublicError = {
  readonly category: AgentServerPublicErrorCategory;
  readonly retryable: boolean;
};

export type AgentServerContractViolation = {
  readonly category: "contractViolation";
  readonly retryable: true;
};

export type AgentServerClientError =
  | AgentServerPublicError
  | AgentServerContractViolation;
```

Keep `AgentServerLifecycleSnapshot` as the exact wire union whose failed member contains `AgentServerPublicError`. Define the client surface exactly as follows; do not add `contractViolation` to `PUBLIC_ERROR_CATEGORIES`:

```ts
export type AgentServerLifecycleClientSnapshot =
  | Exclude<AgentServerLifecycleSnapshot, { readonly phase: "failed" }>
  | { readonly phase: "failed"; readonly error: AgentServerClientError };

export type AgentServerLifecycleClient = {
  start(): Promise<AgentServerConnection>;
  getStatus(): Promise<AgentServerLifecycleSnapshot>;
  subscribe(
    listener: (snapshot: AgentServerLifecycleClientSnapshot) => void,
  ): Promise<() => void>;
};
```

The hook consumes `AgentServerLifecycleClientSnapshot`; `getStatus()` remains the exact wire snapshot. The public-error parser must enforce the category-specific retryability table, so `{ category: "developmentEnvironmentUnavailable", retryable: true }` and `{ category: "spawnFailed", retryable: false }` are contract violations rather than valid wire errors.

- [ ] **Step 4: Narrow parsers and remove both stop implementations.**

Change the URL pattern to:

```ts
const LOOPBACK_HTTP_URL_PATTERN =
  /^http:\/\/127\.0\.0\.1:([1-9][0-9]{0,4})$/;
```

Require `assistantId === "agent"`. Parse public errors with exact keys `category` and `retryable`. Replace invalid Tauri rejection/event data with a newly created frozen `contractViolation` object; never reuse the rejected object.

Remove `stop()` from the interface, Tauri client and E2E client. The E2E readiness timer remains bounded to 10 seconds and is owned by the seam; subscription cleanup still removes its listener.

- [ ] **Step 5: Run focused tests and typecheck.**

```powershell
pnpm test -- "src/lib/agent-server/__tests__/agent-server-lifecycle.test.ts" "src/lib/agent-server/__tests__/agent-server-lifecycle-selection.test.ts" "src/lib/agent-server/__tests__/e2e-agent-server-lifecycle.test.ts"
pnpm run typecheck
pnpm run lint
```

Expected: PASS and `rg -n "stop_agent_server|shutdownFailed|invalidLauncherConfig|readonly message" src/lib/agent-server` returns no matches.

- [ ] **Step 6: Review and commit the Frontend boundary task.**

```powershell
git diff -- apps/desktop/src/lib/agent-server
git diff --check
git add -- apps/desktop/src/lib/agent-server/agent-server-contract.ts apps/desktop/src/lib/agent-server/agent-server-lifecycle.ts apps/desktop/src/lib/agent-server/e2e-agent-server-lifecycle.ts apps/desktop/src/lib/agent-server/__tests__/agent-server-lifecycle.test.ts apps/desktop/src/lib/agent-server/__tests__/agent-server-lifecycle-selection.test.ts apps/desktop/src/lib/agent-server/__tests__/e2e-agent-server-lifecycle.test.ts
git commit -m "refactor(desktop): narrow agent server ipc contract"
```

### Task 8: Localize Lifecycle Errors and Preserve Page Bootstrap Semantics

**Files:**

- Modify: `apps/desktop/src/hooks/use-agent-server-lifecycle.ts:1-375`
- Modify: `apps/desktop/src/hooks/__tests__/use-agent-server-lifecycle.test.tsx:1-271`
- Modify: `apps/desktop/src/app/(chat)/(conversation)/page.tsx:1-58`
- Modify: `apps/desktop/src/app/(chat)/(conversation)/__tests__/page.test.tsx:1-106`

**Interfaces:**

- Hook state failed member contains `AgentServerClientError`, never a Rust-owned message.
- Bootstrap order stays `create client -> subscribe -> getStatus -> start only if stopped`.
- `starting` and `waitingForReadiness` wait for lifecycle events; ready passes actual connection to `MyAssistant`.
- Retry remains user-triggered and deduplicated. Non-retryable development environment failure has no retry button.
- Page owns one exhaustive Chinese map for all five wire categories plus `contractViolation`.

- [ ] **Step 1: Change hook/page tests to the message-free error shape.**

Remove `stop` from every fake client. Keep the existing order and concurrency assertions. Replace error fixtures with category/retryable only and add a table-driven page test:

```ts
test.each([
  ["developmentEnvironmentUnavailable", "Agent Server 开发环境不可用。请完成开发环境配置后重新启动 OpenDesign。", false],
  ["portAllocationFailed", "无法为 Agent Server 分配本地端口。", true],
  ["spawnFailed", "Agent Server 启动失败。", true],
  ["readinessTimeout", "等待 Agent Server 就绪超时。", true],
  ["serverExited", "Agent Server 已意外退出。", true],
  ["contractViolation", "Desktop 收到了无效的 Agent Server lifecycle 响应。", true],
] as const)("renders %s safely", (category, message, retryable) => {
  mockUseLifecycle.mockReturnValue({
    state: { phase: "failed", error: { category, retryable } },
    retry,
  });
  render(<ConversationPage />);
  expect(screen.getByRole("alert")).toHaveTextContent(message);
  const button = screen.queryByRole("button", { name: "重试" });
  if (retryable) {
    expect(button).toBeInTheDocument();
  } else {
    expect(button).not.toBeInTheDocument();
  }
});
```

Keep the test that passes `http://127.0.0.1:8123` and `agent` to `MyAssistant`.

- [ ] **Step 2: Run focused tests and verify they fail on message ownership.**

```powershell
pnpm test -- "src/hooks/__tests__/use-agent-server-lifecycle.test.tsx" "src/app/(chat)/(conversation)/__tests__/page.test.tsx"
```

Expected: FAIL because the hook/page still require `error.message` and fake clients still implement the old contract.

- [ ] **Step 3: Make Frontend own fallback errors and localized copy.**

Implement the fallback with this exact signature and fresh safe value; unmount cancellation uses the same function rather than retaining an untrusted object:

```ts
function safeLifecycleError(value: unknown): AgentServerClientError {
  try {
    return parseAgentServerPublicError(value);
  } catch {
    return { category: "contractViolation", retryable: true };
  }
}
```

Do not mutate a received error. `stateFromSnapshot` preserves validated wire category/retryable. Keep operation counters, subscription cleanup, stale-result rejection and retry promise deduplication.

In `page.tsx`, define an exhaustive map using `satisfies Record<AgentServerClientError["category"], string>` and render `ERROR_MESSAGES[state.error.category]`. Continue rendering retry only when `state.error.retryable` is true.

- [ ] **Step 4: Verify bootstrap, retry and UI behavior.**

```powershell
pnpm test -- "src/hooks/__tests__/use-agent-server-lifecycle.test.tsx" "src/app/(chat)/(conversation)/__tests__/page.test.tsx"
pnpm run typecheck
pnpm run lint
pnpm run format:check
```

Expected: PASS. The hook test must still assert `['subscribe', 'getStatus', 'start']`, one start for simultaneous retries, unsubscribe on unmount, and no process-stop call.

- [ ] **Step 5: Review and commit the UI lifecycle task.**

```powershell
git diff -- apps/desktop/src/hooks/use-agent-server-lifecycle.ts apps/desktop/src/hooks/__tests__/use-agent-server-lifecycle.test.tsx 'apps/desktop/src/app/(chat)/(conversation)/page.tsx' 'apps/desktop/src/app/(chat)/(conversation)/__tests__/page.test.tsx'
git diff --check
git add -- apps/desktop/src/hooks/use-agent-server-lifecycle.ts apps/desktop/src/hooks/__tests__/use-agent-server-lifecycle.test.tsx 'apps/desktop/src/app/(chat)/(conversation)/page.tsx' 'apps/desktop/src/app/(chat)/(conversation)/__tests__/page.test.tsx'
git commit -m "feat(desktop): localize agent server lifecycle errors"
```

### Task 9: Verify the Runtime and Reconcile Every Durable Document

**Files:**

- Modify: `AGENTS.md`
- Modify: `apps/desktop/AGENTS.md`
- Modify: `apps/desktop/src-tauri/AGENTS.md`
- Modify: `apps/desktop/docs/architecture.md`
- Modify: `apps/desktop/docs/tauri-engineering.md`
- Modify: `docs/architecture/overview.md`
- Modify: `docs/architecture/target-architecture.md`
- Modify: `docs/architecture/adr/0001-separate-desktop-agent-and-provider-runtime-boundaries.md`
- Modify: `docs/architecture/adr/0002-use-runtime-mcp-discovery-and-provider-owned-schemas.md`
- Modify: `docs/status.md`
- Modify: `docs/development/setup.md`
- Modify: `docs/development/testing.md`
- Modify: `docs/development/troubleshooting.md`
- Modify: `docs/superpowers/specs/2026-09-03-desktop-nextjs-app-router-structure-design.md`

**Interfaces:**

- Current docs say Tauri currently manages only repository-development Agent Server; Provider lifecycle/MCP config write are deferred and not implemented.
- Target architecture and ADRs retain future Provider ownership as an accepted direction, with a dated implementation-status note.
- Setup/troubleshooting explain dynamic Tauri-selected URL, terminal-only logs, backend-owned `.env`, hot reload, retry, and process cleanup.
- Status/test counts come only from commands executed in this task.

- [ ] **Step 1: Run the complete deterministic code gates and record exact output.**

From `apps/desktop/src-tauri`:

```powershell
cargo fmt --check
cargo clippy --all-targets -- -D warnings
cargo test
cargo check
```

From `apps/desktop`:

```powershell
pnpm run format:check
pnpm run lint
pnpm run typecheck
pnpm test
pnpm run build
pnpm run build-storybook
pnpm run test:e2e
```

Record each exit code and the Rust/Jest/Playwright counts. `pnpm run test:e2e` may remain blocked by port 3000 or the known missing real public resource; report the exact current result and do not call it passed unless it actually passes.

- [ ] **Step 2: Run a real Tauri development smoke.**

Before launching, record listeners without stopping any unrelated process:

```powershell
Get-NetTCPConnection -State Listen -LocalPort 2024,3000 -ErrorAction SilentlyContinue |
  Select-Object LocalAddress,LocalPort,OwningProcess
```

Then run visibly from `apps/desktop`:

```powershell
pnpm run tauri dev
```

Verify and record:

1. Tauri window title is `OpenDesign` and static/Next content loads.
2. Conversation bootstrap causes one Agent Server launch, not a launch during `run()` initialization.
3. Terminal shows the safe selected `http://127.0.0.1:<actual-port>` and prefixed stdout/stderr, with no raw command/environment/credential.
4. If 2024 was free, actual port is 2024; if another process already owned 2024, its PID remains untouched and Tauri reports a different port.
5. Page reaches `ready` and `MyAssistant` connects through the actual URL.
6. Closing the window terminates the logged Agent Server PID and its recorded descendants within the bounded shutdown path.

If a model credential prevents a chat run, lifecycle `ready` and process cleanup are still separately verifiable; record the model run as unverified. If WebView/window interaction cannot run, record the exact blocker rather than substituting browser E2E.

- [ ] **Step 3: Demonstrate the current documentation is red before editing.**

Run from repository root:

```powershell
rg -n -i 'control token|start/getStatus/stop|Tauri.*Provider.*lifecycle|Tauri.*MCP config|OPENDESIGN_AGENT_SERVER_|--no-reload|mcp_command_tests|OpenDesign Agent Host' AGENTS.md apps/desktop/AGENTS.md apps/desktop/src-tauri/AGENTS.md apps/desktop/docs docs/architecture docs/status.md docs/development
```

Expected: matches identify the old current-state claims. Historical ADR decision text and rejected alternatives are not deleted; they receive adjacent status clarification.

- [ ] **Step 4: Update current-state and engineering documents.**

Apply these exact semantic changes:

- `AGENTS.md`, `apps/desktop/AGENTS.md`, `apps/desktop/src-tauri/AGENTS.md`: current Tauri scope is window/capability plus Agent Server development lifecycle/readiness/log/cleanup; Provider lifecycle and MCP config write are deferred. Replace generic layer rules with the `agent_server/` feature-module boundary and remove the obsolete `mcp_command_tests` warning.
- `apps/desktop/docs/architecture.md`, `docs/architecture/overview.md`: show only `start/getStatus/subscribe`, dynamic actual URL, no control token, no current Tauri Provider/MCP-config path, and terminal-only logs.
- `apps/desktop/docs/tauri-engineering.md`: replace the old `app/commands/services/domain/infrastructure/error.rs` target tree with the exact feature tree, keep the long-term boundary explicit, and describe current development-only launcher behavior.
- `docs/development/setup.md`: delete the Tauri `.env` copy step; retain Agent Server `.env` ownership; explain page-driven start and dynamic URL. The manual independent diagnostic command may still request 2024 because it is not the Tauri-managed connection.
- `docs/development/testing.md`: replace start/status/stop and MCP binary language with the five target Rust tests and current full-suite result.
- `docs/development/troubleshooting.md`: instruct users to read the actual URL/category from the Tauri terminal/UI; do not tell them to assume Tauri uses 2024. Remove `cargo test --test mcp_command_tests`.
- `docs/status.md`: update lifecycle limitations, MCP/RFEM connection claims, and verification counts only from Steps 1-2.

- [ ] **Step 5: Preserve target intent and annotate both ADRs.**

In `docs/architecture/target-architecture.md`, retain the future Tauri → Provider lifecycle/config direction and add immediately beside it:

> 这是目标职责，当前已暂缓且未实现；当前 Tauri 只管理仓库开发态 Agent Server。

Do not mark either ADR Superseded. Append this dated implementation status to ADR 0002:

> 2026-09-03：Desktop Provider lifecycle 和 MCP config writer 暂缓；当前 Tauri 仅管理 Agent Server。Runtime MCP discovery 与 Provider schema ownership 的长期决策仍有效。

Append a corresponding status note to ADR 0001 because its present-tense decision says Tauri supervises Providers:

> 2026-09-03：该长期 runtime boundary 仍为 Accepted；当前实施阶段仅接通 Tauri-owned Agent Server development lifecycle，Provider process supervision 与 MCP connection config write 已暂缓且未实现。

Do not rewrite either historical Context or Decision section.

- [ ] **Step 6: Mark the old Frontend Spec's Tauri subtree as superseded.**

Immediately before the embedded `src-tauri` tree in `docs/superpowers/specs/2026-09-03-desktop-nextjs-app-router-structure-design.md`, add a note linking the approved Tauri Spec and state that only that document's `src-tauri` subtree/test list is superseded. Keep all approved Next.js App Router decisions unchanged.

- [ ] **Step 7: Run documentation and residual-surface gates.**

```powershell
pwsh -NoProfile -File scripts/tests/check-docs.ps1
pwsh -NoProfile -File scripts/check-docs.ps1
git diff --check
rg -n 'stop_agent_server|invalidLauncherConfig|shutdownFailed|OPENDESIGN_AGENT_SERVER_|OpenDesign Agent Host' apps/desktop/src apps/desktop/src-tauri apps/desktop/docs docs/development docs/status.md
rg -n 'mcp_server|rfem_runtime|plugin_catalog|control_token' apps/desktop/src-tauri/src apps/desktop/src-tauri/tests
```

Expected: both documentation scripts and diff check PASS; both Rust/source residual scans return no matches. Any remaining historical wording outside current source must be immediately accompanied by the deferred/status explanation required above.

- [ ] **Step 8: Update Graphify and run the final repository audit.**

```powershell
graphify update .
git status --short
git diff --stat
git diff --check
git diff --cached --name-only
```

Graphify is navigation only; validate its update command independently and do not replace source/test evidence with graph output. Confirm no new `package-lock.json`, root Python environment, backend Provider edit or unrelated staged path exists.

- [ ] **Step 9: Commit the durable documentation after evidence is current.**

```powershell
git add -- AGENTS.md apps/desktop/AGENTS.md apps/desktop/src-tauri/AGENTS.md apps/desktop/docs/architecture.md apps/desktop/docs/tauri-engineering.md docs/architecture/overview.md docs/architecture/target-architecture.md docs/architecture/adr/0001-separate-desktop-agent-and-provider-runtime-boundaries.md docs/architecture/adr/0002-use-runtime-mcp-discovery-and-provider-owned-schemas.md docs/status.md docs/development/setup.md docs/development/testing.md docs/development/troubleshooting.md docs/superpowers/specs/2026-09-03-desktop-nextjs-app-router-structure-design.md
git diff --cached --name-only
git diff --cached --check
git commit -m "docs: align desktop agent server lifecycle"
```

Finish by running `git status --short`. A clean result is preferred; if user-owned changes remain, list them explicitly and do not stage them.

## Spec Coverage Matrix

| Approved requirement | Implemented and verified by |
| --- | --- |
| Tauri manages only development Agent Server | Tasks 5-6, Task 9 smoke/docs |
| Provider lifecycle deferred, backend packages retained | Task 6 deletion boundary, Task 9 target/ADR notes |
| Page-driven `start_agent_server` chain | Tasks 7-8 tests, Task 9 smoke |
| Preferred 2024 with dynamic fallback URL | Tasks 2 and 5 tests, Task 9 smoke |
| No external adoption | Task 2 reservation, Task 5 no-preflight-health and external-port tests |
| Hot reload enabled | Task 3 exact command test, Task 9 terminal smoke |
| No automatic restart | Task 5 exit-monitor test, Task 8 user retry UI |
| Terminal-only safe logs | Task 3 sanitization tests, Task 9 smoke |
| No public stop/restart UI or IPC | Tasks 5-8 exact surface tests |
| No Tauri launcher dotenv/secrets | Task 3 preflight, Task 6 deletion/dependency gate |
| OpenDesign name and identifier | Task 6 config/surface test, Task 9 smoke |
| Feature-oriented Rust tree | Tasks 1-6, `minimal_ipc_surface.rs` |
| Readiness `/ok` health contract | Task 4 integration tests, Task 5 deadline flow |
| Generation/concurrency/exit cleanup | Task 5 lifecycle tests, Task 9 process smoke |
| Legacy source/tests/dependencies removed | Task 6 exact file/dependency gate |
| Frontend exact-key validation and Chinese copy | Tasks 7-8 Jest/typecheck |
| Current docs, target docs and ADRs agree | Task 9 docs checks and residual scans |
| Full verification and Graphify refresh | Task 9 Steps 1-8 |
