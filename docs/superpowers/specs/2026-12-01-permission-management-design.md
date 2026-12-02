# OpenDesign 三档权限与 Windows 本地沙箱设计

OpenDesign 在单人 Windows 主机上直接使用真实项目目录。**请求批准**和**帮我批准**使用同一套从 Codex 源码移入本仓的项目可写策略，受限执行后端固定为 **Microsoft MXC**。两档的区别是由谁批准例外。**完全访问**使用本项目内置的 Windows 无沙箱执行路径，普通文件操作、命令和联网直接执行。

本文规定本机文件、命令、联网和工具调用的通用权限。「项目」指用户选择的工作目录。权限配置中只有三个档位，无账号、角色、工作地点或后端选择器。旧开发会话、存储和远程工作副本不作兼容。

## 1. 三个选择如何生效

| 发送区档名 | 契约值 | Windows 执行策略 | 联网、写项目外文件等例外 |
| --- | --- | --- | --- |
| 请求批准 | `ask_user` | `PermissionProfile::workspace_write()`，`AskForApproval::OnRequest`，MXC，`ApprovalsReviewer::User` | 超出已有授权时，向用户展示目标和用途，由用户允许或拒绝 |
| 帮我批准 | `auto_review` | 与上一档使用同一个 `workspace_write()`、`OnRequest`、MXC 和受管代理，`ApprovalsReviewer::AutoReview` | 对同一份申请，按本机自动审核路由决定。用户明确设为「每次询问」的工具仍交给用户 |
| 完全访问 | `full_access` | `PermissionProfile::Disabled`，`AskForApproval::Never`，`SandboxType::None` | 普通操作直接执行。Windows 自身权限和用户明确设置的工具规则照常生效 |

共用沙箱指共用同一个后端、项目目录和有效基线。本机 runner 按命令启动受限进程，切换审批人无需复制项目或放宽网络。

例如，在项目里生成报告，前两档都直接写入磁盘。把报告复制到项目外指定文件夹时，「请求批准」问你，「帮我批准」审核这次复制，「完全访问」直接复制。若 Windows 本身拒绝写入，则显示系统错误。下载依赖同理，前两档处理未授权的网络目标，完全访问直接联网。

新安装默认「请求批准」。应用保存一份新对话默认值，各窗口共用。发送区可以给当前对话选择其他档位，新对话首轮发送即采用草稿中的选择。Agent 在每轮开始时冻结档位、项目绑定版本和有效规则，已启动的进程、等待中的审批与本轮恢复沿用该决定。用户换档在下一轮生效，也可以先停止当前运行。

## 2. 把 Codex 的权限源码搬入 OpenDesign

