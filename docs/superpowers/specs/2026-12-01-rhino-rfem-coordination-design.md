# OpenDesign Spec · Rhino 参数化建模与建筑模型验收

2026-12-01 · 评审稿 · 本阶段验收 Rhino，后续完善 RFEM Skill

## 1. 应用场景与能力边界

Rhino 插件的「参数化建模」Skill 适用于在 Rhino 中新建模型和将已有模型参数化重建。**从零开始建模时，在生成第一批模型几何之前就整理单位、基准、可编辑参数、对象组织和交付范围。** 用户可从一句需求、草图、尺寸、图纸、设计说明或已有参考资料开始，后续逐步补充设计。两条路线使用同一套可编辑、可重建、可核对的建模方法。

建筑模型采用这套方法，并按第 4.3 节组织空间、构造与建筑表达。建筑—结构联动使用 OpenDesign 自己的 Rhino 和 RFEM 连接器。需要联动时，从 Rhino 构件生成分析表示，后续把确认的 RFEM 改动应用到相应 GH 参数，再生成 Rhino 对象。

| 插件 | 可独立使用的能力 | 在本场景中的用法 |
| --- | --- | --- |
| `rhino` | Rhino/GH 参数化建模、构件信息与几何核对、实体修改 | 当用户需要结构分析或后续回写时，生成或补录构件身份、节点、分析表示、实体参数和建筑几何约束 |
| `dlubal-rfem` | RFEM 结构建模、修改现有分析模型、求解、验算和结果读取 | 接收带有结构信息的输入，核对模型和对应关系，并输出可供后续编辑使用的优化差异 |
| OpenDesign 主智能体 | 理解用户任务、读取 Skill、委派并核对执行结果 | 「参数化建模」在主会话指导派遣。现有 `rhino-modeler` 和 `grasshopper-builder` 分别完成 Rhino 文档和 GH 定义的工作，主智能体根据回执衔接两者。跨软件联动再按任务组合插件。 |

每个 Skill 由自身软件插件维护、独立选用，本阶段设计和验收 Rhino Skill。模型采用与任务相称的参数化粒度，简单零件和复杂建筑共享建模方法。模型查看、截图和测量可直接使用现有工具。构件身份用于追溯建模输出，分析表示只为需要联动的结构对象派生。

本阶段验收 Rhino Skill 和两套标准参数化模型。云桂亭检验已有模型重建，按用户确认的范围转换整个建筑的可见构造。木结构凉亭检验收到一般建模需求后从零开始创建新模型。两者交付新的 `.3dm`、配套 `.gh` 与构件对应和校核记录，以保存重开和改参后的实际几何回读为证据。完成后再进入 RFEM Skill 的建模、分析和回写验证。

## 2. 官方能力与当前代码

### 官方接口所支持的能力

| 证据 | 对本设计的约束 |
| --- | --- |
| McNeel Rhino 对象属性支持键值 User Text，复制、修剪等操作可保留属性 | 对象存公开构件标识用于定位。复制、导入和拆分后必须核查身份，文档保存的工程身份独立于 Rhino 对象 GUID。 |
| RhinoCommon 支持替换几何、修改属性、Undo record 和插件文档数据读写 | 通过 Rhino 原生对象表修改托管实体。模型清单、参数来源和绑定随 `.3dm` 保存，保存重开、撤销与恢复单列验收。 |
| Rhino 原生支持图层、块、引用模型、材质、剖切、布局与标注 | 建筑表达需要同时考虑三维构造、二维图纸和数据。模型变更后核对受影响的图面和表格；原生功能与连接器自动化分别验证。 |
| buildingSMART IFC 按空间、实体、构件关系和专业系统组织工程信息 | 借用其分类检查建筑范围是否遗漏。模型交付沿用 Rhino 文件和项目约定的资料。 |
| RFEM 的 Node、Line、Member、Surface、Opening、Thickness 等有官方对象定义。Dlubal API 提供按模型读取、创建、更新、删除、保存的方法 | RFEM 适配器显式指定模型。对 SDK 绑定版本真实验证字段、默认值、部分写入、引用重排和保存后的读回，不能从批量 API 推断原子性。 |
| RFEM 支持截面分布、杆件旋转、端部铰、偏心、面厚度与正交异性，杆件号可重排 | 结构拓扑、参考线、构件断面轴和实际实体的放置规则分别建模，RFEM 编号只作本模型对象定位。 |
| RFEM Timber Design 提供构件验算利用率及标准截面简化优化 | 候选可能只用于验算，沿用原分析内力。用实际分析截面、候选来源、控制工况、位置与验算类型描述其状态。 |

