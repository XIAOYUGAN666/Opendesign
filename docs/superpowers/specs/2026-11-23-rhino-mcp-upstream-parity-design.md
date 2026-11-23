# OpenDesign Rhino 插件上游功能对齐 Spec

日期为 2026-11-23。交付范围是 Windows 上的 OpenDesign、自家官方插件市场和 Windows 版 Rhino／Grasshopper。以上游源码中的实际工程能力和可观察行为为基准，沿现有 OpenDesign 入口交付。本文是待讨论的设计稿。

## 基准与完成条件

- 上游固定为 jingcheng-chen/rhinomcp `3c192bd8c800360f9fbce70d921d9d94bc7dc77f`。该提交的包声明为 `0.5.2`，Changelog 标为未发布。工程行为以该 Git 源码快照为准。[上游源码][upstream] · [Changelog][changelog]
- 本方对账基准为 OpenDesign `9996586a9c68f1047f845d257e27ed6a5d02af3b` 和 opendesign-plugins `64da002a58f275954de5f775d98bbf71071163f0`。本方 Rhino 开发源声明 `0.1.21`。插件仓库当前签名市场文件的快照序号为 12，Rhino 条目为 `0.1.21`、发行序号 20。本次未用运行中客户端验证该快照。源码、已验证市场推荐版本、本机已安装包和 Rhino 进程实际加载的 Bridge 要分别核对。对比 0.1.20→0.1.21，后者增加包诊断和同步版本标识，工具与 Native handler 未随之改变。[本方包源][ours] · [0.1.21 正式发行][stable] · [当前交付规则](../../architecture/plugin-delivery.md)
- 上游注册 **75 项 MCP 工具、70 项 native command contract、一项固定资源、三项资源模板、两项提示**。本方源已注册同名的 70 项工具和 65 项 native contract，工具名集合差集为下表的五项新增。对齐还要逐项验证 schema、默认值、结果、失败与后条件。以原生 registry、Connector 声明、MCP 实际枚举及实机证据相互对账。[上游工具声明][tools] · [上游 contracts][contracts] · [本方工具注册][registration]
- 交付为 OpenDesign 官方插件市场的最新推荐 Rhino 版本，从旧签名版本经插件页真实更新，在 Rhino／Grasshopper 独立测试文档完成全部工具和工作流验收。功能完成以真实更新、实际调用与独立读回为准。待验证项须列明具体入口、缺失前提和影响，功能未验收时保持未验收状态。

## 用户可用能力逐项覆盖

下表每行列出固定提交中的 MCP 工具。实现时沿用权威 typed source，覆盖表记录差异及验收编号，避免成为第二份 schema。

| 能力 | 上游工具 | 对齐要求和实机后条件 |
| --- | --- | --- |
| 环境与观察 | `describe_capabilities`、`get_commands`、**`get_context`**、`get_document_summary`、`get_objects`、`get_object_info`、`get_selected_objects_info` | 新增有界场景快照，验证单位、绝对／角度容差、当前层、对象类型计数、选中 ID、相机、场景包围盒和打开的 GH 定义数。比对摘要与独立对象表。枚举过滤增加 ID、仅选中、隐藏、锁定四项，隐藏默认不含、锁定默认包含。不存在的枚举图层返回空列表。重名子层按完整路径分列，短名计数汇总。 |
| 视图 | `capture_viewport`、**`set_camera`**、**`zoom_to`** | 支持 PNG/JPEG、显示模式、相机位置和目标、焦距、对象 ID 或包围盒构图。截图返回标准图像加结构化元数据，校验可见／总对象数、投影、姿态、尺寸及场景包围盒。在成功和失败后都核对临时视口恢复。覆盖非法组合及退化包围盒。相机／缩放独立改变视图，缩放覆盖全场景、选中集、对象 ID 和图层，核对视图与 Undo 栈。 |
| 创建和编辑 | `create_object`、`create_objects`、`modify_object`、`modify_objects`、`delete_object`、`select_objects` | 基础图元、曲线和曲面、批量和逐项结果、移动旋转缩放、颜色和命名。重复名称批量生成按输入位置对账。选择保留名称／颜色／自定义属性及 AND/OR，补 ID、图层、类型、隐藏、锁定，核对匹配、选中和未选中数量。全删逐对象记录 Undo、保留 Rhino 拒删的对象并报告跳过数。 |
| 图层与属性 | `create_layer`、`delete_layer`、`get_or_set_current_layer`、`get_object_attributes`、`update_object_attributes` | 验证完整图层路径、当前层、对象颜色来源／材质／用户字符串等现有合同。不存在图层、删除当前层或非空层分别核对失败类别及模型状态。 |
| 曲线、曲面和布尔 | `create_planar_region`、`loft`、`extrude_curve`、`sweep1`、`offset_curve`、`pipe`、`boolean_union`、`boolean_difference`、`boolean_intersection`、`project_curve`、`intersect_curves`、`split_curve` | 真 Rhino 建立标准夹具，覆盖带孔平面域、放样／拉伸／扫掠封口、偏移与管道、三类布尔及 dry-run、源对象保留／删除、曲线交点与分割。以 GUID、有效性、闭合／实体、面积／体积和原对象存续验收。 |
| 分析 | `analyze_objects`、`measure_objects`、`section_profile` | 以已知长度、面积和体积、包围盒、实体与开壳、截面及空交集夹具校验单位、容差和缺失值语义。 |
| 命令和脚本 | `run_command`、`execute_rhinoscript_python_code`、`execute_rhinocommon_csharp_code` | 保留原生命令与两种脚本入口，覆盖参数、返回值、stdout、脚本失败、部分改动、Undo 及连续核验。Python 输出一次。文件、网络与外部进程等效果独立于 Rhino 文档 Undo。高权限入口沿现有权限与审批策略，在隔离测试环境做实际正向验收。 |
| 撤销与恢复 | `undo`、`redo`、**`begin_undo_group`**、**`end_undo_group`** | Rhino 文档、调用方和组的绑定。默认空闲 120 秒、上限 3600 秒、不嵌套。组中拒绝 Undo/Redo，验证一次 Undo 撤回多步并能重做。覆盖干净重连、关闭或切换文档、空闲收尾、意外结束回执、无打开组和经授权强制结束。对照原生 Undo 记录关闭行为，核验多步 Undo/Redo 和组后再次正常开记录。 |
| GH 目录 | `gh_search_components`、`gh_batch_search_components`、`gh_list_component_categories`、`gh_get_available_components`、`gh_get_component_type_info`、`gh_batch_get_component_type_info` | 实际安装组件的搜索、分类、批量查找、端口和参数信息。隐藏／过时标记与现行同名组件优先，包括构图按名称解析。 |
| GH 文档和读图 | `gh_create_document`、`gh_get_document_info`、`gh_get_canvas_state`、`gh_get_graph`、`gh_list_components`、`gh_get_component_info` | 验证空定义、组件／连线、别名、摘要与全图限额，覆盖组件缺失占位符抽象参数类型，读图期间不能卡在模态对话框。 |
| GH 组件与连线 | `gh_add_component`、`gh_layout_components`、`gh_update_component`、`gh_delete_component`、`gh_connect_components`、`gh_disconnect_components` | 读回坐标、参数、布局、端口和 wire 拓扑。验证非法端口、更新及删除失败的状态。 |
| GH 值、求解和预览 | `gh_set_parameter_value`、`gh_get_parameter_value`、`gh_expire_solution`、`gh_run_solution`、`gh_capture_preview` | 滑块、开关、Panel、Value List 与有路径的数据树。求解后读回结果、warning/error 和有效几何。检查预览像素及独立 Rhino 文档状态。 |
| GH 批量图操作 | `gh_build_graph`、`gh_mutate_graph`、`gh_clear_graph`、`gh_clear_canvas` | 整图创建、部分修改、别名与 wire、清图范围、失败回滚和后续重试。逐步读回图、求解值及别名。 |
| 静态文档 | `get_modeling_guidance`、`search_rhinoscript_functions`、`get_rhinoscript_docs`、`list_rhinoscript_modules`、`get_module_functions` | 覆盖函数、模块、搜索和错误输出。逐项对齐这 5 个工具自身的输入、默认值、内容和错误行为。建模指南、提示和资源按下文已确认的第 3 版方案同步。 |

源码差异重点参考 [上游 0.5.2/0.5.1/0.5.0 变更][changelog]。表内全量覆盖包括 43 项 Rhino 工具、27 项 Grasshopper 工具、5 项静态文档工具。脚本、Grasshopper 求解、截图和异常输入各自需要真实后条件。

## Windows 插件接入

沿用现有 Rhino 插件 ID、Connector、签名 Yak／Bridge、插件页、Thread MCP 会话和随包 Skill。上游的场景检查、截图核验、建模与 Grasshopper 构图工作流通过现有插件和 Skill 入口表达。沿用插件详情的安装、更新和诊断入口，验收时核对包版本、实际加载的 Bridge、目标文档和连接状态。

| 实施顺序 | 接入内容 |
| --- | --- |
| 对账 70 个已有同名工具 | 以固定上游的 MCP 签名、必填与默认值、Bridge 参数、原生处理器、成功结果、失败及副作用为交付标准。逐项记录差异和验证证据。 |
| 补齐 5 个工具 | 在现有 Connector 注册 **get_context、set_camera、zoom_to、begin_undo_group、end_undo_group**，成对更新 Native Bridge 处理器、权威合同和能力声明。分别验收只读场景、视图修改与撤销记录的边界。 |
| 移植同名差异 | 直接复用上游 Connector 工具、合同和 Native handler。可删除并替换本方对应工具实现。适配现有 Windows 插件包和 OpenDesign 入口，沿用现有权限和审批。 |
| 建立可重复夹具 | 从上游示例、工程回归和实验仓库中选取可验证的几何与 Grasshopper 夹具，用于本方测试。用有确定预期的测量、拓扑、求解值或状态变化作为验收依据。 |

当前 Windows 制品为 x64，已声明的软件构建为 Rhino 8 `8.26.25349.19001`，Bridge 构建包含 net48 与 net8.0。以市场制品宣告的 Windows 软件兼容范围确定试验矩阵，实施时先确认移植代码在该目标上使用的 RhinoCommon／Grasshopper API。验证须沿 OpenDesign 实际装载的 Connector 与 Bridge 路径执行。 [本方包源][ours] · [上游安装要求][readme]

### 已确认：第 3 版建模指南与工作流提示

以固定上游提交中的 `guidance.py`、`guides/`、`prompts/assert_general_strategy.py` 和 MCP 注册定义为来源，直接同步第 3 版的六份指南（`overview`、`transforms`、`planar_regions`、`organization`、`verification`、`recovery`）、打包加载逻辑、`asset_general_strategy` 与 `rhinoscript_workflow` 两条提示，以及 MCP 初始化说明。保留六个主题白名单、响应字段、默认主题及错误行为。

OpenDesign 的适配集中在包名和版本来源、保留本方已有的 `rhino://guidance/{topic}` 与 RhinoScript 资源 URI，以及通过新建的随包「Rhino 建模指南」Skill 引用指南。源码位置为 `plugins/rhino/skills/rhino-modeling-guide/SKILL.md`。采用同一份打包正文，Skill 保留既有的权限、Bridge 状态和未知结果处理约束。与 OpenDesign 插件入口冲突的上游操作提示改用本方等效流程，移植文件保留上游署名和许可证。

