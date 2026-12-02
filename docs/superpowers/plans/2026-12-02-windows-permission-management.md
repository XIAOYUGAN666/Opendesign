# OpenDesign 三档权限与 Windows 本机执行实施计划

> 实施时使用 `superpowers:executing-plans`，由当前会话在 `005-desktop-agent-product` 顺序完成、自测和自审。使用下面的复选框记录实际完成项。开发、测试、清理与验收全部结束后推送同名远程分支。

**目标**　让一名 Windows 用户从真实发送区选三档权限，前两档共用 MXC，完全访问直接使用本机权限，彻底退役 E2B。

**架构**　Agent 拥有选择、审批与运行快照。Tauri 监督随包交付的 Rust runner 并私下解析项目绑定。runner 直接编译复制到 OpenDesign 仓库里的 Rust 源文件，负责命令判定、Windows 进程、MXC 沙箱和受管代理。Business API 保有项目、目录绑定和其他业务数据。

**技术栈**　Rust、Microsoft MXC V1 SDK、MCP Streamable HTTP、Tauri 2、Python/Pydantic、LangGraph interrupt/resume、React 与 assistant-ui、PostgreSQL/Alembic。Windows 原生验证和浏览器测试分别取证。

**规格与文件图**　实施前阅读 spec 第 1 至 4 节的产品行为、第 5 节逐文件代码树与接口、第 6 节删除清单以及第 7 节验收表。[权限管理 spec 与代码树](../specs/2026-12-01-permission-management-design.md)

## 安装版验证记录

