# Tauri Core 工程规范

## Agent HTTP 字节传输

`agent_server/http_transport.rs` 只负责当前 Ready Agent 连接的网络 IO，四个窄 IPC 的输入/输出由 Rust JsonSchema 导出，Frontend 不手写重复 DTO。请求绑定调用窗口和连接 generation；生命周期替换、窗口销毁、取消和 EOF 回收资源。reqwest 强制 `no_proxy`、直接 loopback 和禁止重定向，授权只来自 lifecycle 的 UI principal。网络读取取消不发送 Agent 任务取消；原生错误不回退浏览器。不得把这条路径扩为任意 URL 代理或业务协议 owner。具体取舍见 [ADR 0017](../../../docs/architecture/adr/0017-use-scoped-native-agent-http.md)。

状态：已接受的目标工程规范；现有代码未满足的部分属于演进约束。

最后复核：2026-09-26

## 作用域与职责

本文适用于 <code>apps/desktop/src-tauri/**</code>。Tauri Core 当前是 Windows local host，负责 window/local permission、开发态 Agent Server 与 Phase 1–3 api-server 的固定 lifecycle、Agent startup reconcile、Rust-only native folder picker → API internal intent，以及 shared plugin Host 与各软件包的签名 artifact/credential/software detection/connector process/Agent attachment lifecycle。Rhino package owner 还管理 Yak install/recovery 与认证 Bridge control；Tauri 不启动/停止 Rhino application、不写 Agent MCP config，也不拥有 connector tool schema 或 engineering transaction。Agent Server 拥有版本化默认权限与 online E2B generation；Tauri 固定 profile commands 只代理 `{record}`，不再传输全局资源切换状态。

它不拥有 model reasoning、tool execution、Agent orchestration、business rule、LangGraph state 或 MCP tool schema。React 不得经 Tauri 获得 general shell/process execution。

## 固定技术与项目形态

技能由 `PluginManager` 的包记录管理。官方包使用已验签的市场清单；本机导入先捕获有界私有候选，展示内容并由用户确认整包信任。包和技能开关保存在 Host 包记录中，更新按技能标识保留选择；卸载需等待 Agent 确认撤回后清理应用副本。原始导入路径与 runtime token 不进入 WebView。包专用快照发布器在 Agent ready 前发布可信本机包，并在插件 inventory 接受后加入启用的插件技能；发布结果与 Agent 的 generation、revision 和摘要核对。Agent 的 Pydantic wire source 生成 OpenAPI、JSON Schema 与 Rust consumer。

纯技能制品的构建、验签与市场候选工具位于独立的 `opendesign-plugins` 仓库。合成签名测试不证明正式制品已经发布，也不替代真实 Tauri 和 connector 验收。

- Tauri v2、Rust、Cargo。
- Tauri async runtime/Tokio。
- serde/serde_json 作为 IPC serialization 基础。
- thiserror 等最小 dependency 表达 typed diagnostic error。
- 用户可见产品、窗口和最终可执行文件统一为 `OpenDesign`；`tauri.conf.json` 保留 `productName`、`mainBinaryName` 与既有 identifier。Cargo package 与 Desktop npm package 为 `desktop`，Rust library 为 `desktop_core`；这些内部职责名不改变安装产物品牌。

未经明确架构决策，不并行引入第二 Desktop runtime、IPC framework、async runtime、process-management framework 或 secret-storage system。

<code>Cargo.toml</code> 是唯一 Rust dependency declaration，<code>Cargo.lock</code> 必须提交，target/ 不提交。新增 crate 必须解决明确 local-host 问题，并说明 security、binary size、maintenance 与 official Tauri plugin 的取舍。

质量基础是 rustfmt、Clippy、cargo test 与 cargo check。不得为绕过 ownership、concurrency 或 error check 滥用 unwrap、expect、unsafe、allow 或 broad trait object。

### 通用插件契约与当前兼容边界

`write_plugin_credential` 通过受限 Agent control principal 验证已安装包的签名槽位，写入或清除当前 Windows 用户的 Credential Manager。Agent 接收槽位变更通知并刷新该 Server 的会话。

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
│   ├── agent_server/
│   ├── api_server/
│   ├── plugins/
│   ├── workspace/
│   ├── loopback_port.rs
│   └── process_tree.rs
└── tests/
```

`src/plugins/` 下共享 `host/` 与软件包 `dlubal_rfem/`、`rhino/` 并列。Host owns 通用公钥注册表、签名验证、目录安装、process supervision、Agent attachment 和 IPC；软件包 own 自身 release/software/credential 或 Yak/Bridge policy，并各自固定 publisher key ID（RFEM `publisher-v1`；Rhino `rhino-publisher-v1`）。Host 不按 package ID 选择信任策略；软件包 owner 会拒绝另一软件的 production publisher key，避免一个签名者跨软件包授权。

- main.rs 只调用 `desktop_core::run()`。
- lib.rs 是唯一 composition root，组装 Builder、plugin、managed state、lifecycle 和全部 command registration。
- agent_server/commands.rs 与 api_server/commands.rs 只处理窄 IPC boundary、调用各自 lifecycle、映射 safe error；不得暴露通用 shell/process API。
- command name 全 application 唯一，并在唯一 invoke_handler 集中注册。
- launcher.rs 只允许固定 audited Agent/API command、受校验 cwd/arguments 和 scrubbed child environment；`plugins/` 只启动 package validator 指定的固定 module（RFEM `dlubal_rfem_mcp.managed_bootstrap` 或 Rhino `rhino_mcp.managed_bootstrap`）及已验证自包含 artifact。readiness/client 只访问 exact loopback route；process_tree.rs 负责 Windows Job Object 回收。

## IPC

知识来源选择、分块选图与原件保存位于既有 `knowledge` dialog/client ports。下载合同由 API 同源生成，固定 loopback 请求禁代理/重定向；原生确认后流式写同目录临时文件，长度/SHA 验证成功再替换选择目标，失败清自身临时文件。图片选择只向私有 intake 传路径，WebView 只收到资产 ID。Native 不解析 MinerU 或访问 Qdrant。command、build manifest、capability、TS adapter、generated Rust 同步验证；port tests 与 Windows 实际操作分列。

- 每个 command 使用 explicit request/response DTO；input Deserialize，success/error Serialize，跨 IPC JSON field 使用 camelCase。
- return 使用 typed category，例如 `Result<T, AgentServerPublicError>`；只暴露 category/retryable，不压为 generic error。
- IPC response/error 不泄露 path、raw command、environment variable、credential、control token 或 secret。
- Frontend declaration 集中并 runtime-validate response；component 不拼 raw invoke。
- identifier、path、endpoint、port、scope、resource owner 与 state precondition 在 Rust trusted boundary 校验。

## Async、state 与 event

- slow I/O、health probe、process wait 和 log consume 使用 async command 或 tauri::async_runtime::spawn；sync command 不阻塞 main thread/webview。
- app.manage(...) 只注册有限 control-plane state；background task clone AppHandle 后重新取得 state。
- managed state 只保存 Agent/API/connector child handle、lifecycle snapshot、generation、in-flight completion、event sink 与退出标志；readiness probe 和日志 reader 都是有界后台工作，不向 IPC 暴露。
- managed state 不保存 React UI、business data、LangGraph checkpoint/thread/run 或 connector tool schema。
- lock critical section 必须短；普通 MutexGuard 不跨 await。只有确实需跨 await 保护 I/O resource 时用 async mutex。
- Tauri State<T> 不额外包装无必要 Arc。
- event 只用于 small、no-return notification，不用于 critical command、permission decision 或 high-throughput log stream。
- Agent Server lifecycle notification 的 event name 为 `agent-server-lifecycle`，Rust emitter 与 Frontend listener 必须保持一致。
- ordered stdout/stderr 使用 Tauri Channel 或 Rust 侧 bounded buffer + query；Frontend subscription 在 unmount 注销。

## Process lifecycle

Windows reload verification remains blocked with pinned Uvicorn 0.49.0: the official watcher detects changes but its worker shutdown can hang. Upstream maintainer [PR 3082](https://github.com/Kludex/uvicorn/pull/3082) passed three isolated real LangGraph reloads with checkpoint/Store retention using a temporary source overlay; it is unmerged and is not installed or pinned here. Launcher argument tests and owned process-tree replacement tests do not establish working hot reload with the current dependency lock.

- Agent Server 与 api-server 都有明确 prerequisite、start transition、readiness probe、port allocation、30 秒 deadline、内部 cleanup、process-tree reaping 与 bounded exit cleanup。
- Desktop development Agent child runs the repository `.venv` Python directly with `-m langgraph_cli dev`, the repository-environment entry point for official `langgraph dev`: development uses the official default Python-source watcher. Normal checkpoint/Store/lock writes do not match that source filter. Tauri owns the watcher parent and replacement workers; it does not supervise code changes with a second watcher. Tauri owns that process group and, on Windows, attaches to its console if the GUI host has none before sending CTRL+BREAK. On application exit, Tauri gives the Agent child up to thirty seconds for graceful persistence shutdown; signal failure and timeout are reported after forced tree cleanup. A debug-only `TAURI_TEST_MODE=1` seam may be used for acceptance only when `AGENT_SERVER_TEST_STATE_DIR` is a validated direct `%TEMP%\\opendesign-phase6-agent-<run-id>` child and `AGENT_SERVER_TEST_CONFIG` is a file inside that directory; it uses the repository Agent Python environment while keeping the child CWD in the temporary directory. Release builds and invalid/missing paths do not enable this seam.
- `Builder::setup` 在每个 Tauri application process lifetime 中先异步启动 API，再在 API ready 后给 Agent child 注入受限 `API_SERVER_URL` 与 agent principal；API failure 不阻止 Agent start，但 Workspace execution fail closed。Agent `/ok` ready 后，lifecycle 使用独立 memory-only runtime principal 调用固定 `/workspace-runtime/reconcile`，reconcile 成功前不发布 ready。managed lifecycle state 持有各自 child、实际 loopback URL 与 in-flight completion，直到 application exit 先清理 Agent、再清理 API。React mount/refresh 不负责启动。
- 页面只可调用 `retry_agent_server`、`get_agent_server_status`、`retry_api_server`、`get_api_server_status` 和 `pick_workspace_folder`；retry 是各自独立的用户明确操作。没有公开 stop/restart/log command，也不自动 restart。
- setup/retry/readiness/exit 结果未知时不 blind retry；先查询真实 process/health state。
- 只允许启动 audited directory 中固定 program、fixed/validated cwd 和 validated argument。
- Agent/API 的 production sidecar 仍是未来能力；插件使用独立自包含 CPython artifact，不依赖系统 Python，也不新增 shell/filesystem/http Tauri plugin。
- process log 需 bounded、分 unit 隔离并脱敏；secret/environment 不进入 log。Agent child environment 清空后只保留运行时必需变量、受限 API connection、UI/runtime principal 与 Agent Server workspace-local configuration，并显式开启 Windows Python UTF-8 mode；API data directory、database URL、Tauri principal 与 raw path 不跨越到 Agent。
- Agent Server/connector/api-server 的 application state 不因 process 被 Tauri 管理而归 Tauri；folder picker 的原始路径只交给 API internal route，永不作为 IPC DTO 返回。

共享插件安装 operation 由 `PluginManager` 持有：每个 package 同时只有一个 queued/running operation，后台任务拥有 cancellation token 和 JoinHandle，操作状态由 `OperationRegistry` 原子快照保存。慢 I/O 不在 Tauri command 中等待；install command 只完成校验、创建记录并返回 operation ID。进度事件最多每 250 ms 更新一次，首个 chunk、最终字节、阶段变化和终态立即发布；事件不包含 URL、路径、PID、命令行、credential 或 token。取消先发布 `cancelRequested`，只有 worker 真正退出才进入 `cancelled`；进入 publishing/activating/reconciling 后拒绝取消。退出时请求所有活动任务取消并最多等待五秒，剩余 handle 中止，下次启动由 Installer journal recovery 后将未提交 operation 恢复为 `operationInterrupted`。Agent attachment/lifecycle 事件与安装 operation 事件分离。

## MCP 生命周期

安装、组件设置、远程授权和 MCP 连接由 Agent Server 管理，原生生命周期复用现有 Agent 启停。插件软件适配由签名包交付。详见[官方插件交付](../../../docs/architecture/plugin-delivery.md)。

### 开发态 Tauri MCP bridge

- `tauri-plugin-mcp-bridge = "0.13"` 是独立的开发态诊断依赖。`lib.rs` 只在 `cfg(debug_assertions)` 下注册它，并使用 `Config::localhost_only()`；WebSocket 从 `127.0.0.1:9223` 开始选择可用端口。
- `tauri.conf.json` 的 `app.withGlobalTauri: true` 与 `capabilities/default.json` 的 `mcp-bridge:default` 是 bridge 与应用 WebView 通信所需的静态配置。它们不改变 Agent Server 的 MCP discovery，也不让 Tauri 写 MCP config 或管理 connector。
- 已配置的 MCP 客户端可使用 `npx -y @hypothesi/tauri-mcp-server` 连接正在运行的 debug Tauri app；客户端、应用和端口连接属于本机开发 smoke，不是 Rust unit test 或 production capability。
- 该插件提供的是 inspection/automation 调试面，默认权限覆盖 bridge command；因此只允许受信任的本机客户端连接，保持 localhost-only 与 debug-only，不得把它注册进 release build。

## Capability、permission 与 secret

通用 connector lifecycle decoder 根据已签名的 lifecycle schema 校验同一进程的发行身份、generation、序号和时间；缺帧、旧帧、锁冲突或未知执行保持不可结算。资源准备使用真实 decoder observer，不以 ready 代替 idle。完整 publication 的多个慢准备步骤共享同一个私有续租节拍，只续既有已确认 revision，初次零 ACK 不伪造租约。执行观察在慢准备之后采样，后续等待仍累加真实年龄；超过既有五秒新鲜度上限即不可验证，不延长安全常量。签名内部 fixture 已验证实际准备、R1→R2 与未知状态阻断，尚不代表真实 RFEM／Rhino 后条件。

- capability 按 window/webview label 和 least privilege 设计，不使用无必要 wildcard、broad default 或 overlapping grant。
- 多 capability permission 会合并，必须按合并后的 trust boundary 审查。
- custom command 在 permissions/ 声明最小 scope，并由 capability 显式授予；build.rs/AppManifest 维护可调用 command list。
- capability 只授权 Webview → Rust；Rust lifecycle 仍校验固定 command、loopback address、ownership 与 state precondition。
- remote URL 不获得 local IPC permission。
- API credential、token、connector environment 与 log-redaction rule 由专门 security adapter 管理，不写 source、tauri.conf.json、ordinary config、IPC error 或 log。手动 Dlubal 密钥只写 exact Windows Credential Manager target，并只通过匿名管道进入固定 connector child；WebView 永不读回旧值。Host/UI 不发现、导入、迁移或修改 Dlubal `config.ini`。Tauri 每次 app lifetime 生成五类 API/Agent memory-only token；只有 API public 与 Agent UI token 可通过受控 connection DTO 到达 WebView，其余 token 不可序列化。

## Configuration

static application config 只位于 tauri.conf.json、capabilities/、必要的 permissions/ 和 build.rs。不得写入 runtime PID、allocated port、log、MCP tool schema、business data 或 secret。

main window 显式设置 `dragDropEnabled: false`。锁定的 Tauri 2.11.2 会把原生 Enter/Drop 的路径直接发送到 WebView；knowledge Phase 1 因此采用 picker-only 本机入口。`knowledge_drag_drop_compatibility` 验证配置关闭，真实 OS/WebView 路径保密仍需独立 smoke。

## Test

- feature module 的纯 policy 使用 fast Rust unit test。
- `tests/` 与 lifecycle unit tests 验证 command/lifecycle/launcher/readiness collaboration、显式 retry 恢复、in-flight 去重、process supervision、readiness failure、port collision、log isolation、受限 API/runtime credential injection、固定 reconcile、picker cancel 和 exit cleanup。
- `tests/minimal_ipc_surface.rs` 还锁定 bridge 的 crate 版本、localhost-only 配置、debug-only 注册、`withGlobalTauri` 和 capability permission。
- unit/integration test 使用 port/fake adapter 或临时受控 child process，不要求真实 Agent Server、connector 或 engineering software。
- 当前测试不启动完整 Tauri mock runtime；关键 lifecycle/IPC DTO 由 Rust integration tests 验证，真实 WebView 启动另行 smoke。
- process lifecycle test 必须清理自身 child process 和 temp resource。`API_SERVER_LIVE_SMOKE=1` 的 ignored test 还会启动真实 API child、执行 internal intent；运行后必须核对并删除该 opt-in test 创建的 short-lived intent，不能把测试记录留在 operator-managed formal database。Phase 3 real Tauri acceptance 必须使用隔离 database/data dir 与 marked OS temp Workspace，记录人工 native picker boundary、两次真实 offline E2B 写回及零残留；Phase 5 real Tauri acceptance 另外记录 Full warning/Cancel、online E2B Workspace+HTTPS、eager-kill、generation rotation、restart persistence 与 Full→Ask。Rust/浏览器 fixture 不能替代这些真实证据。
- Phase 6 real Tauri approval acceptance 使用 `apps/desktop/tests/e2e/approval-phase6-tauri-checklist.md` 记录：Ask card、当前 Thread 切换、deny/once、Thread grant 提交、跨进程 pending-card hydration 和 same-generation resume 必须分别取证。若测试需要隔离 LangGraph 文件状态，只能使用上面的 debug-only temporary-state seam；不得读取、复制、清空或覆盖仓库 `.langgraph_api`。bridge/HTTP/browser fixture 通过不等于真实 WebView 恢复通过。

## 验证

当前 Rust 门禁：

```powershell
cd apps\desktop\src-tauri
cargo fmt --check
cargo clippy --all-targets -- -D warnings
cargo test --all-targets -j 1 -- --test-threads=1
cargo check
```

Windows 全量回归包含多个真实 Python 子进程启动探针，串行运行测试 harness 避免同时启动造成 readiness 资源争用；测试内部显式构造的竞争和并发场景仍正常执行。不延长原超时或削弱断言来代替验证，失败命令和串行复跑结果分别记录。

bridge 的 focused policy test：

```powershell
cd apps\desktop\src-tauri
cargo test --test minimal_ipc_surface mcp_bridge_is_localhost_only_and_debug_only -- --nocapture
```

真实连接需在 `apps/desktop` 运行 `pnpm run tauri dev`，并让已配置的 `npx -y @hypothesi/tauri-mcp-server` 客户端探测该 debug app。2026-09-12 的 Phase 5 checklist 已用该路径验证真实 API/Agent、Full warning/Cancel、在线 E2B Workspace+HTTPS、eager-kill、同一 Workspace 的 generation rotation、restart persistence、Full→Ask 和退出清理；bridge 仍只是 debug-only 自动化通道，不是 release capability。

从 Desktop 项目目录运行 `pnpm tauri build --no-bundle` 可同时验证静态导出和最终 binary 名称；当前应生成 `src-tauri/target/release/OpenDesign.exe`。2026-09-26 以命令行临时覆盖 `bundle.active=true`、`bundle.icon=["icons/icon.ico"]` 并使用 `--bundles msi --ci --no-sign` 成功生成未签名 MSI；其文件表只含主程序、两个目录 JSON 和五个技能文件，release 技能资源与仓库资源摘要相同，没有构建／契约工具。默认配置仍为 `bundle.active=false`；该打包检查不等于安装后资源加载或真实 Agent 运行。

当前规范矩阵见仓库[测试](../../../docs/development/testing.md)。已删除的旧 MCP command test 不再作为验证入口；只报告实际运行的 `agent_server_*` 与 `minimal_ipc_surface` 测试结果。
