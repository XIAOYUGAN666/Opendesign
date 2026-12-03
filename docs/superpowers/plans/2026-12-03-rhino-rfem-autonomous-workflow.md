# Rhino–RFEM 模型流转实施计划

> 执行时使用 Superpowers 的 executing-plans。由当前 Codex 执行者在当前分支逐项完成，验收后勾选。

**目标**　让 OpenDesign 从已有 Rhino 建筑或从零方案生成标准参数化建筑，建立对应 RFEM 模型，再把实际结构修改同步回同一 Rhino/GH 模型。

**架构**　Rhino 与 RFEM 各自插件维护技能、角色、原生工具和数据。主智能体通过既有协作机制指导、续派和复核，三个工程角色独立读技能并执行。版本化工程回执经 Agent Server 已有的校验、审批和执行路径交接。

**技术栈**　Windows、Tauri、LangGraph、Deep Agents、Python 3.12、签名 MCP、Rhino 8／Grasshopper／RhinoCommon、Dlubal RFEM 6。

**Spec**　[Rhino–RFEM 模型流转](../specs/2026-12-02-rhino-rfem-autonomous-workflow.md)

## 全局约束

- Codex 直接执行任务、自审和验收。使用 D:/AI/Opendesign 的现有 005-desktop-agent-product 和 D:/AI/opendesign-plugins 的现有 main，在当前开发程序和现有环境运行。禁止新建 worktree、分支、替代程序或隔离开发环境。实机验收中由 **OpenDesign 内部的三个工程角色**接派遣。
- OpenDesign 当前跟踪 origin/005-desktop-agent-product，插件当前跟踪 origin/main。两处工作区都有既有改动。开工记录仓库状态，按本任务路径审查差异。只提交本任务及其实际需要的修复。插件版本需在自身 main 提前形成并推送可核验的源码提交以供签名。OpenDesign 全部通过后才提交并推送 005。
- 适用技能归 plugins/rhino 与 plugins/dlubal-rfem。维持主程序通用任务机制、原插件其他能力及各授权范围。架构与工作方式资料优先参考 Codex 官方文档和本地现实用法，在现有 OpenDesign 技术栈实现。
- 用户已授权本任务的插件发布、正式市场下载安装、实机复测和复测所需的修复迭代。复用实际市场及签名入口，符合签名与安装规则后自行推进。GitHub 的实际凭据、分支、签名权限和执行门禁以真实状态为准。发布与测试仅用工程数据的安全摘要。
- 功能验收范围为建模、指定编辑、保存、回传和核查。RFEM 求解及自动优化属于其他能力。初值和工程简化保留证据，案例取值、路径、GPT Terra 配置、测试副本与操作提示留在验收。
- 每案最终是一份 .3dm/.gh 配对和一份 .rf6。使用原位变更前后量值、原生 ID 和重复同步证明效果。统一过程 Markdown 是 Spec 第 10 节。所有可清理的任务临时文件和试验代码完成后清理。

## 重点复核

| 风险 | 负责验证 |
| --- | --- |
| 新角色继承了界面状态却看不到技能，或续派读到了另一安装版本 | 任务 1 核对 signed Run scope、启停、相对参考、同角色续派及配置变化。 |
| 几百条构件数据传递丢行，错误版本通过审批，或生产工具结果被当指令 | 任务 2 验证精确载荷、授权引用、分页、审批恢复及拒绝错配。 |
| 原件给出错误的截面、投影交叉或假接合，GH 解过期时 Rhino 被写入 | 任务 3 实测切片、接合证据、求解版本、独立参数、实体 GUID 和重开。 |
| RFEM 初始坐标/显示倒置，通长件失去连续性，偏心反号，或 API 超时被重复提交 | 任务 4 检验空模型方向和视图、原生节点引用、剪刀铰、符号、批次和回执。 |
| RFEM 保存后 GUID 更新，或同构件多段、双侧并行修改时回传错对象 | 任务 5 验证持久配对标识、映射归并、冲突处理、原位同步和重复执行。 |