安装版已用 GPT-6 Luna 完成三档权限的真实文件及联网验证。固定模型测试验证了自动拒绝、审核故障和完整应用重启后的待批恢复。可复核的入口与结果见[本机验证](../../../apps/desktop/tests/native/README.md)及[当前状态](../../status.md#windows-本机三档权限)。

## 实施约定

- 本地分支和跟踪的上游分别为 `005-desktop-agent-product`、`origin/005-desktop-agent-product`。全程使用当前工作目录和单一会话，不创建分支、worktree 或子智能体。本次交付为计划与 spec 代码树，以下实施项均待执行。
- 三档仅 `ask_user`、`auto_review`、`full_access`。单人主机，配置按应用、对话、项目和动作保存。前两档共用 `WindowsMxc`，完全访问走普通 Windows 令牌。
- 按 spec 第 2.1 节将 Codex 的实际实现、必要的内部依赖和关联测试复制到本仓，改成本地 Rust 模块。以后直接在 OpenDesign 审查、修改、编译和发布。Cargo 清单只登记本项目直接管理的 Microsoft MXC SDK 等第三方库。复制时保留许可、原始出处和修改说明。构建与运行均从本仓使用这些权限模块。
- 在当前 Windows 主机用现有配置和已安装的工具正常构建、测试 OpenDesign。实际桌面验收使用这台主机的文件、进程和网络。
- 前端日常档名固定四字。普通发送区一个图标加档名，单行仅图标。完全访问只有主动开启的一次确认，以及用户亲设规则要求的询问。本地命令规则和 Windows 系统返回的拒绝直接展示。
- 每项先加能检出旧行为的测试并观察失败，完成改动后重跑，核对预期再提交该项文件。所有复选框、示例断言和未来命令都是实施验收条件。首项开始时记录 `git status --short --branch`，各次提交前检查 `git diff --cached`。已有并行工作的修改按实际差异合并，只暂存本任务的文件或 hunks。
- 下文短路径使用表中根目录。Python 命令在 `apps/backend`，Rust 命令在 `apps/desktop/src-tauri`，pnpm 命令在 `apps/desktop`，Git 和 `scripts/check-docs.ps1` 在仓库根。明确标为新增的脚本在其所属任务交付。

| 文件根 | 要修改或新增的单元 | 主要产物 |
| --- | --- | --- |
| `apps/backend/src/agent`、`apps/backend/src/interfaces/langgraph` | `permission_profile/`、`approvals/`、`execution/`、`workspace/`、`graphs/`、`tools/`、`attachments/`、控制路由 | 对话选择、有效权限、批准、恢复与本机适配 |
| `apps/desktop/src-tauri` | `crates/execution-runner/src/` 下的 `permissions.rs`、`command_policy/`、`mxc/`、`network_proxy/` 和进程入口，`crates/execution-runner/licenses/codex/`，以及 `src/{execution,workspace,permission_profile,backend/agent}/` | Windows helper、进程、代理、文件、私有绑定和桌面监督 |
| `apps/desktop/src` | `features/permissions/`、`features/chat/`、`features/workspaces/`、`components/assistant-ui/elements/` | 三档发送区、设置、审批卡和真实执行反馈 |
| `apps/backend/src/modules/workspaces`、`apps/backend/migrations/versions` | 共享业务模块去除远程表、文件、路由和历史迁移 | 可从空库建立的本机绑定及业务数据 |
| `apps/backend/tests`、`apps/desktop/tests`、`apps/desktop/scripts`、`docs`、`scripts` | 撤旧测试服务，补充原生 Windows 验收，合并开发与测试说明 | 当前行为的一套实现、测试和文档 |

### 五个需要单独取证的情况

| 用户遇到的情况 | 实际应观察到什么 | 所属任务 |
| --- | --- | --- |
| 两个窗口同时改档，或在等待批准时又改档 | 过期写返回 409，挂起的操作使用原档位，新一轮使用新选择 | 1、6、8 |
| 项目外目标位于默认可写临时目录，或只是另一种 Windows 路径拼写 | 用真正的项目外目录验证写入，等价路径、目录联接和本机策略保护的项目元数据产生原生结果 | 3、12 |
| PowerShell 已产生输出，之后才访问网络 | 代理申请关联运行中的同一进程和请求。只放行获准目标，点击允许不会再启动一次命令 | 4、6、12 |
| 文件已写入，但响应丢失或应用重启 | 从原回执读回，无法证实时显示「结果待确认」。二次点击不重复写入 | 2、7、12 |
| 安装包缺少 runner，或机器能探测 MXC 但创建指定策略失败 | 从安装后的真实路径检查分别报告打包错误、MXC 启动错误。用户所选完全访问能独立运行 | 3、5、12 |

## 任务 1　建立对话选择和本轮快照

**文件**　`src/agent/permission_profile/{types,repository,service,composition}.py`、`src/agent/runtime/run_context.py`、`src/interfaces/langgraph/{app,run_requests,routes/permission_profile}.py`。测试在 `tests/agent/test_application_permission_profile.py`、`tests/agent/test_effective_run_context.py` 和 `tests/integration/agent/test_permission_profile_restart.py`。

**接口**　保留 `GET/PUT /application/permission-profile` 和现有 reset。新增私有 `GET/PUT /application/permission-profile/threads/{thread_id}`。`set_thread_profile(thread_id, profile, expected_revision) -> ThreadPermissionSelection` 写入确认值，`resolve_for_run(thread_id, logical_run_id, binding) -> EffectiveRunContext` 供运行和恢复共用。

- [ ] 增加 `test_thread_selection_is_independent_of_application_default` 和 `test_resume_keeps_original_profile_after_other_window_updates`。断言默认是 `ask_user`，无对话记录时自身 revision 为 0，首次写后为 1，过期写为 409。相同 `logicalRunId` 恢复原档位，新的运行读取最新选择。
- [ ] 运行 `uv run --frozen pytest -q tests/agent/test_application_permission_profile.py tests/agent/test_effective_run_context.py tests/integration/agent/test_permission_profile_restart.py`，观察现有单一全局记录不能保存两份对话选择。
- [ ] 给应用默认值和对话选择独立的存储键，沿用控制进程现有共享写锁和 expected revision 校验。首轮发送在持久化对话选择以后准入。将新版权限快照与读取它的服务一起实现，按对话、项目绑定版本和规则版本保存。任务 7 再把正式图及其消费者一起切换并摘除远程字段，避免在现行入口留下半接通的执行路径。运行中切档只作用于下一轮。
- [ ] 重跑上列测试，加入两个窗口同时以同一 revision 写入的用例，核对只成功一次。提交本项，主题 `feat: persist thread permission selections`。

任务 1 的同一测试数据库中，预先建立两个线程，并保留旧运行的 `logical_run_id`。对应的核心断言如下。

~~~python
assert saved.profile == "auto_review"
assert other_thread.profile == "ask_user"
assert stale_update.status_code == 409
assert resumed.permission_profile == "auto_review"
assert next_run.permission_profile == "full_access"
~~~

## 任务 2　定义私有 runner 契约和可回读的执行记录

**文件**　`crates/execution-runner/{Cargo.toml,src/lib.rs,src/main.rs,src/protocol.rs,src/server.rs,src/session.rs,src/receipts.rs,tests/protocol.rs}`、桌面 `Cargo.toml`，后端 `schema/runner-contract.schema.json`、`scripts/generate_runner_contracts.py` 和 `src/agent/execution/{__init__,contracts_generated,runner_client,session}.py`。

**接口**　Rust 拥有 `ExecutionRequest`、`PreparedExecution`、`ExecutionUpdate` 及 runner 私有 MCP 接口的 schema。Python 的 `NativeRunnerClient` 提供 spec 第 5.2 节同名方法。`executionId` 取现有 `attempt_key(ActionIdentity)`，每个交给 runner 的动作使用一个稳定 ID。`get_execution(execution_id, after)` 的 `after` 是事件游标。

- [ ] 在 `tests/protocol.rs` 增加 `same_execution_id_is_dispatched_once`、`lost_result_is_unknown_after_restart`。同 ID 并发提交令副作用计数为 1。已登记派发却未持久化结果时，重启查询为 `unknown`，再次 `execute` 不增加计数。`cargo test -p execution-runner --test protocol` 初始无法找到目标或契约。
- [ ] 建立 Rust workspace 成员 `execution-runner`，发布 `open_session`、`prepare`、`execute`、`get_execution`、`resolve_network`、`write_stdin`、`cancel`、`close_session`。`prepare` 返回实际权限要求且无副作用。`execute` 返回可轮询状态，等待联网时事件含 `requestId`。`get_execution` 在新控制连接也能按原 ID 读回。私有 MCP 只向 Agent 适配器暴露。
- [ ] 在 `receipts.rs` 用 runner 自己的本地 SQLite 表，以 `executionId` 唯一键，在启动程序或写文件前原子登记。执行前核对准备好的动作、绑定与批准范围，不能把旧批准应用于调整后的目标。区分 `prepared/waiting/running/succeeded/failed/rejected/cancelled/unknown`。保留实际退出码、有限输出或结果引用。`waiting` 事件的有效 JSON 及字段在 spec 代码说明书中给出。Agent Store 持有审批决定，runner 回执持有本机副作用事实。失去响应时查询原记录。
- [ ] 让 `execution-runner --print-contract` 从与 `tools/list` 相同的 Rust 类型导出 schema。权威 schema 导出到 `apps/backend/schema/runner-contract.schema.json`，分别检查 Rust 导出物与提交版本一致、Python 模型与该 schema 一致。Python 生成脚本复用附件契约已有的 `datamodel_code_generator` 工具，支持 `--check`。用 MCP 客户端检查启动握手、返回的 `structuredContent` 和执行回读。
- [ ] 运行 `cargo test -p execution-runner --test protocol`，重生导出物再运行 `uv run --frozen python scripts/generate_runner_contracts.py --check`。生成文件无差异，两次申请只产生一次派发。提交 `feat: add native execution contracts and receipts`。

## 任务 3　把命令判定、MXC 和完全访问的源码搬入 OpenDesign

**文件**　`crates/execution-runner/` 下的 `Cargo.toml`、`src/{lib,main,permissions,command_policy,windows,filesystem,process}.rs`、`src/command_policy/{rules,shell,approval}.rs`、`src/mxc/`、`src/network_proxy/{mod,proxy}.rs`、`licenses/codex/{LICENSE,NOTICE}` 和 `tests/{command_policy,filesystem,process_lifecycle}.rs`。Rust workspace 的 `Cargo.lock` 由 Cargo 更新。复制来源与文件落点逐项见 spec 第 2.1、5.1 节。

**接口**　Agent 的 `prepare` 调用本仓 `evaluate_command(argv, profile, approval, rules) -> PreparedExecution`，`execute` 调用 `launch(prepared, grant) -> RunningProcess`。私有 runner 在 `main.rs` 先分发 `--mxc-helper`，其他启动方式再进入 MCP 服务或文件 helper。

- [ ] 将 `core/src/exec_policy_tests.rs` 的 Windows 参数、PowerShell 和规则判定用例，以及 `mxc-sandbox/src/{policy_tests,transport_tests}.rs` 的策略和传输用例复制到 spec 指定位置。增加 `same_workspace_policy_for_both_reviewers`、`full_access_uses_current_windows_token`、`mxc_failure_does_not_launch_host_process`。用 `cargo test -p execution-runner --lib --test command_policy --test filesystem --test process_lifecycle` 观察接线前的失败。危险命令用例只测纯判定结果。
- [ ] 从 `protocol`、`core/src/exec_policy.rs`、`execpolicy-rules`、`shell-command` 和 `core/src/tools/{approvals,orchestrator}.rs` 复制实际用到的类型、函数和决策分支。让 `command_policy.rs` 直接调用本地 Windows 命令拆分及 `Policy::check_multiple_with_options`，保留未匹配命令处理与 `Skip` 的实际执行范围、`NeedsApproval`、`NeedsHumanApproval`、`Forbidden` 的差别。将配置来源换为当前运行的规则和快照。把原始许可及 NOTICE 纳入 `licenses/codex/`，改动的复制文件保留来源并标注本地修改。
- [ ] 复制 `mxc-sandbox` 的探测、策略、传输、Windows 启动实现，以及其依赖的路径、环境处理函数及 `ManagedNetworkSandboxContext`。该网络上下文在本地 `network_proxy/proxy.rs` 定义一次，任务 4 接入真实代理。所有 Codex 内部引用改为本仓模块，Microsoft 的 `mxc-sdk` 由本项目直接声明。用本地 `crate::mxc::{is_available,create_command_args,run_main}` 配合 runner 自己的 `--mxc-helper` 分发。OpenDesign 传入自己的私有目录，移除对 Codex 配置的读取。保留真实 argv、命令 cwd、策略 cwd、stdio 和 Job 回收语义，控制通道凭据留在控制进程内。
- [ ] 从 `sandboxing/src/manager.rs` 复制后端选择与直接启动分支，从 `core/src/{exec,spawn}.rs` 移入本项目所需的进程启动逻辑。前两档均为 `workspace_write() + OnRequest + WindowsMxc`，获准的文件范围合入该次执行。明确批准在沙箱外运行的单次命令只获得该次范围。完全访问为 `Disabled + Never + None`，普通文件和进程用桌面现有 Windows 令牌直接执行。探测失败、策略创建失败、Windows 拒绝和命令非零退出分别返回。
- [ ] 在当前主机用 `cargo build --locked -p execution-runner` 构建，重跑本项 Cargo 测试。从 runner 正常入口核对本机文件变化、进程令牌、目录联接、ACL 拒绝和取消后子进程退出。提交 `feat: build Windows permissions from in-tree sources`。

## 任务 4　搬入受管代理，把联网审批送回原进程

**文件**　`crates/execution-runner/src/network_proxy/` 下的 `mod.rs`、`proxy.rs`、`network_policy.rs`、`policy.rs`、`domain_matcher.rs`、`state.rs`、`connect_policy.rs`、`http_proxy.rs`、`http_proxy/host_header_tests.rs`、`socks5.rs`，该 crate 的 `src/{network,protocol,session,windows}.rs` 和 `tests/network.rs`，以及 `src/agent/execution/{runner_client,session}.py`。

**接口**　本地 `NetworkPolicyDecider` 获得实际协议、主机、端口，`network.rs` 发出 `networkApprovalRequired(executionId,requestId,protocol,host,port)`。`resolve_network(execution_id, request_id, decision)` 回答原连接。

- [ ] 将 Codex `network-proxy` 的目标匹配、HTTP 主机及相关连接用例迁入本仓，补上 `approved_host_resumes_same_process`、`other_port_still_requires_approval`、`full_access_uses_system_network`。运行 `cargo test -p execution-runner --test network`。待批准时目标端请求数为 0，允许后为 1，进程只启动一次。
- [ ] 复制 `network-proxy/src/` 的监听、HTTP/CONNECT、SOCKS5、连接策略和生命周期，以及实际使用的 `network-policy-types` 类型。将 `core/src/tools/network_approval.rs` 中的目的地匹配逻辑接到本地 `network.rs`。补齐这些函数用到的内部实现和用例，同时改为本仓路径。将运行中的代理和任务 3 共用的 `ManagedNetworkSandboxContext` 交给 MXC。受管模式使用 `allow_local_binding` 和受限的非回环出站。一次连接、本轮/对话授权和整个网络范围分别处理，完全访问使用系统网络。
- [ ] 未决连接保留在原进程。以同一请求 ID 的批准、拒绝或取消唤醒它，重复答复返回已有结果，进程结束后释放该请求。重跑本项测试，在本机用可观测目标核对实际请求，并区分本机 IPv4/IPv6 回环与非回环出站。提交 `feat: route local proxy approvals to the running command`。

## 任务 5　由 Tauri 交付 runner 并解析本机绑定

**文件**　`src/execution/{mod,launcher,binding}.rs`、`src/{lib.rs,workspace/client.rs,backend/agent/launcher.rs,backend/agent/lifecycle.rs,backend/agent/client.rs}`、`tauri.conf.json`、`build.rs`、`Cargo.toml`、`Cargo.lock`、`apps/desktop/scripts/build-execution-runner.mjs` 和 `apps/desktop/package.json`。测试为 `tests/native_execution_lifecycle.rs`、`tests/minimal_ipc_surface.rs`。

**接口**　`open_session(binding, run)` 使用项目 ID 和绑定版本。runner 经继承的私有管道向 Tauri 要求解析，Tauri 用现有 `workspace-display` 取得并核对 `workspaceBindingVersion` 后，将物理目录交回 runner。Agent 只保存句柄。

- [ ] 写 `stale_binding_starts_no_process`、`installed_app_launches_bundled_runner`。核对重新绑定后旧句柄不会派发，正常启动能定位随包 runner。打包入口和 MXC 的错误分类在模块测试中覆盖。运行 `cargo test -p desktop --test native_execution_lifecycle --test minimal_ipc_surface` 观察失败。
- [ ] 在 Tauri 生命周期启动私有进程并持有管道、回环地址和控制凭据。Agent 适配器使用它连接 runner。WebView 不接触服务凭据或物理根目录，不获得任意启动进程的 IPC。应用退出时停止活会话并回收子进程。重启时恢复当前版记录。
- [ ] `build-execution-runner.mjs` 按 Windows Rust target triple 创建 `binaries/execution-runner-<target-triple>.exe`。在现有 dev/build 前置流程中构建 sidecar 并继续原前端构建。当前仓库 `bundle.active` 为 false，实施时启用 Windows NSIS bundle，登记 `externalBin`，把 `crates/execution-runner/licenses/codex/{LICENSE,NOTICE}` 作为随包资源。安装产品名、主程序名、identifier 沿用现值。开发态与安装态分别从对应的产物位置解析。在本机开发测试环境沿用 `apps/backend` 锁定的 Python 环境与现有双进程启动入口。 [Tauri sidecar 打包规则](https://v2.tauri.app/develop/sidecar/)
- [ ] 跑上述 Cargo 测试，执行 `pnpm tauri build --bundles nsis`，核对安装产物含 runner 和随包许可。安装后的执行在任务 12 从真实桌面验证。提交 `feat: bundle and supervise the Windows execution runner`。

## 任务 6　将人工批准、自动审核和工具规则接到同一个操作

**文件**　`src/agent/approvals/{types,normalizer,policy,rules,grants,gate,reviewer,redaction,interrupts,presentation,middleware,state,state_client,factory,audit,web_dispatch}.py`、`src/agent/tools/request_permissions.py`、`src/interfaces/langgraph/{approval_resume,app,routes/permission_rules}.py`。重点测试 `tests/agent/{test_approval_policy,test_permission_rules,test_approval_grants,test_approval_gate,test_approval_reviewer}.py`、`tests/agent/test_dynamic_plugin_approval.py`、`tests/integration/agent/test_approval_execution_flow.py`。

**接口**　`PermissionPolicy.evaluate` 合并 `PreparedExecution`、冻结规则和有效授权，返回既有 `allow/human/review/deny` 路由。本机动作由 `match_rule(action, snapshot)` 查询项目规则。MCP 使用现有目录给出的可调用身份、`toolApprovalPreference` 和只读判定，经同一个门派发。`ExecutionGate.dispatch` 使用 `ActionIdentity`、`ExecutionPermit` 和实际 handler。`request_permissions` 只提出文件或网络申请。

- [ ] 将 `test_approval_policy_phase4.py` 中有效断言移入 `test_approval_policy.py`。用三档覆盖项目内写、项目外写、联网、普通命令和原生拒绝。用 `test_dynamic_plugin_approval.py` 已有的可计数测试工具覆盖设置叠加。停用时派发次数为 0，`prompt` 在三档都只出一张人工卡，`writes` 对可信只读操作跳过额外询问，对非只读或未知操作询问一次。`auto` 随档位，完全访问的普通调用无确认。
- [ ] 运行 `uv run --frozen pytest -q tests/agent/test_approval_policy.py tests/agent/test_dynamic_plugin_approval.py tests/agent/test_permission_rules.py tests/agent/test_approval_grants.py tests/agent/test_approval_gate.py tests/agent/test_approval_reviewer.py tests/integration/agent/test_approval_execution_flow.py`。用现有「档位决定远端 online/offline」逻辑观察失败。
- [ ] 停用项和原生 `Forbidden` 在派发前结束。调用现有偏好要求人工时只走一次人工分支，普通只读调用可直接派发，`auto` 下其余 MCP 调用随当前档位处理。其余需要批准的动作按 `ask_user` 或 `auto_review` 路由。沿用独立 DeepSeek Flash 结构化审核调用，输入同一实际动作、目标、理由和新增权限。拒绝、超时和无效结果均有可读的失败原因。放宽为沙箱外执行时按新范围重新判断。
- [ ] 分开存动作的一次决定、`turn`、`session` 授权和用户主动保存的项目规则。持久项目规则匹配目录及读写范围、网络目的地或命令参数，带绑定和版本，由 spec 第 5.2 节的接口列出、保存和撤销。工具偏好由原设置持有，实际调用时读取已解析的值。显式禁止与询问优先于以前的允许记录。
- [ ] 将原来的 `interrupt/resume` 与 `executionId`、请求 ID、待批目标关联。重进本机执行节点先回查 runner。网络申请回答原进程，文件申请使用获准增量执行，只有在已知无副作用时才重新派发。测试两次并发批准、拒绝、审核超时、授权到期/撤销、显式人工及中断后换档，复跑上述命令全绿。提交 `feat: apply scoped approvals and explicit tool rules`。

## 任务 7　将文件、命令、附件和 Web 接入当前运行

**文件**　`src/agent/graphs/{main,assembly,composition,plugin_subagent,backend/factory}.py`、`workspace/{session,lazy_backend,approval_resume,api_client,api_server_client,environment,types,middleware/factory,middleware/middleware,filesystem/file_capture}.py`、`middleware/file_change.py`、`attachments/{backend,middleware,local_inputs}.py`、`tools/{factory,web,client}.py`、`runtime/run_context.py`。测试入口为 `tests/integration/agent/{test_native_execution_roundtrip,test_file_change_roundtrip,test_approval_execution_flow}.py` 和 `tests/agent/{test_web_approval,test_lazy_workspace_backend}.py`。

**接口**　`create_backend_param` 给 Deep Agents 的项目默认 backend 传入本机实现，沿用现有 `CompositeBackend` 的逻辑挂载。`NativeRunnerClient` 承接项目文件、Shell、补丁及附件输入。读取已启用的技能沿用受管挂载，技能要求执行的脚本走同一个本机命令入口。MCP 动作由既有工具客户端派发。

- [ ] 在 `test_native_execution_roundtrip.py` 验证 `test_native_execution_roundtrip_writes_real_file`、`test_selected_attachment_is_readable_by_the_native_tool` 和 `test_lost_write_reply_is_not_replayed`。写入后丢弃回复，再用同一执行 ID 恢复，文件只能追加一次。核对附件字节以及内置 Web 请求被拒时目标接收数为 0。运行 `uv run --frozen pytest -q tests/integration/agent/test_native_execution_roundtrip.py tests/integration/agent/test_file_change_roundtrip.py tests/agent/test_web_approval.py tests/agent/test_lazy_workspace_backend.py`。
- [ ] 让正式 graph 工厂、惰性 backend、middleware 和 resume 都使用本机句柄。原样分流 `/skills/`、`/attachments/`、`/memories/`、`/conversation_history/` 和 `/large_tool_results/` 等受管挂载，按 `graphs/backend/factory.py` 实际常量路由。在 `test_lazy_workspace_backend.py` 复用挂载和首次执行用例，删除旧 E2B grep、草稿断言。读取技能本身不产生执行授权，技能指示写项目外文件时与直接请求同一目标采用同一档位和审批。选中附件用本轮可读输入，文件修改前后按实际结果生成 diff。
- [ ] 在图准入和恢复时一次性切到任务 1 的新快照。解除 E2B 生命周期、远程草稿 seal/apply 与映射依赖，在 `graphs/plugin_subagent.py` 把旧网络档位字段改接同一运行快照。读取旧测试会话不是新路径的一部分。用户选择完全访问时无需初始化或探测 MXC 才能工作。
- [ ] `web_search` 明确展示实际搜索服务，`web_fetch` 表达请求的资源和实际服务，兑现用户为此次网络调用授予的范围。本机写入状态不能确认时按原执行 ID 查回执，避免重复写入。
- [ ] 用任务 5 实际构建的 runner 重跑前述测试及 `tests/integration/agent/test_approval_execution_flow.py`。确认创建文件立即可见、重开会话仍可读、附件内容一致、真实项目修改无需第二次应用。提交 `feat: execute workspace operations on the Windows host`。

## 任务 8　完成三档权限界面和端到端审批交互

**文件**　`src/features/permissions/` 下的 client、contract、hook、selector、dialog、新增 `components/permission-settings.tsx`，`src/features/chat/{MyAssistant.tsx,composer-run-config.ts,approval-contract.ts,components/approval-presentation.tsx,components/chat-header.tsx}`、`src/components/assistant-ui/elements/{composer,approval-card}.tsx`、`src/features/workspaces/` 中的客户端与发送检查。Tauri 的 `src/permission_profile/{types,client,commands}.rs`、`capabilities/default.json` 和生成清单。Python 的 `scripts/{export_approval_contract,export_presentation_contracts}.py` 与前端生成产物。

**接口**　沿用默认值 IPC，新增 `get_thread_permission_profile`、`set_thread_permission_profile`、`list_permission_rules`、`save_permission_rule`、`delete_permission_rule`。WebView 只接收已确认档位、revision 和用户可读结果。批准/拒绝沿现有 LangGraph SDK resume 通道，设置入口不会成为第四个档位。

- [ ] 在 `permission-profile-selector.test.tsx`、`full-access-warning-dialog.test.tsx`、hook 测试和 `tests/e2e/permission-profile.spec.ts` 加断言。普通态精确显示一个图标和四个汉字，单行的可见文字为空且按钮有读屏名称。菜单恰好三个单选项。切换成完全访问后发送两轮、刷新和重启均不再次确认。先跑 `pnpm exec jest --runInBand permission-profile-selector full-access-warning-dialog use-application-permission-profile`。
- [ ] 接通默认值、当前对话和项目规则 IPC。在设置入口管理默认档位及已存的本机命令、目录和网络规则，在菜单选项组外提供设置入口。首轮等待对话选择写入成功再发送。两窗口产生 revision 冲突时刷新服务端值，失败或取消不先显示完全访问。
- [ ] 按 spec 第 4 节原文实现三项说明和「开启完全访问？」对话框，审批卡显示目标、用途、「允许一次」「拒绝」及适用的次级范围。支持键盘、焦点回归与图标读屏。现有前端未提交修改先逐项比对并复用。
- [ ] 更新 `tool-artifact-contract.ts` 和 spec 第 5.1 节列出的四个前端测试，删去 `sandboxGeneration` 和旧远程错误，保留文件结果与通用错误展示断言。重新导出审批与展示契约，运行 `pnpm run check:approval-contracts`、`node scripts/generate-presentation-contracts.mjs --check`、`pnpm run typecheck`、前述 Jest 用例，以及 `pnpm exec playwright test tests/e2e/permission-profile.spec.ts tests/e2e/approval-presentation.spec.ts`。浏览器验证交互，真实主机写入另见任务 12。提交 `feat: connect the three permission choices to desktop chat`。

## 任务 9　退役远程执行、依赖与专属测试

**文件**　以 spec 第 6 节「删」为逐项删除清单，「删其中」为共享实现的拆除清单。主要位置为 `apps/backend/src/agent/workspace/sandbox/`、`templates/workspace/`、`workspace/filesystem/`、`scripts/migrate_approval_store.py`、`pyproject.toml`、`uv.lock`、`agent.env.example`、`src/interfaces/langgraph/{app,lifespan,auth,routes/workspace_runtime}.py`、Tauri `src/backend/agent/client.rs` 与两端测试夹具。

**接口**　项目文件和 Shell 的执行入口改用任务 2 的 runner。保留绑定检查与当前版审批恢复。原远程 `/workspace-runtime/reconcile`、changeset 的导出/放弃/恢复路由从路由表移除。

- [ ] 在删除前运行 `uv run --frozen pytest --collect-only -q tests/live`，从仓库根运行 `git grep -inE 'langchain[_-]e2b|E2B_API_KEY|RUN_E2B_|live_e2b|sandboxGeneration|workspace-runtime/reconcile' -- apps scripts`，逐一归属 SDK、凭据、运行时、测试或文档。干净安装及测试收集不得依赖远程服务。
- [ ] 删除 E2B provider、模板构建、发现、generation 保存、owner lock、租约、暂停、重连、回收、远程计时、文件同步与附件上传实现。删旧 Store 迁移器、旧授权解析分支、测试用旧 namespace 和 checkpoint 转换。Tauri 启动去 reconcile，Agent 路由及 native HTTP 夹具删远程分支。移除两项 Python 包和仅为它们设置的 uv 覆盖、marker、模板及 live 开关，再 `uv lock`。
- [ ] 删除 `tests/live/test_e2b_*.py`、`test_task_sandbox_{lifecycle,template}.py`、远程 SDK/生命周期、快照同步及独占 E2B 的测试服务。移除 `workspace-execution.spec.ts` 与专用夹具。先替换被多个 Playwright 场景使用的 `start_workspace_preflight_e2e.ps1` 等共享入口，再删除它们的旧模式。将仍有效的受管挂载、项目选择、授权、附件和文件变更断言转入本机用例。
- [ ] 执行 `uv lock --check`、`uv tree`、`uv run --frozen pytest --collect-only -q` 和 `pnpm exec playwright test --list`，核对锁文件无两个远程包、收集结果没有 E2B 测试、共享用例仍在。重跑任务 7 的产品入口测试。提交 `refactor: retire remote sandbox runtime and fixtures`。

## 任务 10　清除远程数据模型，空开发库直接建成新结构

**文件**　`src/modules/workspaces/{models,service,crud,enums,schemas,internal_routes,sync_schemas}.py`、`src/modules/workspaces/filesystem/`、`src/interfaces/api/app_factory.py`、`src/modules/common/exceptions.py`、`migrations/versions/`、`tests/integration/workspaces/` 及 `tests/unit/workspaces/`。确切文件名和 revision 连接关系见 spec 第 6 节。

**接口**　Business API 的项目记录、目录意图、绑定和私有 `workspace-display` 继续工作。原生工具直接修改工作树。数据重建以空开发库为入口，不写旧开发数据转换程序。

- [ ] 修改 `tests/integration/workspaces/test_workspace_migrations.py`，断言单一 Alembic head、项目与绑定/附件/知识库实体存在、远程 snapshot/task/overlay/lease/changeset/journal 实体不存在。使用现成的 `postgres_url` fixture，它从 `API_SERVER_TEST_ADMIN_URL` 创建独立测试库。运行 `uv run --frozen pytest -q tests/integration/workspaces/test_workspace_migrations.py`，应先观察到旧表仍存在。
- [ ] 删除远程 schema、表模型、外键、工作副本的旧路由、上传/写回实现、回写锁、错误和后台清理。将只依赖这些功能的 API/unit 测试逐项删除。保留目录绑定、列表隐藏和重新绑定，验证权限设计没有改变其语义。
- [ ] 删除远程专用 `0003/0004/0006/0009/0011`。从 `0008_unify_workspace_identity.py` 清掉远程实体引用，保留共享改名和外键。将 `0005→0002`、`0007→0005`、`0010→0008`、`e5d4966e2ece→0010` 指向实际完整 revision ID。知识库的 generation、租约和快照按它们自己的用途保留。
- [ ] 运行 `uv run --frozen alembic heads` 并检查只有一行 head。运行 `uv run --frozen pytest -q tests/integration/workspaces tests/unit/workspaces`，确认临时库实际完成两次 `upgrade head`，项目私有绑定、附件和知识库仍可建用。使用独立新应用/Agent 存储启动一次，证明无旧对话和旧授权也可正常运行。提交 `refactor: remove obsolete workspace synchronization storage`。

## 任务 11　整理全仓开发文档、测试文档和失效代码

**范围**　仓库根说明、`docs/`、`apps/backend/docs/`、`apps/desktop/docs/`、两端各级 test/fixture README 与检查单、构建/测试脚本和 CI 引用。对仓库代码也检查生产注册、动态装载、测试发现和打包入口。以已经接通的最新实现为事实源。

| 已确认的对象 | 具体处理 | 完成凭据 |
| --- | --- | --- |
| 架构 ADR 0004、0005、0010、0015 | 删除这四份远程沙箱、快照写回和对话执行环境的旧决策文件。新增 `docs/architecture/adr/0021-local-execution-and-permission-profiles.md`，同步 ADR 索引、0006、0009、0012、0016、两个目标架构与 `overview.md` | 文档检查器及其 fixture 只要求生效的 ADR，业务绑定与附件职责可在最新文档找到 |
| 权限/远程历史测试记录 | 删除 `workspace-execution-tauri-checklist.md`、`permission-profile-phase5-tauri-checklist.md`。把 `permission-profile-phase4-tauri-checklist.md` 和 `approval-phase6-tauri-checklist.md` 中仍可复验的交互纳入最新测试与 `apps/desktop/tests/native/README.md`，随后删除这两份阶段快照 | 只有新的本机流程在测试指南中作为权限验收入口，历史观察留在 Git |
| 混合测试说明 | 按 E2B 配置名、旧错误码和已删除的路由定位关联段落，包括 `official-assistant-ui-tauri-checklist.md` 和 `tool-activity-tauri-checklist.md`。删除失效的远程前置和重复步骤，更新反向链接 | 各功能的有效测试仍由其现行文档维护，权限验收引用本机发送区流程 |
| 其余开发/测试文档和代码 | 从 `git ls-files` 枚举全仓自有源文件、开发说明、测试说明和 fixture。逐项判断是否仍有入口、仍能复现、是否已被当前版本取代。同主题只保留一份现行说明，纯阶段流水账、废弃代码、孤立脚本/fixture 和已失效的说明直接删除 | 变更清单能为每个删除给出替代位置或功能已退役的依据，测试发现、入口启动与实际打包均能通过 |

- [ ] 在仓库根运行 `git ls-files -- '*.md' '*.mdx' '*.rst'` 和 `git ls-files -- apps scripts .github`，检查 README、架构、开发规范、测试说明、检查单、Spec/Plan、脚本与 CLI。同样识别指向已经删除路径的表格、内联路径和命令。审阅兼容性测试的用途，现行框架 SDK 契约属于现行验证。其他仍在进行的开发任务按各自现行 spec/plan 判断。
- [ ] 使用 `rg -n --fixed-strings` 逐个查询待删除的模块、命令、路由、配置名与文档文件名。核对 LangGraph 装配、MCP `tools/list`、Tauri invoke 注册/ACL、Cargo features、Playwright 启动服务和打包资源。被动态使用的文件与共享 fixture 由这些入口判定。已经不可达且用途已退役的逻辑、专用测试和孤立依赖在同一提交删除。
- [ ] 更新 `docs/README.md`、`docs/development/{setup,testing}.md`、`apps/backend/docs/{agent,api}.md`、`apps/desktop/docs/{architecture,frontend-engineering,tauri-engineering}.md` 和适用 `AGENTS.md`。让开发说明只描述当前模块职责、协议和使用方法，测试指南只留当前入口、前置与证据。从 `scripts/check-docs.ps1` 与 `scripts/tests/check-docs.ps1` 同步去掉已废止的义务，登记新 ADR。权限 spec/plan 在执行期间只有本套有效，交付后稳定结论进入长期文档，已结束且内容重复的过程资料只在 Git 历史保留。
- [ ] 跑 `pwsh -NoProfile -File scripts/check-docs.ps1`、`pwsh -NoProfile -File scripts/tests/check-docs.ps1`、`git diff --check` 以及受影响入口的测试发现。从干净安装说明逐条核对命令。提交 `chore: remove retired code and consolidate current documentation`。

## 任务 12　从真实桌面完成全流程验证

**文件**　新增 `apps/desktop/scripts/native-permissions.mjs`、`apps/desktop/tests/e2e/local-execution.spec.ts`，更新 `apps/desktop/{package.json,playwright.config.ts,tests/native/README.md}`、后端 `tests/integration/agent/test_native_execution_roundtrip.py` 与 `tests/live/{test_permission_reviewer,test_chat_attachments,test_file_change_capture}.py`。复用现有原生测试的临时数据与进程收尾方式。正式验收由 `tauri-driver` 配合匹配 WebView2 的 Microsoft Edge WebDriver，通过 `tauri:options.application` 启动安装目录中的 `OpenDesign.exe`，驱动正常聊天页、真实 API、Agent 和随包 runner。现有 `native-agent-http.mjs` 的 fixture 页面仍单独验证传输。 [Tauri 的 Windows WebDriver 入口](https://v2.tauri.app/develop/tests/webdriver/)

- [ ] 在 `package.json` 注册 `test:native:permissions`。在当前 Windows 主机上启动本仓构建的安装版及随包执行器。准备一次性项目、可写范围外的目标目录和非回环 HTTP 目标。批前与批后分别检查文件字节、服务端接收次数及命令退出状态。三档都运行。确定性模式固定模型和审核输出，保留实际审批和本机行为。真实模式由发送区选择 `GPT-6 Luna`，并使用应用配置的独立审核模型。
- [ ] 下表每一行从真实发送区触发并记下选择、审批次数、执行次数和实际结果。每次测试结束只回收测试拥有的进程和数据。用 `pnpm run test:native:permissions` 驱动，任一系统效果未发生即由该入口报错。浏览器套件不能代替此表。
- [ ] 将该测试中的旧 `offline` 动作替换为当前权限申请，在当前主机使用已配置的审核模型。PowerShell 设置 `$env:RUN_PERMISSION_REVIEWER_LIVE_TESTS = '1'`，运行 `uv run --frozen pytest -q tests/live/test_permission_reviewer.py`。从正常发送区再发起一次需审核的文件或网络操作，核对实际模型决定和目标结果。
- [ ] 执行下方全量命令。修复失败后重跑受影响的定向用例及所属全量套件，记录通过、失败和实际 skip 原因。原生权限、真实审核、空库和安装包各有自己的证据。提交 `test: verify Windows permissions through the installed desktop`。

| 实际发起的操作 | 通过条件 |
| --- | --- |
| 两个窗口，新对话首轮、刷新、重启 | 默认/对话值与服务端一致。单行只见图标，普通发送区只有图标与四字。切档弹窗仅在主动开启完全访问时出现一次 |
| 请求批准，项目内生成、向项目外复制、联网 | 内部直接成功，未授权的外写和网络均停在目标产生副作用前。拒绝后目标未变，允许一次后发生一次。下一次未授权目标继续询问 |
| 帮我批准，重跑相同输入 | 文件、网络的有效 MXC 基线相同。项目内无审核调用，对同一份例外申请分别验证允许、拒绝、审核故障及显式人工，实际副作用次数与决定一致 |
| 完全访问与原生错误 | 项目外文件和系统网络直接使用，令牌与桌面一致。本仓命令规则拒绝时展示原因，Windows ACL 拒绝直接显示系统错误 |
| 目的地授权与进程树 | 一个目标获准不放行另一个未获准主机或端口。直接非回环出站与主机双向回环分别取证。已运行命令的联网获批后原 PID 继续。停止运行后受管后代退出 |
| 规则、重新绑定、已写未回执 | 一次、本轮、本对话、持久规则按各自范围匹配且可撤销。旧绑定不能给新目录授予同一权限。重复点批准或恢复结果未知的调用，磁盘文件最多写入一次 |
| 远程退役后的本机流程 | 用当前主机上的新版本和测试库进入纯聊天，再从同一应用完成文件、命令、联网和重启。核对文件位于本机项目目录，重启能读回同一文件 |
| 附件与文件回读 | 已选附件能由受限进程读取，生成文件在真实项目目录即时可见，读回字节与预期一致 |

| 工作目录 | 全量验证 |
| --- | --- |
| `apps/backend` | `uv lock --check`、`uv run --frozen python scripts/generate_runner_contracts.py --check`、`uv run --frozen ruff check` 和对新执行模块运行 `uv run --frozen mypy src/agent/execution` 并按现行配置覆盖其他变更模块、`uv run --frozen python -m pytest -q`。使用独立 PostgreSQL fixture 完成 migrations 和业务集成，确认这些用例实际执行 |
| `apps/desktop/src-tauri` | `cargo fmt --all -- --check`、`cargo clippy --workspace --all-targets -- -D warnings`、`cargo test --workspace --locked`。在当前 Windows 主机执行原生用例 |
| `apps/desktop` | `pnpm run check:approval-contracts`、`node scripts/generate-presentation-contracts.mjs --check`、`pnpm run typecheck`、`pnpm test`、`pnpm run lint`、`pnpm run format:check`、`pnpm run build`、`pnpm run test:e2e`、`pnpm run test:compatibility:approval`、`pnpm run test:native:agent-http`、`pnpm tauri build --bundles nsis` 及新增的 `pnpm run test:native:permissions` |
| 仓库根 | 实施修改源码后运行 `graphify update .`，然后 `pwsh -NoProfile -File scripts/check-docs.ps1`、`pwsh -NoProfile -File scripts/tests/check-docs.ps1` 和 `git diff --check` |

## 任务 13　登记最新证据并推送当前 005 分支

**文件与交付物**　`docs/status.md`、`docs/CHANGELOG.md`、`docs/development/testing.md` 和最新原生测试说明。远程目标为 `origin/005-desktop-agent-product`。本项在所有实施、清理和验收完成后执行。

- [ ] 对照 spec 第 7 节的验收表和本计划任务 1–12 填入实测结果，删除已被新结果取代的现行说明。旧运行的通过数不能充当新版本证据。逐项检查项目源码、依赖锁、打包产物、生成契约、开发与测试文档及测试收集均与最终版本一致。若核心流程或真实审核缺少结果，记录实际阻碍，本项保持待办。
- [ ] 在当前分支用 `git status --short --branch`、`git diff --cached` 和 `git log --oneline origin/005-desktop-agent-product..HEAD` 核查待上传内容。逐文件暂存本任务的最终文档、检查 staged diff 后提交 `docs: record verified local permissions`。与本任务无关的工作区改动不随提交上传。
- [ ] 运行下面的 PowerShell。若远端已前进，先在当前 005 分支整合已发布提交，重跑受影响检查，再正常 push。先确认远端提交已包含在本地历史中，推送后确认两边 SHA 一致才勾选上传。

~~~powershell
$permissionBranch = '005-desktop-agent-product'
if ((git branch --show-current) -ne $permissionBranch) { throw '当前分支不是 005' }

git fetch origin refs/heads/005-desktop-agent-product:refs/remotes/origin/005-desktop-agent-product
if ($LASTEXITCODE -ne 0) { throw '读取远程 005 分支失败' }
git merge-base --is-ancestor origin/005-desktop-agent-product HEAD
if ($LASTEXITCODE -ne 0) { throw '先在 005 整合远端提交并重跑受影响的检查' }

git push origin HEAD:refs/heads/005-desktop-agent-product
if ($LASTEXITCODE -ne 0) { throw '推送失败' }
$localPermissionCommit = git rev-parse HEAD
$permissionRemoteRef = git ls-remote --exit-code origin refs/heads/005-desktop-agent-product
if ($LASTEXITCODE -ne 0 -or ($permissionRemoteRef -split '\s+')[0] -ne $localPermissionCommit) {
    throw '远端 005 分支尚未确认到达本地提交'
}
$localPermissionCommit
~~~

## 规格覆盖对照

| Spec | 本计划交付 |
| --- | --- |
| 第 1 节 三档、单人主机、运行冻结 | 任务 1、6、8、12 |
| 第 2 节 Codex 源码的复制位置、本仓维护、MXC、网络、命令及完全访问 | 任务 2–5、12 |
| 第 3 节 本机绑定、批准、一次派发、恢复与停止 | 任务 1–7、12 |
| 第 4 节 四字、单图标、一次开启确认、审批卡 | 任务 8、12 |
| 第 5 节 代码树与接口 | 任务 1–10 按模块实现，任务 11、12 验证开发与测试目录 |
| 第 6 节 删除远程 E2B、专属测试与兼容 | 任务 7、9–11 |
| 第 7 节 本机完整流程和真实审核 | 任务 10、12、13 |
