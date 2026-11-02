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

### 统一插件的静态契约

`src/plugins/host/manifest.rs` 使用本地固定的 Agent Plugins 1.0.0 官方 schema 校验标准根；portable 加载遵守规范正文的未知字段／扩展忽略规则，团队发行 receipt 则要求原根严格符合 schema。标准字段是唯一人工身份来源，`io.github.xiaoyugan666.native` 只定义本宿主支持的 Windows 原生 routine，不赋予未知扩展执行权限。native/config/安全 secret 状态及 Stable 视图 inventory 由 `host/types.rs` 导出；发行输入、执行资源和 Agent state 仍归各自 owner。

配置校验采用固定 `jsonschema = "=0.58.6"`，关闭默认 HTTP/file resolver，额外拒绝外部引用并使用拒绝 I/O 的 retriever；这解决 connector-owned JSON Schema 的离线校验，Tauri plugin 未提供相同的 schema 验证接点。增加的 validator 及必要传递依赖有维护和编译体积成本，不引入网络服务或新 runtime。普通配置 schema 与必需 secret 信息从同一签名 connector schema 派生；完整 schema 保留工程连接所需 Key，普通配置投影校验拒绝 secret 值，secret 状态不读回明文。密码注解本身不提供安全存储。

从 `apps/desktop/src-tauri` 运行 `cargo run --features build-tools --bin export_plugin_contract -- --v3` 导出新 HostContractV3 声明，`--native`／`--configuration` 分别导出对应 owner schema；默认无参数继续导出当前消费者使用的 HostContractV2。当前通用 list/get/install、启用、配置、凭据、验证、维护及 operation 查询 handler 已接到各自现有 Manager owner；普通前端消费明确的 V3 契约和 V3 operation event。普通配置保存与启用修改在现有 mutation 锁内等待 Agent publication ACK，成功后新逻辑 Run 才可捕获该配置；发布失败保留已保存 desired 值并返回错误，客户端只读回查、不重放未知写入。旧专属兼容入口仍待完整替代验收后退役。编译后的真实 handler、DTO 和 owner HTTP 测试不等于原生 WebView IPC 或实机工程验收，后两者仍须单独记录。

固定摘要的官方 schema、owner 导出文件、已签名 Skills 资源及其 Agent source 使用 `.gitattributes` 逐文件 `-text` 保留原始字节；签名文件中的 CRLF／混合换行也是文件身份，不能用格式化或自动换行转换改写。2026-10-13 的回归发现既有 Skills source／资源换行漂移，已按原签名 inventory 的长度及 SHA-256 纠正，仅变换换行字节，规范化文本与 HEAD 一致；catalog、签名、publisher 和 Skills 逻辑均未改变。

冷探测维护的原 completion 被 Agent 拒绝时，Host 保留该 owner 的原请求、operation 与待结算回执；正常快照仍可发布完整安装清单及其他插件的连接。该隔离不提供空闲证明、不移除原维护栅栏，也不吞掉契约或全局 Agent 不可用错误。Agent 仍独立校验原 observation 的时效与精确资源；被维护的已开启资源继续阻止新逻辑任务准入，用户关闭该插件后，其他插件的新任务才可按最新配置正常准入，旧资源保护不变。

维护请求关联冷观察时还须匹配原安装的 connector、generation 和 resource；仅资源引用相同不能把已卸载安装的终态观察借给同版本重装。未确认的 begin 请求在既有 `MaintenanceAttempt` 中保留最初 connector/generation，重试只沿原身份核对，不重新按资源猜测 owner；Agent 的 generation 与维护回执校验保持有效。

### 官方市场刷新与安装授权