McNeel 官方资料 [SetUserText](https://docs.mcneel.com/rhino/8/help/en-us/commands/setusertext.htm) · [ObjectTable](https://developer.rhino3d.com/api/rhinocommon/type/rhino.docobjects.tables.objecttable/) · [RhinoDoc](https://developer.rhino3d.com/api/rhinocommon/type/rhino.rhinodoc/) · [Plugin User Data](https://developer.rhino3d.com/en/guides/rhinocommon/plugin-user-data/)

模型组织与表达依据 [Rhino 模型组织与绘图](https://docs.mcneel.com/rhino/8/help/en-us/information/welcome_to_rhinoceros.htm) · [剖切与图面](https://docs.mcneel.com/rhino/8/help/en-us/toolbarmap/sections_toolbar.htm) · [布局与标注](https://docs.mcneel.com/rhino/8/help/en-us/commands/layout.htm) · [buildingSMART IFC 对象分类](https://standards.buildingsmart.org/IFC/RELEASE/IFC4_3/HTML/annex-b1.html)

Dlubal 官方资料 [RFEM 结构对象](https://apidocs.dlubal.com/source/rst_objects/rfem/structure_core.html) · [对象读取](https://apidocs.dlubal.com/source/rst_methods/rfem/get_object_list.html) · [对象创建](https://apidocs.dlubal.com/source/rst_methods/rfem/create_object_list.html) · [对象更新](https://apidocs.dlubal.com/source/rst_methods/rfem/update_object_list.html) · [对象删除](https://apidocs.dlubal.com/source/rst_methods/rfem/delete_object_list.html) · [模型保存](https://apidocs.dlubal.com/source/rst_methods/rfem/save_model.html) · [模型主数据](https://apidocs.dlubal.com/source/rst_objects/rfem/base_data.html) · [Member](https://apidocs.dlubal.com/source/rst_objects/rfem/structure_core/member.html)

RFEM 工程建模资料 [截面和局部轴](https://www.dlubal.com/en/downloads-and-information/documents/online-manuals/rfem-6/004142) · [铰](https://www.dlubal.com/en/downloads-and-information/documents/online-manuals/rfem-6/000051) · [偏心](https://www.dlubal.com/en/downloads-and-information/documents/online-manuals/rfem-6/000052) · [厚度](https://www.dlubal.com/en/downloads-and-information/documents/online-manuals/rfem-6/000036) · [模型检查](https://www.dlubal.com/en/downloads-and-information/documents/online-manuals/rfem-6/000437) · [重编号](https://www.dlubal.com/en/downloads-and-information/documents/online-manuals/rfem-6/003184) · [Timber Design 优化设置](https://www.dlubal.com/en/downloads-and-information/documents/online-manuals/rfem-6-timber-design/000472)

### 仓库现状与实操核对点

主仓基线为 `0e52981b`，独立插件仓基线为 `1deb4f4`。下面的实机结论引自既有验收记录。本次工作读取源码和配置，并核对设计文档。

| 层 | 已有、可复用 | 实操核对点 |
| --- | --- | --- |
| OpenDesign 主程序 | 主图通过现有中间件加载签名 Skill 并具备角色派遣工具。插件子图从签名安装读取角色指令和获准工具范围。 | 验证主智能体读到新版 Skill 后，能把适用指引交给两个签名子角色，并用实际子线程回执衔接工作。新建和重建两个案例都要证明这条路径。 |
| `rhino` 0.1.28 | 现有签名 Rhino Bridge、Python Connector、User Text、对象替换、Undo、GH 图编辑和求解回读；状态页首条记载市场版 75 项实机调用。 | 用这些工具验证构件实体、节点、分析表示和控制条件如何记录与读回。GH 预览和模型对象计数可帮助定位，最终以目标构件回读为准。 |
| `dlubal-rfem` 0.2.4 | `write_rfem_model` 从 10 类白名单对象创建**新模型**，已有明确 model GUID、执行 ID、部分失败保护、连接与结果工具。既有实机记录含 RFEM 6.16 构建及 SDK 2.16.5，目标功能仍按装机版本探测和验证。 | 用既有连接和工具验证模型读回、增量修改、求解与候选证据。结构化结果现有计算状态、杆内力、节点位移、临界荷载因子和钢构件验算比。按实际项目核对其他结果的可读来源，必要时使用工程师已有的 RFEM 结果表。 |

主仓证据 [当前状态](../../status.md) · [原生验收](../../development/testing.md) · [Agent 架构](../../../apps/backend/docs/agent.md) · [RFEM 验收清单](../../../apps/desktop/tests/e2e/dlubal-rfem-plugin-tauri-checklist.md) · [MCP 结构结果与准入](../../../apps/backend/src/agent/plugins/admission/tools.py)

插件源码 [Rhino 目录](https://github.com/XIAOYUGAN666/opendesign-plugins/tree/1deb4f4/plugins/rhino) · [RFEM 写入和计算](https://github.com/XIAOYUGAN666/opendesign-plugins/blob/1deb4f4/plugins/dlubal-rfem/connector/dlubal_mcp/rfem/model_operations.py) · [RFEM 工具与结果边界](https://github.com/XIAOYUGAN666/opendesign-plugins/blob/1deb4f4/plugins/dlubal-rfem/connector/dlubal_mcp/rfem/tools.py) · [执行记录](https://github.com/XIAOYUGAN666/opendesign-plugins/blob/1deb4f4/plugins/dlubal-rfem/connector/dlubal_mcp/rfem/execution.py)

### 现有工具与适用边界

| 操作 | 本地代码可复用的部分 | 使用时要核对什么 |
| --- | --- | --- |
| Rhino 读取、标识与更新实体 | `get_context` 读取模型单位及环境；对象属性工具读写 User Text；`modify_object` 对现有几何应用平移、旋转或缩放。 | RhinoCommon 有底层对象替换接口，当前 MCP `modify_object` 封装的是对原几何变换，不能传任意新 Brep 或截面参数。构件是否能再生取决于原参数来源及实际建模做法。 |
| Grasshopper 参数与 Rhino 实体 | 现有参数工具和 `gh_run_solution` 可编辑并求解定义。`GrasshopperDocument.cs` 的 `has_baked_rhino_objects` 由 Rhino 文档对象数量判断。 | GH 参数变化后的模型验收要按目标构件定位实际 Rhino 对象并核对新尺寸和标识。已有文档对象或 GH 预览只能帮助定位。McNeel 提供带目标文档、对象属性和输出对象 ID 的 Bake 接口，仍要在项目锁定的 Rhino 8/GH 版本实测；原生更新可以复用对象替换与属性读回。 |
| 建筑图面与表达 | 当前签名目录可用图层、`section_profile`、视口图像等工具检查模型和剖切几何。 | `section_profile` 的几何结果和 Rhino 原生的命名剖切、图纸布局、标注是不同的交付。完整出图及改参后图面更新以实际核对为准；按任务记录自动生成、原生操作及待完成项。 |
| 更新既有 RFEM 模型 | `write_rfem_model` 调用 `create_model`。其内部 `update_object` 处理新模型自带的默认对象。已有 `BoundApplication`、执行回执、按 GUID 查询结果和受现有权限管控的脚本入口。 | 既有模型可沿用当前授权路径，按模型 GUID 读取、修改指定对象并回读。Dlubal SDK 的 `get_object_list` 与 `update_object` / `update_object_list` 可支撑这类操作。若实际用例需要稳定结构化交付，再依据实录评估接口封装。 |
| RFEM 求解与对比 | `calculate_rfem_model` 现有；`results.py` 在获取结果前后核对 RFEM 模型输入摘要，`get_rfem_execution` 可按原 ID 查询执行状态。 | 复用现有结果选择与输入关联。木结构优化候选和验算结果按实际软件可读数据或工程师提供的结果表核对。模型检查、求解成功与验算结论分别报告。 |
| 独立交付 Skill | Rhino 打包脚本复制 `skills/` 和 `agents/`。RFEM 当前打包脚本复制 `agents/` 与 `assets/`，现有源码包没有 `skills/` 副本。 | 本阶段核对 Rhino Skill 随其包交付和加载。RFEM 自有 Skill 的打包核对归入后续阶段。 |

Rhino 源码中的 `rhino-modeler` 已有对象读写、测量和属性工具，`grasshopper-builder` 已有 `gh_*` 建图、参数和求解工具。子图用角色正文作为指令；主图才组装 Skill 加载中间件。当前可先用两份角色正文和已有派遣工具实现指引交接，并按实测核对工具权限及角色版本。 [Rhino 角色源码](https://github.com/XIAOYUGAN666/opendesign-plugins/tree/1deb4f4/plugins/rhino/agents) · [主图组装](../../../apps/backend/src/agent/graphs/assembly.py#L75) · [插件子图](../../../apps/backend/src/agent/graphs/plugin_subagent.py#L56)

Rhino [对象属性](https://github.com/XIAOYUGAN666/opendesign-plugins/blob/1deb4f4/plugins/rhino/native/Functions/ObjectAttributes.cs#L45) · [对象替换](https://github.com/XIAOYUGAN666/opendesign-plugins/blob/1deb4f4/plugins/rhino/native/Functions/ModifyObject.cs#L9) · [GH 文档信息](https://github.com/XIAOYUGAN666/opendesign-plugins/blob/1deb4f4/plugins/rhino/native/Functions/GrasshopperDocument.cs#L128) · [GH Bake 接口](https://developer.rhino3d.com/api/grasshopper/html/M_Grasshopper_Kernel_GH_Component_BakeGeometry.htm)

RFEM [显式模型绑定](https://github.com/XIAOYUGAN666/opendesign-plugins/blob/1deb4f4/plugins/dlubal-rfem/connector/dlubal_mcp/rfem/model_binding.py#L45) · [结果输入摘要](https://github.com/XIAOYUGAN666/opendesign-plugins/blob/1deb4f4/plugins/dlubal-rfem/connector/dlubal_mcp/rfem/results.py#L390) · [SDK 更新对象](https://apidocs.dlubal.com/source/rst_methods/rfem/update_object_list.html) · [模型检查 API](https://apidocs.dlubal.com/source/rst_methods/rfem/plausibility_check.html) · [结果表 API](https://apidocs.dlubal.com/source/rst_methods/rfem/get_result_table.html)

交付 [Rhino 制品组装](https://github.com/XIAOYUGAN666/opendesign-plugins/blob/1deb4f4/plugins/rhino/connector/scripts/build_plugin.py#L160) · [RFEM 制品组装](https://github.com/XIAOYUGAN666/opendesign-plugins/blob/1deb4f4/plugins/dlubal-rfem/connector/scripts/build_plugin.py#L287) · [市场资源投影与相对链接检查](https://github.com/XIAOYUGAN666/opendesign-plugins/blob/1deb4f4/scripts/generate_stable_view.py#L104)

## 3. 软件能力如何组合

主智能体按 Skill 安排 Rhino 插件的两名子智能体。已有模型先由 `rhino-modeler` 调查、测量和识别构造。从零新建先整理用户的目标、边界和输入，由 `rhino-modeler` 核对 Rhino 目标及基准。`grasshopper-builder` 据此建立 GH 定义和生成关系，`rhino-modeler` 将已核对的输出落到 Rhino 并验证。设计变化时由 GH 侧更新生成输入，Rhino 侧更新实际对象与相关表达。

RFEM 插件根据自身 API 和工程数据提供模型读取、现有模型编辑及结果提取。Rhino 文档管理建筑几何和构件关联，RFEM 管理分析对象、荷载、连接、求解和结果。两边可以独立操作。执行联动任务时，主会话借助现有工具读取双方结果和对应关系，然后按用户请求提取、比较或应用修改。

两个插件分别说明可接收什么输入、能返回什么工程数据和如何核对本软件。交接用构件编号、节点和对象关系、单位、变更前后值及实际结果。先复用原有的类型化结果、文件交付和授权通道。模型批量交接若遇到具体的数据容量或工具输入缺口，再由对应软件插件补齐，交接边界以可验证的数据为准。

桌面呈现、Tauri 生命周期和 Agent 工具权限沿用现有框架。此场景的建模、对比与回写经验留在各自软件的插件。 [主仓架构](../../architecture/overview.md) · [插件交付](../../architecture/plugin-delivery.md)

## 4. OpenDesign 的标准参数化模型

两条入口使用同一套建模方法。新建模型从任务本身确定单位、坐标系、位置与方向基准、必要的几何规则和内容范围。先明确定值、可变量和派生关系，再建立 GH 定义和 Rhino 对象。已有模型可来自手工、Grasshopper、导入、脚本或混合方式，以原件作为测量和比对依据，在新的 Rhino 文档及 GH 定义中重建。两条路线均按模型用途组织可编辑参数、目标对象和校核结果。

### 4.1 模型文件与核对记录

| 交付物 | 内容与用途 |
| --- | --- |
| 新建 `.3dm` | 实际生成的模型对象、必要的参考几何、组织属性和当前交付所需的表达。可在 Rhino 独立打开、定位和检查。建筑项目按第 4.3 节确定需要的内容。 |
| 配套的新 `.gh` | 可编辑输入、对象生成规则、按用途分组的输出和校验。打开后能修改参数、求解并重新生成。可用标准 Grasshopper 组件表达的部分沿用原生组件，项目登记所需的数据或组件依赖。 |
| 模型对应与校核记录 | 从需求、设计输入或源对象追到 GH 生成参数、模型对象身份、实际 Rhino 对象及校核结果。涉及分析时另记分析表示和后续软件的实际对应。按项目规模可用简洁记录或清单，标明对应的 `.3dm` 与 `.gh` 版本。 |

`.gh` 持有生成参数，`.3dm` 保存实际生成的 Rhino 对象。建筑全量重建覆盖整个建筑的可见构造，包括各面、背面、当前视角被遮挡和位于嵌套块中的实际部位。独立场地背景和辅助几何经核实用途后作为参照记录。 [McNeel Grasshopper 数据树](https://developer.rhino3d.com/guides/rhinopython/grasshopper-datatrees-and-python/) · [McNeel Rhino 文档读写](https://developer.rhino3d.com/api/rhinocommon/type/rhino.rhinodoc/)

每项可见构造须能由 GH 中可编辑的输入及其关系重新生成。相同类型可共享生成逻辑，实例由各自的定位和必要的尺寸参数控制。复杂细部可从量得的轮廓、剖面、控制点、厚度或排布关系重建。只加载交付定义及其记录的依赖即可生成整座建筑，原始 `.3dm`、旧定义和原件链接的几何只用于测量与对照。仅复制、引用或变换原始成品几何的条目记为未转化，无法还原或无法核对的可见构造保持待解决，计入验收缺项。

### 4.2 Grasshopper 定义的标准分组

| 分组 | 主要参数或输出 |
| --- | --- |
| 输入与来源 | 项目单位、建模意图、源模型或其他资料、范围、允许偏差和待定项。为编辑输入标注用途、单位和约束，区分项目共同参数、类型参数和实例参数。 |
| 模型基准 | 约定原点、世界与局部坐标、方向、控制线或控制面、轮廓和定位方法。建筑项目再定义轴网、楼层标高和空间边界。 |
| 对象与定位 | 对象稳定 ID 和可读名称或编号、类别、类型和实例、尺寸、位置、材料及与父级的依赖。建筑可按场地、单体、分区、楼层、系统和构件组织。 |
| 几何与属性输出 | 从参数生成主体、附属对象、细部与必要参考几何，保留实际需要的曲线、面、实体或网格及其层级和对象属性。 |
| 派生表达 | 需要时从同一模型派生平立剖与详图、面积及构件统计、显示材质或分析表示，记录关联与更新方法。 |
| 校验与写入 | 求解检查缺项、重复编号、失效引用、无效形体或不闭合边界。写入新目标 Rhino 文档时使用构件 ID + 表示角色定位并更新，重复应用不叠加实体。记录未写入、已写入及已保存的状态。 |

数据树可以按楼层、构件类别和实例组织。稳定身份作为构件记录的一部分在各输出分支传递，避免把会随筛选、排序而变化的列表位置或树路径当作身份。新增对象写入 Rhino 时把可读编号、稳定 ID 与表示角色附在对象属性上；重建或重新 Bake 后重新确认实际 Rhino 对象 GUID。McNeel 的 Bake 接口支持指定 Rhino 文档、对象属性和读取生成对象的 GUID，这些是落地接口依据。 [McNeel 数据树说明](https://developer.rhino3d.com/guides/rhinopython/grasshopper-datatrees-and-python/) · [带属性的 BakeGeometry](https://developer.rhino3d.com/api/gh1/type/grasshopper.kernel.igh-bakeawaredata/) · [Rhino User Text](https://docs.mcneel.com/rhino/8/help/en-us/commands/setusertext.htm)

### 4.3 建筑模型的内容与表达

建筑项目在建模前逐类核对下表，根据任务用途和交付阶段记录每类内容是本次生成、外部参照、待定或不适用。纳入本次建模范围的实际构造由 GH 生成，图面、清单及协调数据可从同一模型派生或按记录更新。项目有其他系统、专门构造或特殊表达时，沿用相同方法补充分类。云桂亭全量重建时，原件中实际存在的建筑可见构造均纳入生成和核对。

| 内容 | 需要考虑的对象、关系和表达 |
| --- | --- |
| 场地、总图与基准 | 场地边界、地形、朝向、定位坐标及标高基准，周边环境、室外道路、铺装、台阶、挡墙和景观。区分本次设计对象及测绘或背景参照，明确坐标对齐和引用版本。 |
| 体量、楼层与空间 | 单体、分区、功能空间和房间，平面轮廓、层间关系、轴网、标高、空间边界、建筑和空间面积的统计口径。明确入口、室内外过渡和水平、垂直交通。 |
| 基础与主体结构的建筑几何 | 地下空间、基础、柱、墙、梁、板、屋架、支撑、节点与连接件。记录材料、定位、局部方向、层组、洞口及相邻构造的关系；基础及地下细节按任务阶段和实际资料建模。 |
| 围护、开口和屋面 | 内外墙、幕墙、门窗、天窗、洞口、遮阳、屋面形态和坡度、分层构造、檐口与排水。描述宿主和开口、框扇及分格、收边和连接关系，按交付深度表达保温、防水、变形缝等。 |
| 交通、室内和附属构件 | 楼梯、坡道、楼梯间、电梯井、栏杆扶手、隔断、吊顶、地墙面饰面和收口、家具设备、标识和装饰。核对踏步、开门范围、净高、净宽和构件附着等实际几何条件。 |
| 机电与专业协调 | 按任务纳入设备空间、管井、管线、设备、端口、末端及检修净空，处理预留预埋、穿墙穿板、洞口及各专业参照。已知系统及接口带所属专业和来源，缺少专业输入时记录待定项。 |
| 材料、属性与阶段信息 | 类别、类型和实例、编号、材料及构造层、颜色与纹理、对应楼层或空间，以及既有、保留、拆改与新建状态。分别表达设计材料、渲染外观及有依据的性能要求。 |
| 平面、立面、剖面和详图 | 以控制视图、剖切和布局表达总平面、楼层或屋顶平面、立面、剖面、节点详图。按需要设置比例、标高、尺寸、轴号、图例、材料填充、索引、图号和版本，回读标注与实际模型是否一致。 |
| 三维、统计和专项表达 | 按需要交付轴测、透视、剖切轴测、材质表达、空间与构件统计、材料或门窗清单、专业协调视图和分析参考几何。记录来源版本，并在对象尺寸或位置变化后核对受影响的输出。 |

表内分类参考 buildingSMART 的空间、构件和专业系统实体，图面方法参考 McNeel 的剖切、图层及布局。方案探索时可以先表达体量、空间、开口或控制关系。深化时沿用已有身份和基准，补足真实构造层、节点、专业接口和交付图面。对后来补入的对象沿用同一查验方法。 [buildingSMART IFC 对象分类](https://standards.buildingsmart.org/IFC/RELEASE/IFC4_3/HTML/annex-b1.html) · [Rhino 剖切与视图](https://docs.mcneel.com/rhino/8/help/en-us/toolbarmap/sections_toolbar.htm) · [Rhino 布局与标注](https://docs.mcneel.com/rhino/8/help/en-us/commands/layout.htm)

以墙与窗为例，先定义墙的定位、分层构造和窗洞的基准，窗框、收边和窗台沿用洞口与墙面的关系。改墙厚或窗台标高后，要核对构件几何、洞口位置、关联的平立剖与门窗清单。图面或统计如需重新生成或人工复核，在交付记录中注明实际更新状态。

### 4.4 建筑参数如何落到 RFEM

| 建筑表示 | 可交换的分析表示 | 需要确认 |
| --- | --- | --- |
| 梁、柱、斜撑、檩条 | 节点和有向参考线、杆件类型、截面分布、材料、局部轴、端部连接及偏置。 | 参考线与实体重心轴的关系、两端顺序、相交处是否连接。一个实体可映射若干分析段，同一编号下记录各段。 |
| 承重墙、楼板、结构屋面 | 参考面、外环和洞口、厚度或层组、材料、局部轴/法向、相连边界及线或节点连接。 | 参考面取中面或按对齐条件确定偏置；记录有方向的板材或层组。板的分析开洞与实际构造孔槽按工程作用判定。 |
| 围护、门窗、饰面、构造件 | 保持建筑输出及其附着关系。经工程确认有分析作用时增加相应的荷载、连接或分析对象。 | 形体位置和几何接触用于协同检查。支座、铰、接触和荷载由结构分析意图与项目数据决定。 |

RFEM 以节点和线形成杆件与面，构件截面、材料、局部方向、厚度和偏心参与分析。OpenDesign 从自己生成的分析表示构造或更新这些对象，保留工程构件 ID 与 RFEM 编号的关系。最终映射按当前已安装 SDK 的对象和字段、模型检查及真实回读核实。 [RFEM 节点](https://www.dlubal.com/en/downloads-and-information/documents/online-manuals/rfem-6/000037) · [RFEM 杆件](https://www.dlubal.com/en/downloads-and-information/documents/online-manuals/rfem-6/000039) · [RFEM 面](https://www.dlubal.com/en/downloads-and-information/documents/online-manuals/rfem-6/000040) · [RFEM 面偏心](https://www.dlubal.com/en/downloads-and-information/documents/online-manuals/rfem-6/000061)

## 5. 联动所需的数据

### 5.1 身份、单位、字段与依赖

| 数据组 | 设计约定 |
| --- | --- |
| 持久身份 | 优先沿用实际项目已有的稳定构件编号，让它与 Rhino 对象和 RFEM 模型内对象对应。编号会改名、重复或跨项目合并时，可同时使用独立持久标识。关系标明一对一、一对多、共享及仅一侧存在。 |
| 配对恢复 | 可先在对象 User Text 和项目构件表保留对应，按实际 RFEM 对象类型考虑备注。重开后用所记录的模型、构件标识及当前对象读回核对。出现重号或多个匹配时，报出候选及证据供项目人员确认。 |
| 度量与参考系 | 交换使用明确 SI 值，展示按项目单位转换。记录 Rhino WCS 到项目框架、项目到 RFEM 全局轴及逆变换，分别验证长度、角、力、力矩、偏心、局部方向和起止顺序。为几何拟合、节点候选、实际合并和验收设独立有单位容差，来源由项目记录。对比尺度依项目容差，写入保留软件侧有效数值精度。 |
| 文档对象表示 | 入参区分设计与分析分类、表示角色、分析参考线/面、实体生成参数、上下游依赖、是否可回写、适配版本以及字段证据。记录截面族和尺寸、轴框架、偏置、顶底/内外约束、材料和开洞，复杂数据保留软件事实与降级原因。 |
| 工程分析表示 | 记录截面开始/结束及变截面分布，杆件方向、释放、偏心，板厚、层组与局部轴。材料使用 RFEM 回读、明确库标识/版本或已确认的工程映射。加载、支承、工况、组合、设计标准及其附加模块设置保留原归属。 |
| 两侧变化记录 | 记录目标模型、对象范围、基准版本、变更前后值、主要依赖、结果是否仍适用、实际修改状态和保存状态。小任务用对象读回与差异表即可完成。完整模型按规模使用分页或交换文件。 |

目标端发现编号重排时先核对持久身份和参考关系，再更新定位。实体拆成多个分析段保留原实体 UUID 和分段 UUID，对共享材料、共享截面、荷载从属、支座、铰、开洞和构件组逐项计算影响。多段优化分布无法表达为同一物理构件时，给出统一截面、变截面、实体分件或人工处置的待审选择，保留原映射直到选择并验证。

### 5.2 字段写入方向

| 字段或决策 | 默认权威及反向更新条件 |
| --- | --- |
| 建筑轴网、标高、屋面外皮、门窗和净空 | Rhino。RFEM 的位移结果可以显示成分析叠图，设计几何移动由单独的方案确认。 |
| 设计拓扑、未变形位置、构件配置与材料意图 | Rhino 可发起。RFEM 中节点移动、拓扑编辑、截面和材料优化可发起反向建议，核对双方对于几何约束和连续构件的影响再接受。 |
| 铰、偏心的计算定义、支承、释放、接触、荷载、工况和组合 | RFEM。Rhino 可保存预期连接与作为回读标签的分析摘要。任何更新影响这些依赖时，计划指出保留、重定位、确认或断开的项目。 |
| 截面、板厚、材料、截面方向及对齐 | 同步字段，双方都可提案。建筑约束和 RFEM 实际定义分别验收；固定顶面导致参考线与重心偏置变化时，必须反映在 RFEM 验算模型的偏心或几何上。 |
| 内力、位移、利用率与规范校核 | RFEM。附载荷/组合、方向、位置、单位、模型摘要和计算状态，可映射回 Rhino 作为视图及报告。 |

### 5.3 一次可以核对的交接

下表举例说明一根已经选中的木构件在两边需要交接什么。具体接口使用各自插件的现有类型，规模较大的交付也可以使用用户已有的构件表或项目文件。

| 来源与交付内容 | 木构件示例 |
| --- | --- |
| Rhino 构件与分析表示 | `UC01` 的稳定标识，与实体及轴线的对应；节点 `N01 → N04`；截面 `160 × 240 mm`、材料等级、截面局部方向、上表面对齐及已核对的连接意图。 |
| RFEM 建模回执 | 模型定位及杆件号、实际赋予的截面和材料、起止节点、旋转及偏心，用于确认分析假设与 Rhino 提供的表示是否一致。 |
| RFEM 变更建议 | 原截面、候选截面、涉及对象、候选来源及其计算依据。若只是木结构验算的替代截面，标记为建议。已赋给分析模型的变更则可回读实际截面与结果状态。 |
| Rhino 修改回执 | 修改的是哪个托管构件、变更前后截面、实体重建后的参考面、屋面或洞口的几何影响，以及文件是否已保存。 |

当 RFEM 多根杆件共用同一截面定义时，修改该定义会影响引用它的杆件。局部优化优先用合适的独立截面并修改所选杆件的引用；做组优化时再把共享定义影响纳入变更范围。变截面杆件应区分起始、终止及中间截面。回读比较包含实际截面引用和局部轴。 [RFEM Member 字段](https://apidocs.dlubal.com/source/rst_objects/rfem/structure_core/member.html) · [截面分布与方向](https://www.dlubal.com/en/downloads-and-information/documents/online-manuals/rfem-6/004142)

### 5.4 回写基准从项目约束得出

Dlubal 允许按相对截面对齐、局部或全局坐标偏心来表达构件和分析节点的关系，还可选择铰位于节点或偏心后的杆端。由此区分三个量：建筑控制线或面、RFEM 分析参考线或面、Rhino 实体的位置与朝向。截面变大是否移动参考线、重心或实体边界，取决于当前项目已明确的约束和连接位置。 [RFEM 截面对齐与偏心](https://www.dlubal.com/en/downloads-and-information/documents/online-manuals/rfem-6/000052) · [RFEM 表面偏心](https://www.dlubal.com/en/downloads-and-information/documents/online-manuals/rfem-6/000061)

| 已确认的控制条件 | 回写时怎样检查 |
| --- | --- |
| 节点或轴线已由结构布置确定 | 保持所选参考节点或参考线，按原截面对齐方式比较新旧实体的边界变化。居中截面加深时两侧各增加一部分；原来已有偏心时核对其实际设置。 |
| 屋面外皮、楼面标高或控制面已确定 | 维持相应的控制面。实体的重心或参考面可能需要调整。核对新增偏置、檩条支承、墙板接口、梁端连接及室内净高，RFEM 侧确认实际偏心或端部几何。 |
| 净空、洞口、柱网外缘或连接面受控 | 按实际受检位置测量净距，并核对邻接件和开洞。板墙厚度变化还要确认固定的是轴线、一个面还是限定空间，保持层组和板材局部方向。 |
| 约束未确定或彼此冲突 | 分别显示保持相关基准时会产生的变化及受影响对象，由工程师确认可变的条件。既有模型可从已知对齐和已记录的工程条件提出候选。 |

新建模型时可随构件记录确认过的对齐方式。已有源模型从明示的 GH 驱动、实体测量或项目图纸核对控制条件，写入新定义后作为重建及回写依据。RFEM 返回的位移与变形图可作为检查证据，实体的设计坐标变化需另有设计依据。

## 6. Rhino 实机验收的两个案例

两个案例使用同一个 Rhino Skill 和第 4 节的模型标准，分别验收“从已有模型重建”和“从零在 Rhino 新建模型”。全程由 OpenDesign 使用本项目的 Rhino 连接器。建议输出名为 `云桂亭-标准参数化.3dm`、`云桂亭-标准参数化.gh` 与 `木结构凉亭-标准参数化.3dm`、`木结构凉亭-标准参数化.gh`，各自配构件对应与校核记录。模型类型、构造形式和数值是案例输入及验证条件。

### 6.1 云桂亭 · 已有 Rhino 模型重建

输入为用户提供的 `04-云桂亭-建筑-终版.3dm`。已确认原件可访问，文件约 980 MB；图层、几何和外部依赖以实际在 Rhino 打开后的盘点为准。原件用于核对，交付的新模型在独立目标文档中建立。

1. **建立全量构件清单。** 在 Rhino 本地打开原件，通过 OpenDesign 读取单位、公差、图层和对象类型。按楼层、部位或图层分页检查，各视角的可见构造落到清单里。如有嵌套块或链接块，检查块定义内的构件及其实际实例位置，核对图层和可见状态。如有隐藏对象、外部引用或可用的原 GH 定义，记录它们与建筑的关系。确认实际构造后再确定构件类别。 [McNeel 块和实例](https://docs.mcneel.com/rhino/8/help/en-us/commands/block.htm)
2. **提取可追溯的生成条件。** 用原模型、可用设计资料和实测值确定建筑基准，再逐类提取轮廓、截面、局部坐标、连接或附着位置、重复规则和可调尺寸。常规构件用定位线、截面或边界生成，重复细部用共享定义加实例参数，独特细部按实测轮廓、剖面或控制点重建。区分已测、用户确认、推定和缺失，记录拟合容差及需要补证的部位。
3. **生成整座建筑并逐项对应。** 在新 GH 定义里按建筑基准、构件和细部的依赖关系求解，将实际几何写入新的 `.3dm`。覆盖清单逐项记录来源定位、GH 生成关系和目标对象编号。源对象与新构件允许拆分、合并或共享定义，记录实际关系。分析线或参考面单独从相关构件的几何和参数派生。未能生成或仍待核对的可见构造保持未验收。
4. **逐类验证后交付。** 用原件和新模型对照各类构造的外形、位置、数量和连接，按对应条目核对轮廓、剖面、标高、净距及适用容差。关闭原件后仅加载交付定义及其依赖，在新目标文档重新生成，核对清单中的全部输出。再验证建筑基准变更引起的关联更新，并按不同生成方式验证代表构件的自身参数。若多个实例同用一套规则，改参验证该规则，核对全部实例的编号、定位和输出。确认实际 Rhino 几何及其与分析表示的关系，保留原件及验收记录。

### 6.2 木结构凉亭 · 从零在 Rhino 新建模型

测试输入从“在 Rhino 里从零做一个木结构凉亭”开始。先根据用途和已知要求确定模型范围、建筑基准、需要的表达和可编辑参数。为实机比对拟定以下案例基线，采用开放式四柱方亭及单檐四坡攒尖屋面，带台基、柱、圈梁、斜撑、角梁、椽条、屋面面层和屋顶交汇节点。数值用于几何和改参核对，实际结构选型留到后续分析。

| 参数组 | 方案输入或派生规则 |
| --- | --- |
| 建筑基准 | Rhino 模型单位 mm。台基中心为平面原点，台基顶为 +0。暂定台基 4200 × 4200、厚 150。X、Y 两向柱轴跨度均为 3600，四柱位于 `(±1800, ±1800)`。 |
| 柱梁及斜撑 | 暂定柱截面 180 × 180、圈梁截面 140 × 240、斜撑截面 100 × 140。圈梁顶标高 +2700；梁底、柱顶和斜撑的端点按定位及连接关系推导。斜撑位置按梁柱局部坐标和端部定位生成。 |
| 屋架 | 四坡屋面的承托参考面经过相应柱轴线处圈梁顶部定位线，坡度 30°。初始出檐为柱轴线外 450，屋面参考线在檐口处的方形投影为 4500 × 4500。参考面自支承线往外降低、自支承线往中心升高；实际椽条、角梁、面层据该参考面及截面/厚度生成，明确各自装配面。 |
| 椽条、屋面及交接 | 暂定角梁 120 × 200、普通椽 60 × 140，屋面面层厚 30，厚度方向用本坡面法向。椽条间距为可调参数，初取 450，端部止于角梁或屋顶交汇区域。按构件编号输出柱、梁、斜撑、角梁及普通椽的位置、截面及连接意图。 |
| 构件编号 | 层级分组涵盖台基、柱、圈梁、斜撑、角梁、椽条和屋面。构件编号作为 GH 数据与 Rhino 对象的共同标识，屋面或装饰的分析角色按方案说明。 |
| 建筑表达 | 根据模型组织基准、主体、屋面及实际采用的细部和材质。以平面、立面和关键剖面核对柱网、立面高度、出檐和屋面构造，以三维视图和构件清单核对细部的位置与附着。场地、室内及机电等分类按案例实际范围记录。 |

用参数试改验证方案质量。将出檐从 450 改为 600，核对屋面参考檐口投影由 4500 × 4500 变为 4800 × 4800，柱网保持 3600；按固定圈梁顶及坡度的约定，参考檐口标高降低约 86.6 mm。还原出檐后，将指定圈梁组从 140 × 240 改为 140 × 260，保持梁顶 +2700，核对梁底标高由 +2460 变为 +2440，以及相邻柱梁和斜撑端点、实体新旧对应。把这些变更保存、重开并回读，记录所选参数在 GH 和新 Rhino 模型里的位置。

### 6.3 通过 OpenDesign 执行的顺序

| 环节 | 实机操作及证据 |
| --- | --- |
| 锁定源与新目标 | 主智能体确定需求、源与产物范围，派 `rhino-modeler` 核对当前 Rhino 文档、单位、坐标和新目标。已有模型时只读盘点和测量原件，交回可追溯的构造与测量依据。从零新建时交回目标和基准。 |
| 建立参数和求解 | 主智能体把已核对的输入交给 `grasshopper-builder`，由其确认新的 GH 定义和目标 Rhino 上下文，建图、设参、求解并读回。按构件清单交回输出定位、编号、几何预期、适用的分析表示和待解决项。 |
| 写入与保存 | 主智能体收到可用的 GH 输出后，派 `rhino-modeler` 核对目标并写入实际对象、编号和表达，验证 `.3dm` 保存。`grasshopper-builder` 负责 `.gh` 的保存和读回。当前工具目录中的新文档、按构件 Bake 及保存能力待实机核对，见第 8.2 节。 |
| 重开、改参及留证 | 主智能体组织两名子智能体各自重开负责的交付物。GH 侧改参、求解和交付新结果，Rhino 侧更新实体、测量并核对表达。云桂亭须在原件关闭后重新生成。主智能体汇总两边回执与验收状态。 |

[GH 文档保存 API](https://developer.rhino3d.com/api/grasshopper/html/M_Grasshopper_Kernel_GH_DocumentIO_SaveQuiet.htm) · [Rhino 文档 API](https://developer.rhino3d.com/api/rhinocommon/type/rhino.rhinodoc/) · [Rhino 签名工具目录](https://github.com/XIAOYUGAN666/opendesign-plugins/blob/1deb4f4/published/rhino/tool-preview.json)

## 7. 联动任务中的核对和恢复

下列要求针对实际配对与变更操作。单软件建模、求解、查看结果等任务按该软件的原有工具和项目设置运行。

| 情况 | 本场景需要记录的事实 |
| --- | --- |
| 用户只要建模、查询或比较 | 完成用户请求的对应部分，呈现构件或差异即可。需要联动写入时，显示准备修改的目标、对象和建筑或分析影响，依照现有权限及用户意图执行。 |
| 两边都有人编辑 | 按当前标识查找对象并核对相关变化，存在同字段改动、引用冲突或对象去向不明时，呈现影响和可选处置。 |
| 写入已完成 | 由修改方读回受影响对象，记录实际值与保存状态。其中任一侧的分析输入变化时，明确哪些结果要重新计算。 |
| 连接失败或执行情况不确定 | 从原软件和已有回执核对已写与未写范围，再根据当前模型确定是否继续。Rhino Undo 与 RFEM 的模型修改分别核对，联动任务依据两侧实际状态恢复。 |

在已启用联动的工程文件上保留构件对应及最近一次核对的状态，以便关闭重开后继续比较。具体保存格式由软件插件设计，其余任务沿用原有保存流程。

## 8. Rhino Skill 设计

| 所属插件 | 建议的 Skill | 此能力可以独立使用 |
| --- | --- | --- |
| `rhino` | **参数化建模**（`parametric-modeling`）。从零新建 Rhino 模型、将已有模型参数化重建时都使用。记录建模起点、可编辑参数、生成与组织、模型输出和核验。建筑项目按需读取专门资料。`rhino-modeling-guide` 提供 Rhino 几何操作的通用指导。 | 从零做零件、构件、场地或整栋建筑，以及按目标范围重建现有模型，均可独立使用。 |

本阶段的 Skill 随 `rhino` 交付，记录两条得到同一标准产物的操作路线。后续 RFEM Skill 仍归 RFEM 插件。

### 8.1 按 Agent Skills 规范编写

每个 Skill 是其所属插件 `skills/` 下的独立目录。目录包含 `SKILL.md`，先写 YAML frontmatter，再写 Markdown 指令。`name` 与目录名相同，使用小写字母、数字和连字符，长度不超过 64 字符，连字符不能位于首尾或连续出现。`description` 概括解决什么问题、何时使用，长度不超过 1024 字符。这两个必填字段共同支持发现和匹配。官方目录约定还提供可选的 `references/`、`assets/` 和 `scripts/`，按正文中直接引用的相对路径取用。 [Agent Skills 概览](https://agentskills.io/home) · [格式规范](https://agentskills.io/specification)

**与本地加载方式对应。** 主会话从已启用并通过签名的包生成 Run Skill 快照，内容包含 `SKILL.md` 与同目录下的签名资源，再交给现有 SkillsMiddleware 做发现。包目录展示层目前按行提取 `description`，实测将跨行的 `description: >-` 显示为 `>-`，因此草案采用单行 YAML 字符串。用户可选用该 Skill，或由主会话按任务意图匹配。普通单步操作也可以直接用插件工具完成。 [本地目录提取](../../../apps/backend/src/agent/plugins/skills/inventory.py#L32) · [Run 资源快照](../../../apps/backend/src/agent/plugins/skills/snapshot.py#L27) · [主会话组装](../../../apps/backend/src/agent/graphs/assembly.py#L98) · [官方加载指南](https://agentskills.io/client-implementation/adding-skills-support)

以下 frontmatter 是待用真实请求验证的写法。软件内显示名由现有目录读取 `metadata.display-name`。正文根据建模任务选用领域资料。 [OpenDesign 显示名读取](../../../apps/backend/src/agent/plugins/skills/inventory.py#L54)

```yaml
---
name: parametric-modeling
description: 在 Rhino 从零新建模型或把已有模型参数化重建时使用。开建前确定单位、基准、可编辑参数及输出，使用 Grasshopper 生成和核对 Rhino 对象，按任务组织建筑表达或其他交付。
metadata:
  display-name: 参数化建模
---
```


- **从零新建入口。** 用户提出在 Rhino 创建模型时，在第一次建模写入前选用本 Skill，识别用途、交付深度、已有输入和缺项。文字需求、草图、尺寸、图纸或参考几何都可成为设计输入。把已知条件组织为固定基准、可调量和派生关系，记录暂用假定，先搭定位和主体，再生成细部。对关键矛盾或影响交付的缺项明确处理方式。
- **已有模型入口。** 先按部位盘点原件，把主体、重复细部和独特细部落到范围记录，再从测量与设计资料恢复生成输入。按需要用轮廓、剖面或控制点重建细部，将其关联到主体，并记录测量或拟合依据和未完成项。
- **共同步骤。** 读适用的参考资料，按第 8.2 节选择角色和交接顺序。把适用的参数、构造与验收指引随子任务发出，在收到对应证据后衔接下一步。核对实际 Rhino 对象、保存重开和改参后的派生表达，记录来源与结果。建筑任务先逐类决定表达内容和深度，需要结构分析时派生分析表示。
- **逐层加载。** 目录描述用于匹配，命中后读正文。正文保留适用于大部分该类任务的方法、关键例子和常见误判；按需引用包内细节。项目模型编号、特定软件版本和一次求解的结果属于示例或真实工程输入。用经过实机核对的记录完善正文，暂未证明的方法在文档中标为待验证。
- **工具和权限。** 实际工具选择由任务和已安装的能力决定，授权沿用现有机制。生成与写入优先沿用插件原生能力，只有出现可复用且需要代码执行的具体任务时，再评估是否附带脚本。 [编写最佳实践](https://agentskills.io/skill-creation/best-practices) · [描述优化](https://agentskills.io/skill-creation/optimizing-descriptions) · [何时附带脚本](https://agentskills.io/skill-creation/using-scripts)

### 8.2 主智能体派遣与两个子智能体分工

主智能体在首次建模写入前读取 Skill，按任务选择已有模型重建或从零新建，再使用现有协作工具派遣已发现的角色。两个完整案例都由两名子智能体执行。局部建模、单独改 GH 或查询按实际范围使用相关角色或现有工具。 [现有派遣与续派工具](../../../apps/backend/src/agent/subagents/collaboration/tools.py#L136)

| 角色 | 负责的工作 | 交接前核对的证据 |
| --- | --- | --- |
| **主智能体** | 读取 Skill 与适用参考，明确用户要求、目标和验收条件。创建任务、等待并读取子任务结果、按依赖续派。遇到不确定输入或审批，整理需确认的问题及已有证据。核对 `.3dm` 与 `.gh` 的对应关系及最终通过项。 | 两边任务指向同一项目和相应文档；同一构件编号、基准、参数和版本在两侧可对照；最终结论对应两边实际回执。 |
| **`rhino-modeler`** | 负责 Rhino 文档。盘点原件、测量并提取重建证据，确认目标文档和基准。接收已核对的 GH 输出后，负责将生成结果 Bake 或更新为真实 Rhino 对象，处理编号、图层、对象属性与适用的建筑表达，完成 `.3dm` 的保存、重开和独立测量。 | 源或目标文档标识、单位、公差、构件编号和对象 ID、实际尺寸或几何检查、保存状态及问题。 |
| **`grasshopper-builder`** | 负责 GH 定义。根据输入建立可编辑参数、组件、构件规则和依赖，生成几何及适用分析表示，求解并读取输出，负责 `.gh` 的保存与重开。改参时维护生成关系和输出对应。 | 实际定义或图标识、参数名和值、输出分组或端口定位、构件 ID、预期几何及实际求解读数、定义保存状态及问题。 |

**主智能体怎么交接。** 任务说明附上本次动作、已核对的目标标识与模型版本、单位、公差、基准、构件范围、适用规则，以及完成时应返回的证明。重建先交接 Rhino 的调查和实测，使用构件编号连接原件与新模型。新建先交接用户意图、已知尺寸、约束与暂定量。两条路线都按「Rhino 基准或实测 → GH 生成和读回 → Rhino 写入与测量」推进。改参时交接旧值、新值、应变与应保持的对象；如 Rhino 一侧发现偏差，由主智能体判断回到 GH 修正规则还是核对目标对象的写入。用已有任务消息、续派和结果传递关键数据，大模型按构件批次或已有可访问的清单交接。

例如木凉亭出檐从 450 mm 改到 600 mm，主智能体向 `grasshopper-builder` 交代柱网和圈梁顶基准保持，读取新的屋面输出和受影响构件编号。再把这次求解结果交给 `rhino-modeler`，由其更新目标文档的对应构件，实测檐口投影和柱网，并核对相关图面。主智能体用两边的证据确认这次变更。

**当前 Skill 怎样指导子任务。** 主智能体把命中的 `SKILL.md` 步骤和参考资料中的适用规则转成明确的任务指令。两份签名角色文件各自写清接收什么、如何核对自己的文档、该返回哪些实测结果，以及什么时候报告阻塞。这样既能独立被调用，也能在联合任务中交接。子图当前读取角色正文和获准 MCP 工具，Skill 资料由主会话读取并按需传入。 [主图 Skill 加载](../../../apps/backend/src/agent/graphs/assembly.py#L108) · [子图角色与工具绑定](../../../apps/backend/src/agent/graphs/plugin_subagent.py#L95)

**同一实例的操作顺序。** 建图、改参与向同一 Rhino 文档写入按依赖安排。每次写入前重新确认 Rhino/GH 当前文档和对应版本，发现文档切换、版本变化、等待审批或上一步写入结果未知时，通过现有状态和工具回读再推进。两边产物分别读回，GH 预览作为求解输出证据，已写入的 Rhino 对象由 `rhino-modeler` 单独核验。 [Rhino 活动文档快照](https://github.com/XIAOYUGAN666/opendesign-plugins/blob/1deb4f4/plugins/rhino/native/RequestContext.cs#L24)

**工具补充原则。** 现有角色已可做测量、对象编辑、GH 建图和求解。`gh_create_document` 目前可能选中已有定义，按构件 Bake、明确创建 Rhino 目标以及分别保存和重开仍须验证本轮可用路径。若角色缺少履责所需的工具，记录具体操作与实际结果，优先在现有 Rhino 连接器补齐能独立复用的能力，再由所属角色使用。子任务沿用现有工具授权和审批。 [GH 文档创建源码](https://github.com/XIAOYUGAN666/opendesign-plugins/blob/1deb4f4/plugins/rhino/native/Functions/GrasshopperDocument.cs) · [当前签名工具目录](https://github.com/XIAOYUGAN666/opendesign-plugins/blob/1deb4f4/published/rhino/tool-preview.json)

### 8.3 内容、存放与交付

Agent Skills 标准规定 Skill 目录里的格式，客户端选择从哪里发现它们。OpenDesign 读取各自已签名插件的 `skills/<name>/SKILL.md`，资源通过当前包的签名清单和 Run 快照提供。本阶段的 Skill 源码放在第 9 节所列的 Rhino 插件目录，随 Rhino 包交付和启用。工程模型、实际材料表、荷载值和案例回执留在工程项目中。 [Agent Skills 客户端发现](https://agentskills.io/client-implementation/adding-skills-support#where-to-scan) · [OpenDesign Skill 目录发现](../../../apps/backend/src/agent/plugins/skills/inventory.py#L32) · [OpenDesign Run 快照](../../../apps/backend/src/agent/plugins/skills/snapshot.py#L27)

`SKILL.md` 是 Agent Skills 要求的入口文件。本场景还规划了按需查阅的方法和可以直接填用的空白模板。正文写两条入口、共用决策和验收顺序，按下表用相对路径指向具体资源。 [Agent Skills 目录结构](https://agentskills.io/specification#directory-structure) · [按需读取资料](https://agentskills.io/skill-creation/best-practices#structure-large-skills-with-progressive-disclosure)

| 文件 | 何时使用 | 需要写入的可复用内容 |
| --- | --- | --- |
| `SKILL.md` | 接到从零新建 Rhino 模型或已有模型参数化重建的请求时 | 在建模前确定基准和输入，识别两条入口。写出给两个角色的派遣时机、任务输入、交接及验收顺序，说明何时读领域资料以及怎样记录缺项。 |
| `references/rebuild-existing-model.md` | 以已有模型为输入，需要判断原件内容和重建方法时 | 盘点图层、块定义和实例、链接对象和可见构造。用测量还原定位、截面、轮廓及附着关系，记录原件证据、拟合容差、复杂细部的生成方法及待补输入。 |
| `references/parametric-model-standard.md` | 两条入口在组织新 GH 定义和 Rhino 输出之前 | 记录项目单位、坐标、模型基准、稳定身份、实例和共享参数、实际对象与派生输出的对应。用不同类型对象说明如何处理改尺寸、改布置和依赖更新。 |
| `references/architectural-modeling.md` | 输入或输出涉及建筑时 | 把第 4.3 节各类建筑内容转成可执行的范围核对和建模方法，包含空间与构造的层级、各专业和物理构件的关系、材质属性、图纸布局与三维及统计表达。示例覆盖典型关系，项目形式与数值由本次任务决定。 |
| `references/verify-model.md` | 准备将 GH 输出写入 Rhino，以及保存、重开与改参时 | 核对生成范围、关系、目标文档、对象与编号。给出关闭原件后再生成、改参回读、受影响表达的更新核对、重复写入和缺项留证的方法。 |
| `assets/component-register-template.csv` | 项目需要批量登记建模对象或构件时 | 提供可复制到项目填写的空白表头，覆盖来源、对象编号、GH 输入或规则、Rhino 对象、用途及校核状态。已有清单可沿用，按这些信息核对覆盖。 |

资源随 Rhino 插件一并签名发布，安装后验证正文引用的相对路径可读。模板填后的项目清单、完整 `.3dm`/`.gh`、几何比对及改参回执归各自的工程案例。可重复、确定的计算或检查在实际工作中确有脚本收益时再选用 `scripts/`；Rhino 文档操作沿用当前连接器。验收请求及预期结果见第 10 节，供实测 Skill 触发与任务完成情况。 [Agent Skills 脚本指导](https://agentskills.io/skill-creation/using-scripts) · [Agent Skills 评估指导](https://agentskills.io/skill-creation/evaluating-skills)

## 9. 本阶段需要改动的项目文件

```text
opendesign-plugins/plugins/rhino/skills/parametric-modeling/
├── SKILL.md
├── references/
│   ├── architectural-modeling.md
│   ├── rebuild-existing-model.md
│   ├── parametric-model-standard.md
│   └── verify-model.md
└── assets/
    └── component-register-template.csv
```

以上为本阶段规划新增的 Rhino Skill 文件。两个现有子角色文件要补齐对应的执行和交接指引。发布实测版时更新插件版本，并用现有发行流程生成对应文件。以下路径相对于 `opendesign-plugins` 仓库根。

| 文件 | 变更用途 |
| --- | --- |
| `plugins/rhino/agents/rhino-modeler.md` | 补齐调查测量、接收 GH 输出、Rhino 写入与保存、实测回执及阻塞处理。 |
| `plugins/rhino/agents/grasshopper-builder.md` | 补齐接收基准和构件条件、建立并保存 GH 定义、求解读回及输出交接。 |
| `plugins/rhino/plugin.json` | 更新 Rhino 插件本轮的发行版本。 |
| `plugins/rhino/packaging/release-input.json` | 由现有脚本从根清单和发行序列重新生成。 |
| `published/rhino/`、`.agents/plugins/marketplace.json`、`.agents/plugins/marketplace.snapshot.json`、`.agents/plugins/marketplace.agent.snapshot.json` | 从已签名和复验的发布输入生成正式市场。市场索引和两个快照与 Rhino 发行视图在同一提交发布。 |

若实机确认现有工具缺少必要操作，再将实际受影响的 Rhino 连接器文件记入本节。发布步骤和授权沿用独立插件仓库已有流程。 [插件发行说明](https://github.com/XIAOYUGAN666/opendesign-plugins/blob/1deb4f4/docs/releasing.md#final-publication-and-failure-preservation)

## 10. 本阶段的 Rhino Skill 与模型验收

| 编号 | 验收点 | 通过条件 |
| --- | --- | --- |
| R1 | 云桂亭原件与全量清单确认 | OpenDesign 实际读取用户给定模型，记录单位、图层、对象、嵌套实例、测量依据及全部可见构造的清单，注明独立参照的用途。对比转换前后的原件指纹。 |
| R2 | 云桂亭全量参数化重建 | 清单内每项可见构造都有已核对的 GH 生成关系和新 `.3dm` 对象。按适用的轮廓、剖面、标高、数量、位置和容差分类比对。任何遗漏、静态复制、仅引用源几何或尚未核对的构造均为验收缺项。 |
| R3 | 木凉亭从零在 Rhino 新建 | 从简短建模意图进入，在写入几何前建立基准和可编辑条件。第 6.2 节定义的全部可见构造均由 GH 生成并写入 Rhino。用相应平面、立面、剖面与模型回读核对柱轴跨度、出檐投影、屋面坡度、标高和构造关系。 |
| R4 | 重开后仍可编辑 | 分别保存并重开两套新 Rhino 和 GH 文件。云桂亭在原件关闭的情况下按第 6.1 节测试建筑基准和不同生成方式的局部改参，覆盖各类细部的参数和附着关系。木凉亭执行出檐及圈梁改参。核对实际几何、受影响的建筑表达和适用的分析表示，重复写入同一变更后核对对象数量和身份。 |
| R5 | 结构数据可读 | 逐项核对参与分析的实体编号、GH 生成输入和分析轴线/参考面，以及单位、坐标、局部轴、截面/厚度和对象关系。其余可见构造以建筑输出、编号与生成关系完成验收。 |
| R6 | Rhino Skill 可用且适用范围正确 | 候选包可发现并加载「参数化建模」，按正文指引读取资料及模板。“在 Rhino 里从零做一个木结构凉亭”和“完整重建这份 Rhino 模型”分别命中两条入口，以实机操作留证。用其他类型的新建请求检查共用方法是否可触发，例如“在 Rhino 里做一个尺寸可改的支架”。用“查看当前 Rhino 视口”检查查询仍可直接完成。 |
| R7 | 正式市场分发闭环 | 通过真实 OpenDesign 桌面市场刷新并下载、安装或更新最终签名 Rhino 包。核对市场推荐版本、安装版本、包摘要、Skill 名称与资源、当前 Run 实际加载的版本一致。正常启用并连上真实 Rhino/GH 后，在该版本上完成两个案例的验收。 |
| R8 | 主智能体派遣与两角色交接 | 在两个案例的实际 OpenDesign 会话追溯主智能体如何把 Skill 指引交给两名子智能体、如何使用 Rhino 盘点或基准建立 GH 定义、如何把 GH 输出交回 Rhino 写入和独立读回。用实际子任务消息、工具回执和文件验证派遣顺序、角色分工、目标及构件编号一致。写入条件变化或结果未知时，先核对状态再继续。 |

本阶段的验收证据来自 OpenDesign 会话、原生 Rhino/GH 中的实际模型、保存重开与回读。测试前后核对工程文件和当前文档身份。Skill 正文保留两条路线共用且经实际验证的方法，模型各自的尺寸和特殊处置记录在工程案例。文档从仓库根执行 `pwsh -NoProfile -File scripts/check-docs.ps1` 与 `git diff --check`。

### 进入 RFEM Skill 工作的条件

R1–R8 均完成后，使用已验收的标准模型继续验证分析表示如何经 OpenDesign 的 RFEM 连接器建模、核对和回写，再完善 RFEM Skill 及其包内交付。本阶段的分析数据是下一阶段的输入。

## 11. 发布、安装与桌面实测循环

发布和验收由任务执行者在当前会话完成。实际建模在 OpenDesign 内通过主智能体派遣两名子智能体执行。先盘点云桂亭全部可见构造，并从木凉亭的建模意图确定新模型的基准、参数、构造与表达。初步实操用于核对新 Rhino/GH 目标、按构件写入和成对保存的能力，以及修订 Skill 与角色指引。每个进入市场实测的修订版均按以下流程验证实际制品。

### 11.1 从源码到市场制品

1. **修订与构建。** 在 Rhino 插件源码中修改 Skill 正文、必要资源和两份角色说明。核对触发描述、相对资源链接、角色工具范围以及对应文件能否进入包。按独立仓库的构建与验证命令执行，使用本轮版本和发行序列构建，记录源码提交、发行版本、归档 SHA-256 和文件清单摘要。涉及连接器或 Bridge 的变更，运行所属项目的相应检查。
2. **签名与发布。** 按现有发布流程准备制品、签名回执和市场更新，以实际可匿名下载的归档校验长度和摘要，再发布对应的市场索引、签名快照和投影。核对市场所指提交与本轮审核的制品一致。签名草稿、源码目录及本地候选的结果分别记作开发证据。实际市场下载只对正式市场上可用的版本取证。 [插件发行说明](https://github.com/XIAOYUGAN666/opendesign-plugins/blob/1deb4f4/docs/releasing.md#final-publication-and-failure-preservation)
3. **从桌面重新安装测试版本。** 在当前开发测试环境打开修改后的 OpenDesign，用正式市场发现并下载本轮版本。按当前安装状态执行安装或更新，读取安装终态和实际版本。完成启用和真实软件连接后开启新 Run，确认主智能体能读到本轮 Skill 与资源、发现同版本的两个角色并派遣任务。检查 Rhino 原生 Bridge 的实际加载状态与共享组件占用。 [OpenDesign 插件交付](../../architecture/plugin-delivery.md)

### 11.2 实际操作与取证

| 入口 | 执行和取证 |
| --- | --- |
| **Tauri MCP** | 连接实际 OpenDesign 开发态的本地调试 Bridge，在真实 WebView 操作市场刷新、选版、下载或更新、启用、查看包内 Skill 和发送验收请求。记录界面上的版本、进度、终态和错误，必要时对照实际安装与 Run 的回执。连接地址按本轮运行发现。 |
| **agent-desktop** | 读取 Windows 原生窗口和对话框，核对 Rhino 与 Grasshopper 实例、打开和保存的目标文档、原生提示及重开状态。每次写入前核对窗口和目标，操作后读回。 |
| **OpenDesign 的子任务、Rhino MCP 与原生文件** | 核对主智能体实际派遣、两名子智能体的关联任务及交接回执。由角色执行测量、建图、生成、写入和改参，以对象 ID、编号、量值、更新后的图面或适用分析表示、实际文件保存及重开为证据。 |

首轮根据当前安装状态验证市场安装或更新及启用。后续覆盖从上一市场版更新、开启新 Run、复现上轮失败，并复核受修改影响的案例和共用流程。最终在同一个市场安装版本上核对 R1–R8。测试使用明确的目标文件和会话，云桂亭原件用于读取、测量与对照。Tauri MCP 是开发态桥接工具，正式分发须用相同的签名市场和安装流程。 [Tauri 开发态 MCP](../../../apps/desktop/docs/tauri-engineering.md#开发态-tauri-mcp-bridge) · [Rhino 实机验收清单](../../../apps/desktop/tests/e2e/rhino-plugin-tauri-checklist.md)

### 11.3 失败后修订与复测

每轮维护一份简明验收记录，关联市场提交、插件版本及归档摘要、安装操作、主 Run 与关联子任务、文件版本、测量结果和未通过项。下载、安装或写入结果不明确时，先读回实际状态，再决定继续原操作、重新尝试或修订。分清问题属于签名与分发、桌面显示、Skill 指引、角色交接和能力、连接器或模型数据，在相应位置修复。Skill、角色或制品发生变化后，重新走发布与安装流程，复测原问题和受影响项目。当前会话持续推进到最终市场版本的 R1–R8 全部通过，或记录经排查仍需外部处理的具体阻塞及尚未通过的验收项。

## 12. 完成后清理与保留

最终市场版和两个模型全部通过后，把发布身份、可重现的验收步骤、最终结果及已确认的长期行为收敛到已有的验收记录和相关长期文档。工程原件、最终 `.3dm`、`.gh`、构件清单和 RFEM 后续需要的交接数据留在工程项目。正式发布及其签名证据保留在现有发行记录中。

随后清理本任务产生的废弃 Spec 或 Plan 草稿、重复截图和过程日志、临时候选包与解包目录、已替代的试验模型，以及测试专用临时配置或会话。先确认必要证据已归档、相关安装和 Run 已结束、待清理项由本任务产生，再按现有工具释放或删除。检查主仓和插件仓的工作区、测试临时目录及安装状态，保留最终验收所需文件和现有用户内容。本 Spec 的结论移入长期记录并完成交接后清理该过程文档。 [文档治理](../../governance.md)
