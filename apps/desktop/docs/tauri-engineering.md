# Tauri Core 工程规范

状态：已接受的目标工程规范；现有代码未满足的部分属于迁移约束。

最后复核：2026-08-28

## 作用域与职责

本文适用于 <code>apps/desktop/src-tauri/**</code>。Tauri Core 是 Windows local host/control plane，负责 window/local permission，以及已批准 Agent Server、MCP Provider 和未来 api-server 的 install/start/readiness/health/stop、port、process tree、log 与 official MCP config write。

它不拥有 model reasoning、tool execution、Agent orchestration、business rule、LangGraph state 或 MCP tool schema。React 不得经 Tauri 获得 general shell/process execution。

## 固定技术与项目形态

- Tauri v2、Rust、Cargo。
- Tauri async runtime/Tokio。
- serde/serde_json 作为 IPC serialization 基础。
- thiserror 等最小 dependency 表达 typed diagnostic error。

未经明确架构决策，不并行引入第二 Desktop runtime、IPC framework、async runtime、process-management framework 或 secret-storage system。

<code>Cargo.toml</code> 是唯一 Rust dependency declaration，<code>Cargo.lock</code> 必须提交，target/ 不提交。新增 crate 必须解决明确 local-host 问题，并说明 security、binary size、maintenance 与 official Tauri plugin 的取舍。

质量基础是 rustfmt、Clippy、cargo test 与 cargo check。不得为绕过 ownership、concurrency 或 error check 滥用 unwrap、expect、unsafe、allow 或 broad trait object。

## 目标结构与依赖

```text
src-tauri/
├── Cargo.toml
├── Cargo.lock
├── build.rs
├── tauri.conf.json
├── capabilities/
├── permissions/
├── icons/
├── binaries/
├── src/
│   ├── main.rs
│   ├── lib.rs
│   ├── app/
│   ├── commands/
│   ├── services/
│   ├── domain/
│   ├── infrastructure/
│   └── error.rs
└── tests/
```

依赖方向固定为：

```text
app -> commands -> services -> domain
app -> infrastructure -> services::ports / domain
```

- main.rs 只调用 opendesign_desktop_host::run()。
- lib.rs 是唯一 composition root，组装 Builder、plugin、managed state、lifecycle 和全部 command registration。
- commands/ 只反序列化/校验 IPC input、调用 service、映射 result/safe error；不得直接 manage child process、write config 或承载 business rule。
- command name 全 application 唯一，并在唯一 invoke_handler 集中注册。
- services/ 实现 Agent/Provider/api-server local control-plane use case，经明确 port 使用 OS capability。
- domain/ 保持 pure，不依赖 Tauri、window、Tokio、filesystem 或 concrete Provider；不包含 MCP schema、Agent model 或 business API rule。
- infrastructure/ 实现 process、port、file、log、health、credential 与 network adapter；不反向依赖 commands/app。

## IPC

- 每个 command 使用 explicit request/response DTO；input Deserialize，success/error Serialize，跨 IPC JSON field 使用 camelCase。
- return 使用 typed category，例如 Result<T, CoreCommandError>；只暴露 safe message，不压为 generic OpenDesignError。
- IPC response/error 不泄露 path、raw command、environment variable、credential、control token 或 secret。
- Frontend declaration 集中并 runtime-validate response；component 不拼 raw invoke。
- identifier、path、endpoint、port、scope、resource owner 与 state precondition 在 Rust trusted boundary 校验。

## Async、state 与 event

- slow I/O、health probe、process wait 和 log consume 使用 async command 或 tauri::async_runtime::spawn；sync command 不阻塞 main thread/webview。
- app.manage(...) 只注册有限 control-plane state；background task clone AppHandle 后重新取得 state。
- managed state 只保存 process registry、child handle、health/readiness、stop signal、log handle 和 bounded local-control metadata。
- managed state 不保存 React UI、business data、LangGraph checkpoint/thread/run 或 Provider tool schema。
- lock critical section 必须短；普通 MutexGuard 不跨 await。只有确实需跨 await 保护 I/O resource 时用 async mutex。
- Tauri State<T> 不额外包装无必要 Arc。
- event 只用于 small、no-return notification，不用于 critical command、permission decision 或 high-throughput log stream。
- ordered stdout/stderr 使用 Tauri Channel 或 Rust 侧 bounded buffer + query；Frontend subscription 在 unmount 注销。

## Process lifecycle

- 每个 approved process 有明确 prerequisite、install/start transition、readiness probe、port allocation、deadline、stop、process-tree reaping 与 bounded exit cleanup。
- start/stop/timeout 结果未知时不 blind retry；先查询真实 process/health state。
- 只允许启动 audited directory 中固定 program、fixed/validated cwd 和 validated argument。
- production external binary 使用 binaries/ 与 bundle.externalBin，提供 target-triple artifact，并经 official Tauri shell/sidecar mechanism 启动监督。
- process log 需 bounded、分 unit 隔离并脱敏；secret/environment 不进入 log。
- Agent Server/Provider/api-server 的 application state 不因 process 被 Tauri 管理而归 Tauri。

## MCP config 与 Provider

- 写 Agent Server MCP config 只使用 official mcpServers connection shape。
- Tauri 写 connector instance ID、transport 与 validated loopback endpoint；不写 tool manifest、schema、allowedTools/disabledTools 或 approval decision。
- Provider visibility 是 server-level control；Agent run approval 归 Agent Server。
- Tauri 不 import Provider code，不解释 engineering-software business error，不建立 static tool catalog。

## Capability、permission 与 secret

- capability 按 window/webview label 和 least privilege 设计，不使用无必要 wildcard、broad default 或 overlapping grant。
- 多 capability permission 会合并，必须按合并后的 trust boundary 审查。
- custom command 在 permissions/ 声明最小 scope，并由 capability 显式授予；build.rs/AppManifest 维护可调用 command list。
- capability 只授权 Webview → Rust；Rust service 仍校验 input、ownership 与 precondition。
- remote URL 不获得 local IPC permission。
- credential、token、Provider environment 与 log-redaction rule 由专门 security adapter 管理，不写 source、tauri.conf.json、ordinary config、IPC error 或 log。

## Configuration

static application config 只位于 tauri.conf.json、capabilities/、必要的 permissions/ 和 build.rs。不得写入 runtime PID、allocated port、log、MCP tool schema、business data 或 secret。

## Test

- pure domain/service policy 使用 fast Rust unit test。
- tests/ 验证 command/service/infrastructure collaboration、process supervision、readiness failure、port collision、log isolation、permission denial 与 exit cleanup。
- unit/integration test 使用 port/fake adapter 或临时受控 child process，不要求真实 Agent Server、Provider 或 engineering software。
- Tauri mock runtime 验证 Core behavior；关键 IPC/window/permission flow 再使用 official WebDriver E2E。
- process lifecycle test 必须清理自身 child process 和 temp resource。

## 验证

目标完整 Rust 门禁：

```powershell
cd apps\desktop\src-tauri
cargo fmt --check
cargo clippy --all-targets -- -D warnings
cargo test
cargo check
```

当前规范矩阵见仓库[测试](../../../docs/development/testing.md)。已知 mcp_command_tests Windows startup failure 必须如实报告，不得用 cargo check 代替 cargo test。
