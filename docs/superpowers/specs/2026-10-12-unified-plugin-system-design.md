# OpenDesign 插件系统统一重构设计

状态：最终 Spec（含 API Key 配置与 Stable 源码一致性契约）已于 2026-10-13 获用户正式批准；既有 Superpowers writing-plans 已完成，现进入按计划实施阶段。本文描述目标设计，不证明其已经实现。

阶段授权：用户正式授权按当前 Plan DAG 完整实施 T01–T36，在当前工作区／已有分支逐任务验收、审查、Commit、Push 和远程 SHA 核实；不重新 brainstorming 或 writing-plans。官方插件仓库在 T06 安全检查后创建，独立历史及 main 已批准；正式 Stable 公开发布和市场收录仍须用户最后确认。历史“本轮只修文档／不实施”表述仅记录此前设计轮次，不撤销本次明确实施授权。

初稿核查：2026-10-12；定向复核与范围修订：2026-10-13（Asia/Shanghai）。本地基线为分支 `005-desktop-agent-product`、HEAD `603e88ccc7a75a977db477289c55a659cd209979` 与本轮读取的工作区内容。聊天展示、知识库、相关架构与测试文档已有用户改动；本轮只修改此 Spec 与本次实施计划，不覆盖这些工作；实施计划基于本轮重新读取的工作区源码。

## 1. 目标、非目标与设计成立条件

### 1.1 目标

OpenDesign 提供一个团队维护的官方 Stable 插件市场，按需安装本地工程软件插件。RFEM 和 Rhino 使用相同的发现、安装、配置、开启、关闭、权限、更新与卸载界面。普通插件在已有宿主能力范围内通过标准包和签名发行数据接入，避免新增插件名称枚举、详情页面和 Agent 工具注册分支。

最重要的约束是 **Run-scoped Immutable Plugin Configuration**：用户发送一条新消息形成一个逻辑任务，该任务及其审批恢复冻结插件版本、工具配置、所有影响 Agent 行为的普通非敏感插件配置及其 revision、插件 Skills；同一 Thread 的下一条新消息获得最新配置。连接失效和硬性安全限制仍按真实状态执行。

### 1.2 非目标

- 不移植 Codex Agent Runtime，不开发第二套 Agent、Thread/Run、Tool Calling、MCP、stream、审批或 checkpoint/resume 系统。
- 不把子智能体改造成插件，不提供第三方市场、用户导入任意插件包、任意 Git/Npm 来源、插件制作或发布入口。
- 第一阶段不接入其他工程软件或远程第三方服务，不提供预发布渠道切换和任意历史版本选择。
- 不开发更新排队或等待工程软件连接的 Run 调度系统，不替用户启动、关闭或重启 RFEM/Rhino。
- 不承诺任意代码位置原地暂停、不承诺外部工程操作 exactly-once、不把一次工具成功等同工程正确。
- 不迁移旧插件数据格式或维护长期兼容读取；保留仍被依赖的安全、安装事务和业务基础。
- 本期基于当前本地开发环境和锁定技术栈；正式部署、多实例／多 worker、PostgreSQL／Redis／Docker 生产设施、商业部署许可验证和正式安装包交付另立任务。
- 不实现关闭桌面应用后继续未完成 Run，不增加退出暂停、协调预算、重启依赖重建或生产灾难恢复；正常运行中的审批暂停／恢复仍是本期必需能力。
- 团队已确认拥有相关授权；许可证与 SDK 授权由团队负责，本期不开展法律调查，也不据此阻断核心开发。软件签名、来源和完整性验证保持。

### 1.3 必须成立的边界

遵循[产品](../../product.md)、[当前架构](../../architecture/overview.md)、[目标架构](../../architecture/target-architecture.md)、[ADR 0012](../../architecture/adr/0012-gate-model-tools-with-action-bound-permits.md)、[ADR 0013](../../architecture/adr/0013-use-tauri-hosted-plugin-runtime.md)和[ADR 0014](../../architecture/adr/0014-use-managed-rhino-bridge-and-yak-lifecycle.md)。

Desktop Frontend 只提交意图和呈现；Tauri 拥有可信安装、凭据、Provider 进程与原生组件；Agent Server 拥有 graph、工具、权限、逻辑配置与审批恢复；Provider 拥有工程 API、工具声明、session、执行记录与外部错误。Business API 不新增插件模块，不共享 deployable unit 的 Python 环境、私有文件或 runtime state。

普通配置变化与真实安全失效分别处理；完整本机路径、secret、控制 token、命令与 environment 不进入模型、普通展示 DTO、日志或前端持久化。继续保留 OpenDesign 品牌与现有 application identifier。

### 1.4 本次实施位置与既有工作保护

后续正式实施固定在 `D:/AI/Opendesign`，使用执行时当前已有分支；本轮核查为 `005-desktop-agent-product`、HEAD `603e88ccc7a75a977db477289c55a659cd209979`，这是记录，不是要求回退到它。不创建额外 Git worktree／新功能分支、不切分支、不自动搬运修改，不为干净状态 stash/reset/clean 或恢复其他文件。

每项任务先记录 status、该文件的既有 diff 与必要基线，只编辑本任务区域；共享文件必须单写者，无法安全区分冲突就停止该冲突操作，保留用户原文。格式化限定任务文件且不得重排无关 dirty 区域。正式实施中的必要 Commit 只含已验证的本任务差异；共享文件只 stage 对应 hunks，审阅 staged diff，不用 git add -A、不 Force Push／改写历史、不推送夹带无关提交的主分支。插件仓库的正常 main Commit／Push 已预授权，当前阶段仍不操作 Git。

用户已确认 RFEM `6.14.0013.249` 和 Rhino 8 `8.26.25349.19001` 均已具备；执行时核对实际软件身份和可用条件，不重新询问是否拥有软件。真实测试只写隔离模型／测试数据，具备软件不代表新插件链已经验收通过。

## 2. 已确认产品需求与覆盖关系

下表保留需求标识；R19 按 2026-10-13 用户调整明确延后，不再进入本期 Gate 或验收。其他已确认产品决策不重新提问。

| ID  | 已确认要求                                                                         | 本文设计位置 |
| --- | ---------------------------------------------------------------------------------- | ------------ |
| R01 | 仅官方单一市场，按需安装，正式版只展示 Stable，可信入口同样限制来源                | 7            |
| R02 | 兼容插件独立更新；无需升级宿主即可发现，宿主不兼容时准确拒绝                       | 6、7         |
| R03 | 独立官方仓库 XIAOYUGAN666/opendesign-plugins，集中源码、Skills、测试、CI、Releases | 7、12        |
| R04 | RFEM 正式目标仅 `6.14.0013.249`；Rhino 正式目标仅 `8.26.25349.19001`               | 6、12、15    |
| R05 | 自动处理必需文件与运行组件，无手动 Python、SDK、MCP 命令或内部端口                 | 8            |
| R06 | 可信包安装成功默认开启；软件未安装不阻包安装，原生激活与连接另报                   | 8、13        |
| R07 | 只有插件总开关；开启自动连接，关闭只影响新任务，不关闭工程软件                     | 8、10        |
| R08 | 可恢复连接自动重试；凭据、版本和实际 API 不可用不进行无意义高频重试                | 8            |
| R09 | 工具逐项禁用／需要批准／允许，默认经确认只读允许，写入与未知风险批准               | 9            |
| R10 | 偏好持久化；稳定工具保留，新增或风险变化重新判断；允许不覆盖硬限制                 | 9            |
| R11 | 未连接仍能查看、配置已验证清单；预览来自真实 MCP 声明，不手写第二契约              | 9            |
| R12 | 普通设置统一下一新逻辑 Run 生效，同 Thread 下一消息即可使用                        | 10           |
| R13 | 审批恢复保留原快照；跨 Thread 并发独立，依赖资源不能过早释放                       | 10           |
| R14 | 自动检查 Stable，用户确认更新；有任务依赖即拒绝更新／卸载，无排队                  | 8、10        |
| R15 | 下载、取消、切页、安装中断与更新失败保持既有资产事务可处理                         | 8            |
| R16 | 卸载默认保留新配置与凭据；独立彻底清理只处理插件自有内容                           | 8            |
| R17 | 复用现有界面、单一 assistant-ui Runtime、本机 Skills 导入和独立技能入口            | 9、13        |
| R18 | 已安装插件可离线启动；市场使用已验证缓存，软件自身网络条件如实说明                 | 7、8         |
| R19 | 本期延后：退出暂停及再次启动继续 Run，不作开发阻断或验收要求                       | 11           |
| R20 | 现有两插件完整迁移；清理旧格式与固定注册，保留无关业务与安全基础                   | 12、14       |
| R21 | 自动化、真实 Tauri、真实软件、安装事务与发行安全证据分别报告                       | 15           |

## 3. 当前源码结构与问题证据

以下是本轮观察到的现状；“有代码／测试入口”不代表本轮运行通过。行号用于定位本轮基线，链接以 owning source 为准。

| 证据                                                                                                                                                                                                                                                                                                                      | 观察到的当前行为                                                                           | 与目标的差距                                                           |
| ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------ | ---------------------------------------------------------------------- |
| C01：[Host manager](../../../apps/desktop/src-tauri/src/plugins/manager.rs)，L43、257、468–493                                                                                                                                                                                                                            | catalog 编译内置；PackageRef、PackageRegistry 和 resolve 写死 RFEM/Rhino                   | 更新市场或增加普通插件仍需改宿主                                       |
| C02：[安装请求](../../../apps/desktop/src-tauri/src/plugins/commands.rs)，L20；[展示](../../../apps/desktop/src-tauri/src/plugins/presentation.rs)，L8、33                                                                                                                                                                | InstallRequest、展示信息按插件分支                                                         | 身份、操作和页面资料存在重复固定来源                                   |
| C03：[Host 类型](../../../apps/desktop/src-tauri/src/plugins/host/types.rs)，L150、185                                                                                                                                                                                                                                    | 已有兼容范围、发行身份和摘要；native 结构固定 Yak/Rhino GUID                               | 要抽出受控原生 routine，与普通发行数据解耦                             |
| C04：[信任](../../../apps/desktop/src-tauri/src/plugins/host/trust.rs)，L97、116、182；[catalog](../../../apps/desktop/src-tauri/src/plugins/host/catalog.rs)，L61                                                                                                                                                        | 逐 release Ed25519 验证、有效期、撤销、序号已有基础；catalog 容器无市场整体签名            | 动态市场自身及其展示／发行绑定仍需验证                                 |
| C05：[下载](../../../apps/desktop/src-tauri/src/plugins/host/download.rs)，L34、59、106；[安装](../../../apps/desktop/src-tauri/src/plugins/host/installer.rs)，L813、1094；[snapshot](../../../apps/desktop/src-tauri/src/plugins/host/snapshot.rs)，L1、31                                                              | 固定下载、长度／摘要、路径检查、不可变内容和 append-only journal 已实现                    | 保留这些机制，扩展安装事务与动态发行输入                               |
| C06：[manager](../../../apps/desktop/src-tauri/src/plugins/manager.rs)，L1436–1471、1944                                                                                                                                                                                                                                  | 启动核对安装记录和目录；未在这些启动路径再次调用完整 trust.verify                          | 离线可信安装不能只靠自述摘要或记录                                     |
| C07：[插件详情](../../../apps/desktop/src/components/plugins/plugins/plugin-detail.tsx)，L27、101、189、282；[工具区](../../../apps/desktop/src/components/plugins/plugins/plugin-tools-panel.tsx)，L66                                                                                                                   | RFEM/Rhino 专属详情；只有 attached 才展示和配置工具                                        | 未连接预览、统一总开关和通用配置缺失                                   |
| C08：[前端投影](../../../apps/desktop/src/components/plugins/plugins/plugin-runtime-provider.tsx)与[lifecycle hook](../../../apps/desktop/src/hooks/use-plugin-lifecycle.ts)                                                                                                                                              | 根级 Host operation 投影、按 operation ID/revision 丢弃迟到事件、切页恢复已有实现          | 可复用；不能再增加安装权威 store                                       |
| C09：[run context](../../../apps/backend/agent-server/app/agent/run_context.py)，L11–45；[Agent factory](../../../apps/backend/agent-server/app/agent/agent.py)，L82、140                                                                                                                                                 | 新执行把物理 run_id 作为 logical_run_id；pending approval 恢复沿用原上下文                 | 已有逻辑标识；插件快照与当前审批生命周期需扩展                         |
| C10：[run_scope](../../../apps/backend/agent-server/app/agent/plugin_runtime/run_scope.py)，L37；[插件调用 gate](../../../apps/backend/agent-server/app/agent/plugin_runtime/execution_gate.py)，L26                                                                                                                      | 每次 factory 重新 discovery／读取偏好；每次调用重读最新偏好，变化即阻旧工具                | 与“普通配置仅下轮生效”直接冲突                                         |
| C11：[registry](../../../apps/backend/agent-server/app/agent/plugin_runtime/registry.py)，L57、136；[偏好](../../../apps/backend/agent-server/app/agent/plugin_runtime/preferences.py)，L13、80–111                                                                                                                       | 替换撤销旧 descriptor；drain 只统计 MCP inFlight；偏好按 connector/generation/catalog 绑定 | 无逻辑任务依赖，重启／更新可能重置无变化工具偏好                       |
| C12：[技能 registry](../../../apps/backend/agent-server/app/agent/params/skills/registry.py)，L221；[factory](../../../apps/backend/agent-server/app/agent/agent.py)，L225–240                                                                                                                                            | 每次 factory 新建技能目录，finally 清理                                                    | 物理 factory lifespan 不能替代审批暂停／逻辑任务 lifespan              |
| C13：[审批类型](../../../apps/backend/agent-server/app/agent/params/middleware/approval/types.py)，L79；[normalizer](../../../apps/backend/agent-server/app/agent/params/middleware/approval/normalizer.py)，L285；[ExecutionGate](../../../apps/backend/agent-server/app/agent/params/middleware/approval/gate.py)，L175 | action 已绑定 logicalRunId/toolCall；MCP hash 又绑定 live generation；prior claim 防重放   | 可复用防重放；连接替换与冻结配置身份必须分开                           |
| C14：[RFEM stop](../../../apps/desktop/src-tauri/src/plugins/dlubal_rfem/lifecycle.rs)，L213–227；[Rhino stop](../../../apps/desktop/src-tauri/src/plugins/rhino/lifecycle.rs)，L651–665；[退出](../../../apps/desktop/src-tauri/src/lib.rs)，L190                                                                        | Provider stop 直接 kill；最终 Exit 执行 Plugin→Agent→API cleanup                           | 当前 graceful drain 不证明后台工程 execution 或 graph 安全暂停         |
| C15：[manager](../../../apps/desktop/src-tauri/src/plugins/manager.rs)，L1304、1349、2012、2415、2489；[Yak](../../../apps/desktop/src-tauri/src/plugins/rhino/yak.rs)，L17                                                                                                                                               | blocking Yak、finish/drain 错误忽略、purge 先删 secret、退出 abort async handle            | 本期补齐资产事务和卸载结算；Run 退出恢复延后                           |
| C16：[Rhino release 输入](../../../apps/backend/plugins/rhino/packaging/release-template.json)，L23；[Bridge project](../../../apps/backend/plugins/rhino/native/RhinoMcpBridge.csproj)，L19、27                                                                                                                          | 声明两个 Rhino build，编译使用 8.17 SDK、双 TFM                                            | 不能外推正式仅 8.26 的支持或实机成功                                   |
| C17：[RFEM 构建](../../../apps/backend/plugins/dlubal-rfem/scripts/build_plugin.py)，L219、339–346；[Rhino probe](../../../apps/backend/plugins/rhino/scripts/release_probe.py)，L178–192                                                                                                                                 | 工具目录已可由 staged Provider MCP discovery 导出                                          | 复用生成来源，补全签名预览、离线配置及风险审核绑定                     |
| C18：[RFEM server](../../../apps/backend/plugins/dlubal-rfem/dlubal_rfem_mcp/core/server.py)，L1、23；[session](../../../apps/backend/plugins/dlubal-rfem/dlubal_rfem_mcp/rfem/session.py)，L17–39                                                                                                                        | 已有不打开工程 session 的 discovery；session 构造要求密钥                                  | 元数据与工程连接已有部分分离，但缺少业务凭据时的托管元数据模式仍需实现 |
| C19：[唯一聊天 Runtime](../../../apps/desktop/src/components/MyAssistant.tsx)，L453；[审批展示](../../../apps/desktop/src/components/chat/approval-presentation.tsx)                                                                                                                                                      | useStreamRuntime、官方 respond/respondAll 已接线                                           | 保留此 owner，插件系统不新增执行详情查询或任务轮询                     |

现有[状态文档](../../status.md)中 RFEM/Rhino、插件管理和生产打包仍按部分实现报告。旧 Spec、Plan、既往测试计数均不作为本次新设计已经可运行的证据。

## 4. 官方方案、版本与可复用边界

### 4.1 本地锁定技术栈

