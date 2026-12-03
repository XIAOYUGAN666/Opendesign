# Rhino 插件桥接与多实例管理实施 Plan

> 执行时使用 Superpowers 的 `executing-plans`，由当前执行者逐项推进。勾选项以实际检查结果为准。

**目标**　让 Rhino 启动后保持桥接停止。用户和智能体按实例启停，在同一套原生命令上操作，并使工程工具准确定位 Rhino 文档和 Grasshopper 定义。

**架构**　Rhino 插件在 UI 线程维护一个原生操作实现。命令行直接调用，设置页和 MCP 通过同一个包内管理客户端调用。工程工具按请求指定目标，最后在 Rhino UI 线程比对实际文档。

**技术栈**　Rhino 8 Windows、C#／RhinoCommon／Grasshopper、Windows 命名管道、Python 3.12、现有 MCP SDK、OpenDesign Desktop 和正式签名市场。

**Spec**　[Rhino 插件桥接与多实例管理](../specs/2026-12-02-rhino-plugin-instance-management.md)

## 全局约束

- 实施文件均位于独立插件仓库的 `plugins/rhino/`，以 Spec 第 6 节为改动清单。主仓库复用现有设置、工具发现和审批接口。正式市场产物由现有发行流程生成。
- **只运行新版。** 原生与 Connector 以同一已安装发行版本、桥接身份及合同摘要匹配。移除旧 `mcp…` 注册名和设置动作、旧状态解析、旧管理管道、旧工程信封及全局 `targetPort` 路由。Rhino 尚未就绪时提示加载新版，必要时重启。
- 标准操作为 `odstart`、`odstop`、`odstatus`、`odversion`、`odtest`。端口范围为 `0–65535`，`0` 表示系统自动分配。所有监听为独占的 `127.0.0.1`。
- 安装、加载、发现、状态刷新和首次工程工具调用均保持原监听状态。启动只来自上述三条入口之一的明确请求。常规工程任务无需调用有副作用的原生自检。
- 发行验收从 OpenDesign 的官方签名市场下载安装。保留仓库现有工作改动及已保存的连接器启停和审批偏好。任务复核时按仓库规则检查差异和明确发行范围。

## 重点复核

| 易出错的输入或现场状态 | 预期行为与对应任务 |
| --- | --- |
| 插件已加载，但还没有监听 | 设置和 MCP 仍可发现并启动。状态和诊断查询只读，见任务 1–2 |
| 第三方已占端口，或两个入口并行启动 | 明确报告占用，或两次操作回读到同一个已启动端口，见任务 1、5 |
| 市场更新后 Rhino 尚未加载新版，或旧记录仍在磁盘 | 只提示加载新版，管理及工程请求都不会落到旧组件，见任务 2–3、5 |
| 请求等待期间切换 Rhino 或 GH 文档，或 PID、端口被复用 | 派发前核对实际身份，文档保持原状态，见任务 3、5 |
| 关闭时请求已经执行但回执丢失 | 保留结果未确认，回读现场后再决定后续操作，见任务 1–3 |

## 任务 0　基线与工作范围

- [ ] 在插件仓库根记录 `git status --short`，核对 Spec 列出的改动文件。阅读该仓库的 `AGENTS.md` 及 `docs/releasing.md`。核对目前正式市场版本、源码中的设置去重与同文件已有改动，保留工作区内容。
- [ ] 确认原生 Rhino Bridge 与 Connector 的现有签名身份、配置 schema 生成路径、`tools/list` 世代和文档身份字段。后续只使用现有身份来源和工具注册入口。

## 任务 1　桥接按需启动和原生命令共用实现

**文件**　修改 `native/RhinoMcpBridgePlugin.cs`、`BridgeController.cs`、`BridgePortSelection.cs`、`InstanceStatusFile.cs`、`InstanceManagementPipe.cs`、`Commands/BridgeCommands.cs`、`Commands/MCPTestCommand.cs`。新增 `native/BridgeOperations.cs`，删除 `native/WindowTitleTag.cs`。更新 `native/tests/BridgePortSelectionTests.cs`、`ShutdownTests.cs`，新增 `BridgeOperationsTests.cs`。

