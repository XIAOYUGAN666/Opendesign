# OpenDesign 三档权限、本地沙箱与审批设计

**设计结论。** 权限行为以 Codex 为主，执行器组织参考 DeepSeek Harness。OpenDesign 采用单人主机模式。权限用于决定一次操作能做什么、由谁批准，当前不按账号或角色分权。发送区与公共契约只提供 **请求批准、帮我批准、完全访问**。前两档允许直接在项目中工作，共用同一个项目沙箱，差别是谁来批准例外。本机选择第三档时，OpenDesign 解除项目沙箱，直接读写文件、运行命令和访问网络。本机或远程是工作地点，单独选择。

本文是完整重构的实施规格。第 2 节说明参考依据，第 5 节给出需要变更的目标目录，第 6 节定义交付时要实际运行的验收。本次交付为设计文档。

## 1. 用户选择哪一档

| 发送区档名 | 稳定值 | 日常操作 | 需要更多权限时 |
| --- | --- | --- | --- |
| 请求批准 | `ask_user` | 在项目中读取、编辑、运行命令，使用已获准的工具 | 向用户说明具体动作，批准后按所选范围执行 |
| 帮我批准 | `auto_review` | 与「请求批准」使用相同的文件、进程和网络范围 | 独立审核器判断同一个申请。可以批准、交给用户决定或拒绝 |
| 完全访问 | `full_access` | 直接使用本机文件、命令和网络，已启用工具按已有设置运行 | 默认直接执行。用户亲自设成「每次询问」的工具继续询问 |

例如，同一条指令先生成项目中的报告，再将它复制到项目外。第一步在三档都可直接完成。第二步在「请求批准」时显示目标文件，在「帮我批准」时把同一目标交给审核器，在本机「完全访问」时直接写入。只选「允许一次」后，下一条指令继续使用原档位。

同一套本地应用数据保存一份默认设置，所有窗口共用。对话选择按 Thread 保存，长期规则按项目和执行环境保存，单次批准绑定具体动作。这些记录的读写和匹配均无需登录或提供用户 ID。

新安装默认「本机」和「请求批准」。发送区选择作用于当前对话，从下一轮发送起生效。新对话在首次发送时保存草稿的选择，已有对话从服务端恢复。设置里可将选择设为新对话默认值。进行中的操作、已打开的终端和待审批请求沿用创建时的权限。需要立即换档时，用户可以停止当前运行，再用新档继续。

## 2. 为什么主要参考 Codex

| 比较项 | Codex | DeepSeek 官方开源 Harness | OpenDesign 采用 |
| --- | --- | --- | --- |
| 沙箱与审批 | 执行范围、何时需要批准、由谁审是独立配置。公开 TUI 的内置组合有只读、项目可写和完全访问，Desktop 截图给出了面向用户的另一种呈现 | 实际 Base bundle 将文件模式和审批策略组合，默认 `workspace-write + ask`，另有 `read-only + ask` 和 `danger-full-access + never` | 产品沿用截图中的三个四字档名。内部将执行范围和审批路由分开 |
| 自动审核 | 满足策略的普通操作直接走沙箱。可代审的申请交独立 Guardian，审核时使用只读环境。扩大原申请的权限需要重新判断 | 实验 Auto 用当前 Agent 的模型另发审核请求，审核支持的工具调用，通过后以完全访问执行。它只覆盖实际拦截到的调用 | 「帮我批准」使用 Codex 式例外审批。借鉴 Harness 的执行前审核时机。审核器给出判断，Agent 按该决定派发工具 |
| 本地强制执行 | Linux 使用 Bubblewrap 等平台机制，macOS 使用 Seatbelt，Windows 有 MXC 和既有 Windows 沙箱实现。可将网络限制交给操作系统与受管代理共同落实 | Linux 选择 Bubblewrap 或 Landlock，macOS 使用 Seatbelt，Windows 采用受限令牌和 ACL 并报告部分强制能力。其文件模式只表达文件效果，网络另行处理 | 本机文件工具、Shell 和子进程使用真实系统沙箱。Windows 采用能兑现所选文件及网络权限的执行后端 |
| 授权生命周期 | 命令规则与单次审批相区分。`request_permissions` 可以请求文件或网络权限，返回本轮或会话授权。执行编排区分沙箱拒绝、执行失败和能否重试 | 权限选择通过会话服务更新，Shell、文件工具由各自执行器落实。实验 Auto 的覆盖由实际安装的插件决定 | 应用保存默认值，服务端为本轮冻结有效权限。用户批准的操作、时限、目标和执行环境一起传递给执行器 |

