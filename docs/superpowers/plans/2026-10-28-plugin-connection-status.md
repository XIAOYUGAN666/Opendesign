# 统一插件与本机软件连接 Implementation Plan

> **执行状态：**用户已批准本计划，当前在现有源码上串行执行。禁止使用子智能体。复选框只在对应实现和验证实际完成后勾选；已有无关工作树改动保持不动。

**Goal:** 用一套通用连接控制、状态与重试机制替换 RFEM／Rhino 的两套应用侧连接逻辑；启用只控制智能体使用入口，连接只确认插件与本机软件通信。

**Architecture:** Host 监督受管 connector，并通过有界双向匿名管道发送固定连接控制、接收软件连接事件；connector 实现同一软件适配接口。Agent MCP attachment、维护／ExecutionGate 与软件连接独立。Host 只维护一个通用连接协调器，不按 package ID 选择连接策略。

**Tech Stack:** Rust／Tokio／schemars／Tauri、独立 Python connector／官方 SDK／现有 JSON Schema validator、Rhino .NET Bridge、React／TypeScript／Jest、pytest、Tauri MCP。

**Spec:** [已批准的统一插件连接 Spec](../specs/2026-10-28-plugin-connection-status-design.md)。本计划替换原 `2026-10-28-plugin-connection-status.md` 的失效实施内容。

**命名规则：**正文统一称 `connector`；类型按语言约定使用 `Connector`。文件清单采用命名收敛后的目标路径，现有目录与符号先在任务 0 中通过 Git 重命名和同步引用到位，不把目标路径冒充当前已存在文件。

## 全局约束

- 用户已批准在现有源码上执行本计划；不得另建隔离工作树，不创建提交。RFEM 仅允许本计划列出的 Service 方法，不调用 Core／模型／计算／结果接口，不检查账户额度。制品发布与本机更新按任务 9 的既有授权和发布门槛处理。
- 主仓库 `D:\AI\Opendesign`，插件仓库 `D:\AI\opendesign-plugins`；两个仓库均有大量未提交修改。先记录逐文件基线，只改本任务代码，不 reset、clean、覆盖、暂存或提交无关工作。
- 已连接后的真实检查周期 **120 秒**；暂时故障退避 **5、10、20、30、60 秒**，封顶 60 秒，jitter ±20%；每次主动确认最长 **15 秒**；无有效会话活性且成功证据超过 **600 秒**转无法确认。均使用单调时间。
- 软件未启动、缺凭据／明确凭据无效、缺内插件、版本／信任问题为硬条件：停止自动连接请求，用户处理后手动重连。不得让另一个旧重试循环偷偷继续尝试。
- connector 首次启用或显式连接时启动；关闭启用只撤回智能体入口，已启动的软件连接继续监测。未启用也可以手动连接，不能因此开放 Agent 工具。
- 只保留新连接路径。允许复用软件 SDK、原生身份认证及安装组件；不保留旧诊断调用、插件专用调度器、状态 fallback、feature flag 或旧 IPC alias。
- RFEM 自动／手动连接只允许 `get_application_info`、`close_connection` Service，包括构造、版本检查和清理的隐式调用；禁止任何 Core、模型、脚本、计算或结果调用。不重新调查已确认的 Service 计费规则，不做账户额度变化验收。
- 普通工程工具继续走标准 MCP，Host 不成为工具代理。connector 项目独立，不创建根 Python 环境、不 import 兄弟 connector 或 Host／Agent 私有实现。
- 维护授权仍保护真正的安装、更新、卸载、凭据变更和未知工程执行结果；删除“连接检查依赖维护”的耦合，不删除工程安全保护。
- 前端状态来自 Host 校验投影，connector 拥有软件事实；模型回答、MCP discovery、connector 心跳及端口开放不证明软件已连接。
- 不擅自停止用户工程软件、修改模型、重放工程操作或清除未知写入标记。真实退出／重启验收使用专用可控进程／文档；否则记录限制。
- 若新制品需公开发布，先完成候选、签名、摘要和来源审查，再按已有会话授权及仓库发布规则处理最终发布；不得把过去 Rhino 0.1.18 的发布授权扩大到任意新制品。本轮只规划这些交付步骤。

## 当前实现证据与必须解决的断点