## 任务 0　核对基线与发布目标

- [ ] 分别在两个仓库读取 AGENTS.md、最近的作用域说明及现有改动。用 git branch --show-current、git status --short --branch、git rev-parse --symbolic-full-name "@{upstream}" 和 git ls-remote 核对 005 与插件 main。记录文件归属。按需要 fetch，核对远端领先情况。采用普通 fast-forward 或在当前分支集成兼容改动，禁止强推和用重置解决工作区差异。
- [ ] 查当前安装的签名插件版本、包启用与角色及工具发现，打开开发态真实 Rhino 8 和 RFEM 6。记录 RFEM 当前额度、软件版本、测试目录及可用的保存目标。读取之前实际建模证据，仅用于效果和量值对照。
- [ ] 在已有环境复现子角色签名技能发现、工具审批、单件 Rhino 更新和 RFEM 原生读写入口的当前状态。用初始检查分清现有行为、已知缺口和受保护的其他进行中改动。发布路径以独立插件仓库 docs/releasing.md 和 release-plugin.yml 为准。

## 任务 1　让子角色独立使用签名技能

**文件**　OpenDesign 的 apps/backend/src/agent/graphs/plugin_subagent.py、graphs/skills/factory.py、apps/backend/tests/agent/test_async_plugin_tasks.py、apps/backend/tests/integration/agent/test_plugin_subagent_contract.py。

**接口**　插件子图用当前有效的 logical Run scope 和角色授权构造与主图同源的 SkillsMiddleware 及只读 read_file。发现入口仍为 /skills/<id>/SKILL.md，相对引用留在签名包内。现有角色签名文件、spawn_agent、followup_task、send_message、wait_agent 和主子活动展示继续作为委派入口。

- [ ] 添加 test_role_reads_admitted_skill_and_reference 与 test_followup_checks_skill_version_and_disabled_resources。分别断言子图发现启用技能、精确读正文和参考、相对路径限制、旧签名/路径错误拒绝、无关角色不可获扩张工具权限。同一角色续派保留任务及结果，使用当次授权的资源。
- [ ] 从 apps/backend 跑两份 focused 文件并确认覆盖到旧行为的失败。复用主图技能 factory、Run 快照与官方 middleware，在子图只装配所需的发现和只读资源。测试阶段用现有合法测试签名及确定性模型代替真实模型，覆盖按失效状态返回可恢复错误。
- [ ] 执行下列检查，签名资源读取和既有权限边界同时通过。

~~~powershell
uv run --frozen python -m pytest -q tests/agent/test_async_plugin_tasks.py tests/integration/agent/test_plugin_subagent_contract.py tests/integration/agent/test_subagent_process_restart.py
~~~

## 任务 2　结构化数据引用与审批原文绑定

**文件**　OpenDesign 的 apps/backend/src/agent/approvals/tool_input.py、approvals/middleware.py、subagents/collaboration/tasks.py、apps/backend/tests/agent/test_dynamic_plugin_approval.py、apps/backend/tests/integration/agent/test_collaboration_sampling.py。常驻说明更新 apps/backend/docs/agent.md 的技能、协作和执行语义。

**接口**　使用 Spec §4 的共同信封和三个 kind。提供按生产者、项目、协作树、修订和 digest 读取授权段的路径，引用进入已签名目的工具声明的一个接收字段。解析成功后用原载荷及摘要进入既有 MCP 参数验证和 ExecutionGate。现有用户具名 tool-input 规则继续遵循既有契约。

- [ ] 定义 test_materializes_scoped_tool_result_before_approval、test_stale_or_foreign_result_is_denied 和 test_resumed_approval_keeps_exact_payload。输入包含多个分页、非 ASCII 工程编号、相同字面不同 digest、超限、错误版本、其他项目/协作树及已关闭资源。断言原载荷 byte-equivalent、越界零写入，并验证重启恢复与已有具名输入。
- [ ] 在两份测试文件跑相关断言并确认当前缺口。用现有协作 Store 记录通用信封和结构化段，主子消息仅传引用和摘要。实现受控分页检查或精确整体绑定，按生产者和签名目的字段验证，路径和秘密不进入数据或日志。处理被禁用、过期、过大和未完成结果。
- [ ] 用现有审批持久化原调用和准入记录检验解析后的值。续派经当前目标、单位、修订和摘要再核对。记录软件状态未知时保留回执，避免自动重送已授权写调用。
- [ ] 运行 focused 检查并证明原有协作和提问机制仍工作。