| 范围                  | 本轮读取的版本                                                                | 事实源                                                                                                                                                                |
| --------------------- | ----------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Desktop               | Next 16.3.3；React 19.2.8；assistant-ui/react 0.15.27；react-langchain 0.0.36 | [package](../../../apps/desktop/package.json)、[pnpm lock](../../../apps/desktop/pnpm-lock.yaml)                                                                      |
| Frontend SDK          | @langchain/react 1.0.32；langgraph-sdk 1.9.31                                 | 同上及本地 installed declarations                                                                                                                                     |
| Tauri                 | Rust crate 2.11.2；JS API 2.11.0；CLI 2.11.2                                  | [Cargo lock](../../../apps/desktop/src-tauri/Cargo.lock)、Desktop package                                                                                             |
| Agent                 | deepagents 0.7.18；langchain[mcp] 1.4.2；langgraph 1.2.11；SDK 0.4.4          | [Agent package](../../../apps/backend/agent-server/pyproject.toml)、[uv lock](../../../apps/backend/agent-server/uv.lock)                                             |
| Agent Server runtime  | langgraph-api 0.14.0；langgraph-runtime-inmem 0.34.0                          | Agent uv lock                                                                                                                                                         |
| MCP                   | MCP SDK 2.2.0；Agent/RFEM FastMCP 4.0.3                                       | 各独立 package/lock                                                                                                                                                   |
| RFEM adapter          | dlubal.api 2.14.13；自包含 CPython 3.12.10                                    | [RFEM package](../../../apps/backend/plugins/dlubal-rfem/pyproject.toml)、[bootstrap](../../../apps/backend/plugins/dlubal-rfem/dlubal_rfem_mcp/managed_bootstrap.py) |
| Rhino Provider/Bridge | Python MCP Provider；Bridge net48/net8.0，当前引用 8.17.25066.7001 SDK        | [Rhino package](../../../apps/backend/plugins/rhino/pyproject.toml)、C16                                                                                              |

这些是本次设计基线，不是要求升级到某个“最新版本”。依赖变更属于后续授权范围。

### 4.2 Codex 与 Agent Plugins

官方基线：Codex 正式 `rust-v0.162.1`，release 发布时间 2026-10-09T19:44:51Z；源码 commit `092d3acd6bec3e3a14bdc7e7a2810ab628ab759d`。Agent Plugins `v1.0.0` 对应 commit `bd383552095128f6effe895b9257cfd580a6d179`；1.1.0 仍为 working draft，本设计不采用。