1. `host/runtime.rs` 的受管进程启动实现 写启动文档后关闭 stdin；connector 读取 EOF。当前并不存在可复用的长期双向连接控制，必须同时改 Host 和两个 connector 的启动协议。
2. `manager.rs::verify_connection_inner` 通过维护 grant、Credential Manager 验证记录、Agent `verify_read_only` 和 RFEM 工具获取连接结果；这使 Run／审批阻断软件检查。
3. `run_connection_checks`、`automatic_rfem_identity`、`dlubal_rfem/service_policy.rs` 和 `connection_observation.rs` 是 RFEM 专用检查链；Rhino 的 `run_rhino_bridge_listener`、`observe_rhino_native_peer` 和 `rhino/lifecycle.rs` 另行编排连接。
4. 当前受管进程准备函数将软件、凭据、原生上下文、connector 与 Agent 准入串在一起。仅更改按钮或诊断函数不能满足 Agent 离线仍能连软件。
5. RFEM `RFEMSession.connection()` 持有串行锁，当前应用信息工具遇占用返回 `resourceBusy`；需要安全调度与真实软件会话证据，不能简单移除锁或另开不受控会话。
6. Rhino connector 当前 execution 启动要求 `nativeContext` 已存在；必须允许 connector 先启动，再接收已认证原生 peer，不能因 Rhino 未启动而启动失败。
7. 前端 `plugin-error-guidance.ts` 结合旧连接字段、freshness 和 Agent ready 推断徽标；详情的 RFEM 配置面板与 Rhino按钮调用不同路径。全部需要切到唯一投影。

## Review Focus

| 最易漏掉的输入／竞争 | 必须保持的行为 | 所属任务 |
| --- | --- | --- |
| Agent 离线、插件停用但用户点连接 | 软件可连接；不开放智能体工具 | 任务 4、5、6、7 |
| 手动点击、周期检查、迟到旧 connector 事件重叠 | 每个当前资源只有一次检查；旧事件不能覆盖新会话 | 任务 1、2、6 |
| RFEM 长操作占锁超过确认 deadline | 不另开危险会话、不关闭在用连接、不变成任务占用错误 | 任务 3、6 |
| 硬条件暂停后软件自行启动或系统唤醒 | 不被残余调度器重新激活；用户点重连才恢复 | 任务 6 |
| 更新中保留未知执行，旧制品无新协议 | 保留执行证据、阻止不安全替换；提示升级而非调用旧连接链 | 任务 4、5、8 |

## 契约与文件边界决定

### 通信决定

采用 connector 新启动协议 `schemaVersion=3`，原生软件 peer 协议另有版本，不与 Agent API 版本混用。

- 沿用 Host 拥有的匿名 stdin／stdout 管道，改为每帧一行 JSON；启动第一帧上限 64 KiB，后续控制与事件每帧上限 16 KiB，拒绝超长、非有限数、重复键、非法身份和未知字段。
- 第一帧是启动输入；connector 按行读完，不再等 EOF。Host 保留唯一串行 stdin writer；stdout 只有一个 reader，按封闭 union 分派 ready、execution、connection 和完成事件。任何其他 stdout 日志都视为协议错误。
- 连接命令固定为 `EnsureSoftwareConnection`，含 operation ID、cause（startup/manual/periodic/recovery）、绑定身份和 15000ms deadline；另有 `CancelConnectionCheck`，只取消尚可取消的只读确认，绝不取消工程调用。
- Host UI 读状态只读协调器快照，不每次打开页面发起 SDK 请求。connector 产生 `SoftwareConnectionChanged` 和 `ConnectionCheckCompleted`；终态与事件序号必须匹配该 generation。
- 必要原生传输通过 `NativePeerChanged` 私有帧提供／撤回已经验证的 peer；配置和凭据仅在受控启动／配置交接中传递，不能放进普通连接命令。
- 一个 connector 连接控制面，一个软件适配对象；Host 定时器唯一，connector 不自行另起重试循环。connector 对真实软件断开、成功通信和已认证会话活性发事件。
- 不新增 Web 服务或任意 URL，不把连接命令注册为模型工具，不给 Agent 新增软件检查权限。

### 权威类型

在 `apps/desktop/src-tauri/src/plugins/host/connector_control.rs` 定义并导出 `ConnectorBootstrapV3`、`ConnectorControlCommandV1`、`ConnectorEventV1`、`ConnectionBindingV1`，以及 union 所用的 `EnsureSoftwareConnectionV1`、`SoftwareConnectionChangedV1`、`ConnectionCheckCompletedV1`。在 `host/types.rs` 定义公共 `SoftwareConnectionViewV1`、`SoftwareConnectionStateV1` 和 `PluginViewV3`。