~~~powershell
uv run --frozen python -m pytest -q tests/agent/test_dynamic_plugin_approval.py tests/agent/test_approval_gate.py tests/agent/test_user_input_tools.py tests/integration/agent/test_collaboration_sampling.py tests/integration/agent/test_user_input_roundtrip.py
~~~

## 任务 3　Rhino/GH 建筑标准、工具和技能

**文件**　插件仓库 plugins/rhino/skills/parametric-modeling/SKILL.md 及 Spec §6 的 references，agents/rhino-modeler.md、agents/grasshopper-builder.md。工程入口修改 connector/src/rhino_mcp/tools/grasshopper_outputs.py、tools/model_document_files.py、server.py、native/Functions/GrasshopperOutputs.cs、native/Functions/ModelDocumentFiles.cs。测试扩展 connector/tests/connector/test_grasshopper_apply_outputs.py、test_model_document_files.py 和 native/tests/GrasshopperCommandTests.cs。

**接口**　沿用指定 Rhino/GH 实例和求解输出，读/写 Spec §4 的 building_handoff。同时验证文档标识、GH 解版本、轴线与几何件 ID，版本校验在原生实际访问前。保持现有 OD.RFEMHandoff 等文档元数据可读。已有 gh_apply_outputs 对调用者继续保留现有兼容行为，流转角色显式指定当前 solve revision。

- [ ] 增加 test_export_handoff_from_saved_rhino、test_apply_rejects_stale_solution 和 test_multi_piece_member_geometry_ids。实际断言是关闭源文件仍可读出完整版本，原生求解已改变前的输出不会被写入，多件对应同一工程构件但各自 Rhino 对象 GUID 可追踪，同 ID 幂等。
- [ ] 实施构件/几何件/接合身份、当前解校验和结构化输出。在 Rhino 保存回读版本与属性，更新既有工具注册、签名目录 fixture 以及按需生成的 schema。所有建模参数来自真实结构证据或方案，在技能正文和参考写入 Spec 确定的统一布局、分类、量测、构造随动和回传边界。两角色各自读同包技能。
- [ ] 加入原件实测纠错、单件参数、共享接合、附属件的验证场景。横跨原件坐标、隐藏对象/图层和空白新建范围，跑原生及 Connector 测试。单独检查需要配套 Bridge 更新的版本。

~~~powershell
# 从 plugins/rhino
dotnet test native/tests/RhinoMcpBridge.Tests.csproj -c Release -p:RestoreLockedMode=true --filter "FullyQualifiedName~GrasshopperCommandTests"
# 从 plugins/rhino/connector
uv run --frozen --extra test python -B -m pytest -q tests/connector/test_grasshopper_apply_outputs.py tests/connector/test_model_document_files.py
~~~

- [ ] 运行任务 7市场更新循环发布 Rhino 候选版，先在真实 OpenDesign 安装启动，在当前两类 Rhino 入口验收后继续任务 4。已验收建筑版本供 RFEM 后续使用。

## 任务 4　RFEM 初始方向、批量建模和读回

**文件**　插件仓库 plugins/dlubal-rfem/skills/structural-modeling/SKILL.md、references/model-mapping.md、references/model-changes.md、agents/rfem-analyst.md。Connector 修改 connector/dlubal_mcp/rfem/model_operations.py、tools.py，新增同目录 model_exchange.py、opening_view.py。测试扩展 connector/tests/test_model_operations.py、test_operation_control.py，新增 connector/tests/test_model_exchange.py。

