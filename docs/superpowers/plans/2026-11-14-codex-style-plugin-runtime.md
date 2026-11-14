# Codex 式插件运行系统实施计划

> 主智能体在当前 checkout 顺序实施，使用 Superpowers 的 executing-plans。所有复核、测试、提交和推送由主智能体执行。本文待审阅。

**目标**　交付由 Agent Server 统一管理的官方市场插件系统，在真实 Windows OpenDesign 中验收 Rhino 和 Dlubal RFEM。

**架构**　插件页面经现有受限 Desktop → Agent HTTP 提交管理操作。Agent Server 管理签名制品、安装事务、设置入口、配置、Skills、OAuth 和按 Thread 隔离的标准 MCP 会话。Tauri 保留应用进程与原生凭据入口。插件包交付软件检测、依赖、原生组件、连接和清理。

**技术栈**　Starlette、Pydantic、LangGraph、MCP SDK／现有适配器、TOML、Windows Credential Manager 和 UAC、Tauri 2、React、assistant-ui、Jest、Playwright、Tauri MCP。

**设计基线**　[已定稿 Spec](../specs/2026-11-11-codex-style-plugin-runtime-design.md)。

## 全局约束、提交与推送

- 在 `D:/AI/Opendesign` 当前 `005-desktop-agent-product` 实际代码上工作。全程使用当前 checkout，不新建或隔离分支／worktree，不使用子智能体。
- 计划编制时，本地 HEAD 为 `4cdc11cf`，远端 005 为 `170fd30d`，领先的一笔是插件 Spec 初稿。工作区已有知识库、聊天和插件文件变更，最终 Spec 的增量也尚未提交。任务 1 将定稿 Spec 和计划纳入此次交付。开始实施时重新核对 HEAD、远端、index 和相交文件的已有改动。
- 每个任务完成并通过本任务检查后，逐文件或逐 hunk 暂存，审查 staged diff 与待推出的提交范围，然后提交并执行 `git push origin HEAD:refs/heads/005-desktop-agent-product`。用 `git ls-remote --heads origin refs/heads/005-desktop-agent-product` 核对 SHA，并记录该任务的提交与证据。远端变化时先复核上游改动并安全整合，禁止强推。禁止整树暂存、stash、reset 或覆盖已有改动。使用 `git diff --cached --check` 检查待提交内容，排除凭据、临时文件及业务数据。
- `D:/AI/opendesign-plugins` 是独立发布仓库，当前为 `main`，远端不存在 005，其签名环境限定 `main`。任务 5 在该仓库当前 checkout 更新源码和发布合同，按其现有规则推送 `main` 并走正式签名发布。对应的合同摘要、制品和发布验证记录随同任务推送 OpenDesign 的 005。005 的推送与市场签名发布各有独立验收。
- 任务 2–4 在原目录完成可独立测试的模块及合同，现有应用入口保持可运行。任务 5 完成签名候选和发行链，正式目录的切换与任务 6 协调。任务 6 在同一提交切换所有生产调用方、生成合同和旧宿主，切换后只有一套运行时。候选先由发布验证器及 stdio 测试验证。OpenDesign 的安装与任务 7 原生验收通过正式目录执行。
- 每项功能先补能固定其行为的测试，再完成实现并运行受影响 owner 的检查。文档变更运行 `pwsh -NoProfile -File scripts/check-docs.ps1` 及路径级 `git diff --check`。代码变更后在仓库根运行 `graphify update .`，按现有忽略规则处理图缓存。完整切换后运行各受影响作用域要求的全量检查，区分本轮回归与已有故障。
- 新增与重写的手写生产文件以 250–450 行为目标，600 行触发职责拆分评审。路径用所属仓库根或小节明确列出的根为基准。花括号表示其中逐个列出的文件。对已存在的同名文件原地改写。
- 首版仅接收官方市场签名 portable 包。插件、Skill、Server 和工具各自保存启停。默认审批 `auto`，工具设置覆盖 Server；现有执行门仍判定实际授权。安装、设置和授权在插件页完成，软件专用步骤由包交付。普通聊天与插件更新、卸载、选装版本分别执行。
- 原生开关指标为至少 20 个包、100 项 Skills，暖态每类每方向 50 笔、p95 ≤ 200 ms。验收需要实际 Tauri WebView、Agent Server、签名包和真实只读工具响应。任务 7 记录各层结果。
- 本轮交付本计划。下面的提交、推送、市场发布、验收和删除均在实施阶段执行。

## 审查重点

| 条件 | 用例和预期 |
| --- | --- |
| 文件已提交后，首次启用写失败；用户又保存了停用 | 任务 2 的 `test_retry_initial_enable_respects_newer_preference` 确认保留较新的停用选择，并且只写偏好。 |
| 包已写入组件，最终回执丢失或旧进程迟到 | 任务 3 的 `test_retry_reconciles_component_before_next_write` 核对实际组件，旧执行的回执不能推进当前步骤。 |
| 快速启停后旧 MCP 初始化返回 | 任务 4 的 `test_stale_mcp_start_does_not_publish_tools` 断言旧会话不会进入当前目录。 |
| 同一身份卸载重装后，旧 OAuth 回调才到达 | 任务 4 的 `test_oauth_callback_rejects_prior_installation` 断言新安装凭据仍为空。 |
| 换版后用户批准原调用，或在切换后点击原有「结束任务」 | 任务 4 验证失效调用走普通工具结果。任务 6 保留「结束任务」的去重、结果核对与恢复入口。 |
| 市场新快照仍授权较早版本 | 任务 2、5 用同一份签名快照验证两个版本可选；撤销较早版本后必须拒装，并拒绝回退市场快照。 |
| 旧宿主移除后，普通聊天和已有 RFEM Key 继续可用 | 任务 3 验证同一签名槽位读取原生凭据；任务 6 验证权限档位和非插件聊天独立加载，任务 7 用已有 RFEM Key 真实验收。 |

## 阶段接口交接

以下为计划中的跨任务接口。函数只在对应 owner 中实现；HTTP DTO 从 Agent 导出。

| 提供任务 | 文件与接口 | 使用任务 |
| --- | --- | --- |
| 2 | `app/agent/plugin_runtime/store/installed.py` 的 `read_current(plugin_id: str) -> InstalledPackage \| None`。记录包含 `installation_id`、包版本和制品摘要。版本替换更新包版本，重装分配新的安装 ID。 | 3、4、6 |
| 2 | `configuration/service.py` 的 `save_preference(target: PreferenceTarget, patch: PreferencePatch, expected_version: int) -> PreferenceReceipt`。回执含已保存值和 `configurationVersion`。版本冲突使用当前权威值回读；失败不提交新版本。 | 3、4、6、7 |
| 3 | `install/setup.py` 的 `run_setup_step(request: SetupRequest) -> SetupResult`。请求绑定安装、操作、执行、包版本与步骤。候选项和后续动作均以不透明 ID 往返。 | 5、6 |
| 3、4 | `install/remove.py` 的 `uninstall(plugin_id: str, operation_id: str) -> OperationState` 负责调度组件及本机数据清理。任务 4 提供 `mcp/oauth.py` 的 `clear_installation_authorization(installation_id: str) -> None`，并在 `service.py` 将其接入卸载流程。 | 6、7 |
| 4 | `mcp/session_pool.py` 的 `subscribe_thread(thread_id: str, subscription_id: str) -> None` 触发后台准备，`unsubscribe_thread(thread_id: str, subscription_id: str) -> None` 释放对应订阅，`read_thread_status(thread_id: str) -> ThreadMcpStatus` 只读取已有结果。 `admission/run_scope.py` 的 `capture_run_scope(thread_id: str, referenced_plugin_ids: Sequence[str]) -> RunScope` 冻结本轮能力，`validate_tool_dispatch(scope: RunScope, call: ToolBinding) -> None` 由现有执行门在派发前调用。 | 6、7 |
| 6 | `app/control_api/plugin_runtime/` 导出管理 HTTP；`src/lib/plugins/agent-client.ts` 消费生成合同。包操作返回 `operationId` 和状态，配置回执沿用 `configurationVersion`，MCP 投影携带 `threadId`。 | 7 |

Agent 路径相对 `apps/backend/agent-server/`，Desktop 路径相对 `apps/desktop/`。表中省略的 Agent 子目录位于 `app/agent/plugin_runtime/`。

## 任务 1 · 记录运行时归属和建立基线

**交接**　提供旧 Host 调用方、当前仓库／发行身份及 Tauri 基线，供任务 5、6、7 对照。无产品代码新增或删除。

- [ ] **新增** `docs/architecture/adr/0019-use-agent-owned-plugin-runtime.md`，记录 Agent Server 所有权、标准 MCP、设置与 UAC、凭据路径及一次性切换。ADR 标为已采纳的目标，注明实施尚未完成。
- [ ] **修改** `docs/architecture/adr/{README.md,0013-use-tauri-hosted-plugin-runtime.md,0014-use-managed-rhino-bridge-and-yak-lifecycle.md}`，登记新 ADR 并明确替代旧 Host 的边界，保留旧 ADR 作为历史。定稿 Spec 和本文归入同一次文档提交。
- [ ] **取证** 记录两仓库 HEAD、相关 dirty paths、已有构建和测试命令、当前 Tauri 的插件列表／详情／技能和加号菜单截图。用实际文件检查 Host 路由、DTO 生成器、IPC、权限清单和 SDK 锁定版本，建立任务 6 的引用清单。记录旧开关链路的 UI→回执分段耗时，样本不足时注明。
- [ ] **验证** 在仓库根运行 `pwsh -NoProfile -File scripts/check-docs.ps1`。通过条件为 ADR、Spec 和计划链接有效，基线记录可追到对应构建与现有入口。
- [ ] **提交与推送** 提交 `docs: record agent-owned plugin runtime design`，推送 005 并核对远端 SHA。