- Binding：安装／发行摘要、connector ID、connector generation、配置／凭据 revision；软件实例身份由 connector 确认，以不透明安全 ID 上报，不将路径或账号标识投影到 UI。
- View：四态 `disconnected/connecting/connected/unconfirmed`、固定 reason、`retryDisposition=none/automatic/userAction`、是否已有尝试、最近检查／成功时间。检查调度时钟属于 Host；软件事实序号属于 connector，不互相伪造。
- connector 内部适配接口：`async ensure_connection(deadline, cancel) -> AdapterConnectionResult`，结果为 `confirmed/blocked/transient/deferred/unconfirmed` 之一；`deferred` 只表示本次尚无新结论，不能刷新软件成功时间。每个适配通过同一 stateless wire codec 编码输出。
- Python wire validation 直接消费 Host 导出的 JSON Schema，复用各项目已安装的 `jsonschema`；只允许本地 `$ref`。codec 由单一构建模板生成到两个独立包，模板不含状态机、计时器或软件业务逻辑；无根级共享运行环境、无跨包 import、无两份手工 wire Schema。
- 已有 `mcpReady`、`engineeringReady` 如仍被非连接功能使用可作为独立 Agent readiness 保留，但不得再参与 `softwareConnection` 的计算或徽标。删除旧连接 State/Freshness/Observation DTO及其消费；凭据 presence/revision 归配置投影，不再扮演软件状态。

## 任务 0：冻结替换边界与恢复可验证基线

**Files:** 两仓库当前涉及文件；本计划；Spec；最近 AGENTS 和模块架构。只读记录不写永久清理脚本。

- [ ] 记录两仓库当前 HEAD、远端与本机插件精确版本、相关文件 diff。注意插件本地 checkout 与已发布 Rhino 0.1.18 源码可能不同，不能直接 reset 或用旧 checkout 覆盖远端成果。
- [ ] 运行 `graphify query "plugin connection connector lifecycle"`；读取 Desktop、Tauri、Agent 作用域说明，以及插件仓库 `AGENTS.md` 和 `docs/releasing.md`。
- [ ] 保存针对本任务的可恢复补丁／基线到仓库外临时目录；确定实际修改清单。不得把所有 dirty 文件视为本任务代码。
- [ ] 统一项目自有 connector 命名：两个插件源码目录统一为 `plugins/<id>/connector/`，同步自有类型、函数、Schema、构建脚本、测试、发行输入和说明中的引用；使用 Git 重命名，不复制旧目录、不留别名或兼容入口。清理应用内对连接器旧称的用户说明。第三方模型服务、依赖库的固定术语和接口不属于本次重命名；已发布制品不修改。
- [ ] 先运行现有 focused tests 记录原有失败。后续每个任务先加失败用例、观察对应失败，再实现、复测；禁止把原有失败写为本次通过。

## 任务 1：建立唯一公开契约和新 connector 控制协议

**Files — 主仓库：**新增 `host/connector_control.rs`、`tests/plugin_connector_control.rs`；修改 `host/types.rs`、`host/mod.rs`、`commands.rs`、`tools/export_plugin_contract.rs`、`scripts/generate-plugin-contracts.mjs`。

**Files — 插件仓库：**修改 `scripts/import_contracts.py`；新增 `scripts/generate_connector_control.py`、`scripts/templates/connector_control.py.tmpl`、`tests/test_connector_control_generation.py`；生成 `schemas/connector-control-v1.schema.json` 和各 connector 包的 `_connector_control.py`。所有路径以各仓库根为基准；下文 `host/` 指主仓库 `apps/desktop/src-tauri/src/plugins/host/`。

**Interfaces:** 导出上一节确定的类型。新增唯一 IPC `connect_plugin(ConnectPluginRequestV1) -> PluginViewV3`；复用安装 Store CAS，响应包含当前连接终态。最终删除 `verify_plugin_connection`、`reconnect_plugin`，无 alias。

- [ ] 写契约用例：v3启动可不含软件／Key／native peer而返回明确 blocked；原始凭据、路径不出现在公共 View；非法帧、过大值、旧 identity／generation 事件拒绝；旧连接 IPC 不在最终 contract 中。
- [ ] RED：`cargo test --test plugin_connector_control`，确认缺少新类型／校验时失败。
- [ ] 实现权威类型、固定 reason／retry 分类、导出器 `--connector-control` 分支；签名 native extension 声明新控制协议和无副作用／不计额度能力。能力声明必须有制品测试证明，不能仅信任布尔值。
- [ ] 更新导入和 codec 生成；codec 带 owner digest，两个包使用相同输入生成，无插件专用连接协议。已有Host聚合导出器包含新模型，不人工维护 TypeScript／Python／Schema 副本。
- [ ] GREEN：`cargo test --test plugin_connector_control`；在插件根 `python -B -m unittest discover -s tests -p test_connector_control_generation.py -v`。实际产生的新类型名称贯穿后续任务，不引入旧字段回退。

