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

- [x] 在插件包 `experiments/` 保留上游已确认任务、参考夹具、测量器及候选修复相对目录与许可。验证范围以 Spec 的建模、编辑、截面、3D 几何、视口和 GH 为准。接 `connector/tests/live/` 到正常 Windows 会话并对照正例、反例和原生工程读数。
- [x] 适配上游有界候选修复。由当前会话在本任务工作目录外准备指定输入和补丁文件，当前分支保持正常编辑，使用可丢弃的测试制品完成基线、候选、基线复核。禁止开临时 Git 分支或 worktree，禁止委派实现／审阅。复核候选范围、原通过项与补丁复现。上游新增能力构建流程已暂缓。
- [ ] 对照相同夹具、阈值和版本记录可审阅证据。提交并推送插件仓的长期可执行评估器、夹具和回归入口。

### 任务 14　构建不可变候选并跑全量预验收

- [x] 核实市场及候选版本后，在 `plugins/rhino/plugin.json` 推进版本，构建并验证派生版本、双目标、portable ZIP／Yak、签名 receipt、SBOM、合同和资产摘要。主仓 `.github/workflows/build-rhino-plugin.yml` 与插件仓 `.github/workflows/release-plugin.yml` 继续使用现有入口。提交并推送候选源码，工作流和候选 tag 指向核对后的精确 SHA。
- [ ] 跑三套全量命令和打包／Host 消费检查。按获准候选流程使用同一份制品，实际从旧版经开发侧认证候选路径更新。记录实际 wrapper、Bridge、模型、合同与包摘要。
- [ ] 用 Tauri MCP 聊天、GPT-6 Luna 对 75 个工具逐项调用，agent-desktop 在 Rhino／GH 独立核验。记录每项工具名、输入、调用 ID、参数与错误、成功后条件和证据。另验收三个角色、三 Skill、知识库证据、审批、连接诊断和重启，按 Spec 记录为独立工作流。
- [x] 缺项或失败回到所属任务修复，提交并推送后重建候选并复跑受影响链路，再核定全量结果。待发布 SHA 以实际候选制品为准。主仓记录预验收结果并推送。

### 任务 15　发布同一候选并通过真实市场更新验收

- [x] 按独立仓 `docs/releasing.md` 冻结待提升资产、上一市场快照摘要与预期下一序号。走现有正式发布者授权。用 `sign-draft` 和 `sign-market-update` 生成签名 receipt 及 Stable 更新审阅产物。发布经确认的精确资产，匿名重取验证字节和签名，由市场生成器生成、原子提交并推送市场树。保持其他包的原有资产和签名。
- [x] 用 Tauri MCP 从旧签名 Rhino 安装完成正式市场更新、暂停、页面重载和继续，核对市场、签名安装包和实际 Bridge 身份。取消和安装记录写入失败的恢复由 Agent Server 的隔离回归覆盖。
- [x] 正式市场版用 GPT-6 Luna 逐项调用 75 项工具并通过 agent-desktop 独立核对。多实例、多会话、四条原生命令、三角色、三技能和知识库异步有单独记录。待审批的 Grasshopper 写入完成了 Agent Server 实机重启复验。
- [ ] 复查插件仓远端市场提交、正式快照和客户端更新结果一致。主仓将可分享的验收记录和版本核对结果提交并推送，分别标记候选与 Stable 证据。

### 任务 16　清理开发产物，复跑并推送最终状态

- [x] 对照任务 01 的基线、各项暂存记录和本轮产物清单。清掉本轮失效测试脚本、临时调试代码、重复夹具、临时试验目录、旧本地候选包与可丢弃的测试数据。仅清理明确归属的文件，清理前核验绝对路径。保留最新正常开发内容、仍管用的精简回归测试、验收证据、签名发布历史和已约定保留的预览链接及资源。
- [ ] 更新 Agent Server 与 Desktop 长期架构、插件交付和测试说明，登记真实状态和证据。重新运行受影响测试和两个仓库的最终作用域检查，核对无旧 Skill 引用、无旧同步知识库入口、无开发残留被暂存。
- [ ] 分别提交并推送两个仓库最后一次清理，核对对应远端 SHA。最终报告市场版本、正式 75 项通过／失败／未测数量、角色与技能结果、保留的验证入口及既有未提交改动。

## 已验证的执行记录

| 范围 | 已取得的证据 | 待验收 |
| --- | --- | --- |
| 07–08 | 主仓 `128abdc4`、`7ffc976c` 和插件仓 `98a768b0`、`5558d30`。签名候选的插件详情显示三个角色及三个技能。GPT-6 Luna 从 Tauri 测试建模指南、一次调用场景速览，以及视口默认模式、Shaded 和无效模式。独立 Rhino 检查与回执证实测试实体为 10×20×30 mm，体积 6000 mm³。 | 单独补测视口截图时模型未入镜。 |
| 09–12 | 主仓 `b4a55737`、`ec1220f9`、`928a9182`，插件仓 `3ea95cf`。Agent Server 全量 1262 通过、67 跳过。Desktop 全量 Jest 903 通过，类型检查通过，最新审批与展示相关 Jest 103 通过。Windows Tauri 在实际 GPT-6 Luna 点名中启动检查员、建模员与 Grasshopper 角色。建模工具进入主输入区审批，允许一次后卡片消失、原子线程继续，父线程空闲时未自动运行。错误父会话和普通入口无法读取子线程。实机停启 Agent Server 后，子线程 `d3ffa8bc` 以原 Run `01a209bd-c6da` 和暂停状态恢复，点击「继续会话」才重新显示原审批。拒绝后卡片消失，原输入框恢复。 | 批量审批与追加指令实机覆盖、知识库真实证据依赖等待以及 Desktop E2E 全量。 |
| 13 | 插件仓 `80860e3`、`72ceefa`。Windows 运行六项箱体、九项棱柱、十一项通孔的正反例评估，两轮阈值结论一致。有界候选补丁允许指定范围、拒绝越界范围，原源码未被补丁执行器写入。上游的 sweep-cap 与 layer-parent 补丁各改变三个白名单文件。两项修复的原基线、候选和还原基线均编译成功，并在原生 Rhino 独立完成三方工程对照。 | 工程评估剩余应用场景和上游完整的基线回归集。 |
| 14 | 0.1.22 草稿经 GitHub Actions 完成候选签名与市场预览。Windows Tauri 联合 Rhino／Grasshopper 验收发现两项缺口。图层查询异常包在旧成功响应里。Grasshopper 文档创建成功后，后续逐条工具进入原生上一租约结果未知保护。在 Agent UI、真实 Grasshopper 窗口和原生租约分类中均可观察。0.1.22 保留为已签名的历史候选，排除出 Stable 提升。插件仓 `de18a63` 已对齐 24 个同名异常分支，Connector 全量 464 通过、22 跳过。 | 以修复后的制品重跑 Rhino／Grasshopper，完成 75 项工具逐条独立证据。 |
| 15–16 | 市场序号 13 已提供 Rhino 0.1.28。Windows Tauri 已从 0.1.21 更新，正式版 75 项 MCP 工具各有成功回执。 | 见下方正式版回归、收尾记录和剩余覆盖边界。 |

0.1.23 草稿的源码为插件仓 `f6d095849168a2b4bc3cc78f18bf6f976da83e24`，归档摘要为 `sha256:7187a0d2c269512a533717f2f8200ac4ed7b09e33030c584cb22171e3283c8c7`。双目标 Native 构建完成，原生测试 127 通过，插件仓全量 120 通过。候选签名和序号 13 的市场审阅文件已由 Agent Server 独立验签。签名包通过专用验证状态安装，实际 Rhino Bridge 和 Connector 均返回 0.1.23。Grasshopper 创建文档后，在同一实际会话连续调用五项查询和组件目录工具成功。独立界面核验了空白 Grasshopper 文档与两个分开放置的 Rhino 实体。空字符串图层查询现在由 Tauri 显示为真实失败。

Tauri MCP 在 0.1.23 的 Rhino 设置弹窗依次核对 `mcpversion`、`mcptest`（Grasshopper 打开）、`mcpstop`、`mcpstart`。版本输出为 `RhinoMCPPlugin version 0.1.23.0`，原生自测为 67 通过、0 失败，监听端口 1999 可经设置停止并重新启动。GPT-6 Luna 另走真实对话创建球体、创建指定父层的子图层及切换当前图层，分别核对回执、活动图层与 Rhino 几何。原生自测单列，不能充作 75 个对话工具的逐项验收。

0.1.23 扩大预验收时复现另一条连续调用缺口。草图工具 `gh_get_canvas_state` 已返回，新的 Bridge 租约仍把它视为未结算，正常审批后的 `gh_build_graph` 因此未派发。0.1.24 的受管 Connector 在收到终态响应后确认当前租约收尾，原生侧保留真正未确认的回执和通用命令／脚本的保守处理。0.1.23 作为历史候选保留，退出 Stable 提升。0.1.24 来源为 `7627c6cc398e90d8384d4501420e42bb31bf6926`，归档摘要为 `sha256:c378cc0bb3ca72e44b7f011866dbc5849e1a96e71af9cd6f5c2afd66beb636b3`，最新原生回归 137 通过，Connector 464 通过、22 跳过。GPT-6 Luna 在 Windows Tauri 使用该精确签名制品完成创建定义、读取画布、审批建图与顺序读回；超范围 Slider 变体返回真实失败并回滚，后续读回仍可执行。

0.1.24 的市场预览序号为 13，正式快照仍为 12。预览快照摘要 `sha256:da5c856f30f5076b951b884e641af495811970917150913d551d0f48a3c17caa`，Agent 快照摘要 `sha256:f1031ea907b04b2d0bb3bbeca2117cee77ade8c9dc4597a991619f548cc8d26a`。签名流程和 Agent Server 独立验签均已通过。正式发布仍要求完整候选验收和发行文档规定的精确制品授权。