## 任务 2 · 官方市场、安装存储和普通开关

本节后端路径以 `apps/backend/agent-server/` 为根。

**交接**　消费任务 1 的市场和信任源。提供当前安装查询、启用与审批保存回执，供任务 3、4、6 消费。

- [ ] **编写回归** 新增 `tests/agent/test_local_plugin_loader.py` 和 `tests/integration/test_local_plugin_runtime.py`。 `test_reject_invalid_market_release_before_commit` 覆盖非法签名、过期或回退快照、路径逃逸与重解析点，期望无安装记录。 `test_retry_initial_enable_respects_newer_preference` 模拟已提交文件、首次写失败及用户随后停用，断言无下载、解包、验包或设置调用，停用值保留。 `test_save_preference_bypasses_install_and_mcp` 核对版本、写失败保留原值以及慢链路调用数为 0。
- [ ] **确认失败** 从 Agent 根运行 `uv run --frozen python -m pytest tests/agent/test_local_plugin_loader.py tests/integration/test_local_plugin_runtime.py -q`，确认失败来自缺少新存储、偏好能力或违反上述断言。
- [ ] **新增** `app/agent/plugin_runtime/marketplace.py` 负责官方目录、发行版本和快照。新增 `app/agent/plugin_runtime/package/{manifest,trust}.py` 负责 portable Schema、签名扩展、市场签名、发行绑定、撤销和归档校验。迁移已批准公钥及必须的 Schema 到 Agent 所有的 `app/agent/plugin_runtime/package/resources/`，本阶段保留旧 Host 的现用资源供旧入口运行。修改 `pyproject.toml` 和 `uv.lock` 仅限实际需要的锁定依赖。
- [ ] **固定版本清单合同** 由 `package/manifest.py` 定义签名快照中的推荐版本和可安装版本集合。每个可选版本绑定当前市场身份、原始制品签名、归档摘要、发行序号和撤销状态。市场快照的单调序号与单包版本是两个判断：当前快照仍授权的较早版本可由用户选装，过期、回退的快照和已撤销制品均拒绝。任务 5 的发布端消费同一 Schema。
- [ ] **固定市场验证用例** 在 `tests/integration/test_local_plugin_runtime.py` 增加 `test_install_authorized_previous_release_without_rolling_back_market`。用当前快照授权 v1 和 v2，选择 v1 后只改变本机安装版本；随后更新快照撤销 v1，验证安装请求失败且本机当前记录不被旧快照改写。
- [ ] **新增** `app/agent/plugin_runtime/store/{layout,installed}.py`、`app/agent/plugin_runtime/install/{stage,commit,recovery}.py`。以 Agent 现有 `AGENT_SERVER_STATE_DIR` 为根，按 `plugin-store/cache/<marketplace>/<plugin>/<version>/` 存不可变制品，`installed/` 保存当前安装，`transactions/` 保存未完成操作。先验证并提交文件，再独立保存启用偏好。重复安装、校验失败和重启恢复时分别核对已提交文件和偏好版本。事务提交与恢复用新安装记录，不打开旧 Tauri 安装日志。
- [ ] **新增** `app/agent/plugin_runtime/configuration/{model,store,service}.py` 和 `app/agent/plugin_runtime/loader.py`。TOML 原子写入，保存回执携带配置版本。插件、Skill、Server 和工具分别保存偏好，父级关闭保留下级值。审批按工具覆盖、Server 默认、`auto` 解析。安装未变更时，从已加载的清单和配置解析有效能力，避免扫描安装日志、重新验包、读取 Skill 正文、全量发布和 MCP 等待。
- [ ] **确认通过** 重跑本任务 pytest 命令，断言全部通过。当前生产入口仍指向旧 Host。本任务无删除项。
- [ ] **提交与推送** 提交 `feat(agent): add signed plugin store and preferences`，推送 005 并核对远端 SHA。

## 任务 3 · 设置脚本、更新、卸载与凭据

本节后端路径仍以 `apps/backend/agent-server/` 为根。Tauri 路径以主仓库根为基准。

**交接**　消费任务 2 的安装身份与偏好接口。提供签名脚本请求／结果、操作恢复及卸载调度。OAuth 清除回调由任务 4 接入，生产凭据命令由任务 6 注册。

| 设置协议 v1 | 必要字段和约束 |
| --- | --- |
| Agent 请求 | `protocolVersion` 整数 1，`operationId`、`executionId`、`packageVersion`、`stepId` 为非空字符串。选择继续时附 `selectionRequestId` 与 `optionId`。普通字段经过包声明校验。 |
| 脚本输出 | 每行一个对象，回显协议版本、操作 ID 和执行 ID。用 `type` 区分 `progress`、`selection`、`completed`、`failed`。选择包含请求 ID 和不透明候选项 ID，失败包含原因代码、可显示说明及允许的操作 ID。选择、完成和失败各是本次执行的终止消息。 |
| 提交与重试 | 接受终止消息并核对进程退出后才推进操作。缺结果、未知类型、超时和异常退出进入恢复。以当前执行 ID 拒绝迟到消息。恢复核对使用同一操作 ID 及新的执行 ID。 |