## 任务 2：让受管管道支持有界控制与状态分派

**Files:** 修改 `host/runtime.rs`、`host/process.rs`；新增 `tests/plugin_connector_transport.rs`；插件两份 `managed_bootstrap.py` 和生成codec消费。bootstrap测试位于 RFEM `connector/tests/test_managed_bootstrap.py`、Rhino `connector/tests/connector/test_managed_bootstrap.py`。

**Interfaces:** `ManagedConnectorProcess::send_control(command: ConnectorControlCommandV1) -> Result<(), PluginError>`；`request_connection(request: EnsureSoftwareConnectionV1) -> Result<ConnectionCheckCompletedV1, PluginError>`；`subscribe_connection() -> watch::Receiver<Option<SoftwareConnectionChangedV1>>`；`cancel_connection_check(operation_id: Uuid) -> Result<(), PluginError>`。request方法在发送前登记独立完成等待者，不能依赖可能合并状态的watch接收完成回执；已有execution reader继续独立输出执行事实。

- [ ] 写 transport 用例：启动首帧后 stdin 不关闭仍能 ready；execution 和 connection 交错不破坏 reader；重复／乱序完成、EOF、超长帧、timeout 和取消后迟到成功都不产生错误已连接；正常退出后 reader/writer 全部回收。
- [ ] RED：`cargo test --test plugin_connector_transport`；两 connector 各自 `uv run python -B -m pytest -q` 执行上述 bootstrap测试文件。
- [ ] 将 bootstrap 改为按行首帧和唯一writer队列，不重复发送启动凭据；公共投影移除敏感帧，diagnostic日志只记固定阶段／类别。connector保留控制读取任务，server与控制任务随进程生命周期一起退出。
- [ ] 连接取消与工程取消分开；阻塞SDK工作即使超时仍持有自己的锁直到真正结束，不释放在用连接，不叠加相同检查；确认只读操作有SDK级deadline或受控完成回执，不能用协程超时代替线程已结束。
- [ ] GREEN：重复 focused transport／bootstrap测试；验证工程执行观察丢失仍保留原安全语义。

## 任务 3：RFEM 实现统一适配，保留安全串行

**Files — 插件仓库：**新增 `plugins/dlubal-rfem/connector/dlubal_rfem_mcp/rfem/software_connection.py`、`connector/tests/test_software_connection.py`；修改 `rfem/session.py`、`rfem/model_operations.py`、`core/server.py`、`managed_bootstrap.py`、现有 `tests/test_connection_service_contract.py` 与生命周期测试。

**Interfaces:** `RFEMSoftwareConnection.ensure_connection(deadline, cancel) -> AdapterConnectionResult`；成功SDK通信、软件退出或明确认证失效向同一适配记录事实并触发 connection event。普通业务应用信息工具需要保留时只调用同一适配／session实现，不维护另一份连接状态。

- [ ] 写用例：Key存在／缺失、软件未启动、API启动中、认证拒绝、Service成功、deadline；Run模拟持锁但新近真实软件通信有效时仍connected；证据过期则deferred/unconfirmed，绝不抛出“结束任务”。
- [ ] 扩展假的官方gRPC服务记录所有method，测试构造→版本检查→确认→清理仅有允许Service，Core调用立即失败；软件未启动时不得读取模型来判断存在。
- [ ] RED：从本connector运行 `uv run python -B -m pytest -q tests/test_software_connection.py tests/test_connection_service_contract.py`。
- [ ] 使用原官方SDK和串行锁。在锁空闲时做有界Service确认；忙碌时复用仍有效的真实会话证据或返回deferred，安排同一个Host调度器后续确认，不另开会话、不解锁、不close正在使用的Application。
- [ ] 将 `_verified/restriction` 与软件连接事实收敛到适配owner；真实响应、认证失败和软件实例更换可更新事实，connector心跳／执行状态running不能刷新success时间。RFEM可用性前置检测由connector适配负责，Host不保留RFEM专用自动检查白名单。
- [ ] GREEN：上述 focused tests；再运行本connector完整 `uv run python -B -m pytest -q`、`uv run ruff check .`、`uv run mypy .`。此阶段不调用真实RFEM，不消耗额度。

## 任务 4：Rhino 接入同一适配与通用原生 peer 传递