Desktop 标准浏览器全量首次为 126 通过、16 失败、5 跳过。其中七个普通会话停止相关用例在恢复浏览器原有停止行为后复跑通过。知识库与侧栏定向复跑 6 通过，包含并发、只读会话、关闭胶囊标签及历史重载。浏览器夹具通过与 GPT-6 Luna 正式知识证据召回是两个独立验收项。

Windows Tauri 主会话暂停并继续的实机验证发现，Agent Server 同时收到 `context` 和 `config.configurable` 会拒绝创建续跑。恢复请求现在使用一个 SDK 配置入口，并从已确认的模型检查点接回同一会话。实机原 Run `01a209f6-e106` 结束为中断，点击「继续会话」后同一线程以 GPT-6 Luna 运行 `01a209f6-fb2e`，成功调用 `gh_get_document_info`（`call_c6a8f4f8029a43df9fcdf43078988f01`）。测试发现传空图 ID 会得到工具错误，随后使用已命名的 `od_qa_topology` 读回成功（`call_a36156504a7345a883018d8e45c503dd`）。这项验证单列于审批检查点的子线程恢复。

0.1.24 的后续 Grasshopper 预验收通过 `gh_list_components`、`gh_get_component_info`、`gh_get_component_type_info` 与 `gh_batch_get_component_type_info`。GPT-6 Luna 分别取得审批后，布局三个现有组件（`call_a7d613c76711446aa1e13af66ee61110`）、过期 Addition（`call_bb8fb5df02fa44829510488712f9c77c`）并重新求解（`call_32227bcb67c64ec286b8e2b23a162adf`）。读回 Addition 的输出 0.7（`call_4f8bb96568ea4432af1cc7f6e1eb1cc4`），无警告或错误。`agent-desktop` 独立截获布局后的两个滑块、Addition 及两条连线。

同机启动两个 Rhino 8 实例后，端口 1999 和 2000 各由自己的 Rhino 进程监听，均显示 Bridge 0.1.24。OpenDesign 设置看到两个实例和各自的 Grasshopper 状态。用设置将目标改为 2000 后，新会话中的文档摘要报告 0 个对象，设置页显示第二个实例命令计数更新。首次从后台触发「定位窗口」时没有获得焦点。复测先由 Tauri MCP 将 OpenDesign 设为前台，再点击第二个实例的「定位窗口」。`agent-desktop` 确认端口 2000 的窗口获得焦点，最小化后也能恢复并聚焦。保持端口 2000 的窗口在前台，配置目标 1999 的新会话仍读回原文档的 11 个对象与相机参数。

配到端口 2000 的两个主会话中，真实 GPT-6 Luna Run `01a20a02-bbf3` 与 `01a20a02-bf08` 时间重叠，最后均为成功。首个会话在未找到指定对象的工具错误后继续成功读取选择（`call_e6b5461c37504700961a2e35df28b3c6`），第二个会话成功读回空对象列表（`call_61b10261d40a451abe261145e74e2d00`）。这项记录覆盖同端口并发读取和单会话报错后的继续读取，跨会话写入及断线边界需要另外验证。

主仓 `60d8ebb8` 包含主会话继续的修复，`af6d6814` 包含配置切换时保留活动连接的修复。Agent Server 最新全量 1267 通过、67 跳过。续跑、Workspace 授权与活动回执的定向回归 45 通过，插件 MCP 与连接池的定向回归 46 通过。Desktop 聊天活动定向回归 38 通过，类型检查通过。

端口 2000 的测试文档中，`begin_undo_group`（`call_a4c520cdce474d7f9f6b2a42de43e451`）和 `end_undo_group`（`call_bc3fb7f013b54a91813e007d20bb9853`）在正常审批下包住一次 `create_objects`，批量创建两个点。随后一次 `undo`、一次 `redo`，三次真实 `get_document_summary` 读回对象数为 2、0、2。`describe_capabilities` 返回 70 个 Native Bridge 命令。签名 MCP 目录列出 75 项，其中另外五项由 Connector 直接实现，包含建模指南和四项 RhinoScript 文档工具。

0.1.24 对应插件源码的全仓构建、签名、市场与交付测试 120 通过。Desktop 最新全量 Jest 904 通过，浏览器 Playwright 134 通过、8 失败、5 跳过。以实施前主仓提交 `33268a5f` 的只读源归档定向重跑这八项。同样的七项审批传输、相邻引用和技能目录用例失败。分类工具的流式回答用例在基线通过，在当前代码定向连续复跑三次也通过。全量运行的 8 项失败原数保留。

插件仓首次远端验证 `45248984628` 中，两项测试在 Windows CP1252 下读取包含中文配置的文件时解码失败。插件仓 `edb6e3d` 为这两处测试显式指定 UTF-8。以关闭 Python UTF-8 模式的环境重跑定向测试，两项均通过。重新计算的发行输入标识和已签名 ZIP 的摘要均与原候选一致。

下一次远端验证 `45265543384` 的 Rhino、RFEM 和独立 Windows 夹具均通过，根目录 120 项测试全部通过。该步骤随后引用了已随退役技能删除的测试文件，导致整次运行失败。插件仓 `5c47dc5` 去掉失效入口，并将 Rhino 独立工程评估加入 Windows CI。同一提交远端复跑 `45267296020` 的四项作业全部通过。

0.1.24 的三个插件角色均在 Tauri 中由 GPT-6 Luna 点名执行到完成。检查员读回场景（子线程 `2eed4e44`，`call_6f392e906d604453ab9f39f360dccc7d`），Grasshopper 构建员读回定义与画布（子线程 `be736070`，`call_c8b7e7cd088b478cab1e3bcbfa819b66` 和 `call_2c603948550f46478317b1c72b965530`）。建模员从自身子线程 `9199ccd7` 请求创建指定点，用户在主会话允许一次，子线程完成创建（`call_f3d6503d7ee840548229214a8b9c088e`）并读回该对象（`call_1d3c690739e34b048faa9662764694b5`）。

插件仓 `af2fe47` 补齐工程评估所需的上游 Grasshopper 文档身份模块和场景夹具保存入口。评估接入已选定的 Windows 测试 Bridge，读取 Grasshopper 求解和参数前后核验文档身份。工程评估离线用例 58 项通过，已签名 0.1.24 的发行输入标识未变。隔离的 2002 实例实测保存专用 Rhino 场景并记录摘要，认领一个空 Grasshopper 定义，拒绝错误定义 ID，再清理至 0 个定义。

Rhino 8.26.25349.19001 在三个独立实例中分别调用上游扫掠基线、补丁候选和还原基线的编译方法。使用上游半径 100 mm、截面 20×10 mm 的四分之一环夹具和七个工况。原基线请求封口仍有 8 条裸边，还原基线读数逐项相同。候选在两个 `closed` 值下均得到有效闭合实体，体积约 31415.9188 mm³，裸边为 0。不可封口的开口轮廓返回清晰错误，文档对象数不变。默认、显式关闭封口和闭轨的四项原读数逐项保留，四条输入曲线均保留。对应三份 Rhino 插件 `.rhp` 的 SHA-256 分别为 `eb48a02a1f18698b58adb82d30ab21f3a8424549f30ec958d43d95641de103ba`、`4460d0e4c952de86e144e0ce340eca9058837b43aa567ca4db16b9b5e85d1929` 和 `32ddc6af1da4045ec03e09dfcc82aa8da9c07b401cd5906a1fdff055b3fc97f8`。

同一 Rhino 版本使用三个独立进程对照上游图层父级修复。候选创建根节点和原有唯一父节点的结果保持一致，并将两个同名 `Part` 放在各自完整路径。缺失父级、歧义父级和同级重名均返回对应错误，图层总数保持不变。还原基线复现原图层表和错误。对应三份 Rhino 插件 `.rhp` 的 SHA-256 分别为 `ba0809c83c7116bd76820bf276f7f9cc6f2d994ac9ec6cb7cf87bf78b73671e9`、`1a4492f146273b31090e748fefbb73b67f0eeb113edb68441394280729eb845b` 和 `03c8764f16e70e8e9eb4962ce23c6c69e8c29fd030383488d33b2a330164d0e5`。这两项原生对照独立于市场候选的 75 工具调用。

使用上游 Grasshopper 圆形夹具从 0.1.24 实机取证时，成功的工具回执仍存在合同差异。`gh_get_graph` 把组件套在对象内部，`gh_get_canvas_state` 缺少分组对象及端口连线，`gh_get_parameter_value` 使用通用数据树格式，其中圆只返回类型名，`gh_run_solution` 缺少上游成功标记。0.1.24 保留为历史签名候选，退出 Stable 提升。

插件仓 `92fb9e4ec92778ea5b6ccf70e9f949b2e8a13c16` 将四项输出改用上游结构。0.1.25 未签名 ZIP 的 SHA-256 为 `ee264c8b8edc0db11eac394cc6496578238db227f415a900fbd946b457317129`，发行序号 24。原生测试 138 通过，Connector 464 通过、22 跳过。Windows Rhino 独立测试实例用同一 0.1.25 构建创建三条同心圆和面积输出。上游评估器从真实求解验证圆心、半径 2／4／6 mm、面积 12.5664／50.2655／113.0973 mm²、连线和节点。一项正确夹具通过，八个衍生反例均被拒绝。清理后测试实例的 Grasshopper 文档数回到 0。新版继续单独做签名、Tauri 工具回执和正式市场验收。

0.1.25 同一构建另外通过实机平移点列和三截面放样夹具。三组独立 Grasshopper 验收均通过正确构造，各自八种反例均正确失败。插件仓远端验证 `45270923442` 通过。签名 `45271459204` 不改 ZIP 字节，签名 receipt SHA-256 为 `8107e6e036983fa709e387008ee3142381a46986741d8cbaf4885019857f5f4f`。市场审阅 `45272028527` 的完整快照摘要为 `1df240602e8fa6c09a4fa70005270ccd583d09a5719e02cbfd957432bea16e1a`，Agent 快照摘要为 `be82e9eb21214b5dd87fbbef3094101a47596ad22cf43ac882a4653fc70345ce`。Agent Server 使用正式公开信任根独立验证了候选签名、归档及市场展示。市场预览为序号 13，正式快照仍为序号 12。

