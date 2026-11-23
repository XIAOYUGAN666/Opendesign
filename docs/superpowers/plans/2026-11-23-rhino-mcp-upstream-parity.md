# Rhino MCP 上游对齐实施计划

> 在当前会话使用 `superpowers:executing-plans` 串行执行。由当前 Agent 直接编辑、验证、提交和推送。全程使用两个仓库当前的本地分支与工作目录，禁止创建分支、worktree 或把开发、审阅和验收委派给执行子智能体。产品中的子智能体按 Spec 实现和实测。

**目标**　完整接入上游 Rhino 和 Grasshopper 工程能力及三个角色，迁移内置知识库研究员，并从自家市场真实更新后逐项验收全部 75 项工具。

**架构**　Agent Server 负责签名声明、任务编排、授权和状态。Desktop 复用现有插件详情、设置和会话组件。独立插件包负责 Rhino／Grasshopper 源码、工具、角色、技能、连接诊断和原生命令。

**技术栈**　Windows、Rhino 8／Grasshopper、RhinoCommon、C#、Python／uv、MCP、Deep Agents／LangGraph、React／assistant-ui、Tauri MCP 和 agent-desktop。

**设计依据**　[已确认的 Rhino Spec](../specs/2026-11-23-rhino-mcp-upstream-parity-design.md)。

## 执行与推送约定

| 仓库 | 当前分支与目标 | 制订计划时的 HEAD |
| --- | --- | --- |
| OpenDesign | `005-desktop-agent-product` → `origin/005-desktop-agent-product` | `9996586a9c68f1047f845d257e27ed6a5d02af3b` |
| opendesign-plugins | `main` → `origin/main` | `64da002a58f275954de5f775d98bbf71071163f0` |

- 开工复核实际分支、upstream、远端 SHA、已暂存和未提交差异。基准表用于追踪起点。既有无关改动归用户所有。OpenDesign 已存在多处技能文件改动，插件仓已有旧 `rhino-workflow` 删除。前者排除在暂存和清理范围外，后者随三个替代入口一起交付。
- 每项先跑相关基线，记录既有失败和跳过。使用现有回归用例，缺失具体覆盖时补一条可重复用例，先复现失败，再验证修复。对两边存在依赖的任务先提交和推送兼容的提供方，再推送消费方。
- **以下所有「提交并推送」均为完成当前任务的必要步骤。** 运行 `git status --short --branch` 和 `git diff --check`。按任务准确暂存路径或 diff 区块，用 `git diff --cached --check` 和 `git diff --cached --stat` 审查，再提交。OpenDesign 运行 `git push origin HEAD:refs/heads/005-desktop-agent-product`，插件仓运行 `git push origin HEAD:refs/heads/main`。用 `git ls-remote origin refs/heads/<对应分支>` 核对远端与本项最后提交一致，记录任务号、SHA、测试结果后进入下一项。禁止强推。远端有新提交时在同一分支安全同步并重验，保全本地改动，推送失败时本项保持未完成。
- 本计划中的回归证据使用可复核的公开或合成数据。测试模型、录屏、候选制品、运行日志等按仓库规则放入测试目录以外的忽略目录或外部临时目录。记录本轮产物的归属及路径，供最后按清单清理。
- 任务推送是源码交付。正式发布、签名市场更新、不可变制品提升走现有发布者授权和保护流程。源码推送、离线成功或候选通过均不能替代实机验收。

## 全局约束与验收重点

- 固定上游 `3c192bd8c800360f9fbce70d921d9d94bc7dc77f`。工具合同和实现直接对照上游，保留适用署名、许可及制品清单。范围限 Windows OpenDesign、自家市场及 Windows Rhino／Grasshopper。
- 角色原名、描述、原始提示、工具范围和模型继承按 Spec。Agent Server 为状态与授权所有者。Desktop 的通用清单与组件消费权威合同，Rhino 专用字段及动作归包内。线程与运行使用现有 SDK／HTTP，工程调用走现有 MCP 与受管 Bridge。
- 实机模型使用 GPT-6 Luna（`openai:gpt-6-luna`）。75 项各自有成功结果及独立后条件，适用时加错误或权限病例。技能、角色、原生自测、工程场景和故障回归分别验收。所有实机操作用自有测试文档。
- 重点回归五条链路。任务 3 验证已派发写操作结果不明时保留原状态且没有重复执行。任务 6 验证端口和文档切换后并发请求仍绑定原实例。任务 9 验证第五个并发启动的原子性和已完成历史可读。任务 10 验证审批与追发相撞时只恢复目标子 Run。任务 10 和 12 验证父 Run 已结束或 Server 重启后，统一按钮按原线程恢复且没有自动重跑。

## 目录和接口归属

