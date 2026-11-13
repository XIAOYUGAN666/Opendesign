# 复刻 Codex 的本地插件运行系统

状态为 Spec 评审中。用户已确认以 Codex 本地插件运行机制为优先参考，完整设计仍在讨论。源码参照为 `openai/codex@e58bf8f5233b51e7cd1679d947e3028c1ed91b06`。

本 Spec 是这次开发阶段重构的目标基线。历史 Spec、旧实现和旧测试只用来定位退役范围或识别可复用界面。实施按本 Spec 建立一套包格式、运行时、状态和 API，直接删除旧插件宿主及其调用方、合同生成和专用测试接线。旧插件数据无需迁移，无并行运行或兼容入口。

## 目标与边界

市场发现、版本缓存、启用配置、Skills 加载、MCP 启动与发现参考 Codex 的本地插件机制。Agent Server 内的插件子系统负责管理与运行，插件页面通过普通管理接口发起安装和本机设置。

首版以 OpenDesign 官方插件市场为唯一来源。市场分发签名的标准 portable 包，可提供 Skills、本地 stdio MCP、远程 HTTPS MCP，或组合这些能力。Agent Server 在本机验证并安装包。纯远程 MCP 包安装清单和配置等包文件，服务端程序在远端运行。

**插件包是软件适配和配置流程的交付单位。** 用户在现有插件页面安装、设置和发起授权。主程序提供通用的安装、配置展示、安全输入、凭据管理和 MCP 接入接口。插件的依赖准备、软件探测、原生组件和连接方式由各自的包负责。官方市场新增插件或更新某款软件的适配时，同一个主程序构建即可安装和使用。

首版 MCP 注册和 Skill 加载都以已安装的官方市场包为依据。用户通过插件目录安装包，通过技能目录管理市场提供的技能。独立添加 MCP Server（手填 URL、启动命令或参数）、上传本机技能、从本机目录发现独立技能和添加其他市场均不在首版范围。远程 MCP 支持公开 HTTPS 和标准 MCP OAuth，API Key 和混合认证作为远程 MCP 传输认证留待后续版本评审。Codex 云目录、Apps、npm/Git 直装、旧清单、hooks 和项目配置自动启用在本版范围之外。

## Codex 实际怎么用、源码怎么跑