**Files — 主仓库：**新增 `host/native_peer.rs`、`tests/plugin_native_peer.rs`；提取并替换 `rhino/bridge_control.rs` 中可复用的认证／连接证据传输，保留必须的Windows身份核验；修改 `manager.rs` 原生安装整合点。删除 `rhino/lifecycle.rs` 的应用连接状态机及其连接专用消费，不删除Yak安装与未知执行保护。

**Files — 插件仓库：**新增 `plugins/rhino/connector/rhino_mcp/software_connection.py`、`connector/tests/connector/test_software_connection.py`；修改 `managed_bootstrap.py`、`bridge.py`、`server.py`；需要协议对齐时修改 `native/BridgeController.cs` 及相应原生协议测试，保留0.1.18只读回调修复。

**Interfaces:** `NativePeerBroker::register(NativePeerExpectation)`、订阅 `NativePeerChanged`；Host以签名组件／本机验证证据构造Expectation，broker不按package名编排重试。`RhinoSoftwareConnection.ensure_connection(deadline,cancel)` 消费已认证peer，建立／确认真实Bridge通信。

- [ ] 写用例：connector无Rhino、无nativeContext仍可启动并blocked；Host收到新peer后只更新私有上下文，硬条件暂停仍需用户重连；认证Bridge可达但Agent缺失或旧工程结果unknown时，软件connected和工程禁止准入可同时存在。
- [ ] 写原生broker用例：错误用户／权限级别、PID复用、模块摘要／构建／签名不匹配拒绝；peer断开撤回；旧peer不能覆盖新安装；不能单靠声明版本或监听端口确认。
- [ ] RED：`cargo test --test plugin_native_peer`；connector `uv run python -B -m pytest -q tests/connector/test_software_connection.py`；原生 `dotnet test plugins/rhino/native/tests/RhinoMcpBridge.Tests.csproj -c Release` 按项目当前build identity准备要求执行。
- [ ] 将固定Rhino的连接循环改为通用broker注册／事件传递，动态peer上下文不需要重建健康connector或Agent。若需新native握手，统一为签名native组件可复用的协议并更新两端、导出和verifier，不保留旧连接listener并行运行。
- [ ] connector仅用经过认证且有界的软件端响应／活性确认连接，不执行几何、脚本或GH求解；unknown执行标记只限制工程派发，不可借connected清除它。软件已退出即更新连接原因。
- [ ] GREEN：focused tests、两目标原生构建及原生suite、connector完整pytest／Ruff／mypy。需要固定pipe的测试使用隔离名称，不能因日常OpenDesign运行而跳过关键协议覆盖或杀掉用户进程。

## 任务 5：拆开 connector 启动、凭据交接与 Agent 接入

**Files:** 修改 `manager.rs` 的受管进程准备函数、`set_enabled`、`configure_agent`、配置保存／生命周期恢复；`host/secrets.rs`、`host/installer.rs` 仅调整必要owner边界；新增 `tests/plugin_software_runtime.rs`。

**Interfaces:** 新 `ensure_connector_runtime(&self, package_id: &str, expected_revision: u64) -> Result<Arc<OwnedConnectorRuntime>, PluginError>` 只准备可信进程和控制通道；`ensure_agent_attachment(&self, runtime: Arc<OwnedConnectorRuntime>) -> Result<(), PluginError>` 单独消费runtime。`OwnedConnectorRuntime`由Host管理进程／control与可选Agent attachment，不含Agent运行状态。`host/secrets.rs` 定义不可序列化的 `BootstrapOwnerPermit`，绑定安装、目标generation、配置／凭据版本和所属进程；`read_for_bootstrap(&self, permit: &BootstrapOwnerPermit) -> Result<BootstrapCredentials, PluginError>` 返回沿用现有零化包装、无Debug/Serialize的凭据集合，不要求Agent存在。

- [ ] 写用例：Agent未启动且Key已保存仍能启动connector和Service连接；缺Key进程可报告明确原因；disabled手动连接不发布Agent tools；关闭enabled不停止当前连接任务。
- [ ] 写竞争用例：凭据revision更换不能把旧成功沿用；存在旧未知工程资源时不得以新bootstrap权限销毁／重放／替换它；连接可独立报告但Agent接入继续拒绝不安全执行。
- [ ] RED：`cargo test --test plugin_software_runtime`；原 `manager_installed_tests.rs` 中对应维护和凭据竞争测试继续覆盖。
- [ ] 拆分初始凭据只读与真正凭据更换：初始读由Host的签名、身份、revision、owned-process范围保护；更换／更新／卸载继续现有维护授权。不要把所有maintenance移除，也不要把Agent缺失当成软件连接失败。
- [ ] 安装、进程重建仍完整验库存；同runtime的连接确认不重扫安装、不触发技能同步，不为一次检查读写Credential Manager验证记录或持有全局mutation锁等待SDK。
- [ ] GREEN：本任务tests与现有凭据／更新／未知执行测试；证明新的连接路径没有Agent runtime调用。