Windows 安装存储以独占 `host.lock` 的实际文件句柄解析物理根目录；AppData 文件重定向不能造成锁文件与包删除边界分属不同目录。锁文件拒绝 reparse point 和非普通文件，包路径仍逐级检查并严格限制在该唯一根下。卸载中断后的 journal 不构成维护授权：仅 Prepared，或已进入 RemovingAssets 但完整签名制品仍可复验的事务，允许沿原操作身份向当前 Agent 重新申请维护；部分移除继续拒绝重新授权；同一 Host 保留原维护授权且 Store／原生投影精确不变时，原事务可沿现有剩余资产验签继续删除。实际原生投影归一化仍要求完整签名制品。原生卸载、资产移除和维护结算均经现有 owner，不清空 journal 来修复状态。

Stable 静态视图可包含已签名制品中的根级 Markdown 文档（如 README 引用的 ORIGIN.md）；构建端保留原字节并验证链接闭合，Host 仍要求签名 inventory、路径／大小／摘要与 Manifest 绑定。运行目录或二进制不会因文档规则获得发布或执行权限。

官方市场通过同一个长期存在的 verifier/cache owner 刷新：启动时进行一次有界后台刷新，用户显式刷新使用无参数 `refresh_plugin_marketplace` IPC；普通 list/get 和 lifecycle event 不触发网络请求。IPC 不接受 URL、公钥或信任根。已认证 header 的撤销及 checkpoint 先保留，再下载同一不可变 commit 的完整 Stable 视图；后续下载失败不能恢复旧授权，也不能抹掉仍可用的离线目录。

安装在异步下载、暂存及维护等待结束后，由 Installer 事务锁保护校验及资产准备；哈希、复制、Yak、完整读回和清理不持市场锁。最终 records 保存回调才短暂取得同一信任 owner 锁，重新读取当前时间、校验精确 receipt／根字节并同步保存。锁序固定为 Installer → market，回调不得重入这两个 owner。校验拒绝只有在原 records 未变、本操作新建资产与暂存已安全清理、aborted journal 已保存时才证明可补偿；预存目标目录与结果未知均保留原有保护。普通插件关闭保留旧 Run 的资源；已知硬撤销则使用现有 Agent drain 阻止新调用，保留在途执行、scope 与结果未知的结算责任，不以重启或重放工程操作代替结算。Host fixture、浏览器测试和编译通过仍不等于生产签名制品的原生 UI 或真实工程软件验收。

目录、详情与配置的只读投影复用同一安装记录，只定向读取签名 inventory 绑定的 Manifest、配置 Schema 和工具 preview，并在返回前重新校验当前硬信任。Manifest 必须与已接受的根原文精确一致；这些查询不遍历整个 Python runtime，也不创建 connector 或授予执行资格。实际启动、配置修改、资源准备、publication 和维护仍使用完整资产校验；界面可读不代表损坏 runtime 可以执行。debug 控制诊断只记录有界响应中固定白名单的错误类别，不记录响应正文、描述符或凭据。

显式 RFEM application-info 诊断复用同一控制客户端，但单独采用 20 秒请求上限，以接收 Agent 内部 15 秒 discovery／只读操作预算的结果与清理；其他控制请求保留原上限。超时仍是未知结果，不自动重发、续作认证或推断 Key 错误。debug 构建只记录固定阶段标记以区分资源准备、维护准入与诊断返回，不记录密钥、参数或返回正文。

同一 Manager 在等待后台 reconcile 时继续核实已确认 Host revision 的存活；定时 tick 只尝试短暂取得 publication 锁，忙则由现有 publisher 自身续租，不能等待被暂停 reconcile 持有的锁。续租失败撤回 attachment 证明，但不取消或重启尚未结算的维护 future。命令的慢资产验真使用 blocking worker，返回后复核原 Store revision；secret-slot 检查复用本次已验证 Manifest，不建立长期信任缓存。租期与工程观察的新鲜度是不同约束，不能用 Host 存活刷新旧 idle 或未知执行结果。

原生安装完成后，Manager 先通过既有 publication writer 采样并发布实际资源观察，再用原 maintenance operation 结算安装结果。Yak／资产验证可能超过原观察期限；顺序不能反过来，也不能靠续租将旧 idle 视为新证据。安装记录提交、等待用户正常重启、Agent 接受维护结算和工程连接就绪是不同事实；结算失败保留错误，不重新执行已完成的原生安装或工程动作。