Codex 源码基线为 `9a8b299471fb645d2c2b6d6191d465bdfe4642e3`。可从配置选择追到命令判定、审核会话、沙箱尝试和系统执行。MXC 在该提交中受配置及设备能力探测控制，`prefer_mxc` 特性默认关闭。工程集成要随安装包交付与该提交匹配的 helper 和依赖。 [预设组合](https://github.com/openai/codex/blob/9a8b299471fb645d2c2b6d6191d465bdfe4642e3/codex-rs/utils/approval-presets/src/lib.rs) · [命令规则](https://github.com/openai/codex/blob/9a8b299471fb645d2c2b6d6191d465bdfe4642e3/codex-rs/core/src/exec_policy.rs) · [执行编排](https://github.com/openai/codex/blob/9a8b299471fb645d2c2b6d6191d465bdfe4642e3/codex-rs/core/src/tools/orchestrator.rs) · [Guardian](https://github.com/openai/codex/blob/9a8b299471fb645d2c2b6d6191d465bdfe4642e3/codex-rs/core/src/guardian/review.rs) · [授权范围](https://github.com/openai/codex/blob/9a8b299471fb645d2c2b6d6191d465bdfe4642e3/codex-rs/protocol/src/request_permissions.rs) · [沙箱选择](https://github.com/openai/codex/blob/9a8b299471fb645d2c2b6d6191d465bdfe4642e3/codex-rs/sandboxing/src/manager.rs) · [Windows MXC](https://github.com/openai/codex/blob/9a8b299471fb645d2c2b6d6191d465bdfe4642e3/codex-rs/mxc-sandbox/README.md) · [网络代理](https://github.com/openai/codex/tree/9a8b299471fb645d2c2b6d6191d465bdfe4642e3/codex-rs/network-proxy) · [官方权限组合说明](https://learn.chatgpt.com/docs/agent-approvals-security)

DeepSeek Harness 源码基线为 `841f76d3c51966375ebed9b25512ebce4ac02079`。表中的默认值取自实际装配的 Base bundle。实验 Auto 的 `ask` 分支可把被拒请求交给人，`never` 分支将拒绝作为终态，工具内部直接运行的 Node 代码也有覆盖边界。这里比较的是公开的本地 Harness。DeepSeek 模型 API 的函数调用由接入应用执行，官方网页聊天服务内部如何部署沙箱，公开资料未给出足够依据。 [Base bundle](https://github.com/deepseek-ai/deepseek-harness/blob/841f76d3c51966375ebed9b25512ebce4ac02079/packages/bundle/base/cordis.patch.yml#L247) · [会话预设](https://github.com/deepseek-ai/deepseek-harness/blob/841f76d3c51966375ebed9b25512ebce4ac02079/packages/interaction/permission-presets/src/index.ts) · [本地执行器](https://github.com/deepseek-ai/deepseek-harness/blob/841f76d3c51966375ebed9b25512ebce4ac02079/packages/sandbox/sandbox-local/src/index.ts) · [文件隔离语义](https://github.com/deepseek-ai/deepseek-harness/blob/841f76d3c51966375ebed9b25512ebce4ac02079/docs/subsystems/sandbox.md) · [实验审核源码](https://github.com/deepseek-ai/deepseek-harness/blob/841f76d3c51966375ebed9b25512ebce4ac02079/packages/experimental/auto-review/src/index.ts) · [实验审核覆盖范围](https://github.com/deepseek-ai/deepseek-harness/blob/841f76d3c51966375ebed9b25512ebce4ac02079/packages/experimental/auto-review/README.md) · [DeepSeek 函数调用](https://api-docs.deepseek.com/guides/tool_calls/)

OpenDesign 已有这三个稳定值、应用级配置、独立 DeepSeek Flash 审核器、LangGraph 中断恢复和执行记录。现有文件和命令在 E2B 工作副本上运行，前两档默认断开远端公网，「完全访问」打开远端公网；本机目录由 Business API 提交变更。重构的实质是接入真实本机执行，将批准的文件、网络或工具范围送达实际执行点。 [应用权限类型](../../../apps/backend/src/agent/permission_profile/types.py) · [当前策略](../../../apps/backend/src/agent/approvals/policy.py) · [审批恢复](../../../apps/backend/src/interfaces/langgraph/approval_resume.py) · [E2B 生命周期](../../../apps/backend/src/agent/workspace/sandbox/lifecycle.py)

## 3. 一次运行怎样执行

### 3.1 从选择到工具调用

1. Desktop 经已有 Tauri 权限控制通道提交默认值或对话选择，带上已读版本。Agent Store 保存选择并返回确认值。新对话先建立 Thread，写入草稿选择后再发送首轮。开始或继续运行时，Agent 按「对话选择 → 应用默认 → 内置默认」解析，将档位、地点、项目绑定、规则版本和审核路由存到本次逻辑运行。新运行若发现客户端引用的选择已被另一个窗口修改，先刷新实际选择。恢复已发出的中断使用原运行快照。 已有的子任务沿用父运行的权限快照，申请新权限时仍由同一策略入口决定。
2. 文件读写、命令、Web 和工程工具在派发前形成具体动作。文件动作记录读写和目标，命令记录实际程序、参数、工作目录和申请范围，网络记录目标，MCP 记录已启用的工具身份、schema 与参数。项目内的普通文件操作、构建和测试直接执行。命令前缀按参数匹配，复合命令根据实际调用解析。无法可靠分解的命令仍可在原沙箱执行，需要扩大权限时展示完整命令。
3. 策略先应用用户对该工具的停用、禁止或每次询问设置，再匹配已保存的适用规则及有效授权，最后使用本档默认行为。同一级多条规则命中时，具体目标优先，同样具体时显式拒绝优先。默认的工具行为跟随档位，工程软件的「写」标记用于描述影响，用户可明确给某个工具设置「写入时询问」。内置 Web 工具是否启用和子进程是否允许联网分别处理。
4. 对例外，工具可运行前明确提出申请，执行器也可返回可识别的沙箱拒绝。「请求批准」用官方 LangGraph interrupt/resume 交给用户。「帮我批准」复用已有审核模型客户端，发起一次独立的结构化推理调用，输入是同一份动作、原因、权限增量及必要的任务上下文。审核器返回决定和简短理由，Agent 按该决定派发工具。批准即按该范围运行，返回「交给用户」只问一次，明确拒绝结束该调用。服务超时或输出无效提供「重试审核」或「由我决定」。
5. Agent 验证决定后，从同一个 `ExecutionGate` 派发。一个动作对应一个执行 ID，获准的新尝试与原申请关联。执行器在副作用发生前登记该 ID，重复请求读回已有状态。明确尚未产生副作用的权限拒绝可按批准范围重试。已部分执行、执行结果丢失或无法确认时，先查询原执行，再决定剩余操作。每次保存或工程写入均能从申请追到实际结果。

**授权怎样记住。** 「允许一次」绑定当前动作。「本轮允许」「本对话允许」按已显示的目录及操作、网络域及端口、命令前缀或具体工具匹配，到对应轮次或对话结束时失效。「保存规则」由用户明确选择，默认归属于当前项目和执行环境，可在设置中查看或移除。规则收紧、项目重新绑定或工具身份变化时，后续匹配使用新的范围。切本机和远程时分别匹配授权。普通目录或域授权继续使用项目沙箱。某条命令需要临时在项目沙箱外执行时，审批卡明确显示「此次在沙箱外运行」及实际命令，仅对这个调用生效。审核器返回本次判断，保存长期规则由用户操作。

### 3.2 本机沙箱、完全访问与远程执行

| 执行地点或工具 | 谁执行 | 文件、网络与生命周期 |
| --- | --- | --- |
| 本机项目沙箱 | 随桌面应用交付的 Rust runner，在操作系统沙箱中运行文件操作和子进程 | 项目真实目录及运行所需临时目录可写，文件读取由沙箱范围和系统文件权限决定。写其他目录或访问公网时申请相应目录或目标网络。批准单次扩权只改变获批的这次调用 |
| 本机完全访问 | 同一 runner 关闭项目沙箱，直接在本机执行文件操作和命令 | 可直接修改真实项目及项目外的文件、访问网络和启动程序。操作系统按进程已有的系统权限处理访问请求 |
| 远程 | E2B SDK 管理按对话创建的实例，远端执行器处理文件和命令 | 沙箱档在远端工作副本与临时目录内写，允许的外部目标按授权开放。远程「完全访问」直接使用所选实例中的文件、命令和网络。本机项目通过已有变更集写回 |
| 工程软件 | Agent 经标准 MCP 调用已连接的 Rhino、RFEM 等工具，实际工程软件执行操作 | 项目沙箱约束文件工具与 Shell。工程模型的真实读写由所连工具完成，调用沿同一套授权规则分流。软件报错及写入结果由对应 Connector 给出 |

**本机启动与寻址。** Tauri 监督 runner 进程，经继承的私有管道完成启动、目录绑定和退出清理。Agent 的本机适配器用进程私有凭据，通过标准 MCP Streamable HTTP 回环端点打开会话，提交 Workspace ID、binding version 及冻结的权限。runner 由私有管道向 Tauri 请求绑定，Business API 校验 Tauri 的进程凭据后，Tauri 取得该版本的物理根目录，只经管道交给 runner。runner 返回给 Agent 的是执行句柄。执行时，内部适配器提交该句柄、执行 ID、归一化动作及已批准的增量。runner 的控制接口仅供该适配器调用。模型工具可以使用相对路径和用户指定的外部目标，普通目录列表、日志与界面缓存沿用原有展示契约。首次文件或终端调用才创建执行会话。

**原生执行。** runner 的文件操作与 Shell 应用同一套系统沙箱配置，Shell 派生的子进程继承对应的文件与网络范围。指定目录授权应用到实际文件目标，指定域授权使用受管代理并由 OS 约束直接出站。完全访问直接使用正常系统网络。Windows 从固定的 Codex revision 集成 MXC 及适用的 legacy 实现，以实际探测选择能执行该请求的后端；安装包携带 helper，按上游许可证交付。Linux 使用 Bubblewrap，macOS 使用 Seatbelt。初始化、缺少系统支持、操作系统拒绝、用户命令失败分别返回，用户可以重试或自行选择其他工作地点或档位。 [Codex Windows 执行后端](https://github.com/openai/codex/tree/9a8b299471fb645d2c2b6d6191d465bdfe4642e3/codex-rs/windows-sandbox-rs) · [上游许可证](https://github.com/openai/codex/blob/9a8b299471fb645d2c2b6d6191d465bdfe4642e3/LICENSE)

**进程与结果。** runner 管理进程 ID、终端输入输出、退出码、取消和进程树回收。停止当前运行时取消未处理的批准，终止该运行启动且仍受管理的进程，应用退出时回收活会话。runner 在自己的应用数据目录保留执行 ID 与有界结果，启动后可查询运行中、已完成或结果待确认。Agent 的审批记录保留在 Agent Store。已经启动的进程沿用启动时的执行范围。Business API 持有项目绑定和文件基线。本机工具直接编辑真实工作树，同一项目的其他会话可看到更改。文件工具报告受影响路径，通用命令结束后重新扫描实际变化。

**E2B 的位置。** 选择「本机」直接使用本地执行器。选择「远程」时，Agent 用 E2B 服务凭据连接远端，按对话、绑定、模板和网络能力复用匹配的 generation，管理租约、重连与回收。模板中的受限进程落实可写目录，公网优先使用仓库锁定的 E2B Python SDK 2.46.4。`AsyncSandbox.create(network=...)` 支持出站允许和拒绝规则，`update_network` 会替换整个实例的规则。针对单次调用放宽网络时，用该调用专用的临时实例从当前对话副本执行，结果只合并一次，原有进程继续使用原网络。域规则可用于 HTTP 80、TLS 443，其他协议按 SDK 实际支持的目标范围申请。远程「完全访问」对所选实例开放公网。切回本机时，远程更改可查看、应用或保留，本机并发修改按逐文件基线处理冲突。 [E2B 出站网络](https://docs.e2b.dev/network/internet-access) · [现有工作副本设计](../../architecture/adr/0015-use-thread-scoped-execution-environments.md)

### 3.3 旧数据与运行恢复

- 三个稳定值原样沿用。已有应用记录的环境迁移为「远程」，原先前两档的离线基线和原完全访问的在线能力一起保留。迁移按旧 schema 与 revision 一次性更新，可重复启动。新安装无旧记录时使用「本机 + 请求批准」。已有用户可直接在同一个界面切本机。
- 旧 checkpoint 和待审批保留原冻结策略、工作副本及执行记录。旧对话授权按当时冻结的策略版本、项目、绑定和动作读取，迁移脚本保留从旧快照到远程环境的映射。授权仅在当时对应的远程能力下匹配。用户选择或恢复时只显示真实生效的三档之一。
- 现有 ADR 0004 中 E2B 的独占地位、ADR 0006 中全应用仅有一个生效配置，以及 ADR 0005、0010、0015 有关工作副本和本机写入的适用范围都需要更新。新增的 ADR 明确本机真实工作树、Tauri 对 runner 的监督、Agent 对审批的所有权、私有绑定解析和用户主动请求的工具路径/输出，并在旧 ADR 标注取代范围。 [ADR 0004](../../architecture/adr/0004-use-project-scoped-e2b-sandboxes.md) · [ADR 0006](../../architecture/adr/0006-use-an-application-global-permission-profile.md) · [ADR 0012](../../architecture/adr/0012-gate-model-tools-with-action-bound-permits.md) · [ADR 0015](../../architecture/adr/0015-use-thread-scoped-execution-environments.md)

## 4. 发送区、确认框与审批卡

| 位置 | 可见文案或外观 | 交互 |
| --- | --- | --- |
| 普通发送区 | 一个档位图标 +「请求批准」「帮我批准」或「完全访问」四字，无尾部箭头、环境名或徽章 | 点击展开「操作权限」，当前项有勾选 |
| 单行发送区 | 只显示同一个图标 | 悬停及读屏提供当前档名，键盘可打开菜单，关闭后焦点回到按钮 |
| 请求批准 | 「修改项目外文件或联网前询问你。」 | 项目内常规编辑与命令直接执行，用户已保存的授权可复用 |
| 帮我批准 | 「帮你审核，需要你决定时再询问。」 | 直接放行基线内操作，只有例外才进入审核 |
| 完全访问 | 本机「可直接使用本机文件、命令和网络。」远程「可直接使用远程文件、命令和网络。」 | 进入完全访问时显示一次与所选地点相符的确认 |
| 权限设置 | 「工作地点」下选择「本机」「远程」。已保存的选择在「已允许的操作」中管理 | 设置入口与档位单选组分开。服务端与前端均只接受上表三个档位值 |

确认框标题为「开启完全访问？」，按钮为「取消」「开启」。本机正文用「允许使用这台电脑上的文件、运行命令并访问网络。」远程文案将「这台电脑」换为「远程环境」。必要时列「文件和文件夹」「终端命令」「网络和应用」，只说明该地点的实际能力。取消时保留原选择。点开启且保存成功才改勾选和触发按钮。已生效的同一设置在发送、刷新和重启时直接显示。用户主动将已开的远程完全访问切到本机时，以本机说明确认这次更改。

审批卡显示具体动作、对象和简短原因，例如「将报告写入项目外的文件夹」。主操作是「拒绝」「允许一次」。有意义的可复用范围放在次级入口，提供「本轮允许」「本对话允许」或「保存规则」。决定后显示「已允许」「已拒绝」或「结果待确认」。普通界面用「项目」「本机」「远程」「网络」「工具」，技术错误类别保存在开发诊断中。

## 5. 实施目录与改法

下列是实施时需要新增、迁移、修改或重新生成的目标路径。`迁` 表示将已有实现及其调用方切到目标位置，旧包在引用归零后移除。花括号中的文件共用同一说明。`生` 的文件由上游类型或构建工具生成。

~~~text
OpenDesign/
├── apps/backend/
│   ├── src/agent/
│   │   ├── permissions/
│   │   │   ├── {types,profiles,repository,resolve}.py                [迁] 迁入 permission_profile 的类型和存储，按本机应用默认、对话选择解析本轮权限
│   │   │   ├── {actions,policy,grants}.py                           [迁] 从 approvals 迁入归一化、决策和授权，支持真实文件、命令、网络及 MCP 动作
│   │   │   ├── rules/{commands,filesystem,network,mcp}.py           [新] 按参数、目标及工具身份匹配可保存规则
│   │   │   ├── review/{router,reviewer,redaction}.py                [迁] 复用独立审核调用，增加转人工的结果，区分拒绝和服务故障
│   │   │   ├── hitl/{interrupts,presentation,state,state_client}.py [迁] 沿用 LangGraph 中断、等待动作和用户决定，覆盖本轮及对话授权
│   │   │   ├── execution/{gate,attempts,audit}.py                   [迁] 拆出实际执行记录，关联申请、执行 ID、结果与恢复
│   │   │   └── {factory,middleware,web_dispatch}.py                 [迁] 将原审批中间件、装配和 Web 派发接到同一决策入口
│   │   ├── execution/
│   │   │   ├── {session,tool_dispatch}.py                           [新] 按冻结快照调用执行器，统一启动、取消及查询
│   │   │   └── providers/{protocol,native,e2b}.py                   [新] 定义执行能力接口，分别连接本机 MCP 与既有 E2B 生命周期
│   │   ├── tools/{factory,web}.py                                   [改] 注册权限申请工具，Web 调用传入真实目标
│   │   ├── tools/request_permissions.py                              [新] 提交结构化目录、网络或具体调用的权限申请
│   │   ├── runtime/run_context.py                                    [改] 将地点、档位、绑定、规则版本及审核路由写入有效运行上下文
│   │   ├── graphs/{main,assembly,composition}.py                     [改] 从运行准入开始贯通策略、执行适配器与原有工具图
│   │   ├── graphs/backend/factory.py                                 [改] 给 Deep Agents 的文件和命令选择实际执行器，保留特殊挂载语义
│   │   ├── middleware/factory.py                                     [改] 注册迁移后的权限中间件
│   │   ├── workspace/{session,lazy_backend,approval_resume}.py       [改] 惰性打开本机或远程会话，按原环境恢复
│   │   ├── workspace/sandbox/{e2b,lifecycle,policy,repository}.py    [改] 用远端实际能力和工作副本选择 generation，保存重连身份
│   │   ├── attachments/sandbox_inputs.py                             [改] 两种执行环境按同一输入契约获得已选附件
│   │   ├── plugins/{run_scope,admission/tools}.py                    [改] 冻结工具设置，真实 MCP 派发前核对身份与授权
│   │   └── subagents/collaboration/service.py                        [改] 父子任务传递相同执行范围，扩大范围回到同一审批入口
│   ├── src/interfaces/langgraph/
│   │   ├── {app,auth,run_requests,approval_resume,thread_execution_contract}.py                [改] 挂载控制路由，关联动作、运行版本及中断恢复
│   │   ├── routes/permission_profile.py                              [改] 读写本机应用默认和对话选择，沿用进程间控制凭据
│   │   └── routes/permission_rules.py                                [新] 列出、保存和撤销当前项目与地点的规则
│   ├── src/modules/workspaces/{internal_routes,schemas,service}.py    [改] 提供原生执行的私有绑定解析，接收真实项目变化并校核基线
│   ├── templates/workspace/build.py                                  [改] 为远端文件和命令交付支持目录约束的模板
│   ├── scripts/{migrate_approval_store,export_approval_contract}.py   [改] 迁移原记录、保留旧恢复语义，导出三档及审批类型
│   ├── tests/agent/
│   │   ├── test_{application_permission_profile,approval_grants,approval_reviewer,approval_store_migration}.py [改] 三档、授权时限、审核结果及迁移
│   │   └── test_permission_routing.py                                 [新] 同一动作与用户规则在三档下的结果
│   ├── tests/integration/agent/
│   │   ├── test_{approval_execution_flow,permission_profile_restart,collaboration_approval}.py [改] 检查点、重复提交、重启及子任务
│   │   └── test_native_execution_roundtrip.py                        [新] Agent 透过真实 runner 打开项目、执行、读回或取消
│   ├── tests/integration/workspaces/test_native_binding.py            [新] 解析当前绑定与重新绑定，核对本机改动与远程提交冲突
│   ├── tests/live/test_{permission_reviewer,e2b_approval_resume}.py   [改] 实际审核模型与远端审批恢复
│   └── docs/{agent,api}.md                                           [改] 实施后登记各自的状态、错误和通信边界
├── apps/desktop/
│   ├── src/features/permissions/
│   │   ├── permission-profile-{client,contract}.ts                    [改] 使用生成类型校验三档、地点、作用域和版本
│   │   ├── hooks/use-application-permission-profile.ts                [改] 读取应用默认与当前对话，只呈现已确认的选择
│   │   ├── full-access-warning-preference.ts                         [改] 将确认与真实工作地点和显式切换关联
│   │   ├── components/{permission-profile-selector,full-access-warning-dialog}.tsx [改] 三项菜单与本机、远程确认文案
│   │   ├── components/permission-settings.tsx                        [新] 工作地点、默认值和已保存授权的管理入口
│   │   └── components/__tests__/{permission-profile-selector,full-access-warning-dialog}.test.tsx [改] 标签、图标、键盘与取消语义
│   ├── src/features/chat/{MyAssistant.tsx,composer-run-config.ts}     [改] 创建对话并提交选择，下一轮按服务端确认的版本发送
│   ├── src/features/chat/approval-contract.ts                       [改] 校验待批动作，将用户所选范围编码进正式 resume 请求
│   ├── src/features/chat/components/approval-presentation.tsx         [改] 展示对象、理由、授权范围与恢复结果
│   ├── src/features/chat/generated/approval-contract.ts               [生] 从 Python 审批和权限模型生成 TypeScript
│   ├── src/components/assistant-ui/elements/{composer,approval-card}.tsx [改] 接入两种发送区布局和按请求显示的审批按钮
│   ├── src-tauri/
│   │   ├── Cargo.toml                                                [改] 加入 runner crate 与固定版本的平台依赖
│   │   ├── Cargo.lock                                                [生] 锁定桌面与 runner 的依赖
│   │   ├── {build.rs,tauri.conf.json,capabilities/default.json}       [改] 打包 runner/helper，登记设置与状态查询所用的窄 IPC
│   │   ├── src/{lib.rs,backend/agent/launcher.rs}                    [改] 挂接启动与退出生命周期，把私有连接注入 Agent 进程
│   │   ├── src/permission_profile/{commands,client,types}.rs          [改] 代理应用、对话和规则控制请求，验证响应
│   │   ├── src/workspace/client.rs                                  [改] 私下向 Business API 解析当前版本的项目绑定
│   │   ├── permissions/autogenerated/                               [生] 登记对话选项读写、规则列表/保存/移除、执行能力查询的命令权限
│   │   ├── gen/schemas/{acl-manifests,capabilities,desktop-schema,windows-schema}.json [生] 由 Tauri 构建刷新 IPC 权限清单
│   │   ├── src/execution/{mod,launcher,binding,capabilities}.rs       [新] 监督子进程、处理绑定请求、汇报能力与回收
│   │   ├── crates/execution-runner/
│   │   │   ├── Cargo.toml                                            [新] 声明可独立测试及打包的执行程序
│   │   │   ├── src/{main,protocol,server,session}.rs                 [新] 私有启动、MCP 工具契约、会话和执行 ID
│   │   │   ├── src/{process,filesystem,network}.rs                   [新] 沙箱及完全访问的文件、终端和网络派发
│   │   │   ├── src/platform/{mod,windows,linux,macos}.rs              [新] 平台启动、能力探测、子进程与退出回收
│   │   │   └── tests/{filesystem,network,process_lifecycle}.rs       [新] 实际进程和磁盘、出站及停止行为
│   │   └── tests/{permission_profile_commands,minimal_ipc_surface}.rs [改] 断言配置 IPC 和 runner 管理的职责
│   ├── scripts/build-execution-runner.mjs                            [新] 按 Tauri target triple 编译并装入 sidecar 与平台 helper
│   ├── scripts/native-permissions.mjs                                [新] 从产品入口驱动真实 WebView、API、Agent 和本机 runner
│   ├── package.json                                                  [改] 注册 test:native:permissions 原生端到端入口
│   ├── tests/e2e/{permission-profile,approval-presentation,workspace-execution}.spec.ts [改] 菜单、批准/拒绝、刷新恢复及项目效果
│   └── docs/{architecture,frontend-engineering,tauri-engineering}.md  [改] 实施后登记三档交互、执行进程与桌面生命周期
├── docs/
│   ├── architecture/adr/0021-local-execution-and-permission-profiles.md [新] 记录本地执行、远端保留、路径所有权和审批决策
│   ├── architecture/adr/README.md                                   [改] 登记新决策
│   ├── architecture/adr/{0004-use-project-scoped-e2b-sandboxes,0006-use-an-application-global-permission-profile}.md [改] 标注执行器及配置默认的取代范围
│   ├── architecture/adr/{0005-use-workspace-snapshots-and-changesets,0010-use-bounded-workspace-sync-and-offline-e2b-runs}.md [改] 将工作副本和远端写回条款限定于 E2B
│   ├── architecture/adr/{0012-gate-model-tools-with-action-bound-permits,0015-use-thread-scoped-execution-environments}.md [改] 说明动作授权、运行恢复和本机支持
│   ├── architecture/{overview,target-architecture,target-api-server}.md [改] 同步真实工作树、API、Agent、runner 和 E2B 的边界
│   ├── development/{setup,testing}.md                                [改] 登记平台安装与可复现验收命令
│   └── {status,CHANGELOG}.md                                         [改] 实施后按实测证据记录可用能力
└── {AGENTS.md,apps/desktop/AGENTS.md,apps/desktop/src-tauri/AGENTS.md,apps/backend/AGENTS.md} [改] 随新 ADR 同步本机执行和私有绑定规则
~~~

实施依赖顺序为**类型与存储 → 可单独验证的执行器 → 工具派发、审批与恢复 → 桌面交互 → 跨进程验收**。先固定三档、地点和迁移语义，便可并行实现原生执行与权限路由。两者按同一动作身份接通后，再切换图装配和产品入口。迁移 Python 包时，从仓库根运行 `rg -l 'src\.agent\.(approvals|permission_profile)' apps/backend` 找到需要同步改名的导入，覆盖生产、测试和导出脚本，保留旧 checkpoint 的读取器。外部工程插件沿用其已发布的标准 MCP 契约，完整流程中的改动落在 OpenDesign 的调用入口。

## 6. 完整流程怎样验收

**保留 E2E。** 组件测试足以验证四字、图标和键盘。审批跨过 WebView、Agent checkpoint 和真实执行器，只有走产品入口并检查实际文件、网络或工程结果，才能证明一次点击生效。浏览器 fixture、真实本机进程、真实 E2B 和外部工程软件分别报告结果。

准备一个一次性真实项目、项目外的兄弟目录和可观测的网络目标。每条场景记录选中的档位和地点、是否出现审批、实际执行次数、磁盘或网络端的观察值。原生测试从已打包依赖的桌面入口启动，使用真实 API、Agent、runner 和系统子进程。确定性测试可用固定模型输出驱动相同工具调用；真实审核模型另跑。

| 场景 | 操作与可判定的通过条件 |
| --- | --- |
| 单人主机与设置恢复 | 全新本地应用数据启动后，直接在发送区选择三档。保存应用默认值，用两个窗口核对同一对话的选择，在新对话中核对继承的默认值，重启后读回。全程无需产品登录 |
| 本机请求批准 | 从普通发送区选「请求批准」。读取并生成项目报告，实际文件出现且无弹窗。让 Shell 复制报告到项目外，审批出现时目标尚不存在。拒绝后仍无文件，重新发起并允许一次后只产生一份。下一次独立请求按原规则处理 |
| 本机帮我批准 | 对相同报告操作，项目内编辑不调用审核器。用可控的准许、交人工、拒绝和超时结果验证四条路径。检查准许只执行申请的动作，交人工只出现一张卡，拒绝后无文件，故障可由用户决定。再以真实审核模型完成一次申请并检查实际结果 |
| 本机完全访问 | 在对话中切「完全访问」，取消后仍按旧档运行。再开启，在项目外创建文件并访问测试端点，两者均直接成功。换回「请求批准」并开启下一轮，相同的未授权动作再次请求批准 |
| 文件、子进程与联网 | 文件工具和实际 Shell 各测试一次相同目录。项目沙箱中子进程未获批准时不能写项目外或直接访问测试公网目标。批准指定目录或一个域后，实际验证该目标成功、同一次授权未涵盖的兄弟目录或另一域仍需批准。单次申请在沙箱外运行时，核对界面准确显示更大的权限，下一次调用回到项目沙箱。分别记录 Windows、Linux、macOS 所用后端及实际结果 |
| 运行、恢复和并发 | 审批中刷新、重开应用、重复提交和两个窗口同时批准，分别核对一次派发与一次写入。运行中换档只影响下一轮。取消长命令后子进程退出。模拟执行已发生但响应丢失，按执行 ID 读回或展示「结果待确认」，目标写入次数保持一次 |
| 规则与工程工具 | 授权本轮、同一对话、保存项目规则和删除规则，各测其生效和失效边界。子任务只用继承的范围。在一次性工程模型上，用已连接的 MCP 工具执行读和写，在软件中读回结果。完全访问直接执行默认工具，用户设为每次询问的工具仍出现卡片 |
| E2B 与迁移 | 用三种旧值、已有 checkpoint 和一次未完成的审批升级，重启两次，核对原档和远程地点。用真实远端实例检查离线、获批出站、远程完全访问、断线重连和回收。未提交的远程文件不会自行出现在本机，提交后核对内容，本机同时修改时应看到冲突 |
| 权限界面 | 普通发送区恰好一个图标加四字，单行只见图标且读屏有档名。键盘打开、选择、取消、Escape 及焦点回归可用。菜单恰好三个单选项，地点和规则不占档位。切本机或远程时确认文案与实际目标相符。检查窄窗口及深浅色 |

实施后的验证入口如下。标为「新增」的命令由第 5 节对应改动交付。

| 工作目录 | 命令或入口 | 所得证据 |
| --- | --- | --- |
| `apps/backend` | `uv lock --check`、`uv run --frozen python -m pytest -q`。定向执行 `tests/integration/agent/test_approval_execution_flow.py` 和新增的 `test_native_execution_roundtrip.py` | 规则、三档、授权、数据升级、真实 runner 与运行恢复 |
| `apps/desktop/src-tauri` | `cargo fmt --all -- --check`、`cargo clippy --workspace --all-targets -- -D warnings`、`cargo test --workspace` | 桌面进程与新增 runner crate 的契约及 OS 强制效果 |
| `apps/desktop` | `pnpm run check:approval-contracts`、`pnpm run typecheck`、`pnpm test`、`pnpm run lint`、`pnpm run format:check`、`pnpm run build`，然后单独运行 `pnpm run test:e2e` | 契约、组件、构建和完整浏览器回归 |
| `apps/desktop` | 新增 `pnpm run test:native:permissions` | 真实桌面发送、授权、系统执行和结果回读，另核对本机 runner 的安装包交付 |
| `apps/backend` 与已连接工程软件 | 按既有 live 测试环境分别运行 `uv run --frozen python -m pytest -q tests/live/test_permission_reviewer.py` 和 `uv run --frozen python -m pytest -q tests/live/test_e2b_approval_resume.py`，再用一次性工程执行真实 MCP 往返 | 模型审核、远程工作副本和工程结果，分别记录实际运行、跳过原因或失败 |

[项目验证指南](../../development/testing.md) · [审批执行集成](../../../apps/backend/tests/integration/agent/test_approval_execution_flow.py) · [浏览器审批路径](../../../apps/desktop/tests/e2e/approval-presentation.spec.ts) · [真实审核模型](../../../apps/backend/tests/live/test_permission_reviewer.py) · [远程恢复](../../../apps/backend/tests/live/test_e2b_approval_resume.py)