| 归属 | 实现落点 | 供下游使用的接口 |
| --- | --- | --- |
| 工程包 | `plugins/rhino/connector/src/rhino_mcp/`、`native/`、`contracts/` | 上游 75 项 MCP 工具、70 项 Native 命令合同、4 项资源或模板、2 项提示，受管 Bridge 控制动作和状态 |
| 签名声明 | Agent Server `app/agent/plugin_runtime/package/installed.py`、`configuration/`、`run_scope.py` 和 `scripts/export_plugin_*.py`，独立包 `plugin.json`、`agents/`、`skills/` | 同源版本化包合同、角色定义、启用状态、设置字段与签名动作，独立仓消费所有者导出 |
| 异步运行 | Agent Server `langgraph.json`、`app/agent/params/{assembly.py,subagents/}`、`app/agent/plugin_runtime/subagents/`、`app/security/auth.py` | 角色与工具快照、父项目及 Thread／Run 和 child Thread／Run 的关联、状态／动作／审批及授权的会话读取 |
| Desktop | `apps/desktop/src/components/plugins/plugins/`、`components/chat/`、`components/assistant-ui/elements/`、`lib/{plugins,agent-server}/` | 通用插件详情、设置与命令输出、结构化 `@` 选择、任务活动组、审批和右侧只读会话组件 |
| 验收与发布 | `plugins/rhino/experiments/`、`connector/tests/live/`、`apps/desktop/tests/e2e/`、两仓现有 Rhino 构建和发布工作流 | 逐项证据、签名资产、兼容矩阵和 Stable 市场快照 |

## 一、工程包与插件设置

### 任务 01　锁定源码基线及 Windows 构建目标

- [ ] 对照 Spec、[当前架构](../../architecture/overview.md)、[目标架构](../../architecture/target-architecture.md)、[交付规则](../../architecture/plugin-delivery.md)及适用 AGENTS.md。登记上游、两个本地和远端 SHA，记录实际 Rhino／GH 与 .NET 模式。首次提交同时纳入本 Plan 和对应已确认 Spec。
- [ ] 用上游 Python 注册、C# 注册和合同目录对账。预期当前 70 项 MCP，目标 75 项，名称差集恰为 `get_context`、`set_camera`、`zoom_to`、`begin_undo_group`、`end_undo_group`。由现有 catalog 和 source census 检查导出逐项覆盖，别名、输入默认值、错误、写入和后条件直接以 Spec 覆盖表及源定义为据。
- [ ] 用现有项目验证 net48、net8.0 与真实 Rhino／GH API 起点。逐个标出需要运行时兼容适配的上游调用，检查 Rhino 进程加载的是测试构建。持续回归以宣布支持的真实目标为准。
- [ ] 主仓运行文档检查，插件仓运行现有 census 测试。提交并推送计划、Spec 和本项持久证据的必要更新。

### 任务 02　迁移插件目录并保持包入口正常

- [ ] 将 `connector/rhino_mcp/` 移到 `connector/src/rhino_mcp/`。同步 `connector/pyproject.toml`、构建与发布脚本、wheel 包数据、pytest 和 source census。将原生命令放进 `native/Commands/`，工程操作与序列化各归原目录。
- [ ] 保护 `rhino_mcp` 导入名、签名制品 site-packages 路径、Host 控制通道、包 ID 及原有版本权威。验证本机开发和解包后的启动都从新源构建，并确认六份 Markdown、静态文档和注册模块在 wheel 中可读取。
- [ ] 跑 Connector 下 `tests/connector/test_installed_layout.py` 和 `tests/acceptance/test_release_layout.py`，再执行插件整体构建和校验。插件仓提交并推送。

### 任务 03　移植 Rhino 同名能力、场景和视图

- [ ] 修改 `connector/src/rhino_mcp/tools/`、`server.py`、`native/Functions/` 和对应 `contracts/`。按 Spec 覆盖表同步已有 Rhino 工具，从对象、图层、曲线曲面、测量和布尔到脚本及原生命令。将 `get_context`、`set_camera` 和 `zoom_to` 从上游成对接到 Connector、Native 和合同。
- [ ] 核对批量重名对象按位置保留、路径图层计数、全删逐个撤销及锁定跳过、Python stdout 一次、脚本部分写入与后续读回。验证 PNG／JPEG、相机或构图选项、图像元数据、非法参数和成功／失败后的视口恢复。
- [ ] 回归截图和摘要的 Bridge 问题，验证派发归属、上游错误字段、已知成功读回及未知写入无重放。对照权限走正常 MCP 工具／审批入口。
- [ ] 跑相关 Connector 和 Native tests、现有 live contract 工具路径。插件仓提交并推送。

### 任务 04　移植 Grasshopper 工具及工程回执

- [ ] 按上游同步 GH 的目录发现、组件端口、值类型、求解、预览、批量构图及回滚。落在 `tools/grasshopper_*.py`、`native/Functions/Grasshopper*.cs` 和对应合同。验收同名新旧组件排序、抽象参数占位符无模态挂起、路径数据树、别名／连线、警告错误与失败后的图状态。
- [ ] 在 Bridge 及上游命令回执保持 `_delta`、`_health` 原字段和默认关闭。用批量新增、删除、原地变换、截断和无效几何夹具核对实际对象表，再检查关闭后的返回和大文档开销。
- [ ] 跑 `test_grasshopper_port_selectors.py`、Native Grasshopper 单测和现有 live contract GH 夹具。插件仓提交并推送。