签名 0.1.25 通过真实权限校验装入独立开发验收状态，Tauri MCP 使用 GPT-6 Luna 在测试实例端口 2002 建同心圆并按现有审批运行。主会话 `865d6bed` 中求解 `call_08f6b70ff27340ca99496b43054adca3`、图 `call_ece0c38cc5b747be97b69032e2c170bc`、画布 `call_41b84b5809ab4edbb91d731638d4e460`、圆数据 `call_f0795eaaef374431b60f3e815a74f839` 和面积数据 `call_923076ee6abe4a6d858c07e7cfe1c3f9` 均成功，返回的圆心、半径及面积和独立验算一致。此处证据仅覆盖签名候选，正式市场更新与完整工具复测仍待执行。

0.1.25 的独立 Grasshopper 视窗检查发现，三个组件的坐标虽已更新，画布仍叠放显示。插件仓 `db9c5cf76bf33922595d45817ea011ae839703a1` 补齐了上游的布局失效、画布刷新和布局回执。以 0.1.26 的首个未签名构建在端口 2003 复测，`gh_layout_components` 返回三个组件和两条边，坐标分别为 `(180,140)`、`(360,140)`、`(540,140)`。独立 Windows 桌面观察确认三个节点各自可见，两条连线连接正确。同一实例重跑同心圆评估，正确夹具通过，八个反例被拒绝。0.1.25 保留为历史草稿，后续复验使用重新构建的 0.1.26。

插件仓 `c71b4b669a0508a5c3aaa902c3e9bc0b46ec4ad4` 对齐了 Rhino 对象读回、批量创建、平面区域、层级、删层和撤销／重做回执。Connector 全量 464 通过、22 跳过，Native Release 138 通过，net48 和 net8.0 均完成打包。新 0.1.26 未签名 ZIP 的 SHA-256 为 `dd8b7bca086cdf89f4fbc0c41f6439ae743e53c0352a31778ad5005c8f0d2b4f`，对应发行序号 25。这份制品仍需用本身的 Bridge 做实机验收。

0.1.26 精确包在端口 2003 实测通过批量重名条目、失败条目按位置回传、带内环的平面区域、对象选择和撤销／重做。跨父层创建同名子层时仍失败。插件仓 `a7ab79be245b2bf784c75dcc03564a34300328a1` 以父层 ID 限定同级重名检查，并使用 Rhino 生成默认层名。0.1.27 精确包在端口 2004 用同一夹具复验，异父层同名成功，同父层重名、缺失父层及歧义短名失败。完整父路径成功。批量保留两个重名点和一个失败项，平面区域为一面两环，撤销或重做后独立对象读回与回执一致。Connector 全量 464 通过、22 跳过，双目标构建成功，Native Release 138 通过。0.1.27 ZIP SHA-256 为 `dcf78543766417b2d4e47c9d99ff02c300ed64b4c1cc26d1950d43b0e273238d`，发行序号 26。0.1.26 保留为历史草稿。

0.1.27 在加载同一 Yak 的端口 2005 复跑平移点列、三截面放样和同心圆。每个正确夹具通过，各八个反例均被拒绝。脚本校验后的重连遇到先前运行结果不明保护，重启专用测试实例后从空白场景开始另一项夹具，没有重放前一项的写操作。`agent-desktop` 独立观察到同心圆画布的三个组件各自可见、两条连线正确。候选签名 `45279790585` 和市场审阅 `45280141578` 通过。独立使用正式公开信任锚核对签名 ZIP、序号 13 的预览和三个发布视图的所有文件。签名 receipt SHA-256 为 `a04f6423196214ca17f4f5f5bab98854759e701957a7da06a1698b97c1ded3bc`，完整市场快照 SHA-256 为 `723c743d0a0935e22065b2236639cb3d0df71a3d842ae390e139f74b06f5800f`，Agent 市场快照为 `77a13da148df1c8b0f6c44733d3d40d048595cb8bae9a3f5ad4f06b40ca683a2`。正式市场仍为 0.1.21、序号 12。

插件仓 0.1.27 的四项远端验证 `45279675726`、候选构建 `45279686565` 和主仓消费者打包 `45279920028` 均通过。专用端口 2007 核对 `_delta` 与 `_health`，批量新建 51 点时计数正确、创建 ID 列表截断，51 点几何检查均有效。原地移动的新增和删除均为零，删除回执保留真实对象 ID，切换关闭后无两种回执。在 5050 个对象的同一模型中，交替各采 8 次单点创建，开启时中位 23.69 ms、关闭时 18.59 ms。数据为单机单场景测量。

0.1.27 的 75 项聊天工具均取得正向回执，设置弹窗的 `mcptest` 含 Grasshopper 初次执行为 64 通过、3 失败。原生测试仍按旧字段 `count` 和 `target_instance_id` 验证目录和连线，第一条线被误判后，原生自测未接第二条线，Addition 读回 3.5。插件仓 `dddc5501711b2a0653ae4afb8f3a409fc8009574` 将四处匹配改为上游 `category_count` 和 `target_id`。0.1.28 的工具目录摘要仍为 `1fb8cf329da0ab81c5cba0fcd119295a335b7e34ef3f974e4c4b7ba5beb0f84c`。实机加载 0.1.28 的 Bridge，从 Tauri 设置原入口复跑 `mcptest` 含 Grasshopper，67 通过、0 失败，目录、连线和求解读回均通过。Connector 全量 464 通过、22 跳过，两个 .NET 目标成功构建，Native Release 138 通过。0.1.28 ZIP SHA-256 为 `202f79a5cb5d3e067d1177e9942ed374293b57997589490458f747df3ea78293`，发行序号 27。0.1.27 保留为历史草稿，前一份发布请求取消。

同一 0.1.28 Bridge 从设置弹窗返回 `RhinoMCPPlugin version 0.1.28.0`。`mcpstop` 后 Windows 确认端口 2003 已关闭且 Rhino 进程仍在。对同一实例用 `mcpstart` 指定 2003 后，监听及标题标记恢复，Windows 确认该端口仍由原进程持有。用 0.1.28 便携 Connector 直连校验，Bridge 报告 70 项原生命令，场景快照和摘要的对象数一致。两个候选的工具目录、工具预览、三个角色和三个技能逐文件摘要一致。

正式市场更新的起点已准备。独立的 Windows Tauri 测试状态通过正式市场公开签名验证安装了 0.1.21，插件详情显示 0.1.21，发现页刷新后显示 Rhino。该步骤验证旧版起点，正式提升后才从该状态走市场更新。

签名候选待发布期间复查旧版 Tauri 实例，Agent Server 就绪，Rhino 详情仍显示 0.1.21。Agent Server 的 `test_local_plugin_runtime.py` 复跑 21 项通过，覆盖暂挂和取消下载、安装记录写入失败及安装后取消的旧版恢复。Desktop 的 `use-plugin-lifecycle.test.tsx` 和 `plugins-page.test.tsx` 复跑 39 项通过。正式市场新版的实机更新与恢复验收待发布后进行。

获准发布后，GitHub Release `plugin-rhino-v0.1.28` 指向 `dddc5501711b2a0653ae4afb8f3a409fc8009574`。匿名下载的 ZIP 和签名回执与获批摘要一致，并由正式信任锚验签。插件市场序号 13 的签名快照、发现清单和视图在插件仓 `57ee286223e1f5b0f57b424f4225f7bbe3e18589` 一次推送，其他两包视图逐文件比对一致。GitHub 仓库级 Release 锁当前关闭。市场通过签名、资产摘要和固定源码提交核对实际下载制品。

独立 Windows Tauri 验收中，从已安装 0.1.21 的详情选择「更新最新版本」，下载 0.1.28 时点击「暂停」。页面重载后仍显示旧版 0.1.21 和暂停状态。点击「继续」后完成更新，详情显示 0.1.28、75 个工具、三个技能和三个角色。连接设置读到端口 1999 的 Bridge 0.1.28，对应 Rhino 8.26.25349.19001。正式市场发布提交经远端验证 `45309709462` 的四项作业通过。

0.1.28 候选构建 `45285359096`、四项插件仓验证 `45285342202`、主仓消费者打包 `45285792174`、候选签名 `45285618402` 和市场审阅 `45285896439` 成功。用正式公开信任锚独立验证了签名 ZIP、发现清单、三个发布视图及其中全部文件。0.1.28 签名回执 SHA-256 为 `da1be51216d46365c81e2a3695f6c644e49c6f376d00b316a7f3b0ed2c89cad6`，序号 13 的市场审阅快照为 `4be6fc0293efe1a362c5776b75761a52af4f46dca34160ab85ac2623a9d66dba`，Agent 市场审阅快照为 `c7f1521e8e860fd957d76c89acadf0d9a3942ab88ca97a7d5e7a9e723c6d4e32`。正式发布须确认上述精确制品。

0.1.28 精确签名包装入开发验收状态后，Tauri 插件详情显示三个上游角色和三个随包技能。通过 `@` 选择三个角色，三条异步任务各执行一次。`rhino-inspector` 用 `call_4315cdcde79d479898719442430667cb` 读回毫米和 10 个对象，`rhino-modeler` 用 `call_bcc73282dce54bd1ad4fae0d39ebc5fd` 独立读回 10 个对象，`grasshopper-builder` 用 `call_e9ef9ace60084460b33ff4dd5d42baef` 读回活动空定义。

从 `/` 选择「Rhino 场景速览」只调用一次 `get_context`（`call_9125e031a10e452bbdedce9d478cdd1b`），最终六行。从同一入口选择「Rhino 视口快照」只调用一次 `capture_viewport`（`call_2d576d00f99c4602bca80b4245cffa3d`），回执同时包含图片和 Shaded、800×600 的元数据。独立读取原视口仍为 Wireframe，镜头及相机位置、目标保持。无效显示模式仅产生一次失败回执（`call_0a2208ba69cb4fa3a18d5afe321eea8f`），未重试。从 `/` 选择建模指南，`get_modeling_guidance`（`call_2e84eb346b194a94a6e573e625b63e8a`）读到第 3 版 overview 和六主题目录。