Yak 卸载命令返回错误后仍须独立运行官方 `list` 读回：目标包已缺席时，结算原原生安装记录，不重发卸载；仍存在或读回失败时保留错误与 journal，不宣称完成。包清单中的移除与当前 Rhino 进程卸载已加载程序集是不同事实；[McNeel 官方说明](https://developer.rhino3d.com/guides/yak/installing-and-managing-packages/)要求下次正常启动才识别卸载，Host 不强制重启软件。

### 显式候选验收构建

固定调试 fixture 配置的 `marketplaceSequence` 缺省为1，只接受1至 `MAX_REVISION`。更换候选集合时显式递增，签名快照沿现有市场缓存与反回滚 journal 验证，不清空信任记录；旧序号会被拒绝。它与每个 package／variant 的 `releaseSequence` 是两个独立计数器：新资产必须使用递增的发行序列，改变内容的插件版本也必须提升，再走正常更新事务。卸载／重装不能绕过已认证发行历史对同序列不同摘要的拒绝。调试字段不改变标准插件身份或正式 Stable 发布权限；不得清理信任记录来接受变更后的同版本 ZIP。

`plugin-acceptance` 仅允许 debug 构建显式启用，非 debug 启用会编译失败。该入口从编译时确定的本地 fixture 目录读取真实候选 ZIP 与 receipt，校验长度和摘要后生成临时签名市场；仍走现有 UI、IPC、安装事务及 connector 生命周期。候选状态使用独立目录，凭据仍由 Windows Credential Manager 管理，测试目标必须与正式凭据目标隔离。普通构建不启用此来源，不提供运行时路径、公钥或信任根覆盖接口。候选窗口标识临时签名；其验收证据不证明正式下载、生产签名或 Stable 发布。 固定 fixture 配置可显式选择 `stateProfile: nativeDispatchV2` 进行原生候选复测；缺省 `original` 保持原有目录及凭据目标不变。两种枚举同时选择固定状态目录和 Credential Manager 目标分区，在构造包及恢复安装事务前注入，不读取、复制或清理另一分区的密钥；未知值、空值及路径值拒绝。Profile 在启动时固定，不随市场刷新切换。此隔离不包含全机 Yak、Rhino 或控制管道，新状态初装不能替代旧状态恢复、升级或真实断连重连验收。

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

## MCP config 与 connector

- Tauri 不写 Agent Server MCP config。它只管理 独立官方 `opendesign-plugins` 仓库发布出来的签名自包含 connector artifact，并通过 Agent 固定 Host snapshot/renew/drain route 发布已运行 connector 的 descriptor。
- Shared Host 的安装记录、Host install journal 与 Rhino-native journal 使用带 SHA-256 的 append-only JSONL snapshots：每条完整换行记录是一次可恢复提交，读取忽略未完成尾部、下次写入只截去该尾部；旧版单 JSON 文件仍可读。发布不可变 package 时从 staging 复制到 digest 路径并重新验证，不依赖文件/目录 rename 或 hard link；启动 recovery 只清除未被 active record 引用且未完整验证的本次 partial package。
- Agent Server 通过标准 MCP discovery 读取 connector capability，拥有每 run tool catalog、偏好、approval 与 execution admission；Tauri 不写 tool manifest、allowedTools/disabledTools 或 approval decision。
- Connector 工具可见性由 server-level control 决定；Agent run approval 归 Agent Server。
- Tauri 不 import connector code，不解释 engineering-software business error；安装前只校验签名 release、文件 manifest、配置 schema、SBOM 与签名 tool preview。

Rhino 安装后，Tauri 只通过 Rhino 8 随附的 Yak 安装已验证复合 package，并把状态置为等待用户启动 Rhino 的 `activationPending`。官方 Yak 行为是在 Rhino 下次启动时加载安装/卸载变化；桌面管理器不替用户启动、关闭或重启 Rhino。Rhino 启动后，Tauri 通过当前用户受限 named pipe 先核验内核 peer PID、Rhino image/build、Bridge GUID/protocol/contract/capability identity，再接受认证 registration；随后把已认证的原生 peer 交给统一 connector connection controller；Host 不另存 Rhino 软件连接状态。Windows Rhino peer process handle 同时需要 `PROCESS_QUERY_LIMITED_INFORMATION` 和 `SYNCHRONIZE`，因为身份核验还会调用 `WaitForSingleObject` 判断进程是否仍存活。代码不绑定当前 Rhino 文件、OpenDesign Workspace 或多个 Rhino instance。关闭 Rhino 后撤销 attachment 并回收 connector，但保留 Rhino 进程控制权给用户。

Yak 的 `install`/`uninstall` 输出只用于诊断，不属于 Host 协议；操作是否成功由 Yak 进程退出状态决定，截断或非 UTF-8 的提示文本不得推翻成功结果。只有 `list` 的 stdout 会进入 Host 状态解析：输出必须有界、完整，包名和版本按固定 ASCII 字节解析；目录可使用本机代码页，不能要求整段 stdout 为 UTF-8。stderr 始终有界读取并丢弃。这样可避免中文用户目录或本地化安装日志被误报为 `invalidContract`。

Rhino 更新/卸载会先停止新的 Agent admission、bounded-drain 已进入调用、提交移除 Rhino connector 的 Host snapshot，再停止 connector、失效 Bridge generation/token，最后才允许 Yak 修改 package。若本地 session 清理超时或已配置 Agent 的 Host snapshot 未确认，操作会在 Yak 变更前失败；Rhino 本身保持运行，UI 仍要求用户自行重启以加载/卸载 package。

Agent Server 使用标准 MCP discovery 获得实际 connector tool catalog；`run_command`、`execute_rhinoscript_python_code` 与 `execute_rhinocommon_csharp_code` 默认 disabled，启用偏好不等于授权，实际执行仍受 Agent-owned permission/approval gate。Connector dispatch 后若连接丢失，结果为 `resultUnknown` 且不自动重放。

### Release download 与出网

- 安装只下载 compiled catalog 固定的 HTTPS asset URL；跳转只允许一跳且目标必须是 `release-assets.githubusercontent.com` 上的 credential-free URL。URL、method、headers 与代理都不可由 WebView 提供。
- 下载走操作系统配置的代理（reqwest `system-proxy`），因为受限网络中的主机可能只能经该代理访问 GitHub；请求本身不带任何凭据，代理值不进入 IPC、log 或 error。解压前必须同时满足签名 release 的 byte length 与 SHA-256。
- 失败分类保持可区分：`downloadFailed` 表示从未取得可用响应（连接/代理/TLS 或读取中断），`downloadRejected` 表示来源返回了非 2xx 状态、超长响应或不可接受的跳转位置，`artifactMismatch` 表示响应长度可接受但字节与签名不一致。三者都是 safe category，不得把上游 error message、代理地址或原始 URL 暴露给 WebView 或 Agent。
- 确定性测试使用 loopback fake origin 覆盖上述分支；真实网络下载另行以 opt-in `PLUGIN_DOWNLOAD_NETWORK_SMOKE=1` 的 ignored test 取证，不得把 fake-origin 结果表述为真实代理链路证据。
- GitHub release 下载保留 Reqwest system proxy；只访问本机固定 loopback route 的 Agent/API/control client 用 `.no_proxy()`，不把带本机 bearer 的控制请求交给系统代理。loopback 单测也注入 no-proxy client，避免它们由开发机代理配置决定结果。

### 官方插件市场的验证与接线边界

- `plugins/host/marketplace.rs` 提供固定官方仓库的签名市场验证／缓存基础能力。刷新只解析一次 `main` 提交，再从该不可变提交读取标准市场、签名 snapshot 和完整 `published/` portable 视图；开发中的插件根不能替代 Stable 视图。同一manager的通用V2投影／安装准入使用该验证结果，并将原签名与接受事实传入startup v3 安装事务；旧active WebView命令仍显式使用legacy facade，客户端切换归后续接线。
- `resources/plugins/publisher-trust.v1.json` 是编译进 Host 的单一受保护签名策略：公钥、发行插件范围与市场签名用途在同一 typed policy 中校验。它不注册 connector、软件 routine 或插件身份，不接受下载内容提供的新信任根。测试签名根不进入 production 策略。

签名只接受受保护 Host 策略中的当前公钥。开发期旧安装已通过正常 Host 卸载和维护结算退役，现仅使用两把独立 Ed25519 公钥：`rfem-publisher-v1`／`rhino-publisher-v1`；旧 RFEM ID、Rhino 旧公钥与 `previousPublicKeys` 支持已删除，不提供 alias、fallback 或宽限期。parser 验证有界合法 ID、固定官方仓库及软件包用途范围，不能从下载内容学习信任根。旧签名负例仅作拒绝回归，不构成受信配置或兼容安装。旧 bundled catalog 已无发行条目，正式发行仍由单一签名市场决定。独立插件仓库的公钥导出仅用于签名工具核对，不向 Host 注入信任；私钥只由受控签名流程持有，不进入 Host、安装记录或仓库。后续变更信任根需显式授权；不得原地改写收据或接受目录自带公钥。

- 市场 cache 与已认证信任 checkpoint 复用既有 snapshot journal，职责分别是展示已验证字节与保留已知授权版本／撤销。已知新版本的视图刷新失败，不能让旧 cache 继续授权新安装／更新；原字节可保留供展示。仅 cache 损坏不丢弃已经认证的撤销，trust 自身不可验证则拒绝授权。撤销仅匹配已认证插件身份与制品摘要；旧安装授权 TTL 到期不抹掉真实撤销。
- 市场签名证明 portable 视图字节及根发行字段／工具预览绑定；它不代替安装制品的完整 `files.json` 验证。安装事务验证全部制品文件后，将资产 `plugin.json` 与市场已验证根的原字节核对；复用目录、copy后read-back及恢复也不能跳过此检查。离线已安装信任需要 Host 原接受记录、原签名、实际目录完整性与当前兼容检查；cache 中存在条目不能表述为已安装或已连接。

### 通用 connector 启动与软件连接

- 受管 connector 只使用 startup v3 bootstrap 和 Host 管理的有界双向管道。v1/v2 不存在运行连接 fallback；安装记录的历史读取不代表旧 connector 协议仍可启动。Host 通过相同 `connect_plugin` 入口处理首次确认、定期确认与用户手动连接。
- `SoftwareConnectionController` 是两个插件共用的连接状态和重试 owner。状态只来自 connector 对工程软件的真实确认事件；MCP ready、Agent attachment、进程存活、权限或安装状态不能伪造 Connected。列表和详情从相同 Host snapshot 读取。
- Connector 启动后首次确认；成功后每 120 秒检查。临时错误以 5/10/20/30/60 秒退避并加 ±20% jitter，封顶 60 秒；单次操作最多 15 秒，连接证据超过 600 秒显示待确认。软件未启动、缺少必需 Key／明确认证拒绝、缺原生插件、兼容与信任失败属于硬条件，停止自动检查，用户处理后显式重连才解除暂停。
- 连接确认与安装、凭据修改、Agent maintenance、ExecutionGate 和工程工具分离。手动连接不得扫描完整制品、申请维护授权、重启健康进程、写入配置或执行工程命令；现有安装 journal、授权与 unknown-result 防护继续有效。
- RFEM connector 仅用 Dlubal API `Service.get_application_info` 取得确认，并在清理时调用 `Service.close_connection`。不得调用 Core、model、calculation、results、script 或 export 方法。Rhino connector 通过其认证 Bridge 做最小 software confirmation；Host 只把认证 peer 变更转发给共同控制器，Rhino 适配层不另建状态机或定期 scheduler。
- Agent 继续通过标准 MCP discovery 获得工具；softwareConnection 仅表示 connector 与本机工程软件已确认通信，不替代启用权限、任务审批或工程后条件。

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