### 任务 05　移植撤销组与多会话请求

- [ ] 移植 `begin_undo_group`、`end_undo_group`、修正的多步 Undo／Redo 和组事件处理。对齐上游会话标识、每客户端连接处理和同连接串行发送。沿现有认证租约传递真实逻辑调用方。编辑组由 Agent 显式开收，保持 120 秒默认空闲、3600 秒上限、单组、重连和收尾语义。
- [ ] 用既有 Native 生命周期夹具覆盖多个 owner、空闲／文档变动、强制收组、组中拒绝 Undo／Redo、异常断开、回执与再次开组。以两个实际聊天验证读写、多步一次 Undo／Redo、其他调用方常规收组拒绝和授权 `force=true`。
- [ ] 从 Connector 重新生成或核对 75 项工具清单与 70 项原生合同，跑 Connector 全量和 Native Release 测试。插件仓提交并推送。

### 任务 06　接入 Windows 实例端口、诊断和原生命令

- [ ] 复用上游控制器和 `native/WindowTitleTag.cs`。端口顺序为显式值、环境变量、1999–2008 首个空闲端口。按 Spec 后续已确认的稳定实例端口执行，保留认证与实例身份检查。验证双实例、冲突、连接代际、活动文档变化和窗口焦点切换。切换文档及最大化视口时核对标题标记，停止后移除。
- [ ] 移植 `mcpstatus`、`mcpwindow` 对应的采集和定位。回传真实端口来源、监听时间、客户端连接时间、命令计数和末次命令时间、Bridge／GH 状态。验证 GH 未加载时查询无副作用，验证失效实例经过过滤。
- [ ] 从 `native/Commands/` 经现有独立受管控制通道接 `mcpstart`、`mcpstop`、`mcpversion`、`mcptest`。保留上游参数、默认值、命令输出及两套自测的 PASS／FAIL 和汇总。验证停止后仍能在已加载 Native 上启动和查版本。
- [ ] Plugin 管理面复用现有权威导出和消费者。在插件包声明字段和动作，在 Desktop `plugin-configuration-panel.tsx` 接通连接和原生命令标签。连接页显示时约一秒刷新，离开时停止。包内动作提供目标、命令清单、参数和原始输出。运行无需保存设置。接入上游回执、校验、超时和日志偏好，三类脚本开关复用现有授权与审批。
- [ ] 跑 Native 生命周期与 Connector 诊断回归、Host 合同校验、Desktop 的 `plugin-configuration.test.tsx`。从 Tauri 设置弹窗验证双实例、另一会话命令计数、最小化定位、启停、版本和原始自测输出。按合同所有者和消费者顺序提交并推送。

#### 前六项执行记录（2026-11-24）

| 任务 | 远端提交 | 验证 |
| --- | --- | --- |
| 01 源码基线 | OpenDesign `e95a6394` | 锁定上游提交，核对 75 项 MCP 工具目标及 5 项名称差集，验证 Windows net48、net8.0 构建。 |
| 02 插件目录 | 插件仓 `7405809` | 核对新源码布局、模块导入与 Windows portable 包入口。 |
| 03 Rhino 工具 | 插件仓 `5b2b73e8` | 补齐三个 Rhino 工具。实机核对场景、相机与截图，复现脚本部分写入后保留未知状态，未重放写入。 |
| 04 Grasshopper 和回执 | 插件仓 `0793e52` | 核对组件、数据结构及工程回执。实机覆盖新增、删除、原地移动、截断和关闭回执。 |
| 05 撤销组 | 插件仓 `54fcffd` | 两个 GPT-6 Luna 聊天验证跨会话读回、外部会话普通收组被拒、授权强制收组和单步 Undo／Redo。 |
| 06 实例与诊断 | OpenDesign `106930df`、插件仓 `a0ca8a2` | Windows Rhino 8.26／Grasshopper 双实例各发现 75 项工具。Tauri 设置弹窗实测端口与命令计数、定位窗口，以及 `mcpstart`、`mcpstop`、`mcpversion`、`mcptest`。原生自测 67 项全通过。 |

最终插件 Connector 回归 480 通过、4 跳过，Native 回归 127 通过。Agent Server 设置与安装集成 34 通过，Desktop 设置测试 8 通过。Windows portable 包已重建。实机测试使用本地候选，正式签名市场更新和 75 项逐项实机验收安排在任务 14–15。

### 任务 07　同步建模指南、提示与三个技能

- [ ] 在 `guidance.py`、`guides/`、`prompts/`、`server.py` 同步第 3 版六份指南、两条 MCP 提示、说明、默认主题、错误和资源模板。保留 Spec 已确认的 URI 适配。
- [ ] 新建 `skills/rhino-modeling-guide/SKILL.md` 引用打包指南，按上游命令正文移植 `rhino-scene` 和 `rhino-snapshot`。包清单只列新三个入口。随替代内容提交已存在的旧占位 Skill 删除。
- [ ] 运行现有 guidance 与 resource/prompt 测试。从 `/` 正常入口验证指南资源、场景一次调用／六行／错误结束、快照一次截图／图片加元数据／错误不改视图。插件仓提交并推送。