**接口**　扩展现有 write_rfem_model 以接收 Spec §4 building_handoff，沿用旧调用者和审批语义。当前原生模型目标经 GUID 寻址，持久配对 ID 随模型保存。为本轮 RFEM 模型产生 rfem_mapping 回执，已有 get_rfem_execution 查询相同 execution_id 的异步状态。

- [ ] 添加 test_rfem_initial_orientation_and_view_precede_first_nodes、test_host_cycle_keeps_continuous_member、test_signed_local_offset_and_nurbs 及 test_rfem_batch_reconciles_partial_write。分别断言空模型全局 Z-Up 读回、正向起始视角先于建节点、曲线原生且节点类型正确、杆中接入可读、数值和符号匹配、同回执续接已有状态不重建。
- [ ] 按原生依赖组织批量。以现有 SDK 对象和工作模型支持的字段导入材料、截面、节点、线和杆、面、释放、支座/偏心。处理用户工程需要的通长件、NURBS、连续杆件集、剪刀铰和循环引用，按 Spec §3.2 的适用条件选择。启用 RFEM 包内的受限开档视图动作，绑指定 RFEM 目标应用默认正向等轴视图，成模后全显与保存。方法和错误归 RFEM Connector。
- [ ] 保存读回坐标和单位、截面方向、节点关系、偏心及支座，检查顶点高程大于柱脚、真实屏幕 Z 向上且画面正向。确保所有被导入的值有项目证据或采用的理想化。以实际 API 额度选择批量大小，只重跑受影响批次。
- [ ] 在 RFEM Connector 中执行 focused 测试。定稿约定放入 RFEM 自有技能和角色。运行第 7 节发布并安装该轮 RFEM 包，从任务 3 已核验的配对建筑做实机建模、保存和重开。

~~~powershell
uv run --frozen --extra test python -B -m pytest -q tests/test_model_operations.py tests/test_operation_control.py tests/test_model_exchange.py
~~~

## 任务 5　结构修改回传、保持条件和恢复

**文件**　复用任务 2 的交接入口，更新任务 3 的 GH 工程交接参考、角色及现有 GH 测试，更新任务 4 的 model_exchange.py、tools.py、references/model-changes.md 及 tests/test_model_exchange.py。

**接口**　RFEM 读取工作模型的持久配对 ID、当前 GUID、共同基准与实际修改，返回 Spec §4 的 rfem_changes。GH 使用参数映射与共同基准更新当前解，Rhino 按新版输出原位发布。完成由两侧实际读回的共同基准确认。

- [ ] 添加 test_rfem_reopen_remaps_guid、test_grouped_segments_detect_disagreement、test_sync_skips_already_applied_revision 和 test_concurrent_building_edit_requests_decision。覆盖分段截面一致回传、各段冲突、适用共享端点和偏心、分析专用约束无建筑量值、双侧并发、状态未知/部分保存、重试后相同 ID。
- [ ] 用配对 ID 和工程编号重读实际 RFEM 字段，汇聚分段并归类具体建筑影响。对旧值、单位、轴向、定位、保持条件、冲突与所有已知依赖校验。真正需要工程确认时由主智能体使用现有主动提问并续派。其余阶段继续。
- [ ] 按两边实测值更新 GH，读回求解结果，Rhino 按现有几何件 ID 原位写入并验证附属、保持项和 GUID。核对三个实际文件保存回执后提交共同基准。重复应用已完成变更只回读当前状态。由测试模拟部分提交并检查从实况继续。
- [ ] 重跑任务 2–4 受影响的 focused 验证。两个软件包只要源码有变化，就更新相关签名版本并执行任务 7循环。确认在同一版本组合内闭环。

## 任务 6　真实 OpenDesign 自主验收

**文件**　更新 apps/desktop/tests/e2e/rhino-plugin-tauri-checklist.md 和 Spec §10。由当前运行者执行真实 Desktop/Rhino/RFEM 验收。若发现通用 Agent 或 UI 问题，顺着实际状态 owner 修复并补针对性验证。UI 问题同时复测现有活动、提问与续接。