**接口**　原生公共入口为 `BridgeOperations.Execute(BridgeOperationRequest request) -> BridgeOperationResult`，由 UI 线程调用。操作 ID 为五个 `od…` 名称。请求按操作携带 `port` 或 `visual`、`grasshopper`、`delay`。结果含 `action`、`success`、`status`、实际 `port`、`bridgeVersion`、`outcome`、`reason` 和 `output`。自检另带测试统计。实例心跳与管理管道使用管理协议 2。

- [ ] 在原生测试中加断言。 `LoadsWithoutTcpListener` 断言初始状态为 `stopped`、端口为空、诊断可以读取。 `AutomaticStartReusesActualPort` 断言 `port=0` 返回大于 0 的实际端口，第二次 `outcome == alreadyListening` 且端口一致。 `OccupiedPortLeavesBridgeStopped` 断言 `reason == portInUse`，原监听者还在。 `RejectsPortChangeUntilExplicitStop` 断言 `reason == portChangeRequiresStop`，原端口保持。 `SetupFailureReleasesListener` 验证已绑定后初始化失败能释放端口。 `CloseDoesNotConfirmAnUnsettledCommand` 验证关闭时的工程回执语义。
- [ ] 在 `plugins/rhino` 运行 `dotnet test native/tests/RhinoMcpBridge.Tests.csproj -c Release -p:RestoreLockedMode=true --filter "FullyQualifiedName~BridgePortSelectionTests|FullyQualifiedName~BridgeOperationsTests|FullyQualifiedName~ShutdownTests"`。确认新断言在旧行为下失败。
- [ ] 移除 `OnLoad` 中的监听启动调用。保留实例状态、管理服务和认证控制初始化。启动以已绑定的独占 loopback socket 交给服务，自动端口由操作系统返回。启停共用原生锁，发布状态时使用实际监听；异常时清理本次资源。退出走已有清理及未决命令处理。
- [ ] 用 `BridgeOperations` 统一五项操作。命令行解析选项，管理管道校验协议 2、请求字段和目标身份后转发。两条入口用统一的错误和结果。自检默认 `visual=false`、`grasshopper=false`、`delay=500`，延时范围 `0–5000` 毫秒。原生命令参数取消直接返回取消。实例心跳只发布当前协议及本实例状态，启停后立即刷写，不再写 Rhino 窗口标题。
- [ ] 重跑本任务原生测试，确认通过。核对当前注册表只包含五个 OpenDesign 桥接命令名，旧名没有注册为别名。

## 任务 2　把同一套操作接到设置页和 MCP

**文件**　修改 `plugin.json`、`connector/src/rhino_mcp/{instance_management,instances,configuration,setup,server}.py`。新增 `connector/src/rhino_mcp/tools/instance_tools.py`。更新 `connector/tests/connector/{test_instance_selection,test_setup,test_managed_bootstrap,test_metadata_startup,test_mcp_annotations,test_mcp_census}.py` 和 `connector/tests/fixtures/expected_mcp_catalog.json`。

**接口**　Python 管理适配入口为 `run_bridge_operation(action, instance_id, arguments, expected_executable) -> BridgeOperationResult`，映射任务 1 的原生回执。插件设置动作使用 `od…`，通用清单动作 `status` 与窗口定位 `locate` 仅供导航。MCP 的公开接口如下。

| MCP 工具 | 参数 | 原生操作及行为 |
| --- | --- | --- |
| `list_rhino_instances` | 无 | 读取实例和加载状态 |
| `start_rhino_bridge` | `instance_id`、`port=0` | `odstart`，改变监听状态，可复用同一监听 |
| `stop_rhino_bridge` | `instance_id` | `odstop`，结束该实例的监听与连接 |
| `get_rhino_bridge_status` | `instance_id` | `odstatus`，只读 |
| `get_rhino_bridge_version` | `instance_id` | `odversion`，只读 |
| `test_rhino_bridge` | `instance_id`、`visual=false`、`grasshopper=false`、`delay=500` | `odtest`，有副作用，走现有审批 |