## 二、插件子智能体与通用会话

### 任务 08　定义签名角色合同、开关和详情

- [ ] 在 Agent Server `plugin_runtime/package/installed.py`、`configuration/`、`run_scope.py` 中实现 Spec 的角色定义及启用配置。定义读取以签名包为准。工具引用解析同包服务和原名称，结果与本轮工具目录、授权及连接代际取交集。详情和执行装配使用同一经过验证的定义。
- [ ] 通过 `scripts/export_plugin_package_schema.py`、`scripts/export_plugin_runtime_openapi.py` 更新权威合同。由插件仓的 `scripts/import_contracts.py` 消费导出物，Desktop 使用现有合同生成器。验收旧包、签名或文件被改、同名不同包、跨包工具、禁用、更新和卸载。
- [ ] 在 `control_api/plugin_management/` 与 Desktop `plugin-subagents-panel.tsx`、`plugin-detail.tsx` 接通技能下方角色列表、详情和开关。验证详情可在角色关闭时阅读，列表和弹窗双向同步，父插件关闭时两处开关均不可操作，持久状态与下一轮聊天资格一致。
- [ ] 跑 `tests/integration/test_plugin_package_json.py`、新增的角色合同回归和 Desktop 插件详情 Jest。先推送主仓合同与兼容消费端，再推送独立仓导入，记录两边 SHA。

### 任务 09　接通同部署异步子线程和原生点名