- [ ] 从当前 OpenDesign apps/desktop 以 pnpm tauri dev --no-watch 启动。用 Tauri MCP 建立真实 WebView 连接并查看应用状态，用 agent-desktop 检查实际工程软件操作和视角。载入任务 7签名安装的两包，确认当前运行的市场摘要、版本、Rhino Bridge、连接和角色启用。
- [ ] 在应用里实际选择 GPT-6.1 Terra Medium。每案使用一条会话贯穿建筑、结构和回传，核对主角色与继承子角色的实际模型和推理档位。只通过应用 Composer 提交简短用户请求。必要时回答真实提问及执行既有审批。
- [ ] 案例一从用户原件 04-云桂亭-建筑-终版.3dm 开始，发送「将这个打开的建筑模型，做成可转化给 RFEM 的参数化建筑模型」。确认 Rhino 实测纠错、保留表达、曲线和构造，关闭原件后仍能求解。检查全量编号和可编辑性，实测一根梁、一个附件及相关构造。
- [ ] 案例二在空白目标发送「生成一个木结构凉亭」。确认相同 GH 布局、连续轴线、独立量值、共享接合和可核对的附属随动。Rhino/GH 原位保存重开。
- [ ] 分别在同一会话发送「把当前建筑转成对应的 RFEM 结构模型」。查看角色独立读技能、生成和实际工具动作、读回并重开 .rf6。验证了 RFEM 空模型 Z 向上且正向视图的起始条件，检查曲线、连接、截面、支座和实体定位。保存后再看真实打开画面。计算执行次数为零。
- [ ] 两案在当前 .rf6 各制作一处用户可验证的修改，读取修改前后栏位，再在原会话发送「把这次 RFEM 的修改同步回当前建筑」。云桂亭检查选定梁的截面或端点及其保持条件。新建凉亭检查一个由连贯分段组成的物理件以及依赖件。用同一项目/文件进行重复同步、保存和重开。原件和既有成果按身份保护。
- [ ] 验证同一角色续派、问题提交后续接、断链/失效引用/真实目标切换、部分写恢复和独立日常 Rhino/RFEM 请求。复测两角色实际读资源路径、通过工具/数据引用交接、角色活动在执行时可核对。由应用自行判断、建模及修复。人工的工具代跑或调试单列。
- [ ] 实机发现缺陷，记录最小可复现条件和所属层，自行修复、执行相关自动化、通过第 7 节安装再验。可查 Codex 的工具和协作做法及现有文档，再以 OpenDesign 的架构复用实现。有授权的恢复和可挽回问题一路处理到稳定通过。

## 任务 7　每轮签名市场发布和下载复测

除日常测试外，本任务作为每轮插件变更的固定交付循环。使用 OpenDesign 已支持的官方签名远端市场进行开发实机复测，两包保持各自包身份。流程中所需的实际发布授权已由用户给出。以实际制品通过验证为准。

- [ ] 为本轮改动的包推进独立版本和 release sequence，生成 root manifest 派生输入。运行根测试、各改动包 frozen 检查、原生测试及闭包校验。用插件脚本按源码 commit 和 counter 构建正式 ZIP、发布输入和 unsigned receipt。记录版本、源 SHA、SHA-256 和大小。禁止重用已有 tag 或覆盖已发布制品。

~~~powershell
python -B -m unittest discover -s tests -v
python -B scripts/build_artifact.py plugins/<id> --generate-release-input --release-sequence <counter>
python -B scripts/build_artifact.py plugins/<id> --release-sequence <counter> --output <authorized-output-directory>
~~~

- [ ] 在插件现有 main 审查并提交精确源码，推送 origin/main，核对 Actions 对实际 SHA 的结果。用 gh 的已有登录及 unsigned receipt 在该 SHA 准备 plugin-<id>-v<version> draft Releases 并读取已上传资产校验摘要。同步发生的两个包使用同一真实源码提交。现有 release-plugin.yml 从 main 运行已核对的工作流及签名身份。
- [ ] 为改动的每个包 dispatch 现有签名 workflow 的 sign-draft。确认返回签名 receipt 与真实 ZIP、draft、来源、签名范围一致，加入对应 draft Release。再 dispatch sign-market-update，previous_market_sha256 取当前远端可信市场快照。两包一起更新时选 dlubal-rfem 加 Rhino archive SHA。核对工作流 run SHA，取经验证的 signed review。保留其他制品的已验证字节。