新建专用知识库，通过 Tauri 上传测试 HTML 后，GPT-6 Luna 在主聊天点名 `knowledge-researcher` 并调用 `wait_async_task`，引用 MAT-PARITY-2147 的 2.75 mm 原文。以原任务名追加 MAT-PARITY-2189 的核对，`update_async_task`（`call_b8e935e8ff5e40509dda0ae975f7cae6`）进入同一子线程 `2c46a564`。父任务显式等待后引用 3.50 mm 及对应原文。检索提供文档级出处。

多实例预验收复现 OpenDesign 保存普通插件配置时会立即回收已有 Connector，导致活动 Run 的后续工具跳到新的端口。修复后，已建连的活动 Run 保留原 Connector 到结束，后续 Run 获取新配置。Windows Tauri 用端口 2000 的对象触发审批，在等待时将配置目标改为 1999。获批后，`update_object_attributes`（`call_c66be6c88aa34a0a970fbf0fc3b572ce`）和 `get_object_attributes`（`call_1362bfdad70446249192c751c2df132e`）均成功，并读回原对象的 `qa=port-pinned-2000`。原连接失效后的变更处理仍受现有错误和授权约束。

0.1.24 候选的 27 项 Grasshopper 工具各有至少一个 GPT-6 Luna 成功回执。两滑块从 0.3、0.4 调到 0.5、0.4，断连并接回同一端口后 Addition 输出为 0.9。独立测试图创建圆并成功截到 PNG（`call_1cf54310073c440d83dde8cabd14e1ad`），清理该图后原有三组件、两条连线仍在。清画布首次在派发前未找到监听实例。核对监听恢复且测试图仍有三个对象后重新发起，`gh_clear_canvas`（`call_e4c174a658574ae89577b53baae8d105`）成功，后续画布读回 0 个对象。

同一候选在实机保留两个源盒，交集、并集和差集分别测得约 4200、7800、1800 mm³。环形面面积约 47.1239 mm²，封口拉伸体积约 301.5929 mm³，放样结果有效，封口扫掠体积约 150.7964 mm³。盒体 Z=0 的实测截面为一个闭合回路，面积 200 mm²，周长 60 mm。

0.1.24 的 Tauri 设置弹窗再次实测四条原生命令。`mcpversion` 输出 `0.1.24.0`。`mcptest` 启用 Grasshopper 后为 67 通过、0 失败。`mcpstop` 停止端口 1999，Windows 独立监听检查确认 1999 关闭且 2000、2001 保持监听。`mcpstart` 显式请求占用中的 2000 返回原冲突提示，改用自动端口后 1999 正常恢复。三项高权限 MCP 工具单独在验收实例走正常审批。C# 返回 `OD_QA_CS_42`，RhinoScript Python 返回一个测试点 GUID，原生命令 `_SelAll` 返回各对象类型的选中数量。

真实知识库验收通过 Tauri 的文件选择器上传自造 HTML。文档有两项可检索分块，页面显示覆盖不完整。选中 `@knowledge-researcher` 启动独立子线程 `0267257b`，其调用了文档浏览、词法搜索和证据读回。父会话 `d08fbc68` 先启动任务（`call_93f7e0166cd84bc2aad00b336eb5ad70`），再明确等待（`call_aeb65b561bdc4c6791917ae48e4743b6`）。最终答复引用了该文件的真实原文，正确返回测试记录 `MAT-PARITY-2147` 的 2.75 mm，并说明原文的测试适用条件。该 HTML 没有提供页码或行号。

通过原任务名追加对照记录后，`update_async_task` 在同一个 `0267257b` 子线程创建 Run `01a20a2c-5ab0-7362-a4d8-a2a32cede34d`。父会话明确等待，在新答复中引用同一测试文件，并读回 `MAT-PARITY-2189` 的 3.50 mm。

从 `/` 技能选择器运行「Rhino 视口快照」验证了模型未入镜。相机预先设到远离模型的位置。该回合只读取一次技能并调用一次 `capture_viewport`（`call_71e95c92b8734e5a816ba15dc40a07d9`），回执有图片和元数据。展开工具组及该工具行，两者在同一结果中可见。截图为 800×600，显示 0/11 个对象，相机坐标保持预置值。

同一父会话启动两个 `rhino-modeler` 任务，各自实际调用创建测试图层并停在审批。主 Agent 等待两项后，只对「待审批取消甲」调用 `cancel_async_task`。子线程 `ff050fbd` 为取消，子线程 `a9d2c4d3` 仍待审批。主输入区只显示乙的审批卡，拒绝该卡时没有提交甲的决定。

### 0.1.27 签名候选的逐项工具成功回执

与签名包目录比对，75 项工具均有 Windows Tauri、GPT-6 Luna 正向调用。以下记录同一精确候选的 48 项 Rhino／Connector 和 27 项 Grasshopper 探测及实际操作。端口 2004 为 Rhino 场景，2006 为 Grasshopper 和原生命令测试，2007／2008 分别用于 Python 与 C#。正式市场版的复验单列。

端口 2004 的 `describe_capabilities` 同时报告 Connector 和 Bridge 为 0.1.27。空父层字符串正确失败，改用现有父层后两枝同名子层都创建成功。撤销后按 GUID 查询不到测试点，重做恢复。独立 RhinoCommon 读数确认两个源盒子各 6000 mm³，并集 7800、交集 4200、差集 1800 mm³，平面区域一面两环、面积约 47.12389 mm²。Windows Rhino 视图独立显示实体和分层结果。

端口 2006 的 Grasshopper 画布独立可见两个滑块、Addition、连线及预览 Circle。求解结果从 0.7 更新到 0.9。清理指定图保留 Addition 图，清画布后的组件与连线归零。原生命令 `_SelAll` 成功后，独立 Rhino 窗口显示选中点；后续新租约读回遇到不明结果保护。Python 和 C# 在不同测试实例中经界面批准，分别返回点 GUID `154ecc9d-6e9c-454d-9ad8-4ee8b9826521` 和输出 `OD27_LUNA_CS_42`。