验收包括签名包中的六个主题及其读取结果、未知主题错误、两条提示和已声明资源可用。另用 GPT-6 Luna 在 Windows OpenDesign 做一次实际建模，通过调用记录确认首次编辑前执行 `get_context`、大幅改动后重新读取场景，并结合截图的可见对象数、场景包围盒和相机核对结果。加入一条调用失败用例，确认模型使用实际错误提示处理，避免对已派发且结果不明的写入重复执行。 [上游指南实现][guidance] · [上游 MCP 提示][guidance-prompts]

### 已确认：重组随包 Skill 与 Rhino 场景速览

在独立插件仓库的开发目录移除旧占位 `plugins/rhino/skills/rhino-workflow/SKILL.md`，从固定上游源码按已确认的功能重新组织 Rhino 随包 Skill。由现有制品和 Stable 视图生成器发布新版清单。通过插件页升级旧签名版后，核对 Rhino 插件详情和 OpenDesign 的 `/` 技能选择器，确认旧占位入口消失、新入口可选。

直接以固定上游的 `cc-plugin/commands/scene.md` 为正文来源，移植到 `plugins/rhino/skills/rhino-scene/SKILL.md`，在 OpenDesign 的 `/` 技能选择器中显示为「Rhino 场景速览」。复用现有 Skill 装载和工具授权链。适配 Skill frontmatter、实际 MCP 工具标识和用户可见的连接指引，保留上游正文的执行顺序与报告结构。

每次启动只调用一次无参数的 `get_context`，保持只读。成功时最多六行，报告文档名称、单位和绝对容差、当前图层及层数、对象数与主要类型计数、选择数与最多五个已选对象 ID、活动视口及相机、场景包围盒。空场景明确显示，非零时附 Grasshopper 定义数。失败时展示真实工具错误和可用的处理提示，结束本次工作流。连接恢复指引落到 OpenDesign 的 Rhino 插件诊断入口。

用 Tauri MCP 在 OpenDesign 的 `/` 菜单选择该 Skill，使用 GPT-6 Luna 分别验证有模型、空文档和 Bridge 未连接。检查每次运行仅调用一次 `get_context`，成功输出最多六行，失败后无其它工具调用。使用 agent-desktop 独立核对活动文档和可观察场景状态。 [上游场景速览正文][scene]

### 已确认：Rhino 视口快照

以固定上游的 `cc-plugin/commands/snapshot.md` 为正文来源，移植到插件仓库 `plugins/rhino/skills/rhino-snapshot/SKILL.md`，在 OpenDesign 现有 `/` 技能选择器显示为「Rhino 视口快照」。复用现有插件工具与聊天图片展示。适配 Skill frontmatter、实际 MCP 工具名，以及从同一条用户消息读取可选显示模式。

每次只调用一次 `capture_viewport`。用户明确指定显示模式时仅传 `display_mode`，留空时无参数调用。先展示图像，再展示视口名称、显示模式、投影、分辨率、相机位置与目标、焦距、可见和总对象数以及场景包围盒。若场景有对象但图中无可见对象，或相机目标明显偏离场景包围盒，仅提示用户可以缩放到全场景。工作流不调用 `zoom_to` 或 `set_camera`。指定的显示模式无效时展示工具提示并结束。截取时的临时显示设置由 `capture_viewport` 恢复。

用 Tauri MCP 从 `/` 菜单触发 Skill，使用 GPT-6 Luna 验收默认截图、指定模式、模型未入镜、无效模式四种情况。核对每次运行的工具调用次数、实际参数、图像与元数据同轮展示、异常回执，并用 agent-desktop 确认截图前后 Rhino 视口状态一致。 [上游视口快照正文][snapshot]

### 已确认：插件子智能体与上游三个 Rhino 角色

OpenDesign 把子智能体作为通用的签名插件组件。插件作者声明角色文件，Agent Server 负责验证、发现和装配。已启用角色可由主 Agent 根据任务描述自动委派，也可由用户在聊天中点名。本版 Rhino 插件完整接入固定上游的三个随包角色：`rhino-inspector`、`rhino-modeler` 和 `grasshopper-builder`。 [上游角色目录][upstream-rhino-agents]

#### 官方参考与运行方式

通用子智能体后续设计以 Codex 桌面版的可观察交互和公开源码中的编排语义为基准，适用于内置和插件角色。先核对对应的官方行为及适用客户端，再用 OpenDesign 已采用的 assistant-ui、Deep Agents Async Subagents、LangGraph 和现有审批与派发机制实现。已确认的 Claude Code 随包角色声明和点名方案继续用于插件接入。 [Codex 桌面版子智能体管理][codex-manage-subagents]

- **Claude Code 作为打包和交互参考。** 插件可以通过 `agents/` 或清单中的 `agents` 路径发行 Markdown 角色，YAML frontmatter 声明角色和工具。角色用插件限定名发布，支持主 Agent 自动委派和用户点名。插件角色文件中的 `hooks`、`mcpServers`、`permissionMode` 有专门的忽略规则。沿用其角色正文和声明式交付思路，通过本方签名清单和授权机制适配。 [Claude Code 插件清单][claude-plugin] · [Claude Code 子智能体][claude-agents]
- **Codex 作为配置与权限参考。** 公共源码 `5f645d732cc2905c0d7e02a5d1683631fe8a02e7` 中，自定义角色使用 TOML 配置，由角色加载器读取配置层的 `agents/`。创建子智能体时基于父会话应用受限角色配置。该提交的插件清单解析和角色加载是独立路径，查阅的插件加载入口未提供随包角色自动注册。OpenDesign 的插件角色注册由自己的包合同定义。 [Codex 官方子智能体文档][codex-agents] · [Codex 角色装载][codex-role-loader] · [Codex 插件清单源码][codex-plugin-manifest] · [Codex 角色权限覆盖][codex-role-overrides]
- **本版首批角色采用 Deep Agents Async Subagents，同一 Agent Server 部署。** 对齐 Codex 的启动后立即返回子线程 ID、父会话继续运行、可按 ID 等待、追加指令和取消。使用官方 `AsyncSubAgent`／`AsyncSubAgentMiddleware` 和 LangGraph SDK，父图与通用子图同部署，优先走官方 ASGI transport。每次异步委派创建独立 LangGraph Thread 和 Run。插件声明角色数据，Agent Server 用统一子图读取服务端已验证的角色快照。
- **先验证版本与授权接缝。** 本仓当前锁定 Deep Agents 0.7.18，已有异步任务工具，但实际启动代码直接创建 Thread，尚未带 OpenDesign 所需的服务端委派绑定。当前官方文档的通知能力要求 0.7.26+，`update_strategy` 要求 0.7.30+，类型化通知元数据要求 0.7.33+。已确认实施时可升级 Deep Agents 和必要的兼容依赖。按届时官方推荐的兼容版本组合锁定依赖，在兼容矩阵中实证上述能力、官方扩展点和同部署 ASGI 的身份传播。若官方工具没有传入受约束启动上下文的入口，则在本方 Agent Server 的委派工具适配层调用官方 Threads/Runs SDK，复用同一 Thread、Run、状态与事件协议。版本升级与具体接缝需通过验证。 [Deep Agents Async][deep-async] · [Codex 启动源码][codex-spawn]

#### 目录与职责

| 部分 | 接入位置与行为 |
| --- | --- |
| 插件声明与三个角色 | 独立 `opendesign-plugins` 仓库的 `plugins/rhino/plugin.json` 在现有应用扩展中声明 `plugins/rhino/agents/` 下的三份同名 Markdown。逐个保留固定上游的原名、原始描述、角色正文、工具白名单与模型继承。适配集中在包声明、MCP 工具身份、OpenDesign 权限审批和执行结果不明时的处理。 |
| 签名与版本 | 插件仓库现有制品构建与 `scripts/generate_stable_view.py` 纳入声明和角色文件。主仓 `apps/backend/agent-server/app/agent/plugin_runtime/package/installed.py` 在 `InstalledMetadata` 中读取角色清单，使用现有签名文件索引、包根路径约束和内容摘要校验。新建 `apps/backend/agent-server/app/agent/plugin_runtime/subagents/` 持有通用定义、校验与快照。校验重复 ID、包外／未签名路径及非法字段。缺少角色声明的旧包显示零个角色。 |
| 偏好和详情 | `apps/backend/agent-server/app/agent/plugin_runtime/configuration/` 与 `apps/backend/agent-server/app/control_api/plugin_management/` 沿用现有偏好版本及认证接口，按插件身份与角色 ID 保存启停，提供列表和详情预览。详情返回公共名称、说明、指令、模型策略和工具清单。相同稳定 ID 更新时保留开关，换版后详情读取新定义。插件停用时保留单项偏好，恢复启用再按已保存开关装配。 |
| 客户端详情 | `apps/desktop/src/components/plugins/plugins/plugin-detail.tsx` 在现有 `PluginSkillsPanel` 下方、信息区上方加入子智能体区。新增 `plugin-subagents-panel.tsx`，复用技能列表布局、加载／保存和只读预览样式。点击名称或描述打开详情弹窗。列表行尾与详情弹窗均提供启用开关，两者读取和更新同一份由 Agent Server 管理的角色偏好，保存结果同步显示。角色禁用时仍可查看详情，父插件停用时两个入口的角色开关均不可操作。`apps/desktop/src/lib/plugins/` 接收 Agent Server 公共合同，前端展示权威状态。 |
| 运行组装 | `apps/backend/agent-server/langgraph.json` 增加固定的通用插件子智能体图 `plugin_subagent`，拟由 `apps/backend/agent-server/app/agent/plugin_runtime/subagents/graph.py` 导出。主图在 `apps/backend/agent-server/app/agent/params/assembly.py` 与 `params/subagents/factory.py` 装配异步角色，角色快照沿 `apps/backend/agent-server/app/agent/plugin_runtime/run_scope.py` 接入。多角色共用一个已注册图，服务端后台准入记录解析具体角色。 |
| 线程授权与后台任务 | `apps/backend/agent-server/app/security/auth.py` 核验父子 Thread 归属、项目绑定和受信角色，`apps/backend/agent-server/app/agent/plugin_runtime/subagents/` 负责委派准入及授权快照的生命周期，复用官方 Threads／Runs SDK 和 Agent Server Store。 |
| 任务呈现 | `apps/desktop/src/components/assistant-ui/elements/task-card.aui.tsx` 和现有右侧子会话承载真实子线程的进度、等待审批、结果与错误。`apps/desktop/src/lib/agent-server/` 接入现有 LangGraph SDK 客户端及事件订阅，按授权的父子引用读取。UI 通过同一事件链呈现父任务关联和独立子线程状态。 |
| 聊天点名 | 复用 `apps/desktop/src/components/assistant-ui/elements/composer-trigger-popover.aui.tsx` 的 `@` 选择器，在同一弹层保留「插件」区并加入「子智能体」区，列出当前可调用的内置和插件角色。子智能体行显示固定角色名，来源用「内置」或插件名称胶囊标示。选中角色并发送时，按 Claude Code 规则明确委派。每条消息可点名多个不同角色，每个选中的角色各委派一次。完整消息进入主会话，由主 Agent 整理各项任务说明。Agent Server 在本轮快照校验各结构化角色身份，并通过官方 `start_async_task` 分别启动任务，沿用每会话的子线程上限。失效、禁用或无法唯一匹配时显示原因。普通文字提到角色名时，由主 Agent 判断是否委派。 [Claude Code 点名规则][claude-agents] |