## 任务 6：替换为唯一连接协调器与统一 IPC

**Files:** 新增 `host/software_connection.rs`、`tests/plugin_software_connection.rs`；修改 `manager.rs`、`commands.rs`、`lib.rs`、`build.rs`、capability注册与generated permission；复用 `host/wake_notification.rs`。任务结束删除旧 `host/connection_scheduler.rs`、`host/connection_observation.rs`、`dlubal_rfem/service_policy.rs` 及专用连接字段／方法。

**Interfaces:** `SoftwareConnectionController::ensure_connected(binding,cause)`、`observe(event)`、`wake()`、`snapshot(package_id)`；`connect_plugin` 调用该controller，启动恢复与120秒检查调用同一个入口。任务1定义唯一public View。

- [ ] 表驱动测试四态、120秒周期、600秒证据上限、5/10/20/30/60秒退避、15秒确认上限；后台成功检查不闪connecting，明确断开立即撤回，软件忙碌不归类断连。
- [ ] 测试硬条件后推进1小时、软件启动事件、睡眠恢复，自动SDK调用计数仍不增加；用户手动重连只触发一次并可解除暂停。
- [ ] 测试手动与后台单飞、快速双击、取消后迟到事件、版本更换／进程退出、不同插件并发；第三个无专名fixture适配不改Host代码即可运行全部状态用例。
- [ ] RED：`cargo test --test plugin_software_connection`。
- [ ] 用单一controller替换旧调度和临时connectionConditions／flight等专用字段；wall clock只展示，revision变更后检查binding。暂停无排队补偿；普通系统唤醒不可绕过userAction暂停。
- [ ] 健康连接的手动ensure只确认／复用，不重启进程。临时失败自动恢复，不终止工程调用；只有受保护的生命周期操作能替换runtime。
- [ ] 接通唯一 `connect_plugin`，响应在本次完成／有界超时后返回Host当前View，不返回“已发送”即成功。UI读取不会发SDK请求。
- [ ] GREEN：任务1/2/4/5/6的Rust focused tests；旧API注册、旧逻辑及专用测试同步删除／替换，不留fallback。

## 任务 7：前端统一展示，Agent 删除软件诊断职责

**Files — Frontend:** `src/lib/plugins/client.ts`、`plugin-error-guidance.ts`、生成契约；`plugin-detail.tsx`、`plugin-configuration-panel.tsx`、`plugin-item.tsx`、`plugin-runtime-connector.tsx`、fixture及相关 `__tests__`；新增／更新 `plugin-connection-status.test.tsx` 和 `plugin-action-concurrency.test.tsx`。

**Files — Agent:** `app/control_api/plugin_runtime.py`、`app/agent/plugin_runtime/diagnostics.py`、`registry.py`、`types.py`、`scripts/export_plugin_runtime_openapi.py` 及对应diagnostic/maintenance测试。

**Interfaces:** `PluginHostClient.connect(request) -> Promise<PluginViewV3>`，仅一个连接动作；Agent只接收正常Host snapshot，保留工程维护和执行接口。

- [ ] 写UI测试：不论package名、enabled或Agent connection状态，软件徽标只读`softwareConnection`；四态和固定原因；纯技能包无按钮；唯一按钮始终为“重新连接”；无任务结束／旧更新提示。
- [ ] 写并发测试：A连接中不禁用B，不禁用无冲突权限操作；成功清除旧连接错误；页面切换、当前binding改变后迟到结果不覆盖；保存Key不再调用旧verify入口，后续连接仍经过统一入口。
- [ ] 写Agent测试：旧软件diagnostic routes不存在；存在Run／审批时独立connector连接不申请maintenance；disabled仍不可供新任务使用，重新enabled不擅自恢复或重放旧工程调用。
- [ ] RED：Desktop运行 `pnpm exec jest --runInBand src/components/plugins/__tests__/plugin-connection-status.test.tsx src/components/plugins/__tests__/plugin-action-concurrency.test.tsx src/components/plugins/__tests__/plugin-configuration.test.tsx`；Agent用自己的 `uv run python -B -m pytest -q tests/agent/test_plugin_maintenance_projection.py tests/agent/test_plugin_diagnostics.py`。
- [ ] 删除前端RFEM／Rhino的连接分支、旧freshness推断和连接区域的Agent错误；配置表单、安装进度及Agent权限仍各归原owner。不要清空其他owner的真实错误以伪造连接正常。
- [ ] 删除Agent `diagnostic`／`diagnostic_v2` 软件连接routes、`diagnose_application_info`、仅为其存在的`admit_verification`和DTO／Host `verify_read_only`。若配置代码仍调用它，先将配置后的确认收敛到新connector入口，再删除；保留正常工程应用信息工具和真正maintenance。
- [ ] GREEN：上述focused测试；`pnpm run typecheck`、适用lint；Agent完整 `uv run python -B -m pytest -q`。重新生成Host／Agent消费契约并检查没有旧连接入口。