| 工具 | 会话 ID 前缀 | 成功调用 ID | 提交参数 |
| --- | --- | --- | --- |
| `analyze_objects` | `b307d2a8` | `call_77f64b1e89d344dcba59f6cc8527e6b2` | `{"id":null,"name":null,"object_ids":["3121a461-47e7-4ed4-a1d1-a1bf3e9d6a64","d065a261-09bc-451f-b1b1-b64756581b41","81862067-73f6-4858-8492-4a766510a2a9","276f49d2-8bad-4bfd-b302-faeca64d7a81","272aa631-6442-4b3e-b4d6-3c97cf587abe","27413700-7d4c-4ced-b313-21970be166e3","ab0b3823-3e0c-47f4-9392-7b531f608959","a56eda45-91d3-42ae-bd6d-f9c31cc0f74b","6d6065f5-dd24-4d5a-acaf-f12d05acb3ad","81ab5989-73d9-4db9-a7fa-102ec16b795e"],"selected":false}` |
| `begin_undo_group` | `b307d2a8` | `call_84120cf4853a46f9ad4a0169591bb0b2` | `{"idle_timeout_seconds":120,"name":"OD27_Luna_Editing"}` |
| `boolean_difference` | `b307d2a8` | `call_0319d5f725474850a7c6db4ed7cfec52` | `{"base_id":"3121a461-47e7-4ed4-a1d1-a1bf3e9d6a64","delete_sources":false,"dry_run":false,"name":"OD27_Difference","subtract_ids":["d065a261-09bc-451f-b1b1-b64756581b41"]}` |
| `boolean_intersection` | `b307d2a8` | `call_50119893bb17460daf5cfb3f05709bc3` | `{"delete_sources":false,"dry_run":false,"name":"OD27_Intersection","object_ids":["3121a461-47e7-4ed4-a1d1-a1bf3e9d6a64","d065a261-09bc-451f-b1b1-b64756581b41"]}` |
| `boolean_union` | `b307d2a8` | `call_fccb7ee4aa2449a2be0bf256e42c64ba` | `{"delete_sources":false,"dry_run":false,"name":"OD27_Union","object_ids":["3121a461-47e7-4ed4-a1d1-a1bf3e9d6a64","d065a261-09bc-451f-b1b1-b64756581b41"]}` |
| `capture_viewport` | `b307d2a8` | `call_0003836a8cfa465e8941555c1c333ab1` | `{"camera_location":null,"camera_target":null,"display_mode":null,"format":"png","frame_bbox":null,"frame_object_ids":["3121a461-47e7-4ed4-a1d1-a1bf3e9d6a64"],"height":600,"lens_length":null,"show_axes":true,"show_cplane_axes":false,"show_grid":true,"viewport":"Perspective","width":800,"zoom_to_fit":false}` |
| `create_layer` | `b307d2a8` | `call_ee103de3417b4970b5b1d41bf2ccc801` | `{"color":[128,128,128],"name":"OD27_Luna_Remove","parent":"默认值"}` |
| `create_object` | `b307d2a8` | `call_48445c9c5952463283df9d5a3983991e` | `{"name":"OD27_BoxA","params":{"height":30,"length":20,"width":10},"type":"BOX"}` |
| `create_objects` | `b307d2a8` | `call_2df0e9bf3f9a4422a4fa36df3a7cdf7e` | `{"objects":[{"name":"OD27_Luna_Point","params":{"x":25,"y":8,"z":0},"type":"POINT"},{"name":"OD27_Luna_Point","params":{"x":32,"y":8,"z":0},"type":"POINT"}]}` |
| `create_planar_region` | `b307d2a8` | `call_1e94e22d9d4648cfadf4c0c0ae9b49c9` | `{"inner_curve_ids":["bd538a33-76fd-4885-8910-5cca91e753b3"],"name":"OD27_Region","outer_curve_id":"fefd361d-0586-4ab6-a395-b7a21a0d518e"}` |
| `delete_layer` | `b307d2a8` | `call_0b66c14cf1b04092be2a84af3dd9f59b` | `{"guid":"c5f02397-90ac-4ecb-a0a5-de603700dd48","name":""}` |
| `delete_object` | `b307d2a8` | `call_cd95c5b62dc04b69aba2079c2b66e9ed` | `{"all":false,"id":"20afbddd-60e6-41d3-9d51-a5159b298127","name":""}` |
| `describe_capabilities` | `b307d2a8` | `call_90f7e01b7f234b6db29e841b748fc761` | `{}` |
| `end_undo_group` | `b307d2a8` | `call_4872f312842a49ab9386ef88176f08d0` | `{"force":false}` |
| `execute_rhinocommon_csharp_code` | `4fb197e9` | `call_46aa96c06bca493cbb89a1c32bea3a63` | `{"code":"output.AppendLine(\"OD27_LUNA_CS_42\");"}` |
| `execute_rhinoscript_python_code` | `6c591409` | `call_2e8ea0eefac1412e8362cff25757f4d1` | `{"code":"import rhinoscriptsyntax as rs; print(rs.AddPoint((8, 9, 10)))"}` |
| `extrude_curve` | `b307d2a8` | `call_22cc3ef558fb462a9e508956f981e662` | `{"cap":true,"curve_id":"fefd361d-0586-4ab6-a395-b7a21a0d518e","direction":[0,0,6],"name":"OD27_Extrusion"}` |
| `get_commands` | `b307d2a8` | `call_48ad4c19aff040eeac0388adc07c3531` | `{"filter":"","loaded_only":true}` |
| `get_context` | `b307d2a8` | `call_7a09aba9b616478ba82aadb00f1cffe6` | `{}` |
| `get_document_summary` | `b307d2a8` | `call_d34a755e9ed84b92bb046dfc464a95b3` | `{}` |
| `get_modeling_guidance` | `b307d2a8` | `call_e897dcc6add2462191f5657cc2359112` | `{"topic":"overview"}` |
| `get_module_functions` | `b307d2a8` | `call_be023e6719404ab491bad5119e9991fb` | `{"module_name":"geometry"}` |
| `get_object_attributes` | `b307d2a8` | `call_a322cc267e6947538d1194b91faf1aed` | `{"id":"a7790615-243b-4e0c-9ec2-e02728dc31b6","name":null}` |
| `get_object_info` | `b307d2a8` | `call_61723d29f3a241fb953d9c97b17ba14b` | `{"id":"a7790615-243b-4e0c-9ec2-e02728dc31b6","name":""}` |
| `get_objects` | `b307d2a8` | `call_1969b100ae314975931105c10acbcb7c` | `{"include_geometry":false,"limit":50,"offset":0}` |
| `get_or_set_current_layer` | `b307d2a8` | `call_f625d694926449b4bbb5b720ccd56b2c` | `{"guid":"93fa3039-39c8-4ef4-b41d-2e46dda13c3a","name":""}` |
| `get_rhinoscript_docs` | `b307d2a8` | `call_31429f01406e43988f27ca3561e3edbb` | `{"include_examples":true,"max_functions":5,"topic":"AddPoint"}` |
| `get_selected_objects_info` | `b307d2a8` | `call_4f10315dbfdd44c8a584bea8acdf564d` | `{"include_attributes":true}` |
| `gh_add_component` | `98fc69af` | `call_47b28c6f7f1b43bb850836e43720504c` | `{"component_guid":null,"component_name":"Panel","content":null,"decimals":null,"max":null,"min":null,"nickname":"od27_panel","position":[620,180],"text":null,"value":null}` |
| `gh_batch_get_component_type_info` | `98fc69af` | `call_de376a2a61fa46baa8543d3cf29a8690` | `{"components":[{"name":"Number Slider"},{"name":"Addition"},{"name":"Panel"}]}` |
| `gh_batch_search_components` | `98fc69af` | `call_b847b9cfef3940339ea42e6c24005944` | `{"max_matches":4,"queries":["Number Slider","Addition","Panel"]}` |
| `gh_build_graph` | `98fc69af` | `call_eddc4ca2253b4813b60c44ad2b068f4a` | `{"components":[{"alias":"a","component_name":"Number Slider","decimals":2,"position":[180,140],"value":0.3},{"alias":"b","component_name":"Number Slider","decimals":2,"position":[180,235],"value":0.4},{"alias":"add","component_name":"Addition","position":[390,140]}],"connections":[{"source":"a","target":"add","target_input_index":0},{"source":"b","target":"add","target_input_index":1}],"graph_id":"od27_qa_addition","recompute":true}` |
| `gh_capture_preview` | `98fc69af` | `call_8bc8c9f7f86a4af485371f2c442d3e01` | `{"graph_id":"od27_qa_preview","height":600,"include_hidden":false,"open_canvas":true,"padding_factor":1.15,"recompute":true,"show_axes":true,"show_cplane_axes":false,"show_grid":true,"targets":null,"viewport":"perspective","width":800}` |
| `gh_clear_canvas` | `98fc69af` | `call_03c570d63ff74d63bc5c2ed6fd17a891` | `{"include_groups":true,"recompute":false}` |
| `gh_clear_graph` | `98fc69af` | `call_c062fa2eb2b44990a62b54bc538b76dd` | `{"graph_id":"od27_qa_preview","include_groups":true,"recompute":false}` |
| `gh_connect_components` | `98fc69af` | `call_0030b25d1e9f47af9f03fb15732e4982` | `{"source_instance_id":"f4ef3266-7bcf-44a9-93bb-ed93a987c45b","source_nickname":null,"source_output_index":0,"source_output_name":null,"target_input_index":0,"target_input_name":null,"target_instance_id":"3020d06b-f96a-4f64-aa59-44347df0d007","target_nickname":null}` |
| `gh_create_document` | `98fc69af` | `call_67f14ca2f5b942c9abbb6bc6d43c6305` | `{"make_active":true,"new_if_missing":true,"open_canvas":true}` |
| `gh_delete_component` | `98fc69af` | `call_bbf4afad28f9462f86834ab356929db0` | `{"instance_id":"3020d06b-f96a-4f64-aa59-44347df0d007","nickname":null}` |
| `gh_disconnect_components` | `98fc69af` | `call_203e925fde694672bca6ed38fdfa5c6c` | `{"disconnect_all":false,"source_instance_id":"f4ef3266-7bcf-44a9-93bb-ed93a987c45b","source_nickname":null,"source_output_index":0,"source_output_name":null,"target_input_index":0,"target_input_name":null,"target_instance_id":"3020d06b-f96a-4f64-aa59-44347df0d007","target_nickname":null}` |
| `gh_expire_solution` | `98fc69af` | `call_6ea7b132bd254a07babacc82bb96a978` | `{"component_ids":null,"expire_downstream":true,"instance_id":"f4ef3266-7bcf-44a9-93bb-ed93a987c45b","nickname":null,"recompute":false}` |
| `gh_get_available_components` | `98fc69af` | `call_1fac000ccc00462195d484f36f37b016` | `{"category":"Maths","include_description":false,"limit":8}` |
| `gh_get_canvas_state` | `98fc69af` | `call_897fb0db9fd346d6a5c9618913fefbf2` | `{"include_connections":true,"include_values":true,"max_items":20}` |
| `gh_get_component_info` | `98fc69af` | `call_a3240581f9b5464993fa889a6057cbb6` | `{"instance_id":"f4ef3266-7bcf-44a9-93bb-ed93a987c45b","nickname":null}` |
| `gh_get_component_type_info` | `98fc69af` | `call_c801e86a5768482bae025d4d29b87c49` | `{"guid":null,"name":"Addition"}` |
| `gh_get_document_info` | `98fc69af` | `call_be4f2bb48a2e452d9b6386670ba6ccd3` | `{}` |
| `gh_get_graph` | `98fc69af` | `call_78633beaba3247b6a8f01aa379555a0e` | `{"graph_id":"od27_qa_addition","include_values":true,"max_items":20}` |
| `gh_get_parameter_value` | `98fc69af` | `call_ce6bb641c4d24d439f30a973d6c66783` | `{"instance_id":"f4ef3266-7bcf-44a9-93bb-ed93a987c45b","max_items":100,"nickname":null,"output_index":0,"output_name":null}` |
| `gh_layout_components` | `98fc69af` | `call_54139b49bc3c4b5ca3276da0554ec68a` | `{"component_ids":["55c58a35-7138-455b-8abf-7be2d6ac11cc","b9c12915-ef40-4b25-aa1d-3b8c6f5ff2ed","f4ef3266-7bcf-44a9-93bb-ed93a987c45b"],"include_groups":false,"recompute":false,"start_position":[180,140],"x_spacing":200,"y_spacing":95}` |
| `gh_list_component_categories` | `98fc69af` | `call_1dade6b62220425e852cef3255282ec7` | `{}` |
| `gh_list_components` | `98fc69af` | `call_6f97a871d3ea4474a9c2cd21463f04cf` | `{"category":null,"limit":100,"name":null}` |
| `gh_mutate_graph` | `98fc69af` | `call_2393e77576c64f0496a20ad5162843cc` | `{"graph_id":"od27_qa_preview","open_canvas":true,"operations":[{"alias":"od27_circle","component_name":"Circle","op":"create","position":[650,370]},{"op":"recompute"}],"recompute":true,"rollback_on_error":true}` |
| `gh_run_solution` | `98fc69af` | `call_fb2ec638443f4ec0a94a9d45e556d3ce` | `{"expire_all":false}` |
| `gh_search_components` | `98fc69af` | `call_b9090883e58b436a8734f892f7afcdc7` | `{"category":null,"limit":4,"query":"Addition"}` |
| `gh_set_parameter_value` | `98fc69af` | `call_32e525f3eb334578b534d0a6b5ab0045` | `{"input_index":0,"input_name":null,"instance_id":"55c58a35-7138-455b-8abf-7be2d6ac11cc","nickname":null,"value":0.5}` |
| `gh_update_component` | `98fc69af` | `call_da0e561396324be38a10b2339e087323` | `{"enabled":null,"instance_id":"3020d06b-f96a-4f64-aa59-44347df0d007","new_nickname":"od27_panel_edited","nickname":null,"position":null,"preview":null}` |
| `intersect_curves` | `b307d2a8` | `call_0a7280edd9b0472da84b640212915a06` | `{"curve_id_a":"1bbb8b22-e307-4eb0-a39e-83ff82b289b6","curve_id_b":"65e7d54f-4423-4fd7-88c9-c652824c7287","name":"OD27_CurveIntersection","tolerance":null}` |
| `list_rhinoscript_modules` | `b307d2a8` | `call_a3e50919dff54c34b46973170b71ec2e` | `{}` |
| `loft` | `b307d2a8` | `call_bb29b1022f4043d581da855eb66922ff` | `{"closed":false,"curve_ids":["fefd361d-0586-4ab6-a395-b7a21a0d518e","3af60fff-36b6-4830-b051-369a88ae0dd5"],"loft_type":0,"name":"OD27_Loft"}` |
| `measure_objects` | `b307d2a8` | `call_ce9a4b98e6a8468694e61cb6534b1615` | `{"object_ids":["3121a461-47e7-4ed4-a1d1-a1bf3e9d6a64","d065a261-09bc-451f-b1b1-b64756581b41"]}` |
| `modify_object` | `b307d2a8` | `call_f43185e389e9454f97fd2ff624d20241` | `{"id":"3da81759-127f-48cd-9499-c79603a02d69","name":null,"new_color":null,"new_name":null,"rotation":null,"scale":null,"translation":[0,5,0],"visible":null}` |
| `modify_objects` | `b307d2a8` | `call_ce6a79bfd2b94950872ac95f80f2eeba` | `{"objects":[{"id":"3da81759-127f-48cd-9499-c79603a02d69","translation":[0,0,2]},{"id":"20afbddd-60e6-41d3-9d51-a5159b298127","translation":[0,0,2]}]}` |
| `offset_curve` | `b307d2a8` | `call_67507c1064cf467d9bf609962a35f9f0` | `{"corner_style":1,"curve_id":"fefd361d-0586-4ab6-a395-b7a21a0d518e","distance":2,"name":"OD27_Offset","plane":[0,0,1]}` |
| `pipe` | `b307d2a8` | `call_7f221f32fc0a424b8c2dfe2bbeece9ca` | `{"cap":true,"curve_id":"65e7d54f-4423-4fd7-88c9-c652824c7287","fit_rail":false,"name":"OD27_Pipe","radius":1}` |
| `project_curve` | `b307d2a8` | `call_6570838a4d7949229d0e88b9d295fe9a` | `{"curve_id":"b1199d13-41a6-447c-9c9e-03ed87b2633b","direction":[0,0,-1],"name":"OD27_Projected","target_ids":["3121a461-47e7-4ed4-a1d1-a1bf3e9d6a64"]}` |
| `redo` | `b307d2a8` | `call_dcaccaa0d5904855b0e9ce6a8d57f482` | `{"steps":1}` |
| `run_command` | `98fc69af` | `call_47a0326b4d214eba9c8ba03a91c76cc0` | `{"command":"_SelAll","echo":true}` |
| `search_rhinoscript_functions` | `b307d2a8` | `call_6716b61572834bf7a96188cfd6fb5cad` | `{"limit":10,"query":"AddPoint"}` |
| `section_profile` | `b307d2a8` | `call_031764e3c0c84cc2a8b595747fa7ffa5` | `{"id":"3121a461-47e7-4ed4-a1d1-a1bf3e9d6a64","plane":{"axis":"Z","value":0}}` |
| `select_objects` | `b307d2a8` | `call_c8662a2982e644349ddd8aa9f7a361fa` | `{"filters":{"ids":["a7790615-243b-4e0c-9ec2-e02728dc31b6"]},"filters_type":"and"}` |
| `set_camera` | `b307d2a8` | `call_e3a82c89fc4042b09587973fd7aea550` | `{"lens_length":50,"location":[140,-100,60],"projection":"perspective","target":[40,0,5],"up":null,"viewport":"Perspective"}` |
| `split_curve` | `b307d2a8` | `call_ff72efb9e60d448d873d85322bb7f408` | `{"curve_id":"1bbb8b22-e307-4eb0-a39e-83ff82b289b6","delete_source":false,"name":"OD27_Split","parameters":null,"point_ids":["856f6ceb-eac0-4834-a2de-723c4230ac4c"]}` |
| `sweep1` | `b307d2a8` | `call_8c85d271293848c4a6035568d70d2e00` | `{"cap_planar_ends":true,"closed":false,"name":"OD27_Sweep","profile_ids":["709045f2-f771-44c8-9820-1c5ae19a86a3"],"rail_id":"dab5a000-e8f8-4104-9ae9-23a6c7e60805"}` |
| `undo` | `b307d2a8` | `call_6a0be41bdd5d44c9acc88c987a9160ad` | `{"steps":1}` |
| `update_object_attributes` | `b307d2a8` | `call_883d79cef946403a8766c327ccf1f80f` | `{"id":"3da81759-127f-48cd-9499-c79603a02d69","user_strings":{"qa":"OD27_Luna"}}` |
| `zoom_to` | `b307d2a8` | `call_864463392e6c480b89ed6972b2b34fdd` | `{"layer":null,"object_ids":["3121a461-47e7-4ed4-a1d1-a1bf3e9d6a64"],"target":"object_ids","viewport":"Perspective"}` |

