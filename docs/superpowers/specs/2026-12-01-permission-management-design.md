# OpenDesign 三档权限与 Windows 本地沙箱设计

OpenDesign 在单人 Windows 主机上直接使用真实项目目录。**请求批准**和**帮我批准**使用同一套 Codex 项目可写策略，受限执行后端固定为 **Microsoft MXC**。两档的区别是由谁批准例外。**完全访问**使用 Codex 的无沙箱执行路径，普通文件操作、命令和联网直接执行。

本文规定待实施的行为、改动目录和验收条件。执行地点固定在本机。权限配置中只有三个档位，无账号、角色、工作地点或后端选择器。旧开发会话、存储和远程工作副本不作兼容。

## 1. 三个选择如何生效

| 发送区档名 | 契约值 | Windows 执行策略 | 联网、写项目外文件等例外 |
| --- | --- | --- | --- |
| 请求批准 | `ask_user` | `PermissionProfile::workspace_write()`，`AskForApproval::OnRequest`，MXC，`ApprovalsReviewer::User` | 超出已有授权时，向用户展示目标和用途，由用户允许或拒绝 |
| 帮我批准 | `auto_review` | 与上一档使用同一个 `workspace_write()`、`OnRequest`、MXC 和受管代理，`ApprovalsReviewer::AutoReview` | 对同一份申请，按 Codex 的自动审核路由决定。用户明确设为「每次询问」的工具仍交给用户 |
| 完全访问 | `full_access` | `PermissionProfile::Disabled`，`AskForApproval::Never`，`SandboxType::None` | 普通操作直接执行。Windows 自身权限和用户明确设置的工具规则照常生效 |

共用沙箱指共用同一个后端、项目目录和有效基线。Codex 按命令启动受限进程，切换审批人无需复制项目或放宽网络。

例如，在项目里生成报告，前两档都直接写入磁盘。把报告复制到项目外指定文件夹时，「请求批准」问你，「帮我批准」审核这次复制，「完全访问」直接复制。若 Windows 本身拒绝写入，则显示系统错误。下载依赖同理，前两档处理未授权的网络目标，完全访问直接联网。

新安装默认「请求批准」。应用保存一份新对话默认值，各窗口共用。发送区可以给当前对话选择其他档位，新对话首轮发送即采用草稿中的选择。Agent 在每轮开始时冻结档位、项目绑定版本和有效规则，已启动的进程、等待中的审批与本轮恢复沿用该决定。用户换档在下一轮生效，也可以先停止当前运行。

## 2. Codex 源码如何落实这三个选择