- [ ] 补测试断言。`test_management_catalog_is_available_while_bridge_is_stopped` 断言六项管理工具可发现且清单能看到停止的实例。延续 `test_no_rhino_or_bridge_metadata_is_discoverable` 对 Rhino 关闭现场的验证。`test_rejects_old_status_or_management_protocol_before_action` 断言旧记录只得到新版未就绪提示，且不会打开旧管理管道。`test_configuration_uses_current_schema_projection` 断言 schema 无 `targetPort`，宿主投影保留合法的 `timeout` 等偏好。`test_settings_and_mcp_share_start_result` 断言同目标、同请求得到相同实际端口、状态和错误类别。`test_action_timeout_does_not_replay` 断言等待到期后只回读状态。
- [ ] 在 `plugins/rhino/connector` 用 `uv run --frozen --extra test python -B -m pytest -q` 加本任务的测试文件路径，先运行新增场景确认失败原因。
- [ ] 用现有 Windows Rhino 进程枚举识别实例。校验新版状态格式、心跳以及 PID 和进程开始时间；连接时再次核对管道对端身份、Rhino 可执行文件和当前发行版。仅打开协议 2 的管理管道。读取失败或等待超限时，按“派发前失败”和“执行结果未确认”分类，结果通过查询回读。
- [ ] 在包 manifest 中声明五项设置命令和新版状态字段，确保 `setup.settings.toolSettings` 缺席。MCP 管理工具注册使用现有 SDK schema 与工具注解。设置回执按宿主现有字段投影，MCP 使用同一原生结果的结构化字段。清单和诊断不需要工程 TCP 连接。
- [ ] 在 `configuration.py` 删除 `targetPort`，读取宿主按当前签名 schema 提供的 `PLUGIN_CONFIGURATION`，缺失时走当前默认配置。旧值由宿主通用配置投影排除；设置管理动作无需普通配置文件。同步更新 `server.py`、`setup.py` 及 `instance_management.py` 对旧字段的引用，正式 Connector 只认当前 schema。
- [ ] 更新并核对签名包的 MCP 目录基线，验证工具启停和审批注解。重跑本任务测试，确认通过。第 3 项工程路由测试同时作跨层复验。

## 任务 3　工程调用逐次验证实例和文档

**文件**　修改 `contracts/protocol.json`、`native/{BridgeServer,BridgeController,RequestContext}.cs`、`connector/src/rhino_mcp/{instances,server,stdio_bridge,bridge}.py`。更新 `native/tests/{BridgeProtocolTests,RequestContextTests}.cs`、`connector/tests/connector/test_connection.py`，新增 `test_instance_routing.py`。同步更新任务 2 的目录基线。

**接口**　原生工程信封要求 `target`。MCP 工程工具共同接收 `rhino_target: {instance_id, rhino_document_id?, gh_document_id?}`，保留相机和缩放工具的原有参数。首次 `get_context` 允许目标只含 `instance_id`。写入必须具备 Rhino 文档身份，写入已有 GH 定义还需 GH 身份。打开或新建文档的工具先确认原目标，再回读新身份。管理与静态帮助工具沿用自己的参数。

- [ ] 加原生和 MCP 场景。`RejectsLegacyEnvelopeWithoutTarget` 断言旧工程信封被拒。`RejectsChangedDocumentBeforeMutation` 断言队列等待期间切换当前 Rhino 或 GH 文档时，写入次数为 0。`test_rhino_and_gh_owners_are_isolated_per_target` 断言同一 MCP 会话交替访问 A、B 时正确回读，B 的撤销组与 A 隔离。`test_reused_pid_or_port_never_dispatches` 断言进程重建或端口被其他实例占用时派发次数为 0。`test_explicit_document_id_must_match_existing_tool_parameter` 断言双重文档字段不一致会被拒绝。`test_unknown_result_blocks_replay_for_that_target` 断言 A 写入结果未知时 A 不重放，B 的已验证工作仍可继续。
- [ ] 在插件目录运行 `dotnet test native/tests/RhinoMcpBridge.Tests.csproj -c Release -p:RestoreLockedMode=true --filter "FullyQualifiedName~BridgeProtocolTests|FullyQualifiedName~RequestContextTests"`。在连接器目录运行 `uv run --frozen --extra test python -B -m pytest -q tests/connector/test_instance_routing.py tests/connector/test_connection.py`。确认新增场景在缺少目标合同的实现上失败。
- [ ] 在现有 MCP 注册与调用入口统一注入、校验、转发工程目标。透传经校验的目标到 `RhinoConnection` 和工程信封，避免逐工具重建参数声明。删除默认实例选择和 `StdioBridgeSlot._target` 粘连。每次按实例身份读取实际端口并获取认证租约。保持同一原生实例的现有命令串行，撤销所有权和未确认结果按目标隔离。
- [ ] C# 解析新版工程目标，并在 Rhino UI 线程捕获实际文档后的同一派发内核对目标、现有文档和适用的 GH 定义。授权的打开、新建或切换操作完成后，调用方按同一实例重新回读身份。认证失败、目标不匹配或读回缺失时返回可定位的错误。
- [ ] 重跑本任务原生和连接器测试，再运行连接器的 `test_mcp_census.py` 与 `test_mcp_annotations.py`。现有测试中的直接工程请求改为走同一个新版目标信封。确认新版目标已进入真实 `tools/list`，现有业务参数与权限类别保持准确。