### 0.1.28 Stable 的逐项工具成功回执

通过真实市场从 0.1.21 更新后，Windows Tauri 使用 GPT-6 Luna 走正常聊天和工具审批流程。签名目录 75 项均有成功回执。五个父会话为 A `8e59a052-4d81-4ccb-808f-ff42af8c007f`、B `d9b836f8-b70d-4cef-8cf7-1f098cbff972`、C `dfdbf3c1-d47e-4be3-8159-3aa8c4d4a96a`、D `2f6a10f9-a54f-4ee8-8c12-508d1ea7f006`、E `cab18b5b-26cf-4d4c-bdb8-ad5ceca0f424`。A、B 使用端口 1999，C 使用端口 2000，D、E 分别使用端口 2007、2008，均为独立验收文档。A 在删除对象后读取同一 ID 得到工具级错误，重做相关变更后读回成功。该反例单独保留（`call_3ac8a499094f4363a3f2c255b0a92fda`）。

`agent-desktop` 独立观察到 Rhino 几何、分属两个父层的同名子层、Python 创建的点，以及 Grasshopper 画布上的两个滑块、Addition 和 Circle。端口 1999 的 RhinoCommon 独立测量得到两个源盒各 6000 mm³，交集、并集和差集分别为 4200、7800 和 1800 mm³。环形面为一面两环，面积约 47.1239 mm²，封口拉伸和封口扫掠体积分别约 301.5929 和 150.7964 mm³。Loft 几何有效。

正式版 Grasshopper 用输入 0.3 和 0.4 得到 0.7。把首个输入改成 0.5 后读回 0.9。清理测试画布后读回零组件。同一 OpenDesign 中，Rhino 与 Grasshopper 的并行主会话分别绑定到 1999 和 2000。独立 Windows 截图核对了 Rhino 场景、`_SelAll` 选中结果、Python 点和 Grasshopper 图。

正式版「原生命令」页选择端口 2002 的实例后，`mcpversion` 返回 `RhinoMCPPlugin version 0.1.28.0`，启用 Grasshopper 的 `mcptest` 为 67 通过、0 失败。`mcpstop` 停止 2002，1999 和 2000 保持监听。随后 `mcpstart` 指定 2002，Windows 核对同一 Rhino 进程重新监听。正式版在独立端口 2009 运行 `tests/live/test_upstream_evaluators.py`，通过箱体、棱柱和通孔三组夹具的 26 个正反例判定。

在正式安装中从 `/` 运行场景速览，只调用一次 `get_context`（`call_298f5fed3cc04d68b524ea0244a25dfc`），回答六行。视口快照只调用一次 `capture_viewport`（`call_154afa4e57ff4f83a1b2e4793ea6c265`），回执包含 Shaded 图片及元数据。建模指南读到第 3 版 overview（`call_5990e1812ffc4449bce74ac5bbb27659`）。`rhino-inspector` 读取实际场景（`call_d39a9df14d5e4fb98a2fc782787c5a2f`），`grasshopper-builder` 读取定义（`call_1e8b19df9c5248bda6421dcb6a421266`）。共有三个随包角色通过实际 `@` 菜单启动。

`rhino-modeler` 的 `create_object` 在正常审批后创建了 `OD28_MODELER_FINAL_POINT`（`call_d2a30a41785645ac80c377ad60ec3cc8`）。RhinoCommon 独立确认同名对象只有一个，ID 与回执相等，坐标为 `(2,4,6)`。此任务随后被父 Agent 取消，确认的创建结果仍留在测试模型。父会话尝试执行同一写入时，验收拒绝了这张单独的审批卡。

内置知识库研究员的首轮查询命中另一个验收数据目录索引中的文件，读不到该目录中的原文。通过正式版验收实例的文件选择器导入 `QA-Rhino-Stable-knowledge-source.html`，索引两段后重新验证。主会话 `5b8ee686` 调用 `wait_async_task`（`call_3c9d677c865c42d2834c0315e070ff71`），引用指定文件「Rhino QA 材料记录」的原文及测试用途，正确返回 2.75 mm。

Agent Server 首次重启恢复了原任务和审批，批准后 `create_layer` 在派发前返回 `toolBindingUnavailable`（`call_194a1715a5d946ac816ef38242150d9e`）。原因是审批状态保存在 LangGraph，原进程内已准备的工具绑定随进程退出而丢失。修复后，根据同一子线程检查点重新验证调用参数、签名工具身份和配置修订。再次重启时，`grasshopper-builder` 原任务 `6a6fc025` 保持暂停。点击「继续会话」回到原审批，点击「允许一次」后从原子线程派发原调用 `call_50ab268e6ee34a91bd9d34e9be398085`，成功建立图。随后读回 Addition 的 0.7（`call_2a648fd22fb04dfb8dfbf5d606fdc453`）。子线程标记完成，Agent 模型为 `openai:gpt-6-luna`。独立原生截图确认两个滑块和两条连线。