**用户的操作：**打开插件目录（CLI 中用 `/plugins`），从市场选择插件并安装，按需完成软件或服务配置，再在新对话中使用。关闭插件只改启用状态，插件仍在本机；卸载是另一个动作。开发者把 Skills 和 MCP Server 声明放入同一个包，再由市场索引发现该包。参考 [OpenAI 安装与使用说明](https://developers.openai.com/learn/developers-codex-plugin)及[插件打包与本地市场](https://developers.openai.com/plugins/build/plugins)。

| 阶段 | Codex 源码与行为 | OpenDesign 的对应行为 |
| --- | --- | --- |
| 发现 | 市场索引描述可安装项；包以 `name@marketplace` 标识。 | 沿用市场索引与包身份。目录显示可安装、已安装和启用三类事实，详情列出当前官方市场授权安装的版本。打开加号菜单读现有列表，不触发市场刷新。 |
| 安装、更新、卸载 | [PluginStore](https://github.com/openai/codex/blob/e58bf8f5233b51e7cd1679d947e3028c1ed91b06/codex-rs/core-plugins/src/store.rs#L304-L340) 把来源文件复制到 `plugins/cache/<marketplace>/<plugin>/<version>/`。[安装流程](https://github.com/openai/codex/blob/e58bf8f5233b51e7cd1679d947e3028c1ed91b06/codex-rs/core-plugins/src/manager.rs#L2471-L2482) 提交制品后写入 `enabled = true`。[当前安装解析](https://github.com/openai/codex/blob/e58bf8f5233b51e7cd1679d947e3028c1ed91b06/codex-rs/core-plugins/src/store.rs#L150-L170) 选择本机版本。 | Agent Server 先提交已校验的包文件，再独立保存首次启用偏好。有本机设置入口的包在同一次安装操作中自动运行设置脚本。首次启用保存失败时只重试保存偏好。自动运行本机设置是 OpenDesign 的安装流程。 |
| 插件开关 | 用户偏好写入 `config.toml` 的 `plugins."<name>@<marketplace>".enabled`。[普通配置处理](https://github.com/openai/codex/blob/e58bf8f5233b51e7cd1679d947e3028c1ed91b06/codex-rs/app-server/src/request_processors/config_processor.rs#L161-L193) 保存配置并使插件、技能缓存失效；[批量接口与普通写入的后处理](https://github.com/openai/codex/blob/e58bf8f5233b51e7cd1679d947e3028c1ed91b06/codex-rs/app-server/src/request_processors/config_processor.rs#L255-L316) 区分写入和重载。 | 只保存一个配置变更并使解析结果失效，回执表示保存成功且新 Run 已可读到新值。无安装校验、日志重放、全量目录发布或 MCP 握手。 |
| Skill 开关 | [Skills 配置](https://github.com/openai/codex/blob/e58bf8f5233b51e7cd1679d947e3028c1ed91b06/codex-rs/config/src/skills_config.rs#L20-L29) 支持按路径或名称选择；[规则解析](https://github.com/openai/codex/blob/e58bf8f5233b51e7cd1679d947e3028c1ed91b06/codex-rs/config/src/skills_config.rs#L103-L134) 计算停用项。 | Agent Server 只写单个 Skill 的选择，以包标识和稳定相对路径区分，UI 以不透明 Skill ID 提交操作。同名技能各有自己的设置，技能行只展示图标、名称、适用的说明和操作。 |
| MCP Server 与工具 | Server 有独立的 `enabled`。工具可用性由 `enabled_tools` 与 `disabled_tools` 筛选。单项 `approval_mode` 覆盖 `default_tools_approval_mode`。[Server 策略加载](https://github.com/openai/codex/blob/e58bf8f5233b51e7cd1679d947e3028c1ed91b06/codex-rs/core-plugins/src/loader.rs#L1001-L1021) · [审批覆盖规则](https://github.com/openai/codex/blob/e58bf8f5233b51e7cd1679d947e3028c1ed91b06/codex-rs/core/src/mcp_tool_call.rs#L1428-L1443) | Server 和工具各有启停开关。可用工具默认继承所属 Server 的审批策略，并可单独覆盖。有效调用权限由 OpenDesign 执行门判定。 |
| 加载 | [Loader](https://github.com/openai/codex/blob/e58bf8f5233b51e7cd1679d947e3028c1ed91b06/codex-rs/core-plugins/src/loader.rs#L848-L1005) 解析配置和当前安装副本；禁用项在读取能力前返回。启用项读取 manifest、Skills 与 MCP 声明。[MCP 配置解析](https://github.com/openai/codex/blob/e58bf8f5233b51e7cd1679d947e3028c1ed91b06/codex-rs/core-plugins/src/loader.rs#L1564-L1720) 将声明转为通用 MCP 配置。 | 复刻同样的加载顺序。MCP Server 用标准 `initialize` / `tools/list` 自描述工具，Agent 不导入插件 Python/Rust 包，也不维护厂商工具 Schema。 |
| MCP 启动与调用 | Codex 在会话初始化时安装 MCP 运行时。配置写入与运行时刷新分开，待处理的刷新可在后台准备，也可在调用前应用。调用可等待指定 Server 启动。[会话初始化](https://github.com/openai/codex/blob/e58bf8f5233b51e7cd1679d947e3028c1ed91b06/codex-rs/core/src/session/session.rs#L2200-L2208) · [后台准备](https://github.com/openai/codex/blob/e58bf8f5233b51e7cd1679d947e3028c1ed91b06/codex-rs/core/src/session/mcp_prewarm.rs#L10-L19) · [MCP 会话运行时](https://github.com/openai/codex/blob/e58bf8f5233b51e7cd1679d947e3028c1ed91b06/codex-rs/core/src/session/mcp_runtime.rs#L50-L74) | 创建或恢复聊天时，Agent 为该 Thread 在后台准备启用的 MCP。开关保存后立即回执，受影响的已加载 Thread 另行刷新。普通聊天直接发出，发送含 `@插件` 的消息时等待该包已启用的 Server。启动失败或超时后用已就绪的能力继续。 |
| 审批重连与进程重启 | 同一个 App Server 进程可以重发仍在等待响应的审批。进程重启后的普通 `thread/resume` 从存储读取会话历史。原审批回调由旧进程持有。[重连测试](https://github.com/openai/codex/blob/e58bf8f5233b51e7cd1679d947e3028c1ed91b06/codex-rs/app-server/tests/suite/v2/thread_resume.rs#L6005-L6045) · [审批回调](https://github.com/openai/codex/blob/e58bf8f5233b51e7cd1679d947e3028c1ed91b06/codex-rs/app-server/src/outgoing_message.rs#L159-L167) · [历史恢复](https://github.com/openai/codex/blob/e58bf8f5233b51e7cd1679d947e3028c1ed91b06/codex-rs/app-server/src/request_processors/thread_processor.rs#L5000-L5038) | 同一 Agent 进程内可以继续原审批。Agent 进程重启后恢复会话历史，旧审批失效。 |

因此，**普通开关没有理由重读安装日志**。旧 OpenDesign 用安装日志兼作偏好存储，改一个布尔值也会读旧安装状态；新系统的安装记录与启用配置是两份数据。安装时检查包，启动时验证本次使用的可执行文件，切换时保存选择。三个动作有各自的触发条件。

### 用户点开关时，具体有什么变化

| 用户动作 | 下一次逻辑 Run | 本机安装 |
| --- | --- | --- |
| 在「连接器」关闭插件 | 排除该插件的 MCP 能力及随附 Skills。 | 保留已安装包，资源释放后可回收闲置 MCP 进程。 |
| 在「连接器」重新开启插件 | 可以加载该插件的 MCP 能力及仍启用的随附 Skills。 | 直接使用已装版本。 |
| 只在「Skills」关闭一项 Skill | 排除该 Skill。该插件的 MCP 能力和其他 Skills 按各自配置加载。 | 保留插件包和 Skill 文件。 |
| 卸载插件 | 删除本机安装缓存和用户插件配置。 | 在现有确认界面查看清理范围。确认后包清理本次安装独占的组件，Agent Server 清除该插件在本机的安装记录、制品缓存、配置、私有数据和凭据。 |

开关回执确认偏好已保存，后续 Run 准入使用该配置或其后提交的版本。MCP 会话的就绪和退出各有独立状态。此处的 Run 生效点是 OpenDesign 的约定，Codex 将普通配置写入与会话重载作为不同操作。

### Server、工具和审批策略

插件管理页和 Composer 连接器菜单提供插件开关。Skills 管理页和 Composer Skills 菜单提供单项 Skill 开关。插件详情按 MCP Server 列出 Server 的启停及默认工具审批策略，以及各工具的启停和审批策略。纯技能包和混合包中的 Skill 都属于其发行包，有效状态由包开关和该 Skill 的开关共同决定。工具的有效状态由插件、所属 Server 和工具的开关共同决定。

Codex 支持插件包声明 Server 和用户独立注册 Server 两条路径。OpenDesign 首版采用官方市场包的路径。每个 Server 的启动命令或连接地址由包声明，用户按 Server 保存启用和审批偏好，并按需授权。会话内的 MCP 状态和工具目录按 Server 查看。[Codex 随包 MCP 配置](https://learn.chatgpt.com/docs/extend/mcp#plugin-provided-mcp-servers) · [Codex Server 来源定义](https://github.com/openai/codex/blob/e58bf8f5233b51e7cd1679d947e3028c1ed91b06/codex-rs/codex-mcp/src/catalog.rs#L71-L95)

| 层级 | 启停效果 | 保存的审批配置 |
| --- | --- | --- |
| 插件 | 控制随附 Skills 和所有 MCP Server 是否参与加载。 | — |
| Skill | 控制单项说明是否提供给 Agent。 | — |
| MCP Server | 控制该 Server 的工具是否参与准入。同包的其他 Server 和 Skills 按各自配置加载。 | Server 的默认策略，未设置时为「自动」。 |
| 工具 | 控制单个工具是否可见、可调用。 | 默认「继承 Server」，也可设置覆盖策略。 |

上级停用只影响下级的有效状态，下级已保存的偏好继续保留。工具选择按插件标识、Server 名称和工具名称区分。同一个 Server 内如同时设置启用名单和禁用名单，先应用启用名单，再排除禁用项。修改 Server 的默认审批策略只改变继承它的工具。工具选择「继承 Server」时清除该工具的审批覆盖。[Codex 工具筛选规则](https://github.com/openai/codex/blob/e58bf8f5233b51e7cd1679d947e3028c1ed91b06/codex-rs/config/src/mcp_types.rs#L290-L297)

| 策略 | OpenDesign 的调用行为 |
| --- | --- |
| 自动 `auto` | 由通用执行策略按已核实的风险和授权上下文判定。 |
| 每次询问 `prompt` | 对每次允许发起的调用请求确认。 |
| 写入时询问 `writes` | 对写入或风险未知的调用请求确认。经核实为只读时可跳过这一层询问。 |
| 跳过工具询问 `approve` | 在上层执行策略允许时跳过工具配置这一层的询问。强制审批、授权范围及撤销规则仍适用。 |

审批策略按单项工具覆盖、所属 Server 默认、`auto` 的顺序取值。工具启停独立解析。配置保存走普通开关路径，新的 Run 在准入时采用有效配置。Codex 的 `auto` 和 `writes` 读取 MCP 工具注解，OpenDesign 按本 Spec 的工具风险规则验证只读分类，执行门继续判断本次调用所需的实际授权。[Codex 策略优先级](https://raw.githubusercontent.com/openai/codex/e58bf8f5233b51e7cd1679d947e3028c1ed91b06/codex-rs/codex-mcp/src/server.rs#:~:text=pub%20fn%20tool_approval_mode) · [Codex 缺省值](https://raw.githubusercontent.com/openai/codex/e58bf8f5233b51e7cd1679d947e3028c1ed91b06/codex-rs/config/src/mcp_types.rs#:~:text=pub%20enum%20AppToolApproval)

已准备的调用绑定工具目录快照。派发前若目录变化使该快照失效，拒绝派发旧调用，由后续调用基于当前目录重新准备。已保存的单项审批策略按同一插件、Server 和工具名称保留，Schema 或风险变化不清除策略。新调用使用当前发现的 Schema 和经核实的风险，按现有执行门重新判断，旧调用的审批不能替代新调用所需的授权。[Codex 当前工具解析](https://github.com/openai/codex/blob/e58bf8f5233b51e7cd1679d947e3028c1ed91b06/codex-rs/codex-mcp/src/connection_manager/tool_catalog.rs) · [Codex 派发前目录校验](https://raw.githubusercontent.com/openai/codex/e58bf8f5233b51e7cd1679d947e3028c1ed91b06/codex-rs/codex-mcp/src/client_tool_catalog.rs#:~:text=Reject%20stale%20calls%20before%20preparation)

Codex 支持在配置文件里按已知工具名写入启用或禁用名单和单项审批规则。加载器先把规则合入 Server 配置，运行时对发现的工具应用这些规则。本机 Codex Desktop `26.1106.6628.0` 的普通插件 MCP 行提供 Server 开关与 MCP 设置入口。公开插件详情合同只返回 Server 名称。对照这个边界，OpenDesign 首版在首次工具发现之前显示 Server 行、开关、默认审批和适用的授权入口。首次运行前可先保存「每次询问」作为 Server 默认审批。单项工具编辑从同一已安装版本首次成功发现后开放，发现只需 MCP 初始化和 `tools/list`，无须执行任何工具。详情读取 Agent 保存的发现结果，包含用户已停用的工具以便重新开启。市场静态工具预览不作为权限编辑清单。包更新后的工具身份和合同以新版发现为准，签名风险声明仍用于核实实际发现的工具。[Codex 随包 Server 配置](https://developers.openai.com/plugins/build/plugins#configure-installed-server-policy) · [Codex 配置合并](https://github.com/openai/codex/blob/e58bf8f5233b51e7cd1679d947e3028c1ed91b06/codex-rs/core-plugins/src/loader.rs#L1001-L1021) · [Codex 工具筛选](https://github.com/openai/codex/blob/e58bf8f5233b51e7cd1679d947e3028c1ed91b06/codex-rs/codex-mcp/src/connection_manager/tool_catalog.rs#L426-L456)

Agent 按插件安装实例、制品版本、Server 和授权上下文缓存详情使用的工具目录。收到对应会话的 `notifications/tools/list_changed`，或安装版本、影响发现的配置、授权发生变化时，使对应的发现结果失效。单纯修改启停或审批偏好只重新计算有效工具和策略，不重新发起发现。详情读取已有目录，Run 使用当前 Thread 的有效会话和工具目录，派发前仍按工具合同变化规则检查。[MCP 工具目录变更通知](https://modelcontextprotocol.io/specification/2025-11-25/server/tools#list-changed-notification)

## Agent Server 插件运行时与管理接口

Codex 的公开运行时负责市场、安装副本、配置、Skills 和 MCP。OpenDesign 的对应职责由 Agent Server 内的插件子系统承担。插件页面通过认证 HTTP 调用普通管理接口，安装和设置在该接口下执行。聊天路径按 Thread 加载已安装的能力和建立 MCP 会话。Business API 不参与插件管理或运行。

| 角色 | 权威状态与接口 |
| --- | --- |
| Desktop Frontend | 通过 Agent Server 的认证 HTTP 接口提交安装、选择、重试、普通配置、开关和远程授权等用户意图，呈现返回的安全状态。凭据输入走现有受限的 Tauri 命令。 |
| Agent Server 插件子系统 | 唯一拥有市场、版本缓存、当前安装、安装事务、管理状态、普通配置、启用和审批偏好、加载缓存、远程 OAuth 和每个 Thread 的 MCP 会话。安装服务验证制品并调用包内签名设置入口。运行时按有效配置加载 Skills、启动本地 stdio Server 或直连远程 HTTPS Server，并冻结 Run 准入范围。 |
| Tauri Core | 启动和回收 Agent Server，提供原生安全输入及 Windows Credential Manager 写入。Agent Server 校验签名槽位，包按授权绑定取用。 |
| 插件包 | 签名脚本或程序负责软件检测、版本匹配、依赖、原生组件和连接诊断，向安装与设置服务返回结果。包另行声明聊天运行所需的标准 MCP Server 和 Skills。 |

普通管理接口与聊天运行时读取同一份已提交的安装和偏好记录。开关只保存对应偏好并提交新版本，下一次 Run 准入可读到回执对应的版本或其后提交的版本。设置步骤、候选项、进度和诊断用于插件管理界面。设置操作无需创建 Thread、调用模型、运行 Skill 或建立 MCP 工具会话。

当前实现由旧 Tauri Host 使用厂商分支和 Host 快照管理连接器。目标设计由 Agent Server 管理安装和设置，按已验证的包声明使用标准 MCP。设计评审通过后，以 ADR 更新当前运行时边界。[ADR 0013](../../architecture/adr/0013-use-tauri-hosted-plugin-runtime.md) · [Agent 作用域约定](../../../apps/backend/agent-server/AGENTS.md)

### MCP 会话隔离

安装版本、静态包元数据与用户启用偏好属于全局插件子系统。**会话（Thread）是 MCP 客户端会话和可变连接状态的隔离边界。** 同一 Thread 内，只有插件安装实例、制品版本、MCP Server 和授权上下文一致时才复用 MCP 会话。不同 Thread 分别建立各自的 MCP 会话，独立维护连接状态和可用工具。可共享的是安装副本和静态包元数据。

执行上下文由通用的授权和连接绑定描述，具体含义由插件解释。若同一 Thread 的有效授权或连接绑定发生变化，后续 Run 建立对应的新 MCP 会话。对于远程 MCP，各 Thread 独立初始化并维护协议会话状态。多个 Thread 仍可访问经授权的同一个外部资源，外部资源的访问和写入继续由权限和执行门约束。[Codex MCP 会话运行时](https://github.com/openai/codex/blob/e58bf8f5233b51e7cd1679d947e3028c1ed91b06/codex-rs/core/src/session/mcp_runtime.rs) · [MCP 会话管理](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports#session-management)

切换聊天后，最后一个订阅离开且 Thread 无活跃 Run 或待审批调用时，开始空闲宽限期。宽限期内返回可复用该 Thread 的有效连接。活跃 Run 或待审批调用继续持有所需资源，释放后才进入空闲回收。到期后卸载 Thread 的运行资源并关闭 MCP 会话，再打开聊天时按既有流程后台准备。应用退出时按现有执行结算规则释放会话与本地受管进程，远程会话按 MCP 传输关闭。宽限期数值由实施计划结合真实 Tauri 连接耗时确定。[Codex Thread 生命周期](https://learn.chatgpt.com/docs/app-server#threads) · [MCP 会话管理](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports#session-management)

## 安装到使用的完整行为

1. **发现。** 读正式市场索引和内存中的当前安装视图，按 `name@marketplace` 合并。市场刷新是显式动作。目录读取使用已有状态。
2. **安装。** Agent Server 根据官方市场的发行条目下载 portable 包，在私有暂存区核对发行签名、归档摘要、路径及 Schema，拒绝路径逃逸、重解析点和未签名的运行资产。包文件提交后，服务保存首次启用偏好，并在同一次安装操作中自动运行声明的本机设置入口。保存启用偏好无需等待组件准备，设置入口在首次启用保存失败时仍可运行。两项结果独立记录，各自从失败阶段重试。纯技能或纯远程包直接完成文件安装及启用。手动更新和选装其他版本使用下述版本替换流程。卸载完成后的重装从新安装开始，重新检测并准备组件，按需重新配置、输入 API Key 或进行 OAuth 授权。
3. **启停与审批配置。** 插件、Skill、Server 和工具分别保存偏好。Server 默认策略及工具审批覆盖与启停字段分开保存。比较已观察的配置版本，用一次原子保存更新内存版本，失效相关缓存后返回小回执。失败保留原值。超时按身份读回，旧响应不能覆盖新选择。已安装列表和技能目录来自已加载的视图。
4. **会话加载。** Agent 从自身安装记录和配置读取当前版本，解析有效启用包的 `plugin.json`、可选 `mcp.json` 和 Skills 元数据，缓存以版本和文件身份为键。创建或恢复聊天时，Agent 为该 Thread 后台准备有效启用的 MCP Server，按声明启动本地 Server 或连接远程端点。开关保存后立即回执，受影响的已加载 Thread 在回执之外应用刷新。同一 Thread 在满足隔离条件时复用已有会话和有效的工具发现结果，进行中的初始化由并发请求共用。关闭后迟到的初始化结果仍须检查当前有效配置和会话归属。MCP 初始化失败时，会话保留该 Server 的安全原因供 `/mcp` 查看。
5. **运行。** 普通聊天直接发送，Run 准入使用当时已就绪且有效启用的 MCP 工具。发送含 `@插件` 的消息时，Agent 并发等待所引用包内有效启用的 Server，复用当前 Thread 已有的连接和准备任务。各 Server 到达就绪、失败或启动超时后，本轮使用已就绪的能力继续。即使全部不可用，本轮仍可继续普通对话，由 Agent 在回复中说明哪些 Server 不可用。准入冻结配置版本、包版本、Skills 和可用 MCP 会话。普通停用后释放闲置连接。工具派发前检查当前插件版本、工具合同与资源信任，绑定失效时返回普通工具失败结果，由 Agent 决定后续动作。插件管理操作独立执行，审批恢复遵循下列进程边界。

技能只需在安装变更、配置失效后的重新解析或首次请求时读取相关文件。普通打开菜单读取现有目录。参考 [Codex 的 `skills/config/write`](https://learn.chatgpt.com/docs/app-server#skills)，Agent Server 用 `[[skills.config]]` 按包和稳定相对路径保存停用规则，在加载时应用对应版本的规则。随包更新时保留同一相对技能路径的规则。正文由 Agent 从已验证的 `SKILL.md` 资源读取，以只读方式交给现有加载边界。纯技能包与包含 Skills 的其他包共用管理和加载流程。

### 首次安装、准备、连接与恢复

| 状态 | 含义 |
| --- | --- |
| 包文件已安装 | 安装服务已校验签名并提交本机版本。 |
| 启用偏好已保存 | 安装服务已独立提交首次启用配置，后续 Run 读取该配置或更新的版本。准备失败、缺少凭据或连接失败仍分别报告。 |
| 本机组件已准备 | 包已确认目标实例，完成该实例所需的依赖、组件和本机绑定配置。此时可以仍缺少凭据，或等待软件启动及原生组件加载。 |
| 已连接 | 包实际确认指定本机软件实例已响应，并把结果返回安装与设置服务。详情展示包报告的状态和原因，旧实例或旧配置的结果失效。 |
| 当前 MCP 会话可用 | Agent 已在当前 Thread 完成对应 Server 的 MCP 初始化及工具发现，当前会话可以按有效偏好和审批规则使用该能力。用户通过 `/mcp` 查看。 |

| 中断或失败位置 | 已提交状态与后续操作 |
| --- | --- |
| 插件文件提交前 | 保留已有安装记录。重试从下载或校验未完成处继续，复用仍通过校验的制品。 |
| 文件已提交，等待用户选择 | 设置子进程返回候选项后退出。Agent Server 保存当前步骤和候选项，安装显示「请选择本机安装」。用户提交选择后，服务启动新进程继续同一次安装，由包重新核对实例。 |
| 文件已提交，需要管理员权限 | 安装流程为包声明的步骤自动发起 Windows UAC。用户同意或输入管理员凭据后继续同一次操作。若拒绝、取消或系统阻止提权，保留制品和已完成步骤，在插件详情显示原因和「继续」或「重试」。 |
| 文件已提交，组件准备失败、暂停或中断 | 显示「包文件已安装」和包提供的原因、适用操作。保留已提交制品。中断后，由包先核对受影响步骤已执行的操作和实际状态，确认可继续的步骤后再恢复或重试。 |
| 文件已提交，首次启用偏好保存失败或尚未完成 | 显示「已安装，启用未完成」，同时保留本机准备的当前状态。重试只保存启用偏好。首次安装实例尚无有效启用记录时，新 Run 不加载该插件。 |
| 组件已准备，缺凭据、软件未启动或连接失败 | 保留文件、已准备组件和已保存的启用偏好。用户按提示补齐设置或重试连接，从对应阶段继续。RFEM 可以显示「依赖已准备，待填写 API Key」。 |
| 已提交结果，界面未收到回执 | 以安装服务保存的操作和版本为准。重新打开详情恢复进度、选择或最终结果。 |
| 用户主动取消 | 停止当前安装执行和后续步骤。文件已提交时保留安装记录，在详情显示「已取消，可继续设置」。继续前由包核对中断步骤的实际结果。 |

重启后用已提交的安装记录、已保存配置和未完成的安装事务恢复显示。用户之后保存的启停选择优先于未完成的首次启用。普通开关和重试启用均走配置写入路径。Agent 按既有会话规则准备有效启用的 MCP。缺少准备、配置或连接时，由对应 Server 报告不可用及原因。

关闭详情或设置弹窗只离开界面，重新打开时读取已有进度。主动取消保留已经完成的步骤，已完成变更的移除走卸载流程。

### 手动更新、版本替换与失败恢复

1. **从详情选版本。** 首次安装默认选择官方市场的推荐版本。已安装时，现有「更新」入口安装推荐的新版本，详情「… → 版本」可查看并选择官方市场当前授权安装的任一发行版本，包括较早版本。界面标明本机安装版本和正在处理的目标版本。市场在同一插件身份下列出带签名和制品摘要的可安装版本。选择较早版本仍以当前可信市场快照为准，并执行与更新相同的下载、签名、摘要和兼容性校验。市场快照的序号和撤销规则继续生效。
2. **替换本机版本。** Agent Server 先验证目标制品，再执行替换。每个插件只有一个可供新 Run 加载的版本。包按自身规则清理和替换前一版本的专用组件，保留其他安装共用或归属不明的组件。目标包文件和该版本需要的组件准备完成后，将目标版本作为当前版本，清理被替换版本的内容并刷新受影响的插件能力。切换版本保留已有启用和审批偏好，普通配置和凭据按目标包声明及既有槽位绑定规则使用。
3. **更新失败继续当前操作。** 详情现有进度区域显示失败阶段、包返回的原因和适用操作。用户可点「继续更新」，由包先核对实际状态，再从失败阶段继续同一个目标版本。打开详情或重启应用时恢复该进度。更新失败后不自动回退到旧版本，即使旧包文件仍在，后续 Run 也不加载这个插件，普通聊天和其他插件继续可用。失败提示留在插件详情，聊天沿用既有的不可用能力处理。
4. **用户主动选装旧版本。** 更新未完成时，用户也可从「版本」选择仍由市场授权的较早版本。服务先结束原更新操作，由包核对已经改动的组件，然后以用户选定的版本发起一次新的替换。已失败版本的包文件及其可确认独占的组件由替换流程清理，所选版本完成准备后恢复供后续 Run 使用。

### 卸载与本机组件清理

1. **确认范围。** 用户在插件详情点击「卸载」，Agent Server 调用包内签名入口查询组件清单。现有卸载确认界面说明将删除该插件的安装文件、配置、数据和凭据，并列出拟移除的本机组件、需保留的组件及原因。查询阶段只读取安装记录和本机状态。
2. **确认后清理。** 包内签名入口重新核对组件归属和使用情况，只移除确认界面列出、可证明由本次安装安装且没有其他安装共用的组件。归属不明、已被替换或仍在共用的组件予以保留，包返回具体原因。
3. **清除插件数据。** Agent Server 清除该插件的安装记录、各版本制品缓存与暂存文件、普通配置、插件及下级启停和审批偏好、插件私有数据、工具发现缓存、本机 API Key、OAuth 令牌和本地动态注册记录。待处理的设置结果和 OAuth 回调随该安装失效。受影响的插件能力刷新。卸载完成后清除操作的恢复记录。重新安装创建新的安装记录，重新检测和准备本机组件，所需配置和授权重新填写或获取。
4. **提交结果。** 组件和插件数据清理完成后才显示卸载成功。清理异常或结果未知时，详情显示失败原因并提供继续或重试，只暂存完成清理所需的恢复记录和签名入口。本机组件的结果由包核对。现有界面展示实际移除项及按归属规则保留的本机组件。

### 插件变更与工具调用

更新、卸载和选装其他版本由插件页直接执行。聊天运行、待审批和工具调用均不阻塞这些操作。插件页只展示插件操作的进度、结果及失败原因。

原聊天照常运行。Agent 在派发前核对原调用绑定的插件版本和工具合同，包括从原审批恢复的调用。插件已卸载、版本或合同已变化而使绑定失效时，本次调用按现有工具结果返回不可用原因，由 Agent 决定后续动作。已经派发的调用按现有工具结果处理，外部操作结果未知时沿用原执行规则。插件操作无需等待该结果。若包文件或组件操作本身失败，在插件详情显示原因及适用的继续或重试入口。[Codex 插件变更与 MCP 刷新](https://github.com/openai/codex/blob/e58bf8f5233b51e7cd1679d947e3028c1ed91b06/codex-rs/app-server/src/request_processors/plugins.rs) · [Codex 派发前目录检查](https://github.com/openai/codex/blob/e58bf8f5233b51e7cd1679d947e3028c1ed91b06/codex-rs/codex-mcp/src/client_tool_catalog.rs)

### 审批的进程边界

- **客户端重连。** 同一 Agent 进程仍持有活跃 Run 和待审批请求时，经授权的客户端可以重新接收并继续处理原请求。请求保持原审批身份与调用内容。
- **Agent 进程重启。** 恢复已持久化的会话历史，旧进程的审批请求失效。继续执行需发起新的工具调用，由当前授权策略重新判断是否需要审批。
- **已派发的调用。** 若派发已经发生，执行结果按现有执行门和 journal 判定。结果未知时进入核对流程，禁止自动重放。这是 OpenDesign 的执行保障。

### 开关回执与连接器就绪

| 场景 | 预期结果 |
| --- | --- |
| 创建或恢复聊天 | Agent 后台准备该 Thread 已启用的 MCP。已有会话和有效工具目录按隔离规则复用。 |
| 开关保存成功 | 立即返回保存回执，UI 显示已保存的布尔值。受影响的已加载 Thread 另行刷新。Agent 的下一次 Run 准入使用回执对应的配置版本，或使用其后已提交的新版本。 |
| MCP 正在准备时发送普通消息 | 立即接受普通对话，使用当时已就绪且有效启用的工具。之后的 Run 可以使用新就绪的工具。 |
| 发送含 `@插件` 的消息 | Agent 从引用包收集有效启用的 Server 并并发等待，范围限于引用包。失败或超时的 Server 不进入本轮工具集。Agent 使用已就绪的能力继续，在普通回复中说明哪些 Server 不可用。这条路径无需专用状态卡片、横幅或错误页。[Codex 引用解析](https://github.com/openai/codex/blob/e58bf8f5233b51e7cd1679d947e3028c1ed91b06/codex-rs/core/src/session/turn.rs#L1156-L1180) · [Codex 等待逻辑](https://github.com/openai/codex/blob/e58bf8f5233b51e7cd1679d947e3028c1ed91b06/codex-rs/codex-mcp/src/connection_manager/tool_catalog.rs#L320-L385) |
| 快速开启、关闭、再开启 | 每次提交按配置版本排序。复用须符合 Thread 隔离规则，较早的就绪结果须重新核对当前安装身份、启用状态和 Thread。 |
| 只关闭一个 Skill | 下一次 Run 排除该 Skill。对应插件的 MCP 连接和工具发现结果可继续使用。 |
| 开着菜单时连接失败 | 开关保留已保存的选择。用户主动打开 `/mcp` 时可查看已有的会话状态。加号菜单再次打开只读取已有偏好。 |

MCP 就绪属于具体会话。插件详情显示安装、启用、本机准备及包报告的软件连接，远程 OAuth 授权归对应的 Server。当前聊天的 MCP 运行状态由会话内入口按 Server 呈现。详情页加载、设置弹窗打开和加号菜单展开均读取已有状态。包根据当前原因提供适用的连接或恢复操作，在详情或设置弹窗执行。[Codex 插件详情合同](https://github.com/openai/codex/blob/e58bf8f5233b51e7cd1679d947e3028c1ed91b06/codex-rs/app-server-protocol/src/protocol/v2/plugin.rs#L763-L778) · [Codex 会话内 `/mcp`](https://learn.chatgpt.com/docs/developer-commands)

## 连接器包与运行合同

包内根目录包含 portable `plugin.json`，按需附带 `mcp.json`、`skills/<id>/SKILL.md` 和 `assets/`。`mcp.json` 通过 `mcpServers` 声明 Server，单个包可以包含不同传输的 Server。市场负责分发和信任授权，包内声明负责描述运行方式。[Agent Plugins MCP Schema](https://agent-plugins.org/schemas/1.0.0/mcp.schema.json) · [Codex MCP 打包文档](https://developers.openai.com/plugins/build/plugins#bundled-mcp-servers-and-lifecycle-hooks)

| 传输 | 声明与运行方式 |
| --- | --- |
| 本地 `stdio` | 例如 `{"type": "stdio", "command": "./bin/example-mcp.exe", "args": []}`。可执行文件随包交付。Agent 从已安装包内解析已签名的入口，直接以参数数组启动。工作目录限定在包内，入口解析不使用 shell 或 PATH 查找。 |
| 远程 `streamable-http` | 例如 `{"type": "streamable-http", "url": "https://example.com/mcp"}`。Agent 直接连接已安装包中声明并由官方发行授权的 HTTPS MCP 端点。纯远程包可只提供 `plugin.json` 和 `mcp.json` 及发行校验所需数据，按需附带图标、说明或 Skills。安装缓存保存这些包文件，远程 Server 的实现和依赖留在服务端，连接时无需启动本地 Server 进程。[Codex 远程 HTTP 包示例](https://developers.openai.com/plugins/build/plugins#bundled-mcp-servers-and-lifecycle-hooks) |

远程 Server 采用同一套插件、Server 和工具开关、审批规则与 Thread 隔离。启用只保存配置，连接和工具发现遵循已确认的 Thread 后台准备规则。用户能够看到该 Server 的远程服务名称及授权状态。授权或网络失败只影响对应 Server，已保存的启用状态按原配置展示。

### 远程 MCP 的包声明与授权

首版采用 Codex 本地客户端的直连方式。官方市场签名并分发插件包，本机 Agent 直接连接远程 Server，使用 MCP 授权服务器发现和浏览器 OAuth。Codex 官方发布门户另有托管集成的声明入口。Agent Plugins v1 的 `mcp.json` HTTP 条目只允许 `type`、`url` 和可选 `headers`。OpenDesign 把自己的授权声明放在根 `plugin.json` 的客户端扩展中，保留原样校验的 portable `mcp.json`。[Codex 本地 OAuth](https://learn.chatgpt.com/docs/extend/mcp#oauth-client-registration) · [Agent Plugins MCP Schema](https://agent-plugins.org/schemas/1.0.0/mcp.schema.json) · [Agent Plugins manifest 扩展槽](https://agent-plugins.org/schemas/1.0.0/plugin.schema.json)

| 声明位置 | 首版字段与含义 |
| --- | --- |
| `mcp.json` 的 `mcpServers[serverName]` | `type: "streamable-http"`、`url` 为绝对 HTTPS MCP 地址、可选 `headers` 为经发行审查的非认证头。 |
| `plugin.json` 的 `extensions["ai.opendesign.desktop"].remoteMcp[serverName]` | 每个远程 Server 对应一条。`type: "none"` 表示公开访问。`type: "oauth"` 表示标准 MCP OAuth。 |
| 同一 OAuth 条目 | 可选 `clientId`，已为 OpenDesign 桌面回调预注册的公共客户端 ID，令牌端点认证方法固定为 `none`。可选 `scopes`，服务商允许且发行审核通过的权限范围列表。未声明范围时优先采用 `WWW-Authenticate` 挑战提供的范围，其次使用保护资源元数据的 `scopes_supported`。两处均未提供则省略。 |

**发行和安装校验。** 市场发行与 Agent Server 安装都以同一版本的 Schema 校验 portable 文件和 OpenDesign 扩展，再交叉校验 Server 名称。每个远程 Server 必须恰好匹配一条声明，声明不得指向不存在的 Server 或本地 `stdio` Server。拒绝重复的 JSON 键、未知认证字段、空的 `clientId`、空或重复的权限范围、含内嵌凭据或片段的 URL，以及包控制的 `Authorization`、`Cookie` 等认证头。`type: "none"` 仅允许该字段。远程 API Key、混合认证、Client Secret、预置令牌、自定义授权端点或回调地址均不属于首版包合同。市场审核 HTTPS MCP 地址和服务商的 OAuth 发现、回调及公共客户端配置，包文件与扩展一起受发行签名和摘要保护。Agent Server 校验完整声明后提交安装版本，并以该版本的可信声明建立运行配置。

**交给本机 Agent。** Agent 从当前已验证安装记录读取并按名称合并两个文件，在插件运行时内部生成带插件身份、版本、Server 名称、传输地址和授权策略的配置。前端只获得安全的状态和展示字段。点 Server 行的「授权」或「重新授权」时，前端提交已安装包和 Server 的标识，由 Agent 查找当前配置，执行 MCP 保护资源与授权服务器元数据发现。Agent 核对资源、授权发行者、发现端点和 `S256` 支持，生成带 `state` 和 PKCE 的授权请求。回调时核对 `state`、回调归属及适用的 `iss`，在授权和令牌请求中都带上目标 `resource`。令牌仅保存在本机安全存储，按对应 Server、资源和授权账户使用。迟到回调须与发起时的当前有效 Server 配置匹配。授权状态在详情显示，Thread 的可用状态在 MCP 初始化与发现工具后更新。[MCP 授权规范](https://modelcontextprotocol.io/specification/2025-11-25/basic/authorization)

**首版注册顺序。** 有 `clientId` 时用预注册公共客户端。否则，授权服务器公布支持 CIMD、接受 `none` 且支持对应桌面回调时，使用 OpenDesign 自己发布的 HTTPS 客户端元数据文档。没有可用的 CIMD 时，若发现动态注册端点，则通过 DCR 注册公共客户端并复用注册结果。要求 Client Secret 的服务商显示原因。回调身份校验或令牌交换失败按授权失败处理。页面和开关读取均不触发授权或注册。无可用注册方式时，在对应 Server 行说明原因。[Codex 的注册优先级](https://learn.chatgpt.com/docs/extend/mcp#oauth-client-registration) · [MCP 客户端注册规范](https://modelcontextprotocol.io/specification/2025-11-25/basic/authorization#client-registration-approaches)

优先复用官方 portable JSON Schema、上游装载流程及边界测试、现用 MCP 客户端栈（FastMCP / LangChain MCPAdapter）、标准 TOML 解析和现有签名发行能力。移植本地所需逻辑，不导入 Codex 的会话、模型、RPC 或云服务代码。需要主程序为某软件添加分支才能配置、启动或发现工具，视为设计失败。

- **工具风险。** 工具名称和输入 Schema 由 MCP 发现。仅当已审查的签名发行策略明确列出包、server、工具和 Schema 指纹，且发现结果一致，才采用其中的只读分类。缺声明、版本不匹配或仅有 MCP 自报 `readOnlyHint` 的工具按 `unknown` 进入现有审批；任何工具均不能自行放宽写入权限。签名策略由发行管线生成，不在主程序加厂商表。
- **本机凭据。** 需要额外密钥的本地连接器在签名配置合同中声明凭据槽位。插件详情的配置面板按声明展示密码输入框。用户在前端输入或更换 API Key，输入值仅在当前表单和提交请求中临时存在。前端经受限的 Tauri 写入命令提交，Tauri 核对已安装插件和槽位后保存到 Windows Credential Manager。读取配置只返回是否已配置。留空保留已保存凭据，清除由单独的用户操作触发。保存或关闭后清空输入值。插件按官方插件身份和槽位使用凭据，制品变体和 SDK 更新沿用同一槽位。明文不进入 Agent HTTP、模型、日志、命令行或前端持久存储。
- **本地凭据交付。** 设置步骤需要 API Key 时，Agent Server 核对当前可信安装、签名入口、步骤和槽位绑定，从当前用户的 Windows Credential Manager 按需读取。通过与管理 JSONL 分离的一次性匿名管道交付，仅向本次目标子进程授予读取句柄，传完关闭。检测本机安装、列候选项和准备依赖无需读取 RFEM Key。管理消息只报告配置状态。设置脚本的密钥不进入 JSONL、命令行、环境变量、日志或安装事务。用于聊天的本地 stdio MCP Server 按原约定在专用启动环境中取用签名槽位的凭据，启动方核对可信安装和入口绑定，连接器读取后清除对应变量。普通启停、目录及菜单读取不取密钥值。变更或清除凭据后，后续连接使用新的授权上下文。[Codex stdio 配置](https://learn.chatgpt.com/docs/extend/mcp#stdio-servers)

本机设置和连接诊断结果由包直接返回 Agent Server 的安装与设置服务。插件详情经普通管理接口读取安装、配置和本机软件连接状态。聊天内的 MCP 就绪和工具错误来自当前 Thread 的初始化、工具发现与调用。远程账号授权、本机软件连接和会话工具可用分别使用各自的状态。

### 插件页面内的通用设置

**机制依据。** Codex 源码可核对制品提交、版本缓存和启用配置的顺序。MCP 规范定义 Server 会话初始化、工具发现和调用。以下包内设置入口、自动执行时机和管理数据属于 OpenDesign 的合同。[Codex 安装源码](https://github.com/openai/codex/blob/e58bf8f5233b51e7cd1679d947e3028c1ed91b06/codex-rs/core-plugins/src/store.rs#L304-L340) · [MCP 初始化](https://modelcontextprotocol.io/specification/2025-11-25/basic/lifecycle#initialization)

1. **开始安装。** 用户从官方市场进入插件详情并点击「安装」。插件页面调用 Agent Server 的普通安装接口，由安装服务下载、验证并提交签名制品，随后在同一次安装中自动调用包声明的签名脚本或程序。签名声明引用包内相对入口，安装服务以当前制品版本和签名文件清单验证入口及运行资产。普通安装接口无需创建 Thread、调用模型、加载 Skill 或建立 MCP 工具会话。
2. **准备与选择。** 包检测本机软件并判断兼容性。只有一个兼容实例时自动继续准备依赖或安装原生组件。多个兼容实例时，包返回候选项后退出，详情现有安装操作区展示选择和「继续」。安装服务保存当前步骤和候选项。用户选择后，服务启动同一签名入口的新进程，传入该次安装操作及选中的 ID，包复核后继续。包可安装的前置组件在同一次操作中自动准备，需要管理员权限的步骤按下述 Windows UAC 流程执行。其他前置条件无法满足时，现有安装操作区显示包给出的具体原因和下一步。
3. **设置与连接。** 用户从详情「… → 设置」进入现有 `plugin-configuration-panel.tsx`。签名配置声明提供字段 ID、类型、标签、说明、必填条件及可选静态选项或默认值。Agent Server 校验并保存普通配置，密码槽位沿用系统凭据库。包可在组件准备后继续尝试连接。后续连接失败时，详情或同一弹窗呈现包返回的原因、操作和重试。打开页面或弹窗读取已有状态。远程 MCP OAuth 仍从「管理权限」的 Server 行发起，浏览器授权结果回到该行。

| 数据方向 | 通用管理合同 | 前端位置 |
| --- | --- | --- |
| 安装与设置服务 → 包 | 协议版本、安装操作 ID、本次执行 ID、包版本和当前步骤。按需传入已校验的普通输入、待处理的选择请求及选项 ID，或该步骤允许的操作 ID。绑定适用的配置版本。 | 安装自动发起，后续由详情或设置弹窗提交选择、继续或重试。 |
| 包 → 安装与设置服务 | 当前步骤和进度。等待选择时返回选择请求 ID 和候选项，每项包含不透明 ID、可显示名称及必要的版本或说明。 | `plugin-operation-progress.tsx` 展示进度，复用现有控件展示候选项。 |
| 包 → 安装与设置服务 | 准备或连接结果、可安全展示的原因和说明、是否可恢复及允许的后续操作。操作使用不透明 ID 和可显示文案。 | 详情安装区或设置弹窗展示原因及相应按钮，分别呈现文件、组件与连接状态。 |

#### 设置脚本的写入位置与管理员权限

- **常规步骤。** Agent Server 以当前用户权限运行包内签名设置入口。已验证的制品目录对设置流程只读。依赖、普通配置和准备记录写到该插件的私有数据目录。需要在外部软件的用户级目录安装组件时，包声明目标位置和用途，随官方市场制品审核，由包负责安装、核对和清理。包声明用于发行审核，操作系统按进程权限判断文件访问。
- **需要管理员权限的步骤。** 包在签名声明中标明需要管理员权限的前置组件或原生组件操作、对应入口和用途。用户在插件页发起安装、设置、更新、选装版本或确认卸载后，Agent Server 在需要时自动为当前签名步骤请求 Windows 提权，由系统显示 UAC。系统授权后以管理员权限运行该步骤，完成后退出，后续常规步骤继续使用当前用户权限。管理员权限仅用于对应组件操作。Agent Server、桌面主程序及聊天 MCP Server 保持正常用户权限。安装服务继续持有同一个操作 ID。提权被拒绝、取消或受系统策略阻止时，在现有详情安装区或设置弹窗说明原因，保留已确认进度，由用户通过原操作的「继续」或「重试」再次发起。
- **机制依据。** Codex 提供安装目录与可写数据目录，随包本地 MCP 以普通子进程启动。包内设置、组件写入声明和按步骤请求提权属于 OpenDesign 的管理合同。Windows 原生 `runas` 提供系统授权提示。[Codex 插件路径解析](https://github.com/openai/codex/blob/e58bf8f5233b51e7cd1679d947e3028c1ed91b06/codex-rs/codex-mcp/src/agent_plugin_config.rs#L191-L233) · [Codex 本机 MCP 启动](https://github.com/openai/codex/blob/e58bf8f5233b51e7cd1679d947e3028c1ed91b06/codex-rs/rmcp-client/src/stdio_server_launcher.rs#L436-L478) · [Microsoft ShellExecute `runas`](https://learn.microsoft.com/en-us/windows/win32/api/shellapi/nf-shellapi-shellexecutea#parameters)

#### 设置脚本通信与恢复

- **启动与消息。** 安装与设置服务从当前已验证制品解析签名入口，以明确的可执行路径和参数启动短生命周期进程。常规步骤由服务通过 stdin 发送版本化 UTF-8 JSONL 请求，脚本通过 stdout 逐行返回结构化进度和最终结果。管理员步骤沿用同一消息和操作标识，跨提权传输由实施计划确定。每行有大小上限。stderr 供诊断，界面只接收经过校验的安全状态和原因。步骤完成须有有效的结构化结果及正常退出，缺少结果、异常退出或超时进入中断处理。Codex App Server 的独立命令执行和逐行 JSON 可作为启动和分帧的参考。设置消息及恢复规则由 OpenDesign 定义。[Codex 独立命令执行](https://learn.chatgpt.com/docs/app-server#standalone-command-execution)
- **等待与继续。** 安装操作 ID 跨步骤保持，每次启动分配新的执行 ID。脚本返回待选结果后退出，Agent Server 持久化当前步骤、选择请求、候选项及已确认结果。关闭界面或重启后从安装记录恢复显示。用户提交选择时，服务核对安装操作、当前选择请求、包版本和候选项归属，再启动新进程继续。包重新核对所选实例，过期选择或迟到结果不能推进当前步骤。同一安装实例按操作身份顺序处理，重复提交复用已受理的结果。
- **中断、取消与重试。** 脚本异常退出、超时、服务重启或用户主动取消时，服务回收本次执行拥有的子进程并保留已确认结果。恢复时先由包核对受影响步骤已执行的操作和实际状态，例如 Bridge 文件是否已经写入，再从可确认的阶段继续。结果仍无法确认时保留待核对状态。重试首次启用偏好只写配置。[Codex 独立命令执行](https://learn.chatgpt.com/docs/app-server#standalone-command-execution)

| 插件 | 包内交付并执行的流程 |
| --- | --- |
| Dlubal RFEM | 安装时由包检测本机安装和完整构建号，按随包发布的规则匹配并准备 `dlubal.api`。多个兼容实例由通用安装界面呈现候选项。缺少匹配依赖时，包返回检测到的构建号、原因和可用操作。依赖已准备但缺 Key 时，详情显示「依赖已准备，待填写 API Key」，用户在现有设置弹窗保存凭据，再继续对应的连接阶段。 |
| Rhino | 安装时由包检测适用的 Rhino 安装，按包内规则安装对应 Bridge 并保存配置。后续连接失败时，包根据实际情况返回「请启动 Rhino」「Bridge 尚未加载」或「当前 Rhino 版本不兼容」等原因和可执行的下一步。详情或设置弹窗复用通用操作控件。 |

Agent Server 拥有安装事务和对用户展示的管理状态，按签名声明路由操作。软件匹配表、组件安装、连接判断和诊断文案随包交付。主程序不按软件名称或插件 ID 分派专用逻辑，发布新的签名包即可接入一种新的本机软件。

```mermaid
flowchart LR
    UI["插件页面 / 加号菜单"] -->|普通管理 HTTP| Management["Agent Server 插件管理接口"]
    Market["正式市场与插件包"] -->|签名制品| Plugins["Agent Server 插件子系统"]
    Management --> Plugins
    Plugins -->|自动运行、选择、重试| Setup["包内签名设置入口"]
    Setup -->|进度、候选项、准备与连接结果| Plugins
    Setup --> Software["本机软件"]
    Plugins -->|读取同一安装和配置| Runtime["Agent Server 聊天运行时"]
    Runtime -->|按 Thread 建立标准 MCP 会话| Local["包内本地 Server"]
    Runtime -->|按 Thread 建立标准 MCP 会话| Remote["包声明的远程 Server"]
    Local --> Software
    Runtime -->|技能与发现的工具| Run["OpenDesign Run"]
```

## Desktop 前端复用

以当前 OpenDesign 插件页、技能页和聊天加号菜单为视觉与交互基线。保留已有设计 token、主题、布局密度、图标体系和通用控件。新运行时需要的状态和操作优先放进当前对应区域，例如在详情的工具面板按 MCP Server 分组，在组标题设置 Server 开关与默认审批，在工具行设置工具开关和审批覆盖。设置继续使用现有表单和弹窗呈现插件声明的配置。

| 现有位置（相对 `apps/desktop/src/`） | 保留或改写范围 |
| --- | --- |
| `components/app-sidebar.tsx`、`app/plugins/{layout.tsx,page.tsx,skills/page.tsx}`、`components/plugins/catalog-{header,card,skeleton}.tsx`、`components/plugins/plugins/{plugins-page,plugin-item}.tsx` | 侧栏「插件」进 `/plugins`。两页通过现有目录顶栏切换，技能入口为 `/plugins/skills`。保留搜索、刷新市场、安装筛选、分类、卡片和加载占位。目录条目、安装状态和操作由 Agent Server 的普通管理接口提供。 |
| `components/plugins/plugins/{plugin-detail,plugin-detail-page,plugin-icon,plugin-presentation,plugin-actions,plugin-operation-progress,overview-list}.tsx` | 保留面包屑和返回路径、详情头部、概览、能力标签、链接、安装操作区与进度呈现。进度组件显示安装服务返回的步骤与候选项，详情头部显示安装状态。 |
| `components/plugins/plugins/plugin-{configuration,skills,tools}-panel.tsx`、`components/plugins/skills/{skills-page,local-packages-page,skill-preview-dialog}.tsx` | 复用设置弹窗、字段样式、开关、列表、技能 Markdown 预览和状态反馈。技能页保留现有市场浏览、已安装筛选、安装与预览。将 `local-packages-page.tsx` 中的市场技能展示迁到同目录的 `skill-packages-page.tsx`，删除本机候选、信任确认与导入分支。共享 `catalog-header.tsx` 中「添加」的唯一动作是「上传技能」，两者及 `onUpload` 接线一并退役。设置弹窗呈现包声明的通用字段与凭据槽位，软件专用流程通过统一入口交给包。 |
| `components/plugins/composer-package-menus.tsx`、`components/assistant-ui/elements/thread.aui.tsx` | 保留主菜单三组顺序、整行高亮、由设计 token 控制的子菜单细缝、顶部管理入口与子菜单最大宽度。列表最多同时显示五项，其余可滚动。长标题渐隐并在悬停时滚动，技能沿用默认图标，连接器使用各自图标。技能、连接器与管理页共用 Agent Server 返回的目录和保存回执，打开菜单读取已有状态。 |
| `app/layout.tsx`、`components/plugins/plugins/plugin-runtime-provider.tsx`、`hooks/use-plugin-lifecycle.ts`、`lib/plugins/client.ts` 和旧 Host 合同 | 在根布局现有 provider 接入点使用 Agent Server 的普通管理接口，供目录、详情、技能和 Composer 共用。远程授权、工具发现和会话状态沿对应的 Agent 接口。图标和链接使用 Agent Server 返回的已校验包资产与展示元数据。旧生命周期 hook、Host IPC 客户端与 Host DTO 随旧合同退役。 |

现有展示组件优先原地复用，确需拆分时按职责放在当前功能目录，并在实施计划标出原文件、目标文件和用户可见变化。

### 详情与聊天的 MCP 前端位置

| 用户看到的位置 | 组件与交互 |
| --- | --- |
| **插件详情 → 标题与右侧操作区** | `plugin-detail-page.tsx` 沿用现有图标、标题、徽标和右侧操作槽。安装按钮调用 Agent Server 安装接口。`plugin-operation-progress.tsx` 在原安装区显示下载、校验、包内准备、等待选择、等待 Windows 授权、取消、继续或失败重试。安装后在现有详情区域分别显示安装版本、组件准备和本机连接状态。更新失败时在同一区域显示原因和「继续更新」。原「…」菜单保留设置、更新、卸载，增加「版本」入口。卸载沿用现有确认界面，说明将删除插件数据和凭据，并呈现拟移除的本机组件及保留原因。 |
| **插件详情 →「… → 设置」** | `plugin-detail.tsx` 保留现有菜单入口，`plugin-configuration-panel.tsx` 复用现有弹窗、表单及状态反馈。按签名声明显示普通字段和安全凭据槽位。有前置条件时，详情提供原因和进入同一弹窗的入口。安装后需要调整选择、补齐配置或恢复连接时，弹窗呈现包给出的操作。 |
| **插件详情 → 概览下方现有「管理权限」区域** | 在 `plugin-tools-panel.tsx` 的原位置只列出该包声明的 MCP Server。Server 行放名称、开关、默认审批及适用的授权状态。包内声明的 OAuth Server 在自己的行提供「授权」或「重新授权」，使用浏览器授权。工具行使用当前已安装版本已有的工具目录，呈现工具开关与审批覆盖。尚无工具目录时仍可配置 Server。 |
| **当前聊天 → 输入框 `/` 浮层 →「MCP」** | `thread.aui.tsx` 在主 Composer 复用 `composer-trigger-popover.aui.tsx`。顶部命令行显示「MCP」「显示 MCP 服务器状态」和右侧进入箭头，下方「技能」分组显示已启用的市场技能。选中「MCP」后，原浮层切到 `components/chat/thread-mcp-status.tsx` 的只读子列表，可原路返回。子列表按 Server 展示当前 Thread 的准备中、可用、需授权或失败状态，显示所属插件及可用工具。不可用项保留在同一列表，显示 Server 名称和 Agent 已知的简短原因，例如启动超时、缺少配置、需授权或连接失败。无当前 Thread 或无启用 Server 时显示对应空状态。 |
| **当前聊天 → 输入框 `@` 与 `+`** | `@` 沿用现有插件引用，在草稿中插入插件引用，发送后将插件作为本轮上下文。它没有安装、启停或登录的副作用。`+ → 连接器` 沿用现有 `composer-package-menus.tsx`，每一行是一个插件的全局开关，「管理连接器」进入 `/plugins`。`+ → Skills` 是单项技能开关，「管理 Skills」进入 `/plugins/skills`。加号首项「上传和添加文件」仍是聊天附件入口。 |

视觉以用户给出的 Codex 桌面截图为准。浮层和 Composer 同宽、边缘对齐，紧贴输入框上方并用现有间距 token 留缝。使用同一圆角表面和滚动区，列表高度随内容及可用空间收缩，长列表在内部滚动。每项一行，左侧为图标、名称及弱化说明，说明超长时单行截断。技能行省去来源列和来源徽标。技能目录、插件详情的技能区域及加号菜单中的技能行也省去重复的来源标注。键盘选中或悬停高亮覆盖整行。命令区只列 OpenDesign 已支持的命令，技能区只展示官方市场安装的技能。本机 Codex 的 MCP 子列表显示 Server 启用与认证状态。OpenDesign 在相同位置呈现此前已确定的 Thread 就绪状态与工具信息。

`/mcp` 是本地界面动作，进入子列表保留草稿与附件，返回恢复父列表，退出时仅清理命令输入。技能项沿用现有引用插入行为。当前 assistant-ui 版本按触发字符注册一个浮层，实施计划须验证同一个 `/` 浮层怎样按选项分派两种行为，覆盖 Lexical、键盘和中文输入法。`MyAssistant.tsx` 及 `hooks/use-package-skill-references.ts` 中的 `@` 插件候选和 `/` 技能候选使用 Agent Server 的市场安装视图与有效偏好，移除旧 Host 引用列表和技能发布同步依赖。MCP 子列表只读取当前 Thread 已有的状态与工具发现结果。切换聊天时关闭浮层，迟到响应按 Thread ID 丢弃。`@插件` 等待时沿用普通消息的发送反馈。Agent 可在聊天正文中说明影响本轮的不可用 Server。用户也可主动打开 `/mcp` 查看已有会话状态及原因。已发起的工具调用仍沿用现有 MCP 工具消息。聊天标题栏保持原布局。

参考 Codex 界面的「来自插件」来源。纯远程 MCP 包与其他包共用现有插件市场卡片和详情，用户安装后在同一详情的 Server 行完成所需授权。首版沿用现有插件与技能页面布局，独立 MCP 配置页、手动添加 Server 和添加市场入口不属于本次前端范围。

## 目标目录与文件

以下路径均相对于所属仓库根；本轮只写 Spec。文件名是实施约束，不能把以下职责移入新的跨 owner 总控文件。

```text
apps/backend/agent-server/
├── app/agent/plugin_runtime/
│   ├── service.py                    # 唯一组装入口；不实现事务或 MCP
│   ├── marketplace.py                # 市场读取、身份、版本目录和展示
│   ├── package/{manifest,trust}.py   # portable Schema、签名扩展、发行与制品校验
│   ├── store/{layout,installed}.py   # 缓存布局、当前版本记录
│   ├── install/{stage,commit,remove,recovery}.py
│   │                                 # 安装事务与恢复
│   ├── install/setup.py              # 签名设置入口、管理员步骤调度、操作及结果校验
│   ├── configuration/{model,store,service}.py
│   │                                 # TOML 偏好、普通配置、原子保存、配置版本
│   ├── loader.py                     # 配置 + 当前安装 → 有效能力；失效
│   ├── skills/{inventory,resolve}.py   # 已安装包内技能发现与规则解析
│   ├── mcp/{declaration,transport,credentials,oauth,session_pool,discovery}.py
│   │                                 # 声明校验、标准传输、凭据解析、OAuth、SDK 会话、工具发现
│   └── admission/run_scope.py        # Run 范围、派发校验与既有执行门接线
├── app/agent/params/                 # 只组装加载器产出的工具和技能
├── app/control_api/plugin_runtime/
│   ├── __init__.py                   # 路由汇总
│   ├── catalog.py                    # 市场、安装视图、引用候选与展示资源
│   ├── packages.py                   # 安装、选装版本、更新、卸载、进度与后续操作
│   ├── configuration.py              # 普通配置、启停及审批策略
│   ├── skills.py                     # 市场包内技能目录与预览
│   ├── mcp_status.py                 # 读取当前 Thread 已有的 MCP 状态与工具
│   ├── oauth.py                      # 按已安装包和 Server 发起浏览器授权、返回授权状态
│   └── credential_slots.py           # Tauri 校验签名槽位，只有配置状态
├── scripts/export_plugin_runtime_openapi.py
├── tests/agent/test_local_plugin_loader.py
├── tests/integration/test_local_plugin_runtime.py
└── tests/integration/test_local_plugin_mcp.py
```

沿用 `app/control_api/app.py` 与 `auth.py` 组装与认证。退役旧 `app/control_api/plugin_runtime.py`、`skill_runtime.py`、发布路由、原 `registry.py`、`connections.py` 和发布数据模型。普通管理路由委托同一个插件子系统保存状态。Skills 的只读资源由已验证的安装记录提供。执行门和持久记录仍由各自 owner 负责。

```text
apps/desktop/
├── src/app/layout.tsx                # 沿用现有 provider 接入点
├── src/app/plugins/{layout.tsx,page.tsx,skills/page.tsx}
├── src/components/app-sidebar.tsx    # 沿用现有 /plugins 导航
├── src/components/MyAssistant.tsx   # 现有引用候选接入点
├── src/components/plugins/
│   ├── catalog-{header,card,skeleton}.tsx
│   ├── plugins/                     # 保留目录与详情组件的现有位置
│   │   ├── {plugins-page,plugin-item,plugin-detail,plugin-detail-page}.tsx
│   │   ├── {plugin-icon,plugin-presentation,overview-list}.tsx
│   │   ├── {plugin-actions,plugin-operation-progress,plugin-runtime-provider}.tsx
│   │   └── plugin-{configuration,skills,tools}-panel.tsx
│   ├── skills/{skills-page,skill-packages-page,skill-preview-dialog}.tsx
│   └── composer-package-menus.tsx     # 消费同一目录与偏好；不读文件
├── src/hooks/{use-plugin-catalog,use-plugin-preferences,use-plugin-operations}.ts
├── src/hooks/use-package-skill-references.ts # 使用 Agent Server 的市场包技能候选
├── src/lib/plugins/{agent-client,catalog-model}.ts
├── src/lib/plugins/generated/        # 从 Agent 的 typed routes 生成
├── src/components/assistant-ui/elements/{thread.aui,composer-trigger-popover.aui}.tsx
│                                     # 现有 Composer 与 / 弹层接入点
├── src/components/chat/thread-mcp-status.tsx # / 菜单内的只读 MCP 状态子列表
├── scripts/generate-plugin-contracts.mjs
├── src-tauri/src/lib.rs              # 现有 Agent 生死和窄原生命令组装
├── src-tauri/src/plugins/credentials.rs # 原生安全输入、凭据写入与系统存储
└── tests/e2e/local-plugin-runtime.spec.ts
```

Tauri 的 `src/plugins/manager.rs`、`commands.rs`、`host/`、`dlubal_rfem/`、`rhino/`、`skill_preferences.rs` 及 `src/skills/package_publisher.rs` 随旧插件宿主退役。Tauri 的原生安全输入和凭据职责继续在现有作用域内实现。旧技能导入涉及 `src-tauri/src/plugins/local_skill_package.rs` 与 `src-tauri/src/lib.rs` 中注册的 `pick_local_package`、`preview_local_candidate`、`cancel_local_candidate`、`confirm_local_package`、`reconcile_local_confirmation`，这些入口随导入一起移除。市场技能安装与预览使用 Agent Server 的普通管理接口。旧 `src/lib/plugins/local-packages.ts`、`plugin-host-client` 别名及 Host DTO 生成分支退役。厂商逻辑在独立插件项目维护并随包发行。测试贴近各模块 owner，跨进程只在集成或原生测试里覆盖。

| 位置 | 内容 |
| --- | --- |
| 独立仓库 `D:/AI/opendesign-plugins/plugins/{dlubal-rfem,rhino,dlubal-rhino}/` | 每个包维护自己的 `plugin.json`、`mcp.json`、适用的 `skills/` 与 `assets/`。`connector/` 持有适配、MCP Server、独立锁与测试。RFEM 的构建检测与 API 选择归 `dlubal-rfem/connector/`。Rhino 的 Bridge 和安装组件归 `rhino/native/`，连接及设置流程归 `rhino/connector/`。 |
| 独立仓库 `D:/AI/opendesign-plugins/.agents/plugins/`、`published/`、`schemas/` | 正式市场、签名制品与由现有发布管线生成的合同。发行校验覆盖 portable Schema、签名扩展及 Server 交叉引用。单独评审和发行；不手改生成物。 |
| Agent Server 私有数据 `plugin-store/` | `cache/<marketplace>/<plugin>/<version>/` 存官方市场的不可变制品。`installed/` 保存当前安装记录，`transactions/` 保存未完成安装和恢复信息，`config.toml` 保存启用和审批配置，`data/<marketplace>/<plugin>/` 保存包自己的可写数据。普通配置归 Agent Server，密钥归系统凭据库。 |
| OpenDesign `docs/architecture/adr/`、各 owner 的架构与 AGENTS 文档 | 首先记录获批的运行时职责和 MCP 传输边界，然后按实际交付更新架构。现状和验收记录只写实际验证结果。 |

每个生产文件负责一项可独立测试的职责。新增或完全重写的手写文件以 **250–450 行**为目标，**600 行**触发评审，超过须在计划说明为何不能按职责拆分。禁止 `legacy/`、`compat/`、`v2/` 及同一大文件机械切片。实施计划须列出逐文件新增、改写、移动、删除和对应测试；未经评审不加新长期目录。

## 切换和验收

一次性替换旧插件系统。新运行时只从官方市场的新安装记录加载 MCP 和 Skills，现有插件按新合同重新发布并安装。旧安装日志、目录、Host/Skill 快照、旧启用配置、旧插件审批、旧版本制品、已导入的本机技能及用户手填 MCP 配置均不迁移。切换前用当前执行门结算已派发的调用及未知结果，保留普通聊天历史。依赖旧插件运行时的审批和执行 checkpoint 结束于切换前。本机凭据仍由 Windows Credential Manager 管理。新签名包声明同一官方来源、插件身份和槽位时，可使用用户已授权的凭据。

### 本机 Tauri MCP 验收

通过 Tauri MCP 驱动本机 Windows 上实际运行的 OpenDesign WebView。使用真实 Agent Server 的普通管理接口及实际签名制品验收安装与本机设置。另行验收聊天中的 MCP 会话和工具。分别记录安装与设置回执、后续 Run 使用的版本和 MCP 调用结果。验收只运行 OpenDesign。

| 项目 | 通过条件 |
| --- | --- |
| 现有 UI 回归 | 切换前记录当前 Windows WebView 的插件列表、技能列表、详情、设置弹窗和加号子菜单。切换后用 Tauri MCP 在同样的视口和主题下复测，覆盖搜索、筛选、进入和返回详情、预览技能、打开设置及操作反馈。验收现有安装区域、设置弹窗和远程 Server 授权行的状态。在浅色、深色和窄窗口检查布局、菜单间距、长标题和滚动。 |
| 普通管理接口的本机安装与设置 | Agent Server 正常提供管理接口，从插件详情安装签名包，核对校验后自动调用签名入口。覆盖唯一兼容实例自动继续、多个兼容实例选择后继续同一次安装、缺少前置条件和连接失败的包内原因及后续动作。在原弹窗保存安全凭据，核对包收到的绑定。分别记录启用偏好、组件准备、本机软件连接和当前 MCP 会话状态。验证安装设置过程不创建 Thread、不调用模型、不运行 Skill、不建立 MCP 工具会话。 |
| MCP 前端位置 | 在无当前聊天和有当前聊天时分别进入同一插件详情，核对均呈现同一安装、该包 Server 配置和授权状态。打开详情、加号菜单和聊天内 `/mcp` 的链路均不另行启动 Server 或发起就绪探测。用键盘和鼠标在 `/` 浮层中进入和返回 MCP 子列表，核对截图所示的行样式、滚动、带附件时的对齐，验证保留草稿和附件且不发消息，技能仍插入引用。`@` 引用不改变启用配置或授权，`+ → 连接器` 只改插件启用配置。核对 `/mcp` 保留不可用 Server 并显示已有原因。两个聊天使用同一 Server 时分别核对各自的状态和工具，覆盖切换聊天后的迟到响应。 |
| 普通开关 | 用 Tauri MCP 操作实际 WebView，受控安装至少 20 个包和 100 项 Skills，暖态每类每方向 50 笔。从 UI 发请求计到收到可供下一 Run 使用的已保存回执，目标 **p95 ≤ 200 ms**。记录回执与下一次 Run 采纳的配置版本，单列 MCP 冷启动。安装日志、制品校验、全量发布、技能正文读取、MCP 初始化和就绪等待在开关链路的调用数均为 0。 |
| 配置层级 | 验证未设置时为 `auto`，Server 默认可在首次发现前配置，首次发现后可配置单项工具覆盖并恢复继承。分别切换插件、Skill、MCP Server 和工具，验证下级偏好保留与新 Run 的可用能力。准备调用后变更目录使快照失效，验证旧调用未派发、同名工具策略保留、新调用按当前合同和执行门判断。 |
| 插件包独立交付 | 固定同一 OpenDesign 构建，仅更新官方市场测试目录和签名包，用未出现在主程序中的插件 ID 验证浏览、安装、按包声明配置、启动、工具发现、停用、更新和卸载。核对生产代码与构建资源中没有按插件 ID 分派的软件适配流程。 |
| MCP 准备与会话隔离 | 创建和恢复聊天时观察 Thread 后台准备已启用的 MCP。普通消息可直接发出，`@插件` 只等待相关 Server，部分失败或超时后用已就绪能力继续。两个 Thread 各自建立会话。同一 Thread 的有效会话和发现结果可复用。切走后在宽限期内返回可复用，过期后回收，重新打开后台准备。验证活跃 Run 和待审批调用持有资源时不回收，应用退出时按结算规则释放资源。 |
| 工具目录缓存 | 验证目录按安装实例、版本、Server 和授权上下文隔离。工具变更通知或版本、发现配置、授权变化使对应结果失效。打开详情、保存启停或审批偏好时不重复发起发现。 |
| 远程 MCP | 从官方市场安装公开 HTTPS 与 OAuth 纯配置包，核对由本机 Agent 直连，纯远程包无本地 Server 子进程。验证有预注册 ID 时跳过注册，CIMD 和 DCR 均可完成公共客户端授权，并验证无可用方式和回调失败时的详情提示。验证发行和安装均拒绝不匹配的 Server、密钥和未支持的认证字段。通过插件详情授权，在聊天中核对初始化、工具发现和调用，覆盖停用及网络失败。开关回执路径的远程连接调用数为 0。 |
| 首版来源边界 | 从官方市场安装纯技能包和混合包，验证技能目录、预览、开关及 Composer 引用。技能行无来源列或徽标。同名技能的开关和引用各自命中正确的 Skill。确认目录顶栏「添加／上传技能」、本机候选和信任确认入口已退役，旧本机技能及手填 MCP 配置不进入新目录或 Run。确认聊天「上传和添加文件」仍按原行为添加附件。 |
| 设置脚本通信 | 核对版本化 JSONL 进度和最终结果。脚本返回候选项后退出。关闭再打开详情或重启服务后恢复待选步骤，提交后保持同一个安装操作 ID，以新的执行 ID 启动进程。覆盖重复提交、过期选择、无效消息、缺少最终结果和超时。 |
| 设置脚本写入与 Windows 提权 | 核对常规步骤以当前用户权限运行，制品目录内容保持原样，依赖和配置写入私有数据目录，用户级组件由包写入声明位置。用含已审核管理员步骤的官方测试包，在真实 Windows 验证安装自动触发 UAC。确认后完成同一次安装，拒绝或取消时可在原详情继续，已完成阶段无需重复。核对管理员权限限于该组件步骤，普通步骤和后续 MCP 启动仍用正常用户权限。 |
| 本地凭据 | 用测试凭据核对签名授权的设置入口通过独立的一次性匿名管道获得所需槽位，仅目标进程继承读取句柄，管理 JSONL、命令行、环境变量和日志均无设置密钥。签名绑定的本地 MCP Server 继续通过专用启动环境取值。验证 UI 保存、更换、清除与「已配置」展示，核对目录、菜单及普通开关路径无密钥读取。 |
| 首次安装中断 | 分别在文件提交前、等待选择、组件准备中和启用保存时注入失败或中断。重开详情恢复对应阶段和原因。模拟组件写入后、结果提交前中断，核对包先检查已执行的操作和实际状态，再决定是否重试。首次启用保存失败时，无论组件准备进度如何，重试只保存启用偏好，下载、解包、全量制品校验和设置调用数均为 0。 |
| 安装取消 | 关闭再打开详情后继续显示原进度。主动取消停止当前执行和后续步骤，文件已提交时显示「已取消，可继续设置」。模拟组件写入期间取消，验证继续前先核对实际结果。 |
| 手动更新与版本替换 | 从详情更新到新版本，并验证官方市场授权的较早版本可由用户选择安装。模拟修改 Bridge 后更新失败，核对插件在新 Run 中不可用、其他能力正常、详情恢复失败原因和「继续更新」，并验证继续同一目标版本后成功。再次模拟失败，手动选择较早版本，验证失败版本内容按归属清理，目标包和组件准备成功后由后续 Run 使用，且无自动回退。 |
| 卸载与组件清理 | 在现有确认界面核对数据清理范围、拟移除的组件与保留原因。确认后直接执行。验证只移除本次安装独占且已确认的本机组件，归属不明、被替换或共用的组件保留并说明原因。核对安装记录、缓存、普通配置、启停及审批偏好、私有数据、API Key、OAuth 令牌及本地注册记录均已清除。覆盖清理中断后继续，以及重装时重新检测和准备组件、重新配置及授权。 |
| 插件变更与运行独立 | 分别在聊天运行、等待审批和工具执行期间从插件页发起更新、卸载或选装版本，验证插件操作不等待这些状态。变更完成后批准已失效的旧调用，验证该调用未派发并按普通工具结果返回，原聊天可继续，其他能力正常。 |
| 审批恢复 | 客户端断连后接回同一 Agent 进程，活跃 Run 的原待审批请求仍可处理。进程退出并重启后，同一 Thread 的历史可读，旧请求 ID 失效，旧审批不能派发调用。已派发且结果未确认的调用仍进入核对。 |
| 执行一致性 | UI 与下一 Run 使用同一配置版本或其后已提交的版本。已准备的调用绑定原版本和合同，派发前核对当前资源，失效时返回普通工具失败。覆盖重启、并发切换、迟到启动、SDK 启动失败、未知执行、撤销和文件被替换。验证子进程的启动环境和退出回收。 |
| 完全退役 | 在存在旧插件数据的开发环境启动新构建，核对新运行时没有读取、迁移或写回旧目录。核对旧 IPC 注册、Host 发布、全量技能同步、旧合同生成和兼容入口均已删除。本地 Server 使用标准 MCP stdio，远程 Server 由 Agent 直连。 |

### Rhino 与 Dlubal RFEM 包验收

两个包分别通过 Tauri MCP 在本机 OpenDesign 验收。安装符合新合同的正式签名制品，记录安装版本、启停回执和 Agent 实际发现的工具。启用后通过真实工具调用验证外部软件响应，停用后检查新 Run 的工具可用性。

| 插件 | 本机验证范围 |
| --- | --- |
| Rhino | 从市场安装签名包，核对包自动检测并安装适用 Bridge。覆盖 Rhino 未启动或 Bridge 未加载时，详情展示包返回的具体原因和下一步。连接后在受控测试文档上调用只读工具 `get_document_summary`。 |
| Dlubal RFEM | 从市场安装签名包，核对包自动检测本机完整构建号并准备匹配的 `dlubal.api`。验证缺少匹配依赖或缺 Key 的说明。设置弹窗显示本机已保存 API Key 的「已配置」状态，留空继续使用该凭据。实际调用一次 `get_rfem_application_info`，限于 Dlubal API `Service` 的应用信息查询和正常连接清理。 |

本次对 Dlubal RFEM 已保存凭据的使用限于验收连接。验收证据记录可安全展示的工具结果与连接状态，凭据留在本机安全存储。若 Service 查询失败，分别记录插件加载和实际 Service 响应的结果。工具发现成功只能证明 MCP 已就绪。

## 设计评审状态

- **已确认的方向。** 沿用 Codex 的版本缓存、启用偏好和本地 MCP 运行机制。Agent Server 的插件子系统拥有安装与本机设置，软件适配由签名包提供。旧 OpenDesign 插件运行时整体替换。
- **前端约束。** 沿用现有 OpenDesign 插件与技能页面及 Composer 的效果和交互。按新运行时重组必要区域，复用可用组件，退役旧接线及其专用界面。
- **复审第 1 项已确认。** 创建或恢复聊天时为当前 Thread 后台准备 MCP。开关保存后立即回执，受影响的已加载 Thread 另行刷新。同一 Thread 复用符合隔离条件的会话和有效工具目录。普通聊天直接发送。`@插件` 等待包内有效启用的 Server，失败或超时后使用已就绪能力继续，Agent 在普通聊天正文说明不可用项。
- **复审第 2 项已确认。** Agent Server 的安装服务校验并提交签名制品后，在同一次安装操作中自动运行包内设置。安装、选择、配置、连接和诊断在插件页面完成。软件检测、依赖准备、原生组件安装及连接由包实现。现有弹窗承载普通字段和安全凭据。远程 MCP OAuth 走浏览器授权。
- **设置脚本通信已确认。** 短生命周期子进程通过版本化 JSONL 传递管理请求、进度和结果。候选项返回后子进程退出，Agent Server 保存当前步骤，用户选择后用新进程继续同一次安装。中断后由包核对已执行操作和实际状态再恢复或重试。设置步骤的 API Key 通过独立的一次性匿名管道交付。
- **设置脚本写入与提权已确认。** 常规步骤使用当前用户权限，制品目录只读，依赖和配置写入插件私有目录。包声明用户级组件安装位置和用途，随制品审核。已声明的管理员步骤由当前插件操作自动发起 Windows UAC，授权后在同一次操作中完成。
- **卸载、取消及回收已确认。** 卸载先展示清理范围，确认后由包清理本次安装独占且已确认的本机组件，Agent Server 清除该插件的安装记录、缓存、配置、私有数据和凭据。重装重新检测、配置并按需授权。关闭界面保留进度，主动取消停止执行并保留已提交结果。Thread 连接在无人订阅且无活跃 Run 或待审批调用后进入空闲回收。工具目录按安装实例、版本、Server 和授权隔离缓存。
- **插件变更与工具调用独立。** 更新、卸载和选装版本在插件页直接执行。原聊天照常运行，派发前核对插件版本和工具合同，失效按普通工具失败返回，由 Agent 决定后续动作。
- **更新失败与版本选择已确认。** 失败后在插件详情继续原更新，新 Run 暂时排除该插件。用户也可从当前官方市场手动选择较早版本，由新操作替换失败版本的内容。
- **复审第 3 项已确认。** 详情沿用现有布局，展示安装、启用、包报告的本机准备和连接，以及 MCP 配置和授权。会话内按 Server 查看 MCP 状态。保留 `@` 插件引用与 `+` 菜单全局插件开关。前端落位见「详情与聊天的 MCP 前端位置」。
- **第 1 项已确认。** 全局管理安装和启用偏好，按会话（Thread）隔离 MCP 会话及可变连接状态。用通用执行上下文描述授权与连接绑定。
- **第 2 项已确认。** 同一进程内重连可以继续原审批。Agent 进程重启后恢复会话历史，旧审批失效。首次安装先提交文件，再保存启用配置。启用未完成时保留安装并单独重试启用。
- **第 3 项已确认。** 插件、Skill、MCP Server 和工具分别提供启停开关。审批按单项工具、Server 默认、`auto` 取值。目录变化使调用快照失效时，旧调用不派发，已保存的工具策略按同一插件、Server 和工具名称保留。
- **第 4 项及复审范围已确认。** 首版只从 OpenDesign 官方市场安装 portable 包。支持纯技能包、本地 stdio 包、纯远程 HTTPS Streamable HTTP 配置包和混合包。远程 Server 由本机 Agent 直连，支持公开 HTTPS 和标准 MCP OAuth。注册顺序为预注册公共客户端、CIMD、DCR，首版只用公共客户端。首版移除本机技能上传与导入，不提供独立 MCP 或其他市场的添加入口。
- **第 5 项已确认。** 通过 Tauri MCP 在本机 OpenDesign 验证 Spec 行为，并验收 Rhino 和 Dlubal RFEM 两个正式包。Dlubal RFEM 使用本机已保存的 API Key，实际调用仅限 Service 查询工具。

- **首次发现与前端配置。** 对照 Codex 的配置合并、运行时工具发现与桌面详情入口，首版在首次发现前可保存 Server 开关及默认审批，发现后在现有详情编辑单项工具。聊天 `/` 浮层采用 Codex 样式，`/mcp` 在同一浮层进入 Server 状态子列表。

### 实施计划待细化

| 条目 | 需要明确的行为 |
| --- | --- |
| 设置脚本的实现细节 | 明确 JSONL 字段的类型与大小上限、执行超时、Windows 句柄交付与进程回收方式，以及提权启动、结果传输和中断后的进程回收。 |
| OAuth 发布和验收 | 确定 OpenDesign 自己的 CIMD HTTPS 文档发布地址、桌面回调和三种注册方式的验收 Server。首版沿用已确认的公共客户端注册顺序。 |
| MCP 空闲宽限期 | 根据真实 Tauri 连接耗时确定宽限期数值，验证同一 Thread 的复用和回收。 |

当前阶段完善 Spec。用户确认完整设计并明确进入下一阶段后，再准备 ADR 和实施计划。