#### 已确认的主会话界面

内置和插件子智能体使用同一套展示。主对话、右上角状态卡、右侧子会话、审批卡和 `@` 选择器统一读取角色定义中的原始 `name`，例如 `knowledge-researcher` 和 `rhino-inspector`。`@` 选择器的行尾读取角色定义中的原始 `description`。统一使用子智能体图标，名称后用小胶囊标记「内置」或插件的显示名称，例如「Rhino」。普通工具组、主会话消息和输入区沿用现有组件。

**已确认的任务副标题。** 每次委派都显示简短任务名作为副标题，角色名称保持固定。副标题位于角色名正下方，与角色名文字左对齐。例如两个 `rhino-inspector` 分别显示「核对模型单位与活动视口」和「检查模型图层」。任务名随原子 Thread 保存，打开、追加和取消按任务身份定位。 [Codex 任务命名][codex-task-name] · [LangGraph 线程元数据][langgraph-thread-metadata]

- **主会话活动流**。在 `components/chat/task-presentation.tsx` 和 `components/chat/run-activity-presentation.tsx` 中组合，路径均相对于 `apps/desktop/src/`。子智能体是独立可折叠组，与普通工具组同级。组标题和各任务行复用 `components/assistant-ui/elements/tool-group.aui.tsx` 的展开箭头、运行动画和状态文字样式。每项任务可独立展开，按顺序显示主 Agent 与子智能体之间的实际动作，包括委派、追加指令、进度和结果。小眼睛单独打开该任务的右侧子会话。
- **主会话右上角**。复用 `components/chat/chat-header.tsx` 与 `task-presentation.tsx` 的选择入口，汇总本会话的子任务，显示固定名称、来源胶囊、状态及时间。运行中的任务显示开始时刻，已完成的任务显示完成时刻。时间只显示时刻，例如 `13:02:18`。点选任务直接打开对应右侧详情。
- **通用右侧栏**。在 `components/chat/sidepanel/` 和现有 `@sidepanel` 中组合右侧区域。顶部使用带图标、可切换、可关闭的胶囊标签，「子智能体」作为其中一个内容视图。关闭标签只关闭视图。该视图只显示当前选中的子会话，复用主会话的消息、工具组和工具结果组件，以只读方式完整呈现对话。该任务的标题末尾显示实际模型和推理强度，例如 `GPT-6 Luna · 极高`。任务运行状态由主会话组和右上角状态卡展示。
- **用户干预后台任务**。沿 Codex 桌面版入口，用户在主聊天要求主 Agent 给指定子任务追加指令或停止运行。主 Agent 用任务名定位本会话内的唯一目标，再用任务 ID 将追加指令送到原 child Thread 或将停止请求送到目标 Run。目标不明确时在主聊天确认。聊天 `@` 选择器供用户点名角色并建立新委派，直接引用已有任务暂缓。主会话的任务行和右侧详情用于检查活动、动作和结果。验收用两个并行子任务，从主聊天追加或停止其中一个，核对动作、回执和状态归属。 [Codex 桌面版子智能体管理][codex-manage-subagents] · [Codex 定向追加源码][codex-directed-message]
- **主会话统一暂停与继续**。复用主输入区发送按钮的位置及现有 assistant-ui 组件。在可发送新消息时显示「发送」。本会话正在运行时，同一按钮显示运行态的方块图标，点击执行「暂停」；暂停后切换为三角播放图标，点击执行「继续」并回到运行态。图标、交互状态和可访问名称按 OpenDesign 设计 token 与现有前端组件实现。暂停覆盖当前会话里的主 Agent 与所有在途子智能体，包括主 Run 已结束但仍在后台运行的任务。继续只接回本次暂停的任务或本会话重启后可继续的未完成任务。
- **已确认的子任务审批样式**。主输入区复用 `components/chat/approval-presentation.tsx` 和现有 `ApprovalCard`，每个工具一张卡，标明子智能体的固定名称与任务名。待审批时由审批卡占用主输入区，发送、暂停与继续入口随输入区一起恢复。按现有审批合同显示「拒绝」「允许一次」和有明确授权范围时的「在本对话中允许」。用户选定后，该卡退出待审批区；同批未选卡继续显示。批量请求收齐决定后按原顺序提交，独立请求按各自的子 Thread 与 interrupt 提交。服务端确认后主输入区恢复，若提交失败则按权威待审批状态恢复相应卡片并提示。右侧子会话用现有工具组和工具行展示「等待审批」、参数及后续结果，只读呈现。 [多工具审批预览](http://127.0.0.1:3490/subagent-preview?scenario=approval) · [LangChain 逐项审批][langgraph-hitl-decisions]

验收用一个内置任务和一个插件任务核对固定名称、来源、组与任务的独立展开、动作方向与顺序、实际开始和完成时刻、两个入口打开同一任务、右栏切换与关闭，以及模型和推理强度随任务切换。同步核对主会话普通工具组的既有行为。

界面参考保留为 [子智能体交互预览](http://127.0.0.1:3489/) 和 [Rhino 设置弹窗预览](http://127.0.0.1:3488/plugins?package=rhino)，两者使用本地示例数据。

#### 授权与生命周期

Agent Server 以一个版本化的 typed 定义校验角色元数据，包含稳定 ID、展示名、描述、指令正文、可选模型和推理强度以及工具引用列表。展示、签名打包与运行读取同一权威定义。

**已确认的模型与推理强度优先级。** 本版模型和推理强度分别解析，优先级从高到低为角色定义、本次启动指定值、本轮主会话有效值。如果启动指定了另一个模型且省略强度，则以所选模型的默认强度作为基础值，再应用角色定义。角色只指定模型时，保留此前解析出的强度。Agent Server 通过现有模型目录核验最终模型、强度和使用权限，把实际生效的值随子任务返回给右侧栏。内置知识库研究员已有的模型配置接入同一规则。全局子智能体默认模型和推理强度暂缓，待应用配置层与选择入口另行规划。 [Codex 模型与强度解析][codex-agents]

角色清单声明能力上限。首版工具引用限定为同一签名包声明的 MCP 服务与原生工具名，由服务器解析到本轮实际目录中的工具身份、schema 和连接 generation。实际可调用集合取角色清单、已启用插件／连接器和工具偏好、本轮可用目录以及已授权范围的交集。模型可见清单与派发检查使用同一有效范围，后台审批和派发前校验沿现有 Execution Gate。角色文件只有静态指令和声明字段，不能从文件引入代码入口、额外连接器、审批覆盖，也不能获得默认文件系统或通用子智能体工具。

**已确认的委派层级。** 本版固定为 Codex 默认最大深度 1。只有主 Agent 可委派，内置与插件子智能体均不能再启动子智能体。Agent Server 在组装子智能体工具时排除委派工具，并在创建子 Thread 或 Run 前按调用者的服务端身份检查深度。验收覆盖主 Agent 并行委派两类角色，并验证两类子智能体尝试再次委派时均无法创建下一层。 [Codex 默认深度][codex-default-depth] · [Codex 派发检查][codex-spawn-depth]

**已确认的子线程上限。** 每个主会话最多同时开放 4 个子线程，内置与插件角色共用名额，主线程不计入。由 Agent Server 按主 Thread 身份执行上限。验收同时打开 4 个内置或插件子线程，并用并行启动验证第五个不会突破上限。另一个主会话独立计数。 [Codex 默认子线程上限][codex-default-concurrency]

**已确认的名额回收与满额处理。** 沿用 Codex 的行为。需要名额时，Agent Server 可释放已完成且没有待处理工作的子线程所占的运行名额，保留原子 Thread 的历史、结果及父任务关联。4 个名额都由正在运行的任务占用时，第 5 次启动返回上限结果，由主 Agent 等待名额后重试。验收覆盖满额结果、名额释放后重试成功、历史与结果仍可读，以及同一名额不会被并行启动重复占用。 [Codex 名额分配与回收][codex-residency-capacity]

本轮角色定义和偏好快照在审批恢复时沿现有 Run 语义保持一致。单项开关影响下一次提交的 Run，已有操作可通过现有运行控制处理。签名包、工具合同或连接代际改变时仍须通过已有派发门禁。角色资格、角色可调用的有效工具以及现有 Rhino 执行状态是分别核验的条件。

#### Rhino 随包角色与工程工作流

三个角色都保留上游 `model: inherit` 语义，默认继承本轮有效模型与推理强度，验收统一使用 GPT-6 Luna。以下工具数量来自上游角色白名单，实施以各角色文件为权威来源，并在构建和实机验收中逐项核对映射。写入与视图修改按 OpenDesign 对实际工具的权限和审批执行。上游的超时读回与恢复提示适配现有回执规则，已派发且结果不明的操作不能盲目重放。

| 角色与目标文件 | 要保留的上游行为 |
| --- | --- |
| `plugins/rhino/agents/rhino-inspector.md` | **13 项工具。** 先调用 `get_context`；按问题读取对象或文档，并在判断结果前加载 verification 指南。截图时核对可见与总对象数、场景包围盒及相机，截图无法证明结论时重新构图取证。测量结果使用文档单位。允许的 `zoom_to`、`set_camera` 只调整视图且要告知用户。报告工具、元数据、测量和差异，发现问题时给出修复建议。白名单保持上游检查员的工程修改限制。 [上游检查员定义][rhino-inspector] |
| `plugins/rhino/agents/rhino-modeler.md` | **38 项工具。** 首次编辑前读取场景和原有对象，保护用户已有几何。按任务选择建模指南，用 typed 工具创建、批量变换、曲面建模、布尔、图层与撤销。关键步骤后截图并核对元数据，按需测量尺寸、面积、体积或闭合性。结束时以最终截图、图层、对象名称及元数据报告结果。 [上游建模角色定义][rhino-modeler] |
| `plugins/rhino/agents/grasshopper-builder.md` | **33 项工具。** 先读取已有定义与画布，查找组件并核实端口。按同一 `graph_id` 构图和变更，设置参数后求解，读取警告、错误与实际输出，再核对 Rhino 视口和 Grasshopper 预览。保留上游对清除画布／图的限制与失败时的回滚行为。最终报告图 ID、可调输入、关键输出及截图证据。 [上游 Grasshopper 角色定义][grasshopper-builder] |

#### 独立线程与后台任务

**本版交付异步，通用展示为未来内置同步能力留出接入方式。** 通用任务呈现使用稳定任务身份、角色名、任务名、来源、状态、消息、审批及结果。主会话活动组、右上角状态卡和右侧只读对话按任务引用读取。独立 child Thread ID 属于异步执行记录，通用展示允许该执行引用缺省。未来的同步能力由 OpenDesign 内置实现，由主流程直接调用。 [Deep Agents 同步与异步对照][deep-async]

| 运行方式 | Agent Server 执行与前端投影 |
| --- | --- |
| 未来内置同步 | 主流程直接调用的内置能力可用父 Run 与调用身份向同一展示组件提供记录。同步执行入口、审批和控制能力按届时的内置实现设计。 |
| 本版异步 | 复用已确认的 `AsyncSubAgent` 和 LangGraph SDK。以独立子 Thread 和 Run 关联任务，支持后台等待、定向追发、取消和恢复。每会话 4 个开放子线程的规则适用于异步子线程。 |

本版三个 Rhino 随包角色与内置知识库研究员均按已确认的异步方式交付。本轮验收范围为异步运行与可复用的展示接口，旧同步知识库测试历史、检查点迁移和未来同步执行留待后续。插件角色和主 Agent 委派只使用本版异步入口。

**已确认的内置知识库研究员迁移。** 本版将现有的同步 `CompiledSubAgent` 迁到与插件角色相同的异步子线程机制。以 `apps/backend/agent-server/app/agent/params/subagents/knowledge_researcher/` 的现有研究图、检索、引用和证据输出为基础，在同一 Agent Server 的 `langgraph.json` 注册内置研究图，通过 `AsyncSubAgent` 创建独立 Thread。模型和推理强度沿已确认的角色解析规则。

知识库委派通常用于给本轮回答补充数据库资料。凡本轮回答或后续工程判断依赖这些资料，主 Agent 应先等待指定知识库任务完成，再读取并引用检索结果与证据。等待期间可处理与该结果无依赖的工作。界面与后台按通用任务机制处理，提交面向用户的依赖性结论前以实际取到的证据为准。 [Deep Agents 同部署异步子智能体][deep-async]

| 操作 | 行为和接入 |
| --- | --- |
| **启动** | 从主 Agent 自动委派或 `@` 点名校验得到角色，用官方 `start_async_task` 语义创建独立 child Thread 与首个 Run，立即返回以 child Thread ID 为依据的任务标识。父 Run 可以继续处理本轮或结束，子任务继续执行。默认沿 Codex 的 `fork_turns: all` 语义，将父会话截至委派时获准共享的历史作为子线程起始上下文，并传入本次委派描述。主 Agent 可显式指定 `fork_turns: none`，子线程从本次委派描述开始。Agent Server 负责投影获准共享的历史，角色的工具与派发授权仍由现有运行快照确定。 [Codex 历史继承源码][codex-fork-turns] |
| **身份与生命周期** | 服务端在启动时关联父 Thread／逻辑 Run、子 Thread、项目和绑定版本、角色版本与签名包摘要、有效模型与权限快照。角色资格和作用域绑定由 Auth 和 Agent Server 校验，客户端或插件文档不能自报授权。子任务持有独立的冻结执行上下文，寿命延续到子任务结束，父 Run 收尾不提前释放它的授权资源。子线程从普通主聊天列表过滤，经父任务入口按授权访问。 |
| **状态和等待** | 使用官方 `check_async_task`、`list_async_tasks` 和 LangGraph Thread／Run 状态、事件。等待是显式动作，可等待指定任务到成功、失败、取消或待审批，也可有界超时返回当前状态。超时后任务继续，不能按失败处理。先核验锁定版本支持的官方订阅或 SDK 等待能力，等待适配走既有事件链，不阻塞 Agent Server worker 或 Rhino UI 线程。 |
| **追加指令** | 追发到原 child Thread，保留角色身份、任务 ID 和历史，可生成新的 Run ID。默认追加在安全边界处理，优先采用官方 `update_async_task` 的 `enqueue` 语义。官方文档指出队列后续 Run 可能丢弃前序 Run 刚产生的暂停请求，故存在待审批时只记录独立追发意图，等待该审批明确处理后再发起。若当前接缝无法在竞争下保证此语义，活动 Run 的追发在同一 child Thread 安全结算后提交。追加不默认中断正在进行的工程操作，也不替代审批。 |
| **取消** | 用官方 `cancel_async_task`／Runs cancel 取消目标子 Run。等待审批时按现有恢复规则关闭对应审批和任务。界面分别呈现取消请求、已确认停止及外部操作结果不明。若已经派发 Rhino 写入，取消不等于撤销，沿 Connector 回执和现有 Execution Gate 保留未知状态，禁止自动重放。 |
| **会话暂停与继续** | Agent Server 按主 Thread 身份统一控制本会话的主 Run 与关联子 Run。暂停请求受理后停止新派发，已进入 Rhino 的操作沿现有回执机制到可确认边界后再确认暂停状态。续跑通过现有 LangGraph 执行状态与可恢复检查点接回同一线程，未完成的审批继续等待，已取消和已完成的任务不重新启动。实施时验证已采用的 LangGraph SDK 暂停和继续接缝以及在途操作的回执。 |
| **Agent Server 重启恢复** | 重启后先恢复子会话历史、父子关联及最后确认的任务状态。未完成的任务等待用户点击主输入区同一按钮的「继续」状态，再从可恢复检查点接回原 Thread。已完成任务仍可回看。未完成的任务不会在启动时自动重跑，已派发且结果未确认的操作沿现有回执与人工核验路径处理。 |
| **关闭已完成的子会话** | 沿 Codex 的关闭和恢复语义，用户从主聊天要求关闭指定子会话，Agent Server 结束其活动状态并保留父任务关联、历史和结果。后续对原任务继续委派时，经现有授权校验，在原 child Thread 启动新的 LangGraph Run。 [Codex 关闭源码][codex-close-agent] · [Codex 恢复源码][codex-resume-agent] |
| **审批** | 子图沿现有 HITL、审批展示和派发门禁生成审批。父聊天可以展示待审批卡，提交由用户对准 child Thread、当前有效 Run 和 interrupt 身份，经官方 resume 恢复子任务。父 Agent 不能代批，其他任务 ID 的批准不能通用。 |
| **结果回传** | 沿用 Codex 的被动结果回传。完成通知只更新任务和会话记录，主 Agent 在下一次运行时处理，通知到达时不新建父 Run。Agent Server 用异步子任务状态和 child Thread 终态更新状态卡、活动和右侧详情，按任务 ID 和 Run ID 关联去重。正文、图片和工程证据从获准的子会话读取。升级后为异步角色设 `notify_parent=False`，关闭原生的空闲父 Agent 唤醒。下一次父 Run 从已持久化的任务关联及正式查询读取未处理结果。关闭右侧面板、页面刷新或父 Run 结束不会取消任务。按现有 Windows Agent Server 持久化能力实测重启后的历史与状态，缺失原授权范围时禁止自动恢复工程写入。 [Codex 被动完成通知][codex-passive-result] · [Deep Agents 通知开关][deep-notify-parent] |

角色定义的来源、允许的工具和审批约束适用于独立子线程的每次实际派发。后台并发沿 Agent Server 受控调度，Rhino 工具调用沿用下节的上游多会话行为。 [Deep Agents 异步任务生命周期][deep-async] · [Codex 等待源码][codex-wait]

#### 技术栈核对与联调验证

- **前端。** assistant-ui 的 Thread primitives 将消息、工具呈现和输入区分开。现有 `sidepanel-content.tsx` 已以只读方式复用 `ChatTranscript`。主会话活动组、状态卡、胶囊标签和小眼睛复用现有 OpenDesign 组件。用 LangGraph SDK 读取子 Thread 快照并订阅在途 Run，重连先补历史再接实时流，因为 `join_stream` 不补发加入前的输出。交互预览已验证此样式，真实异步数据仍按下方验收。 [assistant-ui Thread][assistant-ui-thread] · [LangGraph 订阅已有 Run][langgraph-join-stream]
- **异步编排。** 官方 Deep Agents 提供独立 Thread 和 Run、isolated／fork 启动以及 `notify_parent`。框架 fork 传入有效消息历史快照。OpenDesign 的共享授权过滤、事件落库、父 Run 下次读取、四线程限额和单层委派由 Agent Server 在现有运行边界内实现。当前锁定的 0.7.18 低于 `notify_parent` 所需的 0.7.30。升级后先在真实同部署环境验证过滤后的继承、闲置父会话零新增 Run、子终态可刷新读取，以及下次父 Run 可取到结果。 [Deep Agents 异步子智能体][deep-async] · [Deep Agents 通知开关][deep-notify-parent]
- **会话暂停与继续。** LangGraph 通过检查点和同 Thread resume 支持可恢复暂停，恢复会从被中断的节点起点执行。整个父子会话统一暂停和在途工程操作的结算由 OpenDesign 协调。先用一个内置角色和一个测试插件角色验证停止新派发、从确认的边界继续，以及已发出的工程写操作不会重复执行，再验证 Rhino 实机。 [LangGraph 恢复中断][langgraph-resume]

#### 验收

- **模型与推理强度。** 覆盖角色声明、启动指定和主会话继承的优先级，也覆盖显式选模型但省略强度、角色只覆盖模型的情况。验证右侧栏两项显示与子任务实际请求一致，并确认 Rhino 检查员在角色和启动均省略这两项时继承主会话的 GPT-6 Luna 与所选强度。
- **子线程起始上下文。** 在父会话先给出前序工程要求，再分别用默认继承和显式空白方式委派，核对两次子 Run 的实际模型输入、委派描述，以及需按授权过滤的历史内容。
- **知识库异步迁移。** 用依赖事实与引用的真实查询验证主 Agent 启动知识库子线程后可做独立工作，在生成依赖检索资料的回答前等待并取得真实结果。对照迁移前的检索、引用和证据呈现，并验证等待超时或任务未成功时的状态如实显示。
- **通用展示接口。** 用本版异步任务验证任务组、状态卡、子会话、审批和结果。审查通用 UI 的任务身份与消息读取接口是否允许提供父 Run 内的调用记录，独立子线程的要求保留在异步执行适配层。
- **通用合同。** 用两个测试插件验证角色 ID 隔离、声明与签名校验、旧包兼容、跨包工具拒绝、禁用角色、偏好保留、更新和卸载。验证首个模型步骤与实际派发均使用本轮有效工具身份，伪造调用和缺失能力返回明确错误。验证已暂停审批的角色保持原定义，包或连接失效时不继续派发。 覆盖伪造父子绑定与跨项目查读／取消／审批拒绝。
- **真实插件更新和委派。** 在 Windows Tauri MCP 中从自家插件市场更新 Rhino，检查技能下方的「子智能体」列表、详情与开关。用 GPT-6 Luna 分别验证自动委派、通过 `@` 点名、关闭后下一轮不可用、重新启用可用，核对任务卡、右侧子会话、截图和来源。旧版现场与正式更新后均记录包和 Bridge 身份。
- **插件角色开关。** 分别从列表和详情弹窗修改同一角色的启用状态，核对另一入口同步更新，重新打开仍读到同一状态。核对角色禁用后详情可读、父插件停用后两处开关均不可操作，以及启停结果与聊天 `@` 入口的可用角色一致。
- **同一消息点名多个角色。** 在同一提交点名一个内置角色与一个插件角色，验证每个角色各启动一次，分别取得任务 ID，并从主会话核对任务说明、结果与已确认的子线程限额。
- **后台生命周期。** 实测启动返回后主会话继续，任务在独立 Thread 执行。分别验证等待成功、超时继续执行、待审批等待、向同一任务追加、取消前后的回执、父 Run 结束后回传、断开重连和重复事件去重。用需要审批的真实工具路径验证主聊天展示子任务审批、只恢复指定子 Run，以及待审批时追发的竞争。另测更新插件与在途任务的版本隔离。
- **主会话统一启停与子会话关闭。** 在同一主会话同时运行内置和插件子智能体，验证暂停和继续覆盖两者，并核对主 Run 已结束时仍能暂停后台任务。验证其他会话继续运行、已完成或单独取消的任务不被恢复、既有待审批请求保留。在子任务完成后，验证通过主聊天关闭、重新查看历史和继续原子线程。
- **重启与按钮状态。** 实际重启 Agent Server，重新打开原主会话，核对原子线程历史、最后确认状态及未完成任务在点击前没有新 Run 或工程派发。点击同一发送按钮位置的三角图标后，核对原 Thread 身份、检查点和运行态方块图标，并验证结果未确认的旧操作未被重放。
- **Rhino 工程后条件。** 用 agent-desktop 在真实 Rhino 中核对活动文档、对象数量、尺寸和检查期间的工程状态。对明确要求「检查并顺手修改模型」的测试检查器输入，验证检查员不能派发几何和属性写入。若主 Agent 在单独的写任务中另作操作，验收记录须区分两者的调用归属。视图操作按上游能力单独核验。原有 75 项工具全量实机验收要求继续适用。
- **三个 Rhino 角色的独立验收。** 从市场安装后核对三个原名、原始描述、详情、启用开关、模型继承和各自 13／38／33 项白名单。分别用实际主会话委派检查、Rhino 建模及 Grasshopper 构图，核对角色工作流、实际调用归属、适用的审批、几何或求解后条件和输出证据。角色验收与 75 项工具全量验收分别记录。

### 已确认：上游运行配置对照与 Rhino 设置入口

上游固定提交的 11 个启动环境变量逐项对照。面向用户的 Rhino 运行选项复用插件详情页右上角「··· → 设置」，使用 `apps/desktop/src/components/plugins/plugins/plugin-configuration-panel.tsx`。配置由签名包声明，Agent Server 通过既有 Settings 合同验证、保存并交付给 Connector。点击「设置」打开统一的 Rhino 插件设置弹窗，集中提供该插件的全部可编辑设置。弹窗按工程回执、连接、工具与审批、高级校验与诊断分组。详情页现有开关可继续作为快捷入口，与弹窗读写同一份权威设置和启用偏好。

| 上游变量 | 在 OpenDesign 的位置与行为 |
| --- | --- |
| `RHINO_MCP_PERCEPTION` | 「设置 → 工程回执」的「记录对象变化与几何检查」，默认关闭。启用后 Connector 请求 `include_delta` 和 `include_health`，Native Bridge 在写入前后采集，结果随原工具回执返回。保留 `plugins/rhino/connector/rhino_mcp/server.py` 与 `plugins/rhino/native/BridgeController.cs` 的现有实现。 |
| `RHINO_MCP_ENABLE_RUN_COMMAND`、`RHINO_MCP_ENABLE_RHINOSCRIPT`、`RHINO_MCP_ENABLE_CSHARP` | 「设置 → 工具与审批」复用原生命令、Python 和 C# 的单项启停与既有审批控件。详情页「连接器 → Rhino → 写入工具」保留快捷入口，修改即时与弹窗的权威回读一致。 |
| `RHINO_MCP_HOST`、`RHINO_MCP_PORT` | 「设置 → 连接」呈现受管本机连接的状态与端点，由现有 Bridge 建连流程维护。安装包继续使用我们的认证 Bridge 和动态端口，打开设置不触发改绑。仅按已有展示权限呈现可公开的连接信息。 |
| `RHINO_MCP_ALLOW_REMOTE` | 「设置 → 连接」显示当前连接范围为「仅本机」。这一行为由受管 Bridge 执行。其他连接范围需单独决定交付边界。 |
| `RHINO_MCP_TIMEOUT` | 「设置 → 连接」中的「响应超时」，按秒设定，沿当前上游默认 15 秒对齐。此值用于等待回执，超时后的未知写入继续走现有恢复流程。 |
| `RHINO_MCP_VALIDATE` | 「设置 → 高级 → 参数与结果校验」，提供关闭、警告、严格三档，保留上游默认警告及各档语义。 |
| `RHINO_MCP_DEBUG`、`RHINO_MCP_LOG_LEVEL` | 「设置 → 高级 → 日志级别」，默认 Info。Debug 档承接上游调试开关的详细输出，级别选项承接日志级别配置。由同一已保存设置驱动 Connector 日志，诊断由现有入口触发。 |

验收覆盖点击「设置」打开弹窗、全部可编辑项可从该处管理、默认值、保存后读回和生效、普通旧包兼容、工具开关与审批独立性。回执场景检查批量新建、删除、原地移动、明细截断、开启与关闭时的返回兼容，并测量大文档写入的额外耗时。按上游语义，`_delta` 依据对象 ID 的新增与删除，`_health` 只检查本次新建几何。实际尺寸、位置与模型完整性仍通过读回和截图核验。连接与诊断测试确认界面投影和真实 Bridge 状态一致。 [上游启动环境变量][runtime-settings] · [上游回执配置][perception-settings]

### 已确认：Rhino 实例状态与窗口定位

保留上游 `mcpstatus` 和 `mcpwindow` 的功能行为。以固定提交的 `plugin/InstanceStatusFile.cs`、`plugin/Commands/MCPStatusCommand.cs`、`tray/Instances.cs` 及 `tray/StatusPopup.cs` 中的实例采集、状态过滤与窗口激活实现为直接移植参考。优先复用可以兼容本方 Rhino 目标版本的代码和字段语义，适配本方签名包、受管 Bridge 与统一设置弹窗，保留上游署名与许可。

| 部分 | 接入与行为 |
| --- | --- |
| Rhino Native 与 Connector | 在插件仓库 `plugins/rhino/native/` 复用上游按 Rhino 进程采集状态、识别关闭或陈旧实例，以及恢复最小化窗口并置前的逻辑。显示运行中的 Rhino、文档显示名、Bridge 加载与连接状态、Grasshopper 状态、当前客户端和最近命令等可核验证据。区分 Grasshopper 未加载、已加载但无活动定义、有活动定义，查询过程不会启动 Grasshopper。`plugins/rhino/connector/rhino_mcp/setup.py` 的签名诊断入口扩展为输出结构化状态，并由包内已声明的操作执行窗口定位。受管连接的真实握手决定「当前连接」，上游状态记录与前台焦点只用于发现和展示。 |
| Agent Server | 复用 `apps/backend/agent-server/app/control_api/plugin_management/` 的设置与诊断入口，核验签名包、声明的动作和目标实例身份，转交已授权的包内操作。返回供呈现的字段和不透明实例标识；限制原始路径、连接凭据及私有进程信息。定位前重验实例，目标已经关闭或身份变化时返回可辨识的错误。 |
| Desktop | 在现有 `apps/desktop/src/components/plugins/plugins/plugin-configuration-panel.tsx` 的「设置 → 连接」渲染插件声明的只读状态行和动作。使用同一套分组、状态提示、按钮和错误回执，包字段及定位实现由插件提供。点击「定位窗口」只聚焦目标 Windows 窗口，当前 MCP 连接绑定保持原样。 |

「连接」页的实例详情沿用上游 `mcpstatus` 的诊断字段。每个实例显示实际监听端口、端口来源（显式指定、环境变量或自动选择）和监听开始时间。每个已连接客户端显示连接时间、累计命令数、最近命令和该命令的时间。无客户端时显示未连接，尚未执行命令时最近命令及时间留空。字段由 Native 采集并经 Connector 的诊断入口返回。设置弹窗打开并显示「连接」页时，通用设置框架按上游状态窗的约一秒节奏刷新只读状态。关闭弹窗或离开该页时停止前端刷新。 [上游状态命令][instance-status-command] · [上游状态窗刷新][instance-refresh]

市场更新后，用 Tauri MCP 查看设置并测试两个活动文档的实例列表，用 agent-desktop 核对 Rhino 窗口、实际活动文档、Bridge 版本和 Grasshopper 状态。分别覆盖两个实例、窗口最小化、目标退出、Bridge 未加载或握手失败，并验证定位其他窗口后原连接的工程调用仍指向原实例。对照 Rhino 原生状态核对三种端口来源和监听时间。保持「连接」页打开，在另一会话建立连接、执行已知命令并断开，确认客户端列表、命令计数和最近命令时间随状态更新。预览中的示例实例及提示只用于确认界面，实机通过以真实回执为准。 [上游状态采集][instance-status] · [上游实例发现][instance-directory] · [上游窗口定位][instance-focus]

### 已确认：Rhino 多实例端口

沿用上游端口绑定。每个 Rhino 实例拥有稳定的本机监听端口。端口选择按上游顺序处理：显式 `Port`、`RHINO_MCP_PORT`、再从 `1999–2008` 选择首个空闲端口。固定端口被占用时返回上游错误，切换前台窗口不改变连接。直接移植上游 RhinoMCPServerController 的端口选择和冲突判断，在本方 Native Bridge 上沿用认证租约与连接身份校验。当前 Bridge 的临时端口改为由 Rhino 实例持有的端口，认证仍绑定安装身份、目标实例和连接代际。

「Rhino 设置 → 连接」显示实例及监听端口，插件声明「目标端口」设置。Connector 依配置连接相同端口且身份匹配的 Bridge。新目标握手成功后才发布新连接，原有运行和审批保持原绑定。验收用两个 Rhino 实例分别监听 1999、2000，核对读写落点、显式端口冲突、目标不可用，以及定位窗口不会改变落点。 [上游多实例配置][upstream-multi-instance] · [上游端口选择][upstream-port-controller]

### 已确认：Rhino 窗口标题端口标记

直接移植上游 `plugin/WindowTitleTag.cs` 到独立插件仓库的 `plugins/rhino/native/WindowTitleTag.cs`，由本方 Native Bridge Controller 在监听成功后调用 `Show`，停止时调用 `Clear`。Windows 的 Rhino 主窗口标题和任务栏窗口标题前缀显示实际监听端口，例如 `[MCP:1999]`。沿用上游的 `RhinoApp.Idle` 逻辑，在打开、保存或重命名文档导致 Rhino 重写标题后补回标记。保留上游对最大化视口标题后缀的处理，避免重复附加。 [上游标题实现][upstream-window-title] · [上游启停接入][upstream-port-controller]

验收从 OpenDesign 的 Rhino 设置启动两个实例的 Bridge，用 agent-desktop 核对两个 Rhino 窗口标题分别显示各自的实际端口。打开、保存和重命名文档并最大化视口，检查标记及视口后缀均只出现一次。停止其中一个 Bridge，检查该实例的标记移除、另一实例仍显示其端口。

### 已确认：按上游划分 Rhino 插件源码目录

源码根继续使用独立插件仓库的 `plugins/rhino/`。以固定上游源码树为组织参照，目录职责逐一对应。

| 上游目录 | 本方目录 |
| --- | --- |
| `server/src/rhinomcp/` | `plugins/rhino/connector/src/rhino_mcp/`。保留 `tools/`、`guides/`、`prompts/`、`static/`，以及现有 `rhino_mcp` 模块名。Connector 的项目、锁、脚本和测试继续由 `connector/` 管理。 |
| `plugin/Commands/`、`plugin/Functions/`、`plugin/Serializers/` | 对应 `plugins/rhino/native/Commands/`、`Functions/`、`Serializers/`。原生命令、工程处理器和结果序列化分别归位。Bridge、Yak 包声明与原生测试留在 `native/`。 |
| `contracts/` | `plugins/rhino/contracts/`，保留 `commands/`、`responses/`、`common/` 和 `protocol.json`。 |
| `cc-plugin/agents/` 与 `cc-plugin/commands/` | 已确认的角色放入插件根的 `agents/`。场景速览、视口快照对应根目录 `skills/`，和已确认的建模指南共同替换旧占位 Skill。 |

插件根保留 `plugin.json`、`mcp.json`、`assets/` 与 `packaging/`。源码迁移同步更新 Setuptools、pytest、构建输入、打包脚本和引用源码位置的检查。签名制品内 Python 路径继续是 `runtime/python/Lib/site-packages/rhino_mcp/`。市场视图由既有签名发布流程生成。 [上游源码树][upstream]

### 已确认：在 Rhino 设置中运行四条上游命令

在现有「Rhino 设置」弹窗中加入插件声明的「原生命令」区。用户在前端输入或选填 `mcpstart`、`mcpstop`、`mcpversion`、`mcptest`，原始命令参数及 Rhino 写出的提示、逐项 PASS／FAIL、汇总和错误在弹窗的输出区域展示，保留顺序、文字和换行。前端仅提供通用命令表单和输出区域，命令清单、参数、执行和回执归 Rhino 插件。执行结果不会进入插件设置草稿，也不依赖点「保存」。

已确认采用同一弹窗内的「连接」和「原生命令」标签页。连接页突出当前实例及文档，其他实例用可展开列表展示。原生命令页上方显示操作目标，随后是命令输入、运行按钮和命令快捷填充，下方单独展示原始输出。该页底部使用「关闭」，插件设置的保存仍走原设置表单。复用现有插件详情路由、弹窗、标签及表单组件，数据和动作由 Rhino 插件声明。

| 命令 | 保留的上游语义 |
| --- | --- |
| `mcpstart` | 可选 `Port`，`0` 代表自动。复用上游控制器的启动、指定端口冲突、默认端口查找和已启动提示。 |
| `mcpstop` | 停止选定 Rhino 实例的 Bridge 并关闭连接，保留停止成功或尚未运行的原始输出。 |
| `mcpversion` | 从 Rhino 进程中实际加载的原生程序集读取版本，保留原始输出格式。 |
| `mcptest` | 移植两套上游测试原程序及 `Visual`、`Grasshopper`、`Delay` 选项及默认值。运行在明确指定的 Rhino／GH 测试文档，保留进度、分项结果和统计。Native 自测证据与真实市场版全部 75 项 MCP 工具验收分别记录。 |

移植上游四个命令的参数与具体操作，将解析和 handler 复用在 `plugins/rhino/native/Commands/` 与现有 Bridge Controller，复用 `native/Functions/TestAllFunctions.cs`、`TestGrasshopperFunctions.cs` 的上游用例与输出。插件通过现有管理面声明四项操作，由 Agent Server 校验签名包、目标实例、允许的命令与参数。启动、停止后的操作回执走与被启停工程监听口分离的本地受管控制通道，Bridge 停止时仍可由已加载的 Native 插件处理启动与版本请求。保留原生命令行为和输出，操作与显示入口使用本方设置弹窗。 [上游命令源文件][native-command-sources]

验收从现有插件页打开设置弹窗，用 Tauri MCP 依次触发四个命令并核对输出。用 agent-desktop 在真实 Rhino／Grasshopper 中核实端口、停止后状态、加载版本、自测所用的测试文档与结果。确认后逐项同步到本 Spec，未确认项目继续保留在讨论范围。

### 已确认：上游工程场景回归与独立评估

将固定上游 `experiments/` 中的任务定义、参考夹具和独立评估器按相对目录移植到 `plugins/rhino/experiments/`。优先复用原始任务文字、RhinoCommon 测量代码、通过阈值及正反例，记录上游文件来源和提交。由 `plugins/rhino/connector/tests/live/` 接入 Windows 的 OpenDesign 验收。两边适配集中在启动方式、模型任务入口、夹具路径、制品与现场版本确认以及证据归档。此套件属于插件源码仓库的开发和验收工具。

用 GPT-6 Luna 通过 OpenDesign 执行任务，Rhino 与 Grasshopper 使用隔离的测试文档。覆盖建模、现有模型编辑、截面、三维几何、视口和 Grasshopper 场景。将每个任务的保存后 `.3dm` 或 Grasshopper 结果交给独立评估器，通过 RhinoCommon、GH 结果或原生测量取得证据。记录任务与夹具身份、评估器源文件摘要、包版本及实际 Bridge build、模型版本、工具调用、截图、测量和通过结果。复用上游正反例核验评估器能区分符合和不符合要求的模型。

工程场景回归检验多工具组合后的实际后条件。`mcptest` 继续验证原生处理器，75 项工具的市场版实机验收逐项保留。 [上游任务][upstream-experiment-tasks] · [上游评估流程][upstream-experiment-validation]

### 已确认：候选修复与基线对照

沿用固定上游的 `experiments/repair.py` 与 `experiments/harness/repairs/`，按原相对路径移植到 `plugins/rhino/experiments/`。以失败用例、固定基线提交、允许修改的源码文件及验收要求作为输入。在独立检出生成候选补丁，保留上游修改范围检查、输入输出记录和人工审阅环节。文件范围检查用于避免越界变更，独立测试环境和现有权限边界负责执行隔离。适配集中在本方 `connector/`、`native/` 路径与 Windows Rhino 测试入口。

审阅候选后，用已确认的独立评估器对照基线、候选和还原后的基线。三次使用同一任务、夹具和判定口径，单列修复项、回归和未满足项目。保留上游已知基线缺陷预登记和原通过项保全规则。候选流程以可审阅补丁和验证证据作为产出，经既有人工审阅、构建和签名市场流程决定是否交付，作为插件源码仓库的开发工具。验收至少使用一个已复现缺陷，核对越界修改被拒、候选修复有效、原通过项保持，以及基线还原后结果一致。 [上游有界修复流程][upstream-bounded-repair]

### 已确认：暂缓接入新增能力构建流程

上游 `experiments/capability.py` 与 `experiments/capability_mcp.py` 用于生成全新命令的候选补丁。本轮暂缓移植这套开发流程。市场新版仍交付并逐项实机验收上游已有的 75 项工具，包含 OpenDesign 当前缺少的工具。已有能力的候选修复与基线对照按上一节执行。 [上游新增能力构建流程][upstream-capability-builder]

### 已确认：Agent 按多步骤编辑划分撤销组

沿用上游的工具方式。Agent 在一次需要作为整体撤销的多步骤编辑前调用 `begin_undo_group`，在这次编辑结束时调用 `end_undo_group`。由 Agent 按编辑任务划定边界，OpenDesign 聊天轮次不自动开组。Connector 转发上游工具参数与调用身份，Native Bridge 在活动 Rhino 文档中管理 Undo 记录。工作流提示说明，同一文档在组打开期间的手工编辑也可能计入该记录。 [上游撤销组说明][changelog]

用 GPT-6 Luna 从 OpenDesign 发起一次多步骤编辑，记录 Agent 开组、至少两次写入和收组的调用顺序。通过 agent-desktop 在 Rhino 核对撤销记录，一次 Undo 撤回整组，再用 Redo 恢复，并核对组外编辑保留独立撤销记录。

强制收组沿用上游原生实现。其他调用方常规收组会被拒绝，传入 `end_undo_group(force=true)` 可以关闭该组，返回 `end_reason: "forced"`。已完成的编辑留在文档中。工具沿用 OpenDesign 现有权限和审批流程，原调用方是否离线由调用者根据上游提示判断。验收对照这两种调用的返回和 Rhino 撤销记录。 [上游收组源码][upstream-undo-group-end]

### 状态、回执和并发

1. **多会话沿用上游实现。** Connector 与 Native 移植固定提交的连接、会话标识、派发、回传和断线处理。上游 Native 为每条客户端连接启动独立处理线程，Connector 通过发送锁串行处理同一连接的请求。沿用 OpenDesign 已有会话认证和实例绑定，两个真实聊天连接同一 Rhino 实例时，以固定上游实测行为对照请求、结果、断线和重连。 [上游 Native 连接处理][upstream-multi-session-native] · [上游 Connector 发送锁][upstream-multi-session-connector]
2. **撤销组与多实例由 Rhino 持有。** 文档身份、组 owner、组状态和终态回执在 Native。Connector 传递已认证逻辑调用方的身份。派发绑定当前已连接的 Rhino 进程与文档。若连接目标或活动文档改变，原调用须重新核验身份，避免把排队操作写到别处。
3. **错误与图像沿现有协议。** 工具错误、校验模式、返回结构和图像内容以上游源码为准，由现有 OpenDesign MCP 显示层承接。用户项目原始路径沿用现有 OpenDesign 边界。上游快照的文档路径和状态窗的客户端工作目录由受控本地诊断展示适当的安全表示。
4. **保留现有所有权。** Agent Server 管包安装、市场、能力发现、审批及 Thread MCP 会话。Tauri/Core 沿现有窄 IPC 和生命周期职责。Desktop 沿现有入口展示市场操作、诊断、工具状态和结果。用现有签名包的安装、启用和诊断流程管理 Bridge，Native 组件继续执行 Rhino 进程内的操作。Connector 与 Rhino Bridge 管软件接口和错误。无跨 deployable import。仅在包 API 不足以表达真实功能时，提出最窄的主程序变更并同步长期架构。

### 来源、授权与兼容

上游许可证为 MIT，署名为 Jingcheng Chen。移植时在源码和随签名制品分发的 notices 保留适用条款与版权声明，记录固定 SHA、导入路径，入制品 inventory/SBOM，并核对 RhinoScript 静态文档、图片、模型及第三方组件的许可来源。当前 source/release hygiene 对上游标识和手工启动包装有防回归约束，应允许正确的 attribution 文件，同时维持对未声明 launcher 和旧运行包的限制。[上游许可证][license] · [本方打包检查][hygiene]

同名工具以固定上游合同与实现为准，Connector 与 Native 成对更新。保留已安装插件的偏好和现有运行授权机制。接口或风险语义变化时，按现有机制重新确认运行身份与审批，旧 Run 的过期授权不能作用到新合同。Windows 双目标先做兼容 spike。依赖 .NET 8/Rhino 新 API 的 handler 单列并按兼容矩阵验证。

## 本轮改动目录图

以下列出各职责在两个仓库中的现有入口和计划落点。标为「新增」或「迁移」的是目标路径。测试按现有归属列出，具体用例文件与实现对应。全局子智能体默认值与对应应用配置入口暂缓。

### OpenDesign 主仓

~~~text
OpenDesign/
├─ apps/
│  ├─ backend/agent-server/
│  │  ├─ pyproject.toml、uv.lock                  深入联调后锁定 Deep Agents 与兼容依赖
│  │  ├─ langgraph.json                         注册通用插件子图与内置知识库子图
│  │  ├─ app/
│  │  │  ├─ agent/
│  │  │  │  ├─ agent.py                         主图与逻辑 Run 入口
│  │  │  │  ├─ params/
│  │  │  │  │  ├─ assembly.py                    异步角色装配
│  │  │  │  │  ├─ model/                        复用模型目录与模型解析
│  │  │  │  │  ├─ middleware/task_sessions.py   现有任务呈现与历史读取接缝
│  │  │  │  │  └─ subagents/
│  │  │  │  │     ├─ factory.py                 本版内置与插件异步角色装配
│  │  │  │  │     └─ knowledge_researcher/       内置图迁移，复用检索、引用和证据
│  │  │  │  └─ plugin_runtime/
│  │  │  │     ├─ package/installed.py            已安装包签名与角色声明读取
│  │  │  │     ├─ configuration/                 插件角色启停及插件设置
│  │  │  │     ├─ run_scope.py                   主会话角色、工具和授权快照
│  │  │  │     └─ subagents/                     新增，角色定义、准入、任务关联和生命周期
│  │  │  │        └─ graph.py                    新增，通用插件子图导出入口
│  │  │  ├─ control_api/plugin_management/      通用插件详情、启停、设置与诊断动作
│  │  │  └─ security/auth.py                     父子 Thread 的授权与项目归属
│  │  ├─ tests/agent/、tests/integration/        合同、运行、审批、回执和重启测试
│  │  └─ docs/architecture.md                   实施后同步 Agent Server 运行边界
│  └─ desktop/
│     ├─ src/
│     │  ├─ app/(chat)/                         主会话布局与现有 @sidepanel 插槽
│     │  ├─ components/
│     │  │  ├─ MyAssistant.tsx                   复用现有 assistant-ui Runtime 装配
│     │  │  ├─ assistant-ui/elements/            Thread、Composer、@选择、任务与工具组、审批卡
│     │  │  ├─ chat/                            chat-header、task-presentation、活动与审批呈现
│     │  │  │  └─ sidepanel/                    通用胶囊标签和只读子会话
│     │  │  └─ plugins/plugins/
│     │  │     ├─ plugin-detail.tsx              技能下方接入通用子智能体区
│     │  │     ├─ plugin-subagents-panel.tsx     新增，通用角色列表、详情与开关
│     │  │     └─ plugin-configuration-panel.tsx  沿用弹窗，承载插件声明的状态、动作与输出
│     │  └─ lib/agent-server/、lib/plugins/       官方 SDK 接缝与公共合同消费
│     ├─ tests/e2e/                             子会话、知识库、审批与 Rhino Tauri 验收
│     └─ docs/                                  实施后同步 Desktop 运行说明
├─ .github/workflows/build-rhino-plugin.yml       复用现有主仓 Rhino 构建入口
└─ docs/architecture/plugin-delivery.md          实施后同步通用插件交付约定
~~~

`assistant-ui/elements/` 中的重点入口为 `thread.aui.tsx`、`composer-trigger-popover.aui.tsx`、`task-card.aui.tsx`、`tool-group.aui.tsx` 和 `approval-card.tsx`。聊天活动与审批分别落在 `chat/run-activity-presentation.tsx` 和 `chat/approval-presentation.tsx`。同一套 UI 服务于内置和插件角色，Rhino 的命令、配置和工程字段由签名插件包提供。

### 独立插件仓

~~~text
opendesign-plugins/
├─ plugins/rhino/
│  ├─ plugin.json、mcp.json                      包声明、连接器入口、角色和设置／动作声明
│  ├─ agents/                                   新增，逐份移植上游角色
│  │  ├─ rhino-inspector.md                      检查，13 项工具
│  │  ├─ rhino-modeler.md                        Rhino 建模，38 项工具
│  │  └─ grasshopper-builder.md                  Grasshopper 构图，33 项工具
│  ├─ skills/
│  │  ├─ rhino-modeling-guide/SKILL.md           新增，建模指南入口
│  │  ├─ rhino-scene/SKILL.md                    新增，场景速览
│  │  └─ rhino-snapshot/SKILL.md                 新增，视口快照，三项替换旧 rhino-workflow
│  ├─ connector/
│  │  ├─ pyproject.toml、uv.lock                 连接器构建和锁定依赖
│  │  ├─ scripts/、packaging/                    构建、打包、诊断与实机验收入口
│  │  ├─ src/rhino_mcp/                         迁移，现位于 connector/rhino_mcp/
│  │  │  ├─ server.py、setup.py                  工具注册、运行设置、诊断和原生命令适配
│  │  │  ├─ bridge.py、stdio_bridge.py           连接、会话和上游结果行为
│  │  │  ├─ tools/                             Rhino／Grasshopper 工具
│  │  │  └─ guidance.py、guides/、prompts/、static/  上游指南、MCP 提示和静态资源
│  │  └─ tests/                                连接器、合同、发布与 live 实机用例
│  ├─ native/
│  │  ├─ BridgeController.cs、RhinoMcpBridge.csproj  原生 Bridge 与 Windows 构建
│  │  ├─ WindowTitleTag.cs                         移植上游 Windows 窗口标题端口标记
│  │  ├─ Commands/                             新增，原生命令移植与入口
│  │  ├─ Functions/、Serializers/                工程处理器、回执与序列化
│  │  ├─ package/manifest.yml                   Rhino Yak 包声明
│  │  └─ tests/                                原生合同、撤销组、多会话和回执测试
│  ├─ contracts/
│  │  ├─ protocol.json                         权威协议合同
│  │  └─ commands/、responses/、common/          命令输入、结果和共用定义
│  ├─ experiments/                             新增，按上游相对路径移植已确认的回归内容
│  │  ├─ tasks/、visual_tasks/、assets/          任务和参考夹具
│  │  ├─ evaluator.py、evaluate.cs              独立评估入口及测量
│  │  └─ repair.py、harness/repairs/             已确认的候选修复与基线对照
│  ├─ assets/、packaging/                        插件界面资产、发布输入与归属声明
│  └─ README.md                                 包来源、Windows 运行与验证
├─ scripts/                                    复用包构建、签名和市场生成器
├─ tests/                                      插件仓包与市场消费验证
├─ published/rhino/                             正式发布流程生成的 Rhino 视图
└─ .github/workflows/release-plugin.yml          复用自家市场签名发行入口
~~~

上游指南、回执和诊断章节引用的 `connector/rhino_mcp/` 是迁移前源码位置，实施统一落入 `connector/src/rhino_mcp/`。工程评估与候选修复留在插件源码仓。市场签名输出由现有生成流程产生。当前设计通过 Desktop、Agent Server 和插件包完成，Tauri Core 与独立 Business API 未分配本轮实现变更。交互样稿沿用已保存的本地预览网址。

## Windows 市场发布与实机验收

候选预验收和正式市场更新后的实机验收统一在 OpenDesign 选择 GPT-6 Luna（`openai:gpt-6-luna`）。用该模型通过实际聊天入口逐项调用并验证覆盖表全部 75 个工具，包括 5 个新增工具，并为每项记录独立后条件。验收记录核对实际模型 ID。任何工具漏测、失败或使用其他模型的结果均不得计为该项通过。

1. **源码和合同。** 钉住上游和本方 SHA。生成每项 capability/tool 的上游证据、实现、fixture、应有副作用、正向证据与负向证据映射。逐一比对上游数值、默认值、schema、工具注释和错误结果，重复生成本方 MCP preview、native contract、capability digest 和包元数据。运行插件仓库单测、Connector 契约与集成测试、真实 native test project、打包、签名库存、双构建和 Host 消费测试。受影响的主程序 owner 单独按 [测试手册](../../development/testing.md) 验证。
2. **稳定候选预验收。** 选定高于已发布、现有候选和安装版本的可用版本号。生成新的 immutable portable ZIP/Yak、签名 receipt、SBOM、工具清单和兼容矩阵。以现有官方工作流从隔离环境验证候选解包、签名身份、原生包检查及旧版迁移。由开发侧认证候选路径跑实机全量，再按正式发布授权提升同一份候选制品。
3. **自有市场发行与更新。** 发布经确认的资产，匿名回取并核对摘要与签名，用已保护的发行工作流签名并用正式市场生成器发布新的 Stable 快照。当前发行工作流 `release-plugin.yml` 提供 `build`、`sign-draft` 和 `sign-market-update`，发布资产、更新签名市场视图属于独立提升动作。更新回归覆盖取消／恢复、重启，以及旧版仍可用时的已授权版本切换。更新故障依现有恢复轨迹核对旧组件。本地按旧版安装过渡和服务端复原属于两种机制。正式市场修复沿递增签名快照，避免硬降信任序号。 [发行说明][release-process]
4. **Tauri MCP 走用户入口。** 连接真实 Windows OpenDesign 测试构建，从插件页刷新自家市场，经「发现 → Rhino → 更新到最新版本」更新旧签名版本，核对市场推荐项、包版本和启用状态。按正常流程重新加载 Bridge。通过实际聊天入口逐项发起工具，完成适用的审批，记录工具名、参数、调用标识、结果、界面错误与图片。测试操作使用独立 Windows 测试配置和自有 Rhino／Grasshopper 文档。
5. **agent-desktop 独立核对。** 在同一 Windows Rhino／Grasshopper 实例观察活动文档、命令状态、对象及图层、选中项、视角、撤销记录、组件、连线、求解值和错误。每项工具至少留一条成功证据。写入操作核对预期副作用，只读操作核对读回值和状态保持。对界面无法直接读出的精确数值，保留可复核的原生读数和工程对照证据。
6. **逐项检验工具边界。** 在 75 项工具验收中，依据上游合同核对适用的默认值、失败返回和工程结果，包括撤销组、截图后相机恢复、非法选项、找不到对象和版本不匹配。
7. **发布后的判定。** 记录市场签名快照、安装包摘要、实际 Bridge build、Windows／Rhino／GH 版本、夹具、输入、预期、实际结果及证据。候选预验收和正式市场更新后的验收分别记录。覆盖表 75 项均需有实机结果，未覆盖或失败项目列明入口与原因。历史记录中 C#、Python 和任意 Rhino 命令此前未做正向验收，本轮补测。 [Rhino Tauri checklist](../../../apps/desktop/tests/e2e/rhino-plugin-tauri-checklist.md)

可复用的验证入口以 [Connector README][checks] 为准。以下命令列入实施阶段的预验收。

~~~powershell
# opendesign-plugins 根
python -B -m unittest discover -s tests -v

# plugins/rhino/connector
uv sync --frozen --extra test
uv run --frozen --extra test python -m pytest -q

# plugins/rhino
dotnet build native/RhinoMcpBridge.csproj -c Release -p:RestoreLockedMode=true
dotnet test native/tests/RhinoMcpBridge.Tests.csproj -c Release -p:RestoreLockedMode=true
~~~

固定管道的 native 测试与真实 Rhino、OpenDesign 的联调使用分开的时段或环境。验收阶段用 dev Tauri 的本机 MCP Bridge 执行界面流程，用 agent-desktop 操作真实 Rhino 与 Grasshopper。正式制品另外通过普通安装环境核验。保留的旧版混合审批 BOX 审计仅可作为一条回归夹具。

[upstream]: https://github.com/jingcheng-chen/rhinomcp/tree/3c192bd8c800360f9fbce70d921d9d94bc7dc77f
[changelog]: https://github.com/jingcheng-chen/rhinomcp/blob/3c192bd8c800360f9fbce70d921d9d94bc7dc77f/CHANGELOG.md
[tools]: https://github.com/jingcheng-chen/rhinomcp/tree/3c192bd8c800360f9fbce70d921d9d94bc7dc77f/server/src/rhinomcp/tools
[contracts]: https://github.com/jingcheng-chen/rhinomcp/tree/3c192bd8c800360f9fbce70d921d9d94bc7dc77f/contracts
[readme]: https://github.com/jingcheng-chen/rhinomcp/blob/3c192bd8c800360f9fbce70d921d9d94bc7dc77f/README.md
[license]: https://github.com/jingcheng-chen/rhinomcp/blob/3c192bd8c800360f9fbce70d921d9d94bc7dc77f/LICENSE
[ours]: https://github.com/XIAOYUGAN666/opendesign-plugins/tree/64da002a58f275954de5f775d98bbf71071163f0/plugins/rhino
[registration]: https://github.com/XIAOYUGAN666/opendesign-plugins/blob/64da002a58f275954de5f775d98bbf71071163f0/plugins/rhino/connector/rhino_mcp/server.py#L632
[hygiene]: https://github.com/XIAOYUGAN666/opendesign-plugins/blob/64da002a58f275954de5f775d98bbf71071163f0/plugins/rhino/connector/tests/contracts/test_source_hygiene.py#L72
[stable]: https://github.com/XIAOYUGAN666/opendesign-plugins/releases/tag/plugin-rhino-v0.1.21
[release-process]: https://github.com/XIAOYUGAN666/opendesign-plugins/blob/64da002a58f275954de5f775d98bbf71071163f0/docs/releasing.md
[checks]: https://github.com/XIAOYUGAN666/opendesign-plugins/blob/64da002a58f275954de5f775d98bbf71071163f0/plugins/rhino/connector/README.md
[guidance]: https://github.com/jingcheng-chen/rhinomcp/blob/3c192bd8c800360f9fbce70d921d9d94bc7dc77f/server/src/rhinomcp/guidance.py
[guidance-prompts]: https://github.com/jingcheng-chen/rhinomcp/blob/3c192bd8c800360f9fbce70d921d9d94bc7dc77f/server/src/rhinomcp/prompts/assert_general_strategy.py
[scene]: https://github.com/jingcheng-chen/rhinomcp/blob/3c192bd8c800360f9fbce70d921d9d94bc7dc77f/cc-plugin/commands/scene.md
[snapshot]: https://github.com/jingcheng-chen/rhinomcp/blob/3c192bd8c800360f9fbce70d921d9d94bc7dc77f/cc-plugin/commands/snapshot.md
[claude-plugin]: https://code.claude.com/docs/en/plugins-reference#path-only-fields
[claude-agents]: https://code.claude.com/docs/en/sub-agents#invoke-subagents-explicitly
[codex-agents]: https://learn.chatgpt.com/docs/agent-configuration/subagents#custom-agent-file-schema
[codex-manage-subagents]: https://learn.chatgpt.com/docs/agent-configuration/subagents#managing-subagents
[codex-role-loader]: https://github.com/openai/codex/blob/5f645d732cc2905c0d7e02a5d1683631fe8a02e7/codex-rs/agent-roles/src/loader.rs#L23
[codex-plugin-manifest]: https://github.com/openai/codex/blob/5f645d732cc2905c0d7e02a5d1683631fe8a02e7/codex-rs/core-plugins/src/manifest.rs#L50
[codex-role-overrides]: https://github.com/openai/codex/blob/5f645d732cc2905c0d7e02a5d1683631fe8a02e7/codex-rs/core/src/agent/role.rs#L48
[deep-async]: https://docs.langchain.com/oss/python/deepagents/async-subagents#compare-sync-and-async-subagents
[deep-notify-parent]: https://docs.langchain.com/oss/python/deepagents/async-subagents#deliver-results-through-your-app
[codex-passive-result]: https://github.com/openai/codex/blob/5f645d732cc2905c0d7e02a5d1683631fe8a02e7/codex-rs/core/src/agent/control.rs#L536-L556
[assistant-ui-thread]: https://www.assistant-ui.com/docs/api-reference/primitives/thread
[langgraph-join-stream]: https://docs.langchain.com/langsmith/streaming#join-and-stream
[langgraph-resume]: https://docs.langchain.com/oss/python/langgraph/interrupts#resuming-interrupts
[langgraph-hitl-decisions]: https://docs.langchain.com/oss/python/langchain/human-in-the-loop#pause-once-per-tool-call
[rhino-inspector]: https://github.com/jingcheng-chen/rhinomcp/blob/3c192bd8c800360f9fbce70d921d9d94bc7dc77f/cc-plugin/agents/rhino-inspector.md
[upstream-rhino-agents]: https://github.com/jingcheng-chen/rhinomcp/tree/3c192bd8c800360f9fbce70d921d9d94bc7dc77f/cc-plugin/agents
[rhino-modeler]: https://github.com/jingcheng-chen/rhinomcp/blob/3c192bd8c800360f9fbce70d921d9d94bc7dc77f/cc-plugin/agents/rhino-modeler.md
[grasshopper-builder]: https://github.com/jingcheng-chen/rhinomcp/blob/3c192bd8c800360f9fbce70d921d9d94bc7dc77f/cc-plugin/agents/grasshopper-builder.md
[codex-spawn]: https://github.com/openai/codex/blob/5f645d732cc2905c0d7e02a5d1683631fe8a02e7/codex-rs/core/src/tools/handlers/multi_agents/spawn.rs#L224
[codex-wait]: https://github.com/openai/codex/blob/5f645d732cc2905c0d7e02a5d1683631fe8a02e7/codex-rs/core/src/tools/handlers/multi_agents_v2/wait.rs#L54
[codex-close-agent]: https://github.com/openai/codex/blob/5f645d732cc2905c0d7e02a5d1683631fe8a02e7/codex-rs/core/src/tools/handlers/multi_agents/close_agent.rs#L32
[codex-resume-agent]: https://github.com/openai/codex/blob/5f645d732cc2905c0d7e02a5d1683631fe8a02e7/codex-rs/core/src/tools/handlers/multi_agents/resume_agent.rs#L33
[codex-default-depth]: https://github.com/openai/codex/blob/5f645d732cc2905c0d7e02a5d1683631fe8a02e7/codex-rs/core/src/config/mod.rs#L289
[codex-default-concurrency]: https://github.com/openai/codex/blob/5f645d732cc2905c0d7e02a5d1683631fe8a02e7/codex-rs/core/src/config/mod.rs#L280
[codex-residency-capacity]: https://github.com/openai/codex/blob/5f645d732cc2905c0d7e02a5d1683631fe8a02e7/codex-rs/core/src/agent/control/residency.rs#L203-L225
[codex-fork-turns]: https://github.com/openai/codex/blob/5f645d732cc2905c0d7e02a5d1683631fe8a02e7/codex-rs/core/src/tools/handlers/multi_agents_v2/spawn.rs#L214-L237
[codex-task-name]: https://github.com/openai/codex/blob/5f645d732cc2905c0d7e02a5d1683631fe8a02e7/codex-rs/core/src/tools/handlers/multi_agents_v2/spawn.rs#L201-L211
[codex-directed-message]: https://github.com/openai/codex/blob/5f645d732cc2905c0d7e02a5d1683631fe8a02e7/codex-rs/core/src/tools/handlers/multi_agents_v2/send_message.rs#L44
[langgraph-thread-metadata]: https://docs.langchain.com/langsmith/use-threads#filter-by-metadata
[codex-spawn-depth]: https://github.com/openai/codex/blob/5f645d732cc2905c0d7e02a5d1683631fe8a02e7/codex-rs/core/src/tools/handlers/multi_agents/spawn.rs#L78
[runtime-settings]: https://github.com/jingcheng-chen/rhinomcp/blob/3c192bd8c800360f9fbce70d921d9d94bc7dc77f/README.md#configuration
[perception-settings]: https://github.com/jingcheng-chen/rhinomcp/blob/3c192bd8c800360f9fbce70d921d9d94bc7dc77f/server/src/rhinomcp/server.py#L23-L71
[instance-status]: https://github.com/jingcheng-chen/rhinomcp/blob/3c192bd8c800360f9fbce70d921d9d94bc7dc77f/plugin/InstanceStatusFile.cs
[instance-status-command]: https://github.com/jingcheng-chen/rhinomcp/blob/3c192bd8c800360f9fbce70d921d9d94bc7dc77f/plugin/Commands/MCPStatusCommand.cs
[instance-refresh]: https://github.com/jingcheng-chen/rhinomcp/blob/3c192bd8c800360f9fbce70d921d9d94bc7dc77f/tray/Program.cs#L57
[instance-directory]: https://github.com/jingcheng-chen/rhinomcp/blob/3c192bd8c800360f9fbce70d921d9d94bc7dc77f/tray/Instances.cs
[instance-focus]: https://github.com/jingcheng-chen/rhinomcp/blob/3c192bd8c800360f9fbce70d921d9d94bc7dc77f/tray/StatusPopup.cs#L444-L458
[upstream-multi-instance]: https://github.com/jingcheng-chen/rhinomcp/blob/3c192bd8c800360f9fbce70d921d9d94bc7dc77f/README.md#L211-L229
[upstream-port-controller]: https://github.com/jingcheng-chen/rhinomcp/blob/3c192bd8c800360f9fbce70d921d9d94bc7dc77f/plugin/RhinoMCPServerController.cs#L32
[upstream-window-title]: https://github.com/jingcheng-chen/rhinomcp/blob/3c192bd8c800360f9fbce70d921d9d94bc7dc77f/plugin/WindowTitleTag.cs
[native-command-sources]: https://github.com/jingcheng-chen/rhinomcp/tree/3c192bd8c800360f9fbce70d921d9d94bc7dc77f/plugin/Commands
[upstream-experiment-tasks]: https://github.com/jingcheng-chen/rhinomcp/tree/3c192bd8c800360f9fbce70d921d9d94bc7dc77f/experiments/tasks
[upstream-experiment-validation]: https://github.com/jingcheng-chen/rhinomcp/blob/3c192bd8c800360f9fbce70d921d9d94bc7dc77f/experiments/README.md#evaluator-validation
[upstream-bounded-repair]: https://github.com/jingcheng-chen/rhinomcp/blob/3c192bd8c800360f9fbce70d921d9d94bc7dc77f/experiments/harness/README.md#dispatch-a-new-bounded-repair
[upstream-capability-builder]: https://github.com/jingcheng-chen/rhinomcp/blob/3c192bd8c800360f9fbce70d921d9d94bc7dc77f/experiments/CAPABILITY_BUILDER.md
[upstream-undo-group-end]: https://github.com/jingcheng-chen/rhinomcp/blob/3c192bd8c800360f9fbce70d921d9d94bc7dc77f/plugin/Functions/UndoGroups.cs#L166-L199
[upstream-multi-session-native]: https://github.com/jingcheng-chen/rhinomcp/blob/3c192bd8c800360f9fbce70d921d9d94bc7dc77f/plugin/RhinoMCPServer.cs#L184-L206
[upstream-multi-session-connector]: https://github.com/jingcheng-chen/rhinomcp/blob/3c192bd8c800360f9fbce70d921d9d94bc7dc77f/server/src/rhinomcp/server.py#L445-L453