行为基线固定为 `openai/codex@9a8b299471fb645d2c2b6d6191d465bdfe4642e3`，Microsoft SDK 跟随该提交锁定的 `c66201839d63cae2239db5e92f1f1d6076cf5181`。下表给出实施时应直接阅读或复用的入口。Codex 公共 TUI 还提供只读预设，OpenDesign 的三档来自上表组合，单独切换审批人即可共用一套项目沙箱。 [上游预设](https://github.com/openai/codex/blob/9a8b299471fb645d2c2b6d6191d465bdfe4642e3/codex-rs/utils/approval-presets/src/lib.rs#L26) · [审批人枚举](https://github.com/openai/codex/blob/9a8b299471fb645d2c2b6d6191d465bdfe4642e3/codex-rs/protocol/src/config_types.rs#L195) · [SDK 版本锁](https://github.com/openai/codex/blob/9a8b299471fb645d2c2b6d6191d465bdfe4642e3/codex-rs/Cargo.toml#L463) · [Microsoft MXC](https://github.com/microsoft/mxc/tree/c66201839d63cae2239db5e92f1f1d6076cf5181)

| 执行环节 | 按源码实施的行为 |
| --- | --- |
| 选定 MXC | 显式使用 `windows.sandbox = "mxc"`。`features.prefer_mxc` 是带回退的上游发布开关，本项目不采用。`mxc_sdk::v1::probe(None)` 检查 PSEC/BaseContainer 是否可用。探测通过后，仍须成功创建具体策略的进程才算执行成功。初始化失败就报告错误，保留当前档位。 [选择与探测](https://github.com/openai/codex/blob/9a8b299471fb645d2c2b6d6191d465bdfe4642e3/codex-rs/mxc-sandbox/README.md#selection-and-rollout) · [探测源码](https://github.com/openai/codex/blob/9a8b299471fb645d2c2b6d6191d465bdfe4642e3/codex-rs/mxc-sandbox/src/availability.rs) |
| 文件与子进程 | 将规范化的权限配置、策略工作目录、代理上下文和真实命令参数交给本机 helper，由 MXC V1 SDK 创建 Windows ProcessContainer。策略允许项目及上游授予的临时目录写入，读取范围与受保护的项目元数据按上游配置生成。文件工具和 Shell 子进程都受这套策略约束。项目外读取遵循上游实际读权限，不一律弹出审批。链接、目录联接和路径优先级交给上游适配器及 Windows 处理。 [启动契约与路径语义](https://github.com/openai/codex/blob/9a8b299471fb645d2c2b6d6191d465bdfe4642e3/codex-rs/mxc-sandbox/README.md#launch-contract) · [策略翻译](https://github.com/openai/codex/blob/9a8b299471fb645d2c2b6d6191d465bdfe4642e3/codex-rs/mxc-sandbox/src/policy.rs) |
| 公网与回环 | 受管代理模式下，MXC 限制直接非回环出站，应用经本机代理申请联网。代理按主机、协议和端口匹配目的地。MXC 的受管模式允许本机 IPv4/IPv6 双向回环，配置按上游使用 `allow_local_binding = true`。本机服务可达与公网获批是两件事，验收分别观察。 [MXC 网络语义](https://github.com/openai/codex/blob/9a8b299471fb645d2c2b6d6191d465bdfe4642e3/codex-rs/mxc-sandbox/README.md#limits-and-windows-validation) · [网络审批键](https://github.com/openai/codex/blob/9a8b299471fb645d2c2b6d6191d465bdfe4642e3/codex-rs/core/src/tools/network_approval.rs#L183) · [受管代理](https://github.com/openai/codex/tree/9a8b299471fb645d2c2b6d6191d465bdfe4642e3/codex-rs/network-proxy) |
| 审批与扩大范围 | 执行编排区分直接执行、需要审批、必须人工决定和拒绝。可预先申请目录或网络权限。自动审核只覆盖实际审过的权限，扩大范围须重新判断。命令正常失败、Windows 拒绝访问或 MXC 启动失败，各自返回原错误。 [执行编排](https://github.com/openai/codex/blob/9a8b299471fb645d2c2b6d6191d465bdfe4642e3/codex-rs/core/src/tools/orchestrator.rs#L157) · [Guardian 审核](https://github.com/openai/codex/blob/9a8b299471fb645d2c2b6d6191d465bdfe4642e3/codex-rs/core/src/guardian/review.rs) · [结构化权限申请](https://github.com/openai/codex/blob/9a8b299471fb645d2c2b6d6191d465bdfe4642e3/codex-rs/protocol/src/request_permissions.rs) |
| 完全访问 | `Disabled + Never` 解除项目文件和网络限制。沙箱管理器选 `None`，按实际程序与参数走本机启动分支，沿用桌面进程已有的 Windows 令牌、文件 ACL 与系统网络，不强制使用受限档的代理，也不自动请求管理员权限。对未命中显式命令规则的调用，上游把已识别的危险命令与 `Never` 的组合判为 `Forbidden`，直接返回拒绝。普通命令走允许分支，不另加产品黑名单或确认框。 [完全访问预设](https://github.com/openai/codex/blob/9a8b299471fb645d2c2b6d6191d465bdfe4642e3/codex-rs/utils/approval-presets/src/lib.rs#L48) · [无沙箱选择及启动](https://github.com/openai/codex/blob/9a8b299471fb645d2c2b6d6191d465bdfe4642e3/codex-rs/sandboxing/src/manager.rs#L401) · [命令判定的实际分支](https://github.com/openai/codex/blob/9a8b299471fb645d2c2b6d6191d465bdfe4642e3/codex-rs/core/src/exec_policy.rs#L892) |

Windows 只交付 MXC 这一个受限执行后端，不创建专用 Windows 用户，不改主机 ACL，不提供旧版 Windows 实现。安装包携带固定源码构建的 runner 及其原生依赖，由 runner 自身实现上游 helper 的分发入口。用户无需另外安装 Codex CLI。进程使用继承的管道或 ConPTY。MXC 在恢复挂起的子进程前将其加入关闭时终止的 Job，前台命令结束或取消时回收其后代。 [上游 Windows 集成](https://github.com/openai/codex/blob/9a8b299471fb645d2c2b6d6191d465bdfe4642e3/codex-rs/mxc-sandbox/README.md) · [Codex 许可](https://github.com/openai/codex/blob/9a8b299471fb645d2c2b6d6191d465bdfe4642e3/LICENSE)

## 3. 一次操作从发送到执行

1. **取得项目。** Business API 拥有 `Workspace` 和目录绑定。Tauri 复用现有私有 `workspace-display` 接口取得目录和 `workspaceBindingVersion`，校验请求中的项目及版本，经继承的私有管道交给随应用启动的 Rust runner。Agent 通过进程专用凭据连接 runner 的标准 MCP Streamable HTTP 回环端点，仅取得执行句柄。模型和 WebView 的普通目录列表不接收绑定根路径。 [绑定响应](../../../apps/backend/src/modules/workspaces/schemas.py) · [Tauri 客户端](../../../apps/desktop/src-tauri/src/workspace/client.rs)
2. **派发实际操作。** Agent 将文件目标、命令及参数、网络目标或具体 MCP 工具与本轮关联。内置文件读取、编辑、补丁、Shell、PowerShell 及其启动的 Python 都经同一 runner。受限档由 MXC 中的文件 helper 或子进程访问真实文件。完全访问由普通本机文件操作或子进程执行。项目内写入立即可见。附件按本轮已选择的内容提供给本机执行，界面从真实工作树取得文件变更。工程软件仍由已连接的 MCP Connector 调用，Agent 在派发时应用用户对该工具的设置。工具规则约束经 OpenDesign 发起的该工具调用。完全访问下从终端单独启动的程序由 Windows 管理。
3. **确定是否要批。** 所有待派发的工具调用先应用用户的明确设置。停用或禁止即拒绝，「每次询问」交给人，「写入时询问」只拦该工具的写操作，其余跟随档位。runner 使用固定 Codex 源码对实际程序及参数作命令判定，Agent 根据返回的决定和所需权限路由审批。项目内普通操作直接执行。前两档写项目外文件时，申请中列出实际文件或目录及读写范围，获准后把增量合入这次执行的 MXC 策略。代理按已批准的目标放行。内置 Web 工具在发出请求前按实际服务或目的地应用本档联网规则，模型服务及已连接插件自身的通信由其连接配置管理。
4. **落实批准。** 「请求批准」通过现有 LangGraph interrupt/resume 等待用户。「帮我批准」沿用现有独立审核模型调用，按 Codex Guardian 的权限范围和路由处理同一申请。允许即派发，明确拒绝或审核故障就结束本次尝试并说明原因。上游返回人工路由或用户明确指定人工时只出一张卡。上游的审核超时与明确拒绝均不会转为执行成功。独立审核调用只输出判断。沿用已有 DeepSeek Flash 审核模型不影响 Windows 执行，沙箱与完全访问均以上表的 Codex 源码为准。完全访问跳过普通文件、命令和网络的审批，用户主动设置的工具询问仍只问一次。 [上游审批结果处理](https://github.com/openai/codex/blob/9a8b299471fb645d2c2b6d6191d465bdfe4642e3/codex-rs/core/src/tools/approvals.rs#L493) · [现有审核模型](../../../apps/backend/src/agent/approvals/reviewer.py)
5. **决定能复用多久。** 「允许一次」绑定实际动作和执行 ID。结构化 `request_permissions` 的 `turn`、`session` 分别对应本轮和本对话，目录范围取实际批准的读写目标。代理的目的地批准与授权整个网络是不同的请求，界面说明实际扩大到的范围。只有用户主动选择「保存规则」才持久保存，按项目、绑定和实际命令、目录、网络或工具身份匹配，可在设置里撤销。已有进程的文件策略保持启动时的范围。遇到确需在沙箱外运行的单条命令，按 Codex 的显式申请路径展示此次实际执行权限，批准只作用于该次调用，对话档位不变。
6. **恢复与停止。** 审批与外部副作用共用稳定的执行 ID。运行中的代理请求能回传给 Agent，审批结果返回对应请求及进程，后续请求按自身范围匹配。刷新、重复提交、并发窗口或重启可查询原请求及结果。可确认尚未执行时才重新派发，已写入或结果未知时先回读，避免写两次。停止运行取消待批动作和所属进程。MXC 不可用时，仅需该沙箱的操作报错。普通对话和用户主动选择的完全访问均可独立使用。

## 4. 权限 UI

| 位置 | 用户看到的内容 | 行为 |
| --- | --- | --- |
| 普通发送区 | 一个图标，加当前档名四个字 | 点击打开「操作权限」，三个单选项，当前项有勾。按钮没有额外文字 |
| 单行发送区 | 只显示同一个档位图标 | 悬停和读屏能获知档名。支持键盘选择与焦点回归 |
| 三项说明 | 「修改项目外文件或联网前询问你。」「帮你审核需要批准的操作。」「直接使用本机文件、命令和网络。」 | 顺序对应请求批准、帮我批准、完全访问 |
| 开启完全访问 | 「开启完全访问？」正文「允许使用这台电脑上的文件、运行命令并访问网络。」按钮「取消」「开启」 | 主动从其他档进入时确认一次。取消保留原档，保存成功才显示新档。发送、刷新、重启和已生效档位不再确认 |
| 审批卡和设置 | 「将报告写入项目外的文件夹」或「访问 example.org」，配「拒绝」「允许一次」按钮 | 实际支持的本轮、对话和保存范围放入次级入口。设置中可选新对话默认值、查看和移除已保存的规则 |

界面使用「项目」「文件」「命令」「网络」「工具」等普通用词。MXC、Guardian、E2B、执行 ID 和后端错误码只用于技术文档或诊断。

## 5. 实施代码树与接口说明

### 5.1 按文件执行的代码树

树内只列需要改动的项目文件。`改` 表示在原处修改，`新` 表示实施时新增，`生` 表示由类型源或构建工具生成。整项移除和共享文件中要摘除的内容在第 6 节。各目录的工作顺序、测试和提交见[完整实施计划](../plans/2026-12-02-windows-permission-management.md)。

~~~text
OpenDesign/
├── apps/
│   ├── backend/
│   │   ├── src/
│   │   │   ├── agent/
│   │   │   │   ├── permission_profile/
│   │   │   │   │   ├── types.py  [改] 三档及默认、对话选择的公共字段
│   │   │   │   │   ├── repository.py  [改] 应用与对话的独立 Store 记录
│   │   │   │   │   ├── service.py  [改] 默认值、对话选择、版本冲突与轮次快照
│   │   │   │   │   └── composition.py  [改]
│   │   │   │   ├── approvals/
│   │   │   │   │   ├── types.py  [改]
│   │   │   │   │   ├── normalizer.py  [改]
│   │   │   │   │   ├── policy.py  [改] 合并用户工具规则和原生审批结果
│   │   │   │   │   ├── grants.py  [改] 一次、本轮、本对话的授权范围
│   │   │   │   │   ├── gate.py  [改] 动作身份、准入与回执查询
│   │   │   │   │   ├── audit.py  [改]
│   │   │   │   │   ├── reviewer.py  [改] 独立审核调用与终态
│   │   │   │   │   ├── redaction.py  [改]
│   │   │   │   │   ├── interrupts.py  [改]
│   │   │   │   │   ├── presentation.py  [改]
│   │   │   │   │   ├── middleware.py  [改]
│   │   │   │   │   ├── factory.py  [改]
│   │   │   │   │   ├── state.py  [改]
│   │   │   │   │   ├── state_client.py  [改]
│   │   │   │   │   ├── web_dispatch.py  [改] 获准目标与实际 Web 调用绑定
│   │   │   │   │   └── rules.py  [新] 持久项目规则的保存、匹配、撤销
│   │   │   │   ├── execution/
│   │   │   │   │   ├── session.py  [新] 本轮会话、进程事件与恢复
│   │   │   │   │   ├── runner_client.py  [新] 按 runner 发布的契约调用私有 MCP
│   │   │   │   │   ├── __init__.py  [新] 本机执行包
│   │   │   │   │   └── contracts_generated.py  [生] 由 runner 的 JSON Schema 生成 Python 类型
│   │   │   │   ├── tools/
│   │   │   │   │   ├── factory.py  [改]
│   │   │   │   │   ├── web.py  [改]
│   │   │   │   │   ├── request_permissions.py  [新] 结构化文件与网络授权申请
│   │   │   │   │   └── client.py  [改] Web 工具发往实际服务的请求与授权对应
│   │   │   │   ├── runtime/
│   │   │   │   │   └── run_context.py  [改] 冻结本轮档位、绑定与规则版本
│   │   │   │   ├── graphs/
│   │   │   │   │   ├── main.py  [改]
│   │   │   │   │   ├── assembly.py  [改]
│   │   │   │   │   ├── composition.py  [改]
│   │   │   │   │   ├── plugin_subagent.py  [改]
│   │   │   │   │   └── backend/
│   │   │   │   │       └── factory.py  [改] 项目文件和命令接入单一本机 backend
│   │   │   │   ├── middleware/
│   │   │   │   │   └── file_change.py  [改]
│   │   │   │   ├── workspace/
│   │   │   │   │   ├── session.py  [改]
│   │   │   │   │   ├── lazy_backend.py  [改]
│   │   │   │   │   ├── approval_resume.py  [改]
│   │   │   │   │   ├── environment.py  [改]
│   │   │   │   │   ├── types.py  [改]
│   │   │   │   │   ├── api_client.py  [改]
│   │   │   │   │   ├── api_server_client.py  [改]
│   │   │   │   │   ├── middleware/
│   │   │   │   │   │   ├── factory.py  [改]
│   │   │   │   │   │   └── middleware.py  [改]
│   │   │   │   │   └── filesystem/
│   │   │   │   │       └── file_capture.py  [改]
│   │   │   │   ├── attachments/
│   │   │   │   │   ├── backend.py  [改]
│   │   │   │   │   ├── middleware.py  [改]
│   │   │   │   │   └── local_inputs.py  [新] 把本轮所选附件交给本机文件工具
│   │   │   │   └── plugins/
│   │   │   │       ├── run_scope.py  [改]
│   │   │   │       └── admission/
│   │   │   │           └── tools.py  [改]
│   │   │   ├── interfaces/
│   │   │   │   ├── langgraph/
│   │   │   │   │   ├── app.py  [改]
│   │   │   │   │   ├── auth.py  [改]
│   │   │   │   │   ├── lifespan.py  [改]
│   │   │   │   │   ├── run_requests.py  [改]
│   │   │   │   │   ├── approval_resume.py  [改] 从原中断及执行 ID 继续
│   │   │   │   │   ├── thread_execution_contract.py  [改]
│   │   │   │   │   └── routes/
│   │   │   │   │       ├── permission_profile.py  [改]
│   │   │   │   │       ├── workspace_runtime.py  [改]
│   │   │   │   │       └── permission_rules.py  [新] 项目规则的私有控制端点
│   │   │   │   └── api/
│   │   │   │       └── app_factory.py  [改]
│   │   │   └── modules/
│   │   │       ├── workspaces/
│   │   │       │   ├── internal_routes.py  [改]
│   │   │       │   ├── models.py  [改]
│   │   │       │   ├── schemas.py  [改]
│   │   │       │   ├── service.py  [改]
│   │   │       │   ├── crud.py  [改]
│   │   │       │   ├── enums.py  [改]
│   │   │       │   └── filesystem/
│   │   │       │       └── path_policy.py  [改] 保留目录绑定所需的路径规则
│   │   │       └── common/
│   │   │           └── exceptions.py  [改]
│   │   ├── pyproject.toml  [改]
│   │   ├── agent.env.example  [改]
│   │   ├── uv.lock  [生]
│   │   ├── scripts/
│   │   │   ├── export_approval_contract.py  [改]
│   │   │   ├── export_presentation_contracts.py  [改]
│   │   │   └── generate_runner_contracts.py  [新] 复用后端已有 Pydantic 模型生成流程
│   │   ├── tests/
│   │   │   ├── agent/
│   │   │   │   ├── test_application_permission_profile.py  [改]
│   │   │   │   ├── test_approval_grants.py  [改]
│   │   │   │   ├── test_approval_reviewer.py  [改]
│   │   │   │   ├── test_effective_run_context.py  [改] 换档和恢复沿用各自轮次
│   │   │   │   ├── test_dynamic_plugin_approval.py  [改] 用户工具规则与工程 MCP 调用
│   │   │   │   ├── test_approval_gate.py  [改] 重复批准与结果待确认
│   │   │   │   ├── test_approval_policy.py  [新] 承接旧 Phase 4 用例中有效的策略行为
│   │   │   │   ├── test_permission_rules.py  [新] 显式规则、规则时效与撤销
│   │   │   │   └── test_web_approval.py  [改] 内置 Web 的真实目标与放行次数
│   │   │   ├── integration/
│   │   │   │   ├── agent/
│   │   │   │   │   ├── test_approval_execution_flow.py  [改]
│   │   │   │   │   ├── test_permission_profile_restart.py  [改]
│   │   │   │   │   ├── test_file_change_roundtrip.py  [改]
│   │   │   │   │   └── test_native_execution_roundtrip.py  [新] Agent 与真实 runner 的往返
│   │   │   │   └── workspaces/
│   │   │   │       ├── test_workspace_runtime_binding.py  [改]
│   │   │   │       └── test_workspace_migrations.py  [改] 空库单 head，远程表消失
│   │   │   └── live/
│   │   │       ├── test_permission_reviewer.py  [改]
│   │   │       ├── test_chat_attachments.py  [改]
│   │   │       └── test_file_change_capture.py  [改]
│   │   ├── docs/
│   │   │   ├── agent.md  [改]
│   │   │   └── api.md  [改]
│   │   ├── AGENTS.md  [改]
│   │   ├── schema/
│   │   │   └── runner-contract.schema.json  [生] 运行已构建 runner 的 --print-contract 导出
│   │   └── migrations/
│   │       └── versions/
│   │           ├── 0005_create_knowledge_records.py  [改] 重接远程专用迁移后的 revision
│   │           ├── 0007_create_chat_attachments.py  [改] 重接 revision，保留聊天附件
│   │           ├── 0008_unify_workspace_identity.py  [改] 仅保留生效的项目、绑定及共享标识
│   │           ├── 0010_knowledge_revision_model.py  [改] 重接知识库 revision
│   │           └── e5d4966e2ece_knowledge_canonical_and_generation_.py  [改] 连接保留的上一知识库 revision
│   └── desktop/
│       ├── src/
│       │   ├── features/
│       │   │   ├── permissions/
│       │   │   │   ├── permission-profile-client.ts  [改]
│       │   │   │   ├── permission-profile-contract.ts  [改]
│       │   │   │   ├── hooks/
│       │   │   │   │   ├── use-application-permission-profile.ts  [改]
│       │   │   │   │   └── __tests__/
│       │   │   │   │       └── use-application-permission-profile.test.tsx  [改] 并发窗口与首次发送
│       │   │   │   ├── full-access-warning-preference.ts  [改]
│       │   │   │   └── components/
│       │   │   │       ├── permission-profile-selector.tsx  [改] 图标、四字、三个选项
│       │   │   │       ├── full-access-warning-dialog.tsx  [改] 主动开启完全访问时确认一次
│       │   │   │       ├── permission-settings.tsx  [新] 默认档位、项目规则管理
│       │   │   │       └── __tests__/
│       │   │   │           ├── permission-profile-selector.test.tsx  [改]
│       │   │   │           └── full-access-warning-dialog.test.tsx  [改]
│       │   │   ├── chat/
│       │   │   │   ├── MyAssistant.tsx  [改]
│       │   │   │   ├── composer-run-config.ts  [改]
│       │   │   │   ├── approval-contract.ts  [改]
│       │   │   │   ├── components/
│       │   │   │   │   ├── approval-presentation.tsx  [改]
│       │   │   │   │   └── chat-header.tsx  [改]
│       │   │   │   ├── tool-artifact-contract.ts  [改] 展示本机执行结果
│       │   │   │   └── generated/
│       │   │   │       ├── approval-contract.ts  [生] 审批及档位契约
│       │   │   │       ├── presentation-contract.ts  [生] 动作与错误展示类型
│       │   │   │       └── presentation-contract.schema.json  [生] 展示契约的类型源导出结果
│       │   │   └── workspaces/
│       │   │       ├── workspace-runtime-client.ts  [改]
│       │   │       ├── workspace-runtime-contract.ts  [改]
│       │   │       ├── workspace-send-gate.ts  [改]
│       │   │       ├── hooks/
│       │   │       │   └── use-workspace-execution-readiness.ts  [改]
│       │   │       └── components/
│       │   │           ├── workspace-preflight-bar.tsx  [改]
│       │   │           └── workspace-recovery-action.tsx  [改]
│       │   └── components/
│       │       └── assistant-ui/
│       │           └── elements/
│       │               ├── composer.tsx  [改]
│       │               └── approval-card.tsx  [改]
│       ├── src-tauri/
│       │   ├── Cargo.toml  [改]
│       │   ├── build.rs  [改]
│       │   ├── tauri.conf.json  [改]
│       │   ├── capabilities/
│       │   │   └── default.json  [改]
│       │   ├── Cargo.lock  [生]
│       │   ├── src/
│       │   │   ├── lib.rs  [改]
│       │   │   ├── backend/
│       │   │   │   └── agent/
│       │   │   │       ├── launcher.rs  [改]
│       │   │   │       ├── lifecycle.rs  [改]
│       │   │   │       └── client.rs  [改]
│       │   │   ├── permission_profile/
│       │   │   │   ├── commands.rs  [改]
│       │   │   │   ├── client.rs  [改]
│       │   │   │   └── types.rs  [改]
│       │   │   ├── workspace/
│       │   │   │   └── client.rs  [改]
│       │   │   └── execution/
│       │   │       ├── mod.rs  [新]
│       │   │       ├── launcher.rs  [新] 启动和回收 runner 及私有管道
│       │   │       └── binding.rs  [新] 以版本校验真实项目根，仅传给 runner
│       │   ├── crates/
│       │   │   └── execution-runner/
│       │   │       ├── Cargo.toml  [新]
│       │   │       ├── src/
│       │   │       │   ├── main.rs  [新] 服务、文件 helper、MXC helper、契约导出入口
│       │   │       │   ├── server.rs  [新] 用同一类型发布 tools/list 与结构化结果
│       │   │       │   ├── session.rs  [新] 会话句柄、执行生命周期与查询
│       │   │       │   ├── windows.rs  [新] 严格 MXC 与无沙箱启动分支
│       │   │       │   ├── filesystem.rs  [新] 按有效策略读写真实文件
│       │   │       │   ├── network.rs  [新] 受管代理及运行中的目的地审批
│       │   │       │   ├── process.rs  [新] 管道、终端输入、退出码与停止
│       │   │       │   ├── lib.rs  [新] 供同一程序与集成测试使用的模块入口
│       │   │       │   ├── protocol.rs  [新] MCP 工具的输入、输出和执行事件类型
│       │   │       │   ├── receipts.rs  [新] 按 executionId 持久登记实际派发与结果
│       │   │       │   └── command_policy.rs  [新] 按固定 Codex 命令解析及判定源码接入
│       │   │       ├── tests/
│       │   │       │   ├── filesystem.rs  [新]
│       │   │       │   ├── network.rs  [新]
│       │   │       │   ├── process_lifecycle.rs  [新]
│       │   │       │   ├── command_policy.rs  [新] 与固定提交中的 Windows 命令判定对照
│       │   │       │   └── protocol.rs  [新] MCP 契约、状态恢复与执行去重
│       │   │       └── upstream/
│       │   │           ├── LICENSE  [新] 随固定 Codex 源码保留许可证
│       │   │           └── NOTICE  [新] 保留上游版权与改编说明
│       │   ├── tests/
│       │   │   ├── permission_profile_commands.rs  [改]
│       │   │   ├── minimal_ipc_surface.rs  [改]
│       │   │   └── native_execution_lifecycle.rs  [新] 私有绑定、启动失败与退出清理
│       │   ├── AGENTS.md  [改]
│       │   ├── gen/
│       │   │   └── schemas/
│       │   │       ├── acl-manifests.json  [生] Tauri 命令清单
│       │   │       ├── capabilities.json  [生] Tauri 能力清单
│       │   │       ├── desktop-schema.json  [生] 桌面 schema
│       │   │       └── windows-schema.json  [生] Windows schema
│       │   └── permissions/
│       │       └── autogenerated/  [生] 由 build.rs 生成每个命令的权限文件
│       ├── scripts/
│       │   ├── build-execution-runner.mjs  [新] 按 Windows target triple 交付 sidecar
│       │   ├── native-permissions.mjs  [新] 驱动实际 WebView 与随包交付的 runner
│       │   └── native-agent-http.mjs  [改] 移除现有桌面传输夹具中的远程状态
│       ├── package.json  [改]
│       ├── playwright.config.ts  [改]
│       ├── tests/
│       │   ├── e2e/
│       │   │   ├── permission-profile.spec.ts  [改]
│       │   │   ├── approval-presentation.spec.ts  [改]
│       │   │   ├── workspace-preflight.spec.ts  [改]
│       │   │   └── local-execution.spec.ts  [新]
│       │   └── native/
│       │       └── README.md  [改] 原生套件的实际入口、条件与取证方法
│       ├── docs/
│       │   ├── architecture.md  [改]
│       │   ├── frontend-engineering.md  [改]
│       │   └── tauri-engineering.md  [改]
│       └── AGENTS.md  [改]
├── docs/
│   ├── architecture/
│   │   ├── adr/
│   │   │   ├── 0021-local-execution-and-permission-profiles.md  [新]
│   │   │   ├── README.md  [改]
│   │   │   ├── 0006-use-an-application-global-permission-profile.md  [改]
│   │   │   ├── 0009-enforce-project-bound-thread-metadata.md  [改]
│   │   │   ├── 0012-gate-model-tools-with-action-bound-permits.md  [改]
│   │   │   └── 0016-use-local-chat-attachments.md  [改]
│   │   ├── overview.md  [改]
│   │   ├── target-architecture.md  [改]
│   │   └── target-api-server.md  [改]
│   ├── development/
│   │   ├── setup.md  [改]
│   │   └── testing.md  [改]
│   ├── README.md  [改]
│   ├── status.md  [改]
│   └── CHANGELOG.md  [改]
├── AGENTS.md  [改]
└── scripts/
    ├── check-docs.ps1  [改]
    └── tests/
        └── check-docs.ps1  [改]
~~~

### 5.2 代码说明书

下表是目标接口的代码说明。现有入口继续用本仓库的名字，新符号在对应实现任务中建立。MCP 字段使用小驼峰，Rust 和 Python 通过序列化别名与之对应。runner 发布一份 Rust 类型生成的 JSON Schema，Python 使用生成模型。三档配置和聊天审批的权威类型在 Agent，TypeScript 使用仓库已有导出流程。

| 谁调用谁 | 文件与目标签名 | 输入、结果和失败归属 |
| --- | --- | --- |
| 发送区 → Tauri → Agent | `permission_profile/service.py` 的 `set_thread_profile(thread_id, profile, expected_revision) -> ThreadPermissionSelection`，沿用 `ApplicationPermissionProfileService.update` 更新应用默认值 | 私有 `GET/PUT /application/permission-profile/threads/{thread_id}`。尚无对话选择时自身 revision 为 0，新建时带 0，后续带已读版本。版本冲突返回 409 和刷新入口。UI 以服务端返回值勾选 |
| 新运行 → Agent Store/checkpoint | `permission_profile/service.py` 的 `resolve_for_run(thread_id, logical_run_id, binding) -> EffectiveRunContext`，类型在 `runtime/run_context.py` | 按对话选择、应用默认、内置默认解析，冻结档位、规则版本、项目和绑定版本。恢复以原 `logicalRunId` 取同一快照，旧开发 schema 不参与 |
| Agent → runner → Tauri | `runner_client.py` 的 `open_session(binding, run) -> SessionHandle`，`execution/binding.rs` 对照 `workspace-display` | 私有 MCP 传项目 ID、绑定版本和运行身份。Tauri 验证目录后经私有管道回答 runner。Agent 只得到不透明句柄，已重新绑定返回绑定冲突 |
| Agent → 原生命令判定 | `runner_client.py` 的 `prepare(request) -> PreparedExecution`，Rust 在 `command_policy.rs`、`windows.rs` 实现 | 输入句柄、稳定的 `executionId`、动作、工作目录和申请范围。返回直接执行、询问、必须人工或拒绝，以及实际执行范围。此步不启动命令。保留上游对已授权沙箱外执行的区分 |
| Agent → 用户或审核模型 | `approvals/policy.py` 的 `PermissionPolicy.evaluate`，`approvals/rules.py` 的 `match_rule(action, snapshot)`，`approvals/gate.py` 的 `ExecutionGate.dispatch` | 项目规则按绑定和真实操作匹配。动作批准、`request_permissions` 的 `turn/session` 和用户主动保存的项目规则各有生命周期。`session` 在此指对话。用户明确设为询问的工具进人工分支，即便处于完全访问 |
| 获准动作 → Windows | `runner_client.py` 的 `execute(execution_id, grant) -> ExecutionUpdate`，`windows.rs` 接 Codex，`filesystem.rs` 与 `process.rs` 分别处理文件和进程 | MXC 源码入口为 `codex_mxc_sandbox::is_available`、`create_command_args`、`run_main`。helper 分发先于 MCP 服务启动。完全访问按上游的无沙箱分支执行，系统拒绝和普通退出码分别返回。 [MXC 公共接口](https://github.com/openai/codex/blob/9a8b299471fb645d2c2b6d6191d465bdfe4642e3/codex-rs/mxc-sandbox/src/lib.rs) |
| 运行中代理 → Agent → 同一请求 | `network.rs` 发出 `networkApprovalRequired`，`resolve_network(execution_id, request_id, decision) -> ExecutionUpdate` | 带协议、主机、端口、原因和执行 ID。审批卡恢复时回答原请求，代理按决定继续连接或拒绝。只批准一个目的地时，其他目的地仍按其自己的规则匹配 |
| UI 停止或重新连接 → Agent → runner | `get_execution(execution_id, after) -> ExecutionUpdate`、`write_stdin(execution_id, data)`、`cancel(execution_id)`、`close_session(handle)`，`receipts.rs` 持有原生派发回执 | `executionId` 复用 `attempt_key(ActionIdentity)` 的 64 个十六进制字符的摘要。runner 在自身持久回执中以此为唯一键。进程已退出可回读状态，已派发但无法证实结果则标为 `unknown`。工程软件沿用 Connector 回执 |
| 权限设置 → Agent | `routes/permission_rules.py`，`GET/POST /application/permission-rules/workspaces/{workspace_id}`、`DELETE /application/permission-rules/workspaces/{workspace_id}/{rule_id}` | Tauri 代理窄 IPC 给设置界面。列出、保存、撤销具体用户规则，绑定版本或规则版本冲突时刷新。不会因此新增档位 |

以下是同一条本机命令在等待联网时的 `get_execution` 返回示例。审批卡用 `requestId` 回答此次连接，运行恢复使用 `executionId` 查原进程和结果。示例对应目标契约，最终字段从 `protocol.rs` 生成。

~~~json
{
  "executionId": "d68bebc5bb6842f4f5e59af9a80e80fa43d72be841e71a993e29cc4dde228a81",
  "cursor": 2,
  "state": "waiting",
  "event": {
    "type": "networkApprovalRequired",
    "requestId": "61bf2eda-18ab-4432-8e41-22ec880fcb9d",
    "protocol": "https",
    "host": "example.org",
    "port": 443
  }
}
~~~

`command_policy.rs` 直接采用固定版本 Codex 的命令解析、规则匹配和无匹配判定。上游 `ExecPolicyManager` 为 `pub(crate)`，本项目在 Rust 适配层引入需要的源码片段、保留出处及许可，结合公开的 `codex_execpolicy::Policy` 使用。实现任务以固定上游测试向量对照审批结果和实际运行范围。 [命令策略和可见性](https://github.com/openai/codex/blob/9a8b299471fb645d2c2b6d6191d465bdfe4642e3/codex-rs/core/src/exec_policy.rs#L288) · [公开规则接口](https://github.com/openai/codex/blob/9a8b299471fb645d2c2b6d6191d465bdfe4642e3/codex-rs/execpolicy/src/lib.rs)

## 6. 删除清单

`删` 表示实施时直接移除整个条目。`删其中` 表示从共享文件移除指定行为和所有调用方。开发库以新结构新建。旧应用设置、Thread、checkpoint、未完成审批、旧 grants 和远程草稿不迁移、不兼容读取。新版保存的对话和审批仍应可以在重启后恢复。

| 标记 | 位置 | 要删除什么 |
| --- | --- | --- |
| 删 | `apps/backend/src/agent/workspace/sandbox/`、`apps/backend/templates/workspace/` | 整个 E2B SDK 适配、模板构建和 manifest、实例发现、generation 保存、owner lock、租约、暂停、重连、回收及 reconciler |
| 删 | `apps/backend/src/agent/workspace/filesystem/{sync,helper,manifest}.py`、`apps/backend/src/agent/workspace/{workspace_draft,recovery,timing}.py`、`apps/backend/src/agent/attachments/sandbox_inputs.py` | 远程目录装载、复制、清单对比、回传、草稿恢复、远程计时与附件上传。附件产品能力接第 5 节的本机输入 |
| 删其中 | `apps/backend/src/agent/{workspace,graphs,middleware,approvals,runtime}/`、`apps/backend/src/interfaces/langgraph/`、`apps/desktop/src-tauri/src/backend/agent/` | 移除函数调用和公开字段中的沙箱 ID、generation、模板、`sandbox_network_mode`、档位到 online/offline 的校验、旧存储命名空间、旧授权反序列化及远程恢复分支。清除 `/workspace-runtime/reconcile`、changeset 恢复/导出/放弃以及桌面启动回调。新版只读取本机执行记录 |
| 删 | `apps/backend/scripts/migrate_approval_store.py`、`apps/backend/tests/agent/test_approval_store_migration.py` | 旧审批存储迁移及迁移测试。不给开发会话建立转换器、占位 provider 或旧协议适配 |
| 删 | `apps/backend/src/modules/workspaces/sync_schemas.py`、`apps/backend/src/modules/workspaces/filesystem/{snapshot,blob_store,limits,task_overlay,task_expiry,changeset,apply_journal,write_lock}.py` | 移除仅用于远程快照、工作副本、分块传输、回写及回写加锁的实现 |
| 删其中 | `apps/backend/src/modules/workspaces/{internal_routes,models,service,crud,enums,schemas}.py`、`apps/backend/src/modules/workspaces/filesystem/path_policy.py` | 删除 Workspace 的 snapshot/entry、task/overlay/stage、run lease、changeset/change、apply journal/step 的表、路由、校验、清理与冲突提示。保留绑定、目录选择、项目列表、重新绑定和附件、知识库各自的数据 |
| 删并重接 | `apps/backend/migrations/versions/` 下的 `0003_create_workspace_sync_records.py`、`0004_allow_pre_snapshot_abort.py`、`0006_create_workspace_tasks.py`、`0009_allow_workspace_task_draft_abandon.py`、`0011_bind_task_overlay_stage_lease.py` | 删除远程专用迁移。`0008_unify_workspace_identity.py` 移除远程表操作，保留项目与绑定身份。将 `0005`、`0007`、`0010`、`e5d4966e2ece` 的 `down_revision` 分别接至 `0002`、`0005`、`0008`、`0010` 对应的完整 revision ID，从空开发库验证到单一 head，附件、知识库及绑定可正常建立 |
| 删其中 | `apps/backend/{pyproject.toml,uv.lock,agent.env.example}`、`apps/backend/tests/agent/test_dependency_baseline.py` 及消费相应配置的启动、构建和测试脚本 | 两个包 `e2b`、`langchain-e2b`，仅为其设置的 uv 覆盖项、`E2B_API_KEY`、`AGENT_SERVER_TEMPLATE_MANIFEST`、`TASK_SANDBOX_RETENTION_POLICY_JSON`、`RUN_E2B_*`、`REQUIRE_E2B_BETA_PAUSE`、`live_e2b*` 标记和远程模板相关配置。保留产品直接使用的 Deep Agents 依赖，再重新生成锁文件 |
| 删 | `apps/backend/tests/agent/` 下的 `test_e2b_*.py`、`test_sandbox_{owner_lock,retention_policy,template}.py`、`test_task_sandbox_reconciler.py`、`test_workspace_sandbox_{discovery,lifecycle,repository}.py`、`test_workspace_workspace_{helper,manifest,sync}.py`、`test_workspace_{draft_reference,runtime_recovery_service,runtime_timing,execution_fixture}.py`、`test_attachment_sandbox_inputs.py` | 远程 SDK 契约、实例和锁、保留策略、远程文件及附件夹具测试。新的本机测试在第 5 节列出 |
| 删 | `apps/backend/tests/live/test_e2b_*.py`、`apps/backend/tests/live/test_task_sandbox_{lifecycle,template}.py`、`apps/backend/tests/support/sandbox.py`、`apps/backend/tests/integration/agent/test_workspace_runtime_recovery.py` | 删除真实 E2B 的申请与恢复、在线 generation、权限门、沙箱与项目执行套件，以及仅供旧实例的夹具和恢复测试 |
| 删 | `apps/backend/tests/integration/workspaces/` 下的 `test_workspace_{apply_recovery,changeset_*,run_leases,sealed_draft_commit,snapshot_*,sync_models,task_*,tasks}.py`，以及 `apps/backend/tests/unit/workspaces/` 下的 `test_{apply_journal,blob_store,sync_schemas,workspace_changeset,workspace_limits,workspace_snapshot,workspace_task_overlay,workspace_write_lock}.py` | 删除远程工作副本同步、远端任务暂存和回写服务测试。项目目录、隐藏/重新绑定、附件和知识库测试继续检验各自功能 |
| 删 | `apps/backend/tests/fixtures/{workspace_execution*,start_workspace_execution_e2e.ps1}`、`apps/desktop/tests/e2e/{workspace-execution.spec.ts,workspace-execution-tauri-checklist.md,permission-profile-phase5-tauri-checklist.md}` | 删除旧远程恢复测试、服务及检查单。仍有价值的绑定、四字交互和开启完全访问场景转入本机套件 |
| 合并后删 | `apps/backend/tests/agent/test_approval_policy_phase4.py`、`apps/desktop/tests/e2e/{permission-profile-phase4-tauri-checklist,approval-phase6-tauri-checklist}.md` | 将仍有效的行为与断言转入新版策略测试、当前桌面测试和原生验收说明，删除旧阶段文件。其他现行工程和测试文档按实施计划任务 11 逐项核对 |
| 删其中 | `apps/backend/tests/fixtures/{workspace_preflight*,start_workspace_preflight_e2e.ps1,phase6_approval_agent.py,tool_activity_cases.py}`、`apps/backend/tests/support/{workspace_runtime_stack,plugin_system_probe,web_tools_hermetic_guard}.py`、`apps/backend/tests/integration/agent/test_workspace_runtime_control_api.py`、`apps/backend/tests/agent/test_{official_api_compatibility,phase4_interface_characterization,phase5_interface_characterization}.py`、`apps/desktop/tests/e2e/`、`apps/desktop/playwright.config.ts` 及引用同一远程夹具的用例 | 移除共享夹具的 E2B 客户端、联网旧档位、旧恢复路由和断言。包括审批、文件变更、Web、插件、工程软件及旧 Tauri 检查单里的远程场景。改用本机测试服务后，项目绑定、预检、工具调用和真实审核模型仍可独立验证 |
| 删 | `docs/architecture/adr/{0004-use-project-scoped-e2b-sandboxes,0005-use-workspace-snapshots-and-changesets,0010-use-bounded-workspace-sync-and-offline-e2b-runs,0015-use-thread-scoped-execution-environments}.md` | 从生效文档与必备文档清单移除这四项远程决策，项目绑定和新版对话恢复的适用语义纳入新 ADR。旧记录通过 Git 历史查阅 |

退役完成的判据是安装、启动、建对话、审批、执行和测试收集均不需要远程凭据，实际依赖图和生成的契约里也没有远程 SDK、类型或错误码。即使机器上留有旧环境变量，程序也不读取它。旧 E2B 的资料只在本删除说明或 Git 历史中作为背景。

## 7. 本机端到端验收

保留本机 E2E。浏览器测试能证明菜单、四字标签和审批卡正确。真实桌面测试要从 WebView 发起请求，经过 Agent 和 runner，并从 Windows 文件、进程或目标服务器读回结果。两类结果分开记录。以下是实现后要运行的验收，本次 spec 修改不代表这些场景已经通过。

准备一个真实临时项目、两个位于**所有可写根和获准临时目录之外**的目标目录，以及两个可观察请求的非回环网络目标。允许和拒绝要在落盘内容、请求计数、进程状态上可判定。用确定性的模型/审核应答验证路由，再单独用真实审核模型和已连接的工程软件取证。

| 验收流程 | 通过条件 |
| --- | --- |
| 同一沙箱，两种审批人 | 同一项目、同一命令分别从两档发起。启动记录中的后端均为 MXC，文件及网络策略一致。项目内编辑、编译直接成功，不弹卡也不调用审核器。项目外同一写入在「请求批准」交给用户，在「帮我批准」交给审核器 |
| 真实文件与子进程 | 文件工具、PowerShell 和它启动的子进程分别写入同一组目标。项目内结果实时可见。未授权时项目外目标未变。批准指定目标后只有获准范围写入，另一个目录仍需批准。检查上游受保护元数据、目录联接及等价路径的实际访问结果 |
| 真实网络 | 两档都用受管代理。未授权时，目标服务器未收到请求。分别验证允许与拒绝、批准一个主机和端口后另一个目标仍需申请，以及忽略代理的直接非回环连接被 Windows 拒绝。同时记录本机回环可达的情况。完全访问可直接访问同一台测试服务器 |
| 自动审核及授权时限 | 覆盖允许、拒绝、明确要求人工、审核服务错误。准许执行一次，拒绝或故障没有副作用，人工分支只有一张卡。对「一次」「本轮」「本对话」「保存规则」逐一跨越其时限或撤销，核对后续实际操作。扩大授权时按新增范围重新判断 |
| 完全访问的实际边界 | 在菜单中先取消再开启。成功后直接写入项目外普通文件、运行普通命令、联网，记录三者均未请求批准。核对启动令牌与桌面进程权限一致，对 Windows ACL 明确拒绝当前进程读取的测试文件返回系统错误。用户设为禁止的工具不调用，设为询问的工具只问一次。以无副作用的策略测试覆盖上游 `Forbidden` 分支 |
| 启动和执行失败 | 在可用 Windows 上以已打包 runner 启动真实 MXC 进程。分别模拟探测不可用、策略创建失败和普通子进程非零退出，核对错误归属及没有其他后端参与。此前已明确选择的完全访问能在 MXC 不可用时独立运行 |
| 停止、重启与重复提交 | 停止长命令后核对受管子进程退出。两窗口同时决定、刷新待批卡和重启恢复当前版对话，实际写入最多一次。若执行后响应丢失，读回原结果或显示「结果待确认」。运行中换档只影响下一轮 |
| 用户界面及真实工具 | 普通发送区一图标加四字，单行仅图标且有无障碍名称。菜单恰好三项，键盘可选择和取消，刷新和重启不重复确认。在一次性工程上让已连接的工具读取并写入，按该工具的明确设置走审批，在工程软件中读回变化 |
| 远程退役 | 从空开发库建到单一 Alembic head，检查表结构没有远程实体。清洁安装在没有 E2B 配置时完成首轮、审批、写入、联网、停止和重启。核对旧路由消失，依赖锁、构建产物、测试收集和生成契约没有旧 provider、标记、错误码和兼容读取器 |

| 工作目录 | 实施后的验证入口 | 证据 |
| --- | --- | --- |
| `apps/backend` | `uv lock --check`、在空测试库运行 `uv run --frozen alembic upgrade head`、`uv run --frozen python -m pytest -q` | 新建 schema、依赖、规则、审批恢复及 Agent 调用本机 runner |
| `apps/desktop/src-tauri` | `cargo fmt --all -- --check`、`cargo clippy --workspace --all-targets -- -D warnings`、`cargo test --workspace` | 策略翻译、进程启动、文件及网络效果、退出清理 |
| `apps/desktop` | `pnpm run check:approval-contracts`、`pnpm run typecheck`、`pnpm test`、`pnpm run lint`、`pnpm run format:check`、`pnpm run build`、`pnpm run test:e2e` | 前后端类型一致、组件与浏览器交互、打包 |
| `apps/desktop` | 新增 `pnpm run test:native:permissions`，在支持 MXC 的 Windows 上启动已打包的桌面和 runner | 由真实发送区触发，观测系统执行与批准/拒绝前后的效果 |
| `apps/backend` 和工程软件 | `uv run --frozen python -m pytest -q tests/live/test_permission_reviewer.py`，另跑真实 Connector 的读写往返 | 单列真实审核模型及工程软件结果，记录实际运行、跳过原因或失败 |

实施时，沙箱选择、文件与网络策略翻译、完全访问和命令判定以第 2 节固定源码为准。第 3 节的进程连接、单人主机的三档界面和项目级工具规则是 OpenDesign 对这些行为的接入方式。