## 任务 8：删除核对、契约与制品绑定、长期文档

**Files:** 两仓库生成脚本和Schema、manifest／release build/verifier、`tests/fixtures/fixture-engineering`；主仓库 `docs/architecture/plugin-delivery.md`、Desktop／Tauri架构、Agent架构、`docs/status.md`、原生验收清单；插件README。

- [ ] 增加旧协议拒绝／升级提示测试及第三插件manifest测试；对当前连接能力的新制品要求startup v3。旧签名制品仍可安全识别版本并提示更新，但不启动旧连接协议、不调用Agent诊断fallback。
- [ ] 更新两个connector builder、frozen输入、native能力摘要和verifier；native变化后重建Yak，所有摘要只由实际构建生成。Host公共契约从Rust导出，Agent从Pydantic/OpenAPI导出，插件只通过 `scripts/import_contracts.py` 获取公开字节。
- [ ] 执行源代码调用点审查：最终运行路径中 `verify_connection_inner`、`run_connection_checks`、`automatic_rfem_identity`、旧verify IPC／permission、`verify_read_only`、旧diagnostic routes、旧连接Observation/Freshness和RFEM摘要白名单均无活跃引用；移除仅依赖它们的模块与测试。不能以新wrapper包住旧实现交付。
- [ ] 审查 `run_rhino_bridge_listener`／`observe_rhino_native_peer`：原应用级连接策略已替换为通用broker和controller；留下的任何软件专名仅限确实必要的SDK／安装适配，不得再拥有定时器、四态或重连编排。
- [ ] 保留安装／更新／卸载journal、原生认证、未知工程执行与任务冻结保护；替换测试而不是整文件删除包含其他安全断言的测试。未结束资源走既有恢复结算，不直接删持久化状态。
- [ ] 更新长期文档为新边界、120秒、硬条件暂停、disabled可连接；状态文档只记实际通过证明。不把plan／mock／一次成功调用写成实机验收。
- [ ] 主仓库检查：`pnpm run generate:plugin-contracts`、`pnpm run check:plugin-contracts`（Desktop cwd），适用Rust `cargo fmt --check`／`cargo clippy --all-targets -- -D warnings`／`cargo test`／`cargo check`。只格式化本任务代码；预先存在的失败单独记录。
- [ ] Frontend检查：`pnpm run typecheck`、`pnpm test`、`pnpm run lint`、`pnpm run format:check`、`pnpm run build`、`pnpm run test:e2e`；E2E使用独立 `NEXT_DIST_DIR`，不污染日常开发服务。
- [ ] 插件根先按 `docs/releasing.md` 准备fixture独立环境，再 `python -B -m unittest discover -s tests -v`；两connector各自完整pytest／lint／typing，Rhino双目标原生测试；所有新导出和生成物对账。
- [ ] 两仓库适用path的 `git diff --check`；主仓库 `pwsh -NoProfile -File scripts/check-docs.ps1`；`graphify update .` 更新受影响主仓库AST图。

## 任务 9：受控制品交付与 Tauri MCP 实机验收

**Files:** 使用现有构建／签名发布脚本；更新 `apps/desktop/tests/e2e/dlubal-rfem-plugin-tauri-checklist.md`、`rhino-plugin-tauri-checklist.md` 和共享fixture/E2E。临时产物、截图和调用证据放仓库外。