## 任务 4　更新包内角色、技能和使用说明

**文件**　修改 `agents/{rhino-modeler,grasshopper-builder,rhino-inspector}.md`、`skills/parametric-modeling/SKILL.md`、`README.md`。

- [ ] 在可复用技能中写清“列实例 → 按用户任务选实例 → 按需启动 → 回读文档身份 → 把目标传给建模或核验角色”。名称相同或无法区分时询问目标。用任务中的文档名定位，角色接手后携带 `rhino_target` 作为工具参数。
- [ ] Rhino 角色用固定目标完成几何操作，GH 角色使用同一 Rhino 身份及经回读的定义身份，核验角色只使用清单、状态和原有只读工具。建模结束保留用户的监听，停止及自检按明确任务意图处理。
- [ ] 在 README 记录设置、智能体及 Rhino 命令行操作，包含 `odstart` 和 `_-odstart _Port=24201 _Enter`。校对五项命令、工具名称、端口规则和版本加载提示，与注册目录一致。
- [ ] 在连接器目录运行 `uv run --frozen --extra test python -B -m pytest -q tests/connector/test_installed_guidance.py tests/connector/test_mcp_census.py`。从发行清单核对技能、角色及其工具声明能进入同一市场包。

## 任务 5　构建签名发行并完成市场回装

- [x] 完成根仓库、Rhino 原生和连接器三套源码验证。全量根测试、最终版复跑范围以及连接器跳过条件见下方执行记录。
- [x] 以实际市场状态决定新根版本、插件发行序列和市场序列。同步包版本对应的 Connector、Yak 和合同摘要输入。在插件仓库根执行 `python -B scripts/build_artifact.py plugins/rhino --generate-release-input --release-sequence <插件序列>`，再以相同插件序列和 `--output <仓库外的新目录>` 构建。校对根 manifest、包内容和候选摘要。
- [x] 按插件仓库 `docs/releasing.md` 完成签名发行。以审核过的源码 commit 建立候选 draft，沿用 `sign-draft`。以实际前一份市场快照摘要和归档摘要执行 `sign-market-update`，只选择 Rhino，并保留其他包的原签名绑定。现有发布者批准指向具体候选。正式发布后匿名下载并验签，原子更新生成的 Rhino 视图、市场发现索引、正式市场及 Agent 市场快照。
- [x] 在实际 OpenDesign Desktop 从正式市场安装或更新到候选对应的新正式发行。记录发行版本、归档摘要、已安装包版本和 Rhino 已加载 Bridge 版本。Rhino 若尚未加载匹配的版本，按提示重启后再做验收。通过实际工具清单和 UI 回读确认新版本生效。
- [x] **手动路径。** 两个 Rhino 实例 A、B 从“已加载新版，未监听”开始。在设置选 A 启动指定端口，通过原生命令和 MCP 回读实际状态与版本。分别使用 Rhino 命令行、插件设置及正式安装的 MCP Connector 验证五项操作。重复的「工具与审批」已从设置中消失，「连接器」仍提供工具开关和审批。
- [x] **智能体路径。** 让 B 恢复为未监听。给 OpenDesign 只发自然语言“在打开的测试模型 B 里创建一个 100 mm 木方并检查尺寸”。从真实工具活动核对发现、选实例、启动、文档回读、创建和尺寸复验。读回 A 的对象清单，证明没有本次新增对象。记录实际模型和调用回执。
- [x] **共存和隔离。** 同一个 Rhino 加载两家的原生插件，以 `mcpstart` 和 `odstart` 各启动自己的端口。占用端口的请求返回 `portInUse`。A、B 同时监听时交错验证 Rhino 与 GH 目标。退出实例的旧身份、错误文档、切换前的 GH 定义均被拒，木方仅出现在 B。
- [x] **验收结论。** 手动路径和智能体路径均使用正式市场 Rhino `0.1.38` 并通过实机验收。市场版本、摘要、工具结果及独立回读见下方记录。临时模型和测试辅助文件已清理，验收对话保留在 OpenDesign。