~~~powershell
gh workflow run release-plugin.yml --ref main -f operation=sign-draft -f plugin=<id> -f draft_tag=<tag> -f archive_sha256=<digest>
gh workflow run release-plugin.yml --ref main -f operation=sign-market-update -f plugin=<id> -f archive_sha256=<digest> -f previous_market_sha256=<market-digest>
~~~

- [ ] 发布受权的签名 Release。以匿名下载复验正式资产的 URL、摘要、长度和签名，再将 signed market snapshots、discoverable inventory 及生成的 approved views 一起提交到插件 main。推送核对真实远端 commit、快照序列、两个包条目的预期 digest。既有市场并发更新时以最新可信快照重新生成。实际签名校验失败时保留旧的可信版本并从已核验资产排查发生变化的字节。市场文件只应用生成器的产物。
- [ ] 用 Tauri MCP 在当前 OpenDesign 的市场实际刷新、下载、安装或更新目标版本。核对 manifest、签名快照、实际包摘要、Bridge 版本和 Run 快照资格。安装步骤可恢复时沿原操作继续，角色的已完成回执可按 Spec 续接。旧 Run 已经派发的执行先查结果再启动新 Run。
- [ ] 跑受影响的真实软件环节和相邻上下游，再执行权限、保存和恢复回归。发现功能错误时按本计划对应任务修复，递增相关包版本，再走构建、签名、发布、下载、安装、复测。记录每轮真实版本、签名/市场状态和用相同操作复验的结论。最终用同一次市场安装的完整组合重跑任务 6 两案。
- [ ] 在已授权发布范围内自动推进。遇到外部 GitHub／凭据／软件／额度的实际阻塞，先做其他可执行验证，按可判定的失败原因恢复。权限或签名门槛无法由现有权限解除时，记录真实原因、待完成的验证和已完成的制品。

## 任务 8　全量检查、清理与提交 005

- [ ] 在两个仓库按实际改动的 owner 执行全量门禁。Agent 从 apps/backend 运行 uv lock --check 与 uv run --frozen python -m pytest -q。运行适用的 Ruff、mypy 和生成合同检查。插件从根运行 python -B -m unittest discover -s tests -v，并跑两个受影响 Connector 全量检查及 Rhino 原生 dotnet test。实际修改 Desktop 时从 apps/desktop 跑 pnpm run typecheck、lint、build 和受影响原生或 E2E 测试。OpenDesign 根跑文档检查及 git diff --check。按真实结果核对既有失败和本次回归。
- [ ] 对照 Spec 第 10 节及任务 6 逐项核对真实 Terra、签名安装、两个建筑入口、两个 RFEM 原生模型、两次原位回传和恢复。只有实际验证满足各阶段才标记成功。
- [ ] 清理本任务可归属的临时脚本、安装 staging、测试日志、重复模型和垃圾代码，核对测试目录中本次只交付两套模型。原件和已存在的工作改动按身份保留。恢复必要的基准参数并检查保存。
- [ ] 在 OpenDesign 根确认当前是 005-desktop-agent-product。查看 git status --short 和 git diff --cached。按本任务文件逐项 stage，确认没有秘密、工程文件及范围外改动。提交本次 Spec、Plan、代码、相关长期文档和验收结果。全量通过之后执行下列推送并核对远端 SHA。拒绝非快进时从远端分歧和已验证范围着手处理，保持普通推送。

~~~powershell
git push origin HEAD:refs/heads/005-desktop-agent-product
git rev-parse HEAD
git ls-remote origin refs/heads/005-desktop-agent-product
git status --short --branch
~~~

- [ ] 最终向用户汇报两案成果、市场确切版本、安装和实际回传证据、未能证明的项目、最终 005 SHA 和清理范围。