首次实施时，将 Codex 中实际负责权限判定、Windows 沙箱、完全访问和受管联网的 Rust 实现连同必要的内部模块及测试用例，**直接复制到 OpenDesign 的 `apps/desktop/src-tauri/crates/execution-runner/src/`**。这些文件和其他业务源码一起提交、审查、编译和发布。以后要修改命令规则或沙箱行为，直接改本仓的文件和测试。Codex 的后续发布不会改变已交付的 OpenDesign。 [Codex 源码出处](https://github.com/openai/codex)

### 2.1 从哪些文件搬到哪里

来源列相对于 Codex 的 `codex-rs/`，落点列相对于本仓 `execution-runner/src/`。按实际调用关系复制实现，补齐它依赖的内部类型、函数和测试输入。移入后使用本地 `crate::` 模块路径。源文件名供首次搬运和以后查阅。

| 要搬的实现 | Codex 源码位置 | OpenDesign 落点和接入方式 |
| --- | --- | --- |
| 三档底层类型和授权范围 | `utils/approval-presets/src/lib.rs`、`protocol/src/{models,permissions,protocol,config_types,request_permissions}.rs` | `permissions.rs` 拥有项目可写、无沙箱、审批人、文件/网络增量及本轮/对话授权类型。OpenDesign 现有三档稳定值映射到这些本地类型 |
| 命令规则和审批决定 | `core/src/exec_policy.rs`、`execpolicy/src/lib.rs` 导出的 `execpolicy-rules/src/`、`shell-command/src/`、`core/src/tools/{approvals,orchestrator}.rs` 的相关分支 | `command_policy.rs` 和 `command_policy/{rules,shell,approval}.rs` 搬入实际 argv 解析、规则匹配、无匹配决策及扩大权限的判定。Agent 继续通过现有审核模型或 LangGraph 中断取得决定 |
| Windows 沙箱和完全访问 | `sandboxing/src/manager.rs` 的执行选择与直接启动分支、`core/src/{exec,spawn}.rs` 的子进程启动、`mxc-sandbox/src/{lib,availability,native,policy,transport,windows}.rs` | `windows.rs` 拥有 `WindowsMxc` 和 `None` 两条执行路径。`mxc/` 拥有探测、策略翻译、helper 传输和原生创建。`process.rs` 与 `filesystem.rs` 在选定的路径上执行 |
| Windows 共用的路径与环境处理 | `utils/{absolute-path,path-uri}/`、`windows-sandbox-rs/src/{environment_transport,deny_read_resolver,path_normalization}.rs` 中实际用到的实现 | `mxc/{paths,environment_transport}.rs` 及其本地调用方处理路径、拒绝项和子进程环境。只搬 MXC 使用的共用函数，仍只交付一种受限后端 |
| 受管代理和目的地审批 | `network-proxy/src/`、`network-policy-types/src/`、`core/src/tools/network_approval.rs` | `network_proxy/` 搬入实际代理监听、HTTP/CONNECT、SOCKS5、域名和网络规则判定。`network_proxy/mod.rs` 把协议、主机、端口及原请求交给本机审批流程 |
| 行为用例与来源声明 | `mxc-sandbox/src/{policy_tests,transport_tests}.rs`、`core/src/{exec_policy_tests,tools/network_approval_tests}.rs`、代理的目的地与连接用例、Codex 根目录的 `LICENSE` 与 `NOTICE` | 用例和输入保存在本地模块及 `execution-runner/tests/`。原始许可证和声明放在 `execution-runner/licenses/codex/` 并作为安装包资源分发，改动过的复制文件标明本项目的修改。 [LICENSE](https://github.com/openai/codex/blob/main/LICENSE) · [NOTICE](https://github.com/openai/codex/blob/main/NOTICE) |

构建、测试和运行均使用本仓这份源码。移入代码保留原始版权和适用的第三方声明，后续修复直接提交到 OpenDesign，是否采纳 Codex 后续改动由项目自行决定。实施中清除对应的外部 crate 引用、指向外部 checkout 的 `path`、Git 子模块或构建时下载。`mxc-sdk` 是 **Microsoft** 提供的 MXC V1 SDK，Windows 提供 PSEC/BaseContainer 能力。这是本项目自行管理的第三方依赖和系统接口。OpenDesign 自己的 `Cargo.lock` 记录实际第三方依赖的解析结果，不引用 Codex 的提交或锁文件。 [Microsoft MXC](https://github.com/microsoft/mxc)

### 2.2 本地代码负责哪些执行行为

| 执行环节 | 本项目的行为 |
| --- | --- |
| 选定沙箱 | 两个受限档都直接选择 `WindowsMxc`。`crate::mxc::is_available` 经 `mxc_sdk::v1::probe(None)` 检查 PSEC/BaseContainer，再由真实策略的进程创建确认可执行。失败时报告 MXC 错误并保留档位 |
| 文件与进程 | 把生效的权限、策略工作目录、代理上下文和真实 argv 交给本机 helper。项目和获准临时目录可写。项目外读取按有效读取范围执行，项目元数据与目录联接按移入的文件策略处理。文件工具和 Shell 子进程共用这套范围 |
| 网络 | 受管模式下，MXC 约束直接非回环出站，本机代理按协议、主机和端口匹配目的地。`allow_local_binding = true` 支持本机 IPv4/IPv6 双向回环。公网访问单独按当前档位批准 |
| 审批与扩大权限 | 本地规则返回直接执行、需要批准、必须人工或拒绝。审核只涵盖实际申请的权限，扩大范围需按新申请决定。命令非零退出、Windows 拒绝访问或 MXC 启动失败，各自返回原错误 |
| 完全访问 | `Disabled + Never` 选择 `None`，用桌面进程现有 Windows 令牌、文件 ACL 和系统网络直接执行。普通操作不再确认，也不自动提权。对未命中显式命令规则的调用，移入的规则将已识别危险命令与 `Never` 的组合判为 `Forbidden`，直接返回原因。用户明确设置的工具规则依然生效 |

runner 通过自己的 `--mxc-helper` 入口启动受限进程。原先由 Codex 可执行文件分发的 helper 改由 runner 自身分发，所需私有目录由 OpenDesign 传入。移除对 `CODEX_HOME` 和用户 `.codex` 目录的查找。用户无需安装或配置 Codex。管道或 ConPTY 传递输入输出，MXC 在恢复挂起的子进程前将它加入关闭时终止的 Job，前台命令结束或取消时回收后代。

### 2.3 Skills 和 MCP 如何使用已有权限

Codex 会读取选中的 `SKILL.md`，将正文加入模型上下文。技能的启停、能否隐式调用以及声明的 MCP 依赖属于发现和选择。处理缺少的依赖时，Codex 仍检查对应服务能否启用。选中技能本身不会给命令、文件或网络新增授权。在 OpenDesign，读取技能走已有 `/skills/` 挂载。它随后发起的命令或工具调用，与直接发起同一操作共用权限入口。 [Codex 技能说明](https://developers.openai.com/codex/skills/) · [读取技能正文](https://github.com/openai/codex/blob/main/codex-rs/ext/skills/src/host_prompt.rs) · [MCP 依赖处理](https://github.com/openai/codex/blob/main/codex-rs/core/src/mcp_skill_dependencies.rs)

Codex 在工具列表和调用入口过滤禁用项。对普通 MCP 服务，单个工具的设置优先于服务默认值，未配置时采用 `auto`。工具注解用于判定是否要批。在普通完全访问路径，`Never + Disabled` 会跳过已启用工具的调用确认，包括设为 `prompt` 的工具。 [工具过滤](https://github.com/openai/codex/blob/main/codex-rs/codex-mcp/src/tools.rs) · [配置优先级](https://github.com/openai/codex/blob/main/codex-rs/codex-mcp/src/server.rs) · [完全访问判定](https://github.com/openai/codex/blob/main/codex-rs/codex-mcp/src/mcp/mod.rs) · [对应源码测试](https://github.com/openai/codex/blob/main/codex-rs/core/src/mcp_tool_call_tests.rs)

OpenDesign 沿用现有工具开关和偏好。停用的工具不能调用。对可用工具，`auto` 下已识别的只读调用直接执行，其余调用在前两档分别交给用户或自动审核，完全访问直接派发。`prompt` 每次问用户，`writes` 对未标为只读的操作问用户。用户亲设的询问在完全访问下也生效。同一次调用只作一次审批决定。Agent 使用工具层已解析的身份和偏好。MCP 服务自己决定它能执行什么，MXC 只约束 OpenDesign 交给本机沙箱的进程。项目权限设置只管理本机命令、目录和网络规则。 [本仓工具设置](../../../apps/backend/src/agent/plugins/configuration/model.py) · [调用时取得的工具偏好](../../../apps/backend/src/agent/plugins/admission/tools.py)

## 3. 一次操作从发送到执行

1. **取得项目。** Business API 拥有 `Workspace` 和目录绑定。Tauri 复用现有私有 `workspace-display` 接口取得目录和 `workspaceBindingVersion`，校验请求中的项目及版本，经继承的私有管道交给随应用启动的 Rust runner。Agent 通过进程专用凭据连接 runner 的标准 MCP Streamable HTTP 回环端点，仅取得执行句柄。模型和 WebView 的普通目录列表不接收绑定根路径。 [绑定响应](../../../apps/backend/src/modules/workspaces/schemas.py) · [Tauri 客户端](../../../apps/desktop/src-tauri/src/workspace/client.rs)
2. **派发实际操作。** Agent 将文件目标、命令及参数、网络目标或具体 MCP 工具与本轮关联。内置文件读取、编辑、补丁、Shell、PowerShell 及其启动的 Python 都经同一 runner。受限档由 MXC 中的文件 helper 或子进程访问真实文件。完全访问由普通本机文件操作或子进程执行。项目内写入立即可见。附件按本轮已选择的内容提供给本机执行，界面从真实工作树取得文件变更。MCP 调用由 Agent 将决定交给既有工具客户端，服务在自己的连接中执行。
3. **确定是否要批。** 所有待派发的工具调用先应用用户的明确设置。已停用或明确禁止的操作直接拒绝。工具偏好按第 2.3 节处理。runner 调用本仓的 `command_policy` 对实际程序及参数作命令判定，Agent 根据返回的决定和所需权限路由审批。项目内普通操作直接执行。前两档写项目外文件时，申请中列出实际文件或目录及读写范围，获准后把增量合入这次执行的 MXC 策略。代理按已批准的目标放行。内置 Web 工具在发出请求前按实际服务或目的地应用本档联网规则，模型和已连接服务的传输沿用各自的连接配置。
4. **落实批准。** 「请求批准」通过现有 LangGraph interrupt/resume 等待用户。「帮我批准」沿用现有独立审核模型调用，按移入的审批判定处理同一申请。允许即派发，明确拒绝或审核故障就结束本次尝试并说明原因。本地判定返回人工路由或用户明确指定人工时只出一张卡。审核超时和明确拒绝都会终止这次尝试。独立审核调用只输出判断。沿用已有 DeepSeek Flash 审核模型不影响 Windows 执行，沙箱与完全访问均由本仓 Rust 代码执行。完全访问跳过普通文件、命令和网络的审批，用户主动设置的工具询问仍只问一次。 [现有审核模型](../../../apps/backend/src/agent/approvals/reviewer.py)
5. **决定能复用多久。** 「允许一次」绑定实际动作和执行 ID。结构化 `request_permissions` 的 `turn`、`session` 分别对应本轮和本对话，目录范围取实际批准的读写目标。代理的目的地批准与授权整个网络是不同的请求，界面说明实际扩大到的范围。只有用户主动选择「保存规则」才持久保存，按项目绑定及实际命令、目录读写或网络目标匹配，可在设置里撤销。已有进程的文件策略保持启动时的范围。遇到确需在沙箱外运行的单条命令，经本地的显式申请路径展示此次实际执行权限，批准只作用于该次调用，对话档位不变。
6. **恢复与停止。** 本机文件和命令的审批与派发共用稳定的执行 ID。运行中的代理请求能回传给 Agent，审批结果返回对应请求及进程，后续请求按自身范围匹配。刷新、重复提交、并发窗口或重启可查询原请求及结果。可确认尚未执行时才重新派发，已写入或结果未知时先回读，避免写两次。停止运行取消待批动作和所属进程。MXC 不可用时，仅需该沙箱的操作报错。普通对话和用户主动选择的完全访问均可独立使用。

## 4. 权限 UI

| 位置 | 用户看到的内容 | 行为 |
| --- | --- | --- |
| 普通发送区 | 一个图标，加当前档名四个字 | 点击打开「操作权限」，三个单选项，当前项有勾。按钮没有额外文字 |
| 单行发送区 | 只显示同一个档位图标 | 悬停和读屏能获知档名。支持键盘选择与焦点回归 |
| 三项说明 | 「修改项目外文件或联网前询问你。」「帮你审核需要批准的操作。」「直接使用本机文件、命令和网络。」 | 顺序对应请求批准、帮我批准、完全访问 |
| 开启完全访问 | 「开启完全访问？」正文「允许使用这台电脑上的文件、运行命令并访问网络。」按钮「取消」「开启」 | 主动从其他档进入时确认一次。取消保留原档，保存成功才显示新档。发送、刷新、重启和已生效档位不再确认 |
| 审批卡和设置 | 「将报告写入项目外的文件夹」或「访问 example.org」，配「拒绝」「允许一次」按钮 | 实际支持的本轮、对话和保存范围放入次级入口。「每次询问」只允许对当前调用作决定。设置中可选新对话默认值，查看和移除该项目已保存的命令、目录或网络规则 |

界面使用「项目」「文件」「命令」「网络」「工具」等普通用词。MXC、Guardian、E2B、执行 ID 和后端错误码只用于技术文档或诊断。

## 5. 实施代码树与接口说明

### 5.1 按文件执行的代码树

树内只列需要改动的项目文件。`改` 表示在原处修改，`新` 表示新增实现，`复制` 表示从原项目复制到本仓并在本仓维护，`生` 表示由类型源或构建工具生成。整项移除和共享文件中要摘除的内容在第 6 节。各目录的工作顺序、测试和提交见[完整实施计划](../plans/2026-12-02-windows-permission-management.md)。

~~~text
OpenDesign/
├── apps/
│   ├── backend/
│   │   ├── docs/
│   │   │   ├── agent.md  [改]
│   │   │   └── api.md  [改]
│   │   ├── migrations/
│   │   │   └── versions/
│   │   │       ├── 0001_create_projects_and_workspace_bindings.py  [改]
│   │   │       ├── 0005_create_knowledge_records.py  [改]
│   │   │       ├── 0007_create_chat_attachments.py  [改]
│   │   │       ├── 0008_unify_workspace_identity.py  [改]
│   │   │       ├── 0010_knowledge_revision_model.py  [改]
│   │   │       └── e5d4966e2ece_knowledge_canonical_and_generation_.py  [改]
│   │   ├── schema/
│   │   │   └── runner-contract.schema.json  [生]
│   │   ├── scripts/
│   │   │   └── generate_runner_contracts.py  [新]
│   │   ├── src/
│   │   │   ├── agent/
│   │   │   │   ├── approvals/
│   │   │   │   │   ├── gate.py  [改]
│   │   │   │   │   ├── middleware.py  [改]
│   │   │   │   │   ├── normalizer.py  [改]
│   │   │   │   │   ├── policy.py  [改]
│   │   │   │   │   ├── presentation.py  [改]
│   │   │   │   │   ├── reviewer.py  [改]
│   │   │   │   │   ├── state.py  [改]
│   │   │   │   │   ├── state_client.py  [改]
│   │   │   │   │   └── types.py  [改]
│   │   │   │   ├── attachments/
│   │   │   │   │   └── middleware.py  [改]
│   │   │   │   ├── execution/
│   │   │   │   │   ├── __init__.py  [新]
│   │   │   │   │   ├── approval.py  [新] 网络审批与原请求关联
│   │   │   │   │   ├── attachments.py  [新] 本轮附件原件
│   │   │   │   │   ├── backend.py  [新] 本机文件与命令接入 Deep Agents
│   │   │   │   │   ├── contracts_generated.py  [生]
│   │   │   │   │   ├── runner_client.py  [新] 私有 MCP 客户端
│   │   │   │   │   └── session.py  [新] 运行会话、进程事件和回执
│   │   │   │   ├── graphs/
│   │   │   │   │   ├── backend/
│   │   │   │   │   │   └── factory.py  [改]
│   │   │   │   │   ├── assembly.py  [改]
│   │   │   │   │   ├── composition.py  [改]
│   │   │   │   │   ├── main.py  [改]
│   │   │   │   │   └── plugin_subagent.py  [改]
│   │   │   │   ├── middleware/
│   │   │   │   │   ├── file_change.py  [改]
│   │   │   │   │   └── user_input.py  [改]
│   │   │   │   ├── permission_profile/
│   │   │   │   │   ├── composition.py  [改]
│   │   │   │   │   ├── repository.py  [改]
│   │   │   │   │   ├── rules.py  [新] 命令、目录和网络规则
│   │   │   │   │   ├── service.py  [改] 应用默认值、对话选择和冻结运行
│   │   │   │   │   └── types.py  [改]
│   │   │   │   ├── plugins/
│   │   │   │   │   └── run_scope.py  [改]
│   │   │   │   ├── runtime/
│   │   │   │   │   ├── run_config.py  [改]
│   │   │   │   │   └── run_context.py  [改]
│   │   │   │   ├── tools/
│   │   │   │   │   └── request_permissions.py  [新]
│   │   │   │   └── workspace/
│   │   │   │       ├── middleware/
│   │   │   │       │   ├── factory.py  [改]
│   │   │   │       │   └── middleware.py  [改]
│   │   │   │       ├── api_client.py  [改]
│   │   │   │       ├── api_server_client.py  [改]
│   │   │   │       ├── environment.py  [改]
│   │   │   │       ├── http_client.py  [改]
│   │   │   │       └── types.py  [改]
│   │   │   ├── interfaces/
│   │   │   │   ├── api/
│   │   │   │   │   ├── internal/
│   │   │   │   │   │   └── v1/
│   │   │   │   │   │       └── __init__.py  [改]
│   │   │   │   │   └── app_factory.py  [改]
│   │   │   │   └── langgraph/
│   │   │   │       ├── routes/
│   │   │   │       │   ├── permission_profile.py  [改]
│   │   │   │       │   ├── permission_rules.py  [新]
│   │   │   │       │   └── workspace_runtime.py  [改]
│   │   │   │       ├── app.py  [改]
│   │   │   │       ├── approval_resume.py  [改]
│   │   │   │       ├── auth.py  [改]
│   │   │   │       └── lifespan.py  [改]
│   │   │   └── modules/
│   │   │       ├── common/
│   │   │       │   └── exceptions.py  [改]
│   │   │       └── workspaces/
│   │   │           ├── filesystem/
│   │   │           │   └── path_policy.py  [改]
│   │   │           ├── crud.py  [改]
│   │   │           ├── enums.py  [改]
│   │   │           ├── internal_routes.py  [改]
│   │   │           ├── models.py  [改]
│   │   │           ├── schemas.py  [改]
│   │   │           └── service.py  [改]
│   │   ├── tests/
│   │   │   ├── agent/
│   │   │   │   ├── test_agent_export.py  [改]
│   │   │   │   ├── test_approval_action_normalizer.py  [改]
│   │   │   │   ├── test_approval_grants.py  [改]
│   │   │   │   ├── test_approval_hitl.py  [改]
│   │   │   │   ├── test_approval_interrupt_contract.py  [改]
│   │   │   │   ├── test_approval_middleware.py  [改]
│   │   │   │   ├── test_approval_presentation.py  [改]
│   │   │   │   ├── test_approval_resume_boundary.py  [改]
│   │   │   │   ├── test_dependency_baseline.py  [改]
│   │   │   │   ├── test_dynamic_plugin_approval.py  [改]
│   │   │   │   ├── test_effective_run_context.py  [改]
│   │   │   │   ├── test_file_change_artifact.py  [改]
│   │   │   │   ├── test_graph_factory_access_context.py  [改]
│   │   │   │   ├── test_inspection_graph_startup.py  [改]
│   │   │   │   ├── test_knowledge_subagent_fixture.py  [改]
│   │   │   │   ├── test_legacy_backend_removed.py  [改]
│   │   │   │   ├── test_native_permission_policy.py  [新]
│   │   │   │   ├── test_official_api_compatibility.py  [改]
│   │   │   │   ├── test_params.py  [改]
│   │   │   │   ├── test_phase4_interface_characterization.py  [改]
│   │   │   │   ├── test_run_activity.py  [改]
│   │   │   │   ├── test_run_config.py  [改]
│   │   │   │   ├── test_subagent_concurrency.py  [改]
│   │   │   │   ├── test_web_approval.py  [改]
│   │   │   │   ├── test_web_tool_lifespan.py  [改]
│   │   │   │   ├── test_web_tools.py  [改]
│   │   │   │   ├── test_workspace_http_client_lifespan.py  [改]
│   │   │   │   ├── test_workspace_runtime_clients.py  [改]
│   │   │   │   ├── test_workspace_runtime_environment.py  [改]
│   │   │   │   ├── test_workspace_runtime_http_pool.py  [改]
│   │   │   │   ├── test_workspace_runtime_resolver.py  [改]
│   │   │   │   ├── test_workspace_runtime_types.py  [改]
│   │   │   │   └── test_workspace_session_middleware.py  [改]
│   │   │   ├── fixtures/
│   │   │   │   ├── knowledge_publication_server.py  [改]
│   │   │   │   ├── native_permissions_agent.py  [新]
│   │   │   │   ├── start_workspace_preflight_e2e.ps1  [改]
│   │   │   │   ├── subagent_concurrency_server.py  [改]
│   │   │   │   ├── tool_activity_cases.py  [改]
│   │   │   │   ├── web_tools_agent.py  [新]
│   │   │   │   ├── workspace_preflight_control_api.py  [改]
│   │   │   │   └── workspace_preflight_http_app.py  [改]
│   │   │   ├── integration/
│   │   │   │   ├── agent/
│   │   │   │   │   ├── test_approval_execution_flow.py  [改]
│   │   │   │   │   ├── test_collaboration_approval.py  [改]
│   │   │   │   │   ├── test_native_execution_roundtrip.py  [新]
│   │   │   │   │   ├── test_permission_profile_restart.py  [改]
│   │   │   │   │   ├── test_plugin_runtime_discovery.py  [改]
│   │   │   │   │   ├── test_plugin_task_end.py  [改]
│   │   │   │   │   ├── test_web_tools_roundtrip.py  [改]
│   │   │   │   │   ├── test_workspace_runtime_control_api.py  [改]
│   │   │   │   │   └── test_workspace_thread_authorization.py  [改]
│   │   │   │   ├── knowledge/
│   │   │   │   │   └── test_knowledge_migrations.py  [改]
│   │   │   │   └── workspaces/
│   │   │   │       ├── test_workspace_intents.py  [改]
│   │   │   │       ├── test_workspace_migrations.py  [改]
│   │   │   │       ├── test_workspace_relink.py  [改]
│   │   │   │       ├── test_workspace_runtime_binding.py  [改]
│   │   │   │       ├── test_workspace_security.py  [改]
│   │   │   │       └── test_workspaces_api.py  [改]
│   │   │   ├── live/
│   │   │   │   └── test_chat_attachments.py  [改]
│   │   │   ├── support/
│   │   │   │   ├── agent_server_process.py  [改]
│   │   │   │   ├── plugin_system_probe.py  [改]
│   │   │   │   ├── web_tools_hermetic_guard.py  [改]
│   │   │   │   ├── with_native_permission_database.py  [新]
│   │   │   │   └── workspace_runtime_stack.py  [改]
│   │   │   ├── unit/
│   │   │   │   └── workspaces/
│   │   │   │       ├── test_schemas.py  [改]
│   │   │   │       └── test_workspace_service.py  [改]
│   │   │   └── conftest.py  [改]
│   │   ├── AGENTS.md  [改]
│   │   ├── agent.env.example  [改]
│   │   ├── pyproject.toml  [改]
│   │   └── uv.lock  [生]
│   └── desktop/
│       ├── docs/
│       │   ├── architecture.md  [改]
│       │   ├── design-system.md  [改]
│       │   ├── frontend-engineering.md  [改]
│       │   └── tauri-engineering.md  [改]
│       ├── scripts/
│       │   ├── build-execution-runner.mjs  [新]
│       │   ├── native-agent-http.mjs  [改]
│       │   └── native-permissions.mjs  [新] 安装版真机验收
│       ├── src/
│       │   ├── components/
│       │   │   ├── __tests__/
│       │   │   │   └── app-sidebar.test.tsx  [改]
│       │   │   └── assistant-ui/
│       │   │       └── elements/
│       │   │           └── __tests__/
│       │   │               └── tool-fallback.aui.test.tsx  [改]
│       │   ├── features/
│       │   │   ├── chat/
│       │   │   │   ├── __tests__/
│       │   │   │   │   └── tool-artifact-contract.test.ts  [改]
│       │   │   │   ├── components/
│       │   │   │   │   ├── __tests__/
│       │   │   │   │   │   └── chat-header.test.tsx  [改]
│       │   │   │   │   ├── approval-presentation.tsx  [改]
│       │   │   │   │   └── chat-header.tsx  [改]
│       │   │   │   ├── generated/
│       │   │   │   │   ├── presentation-contract.schema.json  [生]
│       │   │   │   │   └── presentation-contract.ts  [生]
│       │   │   │   ├── threads/
│       │   │   │   │   └── thread-list-adapter.ts  [改]
│       │   │   │   ├── MyAssistant.tsx  [改]
│       │   │   │   └── tool-artifact-contract.ts  [改]
│       │   │   ├── permissions/
│       │   │   │   ├── components/
│       │   │   │   │   ├── __tests__/
│       │   │   │   │   │   ├── full-access-warning-dialog.test.tsx  [改]
│       │   │   │   │   │   └── permission-profile-selector.test.tsx  [改]
│       │   │   │   │   ├── full-access-warning-dialog.tsx  [改]
│       │   │   │   │   ├── permission-profile-selector.tsx  [改]
│       │   │   │   │   └── permission-settings.tsx  [新] 默认档位和已保存规则管理
│       │   │   │   ├── permission-profile-client.ts  [改]
│       │   │   │   ├── permission-profile-contract.ts  [改]
│       │   │   │   └── permission-rules-client.ts  [新]
│       │   │   └── workspaces/
│       │   │       ├── __tests__/
│       │   │       │   ├── workspace-runtime-client.test.ts  [改]
│       │   │       │   ├── workspace-runtime-contract.test.ts  [改]
│       │   │       │   ├── workspace-send-gate.test.ts  [改]
│       │   │       │   ├── workspace-thread-projection.test.ts  [改]
│       │   │       │   └── workspaces-client.test.ts  [改]
│       │   │       ├── components/
│       │   │       │   └── __tests__/
│       │   │       │       ├── create-workspace-dialog.test.tsx  [改]
│       │   │       │       ├── workspace-group-header.test.tsx  [改]
│       │   │       │       ├── workspace-picker.test.tsx  [改]
│       │   │       │       ├── workspace-preflight-bar.test.tsx  [改]
│       │   │       │       └── workspace-thread-tree.test.tsx  [改]
│       │   │       ├── hooks/
│       │   │       │   ├── __tests__/
│       │   │       │   │   ├── use-workspace-catalog.test.tsx  [改]
│       │   │       │   │   └── use-workspace-execution-readiness.test.tsx  [改]
│       │   │       │   └── use-workspace-execution-readiness.ts  [改]
│       │   │       ├── runtime.ts  [改]
│       │   │       ├── workspace-contract.ts  [改]
│       │   │       ├── workspace-runtime-client.ts  [改]
│       │   │       ├── workspace-runtime-contract.ts  [改]
│       │   │       └── workspace-send-gate.ts  [改]
│       │   └── lib/
│       │       └── backend/
│       │           └── lifecycle/
│       │               └── __tests__/
│       │                   └── api-server-contract.test.ts  [改]
│       ├── src-tauri/
│       │   ├── capabilities/
│       │   │   └── default.json  [改]
│       │   ├── crates/
│       │   │   └── execution-runner/
│       │   │       ├── licenses/
│       │   │       │   └── codex/
│       │   │       │       ├── LICENSE  [新]
│       │   │       │       └── NOTICE  [新]
│       │   │       ├── src/
│       │   │       │   ├── command_policy/
│       │   │       │   │   ├── rules/
│       │   │       │   │   │   ├── absolute_path.rs  [复制]
│       │   │       │   │   │   ├── decision.rs  [复制]
│       │   │       │   │   │   ├── error.rs  [复制]
│       │   │       │   │   │   ├── executable_name.rs  [复制]
│       │   │       │   │   │   ├── policy.rs  [复制]
│       │   │       │   │   │   └── rule.rs  [复制]
│       │   │       │   │   ├── shell/
│       │   │       │   │   │   ├── fixtures/
│       │   │       │   │   │   │   └── powershell_lowering.json  [复制]
│       │   │       │   │   │   ├── powershell_tree_sitter.rs  [复制]
│       │   │       │   │   │   ├── powershell_tree_sitter_tests.rs  [复制]
│       │   │       │   │   │   └── windows_dangerous_commands.rs  [复制]
│       │   │       │   │   ├── rules.rs  [复制]
│       │   │       │   │   └── shell.rs  [复制]
│       │   │       │   ├── mxc/
│       │   │       │   │   ├── availability.rs  [复制]
│       │   │       │   │   ├── cmd_script.rs  [复制]
│       │   │       │   │   ├── cmd_script_tests.rs  [复制]
│       │   │       │   │   ├── environment_transport.rs  [复制]
│       │   │       │   │   ├── environment_transport_tests.rs  [复制]
│       │   │       │   │   ├── mod.rs  [复制]
│       │   │       │   │   ├── native.rs  [复制]
│       │   │       │   │   ├── policy.rs  [复制]
│       │   │       │   │   ├── transport.rs  [复制]
│       │   │       │   │   └── windows.rs  [复制]
│       │   │       │   ├── network_proxy/
│       │   │       │   │   ├── domain_matcher.rs  [新]
│       │   │       │   │   ├── http_proxy.rs  [新]
│       │   │       │   │   ├── mod.rs  [新]
│       │   │       │   │   └── socks5.rs  [新]
│       │   │       │   ├── process/
│       │   │       │   │   └── job.rs  [新]
│       │   │       │   ├── command_policy.rs  [新]
│       │   │       │   ├── filesystem.rs  [新]
│       │   │       │   ├── lib.rs  [新]
│       │   │       │   ├── main.rs  [新]
│       │   │       │   ├── process.rs  [新] MXC 和原生进程分发
│       │   │       │   ├── protocol.rs  [新] 执行器权威接口类型
│       │   │       │   ├── receipts.rs  [新] 持久回执和重复派发防护
│       │   │       │   ├── server.rs  [新]
│       │   │       │   └── session.rs  [新] 准备、审批范围、执行和取消
│       │   │       ├── tests/
│       │   │       │   ├── command_policy.rs  [新]
│       │   │       │   ├── network_proxy/mod.rs  [新]
│       │   │       │   ├── process_lifecycle.rs  [新]
│       │   │       │   └── protocol.rs  [新]
│       │   │       └── Cargo.toml  [新]
│       │   ├── gen/
│       │   │   └── schemas/
│       │   │       ├── acl-manifests.json  [生]
│       │   │       ├── capabilities.json  [生]
│       │   │       ├── desktop-schema.json  [生]
│       │   │       └── windows-schema.json  [生]
│       │   ├── permissions/
│       │   │   └── autogenerated/
│       │   │       ├── get_thread_permission_profile.toml  [生]
│       │   │       ├── set_thread_permission_profile.toml  [生]
│       │   │       └── workspace_permission_rules.toml  [生]
│       │   ├── src/
│       │   │   ├── backend/
│       │   │   │   ├── agent/
│       │   │   │   │   ├── launcher.rs  [改]
│       │   │   │   │   ├── lifecycle.rs  [改]
│       │   │   │   │   └── types.rs  [改]
│       │   │   │   ├── api/
│       │   │   │   │   └── launcher.rs  [改]
│       │   │   │   ├── agent.rs  [改]
│       │   │   │   └── lifecycle.rs  [改]
│       │   │   ├── execution/
│       │   │   │   └── launcher.rs  [新] 随包执行器和私有目录解析
│       │   │   ├── permission_profile/
│       │   │   │   ├── client.rs  [改]
│       │   │   │   ├── commands.rs  [改]
│       │   │   │   ├── mod.rs  [改]
│       │   │   │   └── types.rs  [改]
│       │   │   ├── workspace/
│       │   │   │   └── mod.rs  [改]
│       │   │   ├── execution.rs  [新]
│       │   │   └── lib.rs  [改]
│       │   ├── tests/
│       │   │   └── minimal_ipc_surface.rs  [改]
│       │   ├── Cargo.lock  [生]
│       │   ├── Cargo.toml  [改]
│       │   ├── build.rs  [改]
│       │   └── tauri.conf.json  [改]
│       ├── tests/
│       │   ├── e2e/
│       │   │   ├── dlubal-rfem-plugin-tauri-checklist.md  [改]
│       │   │   ├── official-assistant-ui-tauri-checklist.md  [改]
│       │   │   ├── permission-profile.spec.ts  [改]
│       │   │   └── tool-activity-tauri-checklist.md  [改]
│       │   └── native/
│       │       └── README.md  [改]
│       └── package.json  [改]
├── docs/
│   ├── architecture/
│   │   ├── adr/
│   │   │   ├── 0006-use-an-application-global-permission-profile.md  [改]
│   │   │   ├── 0009-enforce-project-bound-thread-metadata.md  [改]
│   │   │   ├── 0012-gate-model-tools-with-action-bound-permits.md  [改]
│   │   │   ├── 0016-use-local-chat-attachments.md  [改]
│   │   │   ├── 0021-local-execution-and-permission-profiles.md  [新]
│   │   │   └── README.md  [改]
│   │   ├── overview.md  [改]
│   │   ├── target-api-server.md  [改]
│   │   └── target-architecture.md  [改]
│   ├── development/
│   │   ├── setup.md  [改]
│   │   └── testing.md  [改]
│   ├── superpowers/
│   │   └── plans/
│   │       └── 2026-12-02-windows-permission-management.md  [改]
│   ├── CHANGELOG.md  [改]
│   ├── README.md  [改]
│   └── status.md  [改]
├── scripts/
│   ├── tests/
│   │   └── check-docs.ps1  [改]
│   └── check-docs.ps1  [改]
└── .gitignore  [改]
~~~

### 5.2 代码说明书

下表列出实现的接口和状态所有者。MCP 字段使用小驼峰，Rust 和 Python 通过序列化别名与之对应。runner 发布一份 Rust 类型生成的 JSON Schema，Python 使用生成模型。三档配置和聊天审批的权威类型在 Agent，TypeScript 使用仓库已有导出流程。

| 谁调用谁 | 文件与签名 | 输入、结果和失败归属 |
| --- | --- | --- |
| 发送区 → Tauri → Agent | `permission_profile/service.py` 的 `set_thread_profile(thread_id, profile, expected_revision) -> ThreadPermissionSelection`，沿用 `ApplicationPermissionProfileService.update` 更新应用默认值 | 私有 `GET/PUT /application/permission-profile/threads/{thread_id}`。尚无对话选择时自身 revision 为 0，新建时带 0，后续带已读版本。版本冲突返回 409 和刷新入口。UI 以服务端返回值勾选 |
| 新运行 → Agent Store/checkpoint | `permission_profile/service.py` 的 `resolve_for_run(thread_id, logical_run_id, binding) -> RunPermissionSnapshot`，类型在 `runtime/run_context.py` | 按对话选择、应用默认、内置默认解析，冻结档位、规则版本、项目和绑定版本。恢复以原 `logicalRunId` 取同一快照，旧开发 schema 不参与 |
| Agent → runner → Tauri | `runner_client.py` 的 `open_session(request) -> SessionHandle`，`execution/launcher.rs` 对照 `workspace-display` | 私有 MCP 传项目 ID、绑定版本和运行身份。Tauri 验证目录后经私有管道回答 runner。Agent 只得到不透明句柄，已重新绑定返回绑定冲突 |
| Agent → 原生命令判定 | `runner_client.py` 的 `prepare(request) -> PreparedExecution`，Rust 在 `command_policy.rs`、`windows.rs` 实现 | 输入句柄、稳定的 `executionId`、动作、工作目录和申请范围。返回直接执行、询问、必须人工或拒绝，以及实际执行范围。此步不启动命令 |
| Agent → 用户或审核模型 | `approvals/policy.py` 的 `PermissionPolicy.evaluate`，`permission_profile/rules.py` 的 `match_rule(action, snapshot)`，`approvals/gate.py` 的 `ExecutionGate.dispatch` | 项目规则按绑定和真实操作匹配。动作批准、`request_permissions` 的 `turn/session` 和用户主动保存的项目规则各有生命周期。`session` 在此指对话。用户明确设为询问的工具进人工分支，即便处于完全访问 |
| 获准动作 → Windows | `runner_client.py` 的 `execute(StartExecution) -> ExecutionUpdate`，`windows.rs` 选择本机分支，`filesystem.rs` 与 `process.rs` 分别处理文件和进程 | 受限分支调用本地 `crate::mxc::{is_available,create_command_args,run_main}`，runner 先分发自己的 helper 再启动 MCP 服务。完全访问使用直接启动分支，系统拒绝与普通退出码分别返回 |
| 运行中代理 → Agent → 同一请求 | `network_proxy/mod.rs` 发出 `networkApprovalRequired`，`resolve_network(execution_id, request_id, decision) -> ExecutionUpdate` | 带协议、主机、端口、原因和执行 ID。审批卡恢复时回答原请求，代理按决定继续连接或拒绝。只批准一个目的地时，其他目的地仍按其自己的规则匹配 |
| UI 停止或重新连接 → Agent → runner | `get_execution(execution_id, after) -> ExecutionUpdate`、`write_stdin(execution_id, data)`、`cancel(execution_id)`、`close_session(handle)`，`receipts.rs` 持有原生派发回执 | `executionId` 复用 `attempt_key(ActionIdentity)` 的 64 个十六进制字符的摘要。runner 在自身持久回执中以此为唯一键。进程已退出可回读状态，已派发但无法证实结果则标为 `unknown` |
| 权限设置 → Agent | `routes/permission_rules.py`，`GET/POST /application/permission-rules/workspaces/{workspace_id}`、`DELETE /application/permission-rules/workspaces/{workspace_id}/{rule_id}` | Tauri 代理窄 IPC 给设置界面。列出、保存、撤销本项目的命令、目录和网络规则。绑定或规则版本冲突时刷新 |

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

`command_policy.rs` 调用本仓 `command_policy::rules` 与 `command_policy::shell` 的规则匹配和解析实现。`network_proxy/mod.rs` 按协议、主机及端口匹配授权，`session.rs` 持有当前运行的待批连接，`process.rs` 将代理地址交给沙箱。接口、实现和回归用例在本仓维护。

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
| 合并后删 | `apps/backend/tests/agent/test_approval_policy_phase4.py`、`apps/desktop/tests/e2e/{permission-profile-phase4-tauri-checklist,approval-phase6-tauri-checklist}.md` | 将仍有效的行为与断言转入新版策略测试、当前桌面测试和原生验收说明，删除旧阶段文件。其他现行开发和测试文档按实施计划任务 11 逐项核对 |
| 删其中 | `apps/backend/tests/fixtures/{workspace_preflight*,start_workspace_preflight_e2e.ps1,phase6_approval_agent.py,tool_activity_cases.py}`、`apps/backend/tests/support/{workspace_runtime_stack,plugin_system_probe,web_tools_hermetic_guard}.py`、`apps/backend/tests/integration/agent/test_workspace_runtime_control_api.py`、`apps/backend/tests/agent/test_{official_api_compatibility,phase4_interface_characterization,phase5_interface_characterization}.py`、`apps/desktop/tests/e2e/`、`apps/desktop/playwright.config.ts` 及引用同一远程夹具的用例 | 移除共享夹具的 E2B 客户端、联网旧档位、旧恢复路由和断言。共享用例与旧检查单中只清除与远程执行相关的前置、字段和断言，其余由原功能继续使用 |
| 删其中 | 第 5.1 节的 `tool-artifact-contract.ts` 及其测试、`tool-fallback.aui.test.tsx`、`chat-header.test.tsx` 和 `workspace-runtime-contract.test.ts` | 清除旧 `sandboxGeneration` 和 `SANDBOX_SESSION_LOST`、`SANDBOX_CLEANUP_REQUIRED`、`SANDBOX_RECOVERY_REQUIRED`。重新导出展示契约，文件变更和普通错误继续按现行行为覆盖 |
| 删 | `docs/architecture/adr/{0004-use-project-scoped-e2b-sandboxes,0005-use-workspace-snapshots-and-changesets,0010-use-bounded-workspace-sync-and-offline-e2b-runs,0015-use-thread-scoped-execution-environments}.md` | 从生效文档与必备文档清单移除这四项远程决策，项目绑定和新版对话恢复的适用语义纳入新 ADR。旧记录通过 Git 历史查阅 |

退役完成的判据是安装、启动、建对话、审批、执行和测试收集均不需要远程凭据，实际依赖图和生成的契约里也没有远程 SDK、类型或错误码。即使机器上留有旧环境变量，程序也不读取它。旧 E2B 的资料只在本删除说明或 Git 历史中作为背景。

## 7. 本机端到端验收

保留本机 E2E。浏览器测试能证明菜单、四字标签和审批卡正确。真实桌面测试要从 WebView 发起请求，经过 Agent 和 runner，并从 Windows 文件、进程或目标服务器读回结果。两类结果分开记录。实际结果见[当前状态](../../status.md#windows-本机三档权限)及[本机验证](../../../apps/desktop/tests/native/README.md)。

在当前开发用的 Windows 主机上构建并安装 OpenDesign，从实际发送区验收。准备一个真实临时项目、两个位于**所有可写根和获准临时目录之外**的目标目录，以及两个可观察请求的非回环网络目标。允许和拒绝要在落盘内容、请求计数、进程状态上可判定。用确定性的应答验证路由，再用已配置的真实审核模型确认一次本机操作的决定。

| 验收流程 | 通过条件 |
| --- | --- |
| 同一沙箱，两种审批人 | 同一项目、同一命令分别从两档发起。启动记录中的后端均为 MXC，文件及网络策略一致。项目内编辑、编译直接成功，不弹卡也不调用审核器。项目外同一写入在「请求批准」交给用户，在「帮我批准」交给审核器 |
| 真实文件与子进程 | 文件工具、PowerShell 和它启动的子进程分别写入同一组目标。项目内结果实时可见。未授权时项目外目标未变。批准指定目标后只有获准范围写入，另一个目录仍需批准。检查内置策略中的受保护元数据、目录联接及等价路径的实际访问结果 |
| 真实网络 | 两档都用受管代理。未授权时，目标服务器未收到请求。分别验证允许与拒绝、批准一个主机和端口后另一个目标仍需申请，以及忽略代理的直接非回环连接被 Windows 拒绝。同时记录本机回环可达的情况。完全访问可直接访问同一台测试服务器 |
| 自动审核及授权时限 | 覆盖允许、拒绝、明确要求人工、审核服务错误。准许执行一次，拒绝或故障没有副作用，人工分支只有一张卡。对「一次」「本轮」「本对话」「保存规则」逐一跨越其时限或撤销，核对后续实际操作。扩大授权时按新增范围重新判断 |
| 完全访问的实际边界 | 在菜单中先取消再开启。成功后直接写入项目外普通文件、运行普通命令、联网，记录三者均未请求批准。核对启动令牌与桌面进程权限一致，对 Windows ACL 明确拒绝当前进程读取的测试文件返回系统错误。以无副作用的策略测试覆盖本地命令判定的 `Forbidden` 分支 |
| 启动和执行失败 | 在当前主机启动随包 runner 的真实 MXC 进程，分别观察正常执行和普通命令的非零退出。探测与策略创建的错误分类由 runner 单元测试覆盖。用户选择完全访问时直接使用普通 Windows 令牌 |
| 停止、重启与重复提交 | 停止长命令后核对受管子进程退出。两窗口同时决定、刷新待批卡和重启恢复当前版对话，实际写入最多一次。若执行后响应丢失，读回原结果或显示「结果待确认」。运行中换档只影响下一轮 |
| 发送区和文件回读 | 普通发送区一图标加四字，单行仅图标且有无障碍名称。菜单恰好三项，键盘可选择和取消，刷新和重启不重复确认。在发送区选择文件，让工具生成副本，直接核对项目目录中的内容 |
| 远程退役 | 从空开发库建到单一 Alembic head，检查表结构没有远程实体。在当前主机用新版完成首轮、审批、写入、联网、停止和重启。核对旧路由消失，依赖锁、构建产物、测试收集和生成契约没有旧 provider、标记、错误码和兼容读取器 |

| 工作目录 | 实施后的验证入口 | 证据 |
| --- | --- | --- |
| `apps/backend` | `uv lock --check`、在空测试库运行 `uv run --frozen alembic upgrade head`、`uv run --frozen python -m pytest -q` | 新建 schema、依赖、规则、审批恢复及 Agent 调用本机 runner |
| `apps/desktop/src-tauri` | `cargo build --locked -p execution-runner`、`cargo fmt --all -- --check`、`cargo clippy --workspace --all-targets -- -D warnings`、`cargo test --workspace --locked` | 策略翻译、进程启动、文件及网络效果、退出清理 |
| `apps/desktop` | `pnpm run check:approval-contracts`、`pnpm run typecheck`、`pnpm test`、`pnpm run lint`、`pnpm run format:check`、`pnpm run build`、`pnpm run test:e2e` | 前后端类型一致、组件与浏览器交互、打包 |
| `apps/desktop` | 新增 `pnpm run test:native:permissions`，在当前 Windows 主机启动已打包的 OpenDesign 和随包 runner | 由真实发送区触发，观测系统执行与批准/拒绝前后的效果 |
| `apps/backend` | `uv run --frozen pytest -q tests/agent/test_dynamic_plugin_approval.py`。真实审核另在 PowerShell 设置 `$env:RUN_PERMISSION_REVIEWER_LIVE_TESTS = '1'`，运行 `uv run --frozen pytest -q tests/live/test_permission_reviewer.py` | 用现有测试工具记录询问和调用次数。独立记录审核模型测试的应答，以及桌面操作的文件或网络结果 |

沙箱选择、文件与网络策略翻译、命令判定和完全访问以本仓实现及其回归测试为准。Codex 的原文件路径用于追溯复制来源，将来是否采用其改动由 OpenDesign 自行决定。