## Spec 覆盖

| Spec 要求 | Plan 对应任务 |
| --- | --- |
| 启动时保持停止、端口生命周期、原生命令、自检和标题 | 任务 1、5 |
| 同一套操作、设置去重、工具权限和只使用新版 | 任务 1–3、5 |
| 多实例和文档绑定、GH 定义及角色交接 | 任务 3–5 |
| 正式市场发行、安装与两条实机路径 | 任务 5 |

## 正式市场执行记录

- Rhino `0.1.38` 的源码提交为 `24743f9`，市场提交为 `48a07c5`。插件发行序列为 `37`，市场序列为 `30`。正式 ZIP 为 `38,413,204` 字节，匿名下载用时 `23.7` 秒，SHA-256 为 `ee1c2f2a833d84e8c7e5389728448365f20b87066baa779d889c5ffe3415610c`。生产信任规则、发行签名和归档内容已核验。实际 OpenDesign 从正式市场安装完成，两台冷启动的测试 Rhino 均加载 `0.1.38`，状态为 `stopped`，端口为空。[正式发行](https://github.com/XIAOYUGAN666/opendesign-plugins/releases/tag/plugin-rhino-v0.1.38)
- 插件仓库全量根测试在 `0.1.37` 阶段通过 120 项，`0.1.38` 的打包身份和发布签名相关根测试复跑通过 17 项。`0.1.38` 的 Rhino 原生测试通过 141 项，连接器通过 479 项，22 项需要显式 SDK、原生装载或专用进程的测试按原配置跳过。两次市场回装分别确认并修复了自检撤销记录冲突和 Windows 状态文件替换竞态，最终包的 3,126 次状态读取没有误报已加载实例缺失。

| 现场 | `0.1.38` 实测结果 |
| --- | --- |
| OpenDesign 插件设置 | A 可用指定端口 `24201` 启动，B 请求同端口被拒后仍未监听。五项原生命令均有现场结果，自检 39/39 通过。设置内没有重复的审批区。 |
| Rhino 命令行 | 查询和停止设置指定的 `24201`，再由系统分配 `51141`。版本回读为 `0.1.38`，默认 `odtest` 为 39/39 通过。 |
| MCP 管理 | 清单、查询状态、版本、自检、启停均调用已从市场安装的 Connector。自检 39/39 通过。请求第三方占用的 `1999` 得到 `portInUse`，B 保持自己的 `49251`。 |
| 共存与路由 | 同一 Rhino 的第三方桥接监听 `1999`，OpenDesign 桥接同时监听 `51141`，窗口标题只展示第三方标记。分别回读两个 Rhino 文档和它们各自的 Grasshopper 定义。退出实例的旧身份、错误 Rhino 文档身份及切换前的 GH 身份均被拒绝。 |
| OpenDesign GPT-6.1 Terra | 网络恢复后，在新对话只提交同一句自然语言指令。工具活动确认先发现两个未监听的实例，再为 B 自动启动桥接并回读文档，随后创建木方并调用 `analyze_objects`。Desktop 显示用时 1 分 54 秒，最终答复报告 X、Y、Z 三边均为 100 mm。另用已安装的 Connector 独立回读，A 有 0 个对象，B 有 1 个有效封闭实体，三边均为 100 mm。 |

2026-12-02 复验前曾捕获模型响应流断开 `responses_stream_disconnected`。用户恢复网络后，同一市场版本复验通过。验收对话 ID 为 `bea12d79-30b5-4022-a35a-0a556de288f4`，最终运行 `01a2372b-5249-7781-b909-9fded5396ae1` 由 Agent Server 记录为成功，独立回读的 B 对象 ID 为 `cb9f8701-bf57-4a57-9e47-9d83d5008df6`。