- [ ] **编写回归** 新增 `tests/integration/test_local_plugin_setup.py` 和 `apps/desktop/src-tauri/tests/plugin_credentials.rs`，扩展 `tests/integration/test_local_plugin_runtime.py`。 `test_retry_reconciles_component_before_next_write` 断言组件写入后丢失回执的恢复先核对，再继续同一操作，迟到执行结果被拒绝。覆盖候选项进程退出、重启续选、过期选择、超长或缺失结果、UAC 取消、已提交后中断、卸载清理和重装。Windows 凭据用例核对只允许已验证槽位，设置进程独享匿名管道读端且明文不进普通日志。
- [ ] **确认失败** 从 Agent 根运行 `uv run --frozen python -m pytest tests/integration/test_local_plugin_setup.py tests/integration/test_local_plugin_runtime.py -q`，从 Tauri 根运行 `cargo test --test plugin_credentials`。确认新设置／凭据入口或恢复断言按预期失败。
- [ ] **新增** `app/agent/plugin_runtime/install/{setup,remove}.py`，修改 `app/agent/plugin_runtime/install/{stage,commit,recovery}.py`。设置入口来自当前签名制品。普通步骤用短进程和 UTF-8 JSONL，消息携带协议版本、操作 ID、执行 ID、包版本和步骤。消息分进度、待选择、完成和失败，输出单行初值上限 64 KiB。选择由包返回不透明 ID 后退出，Agent 持久化当前步骤，选择后以新执行 ID 继续。普通步骤超时以包审核时声明的操作期限为准，等待用户选择或 UAC 的时间独立于已启动脚本的执行计时。
- [ ] **新增** `app/agent/plugin_runtime/install/windows_process.py`，只封装 Windows 句柄、进程启动／回收和 UAC 传输，设置步骤及事务仍在 `setup.py`。常规入口用当前用户权限，安装数据写插件私有目录，用户级组件位置由包声明。设置 API Key 经单独一次性匿名管道，只有目标进程继承读端。管理员组件步骤通过 `ShellExecuteExW` 的 `runas` 触发系统 UAC，绑定已验证的签名入口。跨 UAC 的进度和结果使用短生命周期本地命名管道，校验本次操作标识和连接方进程身份。普通用户步骤继续负责凭据与连接配置。关闭界面保留进度，主动取消或中断后由包核对已发生的组件改动再继续。[Microsoft runas](https://learn.microsoft.com/en-us/windows/win32/api/shellapi/nf-shellapi-shellexecutea#parameters) · [命名管道进程身份](https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-getnamedpipeclientprocessid)
- [ ] **新增** `app/agent/plugin_runtime/mcp/credentials.py` 和 `apps/desktop/src-tauri/src/plugins/credentials.rs`。Agent 按签名身份与槽位读写入后的状态、按需读取和卸载清除。Tauri 从现有凭据实现提取原生提交／删除职责，用窄接口校验槽位。任务 6 接入生产命令并删旧 Host 实现。凭据不得进入 JSONL、日志、命令行、安装事务或前端持久化。
- [ ] **复用当前 Windows 槽位** 从现有 `apps/desktop/src-tauri/src/plugins/host/{secrets,credential_store}.rs` 取相同的槽位目标、原始字节编码及 Local persistence 语义。目标采用 `plugin-runtime/slot/<sha256>`，摘要输入保持官方来源、包身份和字段 ID 的现有 canonical JSON。由 Agent 按可信安装和签名槽位推导目标，Tauri 写入前向 Agent 验证；本机 Agent 在同一 Windows 用户下读取和清除。用固定非敏感向量核对 Rust 与 Python 产生相同目标，再用专用测试凭据做跨进程写入、读取、删除。一次性切换可以读用户已授权的同槽位 Key。产品卸载清除后，即使重装同一包也必须为空。
- [ ] **修改** `app/agent/plugin_runtime/store/{layout,installed}.py` 和 `app/agent/plugin_runtime/configuration/service.py` 接入版本替换与删除。更新失败保留目标步骤并从该处继续。选装已授权旧版本走相同的验证与替换流程。卸载只清理由包证明独占的外部组件，清除该插件所有版本缓存、私有目录、安装和配置记录、偏好、凭据、OAuth 令牌及注册记录。用安装期间确认过的凭据槽位标识清理换版后已从清单移除的字段，禁止按模糊名称枚举或删除其他包的槽位。清理中断仅保留恢复所需材料。重装创建全新记录。增加换版删除槽位、卸载后重装仍为空的测试。
- [ ] **确认通过** 重跑本任务的 pytest 和 Cargo 命令。测试目标直接引用新模块，生产命令留到任务 6 注册。UAC 真实操作留到任务 7。本任务无删除项。
- [ ] **提交与推送** 提交 `feat(plugins): add signed setup and removal transactions`，推送 005 并核对远端 SHA。

## 任务 4 · Skills、MCP、审批和发行合同

本节路径以 `apps/backend/agent-server/` 为根。

**交接**　消费任务 2 的当前安装及配置、任务 3 的凭据槽位及卸载调度。提供已就绪会话视图、Run 派发检查、OAuth 清除和发布 Schema，供任务 5、6 使用。

- [ ] **编写回归** 新增 `tests/integration/test_local_plugin_mcp.py`，扩展 `tests/agent/test_local_plugin_loader.py` 与 `tests/integration/test_local_plugin_runtime.py`。 `test_stale_mcp_start_does_not_publish_tools` 模拟同一 Thread 快速启停后旧初始化返回，核对安装、配置和会话绑定，旧工具集不进入目录。 `test_oauth_callback_rejects_prior_installation` 模拟卸载重装后收到旧回调，新安装无凭据。 `test_pending_tool_rejected_after_package_version_change` 模拟待审批时换版，核对工具未派发、原 Run 收到普通工具失败、同名工具的策略在新版仍可用。 `test_thread_subscription_expiry_respects_pending_approval` 模拟客户端异常退出，确认订阅最终过期，而待审批调用仍持有当前资源，释放后才开始空闲计时。覆盖同名 Skill、Thread 隔离、部分就绪、三种 OAuth 注册、进程重连和工具目录失效。
- [ ] **确认失败** 运行 `uv run --frozen python -m pytest tests/integration/test_local_plugin_mcp.py tests/integration/test_local_plugin_runtime.py tests/agent/test_local_plugin_loader.py -q`，确认缺少新会话、审批或授权行为时命中对应断言。
- [ ] **新增** `app/agent/plugin_runtime/skills/{inventory,resolve}.py`。读取已安装官方包的技能清单、身份和启停，按引用加载正文。两个包同名 Skill 各自命中正确身份。可读资源通过 Agent 接口返回。
- [ ] **新增** `app/agent/plugin_runtime/mcp/{declaration,transport,session_pool,discovery,oauth}.py`。本地用验证后的包内入口启动标准 stdio，远程由本机 Agent 直连公开 HTTPS Streamable HTTP。Thread 创建／恢复后台准备。同一 Thread 复用有效连接和发现结果，普通聊天立即发出，只有明确 `@插件` 才并发等其启用的 Server，部分失败可继续。工具目录按包版本、Server、安装实例和授权隔离。最后订阅离开且无活跃调用后以 Codex 的 **60 秒**作为首轮空闲值，真实验收单独测返回复用、到期关闭和重新打开的耗时，依据实测固化默认值。[Codex Thread 生命周期](https://learn.chatgpt.com/docs/app-server#threads)
- [ ] **锁定 SDK 会话与信任** 按仓库 `pyproject.toml` 中现有 MCP 依赖，在 `transport.py` 用实际 stdio／HTTP SDK 初始化、`tools/list`、调用和关闭；`session_pool.py` 持有上下文直到 Thread 释放。 `discovery.py` 处理工具目录变更通知和受影响缓存失效，以 Server、工具名和输入 Schema 指纹匹配签名风险清单。缺少签名风险声明、指纹改变或仅有 Server 自报只读时走 `unknown`。在 `test_local_plugin_mcp.py` 增加真实 stdio 往返、目录变更和未知风险用例，确保开启、菜单及详情读取不重新发现工具。
- [ ] **新增** `app/agent/plugin_runtime/admission/run_scope.py` 与 `app/agent/plugin_runtime/service.py`。Run 固定配置、插件版本和已就绪能力。派发前复核当前包版本、授权与工具合同。过期调用返回现有普通工具失败，Agent 可继续。更新、卸载和选装其他版本直接执行。保持同进程重连的待审批请求，重启后旧审批失效。已派发且结果未知继续原 journal 核对。由 `service.py` 将 OAuth 授权清除接入任务 3 的卸载调度。
- [ ] **OAuth 预备接口** 保留远程 MCP 声明校验、公共客户端注册顺序和本机回调接口。公网部署与浏览器授权实测移出本轮。
- [ ] **验证远程授权合同** `mcp/declaration.py` 交叉校验 portable `mcp.json` 与 `plugin.json` 的 `extensions["ai.opendesign.desktop"].remoteMcp`，拒绝重复键、内嵌凭据、未知认证字段及自定义认证头。 `mcp/oauth.py` 验证资源与发行者、授权元数据、PKCE S256 和回调归属；在授权与令牌请求中发送目标 `resource`。本机存储按安装、Server、资源和授权账户绑定。浏览器授权失败不会自动降级注册方式。任务 5 用同一 Schema 验证发行，任务 7 分别记录三条真实注册路径。
- [ ] **导出签名包合同** 新增 `scripts/export_plugin_package_schema.py`，从 `app/agent/plugin_runtime/package/manifest.py`、`mcp/declaration.py` 和 `install/setup.py` 导出可重复生成的包声明、市场版本和设置协议 Schema，供任务 5 导入。连同新 owner 路径下的公开信任策略交付。包合同和 HTTP 合同各有调用方。现有 `scripts/export_plugin_runtime_openapi.py` 在任务 6 随路由整体切换。
- [ ] **确认通过** 重跑本任务 pytest 命令及 `uv run --frozen python -m pytest tests/agent/test_plugin_execution_gate.py tests/integration/test_plugin_approval_execution.py -q`。用受控本地 stdio Server 和 HTTPS 服务断言重复发现次数为 0、三种授权注册分支、账号隔离、失效调用未派发。本任务无删除项。
- [ ] **提交与推送** 提交 `feat(agent): load plugin skills and thread-scoped MCP`，推送 005 并核对远端 SHA。

## 任务 5 · 独立插件仓库和正式签名制品

本节路径以 `D:/AI/opendesign-plugins/` 为根，OpenDesign 中的跟踪记录单独标明。

**交接**　消费任务 3 的设置 JSONL 与任务 4 的 Agent 发行 Schema。提供官方市场签名制品及不可变摘要，供任务 6、7 使用。

- [ ] **编写回归** 新增 `plugins/rhino/connector/tests/connector/test_setup.py` 的 `test_setup_reports_unloaded_bridge`，核对选择目标和可显示原因。新增 `plugins/dlubal-rfem/connector/tests/test_setup.py` 的 `test_setup_matches_complete_build_without_reading_key`，核对构建号匹配、无匹配时说明原因、准备阶段凭据读取次数为 0。扩展 `tests/test_artifact_binding.py`，断言篡改的 setup 或 Server 引用不能进入已签名市场视图。
- [ ] **确认失败** 仓库根运行 `python -B -m unittest discover -s tests -p test_artifact_binding.py -v`，从两个 connector 根分别运行 `uv run --frozen --extra test python -B -m pytest tests/connector/test_setup.py -q`（Rhino）与 `uv run --frozen --extra test python -B -m pytest tests/test_setup.py -q`（RFEM）。确认新增包合同或设置行为缺失时失败。
- [ ] **修改** `scripts/{import_contracts,build_artifact,verify_artifact,generate_marketplace,generate_stable_view,sign_marketplace}.py`、`.github/workflows/{verify,release-plugin}.yml`、`docs/releasing.md` 与 `AGENTS.md`。复用当前签名信任链和发行序号机制，消费 Agent owner 的签名包合同。用导入器更新 `schemas/owner-contracts.json` 和受影响生成 Schema。由签名发行管线生成 `.agents/plugins/{marketplace.json,marketplace.snapshot.json}` 与 `published/<id>/`。在受控发布位置托管任务 4 的 CIMD 文档，若采用现有仓库 Pages，则从该仓库 `docs/oauth/clients/` 生成和发布。
- [ ] **改发行端的一包单版本假设** 修改 `scripts/publisher_signing.py`、`scripts/{generate_marketplace,generate_stable_view,sign_marketplace}.py` 和 `tests/{test_market_update,test_marketplace_generation,test_publisher_signing,test_contract_import}.py`。保留每包一个推荐版本的目录展示，为授权的历史版本保留独立的签名绑定及版本化视图。验证每个候选的原始制品与签名，推荐版本变更仍推进发行和市场序号，撤销独立落到具体制品。把 `publisher_signing.py` 中旧 Tauri owner／公开信任策略路径切到任务 2、4 的 Agent owner，继续检查摘要。新市场的可选版本必须使用新运行合同。用两个授权版本和一条撤销记录做发行端与 Agent 安装端对账。同步复核 `.github/workflows/{release-skill,retire-skill}.yml` 与 `scripts/{build_skill_artifact,verify_skill_artifact,sign_skill_artifact}.py` 的调用方，技能仍走同一市场合同；涉及旧 Schema 的入口随之替换。
- [ ] **Rhino** 新增 `plugins/rhino/mcp.json`、`plugins/rhino/connector/rhino_mcp/setup.py` 与 `plugins/rhino/connector/tests/connector/test_setup.py`。修改 `plugins/rhino/plugin.json`、`packaging/release-input.json`、`connector/rhino_mcp/{server,software_connection}.py` 与 `connector/scripts/{build_plugin,build_release}.py`。对应目录均在 `plugins/rhino/`。设置入口检测 Rhino 实例，安装并记录 Bridge 归属，提供启动／加载／版本问题的诊断和处理。Bridge 源码与测试留在 `plugins/rhino/native/`，接口确需调整时原地修改 `native/{BridgeServer,BridgeController}.cs` 和对应 native 测试。
- [ ] **Dlubal RFEM** 新增 `plugins/dlubal-rfem/mcp.json`、`plugins/dlubal-rfem/connector/dlubal_rfem_mcp/setup.py` 与 `plugins/dlubal-rfem/connector/tests/test_setup.py`。修改 `plugins/dlubal-rfem/plugin.json`、`packaging/release-input.json`、`connector/packaging/{runtime-lock,configuration.schema}.json`、`connector/scripts/build_plugin.py`、`connector/dlubal_rfem_mcp/{__main__.py,core/server.py,rfem/software_connection.py}`，均位于该包根。完整构建号检测、依赖配对、组件准备及诊断归包内，候选项走通用选择。依赖准备不读取 API Key。只读 Service 工具沿用既有工具名和合同。
- [ ] **接通包内标准 stdio** Rhino 的 `connector/rhino_mcp/server.py` 及 RFEM 的 `connector/dlubal_rfem_mcp/{__main__.py,core/server.py}` 当前使用旧 HTTP 运行路径。分别让签名包的 `mcp.json` 指向构建器产出的 Windows stdio 入口，应用包内已保存的连接绑定。为两个 connector 的 `pyproject.toml` 和 `uv.lock` 核对入口与依赖变化。验包前用真实 stdio 客户端在两个构建目录跑 `initialize`、`tools/list` 和关闭，stdout 只写 MCP 消息，退出后无遗留进程。将旧 bootstrap 中仍负责软件会话、Bridge 鉴权或操作结果核对的职责移入对应包现有模块，再移除旧 Host 控制通道。Rhino 的 Yak 操作及卸载归属由包内设置实现，复用原生 Bridge 协议。
- [ ] **纯技能包** 修改 `plugins/dlubal-rhino/plugin.json` 与 `plugins/dlubal-rhino/skills/rhino-to-rfem-structural-model/SKILL.md` 的发行和引用接线，按官方市场签名分发。技能安装只走同一市场包流程。
- [ ] **删除** `plugins/rhino/connector/rhino_mcp/managed_bootstrap.py`、`plugins/dlubal-rfem/connector/dlubal_rfem_mcp/managed_bootstrap.py` 和各自的 `test_managed_bootstrap.py`。替换旧 Host 控制、握手、通道生成后，对这两个 Python 包中的 `_{connector_channel,connector_control,connector_process}.py`、仓库的 `scripts/generate_connector_{channel,control,process}.py`、`scripts/templates/connector_{channel,control,process}.py.tmpl` 和 `tests/test_connector_{channel,control,process}_generation.py` 逐项核对调用方并删除旧协议独占文件。保留本机软件通信和执行保障所用的 Bridge 合同。
- [ ] **确认通过** 仓库根运行 `python -B -m unittest discover -s tests -v`。两个 connector 根分别运行 `uv run --frozen --extra test python -B -m pytest -q`，Rhino 原生组件运行 `dotnet test plugins/rhino/native/tests/RhinoMcpBridge.Tests.csproj -c Release -p:RestoreLockedMode=true`。新增设置用例、发行合同和已有只读工具回归均须通过。
- [ ] **提交包源码** 独立仓库提交 `feat(plugins): ship portable Rhino and RFEM packages`，推送 `main` 并核对远端 SHA。签名工作流以该提交为输入。
- [ ] **签名候选** 按现有发布流程核对版本、签名与候选市场序号，记录制品摘要、候选和预计切换的正式目录。现有签名操作产出审阅材料，正式目录更新由任务 6 在切换时按发布流程执行。任务 7 只安装正式目录中可获取的签名版本。若未能取得目标制品，记录具体发布阻塞，原生验收保持待完成。
- [ ] **提交与推送** 在 OpenDesign 将该任务的源码 SHA、市场快照和制品摘要记录到本计划，提交 `docs: record signed portable plugin artifacts`，推送 005 并核对远端 SHA。

任务 5 签名候选记录（2026-11-14）

- 插件仓库签名工作流提交 `9b5db94060bc4edb10be894862161c7fbda1bfe0`。Rhino 0.1.20 归档 SHA-256 为 `af369bbbf94c2eba5cc8d40062ee8e00757282584cc3402206a87f34847d902a`。RFEM 0.1.4 归档 SHA-256 为 `675f50a12478b3db752448c40a28886f603999787a9f60392747022ccfa52dcb`。
- [市场签名审阅](https://github.com/XIAOYUGAN666/opendesign-plugins/actions/runs/43541209356) 通过。序号 9 的 Agent 快照 SHA-256 为 `156f8e07035de3136dc8f0873545bcd720a23fbc9351c6f89d4f9d9ba062100d`。当前正式目录仍为序号 8，两件制品仍为草稿。
- Rhino connector 回归 455 项通过、20 项跳过。RFEM connector 回归 207 项通过、3 项跳过。RFEM Service 合同测试验证一次应用信息查询和一次连接关闭，未调用本机 RFEM Service。Rhino 多 Thread 下的 Bridge 连接、旧宿主退役仍待完成。
- Rhino 后续提交 `f445e6892e39ba2b3a3da213a892ee4581b815ba` 重建 Bridge 与 0.1.20 归档，归档 SHA-256 为 `add39a65ad8a3f16ac605311817bb7738d5c5362bb0de4b5a61a7b435215c382`。连接器回归 456 项通过、20 项跳过，双会话回归覆盖独立发现及 Bridge 未加载时的工具错误。[制品签名](https://github.com/XIAOYUGAN666/opendesign-plugins/actions/runs/43549379551) · [市场签名审阅](https://github.com/XIAOYUGAN666/opendesign-plugins/actions/runs/43549890218)。新序号 9 Agent 快照 SHA-256 为 `8e4a77dab463785628809087b3eeb0c4fc1cfd663de6a7617dfd7022b5c35f4f`，由 Agent 的正式信任配置通过验证。Rhino 与 RFEM 仍是草稿，原生软件工具调用尚未验收。

## 任务 6 · Desktop 接线和旧宿主一次切换

**交接**　消费任务 2–4 的 Agent 能力和任务 5 的签名包。交付单一生产运行时、Desktop 生成客户端、聊天操作及真实应用构建，供任务 7 使用。

管理路由约定如下。路径均在 `/plugin-runtime` 下，包、Skill、Server 和工具 ID 由 Agent 分配或校验。

| 文件 | 方法、路径及返回值 |
| --- | --- |
| `catalog.py` | `GET /catalog` 读目录，`POST /catalog/refresh` 显式刷新，`GET /packages/{pluginId}` 读详情和可选版本，`GET /packages/{pluginId}/assets/{assetId}` 读取清单授权的图标等资源。 |
| `packages.py` | `POST /packages/{pluginId}/operations` 接收安装、更新、选装版本或卸载意图。卸载确认先 `GET /packages/{pluginId}/uninstall-preview` 读取清单。操作用 `GET /operations/{operationId}` 读取进度，`POST /operations/{operationId}/actions` 提交选择、继续、取消或重试。 |
| `configuration.py` | `GET /packages/{pluginId}/configuration` 读已保存值，`PATCH /packages/{pluginId}/configuration` 按目标和期望版本保存一项配置或偏好。 |
| `skills.py`、`mcp_status.py` | `GET /skills`、`GET /skills/{skillId}` 读目录及预览，`GET /threads/{threadId}/mcp` 返回已有会话投影。 `PUT /threads/{threadId}/mcp/subscriptions/{subscriptionId}` 与 `DELETE /threads/{threadId}/mcp/subscriptions/{subscriptionId}` 随现有 Thread 生命周期登记与释放客户端订阅。 |
| `oauth.py`、`credential_slots.py` | `POST /packages/{pluginId}/servers/{serverId}/oauth` 发起浏览器授权，状态由插件详情读取。 `POST /packages/{pluginId}/credential-slots/{slotId}/validate` 只允许现有 Tauri principal 验证签名槽位。 |

- [ ] **编写回归** 在 `apps/desktop/tests/e2e/local-plugin-runtime.spec.ts` 和 `apps/desktop/src/components/chat/__tests__/thread-mcp-status.test.tsx` 固定新管理入口、加号和 `/mcp` 只读取投影，以及迟到响应不污染新 Thread。迁移 `apps/backend/agent-server/tests/integration/test_plugin_task_end.py` 的「结束任务」断言，检查重复意图只处理一次、已派发未确认继续核对、重连可查结果。扩展 `apps/desktop/src/lib/agent-server/__tests__/http-transport.test.ts` 验证生产 Desktop 使用新路由。
- [ ] **确认失败** 在 Desktop 根运行 `pnpm test --runTestsByPath src/components/chat/__tests__/thread-mcp-status.test.tsx src/lib/agent-server/__tests__/http-transport.test.ts`，在 Agent 根运行 `uv run --frozen python -m pytest tests/integration/test_plugin_task_end.py -q`。新投影及新路由断言在旧代码上应失败。
- [ ] **管理 HTTP** 在 `apps/backend/agent-server/` 新增 `app/control_api/plugin_runtime/{__init__,catalog,packages,configuration,skills,mcp_status,oauth,credential_slots}.py`，同一提交替换旧同名 Python 模块。管理 HTTP 基路径为 `/plugin-runtime`，分别提供市场和安装视图、版本与操作进度、选择／取消／继续、配置与启停、Skill 目录／预览、已有 Thread MCP 状态、Server OAuth 和窄凭据槽位验证。包操作按操作 ID 查询，偏好保存回执带配置版本，状态查询只读已有会话投影。修改 `scripts/export_plugin_runtime_openapi.py`，从 Starlette 路由的 Pydantic 合同导出 DTO 与 route inventory。用 `tests/integration/test_local_plugin_runtime.py` 核对权限、返回 DTO、重复选择、进度恢复、只读状态和禁用旧接口。
- [ ] **迁移聊天结束任务接口** 新增 `apps/backend/agent-server/app/control_api/thread_execution.py`，通过现有线程认证提供 `POST /threads/{thread_id}/execution/end` 与 `GET /threads/{thread_id}/execution/end`，沿用现有结束请求和结果 DTO、请求 ID 和审批执行语义。把旧路由中的 Run／审批协调接到新 scope 和现有执行 journal，再移除 Host 引用。修改 `app/control_api/app.py` 的路由装配和 Agent 合同导出，Desktop 的 `src/lib/plugins/agent-client.ts` 和 `src/lib/agent-server/http-transport.ts` 切到新路径。迁移 `src/lib/plugins/__tests__/agent-client.test.ts` 和 `tests/integration/test_plugin_task_end.py` 的调用断言，旧插件路由随宿主退役。
- [ ] **保住普通聊天的权限档位** 解除 `apps/backend/agent-server/app/security/auth.py::_capture_permission_profile` 对旧 `public_preferences()` 的依赖，复用 `app/control_api/permission_profile.py` 已使用的权限档位存储接线和 `app/permission_profile/repository.py`。只移除旧插件偏好 Store namespace 的授权，保留权限档位、Workspace 和其他现用命名空间。检查 `app/security/run_requests.py` 的结束任务意图校验。在 `tests/agent/test_application_permission_profile.py`、`tests/agent/test_run_requests.py` 与 `tests/integration/test_permission_profile_restart.py` 验证零安装、旧宿主不存在时普通聊天仍读取真实权限档位，审批继续按原规则工作。
- [ ] **接通 Thread 订阅和引用** 修改 `apps/desktop/src/lib/agent-server/thread-list-adapter.ts` 和 `apps/desktop/src/components/MyAssistant.tsx`，在创建或恢复真实远端 Thread 后通过现有 Agent 客户端登记订阅，切换、断开或销毁时只释放同一订阅。若 SDK 没有可用的关闭通知，使用幂等 PUT 续订和 Agent 过期回收；已有聊天订阅负责续订，MCP 状态读取不参与。向现有 Run 请求传递验证过的不透明引用 ID，接在 `apps/backend/agent-server/app/security/{run_requests,auth}.py` 和 `app/agent/params/context_schema.py` 的既有请求边界，由 admission 决定等待哪些 Server。`/mcp` 和目录 GET 只读取状态。扩展 `apps/desktop/src/lib/agent-server/__tests__/thread-list-adapter.test.ts`、`apps/desktop/src/components/__tests__/MyAssistant.test.tsx` 和 Agent 会话测试，覆盖新建、切换时迟到响应、重连及正常消息无等待。
- [ ] **Agent 接线** 在 `apps/backend/agent-server/` 修改 `app/control_api/{app,auth}.py`、`app/agent/{agent,approval_state}.py`、`app/security/{auth,approval_resume}.py`、`app/agent/params/middleware/approval/middleware.py`、`app/agent/params/skills/{factory,paths}.py`、`app/agent/plugin_runtime/{__init__,execution_gate}.py`，接入新 service、Run scope 和当前执行门。启用新 `app/control_api/plugin_runtime/__init__.py`。切换前按 Spec 收尾旧已派发调用并保留聊天历史。删除旧 `app/control_api/{plugin_runtime,skill_runtime}.py`、`app/agent/plugin_runtime/{catalog,composition,connections,discovery,host_contract_generated,preferences,publication,registry,run_scope,types}.py` 的旧实现，以及 `app/agent/params/skills/{registry,reload}.py`、`scripts/export_skill_runtime_openapi.py`。删除旧模块的专用测试，迁移仍适用的审批和执行门回归。
- [ ] **Tauri 接线** 在 `apps/desktop/src-tauri/` 修改 `src/lib.rs`、`src/agent_server/{commands,lifecycle}.rs`、`src/plugins/mod.rs`、`build.rs`、`capabilities/default.json`，注册原生凭据命令并生成对应 permissions。复用 `src/agent_server/http_transport.rs` 的现有 Agent origin 和身份注入。路由权限由 Agent control API 校验。删除旧 `src/plugins/{manager,manager_installed_tests,commands,acceptance,operation,presentation,local_skill_package,skill_files,skill_preferences}.rs` 和 `src/plugins/{host,dlubal_rfem,rhino}/`、`src/skills/`，删除 `tools/export_plugin_contract.rs`、退役的 `resources/plugins/` 与对应旧命令权限、宿主专用 tests。通过实际命令和模块引用逐项对账，避免删到仍在使用的凭据、通用 Agent HTTP 或 Bridge wire 合同。
- [ ] **Desktop 目录及管理** 在 `apps/desktop/` 新增 `src/hooks/{use-plugin-catalog,use-plugin-preferences,use-plugin-operations}.ts`。修改 `src/app/{layout.tsx,plugins/layout.tsx,plugins/page.tsx,plugins/skills/page.tsx}`、`src/components/app-sidebar.tsx`、`src/components/plugins/catalog-{header,card,skeleton}.tsx`、`src/components/plugins/plugins/{plugins-page,plugin-item,plugin-detail,plugin-detail-page,plugin-icon,plugin-presentation,overview-list,plugin-actions,plugin-operation-progress,plugin-runtime-provider,plugin-configuration-panel,plugin-skills-panel,plugin-tools-panel}.tsx`。原布局、搜索、图标、概览和弹窗继续使用。详情现有操作区处理安装、选择、Windows 授权、继续更新和卸载确认，设置弹窗显示包声明字段及安全凭据，管理权限区展示 Server、OAuth 和已有工具的开关与策略。首轮工具发现前可配置 Server，发现后可配置单项工具。
- [ ] **迁移现有资产和链接** 在 Agent `app/control_api/plugin_runtime/catalog.py` 提供带类型和尺寸限制的已验证资源。Desktop `src/components/plugins/plugins/{plugin-icon,plugin-presentation}.tsx` 通过新客户端读取，外链由现有系统浏览器入口打开并校验 scheme。用 `src/lib/plugins/__tests__/agent-client.test.ts` 及现有详情测试覆盖资源越界拒绝、连接器实际图标与旧 `read_plugin_asset`、`open_plugin_link` IPC 退役。
- [ ] **Skills 与 Composer** 在同一 Desktop 根，移动 `src/components/plugins/skills/local-packages-page.tsx` 的市场内容至 `skill-packages-page.tsx`，删除旧文件和本机导入分支。修改 `src/components/plugins/skills/{skills-page,skill-preview-dialog}.tsx`、`src/components/plugins/composer-package-menus.tsx`、`src/components/MyAssistant.tsx`、`src/hooks/use-package-skill-references.ts`、`src/components/assistant-ui/elements/{thread.aui,composer-trigger-popover.aui}.tsx`，新增 `src/components/chat/thread-mcp-status.tsx`。加号菜单保留整行高亮、token 间隙、五项高度和溢出滚动。保留附件上传。Skill 默认图标和连接器包图标各沿其来源。技能行无来源标签。`/` 可选技能及进入 `/mcp`，保留草稿和附件，MCP 子列表读取当前 Thread 已有状态与失败原因。`@` 引用插件，`+` 只写全局启停。
- [ ] **合同与清理** 修改 `src/lib/plugins/{agent-client,catalog-model}.ts`、`src/lib/agent-server/http-transport.ts`、`scripts/generate-plugin-contracts.mjs`、`scripts/native-agent-http.mjs`、`package.json`，重新生成 `src/lib/plugins/generated/` 的 Agent 合同和 scoped HTTP 合同。删除 `src/hooks/use-plugin-lifecycle.ts`、`src/lib/plugins/{client,local-packages}.ts`、生成的 Host DTO、`scripts/generate-skill-contracts.mjs`、`src/lib/skills/` 的旧发布专用客户端和 DTO、所有 `plugin-host-client` 导入。将 `src/lib/plugins/{browser-fixture,e2e-client,package-e2e-client}.ts` 中仍需的确定性测试数据改为新 Agent 合同，删去旧 Host fixture 分支。用 `rg` 核对生产代码和生成器没有旧发布、lease/drain、独立技能导入或兼容入口。
- [ ] **新增和调整测试** 新增 `tests/e2e/local-plugin-runtime.spec.ts` 与 `src/components/chat/__tests__/thread-mcp-status.test.tsx`。修改 `src/components/plugins/__tests__/{plugin-detail,plugin-feedback}.test.tsx`、`src/components/assistant-ui/elements/__tests__/composer-references.test.tsx`、`src/lib/agent-server/__tests__/http-transport.test.ts` 与 `scripts/__tests__/generate-plugin-contracts.test.mjs`。将 `src/components/plugins/__tests__/local-packages-page.test.tsx` 移到同目录的 `skill-packages-page.test.tsx`。覆盖插件详情、更新、卸载、启停、同名技能和 Composer 键盘／输入法／草稿，以及真实构建入口没有旧 IPC。
- [ ] **退役测试清单** 删除 `apps/backend/agent-server/tests/agent/test_plugin_{registry,publication,preferences,maintenance_projection,connections,contract_schema}.py` 和 `apps/backend/agent-server/tests/integration/test_{plugin_snapshot_feasibility,plugin_runtime_control_api,plugin_maintenance_race,skill_runtime_control_api,skill_runtime_restart}.py` 的旧协议断言。将 `test_plugin_execution_gate.py`、`test_plugin_approval_execution.py`、`test_plugin_logical_scope.py` 中仍适用的审批、冻结和防重放用例接到新接口。删除 `apps/desktop/src-tauri/tests/plugin_{agent_connection,agent_connector_drain,catalog_trust,configuration,contracts,download,download_network,host_boundaries,installer,lifecycle,local_import,maintenance,manager,manifest,marketplace,native_peer,presentation,rhino_bridge_control,rhino_pipe_windows,rhino_release,rhino_software,rhino_yak,secrets,skill_operations,skill_preferences,skill_record,software_detection}.rs` 中只验证退役宿主的文件。签名与安装回归接到 Agent，RFEM/Rhino 专用行为接到包，凭据回归接到任务 3 的 `plugin_credentials.rs`。按任务 1 引用清单对账剩余 fixtures 与支撑脚本，删除只供退役接口使用的文件。
- [ ] **同步 CI 与架构** 更新 `.github/workflows/build-rhino-plugin.yml` 与 `apps/backend/agent-server/tests/settings/test_plugin_consumer_workflow.py` 的路径过滤、合同与测试入口。更新固定的插件仓库 SHA 到任务 5 实际提交，并移除 `provider/.venv`、已退役 Rust tests 等旧路径。把 `apps/backend/agent-server/tests/integration/test_rhino_release_process.py` 接到新 stdio 构建制品，保留原生 Bridge 测试。更新主仓库 `AGENTS.md`、`apps/backend/agent-server/{AGENTS.md,docs/architecture.md}`、`apps/desktop/{AGENTS.md,src/AGENTS.md,src-tauri/AGENTS.md,docs/architecture.md,docs/frontend-engineering.md,docs/tauri-engineering.md}` 与 `docs/architecture/{overview,target-architecture,plugin-delivery}.md`。更新 `docs/development/{setup,testing}.md` 的实际启动、合同生成、测试和验收说明。状态文档在任务 7 写入真实结果。
- [ ] **确认通过** 重跑本任务 focused 用例。Agent 运行 `uv run --frozen python -m pytest -q` 及作用域要求的 lint/type 检查。Tauri 根运行 `cargo fmt --check`、`cargo clippy --all-targets -- -D warnings`、`cargo test` 和 `cargo check`。Desktop 根运行 `pnpm run check:plugin-contracts`、`pnpm run check:agent-http-contracts`、`pnpm run typecheck`、`pnpm test`、`pnpm run lint`、`pnpm run format:check`、`pnpm run build`、`pnpm run test:e2e`。确认生成合同无差异，新增和既有受影响回归通过。真实 Tauri 先验证启动、打开插件页面、普通聊天和新 HTTP 接线。
- [ ] **提交与推送** 提交 `feat(desktop): switch to the agent-owned plugin runtime`，推送 005 并核对远端 SHA。
- [ ] **切换正式市场** 用任务 5 已签制品和当前正式快照摘要完成市场发布，核对新目录和授权版本可通过匿名下载校验。此发布由独立仓库负责，结果进入任务 7 的 005 验收提交。发布前验证现用客户端遇到新合同的实际行为，并协调新应用和新快照切换窗口。发布完成后用新构建走正常插件页安装。签名候选、代码切换和正式市场发布分别记 SHA 与状态。

## 任务 7 · 真实 Tauri MCP 验收、收尾与清理

**交接**　消费任务 1 的基线、任务 5 的签名制品和任务 6 的真实构建。交付各层验收证据、清理结果和远端 005 最终 SHA。应用源码或制品修复按对应任务的测试与发布规则重跑。

- [ ] **启动真实应用** 在 `D:/AI/Opendesign/apps/desktop` 运行 `pnpm run tauri dev`。确认连接本次构建的 Windows WebView 与真实 Agent Server。用 Tauri MCP 的 `list_devices`、`driver_session` 连接，再用 `webview_dom_snapshot`、`webview_interact`、`webview_keyboard`、`webview_wait_for`、`webview_screenshot` 驱动正常 UI。记录 App 与 Agent 提交、市场序号、制品版本和摘要。用专用测试数据验证中断、清空卸载、批量开关与竞态。复用 `src-tauri/src/agent_server/launcher.rs` 的现有 debug 测试状态目录入口，核对该目录确实接管新插件存储，并用独立测试包身份区分凭据槽位。需要操作系统交互时，在同一测试现场完成 Windows UAC 或外部软件操作，并记为原生交互。Playwright、手工调后端、直接调用 MCP 或截图各自只能证明对应层。
- [ ] **Rhino** 在插件页面从官方市场安装签名包，核对检测到的 Rhino 和 Bridge 的实际准备结果。先验证 Rhino 未启动或 Bridge 未加载时包返回的原因，再启动 Rhino 并打开一次性受控测试文档。通过新聊天的 `/mcp` 核对该 Thread 的 Server 与工具，发送 `@Rhino`，在聊天正常路径调用一次 `get_document_summary`，核对实际文档摘要。停用后开新聊天核对该工具不可用，再启用验证有效配置。记录 UI 状态、MCP 就绪、实际工具结果三层证据。
- [ ] **Dlubal RFEM** 在插件页面从官方市场安装签名包，核对本机完整构建号与包选定的 `dlubal.api` 版本。打开现有设置弹窗核对已保存 Key 的「已配置」状态，留空继续使用该 Key。通过新聊天 `/mcp` 和 `@Dlubal RFEM` 走正常调用路径，只执行一次 `get_rfem_application_info` 的 Service 应用信息查询和必要连接清理。记录真实 Service 成功或原始安全错误分类。若遇到配额或授权失败，区分安装、MCP 工具发现和 Service 查询，停止重复消耗额度。验收不运行模型写入、计算或脚本工具。完整卸载验证使用受控签名测试包／专用测试数据，避免在验收开始前删除现有 RFEM Key。
- [ ] **验收安装与版本操作** 用官方签名测试包验证唯一／多实例、UAC 同意与取消、选择和恢复。选装较早授权版本。注入组件写入后更新失败，核对新 Run 暂无该插件，继续更新可恢复。用同一测试包验证卸载清除配置、私有数据、API Key 和 OAuth，重装后从头设置。
- [ ] **验收会话与审批** 在聊天运行、待审批及已派发时分别执行更新、卸载或选装。核对操作立即进入自己的流程，旧待审批工具失效后返回普通工具失败，原聊天继续。比较两个 Thread 的 MCP 会话 ID 和发现次数。宽限期内返回复用，超期回收。验证同进程重连可继续审批，重启后旧请求失效。
- [ ] **验收前端和包独立性** 在同一 OpenDesign 构建安装一个主程序未引用的签名包 ID，验证目录、设置和调用。对照原生基线检查浅色、深色、窄窗口、加号菜单五项高度、长标题、键盘和输入法。核对市场同名 Skill 独立、无来源标签，旧上传入口已去掉，聊天附件上传仍正常。`/mcp` 保留草稿和附件，显示该 Thread 已知不可用原因。
- [ ] **验收彻底切换** 在存在旧安装和独立技能数据的专用测试状态目录启动新构建，核对旧 Host IPC、发布同步及旧配置读取次数均为 0。复查开关回执和真正下一次 Run 的配置版本，以及真实「结束任务」仍可查原结果。
- [ ] **量测开关** 在有至少 20 个受控官方签名包和 100 项 Skills 的真实 WebView 中，分别对插件、Skill、MCP Server、工具开关做暖态每类每方向 50 次。以 WebView 同一单调时钟从提交 HTTP 到解析已保存回执计时，用 `configurationVersion` 与 Agent Run 准入对账，目标 p95 ≤ 200 ms。由测试跟踪区分该请求的签名校验、安装日志、全量发布、Skill 正文读、MCP 初始化和就绪等待，调用数各为 0。后台 MCP 冷启动单独计时。输出至少包含方向、样本数、p50、p95、失败数及可重复的操作路径。
- [ ] **证据落位** 修改 `docs/status.md` 与 `docs/development/testing.md`，记录实际通过、失败和环境阻塞。更新 `apps/desktop/tests/e2e/dlubal-rfem-plugin-tauri-checklist.md` 的当前入口和结果区，区分历史 Host 结果。Rhino、通用插件流程及开关测量的本轮结果记录在本文任务 7 下。保留脱敏结果摘要，临时截图和原始日志清理前提取需要的证据。
- [ ] **登记与清理本轮产物** 从任务 2 开始为本轮创建的路径和版本登记归属，包括插件暂存／缓存目录、签名候选输出、Desktop 测试构建和测试结果目录。结束时关闭本轮启动的 Tauri／Agent／测试进程，按登记表移除一次性测试和探针脚本、测试账户或服务实例、临时测试文档、原始截图和日志、临时市场包及签名候选输出、旧开发版本、解包目录和本轮生成的编译／测试缓存。测试包走产品卸载流程。在本轮构造的版本中，本机只留 OpenDesign 与交付插件各自的最新可用版本。正式市场继续提供已授权的历史版本。保留代码库常规回归测试、真实用户数据以及与本轮无关的产物。
- [ ] **删除失败时处理** 先检查文件占用和归属。必要时把核验后的绝对路径白名单写入本轮临时目录中的一次性 PowerShell 脚本，用 `Remove-Item -LiteralPath` 处理。递归删除前解析最终路径，确认位于登记的根内并检查重解析点。执行后用 `Test-Path` 核对，退出脚本后再删除脚本，并核对脚本路径已消失。脚本与产物均不提交。最终核对本机最新版、剩余路径、监听端口和本轮进程。删除受阻时记录确切路径与系统原因。
- [ ] **确认通过** 在根运行 `pwsh -NoProfile -File scripts/check-docs.ps1` 及路径级 `git diff --check`。核对制品摘要与 Tauri 记录一致、全部 Spec 验收项均有通过或具体阻塞证据，并核对本轮一次性路径已消失。
- [ ] **提交与推送** 提交 `docs: record native plugin runtime acceptance` 与必要的已跟踪清理变更，推送 005 并核对远端 SHA。

## Spec 覆盖核对

### 任务 7 实测记录

- 正式包诊断已完成。官方市场序号 10（插件仓库 `5fe0b6b0245022570f79120592adfd3099f68ece`）发布 Rhino 0.1.21 和 Dlubal RFEM 0.1.5。两个档案的发行签名与匿名下载摘要均已核对。真实 Windows Tauri 从已安装页进入插件详情，刷新市场并分别点「更新」，两包均完成本机组件准备。Rhino 设置弹窗在应用关闭时显示「请启动 Rhino」，在启动但 Bridge 未加载时显示「Bridge 尚未加载」，随后显示「已连接 Rhino 8，Bridge 握手成功。」RFEM 设置弹窗将 Key 留空并沿用本机已保存凭据，仅执行一次只读 Service 查询，显示「已连接 RFEM 6.14.0013.249，dlubal.api 2.14.13，Service 查询成功。」两条诊断均走签名包内设置入口。
- Desktop 设置随安装版本变化重新读取能力，显示包返回的成功及失败消息。Rhino 更新后第一次打开设置曾命中旧配置，重载后完成原生诊断验收，版本变化的刷新由 Desktop 回归固定。临时构建、匿名下载副本、签名审查副本和测试进程已清理。OpenDesign 的两包缓存仅保留本次最新版，Rhino 外部 Yak 的既有版本目录由 Yak 管理。

- 使用真实 Windows Tauri 和临时签名包，组件准备期间通过 WebView 原生管理请求取消。状态回执与详情读回均为 `cancelled`。继续沿用同一操作 ID，设置脚本确认 `reconcile=True` 后完成。首次启用重试另经故障注入，确认不进入文件准备或设置脚本。原生设置弹窗已显示临时签名包返回的本机诊断。
- GPT-6 Luna 的真实聊天在 `/mcp` 显示包、Server、就绪状态及 `task7_read`，可从原浮层返回。同一聊天产生一项真实待审批，通过 Tauri IPC 调用现有结束任务接口，回读 `ended` 并核对请求 ID 相同。本次结束任务使用原生 HTTP 路径验收。
- 正式包诊断在真实 Windows Tauri 中复核了官方市场序号 9 安装的 Rhino 0.1.20 与 Dlubal RFEM 0.1.4。两个详情配置均返回 `diagnosticsAvailable: false`，现有管理接口返回 `type: unsupported`。正式签名清单只声明设置入口的命令及参数。下一次正式包验收需要包内实现并声明诊断、更新发行校验、重新签名和批准发布。旧的通用诊断通过临时签名包验收，设置凭据链路通过匿名管道及声明槽位的自动回归验证。
- 同名 Skill 的 Composer 引用通过真实 Windows Tauri 验收。在隔离市场中顺序安装两个一次性签名包后，输入 `/task7` 同时出现两项 `task7-same`。依次点选两个选项，输入框同时保留两个同名标签，其引用 ID 分别为 `plugin-e4fca25fc58a9f65--task7-same` 与 `plugin-3f3deeeea1bc7482--task7-same`，各自对应正确安装包。两个包经产品卸载均完成，技能目录读回为空。测试状态目录、探针和隔离数据库已删除。
- 带附件的 `/mcp` 通过真实 Windows Tauri 验收。通过 WebView 剪贴板事件添加合成文本附件，输入已有草稿和斜杠，点选 MCP 状态，看到当前 Thread 的正式包 Server 和已发现工具。状态面板打开及点返回后，原草稿文字与附件卡片均仍在。验证结束移除草稿和附件，全程未发送消息。合成 PNG 曾触发上传失败，正式验收使用正常显示的文本附件。
- 真实 Tauri 的管理接口分别预览两个来自不同签名包的同名 Skill，正文各自正确，关闭一个不会关闭另一个。GPT-6 Luna 的 Thread 对同一包读到两个 Server，`failed-probe` 为 `mcpConnectionFailed`，`probe` 就绪并实际调用返回 `TASK7-V1-TOOL`。在同一 Thread 内关闭再开启 `probe`，开启保存回执 53.9 ms，从回执到状态首次可见就绪 135.5 ms（包含 25 ms 间隔的轮询）。这是一组独立样本。
- 原生复验在真实 GPT-6 Luna 聊天等待工具审批期间关闭测试 Server，再允许一次。未派发的工具在自己的展开卡片内显示 `toolBindingUnavailable`，后续模型调用仍使用 GPT-6 Luna。审批提交失败移到顶部 Toast，覆盖原审批仍可重试的 Desktop 自动测试。隔离测试聊天、数据库、签名制品和源码探针均已清理。

- Windows 卸载修复后的原生复验使用 GPT-6 Luna、专用签名 stdio 包和真实 Tauri。工具已派发且进程仍占用原文件时，卸载在 12.6 ms 受理，首次读到完成为 151.5 ms。成功回执时旧工具尚未返回，当前安装和 MCP 列表已移除。同版本随即成功安装到新路径。释放旧工具后，原聊天收到真实成功结果 `TASK7-V1-TOOL` 并正常完成。Agent Server 自动删除旧缓存和私有目录，新安装文件完整。全程未重试卸载。

- 并发补验使用真实 Windows Tauri、GPT-6 Luna 和受控签名包的标准 stdio 工具。普通聊天仍在生成时，更新 1.0.0 → 2.0.0 在 21.1 ms 内受理，更新完成，聊天也完成原回复。等待审批时更新在 22.2 ms 内受理并完成；原聊天点「允许一次」后，旧工具未派发，产生普通错误 `toolBindingUnavailable`，聊天继续生成正文。工具已派发时卸载在 13.2 ms 内受理，包入口立即执行卸载，随后首次卸载返回 `pluginOperationFailed.uninstall`；仍在运行的 Windows stdio 子进程持有包内可执行文件。释放受控工具后，原聊天收到真实成功结果，原卸载操作重试完成。这组证据验证了独立受理、旧调用失效及原聊天继续，已派发时一次卸载完成未通过。

- UAC 复验使用真实 Windows Tauri 和临时签名包。用户点「否」后，原操作在 `prepare` 返回 `elevationCancelled`。包文件和待准备记录保留，没有脚本事件或组件标记。重试同一个操作后完成。签名脚本记录 `reconcile=True` 且确认管理员权限，组件标记出现，待准备记录消失。


- 开关阶段补验使用真实 Tauri WebView 的生产 IPC、Agent Server 配置接口和临时签名包 `task7-tools-final`。每类开、关各一次，8 次保存均成功。插件、Skill、MCP Server、工具分别耗时 13.3／14.5、12.1／12.0、13.8／14.1、13.4／12.6 ms（关闭／开启）。每类请求内市场与发行验签、压缩包摘要、操作日志扫描、技能正文读取、MCP 初始化及就绪等待调用均为 0。旧全量发布入口已移除，配置请求写入偏好并返回版本。插件与 MCP Server 一共发起 4 次后台刷新，开启时各产生一次 MCP 初始化和工具发现。一次插件关闭的后台工作在 HTTP 响应开始前已执行一次安装记录枚举，其他请求均为 0。最后回执版本 12，与同一 Thread 的下一次 GPT-6 Luna Run 准入版本 12 一致。

- 旧数据隔离补验使用真实 Windows Tauri、独立 Agent Server 状态目录和临时 PostgreSQL。临时目录中预置退役 Host 的 `plugins/installations.jsonl`、`plugins/local-packages/packages.jsonl` 及带唯一标记的独立 Skill 文件。正式市场显示 Rhino、Dlubal RFEM 和组合包，三者均无安装版本；技能目录为空，实际 GPT-6 Luna 聊天完成且当前 Thread 的 MCP 列表为空。原生 IPC 读取退役 Host 与独立技能路由均返回 404。合成记录与真实用户安装隔离。

- 并行量测使用真实 Tauri WebView、现有正式 RFEM 包和 GPT-6 Luna 普通聊天。生成期间工具开关每方向 50 笔，100 笔无失败，开启 p95 23.4 ms、关闭 p95 20.2 ms；测试结束恢复开关。20 包／100 Skills 的规模数据见下文。两次量测分别使用正式安装与受控目录。
- GPT-6 Luna 的 RFEM Service 工具设为每次审批。在完全访问权限下复现审批恢复失败，原因是 Agent Server 只接受「主动询问」档位的已冻结上下文。修复后真实 Tauri 的「允许一次」完成 Service 调用。再次出现审批后重载 WebView、打开原聊天，原审批卡恢复，点击后仅派发一次，Service 返回 `status: ok, version: 6.14.0013`。复验沿用 Windows 中保存的 Key，仅使用 Service 查询，结束时恢复测试过的工具审批偏好。
- Desktop Jest 全量为 136 个套件、859 项通过。GPT-6 Luna 的实时 MCP 媒体专项为 2 项通过。模拟 HTTPS 授权结果见下文。
- 停止并重新启动 Tauri 及 Agent Server 后，SDK 经原生 IPC 读回原聊天的 11 条消息。提交重启前的审批得到 409 `scopeUnavailable`，未派发 RFEM 工具。同进程 WebView 重连与后端进程重启分别取证。
- 本轮 Agent Server 完整 pytest 为 1198 项通过、62 项跳过，插件、审批恢复及旧入口退役定向为 68 项通过。
- 修复插件操作完成后详情未更新的竞态。浏览器端 6 项 Composer 回归通过，包括安装后详情、加号开关联动、技能管理状态、输入法与窄窗口。真实 Tauri 确认已安装页只列 Rhino 和 RFEM，加号的 Skills 二级菜单与「管理 Skills」页读取相同的已安装技能。溢出列表和输入法的证据来自 Playwright。

- 安装、版本与卸载复验使用隔离 PostgreSQL、Windows Tauri WebView 和真实 Agent Server。一次性签名目录只在验收进程内装载，制品响应由测试传输提供，验签、摘要检查、解包、进程调用和状态持久化走产品代码。安装 1.0.0 显示两个候选并沿原操作继续。1.1.0 写入组件后模拟失败，目录显示组件未准备，重试沿原操作完成并可切回 1.0.0。1.2.0 的 PID 绑定管道返回管理员步骤完成，包入口确认自身具有管理员身份。系统未呈现可操作的 UAC 取消弹窗，取消分支仍待实测。通过详情确认卸载后，安装记录、组件及私有数据、启用偏好和专用 Windows 凭据槽已核对清空。OAuth 凭据清理由远程授权用例覆盖。
- 会话专项使用两个真实 Windows stdio 子进程确认不同 Thread 分离、宽限期内复用原进程且无额外发现、超期后只重建失效连接。MCP 和结束任务的 Agent Server 集成回归共 34 项通过、2 项跳过。更新与卸载和审批的原生并发组合仍待实测。
- 规模量测在隔离的真实 Tauri WebView 中加载 20 个经测试签名验证的制品、100 项 Skills。每类每方向 50 笔，400 笔无失败。开启／关闭 p95 依次为插件 37.7／38.6 ms、Skill 31.3／31.5 ms、MCP Server 38.1／36.4 ms、工具 32.9／33.6 ms。最后回执与目录读回均为 423。Agent Server 定向集成测试确认旧 Run 准入快照不变，下一次准入版本等于配置接口保存回执。各阶段调用计数仍待验证。
- 远程 OAuth 对照测试使用 MCP SDK 和模拟 HTTPS 授权服务，三个公开客户端注册路径均完成资源绑定 token 交换，核对 PKCE S256、无 Client Secret、DCR 请求数和凭据清除。

- OpenDesign 运行时切换 `da8e37d9` 已推送 005。官方市场快照序号 9 已发布到 `69419c03941701b0b74f678060065cf74c1b35e0`。Rhino 0.1.20 和 Dlubal RFEM 0.1.4 的匿名下载及发行签名通过，归档 SHA-256 分别为 `add39a65ad8a3f16ac605311817bb7738d5c5362bb0de4b5a61a7b435215c382` 和 `675f50a12478b3db752448c40a28886f603999787a9f60392747022ccfa52dcb`。
- 使用真实 Windows Tauri MCP 和本机 Agent。官方市场安装两个包并完成组件准备。Rhino 发现 70 项工具，从真实 Rhino 8 未命名文档读取毫米单位、0.001 mm 绝对公差。RFEM 检测到 6.14.0013.249，选用 `dlubal.api` 2.14.13；已保存凭据已配置，发现 7 项工具，仅调用一次 `get_rfem_application_info`，返回 `softwareUnavailable`。
- 关闭 Rhino 的回执版本为 505。新聊天正常完成，`/mcp` 只显示 RFEM。恢复回执版本为 506，Agent 目录与回执一致，同一聊天先显示 Rhino 正在准备，随后显示就绪。
- 暖态开关走真实 WebView 的生产 IPC 和 Agent HTTP，计时至解析已保存回执。每类每方向 50 笔，无失败。毫秒数据如下。另一次工具开关与聊天并行，开启 p95 302.7 ms、关闭 p95 382.3 ms。市场与实装规模低于计划的 20 包及 100 Skills，未收集请求内各阶段调用数，未完成 Run 准入版本的独立对账。

| 开关 | 开启 p50 / p95（ms） | 关闭 p50 / p95（ms） |
| --- | ---: | ---: |
| 插件 | 30.9 / 39.5 | 30.8 / 41.3 |
| Skill | 29.3 / 46.3 | 29.4 / 38.6 |
| MCP Server | 28.7 / 36.8 | 28.8 / 39.2 |
| 工具 | 25.9 / 35.0 | 25.9 / 37.2 |

- 仍待真实验收的范围包括签名专用测试包的 UAC／版本切换／卸载清空、审批竞态、跨 Thread 会话 ID 及发现次数、完整 UI 与旧数据隔离矩阵。桌面 Jest 全量 856 项通过。Agent 全量 1183 项通过、62 项跳过，两项失败为现有工具目录断言。随后真实安装和 stdio 修复的 Agent 定向回归为 11 项通过、1 项跳过。
- 已删除本轮的旧候选版本、签名候选文件、下载副本、测试截图、原始日志和中断安装暂存。正式安装缓存保留 Rhino 0.1.20 与 Dlubal RFEM 0.1.4，已关闭验收进程。保留含原有未提交修改的补丁记录。
- 同日定位 RFEM Service 失败为 Tauri 启动 Agent 时缺少 Windows 用户目录环境。保留 `USERPROFILE` 后，真实 Tauri 的 GPT-6 Luna 使用原 Key 查询成功，返回 RFEM 6.14.0013。
- 原生插件页默认显示已安装包，「发现」只列未安装包，同一个包只出现一次。已安装详情提供管理操作。Agent 拒绝对同一个包重复提交安装，版本切换仍走更新。

| Spec 行为 | 交付任务 | 原生验收 |
| --- | --- | --- |
| 官方市场、制品校验、版本与偏好存储 | 2、5、6 | 安装与版本操作、量测开关 |
| 本机设置、选择与恢复、UAC、凭据、完全卸载 | 3、5、6 | 安装与版本操作、Rhino、RFEM |
| Skills、Thread MCP、目录缓存、Run 冻结、审批恢复 | 4、6 | 会话与审批、前端和包独立性 |
| 公开 HTTPS 与 OAuth 预备接口 | 4、5、6 | 本轮无公网实测 |
| 原插件 UI、Composer、旧 Host 和本地导入退役 | 6 | 前端和包独立性、彻底切换 |
| 真实工具结果、版本对账、临时产物清理 | 7 | Rhino、RFEM、确认通过 |