| 入口／资料                                                                                                                                                                                                       | 已核查机制                                                                           | OpenDesign 的采用方式                                                       |
| ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------ | --------------------------------------------------------------------------- |
| [plugin_namespace.rs](https://github.com/openai/codex/blob/rust-v0.162.1/codex-rs/utils/plugins/src/plugin_namespace.rs)，L10–15、38–74                                                                          | 根 plugin.json 的 Agent Plugins 1.0.0 优先；不支持的 schema 不靠 legacy 降级绕过     | 采用根格式；本期不维护 compatibility overlay                                |
| [agent_plugin_manifest.rs](https://github.com/openai/codex/blob/rust-v0.162.1/codex-rs/core-plugins/src/agent_plugin_manifest.rs)，L153–185                                                                      | 固定 skills/mcp.json；com.openai 对象优先于 compatibility overlay                    | 一个核心身份；标准根展示优先，Codex 扩展可选；原生语义独立 extension        |
| [marketplace.rs](https://github.com/openai/codex/blob/rust-v0.162.1/codex-rs/core-plugins/src/marketplace.rs)                                                                                                    | Local/Git/Npm source、安装策略与认证时机                                             | 采用 Marketplace 文件组织；宿主只接受唯一批准的团队源                       |
| [store.rs](https://github.com/openai/codex/blob/rust-v0.162.1/codex-rs/core-plugins/src/store.rs)                                                                                                                | name/version cache、staging、身份校验与恢复；会清理旧版本                            | 参考机制，保留适合 Windows/EFS 的现有 journal；不照搬 rename 或历史回滚承诺 |
| [loader.rs](https://github.com/openai/codex/blob/rust-v0.162.1/codex-rs/core-plugins/src/loader.rs)，L861、898、969                                                                                              | disabled 不加载；portable Skills 直接子目录；宿主工具审批配置                        | 复用发现规则；偏好进入现有 Agent 权限机制                                   |
| [manager.rs](https://github.com/openai/codex/blob/rust-v0.162.1/codex-rs/core-plugins/src/manager.rs)，L945–993                                                                                                  | 刷新 cache/generation 并使 Skills/MCP capability 失效                                | 区分市场刷新、安装更新、新 Run 能力，不只刷新 UI                            |
| [plugin_cmd.rs](https://github.com/openai/codex/blob/rust-v0.162.1/codex-rs/cli/src/plugin_cmd.rs)、[marketplace_cmd.rs](https://github.com/openai/codex/blob/rust-v0.162.1/codex-rs/cli/src/marketplace_cmd.rs) | 安装、启停、市场管理入口                                                             | 仅参考产品分工；不将这些 CLI 暴露为正式版任意来源入口                       |
| [portable MCP parser](https://github.com/openai/codex/blob/rust-v0.162.1/codex-rs/codex-mcp/src/agent_plugin_config.rs)                                                                                          | 1.0.0、stdio/streamable-http；SSE 不支持；逐 server 解析错误隔离                     | 本期仍只用严格 loopback Streamable HTTP；不迁移 process owner               |
| [公开规范](https://github.com/agentplugins/agent-plugins-spec/blob/v1.0.0/spec/1.0.0.md)与[官方包装指导](https://developers.openai.com/plugins/build/plugins)                                                    | 标准只定义包、Skills/MCP 及 extension；不定义安装、分发、权限；HTTP URL 不做变量展开 | 原生交付和签名安装是必要业务适配，不能声称规范自动提供                      |

当前文档中的 `mcp.json` server auth extension 示例，不等于上述正式版 closed parser 已支持；不能把文档较新的字段无验证套入固定版本。Codex 内部 crate 是源码参考，不视为稳定公共插件 SDK，不引入其 Agent Runtime。

实际 OpenAI plugins 基线 commit 为 `0722921d5542fc593105c27bd52630babd8b8c2a`（2026-10-08T05:21:32Z）。[Marketplace](https://github.com/openai/plugins/blob/0722921d5542fc593105c27bd52630babd8b8c2a/.agents/plugins/marketplace.json) 名称 `openai-curated`，目录式 source 引用插件。

| 实例                                                                                                                                                     | 实际包                                                                     | 说明                                                              |
| -------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------- | ----------------------------------------------------------------- |
| [Figma 2.0.20](https://github.com/openai/plugins/blob/0722921d5542fc593105c27bd52630babd8b8c2a/plugins/figma/.codex-plugin/plugin.json)                  | compatibility manifest、skills、.mcp.json、.app.json；AVAILABLE/ON_INSTALL | OAuth、注册 connector ID 和托管账户依赖不能复制成 OpenDesign 后台 |
| [Build Web Apps 0.1.2](https://github.com/openai/plugins/blob/0722921d5542fc593105c27bd52630babd8b8c2a/plugins/build-web-apps/.codex-plugin/plugin.json) | compatibility manifest 和 Skills，无 MCP/app 文件；AVAILABLE/ON_USE        | 说明插件不必含所有组件；不是原生 Provider 发行证明                |

### 4.3 当前框架的官方扩展点

| 官方接口                                                                                                                                                                        | 本期采用与限制                                                                                                           |
| ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------ |
| [LangChain MCPAdapter／ClientGroup](https://docs.langchain.com/oss/python/langchain/mcp/connections)                                                                            | 继续真实 discovery、转换与客户端 lifespan；不承担 Windows process supervision                                            |
| [Deep Agents Skills](https://docs.langchain.com/oss/python/deepagents/skills)及官方 middleware                                                                                  | 只读指令资源沿现有挂载；固定逻辑任务所用内容，Skills 不授予工具权限                                                      |
| [graph rebuild／ServerRuntime](https://docs.langchain.com/langsmith/graph-rebuild)                                                                                              | execution factory 按已冻结配置装配工具；read/update/schema factory 保持 topology/state schema 一致，不获取执行依赖       |
| [LangGraph persistence](https://docs.langchain.com/oss/python/langgraph/persistence)、[interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts)                  | 使用现有 checkpoint 和应用 middleware state 保留逻辑上下文；审批 resume 可重执行节点，工程写仍经 claim 防重放            |
| [cancel-run](https://docs.langchain.com/langsmith/cancel-run)                                                                                                                   | pending/running 可 cancel interrupt 并保留历史；已 HITL 暂停的任务需另外处理 interrupt，不以 cancel 成功推断外部写已取消 |
| [assistant-ui LangChain Runtime](https://www.assistant-ui.com/docs/runtimes/langchain)、[join/rejoin](https://docs.langchain.com/oss/javascript/langchain/frontend/join-rejoin) | 保留唯一 useStreamRuntime、Stop 和 Respond；断流与任务终结分开，服务端运行事实为准                                       |
| [Tauri typed command／Channel](https://v2.tauri.app/develop/calling-rust/)                                                                                                      | 窄 IPC、现有 Host operation 和 Provider 生命周期；不新增通用 shell/process API                                           |
| [Dlubal exact API](https://pypi.org/project/dlubal.api/2.14.13/)、[API Service](https://www.dlubal.com/en/products/dlubal-api/api-service)                                      | 继续官方 SDK、手动密钥和真实工程错误；授权由项目团队负责                                                                 |
| [McNeel Yak](https://developer.rhino3d.com/guides/yak/yak-cli-reference/)、[安装卸载](https://developer.rhino3d.com/guides/yak/installing-and-managing-packages/)               | 复用已识别 Rhino 附带的 Yak 安装本地包；加载／卸载效果待用户下一次正常启动 Rhino                                         |

## 5. 技术方案比较与已认可的选择

| 方案                                                                | 优点                                                        | 代价／适用边界                                                     | 决定                 |
| ------------------------------------------------------------------- | ----------------------------------------------------------- | ------------------------------------------------------------------ | -------------------- |
| A：Agent Plugins 1.0.0 根格式＋既有可信 Host＋最小 native extension | 正式 Codex 支持，公开格式，一个权威身份；可复用当前本机基础 | native 能力只在理解 extension 的 Host 成立；需要验证声明与资产绑定 | 采用                 |
| B：Codex compatibility 格式＋同一 Host                              | 真实官方包大量采用，成熟兼容路径                            | 便携规范约束较弱；后续转根格式需处理 metadata/发现差异             | 可行替代，本期不采用 |
| C：通用化现有自定义 catalog/manifest                                | 最大程度延续现有代码与安装基础                              | 核心格式和工具生态约定仍由项目维护，增加长期重复规范成本           | 不采用               |

不同时维护 A/B 两套手写 manifest；不为没有真实旧宿主需求的情况预先生成 compatibility overlay。用户已认可 A 及下面的所有权方向；完整 Spec 于 2026-10-13 获批准，本轮仅澄清普通配置与可选展示扩展。

## 6. 推荐架构、状态来源与最小适配

### 6.1 架构图

```mermaid
flowchart LR
    Market["唯一官方 Stable Marketplace"] -->|"签名目录与发行绑定"| Host["Tauri Plugin Host"]
    Repo["统一插件仓库：源码／CI／Releases"] --> Market
    UI["现有插件／技能页面"] -->|"typed、validated IPC"| Host
    UI <-->|"唯一 useStreamRuntime／官方 SDK"| Agent["Agent Server"]
    Host -->|"认证 Host snapshot／依赖与维护控制"| Agent
    Host -->|"可信安装／匿名启动管道／owned process"| Provider["RFEM 或 Rhino MCP Provider"]
    Agent <-->|"MCPAdapter／标准认证 MCP"| Provider
    Provider <-->|"官方 SDK 或 Rhino 原生 Bridge"| Software["用户拥有的 RFEM／Rhino 进程"]
    Agent -->|"现有 checkpoint／Store"| Persistence["当前开发态 Agent state"]
```

### 6.2 权威状态

| 事实                                                  | 唯一 owner                                 | 其他层如何使用                                                  |
| ----------------------------------------------------- | ------------------------------------------ | --------------------------------------------------------------- |
| 包身份、版本、静态组件声明                            | 官方插件根 Manifest                        | 发布输出机器生成，宿主交叉校验                                  |
| 市场收录、Stable 授权及更新版本                       | 已签名官方 Marketplace 发布快照            | Host 验证后缓存；Frontend 只展示                                |
| 安装、enabled、配置、凭据状态、原生 receipt、运行进程 | Tauri Host                                 | typed IPC 安全投影；Host snapshot 通知 Agent                    |
| 实际工具 schema／工程 session／执行结果               | Provider 与工程软件                        | 标准 MCP；typed 声明生成预览，工程结果按软件核实                |
| 工具用户偏好、默认安全判断、逻辑配置与活动依赖        | Agent Server                               | 偏好 Store、快照 checkpoint、活动引用内存；UI/Host 只读安全视图 |
| 工程写 attempt、未知结果                              | Agent ExecutionGate＋Provider 各自已知记录 | 两层承担不同事实；不互相代写或把不重放称为 exactly-once         |
| Thread/Run/interrupt/message/stream                   | 官方 LangGraph／单一 assistant-ui Runtime  | 插件页面不保存第二份执行状态                                    |
| 独立本机 Skills 的导入、信任、安装                    | 现有 Skill Host／Agent skill registry      | 保留已有 owner；插件 Skills 以来源引用参与同一挂载流程          |

### 6.3 必要适配与官方接口不足的原因

| 最小适配                    | Owner／官方接点                                                           | 必要范围                                                                          |
| --------------------------- | ------------------------------------------------------------------------- | --------------------------------------------------------------------------------- |
| native extension 与延迟激活 | Host typed source、既有 Installer／Yak routine                            | 标准不定义 Windows 原生交付；拆开包安装、软件检测和激活，不另造安装器             |
| 动态市场与可信事务          | Host 下载、Ed25519、journal、Job Object                                   | 固定单一官方来源；继续签名验证、缓存与资产归属保护                                |
| 生成工具预览                | Provider 构建＋标准 MCP Client                                            | 未连接时展示／配置；执行仍用 MCPAdapter 发现，预览不成为执行契约                  |
| 不可变逻辑配置              | EffectiveRunContext、现有 factory、AgentMiddleware state                  | 准入冻结，checkpoint 保留审批上下文；普通偏好仍在既有 Store                       |
| 活动引用及更新／卸载互斥    | 现有 Agent plugin registry／run_scope 与 Host control                     | 本进程持有按逻辑任务的引用和短维护锁；保留审批暂停、并发任务及后台 execution 保护 |
| Stop／审批任务结束          | assistant-ui Stop／Respond、官方 cancel／update_state、现有 ExecutionGate | 在既有聊天内结束任务并结算，不建立插件任务中心或第二审批系统                      |

不新增 daemon、Business API 插件模块、插件数据库、运行调度器或持久化任务索引。本期只扩展已有 context/state 和活动 registry。Host 的安装／原生激活 journal 仍是本机资产事务；它与退出后 Run 恢复无关。

### 6.4 Structured contract 的权威

正式实现时，Host native extension、IPC 与 operation 由 Host 的 Rust typed source 导出 JSON Schema/TypeScript；Agent control、偏好、快照引用与安全视图由 Agent Python typed source 导出 OpenAPI 和客户端模型；跨边界消费者使用生成结果并做 runtime validation。Provider 配置 schema 与启动 envelope 由 Provider typed source 导出；Host 定义 secret 保存和受控 slot 关联，验证 Provider 的字段声明，不再维护一份配置类型。普通配置投影及必需 secret 规则由同一已签名配置 schema 派生，阶段语义见 7.6；MCP Tool 使用官方类型和 Provider 类型／docstring 生成。

本文中的字段职责和协议意图是设计要求，不是手写第二份 machine schema。禁止在统一仓库再人工维护一份 Host/Agent 契约；发布 CI 使用固定宿主版本生成的 schema 资产验证兼容性，未知必须功能返回不兼容。

## 7. 插件格式、统一仓库、市场与发布

### 7.1 标准包与 native extension

新包采用根 `plugin.json` 和 `skills/<skill-name>/SKILL.md`。核心 name/version/description/author 只在根 Manifest 维护；普通资源在 assets，源码、测试和打包材料可以随官方源码仓库组织，不要求都进入安装包。

native extension 使用职责命名空间 `io.github.xiaoyugan666.native`，限定为该团队官方插件的 Windows 交付扩展，不声称是 Agent Plugins 或 com.openai 定义的能力。第一版协议版本为 1，由 Host typed source 生成其 schema。它表达：

- Windows x86_64、所需 Host/Agent/启动契约兼容范围。
- 软件产品和精确四段构建集合；第一批分别仅 RFEM 6.14.0013.249、Rhino 8.26.25349.19001。
- 自包含运行组件的受控包内入口、服务身份和组件角色；原生 routine kind/version。
- 必要配置字段、secret slots 的声明及关联原生组件身份；无原始进程命令、shell 脚本或模型可执行配置。

根 `mcp.json` 为可选。第一批托管本机服务不发布假 endpoint，不使用 URL 变量占位符，也不声明 stdio 来转移进程 owner。Host 按真实端口和 generation 构造内存标准 MCP 连接资料，经当前 Host descriptor 交 Agent；不写 .mcp.json。因此只主张标准包/Skills 加受控 client extension，不能声称安装到任何兼容客户端就自动运行 RFEM/Rhino。

对官方 portable manifest 的处理遵守规范；团队发行 CI 可要求更严格的 Stable SemVer 和固定元数据，必须说明是团队发行规则。规范合法但宿主不支持的 native 协议返回不兼容；新协议不会被当作旧协议勉强执行。

### 7.2 四种信息及生成顺序

| 信息                 | 权威／内容                                                            | 生成与验证                                                                 |
| -------------------- | --------------------------------------------------------------------- | -------------------------------------------------------------------------- |
| Marketplace 发现信息 | 官方发布收录、名称、来源与可见性                                      | 沿官方 Marketplace 形状，从已完成发布的 Manifest/receipt 生成              |
| 插件 Manifest        | 包身份、版本、组件声明                                                | 唯一人工身份来源；Provider distribution/Yak 版本等派生信息由构建生成或校验 |
| Windows 安装资产     | 不可变自包含 ZIP，必要 Yak 与 runtime 组件                            | 每 Provider 独立锁定构建，不放大型资产到 Git 历史                          |
| 完整性／来源信息     | 生成的发行 receipt、签名、文件／Tool／SBOM 摘要、tag/commit、兼容范围 | 构建完成后绑定资产，签名授权；不是第二份人工插件名单                       |

避免自摘要循环：Manifest 只描述包内组件或独立组件引用，不保存包含自身的外层 ZIP 摘要。构建完毕后，外部发行 receipt 沿既有 filesDigest → files.json → 根 Manifest 的链绑定其字节，并直接绑定 ZIP 摘要；Marketplace 指向该已签名 binding。任何重复身份字段都是生成副本，加载时必须与根 Manifest 一致。

### 7.3 目标源码仓库

官方插件仓库已定稿：本地 `D:/AI/opendesign-plugins`，远程目标 [XIAOYUGAN666/opendesign-plugins](https://github.com/XIAOYUGAN666/opendesign-plugins)，Owner `XIAOYUGAN666`、Public、默认且唯一开发分支 `main`，独立 Git 历史；它位于主仓库之外，不是主仓库的 Git worktree。本轮未创建。后续正式实施的 T06 在可公开结构和安全检查通过后创建、提交并推送，T08 即可验证 GitHub Actions；无需等到 T35 或重复询问已确定的身份／创建许可。目标布局：

```text
.agents/plugins/marketplace.json      # 生成的唯一正式 Stable 发现文件
.agents/plugins/marketplace.snapshot.json # 签名 binding／完整 Stable 视图摘要
published/<plugin-id>/                # 自动生成的已批准 Stable 包视图；无人工编辑
  plugin.json                        # 与批准制品根逐字节相同
  skills/                            # 完整技能及其包内引用资源
  configuration.schema.json          # 同一批准制品的配置声明
  tool-preview.json                  # 同一批准制品的真实 MCP 声明预览
  README.md                          # 经批准的宿主兼容说明
plugins/dlubal-rfem/
  plugin.json
  skills/
  provider/                          # 独立 Python package/lock/tests
    packaging/                       # 随 Provider 迁入的构建输入
plugins/rhino/
  plugin.json
  skills/
  provider/                          # 独立 Python package/lock/tests
    packaging/                       # 随 Provider 迁入的构建输入
  native/                            # Bridge、native tests
  contracts/                         # 原生协议声明
  global.json                        # 与 native/ 同级的 .NET SDK 约束
schemas/                             # 固定宿主生成契约的受控发行副本
scripts/                             # 构建／独立验证／生成目录
.github/workflows/
docs/                                # 开发、兼容、真实验收与发行安全
```

Manifest version 是用户看到的插件发行版本。RFEM/Rhino 独立版本、独立 tag，例如职责形式 `plugin-dlubal-rfem-v<version>` 与 `plugin-rhino-v<version>`；供应商 SDK 版本和 Bridge ABI 独立记录，不误当插件版本。源码 package 的版本字段从根身份生成或由 CI 拒绝不一致，避免第二人工权威。

官方 repository identity 和固定 HTTPS 来源由最终仓库及首次受控发行确定；不提前写一个不存在的地址并声称可安装。正式客户端的源是受保护配置，WebView 只提交 plugin ID、revision 和用户意图，不提交 URL/tag/path。

开发输入在 `plugins/<id>/`；正式 Marketplace 的 `source.path` 指向同一 `main` 下的 `./published/<id>`。发行流程从已批准的不可变制品／发行输入生成 Stable 视图，禁止链接、复制或扫描当前开发目录作为正式条目内容。开发根升级为下一候选版本时，已发布视图和市场保持上一批准版本；没有已批准 Stable 的包不收录。根身份仍只人工维护于开发 `plugin.json`，发布副本是原字节生成结果，不能手改成第二权威。

`published` 是完整的 **Agent Plugins 可移植部分及静态展示视图**，不是 Windows 自包含 runtime 的 Git 副本：必须含根、完整 `skills/`、技能引用资源、实际采用的图标等包内资源，以及本宿主需要的同源配置／预览／兼容说明；路径闭合、无外链 reparse，不留下缺文件的标准组件。第一批没有标准 `mcp.json`，不能生成虚假可执行入口。native extension 的 entrypoint／组件路径限定为签名 Windows 安装资产根内的交付位置；OpenDesign 从绑定的 Release ZIP 安装后才解析和执行，不能拿源码视图作为启动根。非 OpenDesign 客户端可以加载所支持的标准 Skills，但工程工具所需 native Host 能力不随之出现，兼容说明和 Skill 前置条件必须准确表达。大型 runtime/Yak 仍只在 Release 资产中，不引入 Git LFS 或第二安装源。[标准布局、可选组件及客户端扩展边界](https://agent-plugins.org/specification)。

### 7.4 动态市场、缓存与信任

Host 自动刷新批准的 Stable 目录，在用户打开市场时可显式刷新。市场快照以签名 envelope 绑定原始 Marketplace 文件摘要、发行 bindings、单调序号、有效期和受信 signer；envelope 不再人工维护第二个 plugins 数组。签名授权同时约束 signer 可以发布的 plugin identity 与唯一官方仓库，不能只有一个宽泛 HTTPS 校验。

同一 Host typed source 导出的 envelope.views 还绑定每个 `published/<id>/` 的规范化相对路径／逐文件摘要（包括根、Skills 和静态配置／预览）；这些记录由批准的制品 inventory 派生，并交叉核对 receipt 的根字节／发行身份。视图、官方发现文件和签名 snapshot 在同一个 `main` Git tree 提交；Host 以该提交标识读取文件，不能混读刷新前后的 raw/main。视图内容、根版本或 binding 失配拒绝刷新；安装下载仍唯一使用已签名 Windows Release binding。Stable 视图是生成的发布投影，不是第二手工插件清单或第二 Marketplace。

校验归属须准确：发行生成端先用 receipt.filesDigest 验证完整制品 files.json 及其中的根原字节，再产生 signed envelope.views。Host 刷新时独立核对视图原字节与签名 views inventory、根／native 的发行字段及预览与 receipt.toolCatalogDigest；receipt 没有另一个 inventory 或独立根摘要字段，完整 files.json 不属于 portable 视图。实际安装时仍从签名资产验证完整 inventory，并核对已验证视图的根原字节与资产中的根一致；不能把市场签名者的投影证明描述为 Host 已取得完整制品逐字节证明。

验证通过后保存完整 signed bytes、序号和验证结果；遇到下载、签名、来源、回退或解析失败，继续最近已验证快照并展示无法刷新，不覆盖良好缓存。没有良好缓存时如实显示市场不可用，仍展示本机可信安装。

第一阶段的确定选择是：签名 release/market 的有效期限定新的安装和更新授权；已安装包保留安装时完整签名证据及受信接受记录，离线启动不因目录或该安装授权到期而自动失效。启动仍验证内容、安装身份、当前宿主兼容范围及本机已知撤销。签名数学验证与“安装当时是否获授权”分别核实，不能把到期当作内容摘要失效。

受信撤销和 trust revision 单调持久化，先于目录缓存替换；后续目录失败或回退不能恢复被撤销能力。已知撤销／完整性失败必须禁用执行；过期目录不能授权新安装或更新。离线无法获得未知的新撤销是明确限制，不声称撤销状态最新。第一阶段不另加执行截止时间；未来若安全政策增加此限制，必须独立版本化、准确展示并取得相应设计认可，不能把它暗藏在市场刷新 TTL。

在既有 Host/native protocol 内新增普通官方插件只需要发行新目录；需要新原生 routine 或不兼容协议的插件要求宿主更新，并准确展示原因。

### 7.5 开发制品与发行安全

复用每个 Provider 的独立 lock、构建、MCP 导出和 extracted-package verifier；构建出的 Windows 自包含制品与根 Manifest、工具预览、组件摘要绑定后，沿既有 Ed25519 信任链验证。内部测试包也使用同一格式和验证链，不能以开发阶段为由绕过来源、签名、摘要或路径保护。

统一官方仓库的 Stable 发行沿 GitHub Actions/Releases分两段：确认前完成独立构建／真实软件验收、签名 receipt、CI 与实际 draft Release 资产的认证下载复验，在忽略的候选输出目录预生成 Stable 视图、市场和签名 snapshot，提交其准确摘要及完整候选报告；用户最后确认后才公开同一 Stable Release，按批准的实际字节匿名下载复验，成功后以单个 `main` Git tree 提交同一批准视图、官方市场及 snapshot。draft 资产不能被假称已经匿名公开验证；候选通过不等于公开发布许可。匿名复验失败则不更新市场或视图、保留原可信快照并报告发布结果，不覆盖 immutable tag／资产。未批准的新开发根不会进入正式 Stable，不建立新分支。使用固定 action SHA、最小权限和受控签名；保留既有信任根、轮换和已知撤销处理。[Immutable Releases](https://docs.github.com/en/code-security/concepts/supply-chain-security/immutable-releases)和[attestation](https://docs.github.com/en/actions/how-tos/secure-your-work/use-artifact-attestations)可证明来源，工程功能仍需真实软件验收。本轮不创建仓库或发布。

用户已确认项目拥有相关授权，许可证及 SDK 使用／再分发由团队负责。本轮不调查许可文本、不要求补充授权文件，也不将法律审查作为开发 Gate；这里不声称已完成任何法律审核。正式安装包交付、Authenticode／timestamp 及生产部署另立后续任务。

Rhino 仍按[官方 NuGet 指导](https://developer.rhino3d.com/en/guides/rhinocommon/using-nuget/)引用软件自带的 RhinoCommon/Eto/Rhino.UI/Grasshopper/GH_IO，不把宿主软件程序集打进 Bridge 包。这是当前构建与运行兼容约束。

### 7.6 RFEM 最小完整契约示例

以下 `0.1.0` 是设计示例版本，不代表已发布。根字段按 [Agent Plugins 1.0.0 schema](https://agent-plugins.org/schemas/1.0.0/plugin.schema.json)；native extension 是 **OpenDesign 专属设计示例，尚需从 Host typed source 生成 schema**。官方根校验通过不代表该扩展已实现。

安装 ZIP 根的 `plugin.json`：

```json
{
  "$schema": "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json",
  "name": "dlubal-rfem",
  "version": "0.1.0",
  "description": "RFEM 6 local engineering tools and workflow skills.",
  "author": { "name": "OpenDesign team" },
  "extensions": {
    "com.openai": {
      "interface": {
        "displayName": "Dlubal RFEM",
        "shortDescription": "RFEM 6 engineering workflows"
      }
    },
    "io.github.xiaoyugan666.native": {
      "protocolVersion": 1,
      "platform": { "os": "windows", "architecture": "x86_64" },
      "hostContract": { "min": 1, "max": 1 },
      "agentContract": { "min": 1, "max": 1 },
      "startupEnvelopeVersion": 2,
      "routine": { "kind": "managed-provider", "version": 1 },
      "entrypoint": "runtime/python/python.exe",
      "module": "dlubal_rfem_mcp.managed_bootstrap",
      "components": [{ "kind": "provider", "id": "dlubal-rfem" }],
      "mcp": { "transport": "streamable-http", "path": "/mcp" },
      "software": {
        "product": "dlubal-rfem",
        "major": 6,
        "supportedBuilds": ["6.14.0013.249"]
      },
      "adapter": { "distribution": "dlubal.api", "version": "2.14.13" },
      "configurationSchemaVersion": 1,
      "configurationSchemaPath": "configuration.schema.json",
      "secretSlots": [
        { "fieldId": "dlubal-api-key", "componentId": "dlubal-rfem" }
      ]
    }
  }
}
```

标准根描述唯一插件身份、版本、说明与作者；Skills 按目录发现，不能新增根 `skills` 字段。

`com.openai` 是 Codex 客户端专属扩展，不是所有 Agent Plugins 客户端必须实现的展示契约。OpenDesign 可以理解经验证的 `com.openai.interface`，但官方插件不必提供它；本例仅展示可选的 Codex 兼容资料。基本名称／身份、版本、作者和描述优先来自标准 Manifest。确需的 OpenDesign 展示标签、图标等可由经过验证的自身扩展或派生展示模型表达；同一事实只维护一处，不以客户端扩展覆盖根身份或重复维护矛盾文案。`com.openai.interface` 是 [正式 Codex 支持的展示扩展](https://github.com/openai/codex/blob/rust-v0.162.1/codex-rs/core-plugins/src/agent_plugin_manifest.rs)。native 内的 MCP transport/path 是 Host 服务声明，**不是官方根 MCP URL 或任意可运行 command**；实际端口、bearer 与启动 envelope 只由 Host 产生。

`platform/hostContract/agentContract/components/mcp/software/adapter` 沿 [Host 现有类型](../../../apps/desktop/src-tauri/src/plugins/host/types.rs)；entrypoint/module/startupEnvelopeVersion/configurationSchemaVersion 沿 ReleaseManifestV1 的现有字段形状；本例启动版本2对齐计划T29/T30的StartupEnvelopeV2（声明／工程模式分离），现有版本1decoder不被声称已支持新值，Host/构建必须同步生成验证。`protocolVersion/routine/configurationSchemaPath/secretSlots` 是拟定义扩展字段，必须由同一 Host typed source 导出，不能声称当前 decoder 已支持。发行用 packageId/pluginVersion 从根 name/version 生成，不再人工填写第二份身份。以上相对路径遵循当前 Host 约束，不能绝对路径、穿越或 reparse 逃逸。

包内容及根格式需要的最小 Skill：

```text
plugin.json
skills/rfem-workflow/SKILL.md
README.md                          # 批准的 native 宿主兼容边界
runtime/python/python.exe
runtime/python/...                  # 独立锁定的自包含 Provider/SDK
configuration.schema.json          # Provider typed 配置导出，Host 校验／呈现
tool-preview.json                  # 最终 staged Provider 的 tools/list 生成
sbom.spdx.json
NOTICES.txt
files.json
release.json
```

`skills/rfem-workflow/SKILL.md` 的最小内容：

```markdown
---
name: rfem-workflow
description: Guide RFEM 6 workflows with the available MCP tools.
---

Use the available RFEM MCP tools and follow the host's approval policies.
Engineering tools require a compatible native host, RFEM, and a valid Dlubal API key.
If those prerequisites are unavailable, report them without claiming tool execution.
Report actual tool results and engineering verification separately.
```

`configuration.schema.json` 沿现有 Provider typed Credential 导出，示例形状如下；正式内容以构建生成结果为准，Host 只验证和呈现，不另维护配置结构：

```json
{
  "type": "object",
  "title": "Dlubal RFEM",
  "description": "RFEM 插件已安装。使用建模、计算和结果读取功能前，需要配置 Dlubal API Key。",
  "additionalProperties": false,
  "required": ["dlubal-api-key"],
  "properties": {
    "dlubal-api-key": {
      "type": "string",
      "title": "Dlubal API Key",
      "description": "[Dlubal 官方 API Key 获取指南](https://apidocs.dlubal.com/access_control.html)",
      "format": "password",
      "writeOnly": true
    }
  }
}
```

保留 `required: ["dlubal-api-key"]`，它表达工程连接的必需凭据，**不作为插件包安装或普通配置保存的用户数据前置条件**。同一 Provider typed source 导出完整签名 schema；Host 对 secretSlots 的字段／组件关联与 schema 的 `writeOnly`／`required` 交叉验证，生成普通字段投影和必需 secret 集合，不手工维护第二 schema。普通投影保留非敏感字段约束及其 required，剔除 secret 字段和仅为 secret 的 required；本例普通投影合法接受 `{}`，提交 Key 或未知字段到普通配置接口则拒绝。secret 输入单独验证对应字段约束，经 Host Credential Manager 接口保存；工程 readiness 校验必需 slots 的存在、已验证 revision 和真实 Provider 状态，绝不拼回明文对象交给普通配置 validator。跨普通／secret 的条件依赖若不能可靠投影，构建时明确拒绝该尚不支持的 schema，而非运行时偷偷放宽。

`secretSlots` 的关联形状由唯一 Host typed source 导出，RFEM 的“工程阶段必需”来自该签名 schema 的 required，不另手填布尔清单；未来确需新的 secret requirement 表达也须同一生成链及一致性验证。`writeOnly/password` 只是注解；密钥安全由 Host、Credential Manager 与 Provider 边界实现，长度／控制字符校验保留。前端只有临时输入，响应不读回值；包安装不检查用户 Key，普通配置保存不读取 Key，实际认证有效性只能由 Dlubal API 结果判断。配置和 Skills 均不授予权限。本示例未构建 runtime 或 ZIP。

统一仓库 `.agents/plugins/marketplace.json` 的发现条目采用[真实官方格式](https://github.com/openai/plugins/blob/0722921d5542fc593105c27bd52630babd8b8c2a/.agents/plugins/marketplace.json)：

```json
{
  "name": "team-stable",
  "interface": { "displayName": "Official stable plugins" },
  "plugins": [
    {
      "name": "dlubal-rfem",
      "source": { "source": "local", "path": "./published/dlubal-rfem" },
      "policy": { "installation": "AVAILABLE", "authentication": "ON_USE" },
      "category": "Engineering Design"
    }
  ]
}
```

`local` 的 `./` 路径相对 Marketplace 仓库根，**不是** `.agents/plugins/` 目录；指向 7.3 的完整批准 Stable 视图，不能指向开发 `plugins/dlubal-rfem`。它不是用户导入本机任意目录。条目不增加手写 version，版本从该批准根生成。分类按工程设计软件定位生成；本例 `Engineering Design` 是示例标签。[官方 Marketplace 路径语义](https://developers.openai.com/plugins/build/plugins)是客户端目录约定，Agent Plugins 1.0.0 自身规定可移植包布局，未定义 Stable 发布流程或此 Host 资产安装协议。OpenDesign 的固定来源、Stable channel 和 Windows 资产地址归 Host 签名 binding，不冒充官方 Manifest 字段；其他客户端加载 Skills 不代表获得 native 工程执行能力。

沿用既有 [SignedReleaseV1](../../../apps/desktop/src-tauri/src/plugins/host/catalog.rs) 与 [Ed25519 signing bytes](../../../apps/desktop/src-tauri/src/plugins/host/trust.rs)，无需新造一份 native receipt：

```text
根 name/version → 生成 release.packageId/pluginVersion、tag 与资产名
release.filesDigest = SHA256(files.json 原始字节)
files.json → plugin.json、tool-preview.json、Skills/runtime 等逐文件摘要
release.toolCatalogDigest → Host canonical preview JSON 的摘要
receipt.release → 与 ZIP 内 release.json 完全相同的生成结构
receipt.archive → 固定 Release URL、ZIP 实际 byteLength 与 sha256
receipt.signature → 签名上述 release/archive、signer 和授权时间／撤销字段
市场签名 envelope → Marketplace 原始字节摘要、该发行 binding 与完整 published 视图摘要
```

`files.json` 不索引自身和 `release.json`，避免摘要循环；包内 release 由 receipt 和 ZIP 摘要约束。根 Manifest 和预览进入同一个 inventory，加载时校验根身份与生成 release 一致。现有签名为 64-byte Ed25519 的 128 个小写十六进制字符，签名 payload 的 signatureSchemaVersion 不误加到 receipt 顶层。摘要、长度和签名全由构建实际字节生成，本例不填写虚构生产哈希或签名。

无软件或无 Key 时，UI 优先读取受签名约束的 `tool-preview.json`，不为展示启动不可用的完整工程 Provider。现有 [RFEM staged MCP 导出](../../../apps/backend/plugins/dlubal-rfem/scripts/build_plugin.py)已有真实声明来源；本期补齐受控构建／测试用的无 Key、无软件 metadata-only 声明模式。该模式不构造 Dlubal Application，不验证业务 Key，也不标记工程 ready；所有工程工具分发均被拒绝。它不替代用户所需 Key。实际 callable 仍由 [Agent discovery](../../../apps/backend/agent-server/app/agent/plugin_runtime/discovery.py) 的 MCPAdapter／ClientGroup 从实际 Provider 发现并核对摘要；签名预览不生成可执行工具。

设计轮对相同根示例运行 canonical 与发布 tag `v1.0.0` 的 Draft 2020-12 schema 校验，均为零错误；两份 schema 语义一致。负向算例确认严格 schema 校验拒绝根 `skills` 字段及非对象 extensions；这属于团队发行输入校验，不代表 portable 客户端的加载失败规则。官方 1.0.0 正文 §5.2／§8.1 要求客户端报告并忽略未知根字段和非对象 extensions，忽略未实现 namespace 而不校验其值；parser 必须遵守，且不得给根 `skills` 或未知扩展赋予执行语义。团队 Stable 构建／receipt 仍要求原根严格符合标准 schema；签名绑定原根，不绑定忽略字段后的投影。此处历史算例未验证 native extension schema、市场签名、实际 ZIP 或工程执行；实现进度以 Plan 的实际证据为准。

## 8. 安装、开关、连接、更新与卸载

### 8.1 状态维度与 UI 语义

安装、原生激活、工程连接分别表达。已安装不要求工程软件存在，也不等于已经可执行工程操作。

| 维度                          | Owner                        | 用户可见含义                                             |
| ----------------------------- | ---------------------------- | -------------------------------------------------------- |
| 可信包与 installation receipt | Host Installer               | 未安装、安装中、已安装、包安装需修复                     |
| enabled／配置 revision        | Host                         | 插件开启／关闭；同步未确认时显示保存中或错误             |
| 软件精确构建                  | Host 检测＋Provider 校验     | 软件未安装、等待启动、版本不兼容                         |
| 原生激活                      | Host routine＋Bridge 验证    | 待安装原生组件、待正常启动／重启、已激活、激活失败可重试 |
| 业务 credential／API 可用性   | Credential Manager／Provider | 缺 Key、已保存待验证、验证中、认证／授权／配额限制       |
| owned Provider／MCP metadata  | Host 进程／Agent discovery   | 服务准备中、声明已发现、发现失败                         |
| 工程连接                      | Provider/Bridge              | 正在连接、已连接、暂时不可用                             |
| 活动任务依赖                  | Agent／Provider 各自事实     | 更新／卸载被现有任务阻止，包括审批暂停及未结工程执行     |

软件未就绪时组合展示“已安装 · 已开启 · Rhino 未安装／等待原生激活”，保留工具预览和权限配置；不显示“安装失败”或“已连接”。真正的包校验／提交失败才属于安装失败。激活失败提示原因和“重试激活”；下载好的可信包保留，无须重新下载安装。

详情沿现有一个总开关、安装／更新／卸载、必要配置和针对真实错误的重试；不提供 Provider start/stop、Agent attach、内部端口控制或插件任务中心。

### 8.2 包安装与延迟原生激活

沿现有 Host Installer 拆分两个可结算阶段，共用 operation/journal、校验、可信目录和资产归属记录。

1. Host 只接受 plugin ID、expected revision 和请求身份，从可信市场解析发行。平台、Host/Agent/native 协议不兼容或包不可信可以拒绝；软件未安装、未启动或暂时不能连接不拒绝可信包安装。
2. Host 持有下载 operation；校验固定来源、redirect、length、digest，staging 验证根 Manifest、全部文件、预览与契约，继续防 traversal、reparse、越界和超量解压。页面导航不影响操作。
3. 复用既有复制＋journal 方式提交自包含包、Provider runtime、Skills 和签名预览，记录“已安装”，默认 enabled=true。所需 Yak 包先作为受信组件保存。包提交不等待工程软件、RFEM 密钥或 Rhino native callback 成功。
4. Host 记录原生激活待办和具体原因；条件允许时用既有 routine 自动推进。RFEM 无 Rhino 式 native 包，本地制品安装不依赖 RFEM 本体；实际 API 初始化等待精确构建软件和用户手动密钥。
5. Rhino native 安装采用从已识别 Rhino 安装取得并验证的 bundled Yak，安装本地 `.yak`，再以 `yak list`／组件 receipt 核实；无需 Rhino 进程正在运行。本机没有指定 Rhino 时保存待办，待检测到 `8.26.25349.19001` 再执行；本期不额外下载 standalone Yak 或手工模拟其 package 目录。
6. Yak 成功不等于已加载 Bridge。未启动 Rhino 时等用户正常启动；已经运行且加载旧 Bridge 时等用户正常关闭后重启。Host 不替用户重启或终止 Rhino。通过真实 Bridge handshake 核验 package/version、ABI、capability digest 和软件构建后才标记已激活。
7. 激活条件检测复用 Host 既有 reconcile／软件探测与有界重试；应用运行期间软件安装、启动、版本变化或用户显式重试后重新检测，无单独持久任务队列。确定版本不符、归属冲突或激活失败不盲目重复 Yak apply；保留待办并提供重试／修复动作。

当前接点与缺口：`installer.install` 已能通过无 native callback 提交包；manager 当前提前要求检测软件、catalog 按本机 exact build 选发行，Rhino callback 又在包 commit 前运行，这些是需调整的顺序，不是另造安装器。当前 `InstallationRecordV1.software_identity` 必填，应由同一 Host typed source 分开“发行要求的构建”和“尚未发生的实际软件绑定”；不能用虚构的软件 identity 填空。相关源码见 C05/C15 及 [软件选择](../../../apps/desktop/src-tauri/src/plugins/manager.rs)、[安装记录](../../../apps/desktop/src-tauri/src/plugins/host/installer.rs)、[Rhino routine](../../../apps/desktop/src-tauri/src/plugins/rhino/mod.rs)。

原生操作仍受第 10.4 节活动依赖／维护互斥保护；条件满足但该插件尚有需要保护的任务时显示等待任务结束，再自动重检激活条件。此处自动重检是既有安装阶段的完成，不是用户更新／卸载排队。尚未激活时预览与权限可用；真实 MCP 声明可发现时沿 9.1 接入，工程调用以原生／软件未就绪返回真实错误，不等待软件的 Run 调度。

下载与尚未变更资产的准备阶段可取消；只有 worker 确认尚未改变资产时才报告 cancelled。已提交包或已 native apply 时按真实结果保留 installed＋activationPending／interrupted／repair，不能笼统标为取消。激活失败与包安装成功分别保留；只在确认需修复包时重做包提交。安装中断后的资产 journal/read-back 继续复用，不能由此推导重启恢复 Run。

### 8.3 开启与自动连接

开启是持久意图，不等于工程连接已就绪。Host 先核实安装／信任、必需 secret 存在及软件条件；缺 RFEM Key 时保留 installed＋enabled 和签名预览，不启动完整工程执行 Provider，也不构造需认证的 Application。条件满足后才分配 IPv4 loopback 端口、generation bearer，以隔离环境和一次性匿名 startup envelope 启动自有 Provider，自动推进连接。用户无需系统 Python 或 SDK。

Provider 的 MCP transport／声明可用与工程连接可用分别表达。内部 metadata-only 仅用于真实声明发现，不开放工程执行，不因 MCP bearer 验证成功成为 RFEM ready。RFEM 的业务 Key 从用户手动输入进入 Credential Manager，再经匿名管道交给 Provider；官方 SDK 在真正直接传值调用内的既有行为保持原样，Host/UI/Provider 不新增 INI 导入、环境变量／模型消息／工作区 Key fallback。

Provider 拥有工程软件自动连接和工程错误，Host 拥有进程恢复与 safe lifecycle/readiness，Agent 只做 discovery/调用。工程连接状态经受版本约束的既有 lifecycle 表示传递，不让 Host 代理 MCP 工具或解释工程业务结果。

推荐的可审查默认恢复策略是：

| 情况                                                    | 自动行为                                                                                         | 停止／恢复条件                                         |
| ------------------------------------------------------- | ------------------------------------------------------------------------------------------------ | ------------------------------------------------------ |
| 软件未启动、短暂 transport 不可用                       | 从 5 秒退避，最高 30 秒，带 20% jitter；仅本机进程／端口／transport 探测，不调用 Dlubal 业务 API | 软件就绪或用户关闭且依赖已结清                         |
| 软件暂时忙碌                                            | 等下一连接检查；实际工具调用返回软件真实 busy 错误                                               | 不自动重发该工程动作                                   |
| 缺失／无效凭据、精确构建不兼容、实际 API 授权／配额错误 | 停止反复相同连接尝试                                                                             | 用户修改配置、软件身份变化或显式重试                   |
| Provider 进程崩溃                                       | 有界重建连接：10 分钟内最多 5 次，延迟 1/2/4/8/30 秒并 jitter                                    | 超限后展示稳定错误，用户重试或新进程 lifetime 重新评估 |
| trust/文件/契约失配                                     | 立即阻止能力                                                                                     | 经受信修复；不能用自动重试绕过                         |

这些是目标默认值，不是本轮测得的现有行为。不得将生命周期恢复解释为工程工具重试；启动后重新连接也不能重放先前写操作。

### 8.3.1 RFEM 必需 Key 与连接状态

用户已确认实际工程调用必须拥有有效 Dlubal API Key。[认证](https://apidocs.dlubal.com/access_control.html)和[官方 MCP 安装指南](https://apidocs.dlubal.com/installation_mcp.html)对此有明确要求；后者当前适用于 vendor `dlubal-mcp` 1.0.17+，不能当作项目 Provider 的启动契约。项目维护的是 `dlubal_rfem_mcp`，使用锁定官方 `dlubal.api==2.14.13`；代码来源与可维护边界见 12.2，不能以自有声明模式省略业务认证。

| 已安装且开启后的事实                              | 安全状态／用户文案                                                  | 工程可执行性                                   |
| ------------------------------------------------- | ------------------------------------------------------------------- | ---------------------------------------------- |
| 必需 slot 缺失                                    | `missingSecret`／需要配置 API Key                                   | 八个工程工具均禁止调用；预览可见               |
| Key 已保存、未验证当前 revision                   | `storedUnverified`／API Key 已保存，待验证                          | 保存成功不算连接成功                           |
| RFEM 未启动／API transport 不可达                 | `softwareUnavailable`／Key 已保存，等待 RFEM 启动或 API Server 可用 | 保留 Key，不标成 Key 错误                      |
| 精确软件构建不兼容                                | `unsupportedSoftwareVersion`／软件构建不兼容                        | 不扩大 supportedBuilds                         |
| 只读验证正在执行                                  | `verifying`／正在验证连接                                           | 验证结束前不报 ready                           |
| API 明确拒绝 Key                                  | `authenticationFailed`／认证失败                                    | 当前 credential revision 失效，不自动反复请求  |
| API 明确拒绝授权／明确报告额度耗尽                | `authorizationRestricted`／`quotaRestricted`，展示真实安全原因      | 停止付费重试                                   |
| API 仅给出授权或额度限制的合并原因                | `apiAccessRestricted`／Dlubal API 访问受限，原因尚不能进一步区分    | 保留上游不确定性，不猜 Key 无效或某一配额      |
| 当前资源／Key revision 只读认证及精确构建验证成功 | `connected`／已连接                                                 | 实际工具分发仍检查当前安全、连接与真实执行结果 |

以上是 Host typed 安全投影的目标状态，不宣称当前枚举已具备。Dlubal 官方示例中“授权或订阅限制”也可能使用 `UNAUTHENTICATED`；Provider 根据实际 gRPC 状态及供应商明确原因分类，不能只看 code 或 SDK 的泛化建议。[Application 官方调用](https://apidocs.dlubal.com/source/rst_methods/rfem_methods.html)采用 `rfem.Application(api_key_value=api_key)`；Key 的值仅由受控启动路径取得。认证失败、断连、撤销等真实状态不被 Run 快照冻结为有效。

### 8.3.2 保存、验证与活动资源保护

“保存并验证连接”先走 Host 独立 secret API 安全保存，读回仅存在状态及 revision；失败不开始验证。已保存且软件 API 可达时，复用固定只读诊断入口／Provider SDK 封装做有界认证及构建检查；Host 不代理任意 MCP 工具，不执行 SDK 或工程写入。只采用 application-info 类读操作，不能写模型、计算或运行脚本。保存后不可达显示已保存／软件不可用，未验证或失败都不回滚包安装。

锁定 SDK 的 `Application.__init__` 已调用 `get_application_info()`，该方法无 timeout 参数；现有 `RFEMSession` 又对构造异常重复尝试。不能把“只写一个 with 示例”当一次请求，也不能把客户端 15 秒 timeout 当底层同步 RPC 已取消。维护期间固定只读验证借用绑定当前operation ID／资源／secret revision，沿现有registry的同一inFlight计数核实；普通工具及新scope仍禁止，不能用普通admit使验证被自己的维护规则挡住，也不开放任意工具例外。P03/T29 应核实真实请求计数、去掉认证／配额失败的无意义重复尝试，验证既有诊断 15 秒预算及自有 Provider 的安全清理：验证期间借用已有维护／操作保护，拒绝活动 Run／未结工程写占用；超时返回未验证，资源仍 busy，只有确认只读验证且无其他工程依赖时才可沿已有 Host process-tree 清理。不得强杀用户 RFEM、patch SDK、新增验证 worker 或凭据运行时；底层未结束不能先释放保护。

Dlubal API 请求计入订阅使用量。[官方请求计费说明](https://apidocs.dlubal.com/pricing.html)。自动恢复的 5–30 秒探测只检查 transport；新 Key、显式“验证连接”或等待软件首次从不可达到可达可触发一次有界验证，按既有 operation/requestId 和资源／secret revision 合并并发意图。不做 Key/API 高频轮询，不轮流调用 health 与 application-info；认证／授权／配额失败后等待用户处理或显式重试，transport 重连不得盲目重做工程动作。验证成功绑定当前资源和 secret revision，迟到结果不能认证已被替换的 Key。

更换／删除 Key 不要求卸载插件。最小策略是在已有 logical scope、在途工具、后台或未知工程写未结清时返回 busy，**不修改 Credential Manager 或拆资源**，引导用户在现有聊天中结束任务后重试；复用 10.4 的短维护协调和 Host mutation/journal。无依赖时安全保存／删除、清除旧验证标记并安全重建自有资源，新 Key 待验证；旧 Run 不静默切换新 Key。旧 Key 若真实失效仍立即按真实错误阻止调用；后台结果核实由现有 Provider journal/status 完成，不因 Key 问题删除未知执行证据。

### 8.3.3 安装后的通用配置引导

包提交成功、默认开启后，Host 从派生的必需 secret 信息投影缺项。用户主动安装成功且对应 Plugin Detail Dialog 仍打开、可交互时，自动打开一次通用配置对话框；按本次 install operation ID／requestId 去重，仅在该详情的临时 UI 生命周期消费，不新增持久凭据 Store。切页、关闭详情、重启应用、operation rehydrate 和自动重连不补弹；失败安装不弹，重装已保留必需 Key 的状态不弹（是否仍有效由实际验证决定）。Rhino 没有必需业务 secret 时不弹。

RFEM 对话框标题为 **配置 Dlubal RFEM**；说明为 **RFEM 插件已安装。使用建模、计算和结果读取功能前，需要配置 Dlubal API Key。** 提供密码输入、**保存并验证连接**、**稍后设置**及 [Dlubal 官方 API Key 获取指南](https://apidocs.dlubal.com/access_control.html)。不显示旧 Key 明文；提交、关闭或异常后清除临时输入，不写日志／storage。稍后设置只关弹窗，插件仍已安装／已开启、状态“需要 API Key”、预览及权限仍可配置，实际工程调用保持禁止。

后续通用详情的“连接设置”显示是否已配置、待验证／真实连接状态，并提供更换 API Key、删除 API Key、验证连接。继续使用同一个通用面板和 Host typed API；不建 RFEM 专属永久页面、第二凭据状态 Store 或额外 Agent Runtime。

### 8.4 关闭

关闭提交后，Host 持久 enabled=false 并与 Agent 确认新任务候选撤出；旧逻辑任务的资源引用继续有效。UI 只有在 owner 确认后显示已关闭；同步结果未知则展示未确认，并在重新读取后收敛。

没有依赖时，Host drain 当前调用及 Provider 内仍活跃的 execution，再清理 owned 服务；存在依赖时保持所需服务和不可变内容，提示“已关闭，现有任务仍在使用”。Rhino 主程序和已加载的 Bridge 不因关闭被卸载或终止，只关闭新能力暴露并保留受控旧任务通道。

### 8.5 更新：活动保护与原生待激活

自动检查只展示新 Stable，用户确认后执行。有逻辑任务依赖即拒绝更新／卸载并提示任务结束后重试；审批暂停、工具调用间隙、Provider 后台 execution 和待核实写结果都需计入。Agent 无法确认依赖时不实施资产变更。不保存待执行更新队列。

沿现有 verify/stage → 取得第 10.4 节短维护许可 → drain 自有调用和后台 execution → 提交新包／必要 native apply → observe/receipt → 发布新 descriptor。准备失败不影响原完整安装；新工具权限对账只影响下一逻辑任务。

Rhino 的 Provider 与 Yak 包先全部验证再 native apply。尚未安装对应软件时可提交新可信包并保留原生待办；已经安装的旧 Bridge 需按所属组件安全更新。磁盘包与 loaded Bridge 分别记录，待用户正常重启期间显示“已更新包，等待原生激活”。Host 使用已有 installation/activation operation 状态禁止混合新 Provider 和旧 Bridge 执行工程操作；metadata-only 可用于真实声明发现，实际调用准确返回未就绪错误。进入 native apply 时按活动保护互斥，不能在旧任务仍使用它时替换组件。

只有新 Bridge、对应 Provider、精确软件构建、ABI 与 capability digest 的只读验证全部通过，才将原生状态置为 active 并开放匹配的工程连接。未重启或验证失败保留 pending/repair，不报连接成功；不增加独立 prepared-session 框架、持久 Agent fence 或未来恢复索引。

失败依据现有 journal 和真实文件／Yak observed state补提交、补偿或标为 repairRequired。不保证跨 Host/Yak 原子回滚，不能忽略 finish/drain 错误，也不能提前清除旧自有组件的归属和未结执行证据。

### 8.6 卸载与独立彻底清理

默认卸载只移除 receipt 能证明属于插件的 runtime、缓存内容和原生组件，保留新系统配置与 Credential Manager 值，以便重装。若 native 组件曾由用户独立安装、同名版本不匹配或归属无法证明，拒绝破坏性清理并显示原因。

卸载具有独立 journal：先活动依赖／维护确认，再移除自有资产并 observe，最后提交“未安装且配置保留”。不再以 retain_record=true 把旧安装记录误当完整保留配置状态。Rhino 的包移除与当前已加载 Bridge 的卸载生效分别表达，下次用户启动 Rhino 才生效。

receipt 与 journal 确认从未执行 native apply 的包可以直接移除自有包，不因软件未安装而要求运行 Yak；apply 结果未知则先核实。native 曾安装而 Rhino 后来消失时，保留组件归属与未完成清理事实，提示残留待处理；不能虚报原生组件全部移除或删掉核实依据。

“彻底清理”是独立用户意图，在无任务依赖且卸载结算后删除配置、credential、可清除的插件私有数据与残留组件。未知工程 execution 记录必须先核实／结清，不能先删凭据或 journal 再发现 native 卸载失败。任何步骤失败可恢复，不假定全部成功。

彻底清理复用 Host 现有 operation/journal，记录归属、预期 revision 和逐项结果，不建立另一清理系统。先核实自有组件移除，再删配置和 Credential Manager 值；secret 删除不可逆，部分完成准确展示，重试不得删除后来重装或新配置产生的内容。未知 execution journal 及核实证据保留到结清。

始终不删除用户工程模型、Workspace、普通业务文件、RFEM/Rhino 应用安装、用户自己导入的 Skills 或用户软件进程。

## 9. 工具预览、权限与 Skills

### 9.1 生成预览与实际工具的同源性

构建 CI 从最终 staged Provider 通过官方 MCP Client 分页完整读取 Tool，归一化 name/title/description/inputSchema/outputSchema/annotations/_meta，计算版本化摘要并输出预览。预览与实际出货字节、契约、风险审核和发行 receipt 绑定。不得手写或维护另一份工具 schema。

Host 只验证、传递签名预览用于展示和配置，不将其装配为可执行工具。Agent 注册已验证安装的 preview identity，提供统一工具／偏好安全视图，即使没有 live connector 也可配置。

实际装配仍由 `langchain.mcp.MCPAdapter` 从标准 MCP discovery 获取、转换并核对 signed digest；MCP 的真实声明才是执行契约。release 预览与 live 声明失配时拒绝该能力，不能以更新 UI 目录消除差异。

metadata-only 模式只证明真实声明可发现，正常未连接 UI 优先签名预览，不要求启动完整工程 Provider。RFEM 八工具的工程分发统一校验必需 Key／验证 revision、软件与当前安全条件；缺 Key 或 declaration-only 时在分发前明确拒绝，Application 构造及 Dlubal API 请求为零。`get_rfem_execution` 原实现读取本地 journal，不为校验 Key 增加业务 API 请求；内部后台结算沿 Provider lifecycle/status 读取同一 journal，不依赖将该业务工具开放给模型。真实 MCPAdapter callable 与预览分开，元数据可见不代表工程 ready；错误沿既有机制呈现，不加等待连接调度。

Provider 全进程不可用属于声明 transport 失败：有界生命周期恢复之外，不保证新任务仍取得其完整能力。已冻结任务若无法验证并装配所需声明，返回可恢复的准备失败，不静默删除工具、换最新版或无限等待。公开 `as_langchain_tool(Tool, Client)` 是可研究的转换接点，但本期不默认以 signed preview 生成执行工具；`ClientGroup` 解析仍需要实际 discovery。

### 9.2 风险与三档偏好

工具权威身份保持 `(固定官方 source identity, plugin.json.name, 原始 MCP Tool.name)`，不依赖临时端口／connector／generation。模型可见名称采用语义化稳定映射，规则版本为 1，由 Agent catalog 的 `stable_tool_name(identity, native_name)` 拥有；MCPAdapter 仍负责真实 discovery／callable，原始 name/title、input/output schema、annotations/_meta 和实际调用绑定保留，别名不能作为反推身份或新工具协议。

- 采用当前模型适配的保守交集：ASCII `[A-Za-z][A-Za-z0-9_]{0,63}`、总长至多 64。当前已安装 OpenAI SDK 的 FunctionDefinition 明确上限 64；[Claude 官方限制](https://platform.claude.com/docs/en/agents-and-tools/tool-use/define-tools)更宽，本项目仍用 64，LangChain BaseTool 保留原 schema。其他模型实际限制更严时准确报告不支持，不静默重命名冻结工具。
- 常规路径要求 plugin ID 匹配 `[a-z][a-z0-9]*(?:-[a-z0-9]+)*`，native name 匹配 `[A-Za-z][A-Za-z0-9]*(?:_[A-Za-z0-9]+)*`。plugin ID 中单个 `-` 变 `_`，native name 保留原大小写／工程语义；组合为 `namespace__native_name`，长度合规即直接采用，不附哈希。例如现有 `dlubal-rfem` → `dlubal_rfem__write_rfem_model`／`dlubal_rfem__calculate_rfem_model`，`rhino` → `rhino__create_layer`；只有根 name 确为 `rfem` 才生成示例 `rfem__write_rfem_model`，不为软件设置专属别名表。
- 非常规字符、连续分隔符、空规范化结果或超长名称从首次发现即采用异常路径，避免后来添加碰撞工具使旧别名改名。将非 ASCII 字母／数字／下划线替为 `_`、连续 `_` 合并并去两端；空值用 `plugin`／`tool`，首字符非字母补 `plugin_`／`tool_`。namespace 截至 16 字符，native 词干在 45 字符预算中取剩余 `45-len(namespace)-2` 字符；加 `__h`＋规范 canonical JSON 身份元组三项的 SHA256 前 16 个小写 hex，总长≤64，保留 namespace 和工程词干。哈希只用于异常消歧，identity hash／声明摘要仍可内部使用。
- 常规路径不允许双下划线存在于两部分，异常路径的词干亦不含双下划线，使路径不会互相冒充。对完整候选工具集合及现有 framework/base tools 检查别名唯一性；极小概率的后缀碰撞或与保留工具冲突返回 `toolAliasCollision` 准备错误，保留原快照，不覆盖、不按枚举顺序加数字、不自动改旧名称。映射只由固定身份／原始名字决定，重连、顺序变化和增加无关工具不改变它。

这是一层 MCPAdapter 输出的模型名称投影；无需为 RFEM／Rhino另写工具注册逻辑，不改变原始 MCP census 或三档权限／ExecutionGate 的安全身份。

| 用户档位 | 模型候选／审批含义                                                                  | 生效时机                   |
| -------- | ----------------------------------------------------------------------------------- | -------------------------- |
| 禁用     | 不进入新逻辑任务的工具集合                                                          | 下一新任务；旧任务沿原快照 |
| 需要批准 | 可候选，执行需现有安全机制批准                                                      | 下一新任务                 |
| 允许     | 不增加用户偏好的额外批准要求；仍受 application policy、hard deny 与有效 permit 约束 | 下一新任务                 |

默认“允许”仅用于团队对实际声明和行为确认的只读工具；写入、副作用及未知风险默认批准。MCP readOnlyHint 是输入证据，不能单独判定可信只读；矛盾或缺失标注保守处理。

风险审核是声明摘要与对应源码／实机验收绑定的发布证据，不是第二工具 schema。默认政策和硬性限制由 Agent 拥有；发布资料不能自行授予权限。现有 Rhino 泛命令／脚本的默认禁用和实际执行限制需要逐项保留或经安全评审转成通用 policy，不因为统一 UI 自动放开。

### 9.3 权限持久化与更新对账

复用官方 Agent Store 和现有偏好服务，主键从临时 connector/generation 改为稳定插件工具身份。CAS expectedRevision 与 read-back 仍用于并发配置，不使用前端 localStorage 保存权威偏好。

对每工具维护由发布校验生成的契约／风险语义 fingerprint；签名预览是完整工具集合的生成视图，权限不是另一份契约。工具身份及审核语义不变时保留偏好；新增工具使用默认值；input/output 或风险／执行语义变化而无法确认等价时重新默认判断，并提示“工具已变化，需重新配置”。仅展示翻译或无语义说明修正不应机械清空权限。

整个 catalog digest 或插件版本变化不能一律清空所有无变化工具的偏好；实际 transport generation 变化也不能清空。已移除工具不进入新任务，旧任务因依赖保护仍拥有原版本。卸载后的偏好可保留，重装时按新签名声明逐工具对账。

### 9.4 Skills 来源、冻结与清理

插件 Skills 使用直接子目录发现规则，来源记录为 plugin identity/version＋content digest。独立导入 Skills 继续使用现有独立来源和信任流程，不能被自动改成插件所有。

新逻辑任务的 Skills 内容与工具配置一起冻结；只读挂载和 Deep Agents SkillsMiddleware 继续复用。关闭插件不再向新任务提供其 Skills，但旧任务所需内容保留到逻辑依赖结清；用户独立导入的相同内容不因插件关闭或卸载被删除。

同名冲突必须用来源确定的稳定 Skill identity 和挂载路径处理，不能按最后加载顺序覆盖。模型可见提示保留准确名称与来源；不添加新的 subagent 插件类型。Skills 内 scripts 只是资源，不授权 Host 执行任意安装脚本、不改变工具权限，也不提供本机执行 fallback。

## 10. Run-scoped Immutable Plugin Configuration

### 10.1 逻辑任务与三个必要场景

本文件的 Run 是“一条新消息启动的逻辑 Agent 任务”，不是单次 LLM／工具调用，也不等同每个物理 run_id。同一 Thread 的多次普通消息可以启动不同逻辑任务；审批响应产生新的物理执行记录时仍属于原任务。

| 请求／事件                                      | 配置与资源                                                          |
| ----------------------------------------------- | ------------------------------------------------------------------- |
| 前任务结清后的新 HumanMessage                   | 新 logical_run_id，取得已成功保存的最新配置                         |
| HITL interrupt 后 Command(resume)／Respond      | 原 logical_run_id、原配置与所需资源；不重新捕获                     |
| 断流、切页、join/rejoin                         | 不代表逻辑任务结束，不改配置、不释放依赖                            |
| 官方 graph 完成或用户明确结束，且工程执行已结清 | 结束逻辑 scope，释放该任务的插件／Skills 引用                       |
| 物理 run error/timeout 或外部写结果未知         | 按 checkpoint、claim 和 Provider 执行事实核实；不能只凭物理状态释放 |

- **场景 A**：Run A 开始后关闭插件／改工具权限，A 仍用原集合和普通权限。A 结清后同 Thread 新消息生成 B，B 获取最新配置。
- **场景 B**：A 待审批时改权限，批准恢复仍用 A 原快照；hard deny、有效 permit、真实连接校验和防重放保持。
- **场景 C**：Thread A 旧 Run 持有 Rhino；关闭后 Thread B 新 Run 不获得 Rhino。A 的 Provider／Skills 引用保留，B 无法取得 A 的旧通道，A 完成前不拆连接、不更新／卸载。

同 Thread 尚有未结任务时沿现有 running／APPROVAL_PENDING 与官方 reject 语义处理，不能用新消息覆盖旧 scope。不同 Thread 可以并发；软件自己的 busy／worker lock 仍有效，配置隔离不代表工程模型隔离，不新增工程任务排队。

### 10.2 准入捕获与 Graph Factory

新任务在服务端接受请求时冻结，不在每次 factory 或工具调用重读偏好。复用[run request middleware](../../../apps/backend/agent-server/app/security/run_requests.py)与[Auth create_run](../../../apps/backend/agent-server/app/security/auth.py)，覆盖当前允许的 thread runs/stream/wait 与 run.start。首次 logical_run_id 由 Agent 生成；Auth run_id 可为空，不依赖等于第一次物理 run_id。

Auth 从官方 input/command 识别新消息／resume，并用官方 checkpoint 及 existing approval state 校验。将仅服务端产生的安全 scope reference 原位写入官方 config.configurable；不替换已被 Runs.put 持有的 config 对象。Factory 从配置取引用，按 execution_runtime 区分实际运行与 state/schema inspection，恢复时使用既有 EffectiveRunContext 与原 checkpoint 引用；ServerRuntime 不提供原始 input/command。

客户端不得通过 runConfig.custom、command.update、state input 或 Thread 初始化注入逻辑身份、插件 scope／权限 authority；继续现有绑定/version、安全准入和保留字段校验。服务端写入与 UI 请求隔离，不新增一套 run API。

**本轮已证的接点**：锁定版本隔离 dev Server 的 HTTP probe 中，Auth 原位注入 config.configurable 和 kwargs.context 均到达 factory/middleware，并落入 checkpoint。本期优先用现有 configurable reference，不为插件扩大公开 Runtime Context。此验证未执行真实 OpenDesign graph、Provider 或模型。

**仍需的最小应用验证**：把引用接到现有 factory／EffectiveRunContext 后，用确定性模型和现有 MCP fixture 覆盖 A/B/C、提交后改配置、同 Thread reject、所有允许入口及 config 注入拒绝。准入先获取的引用若官方请求未被接纳，依据官方拒绝／Run 记录释放；结果未知先保留并查询，不按超时猜测。read/update/schema factory 不捕获引用、不启动 Provider，保持同一 topology/state schema。

### 10.3 最小快照与保存位置

复用现有 `plugin_runtime/run_scope` 与 registry，在 **当前一个本地 Agent Server 进程**内，按 Thread＋logical_run_id 持有不可变 logical scope。捕获的集合和值必须复制／冻结，不能保存指向可变 preference 或 Host snapshot 字典的别名；连接、引用计数和结束阶段由 scope 生命周期管理，不回写配置本体。其数据只包含：

| 冻结事实                                                            | 来源／用途                                                     |
| ------------------------------------------------------------------- | -------------------------------------------------------------- |
| 逻辑身份与 Thread／Workspace／binding                               | 沿 EffectiveRunContext 校验所属任务                            |
| enabled 插件身份、发行版本、安装 revision、artifact/build identity  | Agent 已校验的 Host snapshot；保留原资源，普通关闭不撤回       |
| 工具身份／选择、用户偏好值与 revision、声明摘要／风险绑定           | 当前已验证发行资料与偏好；真实 discovery 再验证预期契约        |
| 所有影响 Agent 行为的普通非敏感配置值、配置 revision 与安全资源引用 | 来自 Host 已保存的配置；深复制／冻结，不随用户保存改变当前任务 |
| 插件及独立 Skills 来源、内容摘要与只读资源引用                      | 复用现有 Skill registry；审批暂停期间保持同一内容              |
| 既有安全上下文引用                                                  | 延续 canonical action／policy／permit，不额外授权              |

Snapshot 不保存 secret、bearer、完整本机路径、process handle 或连接永远有效的承诺。实时端口／generation 和 MCP Client 不属于普通配置；它们由当前 Host descriptor 和官方客户端 lifespan 管理。

**Store 继续保存普通用户偏好；checkpoint 沿 middleware state_schema 保存安全 scope reference 和 EffectiveRunContext。** 不再强制另存一份完整插件配置到 Store，不增加持久依赖索引、跨 Store/checkpoint 的两阶段 reservation、重启扫描或永久释放 tombstone。本期审批恢复只在该 logical scope 仍可验证的应用运行生命周期内成立；引用不存在或已释放则拒绝 continuation，不能临时套用最新配置。历史 checkpoint 保留不代表可重新执行旧任务。

真实工具仍从冻结发行对应 Provider 经 MCPAdapter discovery 装配并校验摘要；预览只给出应匹配的声明和选择，不创建 callable。不同物理 factory 可重新建立 MCP Client，不能因 finally 关闭 Client 就释放 logical scope。Skills 临时目录也由逻辑引用持有，物理 factory cleanup 只归还自己的使用权。

### 10.4 关闭、准入与更新／卸载互斥

保留一处应用级互斥，扩展现有 registry／偏好 writer lock：普通配置确认、新 scope 获取和维护申请按同一稳定插件身份顺序处理。锁内只做本地状态／引用变化，不持锁下载、启动 Provider 或等待工程软件。

关闭成功的线性点是 Host enabled revision 已被 Agent 确认并从新任务候选撤出；UI 未获确认只显示保存中／未确认。普通关闭保留旧 scope 的 descriptor 和 artifact/Skills，引入可供旧 scope 使用、却不再接受新引用的 retained 状态；不能沿当前 registry.replace 的“撤销全部旧 descriptor”行为中断旧任务。

更新／卸载采用现有 Host operation 和认证 Agent control 协调：

1. Agent 在短锁内暂时禁止该插件的新 scope 获取，检查所有现存 logical scope。任一 scope（包括 HITL 与调用间隙）仍引用它，立即返回 busy 并撤销本次临时检查；不排队、不动资产。
2. 无逻辑引用时，再核实当前 MCP inFlight 及 Provider 后台 execution／未知结果；均结清才授予绑定插件、安装 revision、operation ID 与当前 Agent 连接身份的受限维护许可。未知或 Agent 不可达则拒绝。
3. Host 在既有 operation/mutation 锁和 journal 下变更资产；维护期间不发布可获取的新执行 descriptor。完成、补偿或明确 repair 后回传该 operation 的真实结果，Agent read-back 确认才放行匹配发行的新引用。
4. Rhino 等待正常启动／重启的长期 pending activation 由 **既有 Host 安装／激活状态**表达；短维护申请可以结算，不保留长期 Agent maintenance reservation。后续 native apply、二进制替换或切换发行身份前重新核实依赖与 revision，包括 metadata-only scope。相同 artifact/build/catalog 的正常 handshake、readiness 更新或安全 transport 重建不要求零 scope，沿原引用校验，不能因旧引用存在阻止同资源连接恢复。metadata discovery 和工程 ready 分开。

不能解除其他 operation 的状态，不能将超时当作维护已结束。应用／Agent 进程变化时旧许可失效；Host 先核实自己的 installation/activation journal，再发布一致 descriptor。旧逻辑 scope 的跨进程恢复不在本期保证中，缺失引用安全拒绝。Provider 已知未结／未知 execution 仍需核实，重启不把它自动变成成功或取消。

这一机制只为当前并发引用和资产操作消除竞争；不新增分布式租约、持久 maintenance fence、多 worker CAS 或调度服务。

### 10.5 普通配置与强制安全

插件 enabled、普通工具偏好以及所有影响 Agent 行为的普通非敏感插件配置及其 revision，只在下一新逻辑任务生效。密钥走独立secret接口，不进入普通配置字典；保留的是旧任务资源及安全revision引用，不是密钥值或永远有效的认证承诺。更换/删除按8.3.2活动保护，真实失效仍立即失败。Run A 期间保存普通配置，A 仍使用自身冻结的有效值；同 Thread 的下一消息启动 Run B，B 使用已成功保存的最新值。执行 wrapper 使用 scope 冻结值，不重读最新配置／preference revision 改变或阻断旧任务。

普通配置与实际凭据失效、软件断连、安全硬限制、真实工具执行失败分别处理；后四类始终按真实状态校验，冻结不保证继续有效。普通配置若需要重启 Provider、改变连接或替换资源，沿现有 Host 配置、logical scope 和引用生命周期保留旧 Run 的有效资源，待安全结算再 apply；不得为配置生效提前拆旧资源。新任务需要的新配置资源尚未就绪时明确报告准备失败，不静默以旧配置执行，也不增加等待调度、配置数据库或独立运行时。

全局硬限制、已知撤销、失效凭据、契约漂移、实际软件构建不兼容及真实连接错误仍逐次验证。关闭不是 hard revoke；用户选“允许”也不绕过 hard deny。继续现有 canonical action、HITL／自动审核、permit 和 execution-attempt claim。官方 interrupt 等控制异常不得误包装成普通失败或未知写结果；首批不引入新的 MCP elicitation 审批，实际使用该能力时先验证现有包装器的控制异常传播。

审批 action 使用冻结插件／契约身份；实时 transport generation 是连接校验信息，不能因重连给同一 toolCall 换 action hash、permit 或 attempt key。C13 当前把 generation 纳入 hash，需在现有 normalizer／ExecutionGate 分开这两类身份并做最小验证：同 artifact/contract 重连不重复 dispatch，失配拒绝；已 claim 的动作始终不重新执行。Provider 不支持的安全重连按真实错误结束，不研究桌面重启恢复。

### 10.6 批准、拒绝、Stop 与放弃审批任务

所有入口仍在现有聊天 Runtime 和审批卡内，不新增插件任务列表。运行中沿现有 Stop；等待审批时保留批准／拒绝，并在同一审批卡提供“结束任务”，提交受限的停止意图。不能假定暂停时官方 running Stop 按钮仍可见或 cancelRun 会生效。状态变化沿唯一 Runtime 的官方 state 同步／刷新呈现，Frontend 不补造消息或另存任务状态。用户操作与资源结算分开：

| 用户意图             | 官方／现有接线                                                                    | 结算规则                                                                      |
| -------------------- | --------------------------------------------------------------------------------- | ----------------------------------------------------------------------------- |
| 批准                 | 现有 Respond／respondAll → Command(resume)                                        | 恢复原 scope，经 permit/claim；不释放依赖                                     |
| 拒绝该操作           | 同一审批 Respond 提交 reject                                                      | 该操作不执行；模型可能继续、结束或提出其他工具，原 scope 仍保留到整个任务结清 |
| 停止正在运行的任务   | 现有聊天 Stop → 官方 run cancel interrupt，等待或读回运行事实                     | 保留历史；确认没有正在执行／未知外部动作后结束 scope                          |
| 放弃已暂停审批的任务 | 同一 Stop／放弃意图由 Agent 校验当前 interrupt 群并执行受限官方 update_state／END | 不恢复模型／工具；消除待办并保留真实取消记录，read-back 确认后结算            |

**HITL 暂停不能直接等同可 cancel 的 running Run。** 本轮隔离 HTTP probe 中 HITL 的物理 Run 已为 success，cancel 被拒绝且 interrupt 保留；官方 reject 也会继续模型调用。因此既有 Stop 可复用用户意图，但不能照搬 running cancel 分支。

暂停任务的最小结束接线：Agent 在既有审批请求边界内串行校验 Thread、logical_run_id、当前 checkpoint／整个 pending interrupt 群和未消费审批状态；只对确认**未 dispatch**的 pending tool call 通过官方 state update 生成明确“用户放弃，未执行”的取消 ToolMessage（status=error），清理对应 server-owned pending approval／grant，再经官方 `update_state(values=None, as_node=END)` 结束 pending tasks。已完成结果不得覆盖，未证实的外部写不得写成“未执行”或成功。客户端不能直接提交消息或任意 as_node/goto。

两次 update 期间原 scope 保持“结束中”，同 Thread 的新消息、Respond 和重复放弃共享当前任务的竞争保护，不能只依赖可能暂时消失的 APPROVAL_PENDING。仅 END 成功并 read-back 确认整群 next/tasks/interrupts 已消失后结算；部分失败保留 scope 和结束意图，由服务端按当前 checkpoint 受限重试。这里新增的是既有 scope 的结束分支，不是持久任务状态系统。

取消回执只匹配尚无真实结果、已确认未 dispatch 的 tool-call ID。清理仅限本次未消费审批／permit／协调待办；保留所有 execution-attempt 防重放记录和其他任务已成立的 Thread grant，不能批量清空安全账本。Workspace draft 等现有资源也按自己的 owner 结算，插件引用释放不替代它们的既有规则。

锁定 LangGraph 的隔离 probe 已证明：仅 END 会留下未配对 tool call；先补未执行取消回执，再 END，可使 next/tasks/interrupts 为空，同 Thread 随后新 HumanMessage 可运行，合成工程工具执行次数为零。这是框架公开接口可行性证据；**当前 OpenDesign 尚无这条完整 Stop 接线**。正式接线前用当前 approval state、真实 factory topology 及并行待审批 fixture 验证整群关闭、Respond／Stop 竞争与消息配对，不修改 checkpoint 私有存储，不伪造工程结果。

运行中 Stop 也不代表 RFEM/Rhino 已取消写入。Agent 继续用现有 claim，Provider 用自己的 execution journal/status 核实；后台 execution 存活或结果未知时显示“任务已停止，工程操作结果待核实，暂不能更新／卸载”，保留核实所需凭据和资源。只读查询确认后收敛；没有足够证据时指导用户核查实际模型，禁止静默重新 dispatch。

### 10.7 依赖释放与维护恢复

Agent 只有在官方执行已结束、pending approval 已消费／明确放弃、Provider 没有未结或未知工程执行时才释放该 logical scope。释放该任务的插件／Skills 引用后，Host 再清理不再需要的 owned 服务；多个 Thread 引用同一服务时，一个结束不能停止另一个。工程软件进程不属于被清理对象。

释放后 scope reference 从活动 registry 移除，后续 resume 必须查到有效引用才执行；历史 checkpoint 或后来重装不能复活旧批准。新普通消息生成新的逻辑身份与最新配置。无需持久 tombstone、历史扫描或为保留聊天长期保留活连接。

更新／卸载允许条件只有一处：无活动逻辑引用、无调用／后台 execution、无待核实写结果，且包/native 操作状态可安全结算。busy 提示给出对应会话的安全引用，用户从现有聊天批准、拒绝或结束任务；不建任务中心。结清后提示“任务已结束，可重试更新／卸载”；用户重新操作，不自动执行之前被拒绝的维护请求。

## 11. 本期运行边界与后续事项

本期要求当前应用运行期间的 Thread、HITL interrupt／Command(resume)、冻结配置、并发引用、Stop／放弃与安全结算。审批暂停恢复原任务与关闭整个桌面应用后继续任务是两项能力。

**关闭桌面应用后的 Run 恢复明确延后，不是本期 Gate。** 不设计无弹窗退出暂停、30 秒协调预算、RunControl shutdown 接点、资源引用重建或退出故障恢复验收；保持现有生命周期边界，不据 checkpoint 存在承诺下次能继续。安装／原生 journal 和已有工程 attempt 记录仍保留各自安全用途。

生产 Agent Server 拓扑、PostgreSQL／Redis／Docker 正式设施、多实例／多 worker、商业部署许可验证、正式安装包交付和生产灾难恢复统一留给独立任务。它们不阻塞市场、MCP、工具权限、Run 配置或当前审批机制的开发；本文件不为这些事项保留实施设计或验收矩阵。

## 12. RFEM／Rhino 迁移方案

### 12.1 迁移边界

迁移仅在未来实施授权后执行。本期不创建仓库、不移动文件、不发布。旧数据不迁移：允许重新安装、手动输入密钥和设置权限；旧格式不在正常 runtime 保留 fallback 读取。用户模型、Workspace、Thread、checkpoint 和独立导入 Skills 不是插件旧数据，禁止清理。

“不迁移”只指旧安装／配置／偏好不转换成新权威记录，不允许删除未结工程或审批证据。旧入口退役前由当前 owner 一次性清点未结 execution、unknown 结果、暂停审批、native journal 及其对应 artifact：必须已经结清，或由用户明确停止／放弃并完成工程结果处理后解除依赖；否则拒绝相关资产删除。旧 execution/journal 作为审计证据只读保留，不能被新系统自动接纳为新安装或重执行，不新增长期 legacy fallback。

插件重构不得批量改写已有 Thread 业务绑定或清空 checkpoint。新 server-only state 以可兼容的扩展保持原 graph topology，并验证历史可读与同 Thread 新消息；无法兼容的未结旧插件任务须先按上述边界处理，不能把删除整个 Thread 当作重装流程。

主仓库保留通用 Host/native adapters、Agent MCP/权限/快照/Skills 组合、Frontend 通用页面与生成契约；Provider 源码和软件能力迁至统一官方插件仓库。主仓库不 import 外置源码、不依赖源码目录存在来启动已安装插件。

### 12.2 RFEM

保留当前独立[RFEM package](../../../apps/backend/plugins/dlubal-rfem/pyproject.toml)、typed tools、session、error、执行 journal、worker lock、私有 CPython 构建与验证。八工具基线为 health_check、get_rfem_application_info、inspect_rfem_api、write_rfem_model、calculate_rfem_model、run_rfem_script、get_rfem_execution、read_rfem_results；不添加 RSTAB/RSECTION，也不把旧实验 Provider 恢复为参考实现。

迁入插件仓库后仍由实际 typed 声明导出 catalog；新增 metadata-only 配置与安全连接状态必须保持实际工具语义。RFEM 精确构建与 API2.14.13 绑定，实机观察 full_version 的前四组件及供应商完整身份，不能以主版本 6 允许其他构建。

通用 credential 管理从 RFEM 专属 Host 模块迁入共同机制，用户仍手动输入业务 API key。Provider 工程 credential 与 generation bearer 分别验证，不能放入文件、命令行、environment、URL 或 checkpoint。SDK 既有直接传值逻辑保留。

当前实际路径是 [credential-panel](../../../apps/desktop/src/components/plugins/plugins/dlubal-rfem/credential-panel.tsx) → [typed client](../../../apps/desktop/src/lib/plugins/client.ts) → [set_plugin_secret](../../../apps/desktop/src-tauri/src/plugins/commands.rs)／manager.set_secret → [SecretService.save／WindowsCredentialStore](../../../apps/desktop/src-tauri/src/plugins/dlubal_rfem/secrets.rs)。启动时 manager.start → read_secret_for_start／read_for_start → [ProviderProcess.start 匿名 stdin envelope](../../../apps/desktop/src-tauri/src/plugins/dlubal_rfem/lifecycle.rs) → [StartupEnvelope.Credential](../../../apps/backend/plugins/dlubal-rfem/dlubal_rfem_mcp/core/config.py) → [RFEMConfig.from_envelope](../../../apps/backend/plugins/dlubal-rfem/dlubal_rfem_mcp/rfem/config.py)／build_mcp → RFEMSession.connection → `Application(api_key_value=...)`。这是已存在路径；通用 slots、首次引导及状态分类是 T04/T13/T14/T26/T29 的目标。现有详情“验证”只查询 getTools，不能证明 Key 已通过 Dlubal API 认证；T18/T26 用有界真实只读验证替代这一成功主张。

现有 RFEM 工程技能仅在被确认属于插件附带内容时迁入该包 skills；已有用户独立导入副本保留来源，不按内容相同批量删除。

### 12.3 Rhino

迁移[Provider](../../../apps/backend/plugins/rhino/rhino_mcp)、[native Bridge](../../../apps/backend/plugins/rhino/native)、[contracts](../../../apps/backend/plugins/rhino/contracts)、构建／probe／独立 verifier 和测试。当前基线 70 tools、4 个 resource 声明（含 template）及 2 prompts 为源/发布检查目标，不是本轮实际软件调用结果。

保留软件 SDK、Bridge 命令执行与 typed validation；不改造成 Host 工具代理。Bridge GUID、ABI、capability digest、双 TFM 实际内容与 MCP 声明在生成 receipt 中交叉绑定。

未来 Stable supportedBuilds 仅包含 8.26.25349.19001。当前以 8.17 SDK 编译可以作为实现选择保留，但必须在唯一正式目标实测；不因为修改发布字符串就宣布兼容。nativeHost 识别与 Provider/Bridge 边界都验证精确身份，未知/多个软件实例按现有明确限制处理，不静默选择错误实例。

使用已验证的 Yak 本地包安装与卸载；保留 current-user pipe/process 身份核验、所有权 receipt 和重启要求。第一阶段不增加多 Rhino 实例、模型/Workspace 绑定或新的原生脚本宿主。

### 12.4 迁移可验收顺序

形成同一规范的两包及可独立验证制品 → 通用 Host/Agent 协议在内部测试包验证 → 接入通用 UI 及逻辑配置 → 精确软件完整实机验收 → 安装事务失败处理与离线验收 → 最后清理旧入口/发行源并受控发布。

旧源码只在新路径通过对应 owner 验证后退役。发行切换后客户端只引用一个官方市场；旧远程发行仓库不再作为正常更新来源。历史 Releases 的关闭/归档/删除由后续具体授权决定，不以“统一”自动删除远程历史。

## 13. UI 接线、来源与可理解错误

### 13.1 保持现有信息架构

复用 `/plugins`、`/plugins/skills`、查询参数选择、目录一行两项、详情对话框的标题及操作／左概览／右工具。保持现有主题、semantic tokens、字体、窄窗口与键盘路径；以实际本地组件为基线，不重画无关风格。

通用详情由已验证 presentation 和配置字段驱动，复用已安装 shadcn/Base UI 控件；不让插件传入 JSX、HTML 脚本、任意远程代码或完整专属页面。必要 secret 字段走受审查的通用密码输入，descriptor 只提供安全字段声明。工具三档控件取代重复的 enabled＋审批组合歧义，分组、搜索与折叠保留。

首次配置和“连接设置”按 8.3.1–8.3.3 的精确文案与状态接线；通用 Plugin Detail Dialog、规划的 PluginConfigurationPanel 和现有 PluginRuntimeProvider 共同呈现，持久状态仍来自 Host/Provider。普通表单由普通投影校验，Key 单独提交，不能以 full schema 的 required Key 阻止普通配置保存；响应与安装 operation 都校验身份／revision，旧响应不触发弹窗或变成已连接。

### 13.2 读写路径

| UI 内容／意图                | 来源／提交                        | 约束                                                          |
| ---------------------------- | --------------------------------- | ------------------------------------------------------------- |
| 官方市场、版本与更新         | Host 已验签目录安全视图           | 离线缓存标记和不兼容原因，不显示虚构可用                      |
| 安装／卸载／更新／开关／配置 | 集中 typed Host client            | plugin identity＋expectedRevision，不接受原始路径／命令／URL  |
| 密钥输入                     | Host Credential Manager 窄 IPC    | 只写和删除，不读回值；表单临时值保存后清理                    |
| 安装进度与恢复               | 根级 PluginRuntimeProvider        | 继续 operation ID/revision 规则，页面没有第二 store           |
| 工具预览、风险、用户偏好     | Agent 已验证发布视图＋偏好服务    | 无 connector 仍可读写；读回 revision 才算保存                 |
| 插件 Skills 来源             | 已验证包资源＋现有 Skill 管理视图 | 显示插件来源，独立导入不受插件开关牵连                        |
| 工具执行与审批／继续         | 唯一 MyAssistant Runtime          | 官方 parts、interrupt、respond/respondAll；不轮询第二执行详情 |

工具偏好等编辑可使用临时表单 state，但不能将乐观更新当作保存成功。普通设置保存后说明“下一次新任务生效”；当前旧任务仍使用旧配置，避免把界面最新选择当当前执行权威。

市场 refresh、软件连接 retry 和任务 continue 是不同动作，文案必须对应 owner 事实；重试不会改变未知工程写的 action identity。

### 13.3 错误与状态文案

保留 safe owner/category/message 和可用解决动作：市场无法刷新、包验证失败、宿主版本不兼容、需要密钥、密钥无效、软件未启动、软件忙碌、版本不兼容、待重启、服务恢复超限、工具契约失配、现有任务阻止更新、执行结果需核实、安装需恢复。

不把所有错误压成连接失败，也不把安装完成／已保存／请求已接纳误写为已连接／已执行／已验证。关键失败和终态持续可见，不能只 toast；未知结果不能给一键重复工程动作。诊断可更详细，但仍不暴露 secret、控制 token、不必要路径或原始上游异常。

Frontend 验收包括 light/dark/system、1440×900、1024×768、1920×1080，以及 390×844 浏览器响应式回归；Windows100%/125%/150%缩放另验。用户可键盘完成市场搜索、详情、开关、权限、配置、取消和卸载确认；不将 fixture 或自动 build 当作 native 状态证明。

## 14. 旧代码处置清单

下表是未来实施处置边界，本轮未执行。删除项均要求替代路径及引用检查，不能按目录名批量删除。

| 处置               | 当前路径／机制                                                                                                                                                                                                              | 原因与退役条件                                                                             |
| ------------------ | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------ |
| 保留／扩展         | [Host trust](../../../apps/desktop/src-tauri/src/plugins/host/trust.rs)、[download](../../../apps/desktop/src-tauri/src/plugins/host/download.rs)                                                                           | 签名、来源、redirect、proxy、length/digest 已有安全基础；扩展市场整体绑定                  |
| 保留／扩展         | [installer](../../../apps/desktop/src-tauri/src/plugins/host/installer.rs)、[snapshot](../../../apps/desktop/src-tauri/src/plugins/host/snapshot.rs)、[operation](../../../apps/desktop/src-tauri/src/plugins/operation.rs) | 安全解压、不可变内容、EFS 适配、持久 operation 保留；替换历史 layout 与不完整卸载提交      |
| 保留               | [process_tree](../../../apps/desktop/src-tauri/src/process_tree.rs)、[Host process](../../../apps/desktop/src-tauri/src/plugins/host/process.rs)                                                                            | suspended-create/Job Object/isolated environment，不替换为通用 shell                       |
| 复用／生成契约     | [agent_connection](../../../apps/desktop/src-tauri/src/plugins/host/agent_connection.rs)、[Agent control](../../../apps/backend/agent-server/app/control_api/plugin_runtime.py)                                             | 保留认证 snapshot/lease/drain，扩展活动逻辑引用与短维护互斥；模型不持有 Host 控制权        |
| 迁入共同 Host      | [RFEM secrets](../../../apps/desktop/src-tauri/src/plugins/dlubal_rfem/secrets.rs)及通用 launch/readiness/generation                                                                                                        | 凭据和 process 是宿主职责，保留安全实现并去插件名称绑定                                    |
| 收敛为原生 routine | [Rhino Host](../../../apps/desktop/src-tauri/src/plugins/rhino)中的 Yak、软件识别、pipe/peer/receipt 恢复                                                                                                                   | 原生平台工作不能由随包任意脚本替代；移除专属产品编排前保留恢复保护                         |
| 替换后删除         | manager 内 PackageRef、PackageRegistry 固定 enum/match；commands InstallRequest 与 operation package enum                                                                                                                   | 用受信 identity/data 及已有 routine 表达；内部测试包证明新增名字不改核心后退役             |
| 替换后删除         | [presentation](../../../apps/desktop/src-tauri/src/plugins/presentation.rs)、编译内置 catalog 作为生产更新权威                                                                                                              | 展示来自签名 Manifest、市场来自唯一官方源；内置受信种子可作为明确缓存，不能第二长期名单    |
| 替换后删除         | [RFEM 专属详情](../../../apps/desktop/src/components/plugins/plugins/dlubal-rfem)、[Rhino 专属详情](../../../apps/desktop/src/components/plugins/plugins/rhino)、client 固定 ID/detail kind、hook 固定 map                  | 通用详情和 typed 数据接通后去分支；保留适用布局和错误交互                                  |
| 复用并替换冲突语义 | Agent plugin_runtime/discovery/catalog/connections/registry/preferences/run_scope/execution_gate                                                                                                                            | 保留官方 MCP、验证、安全错误；替换 live 偏好阻旧 Run、单 generation 丢旧依赖、临时偏好主键 |
| 保留／扩展         | [审批 middleware](../../../apps/backend/agent-server/app/agent/params/middleware/approval)、EffectiveRunContext、Auth/run_requests                                                                                          | 保留 hard deny/HITL/permit/claim；只增加配置引用和必要准入验证                             |
| 保留／扩展         | [skill registry](../../../apps/backend/agent-server/app/agent/params/skills)、[Host skills](../../../apps/desktop/src-tauri/src/skills)、技能页面                                                                           | 独立导入、信任和只读挂载不退役；逻辑任务 content 保留替换 factory finally 清理             |
| 迁往统一仓库       | [RFEM package](../../../apps/backend/plugins/dlubal-rfem)、[Rhino package](../../../apps/backend/plugins/rhino)源码、locks、tests、native、release scripts                                                                  | 独立软件适配及独立依赖保留；主仓库不 import 外置 Provider                                  |
| 替换后删除         | 两包重复 release template 中的人工身份/version 和分散 catalog 出口                                                                                                                                                          | 根 Manifest 与生成 receipt 统一；独立 build/verify 仍按 package 运行                       |
| 仅确认已退役       | 旧实验 mcp-providers 树                                                                                                                                                                                                     | 当前规则明确已经删除；不得恢复、参考或把不存在目录再次列为待删除                           |
| 保持边界           | Workspace/知识库/附件/子智能体业务、唯一 assistant-ui Runtime                                                                                                                                                               | 与插件迁移无关，用户 dirty work 不 format/stage/commit                                     |

当前 Rhino server 注册已是显式 registry；不能沿用旧记忆中的 auto-discovery 描述来清理。迁出本身不要求删减 70 工具或 MCP 资源／prompt 声明。

## 15. 本地开发验收与证据要求

### 15.1 按能力划分的验收条件

下列是未来功能验收条件，不是本轮 Spec 的实现完成声明。取消原 G07 退出恢复与 G10 许可证调查要求；重新编号后的 G01–G06 仅约束当前相关能力，不要求先完成未来部署再开发市场或 UI。

| Gate | 当前能力验收                                                      | Owner／关键证据                                                             |
| ---- | ----------------------------------------------------------------- | --------------------------------------------------------------------------- |
| G01  | 根 Manifest、native typed schema、唯一身份、Stable 视图与签名绑定 | Host／构建；候选不改 published、完整批准视图与 Release 同源、离线信任       |
| G02  | 不可变逻辑配置 A/B/C 与捕获／维护互斥                             | Agent／Host；真实准入及 factory 接线，冻结偏好、Skills、retained connector  |
| G03  | 审批恢复、Stop／放弃、claim 防重放与外部结算                      | Agent／Provider；正常运行内整群结束、同 Thread 下一消息、未知结果不重复执行 |
| G04  | 包安装／凭据／软件检测／native 激活分离，更新／卸载安全           | Host/native；无 Key/软件仍安装、普通配置分阶段、真实认证和安全替换          |
| G05  | 同源预览、metadata discovery、三档权限与独立 Skills               | Provider／Agent／Frontend；未连接可配置，执行仍真实 MCPAdapter              |
| G06  | 精确 RFEM／Rhino 全功能验收、通用 UI 及旧入口清理                 | 两 Provider／Desktop；真实工程后条件，各作用域替代证据齐备再退役            |

G06的软件／通用UI替代验收先于T35候选，旧源码退役在T35最后确认及正式替代证据后由T36完成；候选报告应标明该退役子项待执行，不能要求T35前先完成T36而形成循环，也不能在退役前宣称G06全通过。

### 15.2 当前场景矩阵

| ID  | 场景                                                  | 必须观察                                                                        | 证据层级                      |
| --- | ----------------------------------------------------- | ------------------------------------------------------------------------------- | ----------------------------- |
| A01 | 市场刷新、新 Stable、未发布 main 候选、断网／坏目录   | published/根/binding 同一批准版本；开发候选不改视图，坏数据不替换良好缓存       | Host tests＋HTTP fixture      |
| A02 | 同协议内部测试包新增                                  | 不改插件名称枚举／页面／工具注册分支；仍通过同一签名校验                        | 内部 fixture＋diff            |
| A03 | 篡改、签名／来源／库存失配、旧序号、已知撤销          | 安装／执行准确拒绝；已安装离线可用不等于未知撤销已刷新                          | verifier＋Host tests          |
| A04 | RFEM/Rhino 本体均未安装                               | 可信包提交成功、默认开启、预览可配置；准确显示软件未就绪                        | Host fixture＋真实 Tauri      |
| A05 | 安装后才安装兼容 Rhino，再正常启动                    | 自动检测→本地 Yak apply/list→待加载→匹配 Bridge→真实连接；无二次下载            | 精确 Rhino＋native            |
| A06 | 未启动、无密钥、版本不兼容或实际 API 拒绝             | 包安装状态不反转；合理重试，真实工程调用报错，无写动作重发                      | 两 Provider＋native           |
| A07 | 下载取消、切页、事件乱序／丢失、资产提交中断          | operation/read-back 一致；由 worker 确认结算，journal 可修复资产                | Host tests＋native 故障       |
| A08 | 延迟 native 激活失败、尚未 apply 就卸载、软件后来消失 | 可重试／核实；未安装 native 时跳过其卸载，无法证明移除时保留归属与残留提示      | Yak fixture＋native           |
| A09 | Rhino 更新等待重启，旧 Bridge 仍加载                  | 包／native 状态分开，不混合新 Provider 和旧 Bridge 执行；后续 apply 重验依赖    | native＋版本 handshake        |
| A10 | 预览与真实 Tool 失配、完整分页声明                    | 预览来自 staged MCP；实际工具只来自 adapter；失配拒绝                           | MCP fixture＋Verifier         |
| A11 | 无 Key/软件的构建声明模式与安装后签名预览             | 真实 list_tools、零 Application/工程分发；UI 无须启动工程 Provider，非 ready    | Provider focused＋包验证      |
| A12 | 保存三档、重连／更新／重装后对账                      | 无变化工具保留，新增／语义风险变化重新默认，generation 不清权限                 | Agent Store tests＋UI         |
| A13 | 默认风险、允许／批准、hard deny                       | 默认已确认只读允许；写／未知风险批准；允许不覆盖强制限制                        | ExecutionGate focused         |
| A14 | 场景 A：提交 A 后改设置，再同 Thread 发 B             | A 保留原工具／普通权限／普通配置值及 revision，B 取最新；提交到执行间隙也不漂移 | 官方 Server fixture           |
| A15 | 场景 B：HITL 时改设置、批准／拒绝后恢复               | 原 logical ID／snapshot／Skills，旧 claim 不换 key 重发                         | 官方 Server＋MCP fixture      |
| A16 | 场景 C：多 Thread 并发，关闭插件                      | 新 B 无能力，旧 A 保留原通道；一个结清不撤另一个依赖                            | Agent/Host concurrency        |
| A17 | HITL 与工具调用间隙申请更新／卸载；捕获竞争           | 有引用即 busy；无引用维护原子阻新捕获，旧资产不被改                             | 受控 barrier fixture          |
| A18 | 运行中 Stop 与后台／未知工程执行                      | 官方取消后 read-back；无外部结算不释放，提示核实且不重放                        | Server＋Provider fixture      |
| A19 | 放弃单个／并行 HITL，Stop／Respond 竞争               | 整群校验、未执行取消回执、无模型／工具继续；next/tasks 清空，新消息可开始       | 官方 Server＋真实 App fixture |
| A20 | 原配置同 artifact 重连、新 generation、契约失配       | 逻辑／action 身份不漂移；原 attempt 不重复 dispatch；失配准确失败               | MCP＋ExecutionGate fixture    |
| A21 | 卸载保留配置／密钥、彻底清理中途失败                  | 按归属／revision 清理，未知结果证据保留，secret 不伪造可回滚                    | Host/native tests             |
| A22 | 插件 Skills 关闭／卸载与独立导入同名内容              | 原 scope 内容保留，新任务撤插件来源；独立来源不删除                             | Skill registry＋UI            |
| A23 | state/schema/read/update factory、保留字段注入        | topology/state schema 一致，零进程／捕获副作用；注入拒绝                        | 官方 Server／SDK              |
| A24 | 两插件新路径替代与旧入口退役                          | 精确软件实测与新 UI 通过，未结执行／审批先处理，再删旧注册与发行源              | 各 owner tests＋diff          |

安装中断的 A07 只验本机资产事务，不要求关闭应用后恢复 Run。A14–A20 在当前开发态应用运行期间验证，不含生产部署、桌面重启恢复或分布式 worker。

Key 行为纳入现有场景，不增加任务：A04 验无 Key 安装默认开启、一次引导／稍后／重装保留 Key／Rhino 不弹；A06 验普通 `{}` 保存、Key 保存未验证、不可达不报认证失败、有界只读验证、真实认证／授权／配额及不确定原因、零付费轮询；A11 验声明模式及八工具缺 Key 时零工程分发；A21 验活动／HITL／后台未知时更换／删除 Key 无副作用、结清后重试及迟到验证 revision 拒绝。覆盖 T04/T05/T11–T14/T17/T18/T24–T26/T28/T29/T32/T34，正式实机证据仍与 fixture 分开。

### 15.3 两软件真实功能验收

RFEM 仅 `6.14.0013.249`，Rhino 仅 `8.26.25349.19001`。测试模型与用户日常模型隔离，记录 Provider/plugin/Bridge/software 的准确身份。

RFEM 覆盖八工具及 Key 门槛、无 Key 安装／首次引导／稍后、真实只读认证、软件不可达与认证／授权／配额分类、活动时更换／删除保护、软件启动前后、完整生命周期、审批、后台结算和实际模型／结果后条件。授权／额度实机案例只用合法隔离测试凭据及可提供的实际响应，不为制造错误耗尽团队额度；不能真实触发标未执行，保留确定性分类测试。Rhino 覆盖 70 tools、resources/prompts、无软件先安装且无业务 Key 弹窗、Yak 延迟 apply、正常启动／重启、几何读写、批准／拒绝／Stop、Bridge 一致性及安全卸载。

不能用主版本、修改 supportedBuilds 或一次成功 tool invocation 代替完整验收。声明 discovery、真实工具响应和工程后条件分别取证；逐项记录未执行项和实际软件限制，不虚构结果。外部非幂等写 result unknown 时先核实，不能自动重发来取得“成功”证据。

### 15.4 既有验证入口与证据层级

后续实现遵循 [Desktop](../../../apps/desktop/AGENTS.md)、[Frontend](../../../apps/desktop/src/AGENTS.md)、[Tauri](../../../apps/desktop/src-tauri/AGENTS.md)、[Agent](../../../apps/backend/agent-server/AGENTS.md)、[Provider](../../../apps/backend/plugins/AGENTS.md)与[测试](../../development/testing.md)，按受影响 owner 执行已有命令：

```powershell
# Desktop，apps/desktop
pnpm run check:plugin-contracts
pnpm run check:skill-contracts
pnpm run typecheck
pnpm test
pnpm run lint
pnpm run format:check
pnpm run build
pnpm run test:e2e

# Tauri，apps/desktop/src-tauri
cargo fmt --check
cargo clippy --all-targets -- -D warnings
cargo test
cargo check

# Agent，apps/backend/agent-server
uv run python -m pytest -q
```

各 Provider 继续在各自独立环境运行 frozen lock、pytest、Ruff、mypy 与 native verifier，不创建根 Python 环境。Spec 不展开逐文件编码步骤或命名不存在的测试入口。

报告区分静态审计、现有 focused tests、临时官方接点 probe、full suite/build、browser fixture、真实 Tauri、真实软件及安装事务故障；这些不能相互替代。本轮实际执行见 17.2，未运行的矩阵仍是未来要求。

## 16. 可实施性、最小验证与范围收敛

### 16.1 已足够进入实施计划的部分

根 Agent Plugins 1.0.0／官方 Skills、现有 Tauri 可信安装和单一官方市场、独立插件仓库与版本、包安装与工程连接解耦、签名预览与工具权限、普通设置下一逻辑任务生效、单一 assistant-ui Runtime、旧入口清理的总体边界均已明确。没有发现需要另造 Agent Runtime、审批系统或安装器的理由；实施计划可沿现有 owners 分开推进。

准入配置到 factory/checkpoint 的官方接点、HITL 保留状态以及官方结束 pending tasks 已有锁定版本隔离验证。尚未接入的应用行为仍标为缺失，不因 probe 通过宣称重构完成。

### 16.2 仅需先做的最小应用验证

| 验证                                  | 最小方法／通过条件                                                                                                                                                             | 影响范围                                                 |
| ------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | -------------------------------------------------------- |
| P01：冻结引用与 A/B/C、捕获／维护竞争 | 用现有 factory、EffectiveRunContext、确定性 model/MCP fixture；设置保存后旧任务不漂移，下一消息更新，HITL/并发资源不早释放，拒绝准入无泄漏                                     | 先于替换 run_scope/registry 行为；不阻市场、包或 UI 开发 |
| P02：暂停整群结束与 action 身份       | 同一 fixture 覆盖并行待审批、Stop／Respond 竞争、server-owned pending/grant 清理、消息配对及同 artifact 重连；无重复 dispatch，结束后新消息可开始                              | 先于启用新的 Stop／放弃和 transport 身份调整             |
| P03：声明模式、只读验证与后台结算     | 构建／测试真实 list_tools 无 Key/软件、零工程执行，UI 用签名预览；核 SDK 构造请求计数／同步 RPC 超时及清理、typed 错误分类；journal/status 的 busy/unknown 不依赖业务 Key 验证 | 先于 T14/T18；T29/T30 再验实际制品                       |

三项均使用现有框架与测试接点，不引入正式运行模块。若现有 Provider 缺少安全结算状态，应在该 Provider 的已有 lifecycle／execution owner 补最小 typed 表达，不能用 MCP inFlight 代替后台工程执行。新 Host extension 的 typed schema、延迟激活与实际包验证是普通实施／验收工作，不再设独立未来部署前置 Gate。

### 16.3 保留的实际风险与处理

| 风险                                     | 最小处理／限制                                                                      |
| ---------------------------------------- | ----------------------------------------------------------------------------------- |
| 官方规范未定义 native 安装               | 一处 Host typed extension；当前 Rust 类型复用、生成契约，不维护第二规范             |
| 偏好／descriptor 在 factory 重建时漂移   | logical scope 引用、retained connector 与短维护互斥；P01                            |
| generation 改变旧 action、并行 Stop 竞争 | 原逻辑 action／claim 不重建 key；官方 state 结束与整群串行校验；P02                 |
| 声明被误作工程 ready、SDK 阻塞与后台结算 | P03 核零 Key 调用、有界认证及 owner 状态；timeout 不等于 RPC 已取消                 |
| Yak 与包／loaded Bridge 非原子           | 安装／原生状态分离、existing journal/observe、只读身份验证；pending/repair 准确展示 |
| 缺失 scope 或不可验证资源                | resume 安全拒绝，不换成最新包；不宣称跨进程恢复                                     |
| 离线撤销信息非最新                       | 本机已知撤销单调保留；缓存和启动完整性照常验证                                      |
| 精确软件／工程正确性尚未验收             | G06 完整实机验收；当前不能宣称完整支持                                              |

### 16.4 删除或延后的复杂度

本期不保留独立 Store 快照内容仓、持久 Run 依赖索引、两阶段 reservation、永久 tombstone、长期 Agent maintenance fence、prepared-session 框架或跨 owner 分布式事务。对应职责收敛到现有 EffectiveRunContext/checkpoint、logical scope、registry 和 Host operation/activation 状态；必要的活动保护没有删除。

退出暂停／恢复、生产部署／多 worker／灾难恢复、正式安装包与商业部署许可验证明确延后。用户已确认授权，许可证调查从本期 Gate、风险阻断与验收条件移除；签名、哈希、可信来源、完整文件验证及原有工程防重放保持。

后续实施将按实际行为更新最近的长期架构／ADR 与 status；本轮仅修订 Spec，不覆盖用户正在编辑的长期文档，也不将目标描述成当前事实。

## 17. 参考索引、自审与审阅事项

### 17.1 官方参考索引

本轮实际核查版本见第 4 节；固定 commit 链接优先于 main。资料的功能位置可变化，实施必须用锁定接口继续验证。

- Codex：[正式 release](https://github.com/openai/codex/releases/tag/rust-v0.162.1)、[固定 commit](https://github.com/openai/codex/commit/092d3acd6bec3e3a14bdc7e7a2810ab628ab759d)、第 4.2 节六个入口及 portable parser。
- 官方插件仓库：[固定 commit](https://github.com/openai/plugins/commit/0722921d5542fc593105c27bd52630babd8b8c2a)、第 4.2 节真实 Marketplace 和两个真实包。
- Agent Plugins：[规范 1.0.0](https://github.com/agentplugins/agent-plugins-spec/blob/v1.0.0/spec/1.0.0.md)、[状态与 draft 区分](https://github.com/agentplugins/agent-plugins-spec/blob/ff8ab5e392cc87bd88d87c060815a87490e51003/README.md)、[官网](https://agent-plugins.org/)。
- OpenAI：[插件包装](https://developers.openai.com/plugins/build/plugins)，公开格式与托管 OpenAI 能力分开。
- LangChain：[MCP connections](https://docs.langchain.com/oss/python/langchain/mcp/connections)、[官方工具转换](https://reference.langchain.com/python/langchain/mcp/tools/as_langchain_tool)、[middleware](https://docs.langchain.com/oss/python/langchain/middleware/overview)。
- Deep Agents：[Skills](https://docs.langchain.com/oss/python/deepagents/skills)、[overview](https://docs.langchain.com/oss/python/deepagents/overview)。
- LangGraph：[graph rebuild](https://docs.langchain.com/langsmith/graph-rebuild)、[persistence](https://docs.langchain.com/oss/python/langgraph/persistence)、[interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts)、[state update](https://docs.langchain.com/oss/python/langgraph/checkpointers#update-state)、[durable execution](https://docs.langchain.com/oss/python/langgraph/durable-execution)、[cancel-run](https://docs.langchain.com/langsmith/cancel-run)、[local dev](https://docs.langchain.com/langsmith/local-dev-testing)。
- assistant-ui：[LangChain Runtime](https://www.assistant-ui.com/docs/runtimes/langchain)、[LangChain 前端重连](https://docs.langchain.com/oss/javascript/langchain/frontend/join-rejoin)，并核对本地 0.0.36/1.0.32/1.9.31 源码与 declarations。
- Tauri：[calling Rust](https://v2.tauri.app/develop/calling-rust/)、[2.11.2 RunEvent](https://docs.rs/tauri/2.11.2/tauri/enum.RunEvent.html)。
- Dlubal：[exact API2.14.13](https://pypi.org/project/dlubal.api/2.14.13/)、[API Service](https://www.dlubal.com/en/products/dlubal-api/api-service)、[Key 认证与访问限制](https://apidocs.dlubal.com/access_control.html)、[vendor MCP 安装前提](https://apidocs.dlubal.com/installation_mcp.html)、[RFEM Application](https://apidocs.dlubal.com/source/rst_methods/rfem_methods.html)、[请求计费](https://apidocs.dlubal.com/pricing.html)。与锁定 SDK 源码一并核实，不用 vendor 最新 MCP 指南替代项目自有 Provider。
- McNeel：[Yak CLI](https://developer.rhino3d.com/guides/yak/yak-cli-reference/)、[安装卸载](https://developer.rhino3d.com/guides/yak/installing-and-managing-packages/)、[RhinoCommon NuGet](https://developer.rhino3d.com/en/guides/rhinocommon/using-nuget/)。
- GitHub：[Immutable Releases](https://docs.github.com/en/code-security/concepts/supply-chain-security/immutable-releases)、[release integrity](https://docs.github.com/en/code-security/how-tos/secure-your-supply-chain/secure-your-dependencies/verify-release-integrity)、[artifact attestations](https://docs.github.com/en/actions/how-tos/secure-your-work/use-artifact-attestations)、[secure Actions](https://docs.github.com/en/actions/reference/security/secure-use)。

### 17.2 定向修订的自审与验证记录

本轮完成用户指定的定向审查：安装／激活／连接分别归属；正式部署、退出恢复与许可证调查不再进入 Gate／场景／风险阻断；逻辑 scope 不等同物理 run_id；A/B/C 与普通偏好／硬限制分开；审批暂停保持资源，Stop／放弃后正面结算；未知工程写不重复；root/native/receipt/market 不重复维护身份；现有 owner 和独立 Skills 保留。

实际证据区分如下：

- **现有 Agent focused tests**：本轮只读运行 8 组相关测试，65 passed、1 个 MCP beta warning，exit 0；覆盖请求边界、factory access context、EffectiveRunContext、Workspace／approval resume、ExecutionGate 与 Skill reload 的既有行为。它们未证明新 logical scope、retained descriptor 或暂停 Stop 已实现。
- **官方接点隔离 probe**：锁定版本 dev Server、独立临时 graph/Auth/middleware、InMemory state 与合成模型／工具。HTTP 验证 config/context 到 factory/checkpoint，HITL cancel 的限制、取消 ToolMessage＋END 和同 Thread 下一消息；exit 0。未接触日常 Agent state、真实 Provider、软件或模型 API，临时脚本不是新增正式模块。
- **根契约示例**：canonical 与 v1.0.0 发布 schema 均校验通过、零错误，两项负向 control 正确拒绝。仅证明官方根结构，不证明本项目 native schema、签名制品、市场或工程行为。
- **文档验证**：根 `scripts/check-docs.ps1` 与目标 Prettier check 通过；77 个本地相对链接均存在且未越出仓库，3 个 JSON 示例可解析，R01–R21／G01–G06／A01–A24 顺序唯一，代码 fence 配对及延期范围一致性检查通过。目标 `git diff --check` 通过；因本文件仍未跟踪，另用 no-index 新文件 whitespace 检查确认零诊断。

现有 focused tests 的实际命令（Agent Server 独立已有环境，无依赖更新）：

```powershell
& './.venv/Scripts/python.exe' -B -m pytest -p no:cacheprovider -q tests/agent/test_run_requests.py tests/agent/test_graph_factory_access_context.py tests/agent/test_effective_run_context.py tests/agent/test_workspace_approval_resume.py tests/agent/test_approval_resume_boundary.py tests/agent/test_plugin_execution_gate.py tests/agent/test_approval_gate.py tests/agent/test_skill_run_reload.py
```

隔离 HTTP probe 复用现有 `tests.support.agent_server_process.running_agent_server`，临时 graph/Auth 使用本地 Agent API 0.14.0、inmem 0.34.0、LangGraph 1.2.11、SDK 0.4.4；不修改真实应用。观察到 HITL `run_status=success`、cancel 拒绝且 interrupt 保留、结束后 `next=[]/tasks=0`、下一消息 `new-message-ok`、`synthetic_action_executed=False`。公开 state update 与特殊 END 路径核对已安装的 `langgraph_api/api/threads.py:297` 和 `langgraph/pregel/main.py:2143`；源码和 probe 是该锁定版本结论，未把最新文档直接当作应用已实现。临时 server、数据和 fixture 已清理。

checker 自带测试本轮再次在“valid fixture”失败，exit 1；静态核对确认其生成夹具仍未含当前 checker 要求的 ADR 0014、0015、0016。该测试不读取本 Spec。主仓库文档检查通过；本轮未修改测试脚本，不声称 checker suite 通过。

以上 focused tests 和隔离 probe 属于上一轮定向修订的实际证据；本次批准／writing-plans 不把它们重新记为本轮执行。当前阶段仅此 Spec 与实施计划文档可写；产品、依赖、迁移、远程操作及矩阵真实验收尚未授权执行。

2026-10-13 批准／writing-plans 文档检查：两处澄清及审批状态完成，[实施计划](../plans/2026-10-13-unified-plugin-system-refactor.md)记录7阶段36任务及主代理自审。根治理、目标格式、链接／JSON、标准根带／不带 Codex 扩展的两schema校验、文档空白检查已通过；checker自测首个fixture失败，缺ADR0014–0016，未在本轮修脚本。没有重新执行产品tests、P01–P03、native或真实软件验收。

本次最终精修（2026-10-13）：1.4固定当前工作区及安全diff/Commit边界，7.3定稿P路径/远端/main与T06早期创建，7.5分开draft验收／Stable最后确认／发布后匿名复验，9.2采用语义名和确定性异常消歧，15.1区分G06真实替代证据和T36后续退役，相关状态及授权同步。既有总体架构、普通配置冻结、单Runtime、供应链与独立Skills不变。实际文档／路径／命令／DAG／算例检查及checker自测失败见实施计划末尾本次记录；未执行产品任务或创建插件仓库，当前源树并行变化未被覆盖。

本轮 API Key／Stable 定向完善（2026-10-13）：修正第二个1.3为1.4；6.4及7.6保留required Key并派生阶段规则，8.3补齐必需凭据、保存/真实验证、收费请求限制、活动资源保护与一次通用引导；9.1明确构建声明/签名预览/工程callable，10.5保持普通冻结与凭据真实失效的界线，12.2核当前Key代码流，13/15/16同步UI、验收和P03。7.3–7.6增加自动生成published Stable视图、单一Host typed签名绑定、按同一main提交读取及native兼容边界，未批准开发版本不进入正式市场。两文档自审、Schema算例、107个本地链接、36任务DAG及实检结果见实施计划末尾本轮记录；checker自测既有fixture失败如实保留。所有新行为均为实施目标，本轮没有执行T01–T36或业务API请求。

### 17.3 审阅导航与停止点

| 本轮审阅问题                       | 位置／结论                                                                   |
| ---------------------------------- | ---------------------------------------------------------------------------- |
| 当前开发范围与延期是否一致         | 1、2 R19、11、15–16；部署、退出恢复、许可调查无本期阻断                      |
| 插件先安装、软件后来就绪           | 8.1–8.2；包提交先完成，Host 延迟 native 激活，正常启动／重启后验证连接       |
| 原生失败如何继续、更新卸载何时放行 | 8.5–8.6、10.4、10.7；existing journal＋活动依赖，未知结果先核实              |
| Run A／下一消息 B／HITL／跨 Thread | 10.1–10.5；原 scope 与 retained 资源，新任务最新配置，P01/P02 验应用接线     |
| 暂停任务如何真正结束               | 10.6；Respond 拒绝和整任务放弃不同，官方 state update＋END，P02 验整群与竞争 |
| RFEM 契约是否真实可实施            | 7.6；官方根例已验证，native 明标专属待生成，同一 receipt/inventory 绑定      |
| 哪些可以计划、哪些先验证、哪些延后 | 16.1–16.4；不以未来设施阻断当前核心功能                                      |

批准记录：2026-10-13 总体架构批准有效，既有 writing-plans 已完成。本次按用户确定的当前工作区、独立插件仓库、语义工具名、DAG及提前建库安排精修两文档，完成后等待最终审阅；当前不执行任务。用户确认后直接按已定稿计划进入实施，沿用已确定的创建／Commit／Push权限，仅正式 Stable Release／收录保留最后确认。