| 序号 | 工具 | 会话 | 调用 ID | 实际输入 |
| --- | --- | --- | --- | --- |
| 1 | `analyze_objects` | B | `call_cadc845f4a88464b8c704c8376811d70` | `{"id":null,"name":null,"object_ids":["3260aa9f-5da9-43e2-afc5-4605a1c37977","a5ece069-5dd7-4d19-a020-d6ba3a6a6556","3909fcf6-5437-4391-b169-22cf7139d761","657ace0d-ec8c-4678-99b4-49d0fbf18ff1","85059a42-fd8e-4ce8-8b50-3d96ab4bfda9","f5ae60d2-c031-43ad-9f49-0680ef6d4a16","d6601cf3-e9d8-44e1-a5a3-3e26f3761878","d2767724-c0ef-4f8b-b964-f8e8802c9272"],"selected":false}` |
| 2 | `begin_undo_group` | A | `call_2ab1e5a74c534ecaa3ad7de205561074` | `{"idle_timeout_seconds":120,"name":"OD27_Luna_Editing"}` |
| 3 | `boolean_difference` | B | `call_22b0deaa3bd645578a0419430c910a4c` | `{"base_id":"bf3fbc65-03db-487d-b4b8-8db4f203e7c3","delete_sources":false,"dry_run":false,"name":"OD27_Difference","subtract_ids":["b18d6baf-e5a7-44ec-9e8e-70f0ca0a64f3"]}` |
| 4 | `boolean_intersection` | B | `call_5bcf37412493405493c851050cd72153` | `{"delete_sources":false,"dry_run":false,"name":"OD27_Intersection","object_ids":["bf3fbc65-03db-487d-b4b8-8db4f203e7c3","b18d6baf-e5a7-44ec-9e8e-70f0ca0a64f3"]}` |
| 5 | `boolean_union` | B | `call_301fa391af8b47efa12d781e4488bb97` | `{"delete_sources":false,"dry_run":false,"name":"OD27_Union","object_ids":["bf3fbc65-03db-487d-b4b8-8db4f203e7c3","b18d6baf-e5a7-44ec-9e8e-70f0ca0a64f3"]}` |
| 6 | `capture_viewport` | B | `call_df078263d57d44838cb8bdfe34972d1a` | `{"camera_location":null,"camera_target":null,"display_mode":null,"format":"png","frame_bbox":null,"frame_object_ids":["bf3fbc65-03db-487d-b4b8-8db4f203e7c3"],"height":600,"lens_length":null,"show_axes":true,"show_cplane_axes":false,"show_grid":true,"viewport":"Perspective","width":800,"zoom_to_fit":false}` |
| 7 | `create_layer` | B | `call_b092104c9f8a4c5eb11d22f30ca88654` | `{"color":[255,255,255],"name":"OD27_Luna_L","parent":"默认值"}` |
| 8 | `create_object` | B | `call_11184139c9044e6caa64f5536c6fd5d7` | `{"name":"OD27_BoxA","params":{"height":30,"length":20,"width":10},"type":"BOX"}` |
| 9 | `create_objects` | A | `call_cab2ff78f86447438d59355c4b5348e6` | `{"objects":[{"name":"OD27_Luna_Point","params":{"x":25,"y":8,"z":0},"type":"POINT"},{"name":"OD27_Luna_Point","params":{"x":32,"y":8,"z":0},"type":"POINT"}]}` |
| 10 | `create_planar_region` | B | `call_467b1e56a296402eb686015cfe1c56f6` | `{"inner_curve_ids":["2a08f7c0-9739-4d0f-ad1a-ada745503010"],"name":"OD27_Region","outer_curve_id":"4ab1996c-18f1-49c2-aa2f-fa8b015daf13"}` |
| 11 | `delete_layer` | B | `call_c8be95427618456db0ec41e67402ae5e` | `{"guid":"ae5f8cc8-17ac-492c-904f-3aab96881793","name":""}` |
| 12 | `delete_object` | A | `call_b8efa89e86e949b8a36e6e977fca84eb` | `{"all":false,"id":"e22a7fbf-af39-4ee7-a58b-b6d3b55e726a","name":""}` |
| 13 | `describe_capabilities` | B | `call_3de23d86bb524c70be06cb726332cc9a` | `{}` |
| 14 | `end_undo_group` | A | `call_0341f71f94304736aa227d96dbc27bae` | `{"force":false}` |
| 15 | `execute_rhinocommon_csharp_code` | E | `call_c6e3b66fc23a4acaab221a1c9f396180` | `{"code":"output.AppendLine(\"OD28_STABLE_CS_42\");"}` |
| 16 | `execute_rhinoscript_python_code` | D | `call_5aec0e5e64fa40afad3014d08a9c780a` | `{"code":"import rhinoscriptsyntax as rs; print(rs.AddPoint((8, 9, 10)))"}` |
| 17 | `extrude_curve` | B | `call_c71d3d1c53944e6093914d6e2f732a6b` | `{"cap":true,"curve_id":"4ab1996c-18f1-49c2-aa2f-fa8b015daf13","direction":[0,0,6],"name":"OD27_Extrusion"}` |
| 18 | `get_commands` | A | `call_ac97753e4c234f2f8dd8d51ee2a422b8` | `{"filter":"","loaded_only":true}` |
| 19 | `get_context` | A | `call_ac542dbe1a474b6d9d66951fe36413f6` | `{}` |
| 20 | `get_document_summary` | B | `call_f6ba66a315324a31b70c0be1628eb4d7` | `{}` |
| 21 | `get_modeling_guidance` | A | `call_d87e8b3eec594d01a8e63be0ca3c54bc` | `{"topic":"overview"}` |
| 22 | `get_module_functions` | A | `call_fce322b4bcc34ea8a8d63c8e784556f4` | `{"module_name":"geometry"}` |
| 23 | `get_object_attributes` | A | `call_0cf97a78392d49258caf354c6b294a8c` | `{"id":"6b68739c-b1a0-4ca3-8531-2d083678759f","name":null}` |
| 24 | `get_object_info` | A | `call_d707e84e249f435fbc2c4ec59ee5374d` | `{"id":"6b68739c-b1a0-4ca3-8531-2d083678759f","name":""}` |
| 25 | `get_objects` | A | `call_c030537a47a449e1a111d6c34d3a0090` | `{"include_geometry":false,"limit":50,"offset":0}` |
| 26 | `get_or_set_current_layer` | B | `call_f9109b7acfb24f9f90f290007216284f` | `{"guid":"d341ef11-a3bb-4d6c-af97-39d993d01a74","name":""}` |
| 27 | `get_rhinoscript_docs` | A | `call_4b06a72e1e514eeeb9eeb41a967a0636` | `{"include_examples":true,"max_functions":5,"topic":"AddPoint"}` |
| 28 | `get_selected_objects_info` | A | `call_c0a07f52bdd6492780964d1c6e13f4e6` | `{"include_attributes":true}` |
| 29 | `gh_add_component` | C | `call_a50957ff6ad64e658ffb5b84db5d9a4a` | `{"component_guid":null,"component_name":"Panel","content":null,"decimals":null,"max":null,"min":null,"nickname":"od27_panel","position":[620,180],"text":null,"value":null}` |
| 30 | `gh_batch_get_component_type_info` | C | `call_7485f32ab57944d0b5e2819a8914e482` | `{"components":[{"name":"Number Slider"},{"name":"Addition"},{"name":"Panel"}]}` |
| 31 | `gh_batch_search_components` | C | `call_eba29a7e88db490f94d2bc0359754dff` | `{"max_matches":4,"queries":["Number Slider","Addition","Panel"]}` |
| 32 | `gh_build_graph` | C | `call_acbbf52996394c79b1e1f82797d4e5cf` | `{"components":[{"alias":"a","component_name":"Number Slider","decimals":2,"position":[180,140],"value":0.3},{"alias":"b","component_name":"Number Slider","decimals":2,"position":[180,235],"value":0.4},{"alias":"add","component_name":"Addition","position":[390,140]}],"connections":[{"source":"a","target":"add","target_input_index":0},{"source":"b","target":"add","target_input_index":1}],"graph_id":"od27_qa_addition","recompute":true}` |
| 33 | `gh_capture_preview` | C | `call_64f208817b9641fdb29a025b1c6918c1` | `{"graph_id":"od27_qa_preview","height":600,"include_hidden":false,"open_canvas":true,"padding_factor":1.15,"recompute":true,"show_axes":true,"show_cplane_axes":false,"show_grid":true,"targets":null,"viewport":"perspective","width":800}` |
| 34 | `gh_clear_canvas` | C | `call_c4daa2337dd6461bb2e2c40e986c59c0` | `{"include_groups":true,"recompute":false}` |
| 35 | `gh_clear_graph` | C | `call_d70fce1dca2041d78373055f6d1b736a` | `{"graph_id":"od27_qa_preview","include_groups":true,"recompute":false}` |
| 36 | `gh_connect_components` | C | `call_438989d3a9604262a168e0f800c4ae00` | `{"source_instance_id":"80e55b57-e99c-431d-88ce-62e22d4a485c","source_nickname":null,"source_output_index":0,"source_output_name":null,"target_input_index":0,"target_input_name":null,"target_instance_id":"fd1dccf8-7a5f-4311-94aa-17e2c8f1bc11","target_nickname":null}` |
| 37 | `gh_create_document` | C | `call_e80e83e3a2764eef834bb7cab72e6cee` | `{"make_active":true,"new_if_missing":true,"open_canvas":true}` |
| 38 | `gh_delete_component` | C | `call_ba6ce39436b241c6b653159c87a204d5` | `{"instance_id":"fd1dccf8-7a5f-4311-94aa-17e2c8f1bc11","nickname":null}` |
| 39 | `gh_disconnect_components` | C | `call_58691e5fc5374ff3a2b9760a2df54d19` | `{"disconnect_all":false,"source_instance_id":"80e55b57-e99c-431d-88ce-62e22d4a485c","source_nickname":null,"source_output_index":0,"source_output_name":null,"target_input_index":0,"target_input_name":null,"target_instance_id":"fd1dccf8-7a5f-4311-94aa-17e2c8f1bc11","target_nickname":null}` |
| 40 | `gh_expire_solution` | C | `call_0079cb2709714a9285d92371d21e1ebf` | `{"component_ids":null,"expire_downstream":true,"instance_id":"80e55b57-e99c-431d-88ce-62e22d4a485c","nickname":null,"recompute":false}` |
| 41 | `gh_get_available_components` | C | `call_b65d4f8de6214b9a9961a00a16040017` | `{"category":"Maths","include_description":false,"limit":8}` |
| 42 | `gh_get_canvas_state` | C | `call_70fa1edd340d44eb9ba2e876e32233c3` | `{"include_connections":true,"include_values":true,"max_items":20}` |
| 43 | `gh_get_component_info` | C | `call_585d65826dab4267969ea66005ecdaea` | `{"instance_id":"80e55b57-e99c-431d-88ce-62e22d4a485c","nickname":null}` |
| 44 | `gh_get_component_type_info` | C | `call_eb605cda5d7e4960a3a0288a420a03f6` | `{"guid":null,"name":"Addition"}` |
| 45 | `gh_get_document_info` | C | `call_78d0c427be644ac6895481940b503913` | `{}` |
| 46 | `gh_get_graph` | C | `call_0ee0adbf5d2149b19e6f541bdf7c667b` | `{"graph_id":"od27_qa_addition","include_values":true,"max_items":20}` |
| 47 | `gh_get_parameter_value` | C | `call_373fab0df57640cca098beed37789739` | `{"instance_id":"80e55b57-e99c-431d-88ce-62e22d4a485c","max_items":100,"nickname":null,"output_index":0,"output_name":null}` |
| 48 | `gh_layout_components` | C | `call_611203126c4041e6b0961626aaffb80a` | `{"component_ids":["aee3b505-b2dc-4bbf-a617-8c0e53e8864f","6d4cd1a7-4767-4442-8a35-65b5d13400e8","80e55b57-e99c-431d-88ce-62e22d4a485c"],"include_groups":false,"recompute":false,"start_position":[180,140],"x_spacing":200,"y_spacing":95}` |
| 49 | `gh_list_component_categories` | C | `call_f49e72bebeef4d4a915b9c71701c2132` | `{}` |
| 50 | `gh_list_components` | C | `call_3e0837bfbfe948e1b3b27bef86dbbef6` | `{"category":null,"limit":100,"name":null}` |
| 51 | `gh_mutate_graph` | C | `call_a9596fc7537749b19922aa8ad92a57e9` | `{"graph_id":"od27_qa_preview","open_canvas":true,"operations":[{"alias":"od27_circle","component_name":"Circle","op":"create","position":[650,370]}],"recompute":true,"rollback_on_error":true}` |
| 52 | `gh_run_solution` | C | `call_0c07893d36034d0da4410b0fe42110f6` | `{"expire_all":false}` |
| 53 | `gh_search_components` | C | `call_2eb1dd222fba4e798827121c7dcb0606` | `{"category":null,"limit":4,"query":"Addition"}` |
| 54 | `gh_set_parameter_value` | C | `call_21e80ef188d24171885dfd8e6fed3e3c` | `{"input_index":0,"input_name":null,"instance_id":"aee3b505-b2dc-4bbf-a617-8c0e53e8864f","nickname":null,"value":0.5}` |
| 55 | `gh_update_component` | C | `call_e0fb092256f84b2a8152197800e4e38a` | `{"enabled":null,"instance_id":"fd1dccf8-7a5f-4311-94aa-17e2c8f1bc11","new_nickname":"od27_panel_edited","nickname":null,"position":null,"preview":null}` |
| 56 | `intersect_curves` | B | `call_f4d1a59ec02649ff8bd296cca826375f` | `{"curve_id_a":"a1be1ffb-b4d8-4b35-afae-e1b70654eb2f","curve_id_b":"994f8af1-453f-4674-b9af-962dbba6502e","name":"OD27_CurveIntersection","tolerance":null}` |
| 57 | `list_rhinoscript_modules` | A | `call_be1b0e0046014cb188f1e5ba2963f0b0` | `{}` |
| 58 | `loft` | B | `call_f94ecc82cff14c56a94466375ef22642` | `{"closed":false,"curve_ids":["4ab1996c-18f1-49c2-aa2f-fa8b015daf13","7ece2f63-a850-4e4c-816d-fc1764f0c2d7"],"loft_type":0,"name":"OD27_Loft"}` |
| 59 | `measure_objects` | B | `call_483d837cca1f49f8b826a3e00cf83692` | `{"object_ids":["f5ae60d2-c031-43ad-9f49-0680ef6d4a16","d6601cf3-e9d8-44e1-a5a3-3e26f3761878"]}` |
| 60 | `modify_object` | A | `call_f41de55b72fc499889fe7a2da467628e` | `{"id":"d8ca3aed-98fd-4dc0-995d-e93d8d57755d","name":null,"new_color":null,"new_name":null,"rotation":null,"scale":null,"translation":[0,5,0],"visible":null}` |
| 61 | `modify_objects` | A | `call_74259d0ad8d44d2baaf8f81780152831` | `{"objects":[{"id":"d8ca3aed-98fd-4dc0-995d-e93d8d57755d","translation":[0,0,2]},{"id":"e22a7fbf-af39-4ee7-a58b-b6d3b55e726a","translation":[0,0,2]}]}` |
| 62 | `offset_curve` | B | `call_65c8c239ee9b4a96a96128aa2261eaf3` | `{"corner_style":1,"curve_id":"4ab1996c-18f1-49c2-aa2f-fa8b015daf13","distance":2,"name":"OD27_Offset","plane":[0,0,1]}` |
| 63 | `pipe` | B | `call_cbe6e81c9df84cf5840e0dd8ef2fe9b9` | `{"cap":true,"curve_id":"994f8af1-453f-4674-b9af-962dbba6502e","fit_rail":false,"name":"OD27_Pipe","radius":1}` |
| 64 | `project_curve` | B | `call_6cf52951c3434f3296aa04bb8361df0e` | `{"curve_id":"b02d2569-31dc-4eda-b876-909bdc50bb4e","direction":[0,0,-1],"name":"OD27_Projection","target_ids":["bf3fbc65-03db-487d-b4b8-8db4f203e7c3"]}` |
| 65 | `redo` | A | `call_95c7734321794ad290975849a54313ee` | `{"steps":1}` |
| 66 | `run_command` | C | `call_e559a2dcb5d24b179d508963c1ec11d5` | `{"command":"_SelAll","echo":true}` |
| 67 | `search_rhinoscript_functions` | A | `call_9fd97fac6ae8426ca1a76fcd1d45c3fd` | `{"limit":10,"query":"AddPoint"}` |
| 68 | `section_profile` | B | `call_62e10a506bea412db97935790ec78268` | `{"id":"bf3fbc65-03db-487d-b4b8-8db4f203e7c3","plane":{"axis":"Z","value":0}}` |
| 69 | `select_objects` | A | `call_5be4bca797ed4b41b53d32f11512d1ef` | `{"filters":{"ids":["6b68739c-b1a0-4ca3-8531-2d083678759f"]},"filters_type":"and"}` |
| 70 | `set_camera` | B | `call_69d35942781f4e69889a794c4889b042` | `{"lens_length":50,"location":[140,-100,60],"projection":"perspective","target":[40,0,5],"up":null,"viewport":"Perspective"}` |
| 71 | `split_curve` | B | `call_91a45a08e1594d61a563f17e0b55dc2c` | `{"curve_id":"a1be1ffb-b4d8-4b35-afae-e1b70654eb2f","delete_source":false,"name":"OD27_SplitSegment","parameters":null,"point_ids":["6b68739c-b1a0-4ca3-8531-2d083678759f"]}` |
| 72 | `sweep1` | B | `call_1a8e168d1c2a4397ad26a4b9a937cb17` | `{"cap_planar_ends":true,"closed":false,"name":"OD27_Sweep","profile_ids":["8e675762-e096-447b-a649-7d1e18eeb207"],"rail_id":"500f4131-a72e-4d78-a277-5456f2775684"}` |
| 73 | `undo` | A | `call_e509315c39e54a76a3852f02086f83c4` | `{"steps":1}` |
| 74 | `update_object_attributes` | A | `call_3881361a552f486186d6759b33425892` | `{"id":"d8ca3aed-98fd-4dc0-995d-e93d8d57755d","user_strings":{"qa":"OD27_Luna"}}` |
| 75 | `zoom_to` | B | `call_2afca59013574977957319b98a910237` | `{"layer":null,"object_ids":["bf3fbc65-03db-487d-b4b8-8db4f203e7c3"],"target":"object_ids","viewport":"Perspective"}` |

### 收尾验证

- Agent Server 全量 1270 通过、67 跳过。新增恢复定向组 29 通过，覆盖原调用可恢复、参数变化和偏好修订变化时拒绝重建。Desktop Jest 904 通过。浏览器全量结果仍为 134 通过、8 失败、5 跳过，其中 7 项在实施前基线复现，另一项在当前代码定向连续通过 3 次。
- 插件仓完整 120 项通过。首次裸 Python 执行受本机空 Git 环境变量影响，改用 CI 的独立 fixture Python 并移除该次进程的 `GIT_CONFIG_COUNT` 后全量通过。Connector 464 通过、22 跳过，Native 138 通过。文档结构和 Git 空白检查通过。
- 正式版 Rhino 和 Grasshopper 实机进程、两套测试 OpenDesign 实例已关闭。通过知识库界面删除测试索引和文档，复核专用数据库已清除。28 个本轮临时目录及 0.1.22–0.1.27 本机测试包已移入回收站。正式原生包 0.1.28、既有安装、签名发布历史、早期预览资源和五张正式版原生截图已保留。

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
