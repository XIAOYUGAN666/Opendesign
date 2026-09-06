# Tauri Core 工程规范

状态：已接受的目标工程规范；现有代码未满足的部分属于迁移约束。

最后复核：2026-09-05

## 作用域与职责

本文适用于 <code>apps/desktop/src-tauri/**</code>。Tauri Core 当前是 Windows local host，负责 window/local permission，以及开发态 Agent Server 的固定 start/readiness/port/process-tree/log/exit cleanup。Provider 与未来 api-server 的 lifecycle 仍是目标架构能力，本轮不实现；当前也不写 MCP config 或持有 control token。

它不拥有 model reasoning、tool execution、Agent orchestration、business rule、LangGraph state 或 MCP tool schema。React 不得经 Tauri 获得 general shell/process execution。

## 固定技术与项目形态

- Tauri v2、Rust、Cargo。
- Tauri async runtime/Tokio。
- serde/serde_json 作为 IPC serialization 基础。
- thiserror 等最小 dependency 表达 typed diagnostic error。
- 用户可见产品、窗口和最终可执行文件统一为 `OpenDesign`；`tauri.conf.json` 保留 `productName`、`mainBinaryName` 与既有 identifier。Cargo package 与 Desktop npm package 为 `desktop`，Rust library 为 `desktop_core`；这些内部职责名不改变安装产物品牌。

未经明确架构决策，不并行引入第二 Desktop runtime、IPC framework、async runtime、process-management framework 或 secret-storage system。

<code>Cargo.toml</code> 是唯一 Rust dependency declaration，<code>Cargo.lock</code> 必须提交，target/ 不提交。新增 crate 必须解决明确 local-host 问题，并说明 security、binary size、maintenance 与 official Tauri plugin 的取舍。

质量基础是 rustfmt、Clippy、cargo test 与 cargo check。不得为绕过 ownership、concurrency 或 error check 滥用 unwrap、expect、unsafe、allow 或 broad trait object。

## 当前结构与依赖

```text
src-tauri/
├── Cargo.toml / Cargo.lock
├── build.rs / tauri.conf.json
├── capabilities/
├── icons/
├── src/
│   ├── main.rs
│   ├── lib.rs
│   └── agent_server/
│       ├── commands.rs
│       ├── launcher.rs
│       ├── lifecycle.rs
│       ├── port.rs
│       ├── process_tree.rs
│       ├── readiness.rs
│       ├── types.rs
│       └── mod.rs
└── tests/
```

- main.rs 只调用 `desktop_core::run()`。
- lib.rs 是唯一 composition root，组装 Builder、plugin、managed state、lifecycle 和全部 command registration。
- agent_server/commands.rs 只反序列化/校验 IPC boundary、调用 lifecycle、映射 safe error；不得暴露通用 shell/process API。
- command name 全 application 唯一，并在唯一 invoke_handler 集中注册。
- launcher.rs 只允许固定 `uv run langgraph dev` 与受校验的 agent-server cwd/arguments；readiness.rs 只探测 loopback HTTP；process_tree.rs 负责 Windows Job Object 回收。

## IPC

- 每个 command 使用 explicit request/response DTO；input Deserialize，success/error Serialize，跨 IPC JSON field 使用 camelCase。
- return 使用 typed category，例如 `Result<T, AgentServerPublicError>`；只暴露 category/retryable，不压为 generic error。
- IPC response/error 不泄露 path、raw command、environment variable、credential、control token 或 secret。
- Frontend declaration 集中并 runtime-validate response；component 不拼 raw invoke。
- identifier、path、endpoint、port、scope、resource owner 与 state precondition 在 Rust trusted boundary 校验。

## Async、state 与 event

- slow I/O、health probe、process wait 和 log consume 使用 async command 或 tauri::async_runtime::spawn；sync command 不阻塞 main thread/webview。
- app.manage(...) 只注册有限 control-plane state；background task clone AppHandle 后重新取得 state。
- managed state 只保存 Agent Server child handle、lifecycle snapshot、generation、in-flight completion、event sink 与退出标志；readiness probe 和日志 reader 都是有界后台工作，不向 IPC 暴露。
- managed state 不保存 React UI、business data、LangGraph checkpoint/thread/run 或 Provider tool schema。
- lock critical section 必须短；普通 MutexGuard 不跨 await。只有确实需跨 await 保护 I/O resource 时用 async mutex。
- Tauri State<T> 不额外包装无必要 Arc。
- event 只用于 small、no-return notification，不用于 critical command、permission decision 或 high-throughput log stream。
- Agent Server lifecycle notification 的 event name 为 `agent-server-lifecycle`，Rust emitter 与 Frontend listener 必须保持一致。
- ordered stdout/stderr 使用 Tauri Channel 或 Rust 侧 bounded buffer + query；Frontend subscription 在 unmount 注销。

## Process lifecycle

- 当前只有 Agent Server 有明确 prerequisite、start transition、readiness probe、port allocation、30 秒 deadline、内部 graceful/force cleanup、process-tree reaping 与 bounded exit cleanup。
- `Builder::setup` 在每个 Tauri application process lifetime 中异步触发一次正常启动；managed lifecycle state 持有同一个 child、实际 loopback URL 与 in-flight completion，直到 application exit 清理。React mount/refresh 不负责启动。
- 页面只可调用 `retry_agent_server`、`get_agent_server_status` 并订阅 lifecycle event；retry 是用户明确操作，`Ready` 时返回现有 connection，`Starting`/`WaitingForReadiness` 时跟随同一 in-flight completion，`Stopped`/`Failed` 时重新启动。没有公开 stop/restart/log command，也不自动 restart。
- setup/retry/readiness/exit 结果未知时不 blind retry；先查询真实 process/health state。
- 只允许启动 audited directory 中固定 program、fixed/validated cwd 和 validated argument。
- production external binary 的 sidecar 方案仍是未来能力；本轮只启动开发环境中的固定 `uv`，不新增 `binaries/`、shell plugin 或 installer。
- process log 需 bounded、分 unit 隔离并脱敏；secret/environment 不进入 log。
- Agent Server/Provider/api-server 的 application state 不因 process 被 Tauri 管理而归 Tauri。

## MCP config 与 Provider

- 当前 Tauri 不写 Agent Server MCP config，也不管理 `apps/backend/mcp-providers` 的进程；Agent Server 通过自己的标准 MCP discovery 读取 Provider capability。
- 若未来重新引入 config/control-plane capability，必须新增明确架构决策，并继续不写 tool manifest、schema、allowedTools/disabledTools 或 approval decision。
- Provider visibility 是 server-level control；Agent run approval 归 Agent Server。
- Tauri 不 import Provider code，不解释 engineering-software business error，不建立 static tool catalog。

## Capability、permission 与 secret

- capability 按 window/webview label 和 least privilege 设计，不使用无必要 wildcard、broad default 或 overlapping grant。
- 多 capability permission 会合并，必须按合并后的 trust boundary 审查。
- custom command 在 permissions/ 声明最小 scope，并由 capability 显式授予；build.rs/AppManifest 维护可调用 command list。
- capability 只授权 Webview → Rust；Rust lifecycle 仍校验固定 command、loopback address、ownership 与 state precondition。
- remote URL 不获得 local IPC permission。
- credential、token、Provider environment 与 log-redaction rule 由专门 security adapter 管理，不写 source、tauri.conf.json、ordinary config、IPC error 或 log。

## Configuration

static application config 只位于 tauri.conf.json、capabilities/、必要的 permissions/ 和 build.rs。不得写入 runtime PID、allocated port、log、MCP tool schema、business data 或 secret。

## Test

- feature module 的纯 policy 使用 fast Rust unit test。
- `tests/` 与 lifecycle unit tests 验证 command/lifecycle/launcher/readiness collaboration、显式 retry 恢复、in-flight 去重、process supervision、readiness failure、port collision、log isolation 与 exit cleanup。
- unit/integration test 使用 port/fake adapter 或临时受控 child process，不要求真实 Agent Server、Provider 或 engineering software。
- 当前测试不启动完整 Tauri mock runtime；关键 lifecycle/IPC DTO 由 Rust integration tests 验证，真实 WebView 启动另行 smoke。
- process lifecycle test 必须清理自身 child process 和 temp resource。

## 验证

当前 Rust 门禁：

```powershell
cd apps\desktop\src-tauri
cargo fmt --check
cargo clippy --all-targets -- -D warnings
cargo test
cargo check
```

从 Desktop 项目目录运行 `pnpm tauri build --no-bundle` 可同时验证静态导出和最终 binary 名称；当前应生成 `src-tauri/target/release/OpenDesign.exe`。它不替代实际 WebView 或 installer smoke。

当前规范矩阵见仓库[测试](../../../docs/development/testing.md)。已删除的旧 MCP command test 不再作为验证入口；只报告实际运行的 `agent_server_*` 与 `minimal_ipc_surface` 测试结果。