- [ ] 在干净且已核对的发布源码中制作新版本RFEM／Rhino候选，不能覆盖旧tag或已发布资产。先完成源码／契约／SDK调用审计，再签名、验证精确制品；正式发布按现有最终授权处理，并在发布后匿名下载复验。未获正式发布授权时，先把具体候选准备到可审阅，不能绕过Host信任本地替换安装文件。
- [ ] 通过正常Host更新本机制品；保存并核实模型后才安排必要软件重载。升级完重启OpenDesign，从新实现启动，不同时运行旧／新listener。运行中未知工程资源阻碍升级时报告真实原因，不能强清。
- [ ] Tauri MCP检查“安装→启用→后台自动连接”；详情与列表同状态；停用后软件连接保持，手动连接不开放Agent；再次启用复用健康连接。
- [ ] 在专用可控环境中暂不可用Agent，确认软件连接和按钮仍工作；不得为了证明独立而终止用户正在运行的Agent任务。Run／审批并发使用fixture确定性证明，避免真实工程操作。
- [ ] 分别用可控RFEM／Rhino进程确认：软件未启动显示原因；等待超过120秒和退避窗口均无重复连接请求；用户打开软件后点击重连成功；旧错误消失；已连接再点重连不安装／更新、不重放工程命令。
- [ ] 从已连接开始观察至少一个完整120秒检查周期，记录connector实际Service／Bridge操作与状态；仅真实软件通信更新确认时间。模拟临时transport中断测试自动恢复，原生退出／实例变化测试旧状态立即失效。
- [ ] RFEM真实验收仅调用允许Service；同时检查新制品的RPC方法记录。绝不调用get_model_list、读取模型、计算、结果、脚本或导出，不检查账户余额变化。测试日志仅保留固定方法名和脱敏计数，不留Key／会话账号数据。
- [x] 使用Tauri MCP点击并读回最后连接结果，不用Computer Use；本次读回的是旧制品协议拒绝，不是软件连接成功。
- [ ] 最终交付：列明新软件状态含义、已删旧入口、当前两插件版本、实际测试结果与限制；只有两个插件的软件连接和重连均有相应实机证据才报告完成。

## 审阅与自查结论

本计划覆盖Spec的四态、启用独立、120秒、硬条件暂停、统一接口、RFEM额度、删除旧实现与Tauri MCP验收。最重要的结构调整是：现有启动管道、凭据初始读取、Rhino原生peer传递和Agent接入均需拆开，否则“统一按钮”仍会落回旧逻辑。

按顺序执行任务0→1→2→3→4→5→6→7→8→9；中途单任务测试可验证，但新运行版本在所有接线／删除任务完成前不作为可交付状态。现有用户数据和未结执行保留，旧连接代码一次替换，零兼容路径。

## 执行结果（2026-10-29）

- 统一 connector 源码已实现：Host 统一协调、120 秒健康检查、暂时故障退避、硬条件暂停、一个 `connect_plugin` 入口和一个“重新连接”按钮；RFEM／Rhino 的应用级双连接路径与 Agent 软件诊断入口已删除。RFEM connector 只采用允许的 Service 检查方法。
- Tauri MCP 已对 RFEM 与 Rhino 两个详情页分别点击“重新连接”并读回结果。Debug Host 当前看到的已安装记录为 RFEM `0.1.1`、Rhino `0.1.15`，均被新 Host 判为 startup v3 不兼容；点击后得到“当前插件不支持此操作”。源码根清单为 RFEM `0.1.2`、Rhino `0.1.17`。本次未发 RFEM Service RPC、未读取模型／额度。两个真实软件的成功连接仍未验收。
- 已通过：Rust `cargo test -j1`、`cargo check`、Clippy；Desktop 生产构建、typecheck、lint、插件定向 Jest/E2E；插件根 unittest 110 项；RFEM pytest 206 项；Rhino pytest 452 项及首次并行失败用例的隔离复跑；Rhino native 123 项；connector 定向 mypy/Ruff；契约检查、文档检查、两仓库 diff 检查、任务前端文件 Prettier、新增 Rust 文件 rustfmt 和 AST graph 更新。
- 全量门禁限制：Desktop Jest 702 通过、1 项 SidePanelProvider 失败；完整 E2E 63 通过、6 项聊天／技能引用用例失败、1 项跳过；Agent 定向回归 214 通过、1 项 LangGraph Store HTTP 500。全仓 Prettier 有 12 个文件未通过，`cargo fmt --check` 有多个 dirty Rust 文件未通过；未对全仓运行格式化以免改写其他工作区内容。
- **未完成：**新签名制品的候选、发布、Host 更新、本机安装和两个工程软件连接成功验收。插件发布规程要求来自精确提交的 draft、精确制品摘要与最终 publisher approval；当前主仓库与插件仓库分别有 245、307 项 dirty 状态。本计划明确不暂存、不提交、不隔离，不能把这些源码伪装成已审核的干净发布输入，也不能绕过签名信任直接替换本机文件。见插件仓库 [发布规程](../../../../opendesign-plugins/docs/releasing.md) 的 exact-commit／digest／final approval 流程。

**执行状态：统一源码实现已完成；正式发布和真实软件连接验收仍未完成，不将旧制品拒绝或 fixture 结果报告为连接成功。**