- [ ] 在 `pyproject.toml` 与 `uv.lock` 一起升级 Deep Agents 及兼容依赖，从当前 0.7.18 升到支持 `notify_parent` 的版本，Spec 要求至少 0.7.30。用本仓实际 Agent Server 验证同部署图注册、权限传播、检查点、原生异步工具和空闲父会话不被唤醒。依赖抓取、锁与运行环境均归 Agent Server workspace。 [Deep Agents 官方异步子智能体](https://docs.langchain.com/oss/python/deepagents/async-subagents#configure-async-subagents)
- [ ] 在 `langgraph.json` 注册插件通用子图，在 `plugin_runtime/subagents/graph.py`、`params/subagents/factory.py`、`params/assembly.py` 接入官方 `AsyncSubAgent`、`start_async_task` 与状态查询。持久关联父项目／Thread／逻辑 Run、子 Thread／Run、角色和包版本、有效模型和授权快照。服务端校验结构化 `@` 选项。每个选中角色只委派一次，普通提名由主 Agent 决定。角色解析按 Spec 优先级，默认共享获准父历史并支持显式空白启动。
- [ ] 仅主 Agent 可发起。按每个主 Thread 原子控制四个开放名额，第五个返回上限。任务结束且无待处理工作时可释放名额，历史和结果继续可读。两父会话独立。验证四并发及竞争、层级伪造、父子跨项目、禁用和过期授权。子图首步和真实派发验证相同工具快照。
- [ ] 运行 Agent 的图配置、现有 `test_subagent_concurrency.py` 及新增的异步启动与结构化点名测试。主仓提交并推送。

### 任务 10　实现等待、追发、审批与统一启停

- [ ] 在 `plugin_runtime/subagents/` 按 LangGraph Thread／Run 接上等待、追加、取消、关闭和恢复。等待有界，超时保持运行。主聊天用唯一任务名或明确目标解析原任务 ID，追发进入原 Thread，待审批期间保留意图，避免队列清除 interrupt。分别测试完成、失败、超时、关闭后历史及重新接原线程。
- [ ] 接现有 Execution Gate、HITL 和 `app/security/auth.py`。批准绑定 child Thread／当前 Run／interrupt，隔离不同任务决策，按已有合同保留批次顺序。验证多个工具审批、追发和审批撞车、更新或失效包、重复提交，以及取消时已派发 Rhino 操作的回执。
- [ ] 按父 Thread 持久化暂停与继续，覆盖主 Run 和所有在途子 Run。已派发的操作保留原回执边界。Agent Server 真实重启后先读回历史和最后确认状态，等待用户明确继续。测试主 Run 提前结束、独立其他会话、已完成或取消任务保持终态、待审批保留及未知写入无重放。
- [ ] 以 `notify_parent=False` 核对父会话空闲时无新 Run，事件按 Thread／Run 关联去重。父下一轮读取未处理的结果、图片和证据。等待工具可在当前轮显式取回已完成结果。
- [ ] 跑 `tests/integration/test_subagent_process_restart.py`、`tests/integration/test_approval_execution_flow.py`、受影响的 approval tests 和真实 Server 重启测试。主仓提交并推送。

### 任务 11　迁移知识库研究员并接入三个 Rhino 角色

- [ ] 在 `params/subagents/knowledge_researcher/` 保留现有检索、引用与证据输出，在 `langgraph.json` 注册同部署研究图并切换至共用异步装配。主 Agent 的依赖性回答须等待指定任务，取得真实证据后再引用。验证失败和超时留状态、证据形状保持。移除旧同步接线，不迁移旧测试历史。通用任务展示接口通过不同执行适配层消费历史，本版交付异步适配。
- [ ] 从固定上游逐份移植 `rhino-inspector.md`、`rhino-modeler.md`、`grasshopper-builder.md` 到 `plugins/rhino/agents/`，保留原名、描述、正文和 `model: inherit`。校验 13／38／33 个工具各自逐名映射，角色范围交集和已启用偏好。检查员无几何或属性写能力，按上游白名单覆盖视图工具。
- [ ] Agent 跑现有知识库检索／引用、任务并发、真实依赖等待回归，插件包跑签名库存、角色契约和全部白名单对账。先提交并推送主仓，随后提交并推送独立仓角色。

### 任务 12　接入主会话通用展示和审批操作

- [ ] 接 `composer-trigger-popover.aui.tsx` 的「插件」和「子智能体」两区。点名选项用原生名称、描述和来源胶囊。验证键盘、重复选择、多个角色、失效角色和纯文字提名。
- [ ] 在 `task-presentation.tsx`、`run-activity-presentation.tsx`、`task-card.aui.tsx`、`chat-header.tsx` 应用已确认的工具组同级、独立折叠、统一图标和状态。名称下左对齐任务副标题。子行独立展开主子交互，时间按运行开始／完成显示，右上角与小眼睛均按同一任务 ID 打开正确详情。
- [ ] 在 `sidepanel/` 和现有 `@sidepanel` 复用主对话 transcript、工具组和只读审批行。可切换及关闭的通用胶囊标签只展示选中子会话。头部显示模型和强度，切换时核对对应线程、历史与流更新。
- [ ] 在 `thread.aui.tsx` 和现有审批卡接入同位发送、方块暂停、三角继续。审批占主输入区，显示角色和任务，按现有授权合同提供拒绝、允许一次、在本对话中允许。选择后移除待审批卡，保留未决项，失败按服务端恢复。测试批次／独立任务路由、重连和只读侧栏，以及所有普通会话工具组回归。
- [ ] 跑 `subagent-sidebar.spec.ts`、`knowledge-subagent.spec.ts`、`approval-presentation.spec.ts` 和相关 Jest。用已确认预览对照真实组件，再运行 Desktop 全量检查。主仓提交并推送。

## 三、实机验证、发布与收尾

### 任务 13　移植独立工程评估和候选修复

- [ ] 在插件包 `experiments/` 保留上游已确认任务、参考夹具、测量器及候选修复相对目录与许可。验证范围以 Spec 的建模、编辑、截面、3D 几何、视口和 GH 为准。接 `connector/tests/live/` 到正常 Windows 会话并对照正例、反例和原生工程读数。
- [ ] 适配上游有界候选修复。由当前会话在本任务工作目录外准备指定输入和补丁文件，当前分支保持正常编辑，使用可丢弃的测试制品完成基线、候选、基线复核。禁止开临时 Git 分支或 worktree，禁止委派实现／审阅。复核候选范围、原通过项与补丁复现。上游新增能力构建流程已暂缓。
- [ ] 对照相同夹具、阈值和版本记录可审阅证据。提交并推送插件仓的长期可执行评估器、夹具和回归入口。

### 任务 14　构建不可变候选并跑全量预验收

- [ ] 核实市场及候选版本后，在 `plugins/rhino/plugin.json` 推进版本，构建并验证派生版本、双目标、portable ZIP／Yak、签名 receipt、SBOM、合同和资产摘要。主仓 `.github/workflows/build-rhino-plugin.yml` 与插件仓 `.github/workflows/release-plugin.yml` 继续使用现有入口。提交并推送候选源码，工作流和候选 tag 指向核对后的精确 SHA。
- [ ] 跑三套全量命令和打包／Host 消费检查。按获准候选流程使用同一份制品，实际从旧版经开发侧认证候选路径更新。记录实际 wrapper、Bridge、模型、合同与包摘要。
- [ ] 用 Tauri MCP 聊天、GPT-6 Luna 对 75 个工具逐项调用，agent-desktop 在 Rhino／GH 独立核验。记录每项工具名、输入、调用 ID、参数与错误、成功后条件和证据。另验收三个角色、三 Skill、知识库证据、审批、连接诊断和重启，按 Spec 记录为独立工作流。
- [ ] 缺项或失败回到所属任务修复，提交并推送后重建候选并复跑受影响链路，再核定全量结果。待发布 SHA 以实际候选制品为准。主仓记录预验收结果并推送。

### 任务 15　发布同一候选并通过真实市场更新验收

- [ ] 按独立仓 `docs/releasing.md` 冻结待提升资产、上一市场快照摘要与预期下一序号。走现有正式发布者授权。用 `sign-draft` 和 `sign-market-update` 生成签名 receipt 及 Stable 更新审阅产物。发布经确认的精确资产，匿名重取验证字节和签名，由市场生成器生成、原子提交并推送市场树。保持其他包的原有资产和签名。
- [ ] 用 Tauri MCP 在旧签名 Rhino 安装上走「插件 → 发现 → Rhino → 更新到最新版本」。测取消／恢复、重启及安装失败恢复边界，核对市场、包和 Rhino 实际 Bridge 身份。
- [ ] 正式市场版再次用 GPT-6 Luna 逐项调用 75 项工具并通过 agent-desktop 独立核对。另核对多实例、多会话、四条原生命令、三角色、三技能和知识库异步。不得把候选结果带作 Stable 通过。失败时沿递增签名快照恢复，经必要修复重新验证。
- [ ] 复查插件仓远端市场提交、正式快照和客户端更新结果一致。主仓将可分享的验收记录和版本核对结果提交并推送，分别标记候选与 Stable 证据。

### 任务 16　清理开发产物，复跑并推送最终状态

- [ ] 对照任务 01 的基线、各项暂存记录和本轮产物清单。清掉本轮失效测试脚本、临时调试代码、重复夹具、临时试验目录、旧本地候选包与可丢弃的测试数据。仅清理明确归属的文件，清理前核验绝对路径。保留最新正常开发内容、仍管用的精简回归测试、验收证据、签名发布历史和已约定保留的预览链接及资源。
- [ ] 更新 Agent Server 与 Desktop 长期架构、插件交付和测试说明，登记真实状态和证据。重新运行受影响测试和两个仓库的最终作用域检查，核对无旧 Skill 引用、无旧同步知识库入口、无开发残留被暂存。
- [ ] 分别提交并推送两个仓库最后一次清理，核对对应远端 SHA。最终报告市场版本、正式 75 项通过／失败／未测数量、角色与技能结果、保留的验证入口及既有未提交改动。

## 已验证的执行记录

| 范围 | 已取得的证据 | 待验收 |
| --- | --- | --- |
| 07–08 | 主仓 `128abdc4`、`7ffc976c` 和插件仓 `98a768b0`、`5558d30`。签名候选的插件详情显示三个角色及三个技能。GPT-6 Luna 从 Tauri 测试建模指南、一次调用场景速览，以及视口默认模式、Shaded 和无效模式。独立 Rhino 检查与回执证实测试实体为 10×20×30 mm，体积 6000 mm³。 | 单独补测视口截图时模型未入镜。 |
| 09–12 | 主仓 `b4a55737`、`ec1220f9`、`928a9182`，插件仓 `3ea95cf`。Agent Server 全量 1262 通过、67 跳过。Desktop 全量 Jest 903 通过，类型检查通过，最新审批与展示相关 Jest 103 通过。Windows Tauri 在实际 GPT-6 Luna 点名中启动检查员、建模员与 Grasshopper 角色。建模工具进入主输入区审批，允许一次后卡片消失、原子线程继续，父线程空闲时未自动运行。错误父会话和普通入口无法读取子线程。实机停启 Agent Server 后，子线程 `d3ffa8bc` 以原 Run `01a209bd-c6da` 和暂停状态恢复，点击「继续会话」才重新显示原审批。拒绝后卡片消失，原输入框恢复。 | 批量审批与追加指令实机覆盖、知识库真实证据依赖等待以及 Desktop E2E 全量。 |
| 13 | 插件仓 `80860e3`、`72ceefa`。Windows 运行六项箱体、九项棱柱、十一项通孔的正反例评估，两轮阈值结论一致。有界候选补丁允许指定范围、拒绝越界范围，原源码未被补丁执行器写入。上游的 sweep-cap 与 layer-parent 补丁各改变三个白名单文件。两项修复各自的原基线、候选、还原基线均编译成功，还原基线的文件摘要与初始基线一致。 | 独立原生验收和修复前后工程判定，再覆盖其余应用场景。 |
| 14 | 0.1.22 草稿经 GitHub Actions 完成候选签名与市场预览。Windows Tauri 联合 Rhino／Grasshopper 验收发现两项缺口。图层查询异常包在旧成功响应里。Grasshopper 文档创建成功后，后续逐条工具进入原生上一租约结果未知保护。在 Agent UI、真实 Grasshopper 窗口和原生租约分类中均可观察。0.1.22 保留为已签名的历史候选，排除出 Stable 提升。插件仓 `de18a63` 已对齐 24 个同名异常分支，Connector 全量 464 通过、22 跳过。 | 以修复后的制品重跑 Rhino／Grasshopper，完成 75 项工具逐条独立证据。 |
| 15–16 | 正式市场保持 Rhino 0.1.21、序号 12。 | 完成候选验收后再冻结精确资产及市场摘要，按发行文档取得正式发布授权、执行正式市场验收和清理。 |

0.1.23 草稿的源码为插件仓 `f6d095849168a2b4bc3cc78f18bf6f976da83e24`，归档摘要为 `sha256:7187a0d2c269512a533717f2f8200ac4ed7b09e33030c584cb22171e3283c8c7`。双目标 Native 构建完成，原生测试 127 通过，插件仓全量 120 通过。候选签名和序号 13 的市场审阅文件已由 Agent Server 独立验签。签名包通过专用验证状态安装，实际 Rhino Bridge 和 Connector 均返回 0.1.23。Grasshopper 创建文档后，在同一实际会话连续调用五项查询和组件目录工具成功。独立界面核验了空白 Grasshopper 文档与两个分开放置的 Rhino 实体。空字符串图层查询现在由 Tauri 显示为真实失败。

Tauri MCP 在 0.1.23 的 Rhino 设置弹窗依次核对 `mcpversion`、`mcptest`（Grasshopper 打开）、`mcpstop`、`mcpstart`。版本输出为 `RhinoMCPPlugin version 0.1.23.0`，原生自测为 67 通过、0 失败，监听端口 1999 可经设置停止并重新启动。GPT-6 Luna 另走真实对话创建球体、创建指定父层的子图层及切换当前图层，分别核对回执、活动图层与 Rhino 几何。原生自测单列，不能充作 75 个对话工具的逐项验收。

0.1.23 扩大预验收时复现另一条连续调用缺口。草图工具 `gh_get_canvas_state` 已返回，新的 Bridge 租约仍把它视为未结算，正常审批后的 `gh_build_graph` 因此未派发。0.1.24 的受管 Connector 在收到终态响应后确认当前租约收尾，原生侧保留真正未确认的回执和通用命令／脚本的保守处理。0.1.23 作为历史候选保留，退出 Stable 提升。0.1.24 来源为 `7627c6cc398e90d8384d4501420e42bb31bf6926`，归档摘要为 `sha256:c378cc0bb3ca72e44b7f011866dbc5849e1a96e71af9cd6f5c2afd66beb636b3`，最新原生回归 137 通过，Connector 464 通过、22 跳过。GPT-6 Luna 在 Windows Tauri 使用该精确签名制品完成创建定义、读取画布、审批建图与顺序读回；超范围 Slider 变体返回真实失败并回滚，后续读回仍可执行。

0.1.24 的市场预览序号为 13，正式快照仍为 12。预览快照摘要 `sha256:da5c856f30f5076b951b884e641af495811970917150913d551d0f48a3c17caa`，Agent 快照摘要 `sha256:f1031ea907b04b2d0bb3bbeca2117cee77ade8c9dc4597a991619f548cc8d26a`。签名流程和 Agent Server 独立验签均已通过。正式发布仍要求完整候选验收和发行文档规定的精确制品授权。

Desktop 标准浏览器全量首次为 126 通过、16 失败、5 跳过。其中七个普通会话停止相关用例在恢复浏览器原有停止行为后复跑通过。知识库与侧栏定向复跑 6 通过，包含并发、只读会话、关闭胶囊标签及历史重载。浏览器夹具通过与 GPT-6 Luna 正式知识证据召回是两个独立验收项。

Windows Tauri 主会话暂停并继续的实机验证发现，Agent Server 同时收到 `context` 和 `config.configurable` 会拒绝创建续跑。恢复请求现在使用一个 SDK 配置入口，并从已确认的模型检查点接回同一会话。实机原 Run `01a209f6-e106` 结束为中断，点击「继续会话」后同一线程以 GPT-6 Luna 运行 `01a209f6-fb2e`，成功调用 `gh_get_document_info`（`call_c6a8f4f8029a43df9fcdf43078988f01`）。测试发现传空图 ID 会得到工具错误，随后使用已命名的 `od_qa_topology` 读回成功（`call_a36156504a7345a883018d8e45c503dd`）。这项验证单列于审批检查点的子线程恢复。

0.1.24 的后续 Grasshopper 预验收通过 `gh_list_components`、`gh_get_component_info`、`gh_get_component_type_info` 与 `gh_batch_get_component_type_info`。GPT-6 Luna 分别取得审批后，布局三个现有组件（`call_a7d613c76711446aa1e13af66ee61110`）、过期 Addition（`call_bb8fb5df02fa44829510488712f9c77c`）并重新求解（`call_32227bcb67c64ec286b8e2b23a162adf`）。读回 Addition 的输出 0.7（`call_4f8bb96568ea4432af1cc7f6e1eb1cc4`），无警告或错误。`agent-desktop` 独立截获布局后的两个滑块、Addition 及两条连线。

同机启动两个 Rhino 8 实例后，端口 1999 和 2000 各由自己的 Rhino 进程监听，均显示 Bridge 0.1.24。OpenDesign 设置看到两个实例和各自的 Grasshopper 状态。用设置将目标改为 2000 后，新会话中的文档摘要报告 0 个对象，设置页显示第二个实例命令计数更新。与此同时，「定位窗口」对第二个实例返回「无法确认 Rhino 命令结果」，独立窗口核对未观察到该实例获得焦点。这项功能仍待修复和复验。

配到端口 2000 的两个主会话中，真实 GPT-6 Luna Run `01a20a02-bbf3` 与 `01a20a02-bf08` 时间重叠，最后均为成功。首个会话在未找到指定对象的工具错误后继续成功读取选择（`call_e6b5461c37504700961a2e35df28b3c6`），第二个会话成功读回空对象列表（`call_61b10261d40a451abe261145e74e2d00`）。这项记录覆盖同端口并发读取和单会话报错后的继续读取，跨会话写入及断线边界需要另外验证。

主仓 `60d8ebb8` 包含主会话继续的修复，`af6d6814` 包含配置切换时保留活动连接的修复。Agent Server 最新全量 1267 通过、67 跳过。续跑、Workspace 授权与活动回执的定向回归 45 通过，插件 MCP 与连接池的定向回归 46 通过。Desktop 聊天活动定向回归 38 通过，类型检查通过。

端口 2000 的测试文档中，`begin_undo_group`（`call_a4c520cdce474d7f9f6b2a42de43e451`）和 `end_undo_group`（`call_bc3fb7f013b54a91813e007d20bb9853`）在正常审批下包住一次 `create_objects`，批量创建两个点。随后一次 `undo`、一次 `redo`，三次真实 `get_document_summary` 读回对象数为 2、0、2。`describe_capabilities` 返回 70 个 Native Bridge 命令。签名 MCP 目录列出 75 项，其中另外五项由 Connector 直接实现，包含建模指南和四项 RhinoScript 文档工具。

0.1.24 对应插件源码的全仓构建、签名、市场与交付测试 120 通过。Desktop 最新全量 Jest 904 通过，浏览器 Playwright 134 通过、8 失败、5 跳过。八项出现于审批传输错误反馈、相邻插件及技能引用、技能目录和分类工具详情，仍需查清触发原因并复验。

多实例预验收复现 OpenDesign 保存普通插件配置时会立即回收已有 Connector，导致活动 Run 的后续工具跳到新的端口。修复后，已建连的活动 Run 保留原 Connector 到结束，后续 Run 获取新配置。Windows Tauri 用端口 2000 的对象触发审批，在等待时将配置目标改为 1999。获批后，`update_object_attributes`（`call_c66be6c88aa34a0a970fbf0fc3b572ce`）和 `get_object_attributes`（`call_1362bfdad70446249192c751c2df132e`）均成功，并读回原对象的 `qa=port-pinned-2000`。原连接失效后的变更处理仍受现有错误和授权约束。

0.1.24 候选的 27 项 Grasshopper 工具各有至少一个 GPT-6 Luna 成功回执。两滑块从 0.3、0.4 调到 0.5、0.4，断连并接回同一端口后 Addition 输出为 0.9。独立测试图创建圆并成功截到 PNG（`call_1cf54310073c440d83dde8cabd14e1ad`），清理该图后原有三组件、两条连线仍在。清画布首次在派发前未找到监听实例。核对监听恢复且测试图仍有三个对象后重新发起，`gh_clear_canvas`（`call_e4c174a658574ae89577b53baae8d105`）成功，后续画布读回 0 个对象。

同一候选在实机保留两个源盒，交集、并集和差集分别测得约 4200、7800、1800 mm³。环形面面积约 47.1239 mm²，封口拉伸体积约 301.5929 mm³，放样结果有效，封口扫掠体积约 150.7964 mm³。盒体 Z=0 的实测截面为一个闭合回路，面积 200 mm²，周长 60 mm。

## 共用验证命令

| 执行位置 | 命令与通过条件 |
| --- | --- |
| OpenDesign 根 | `pwsh -NoProfile -File scripts/check-docs.ps1`，以及受影响路径的 `git diff --check`。文档检查退出 0 |
| `apps/backend/agent-server` | `uv lock --check`、`uv run python -m pytest -q tests/agent tests/test_langgraph_config.py tests/settings`、`uv run python -m pytest -q`。新增或受影响的断言均通过，外部 skip 单列 |
| `apps/desktop` | `pnpm run typecheck`、`pnpm run check:plugin-contracts`、`pnpm test`、`pnpm run lint`、`pnpm run format:check`、`pnpm run build`、`pnpm run test:e2e`。SDK/HTTP 合同变化另跑 `pnpm run check:agent-http-contracts` |
| 插件仓根 | `python -B -m unittest discover -s tests -v`。合同、签名及市场生成器检查通过 |
| `plugins/rhino/connector` | `uv sync --frozen --extra test`、`uv run --frozen --extra test python -m pytest -q`。现有包、Connector、合同及集成断言通过 |
| `plugins/rhino` | `dotnet build native/RhinoMcpBridge.csproj -c Release -p:RestoreLockedMode=true`、`dotnet test native/tests/RhinoMcpBridge.Tests.csproj -c Release -p:RestoreLockedMode=true`。固定管道原生测试与真实 Rhino 操作错开 |

代码变更后按各适用 AGENTS.md 更新已有 graphify 图。用 [仓库测试手册](../../development/testing.md) 和 [Rhino Tauri 验收入口](../../../apps/desktop/tests/e2e/rhino-plugin-tauri-checklist.md) 复核受影响行为。报告每项实际命令、结果、基线失败与未完成的实机前提。
