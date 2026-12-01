# OpenDesign Spec · Rhino 参数化建模、RFEM 结构建模与回传

2026-12-01 · 评审稿 · Rhino 先验收，随后 RFEM 建模与联动回传

## 1. 应用场景与能力边界

Rhino 插件的「参数化建模」Skill 适用于在 Rhino 中新建模型和将已有模型参数化重建。**从零开始建模时，在生成第一批模型几何之前就整理单位、基准、可编辑参数、对象组织和交付范围。** 用户可从一句需求、草图、尺寸、图纸、设计说明或已有参考资料开始，后续逐步补充设计。两条路线使用同一套可编辑、可重建、可核对的建模方法。

建筑模型采用这套方法，并按第 4.3 节组织空间、构造与建筑表达。建筑—结构联动使用 OpenDesign 自己的 Rhino 和 RFEM 连接器。需要联动时，从 Rhino 构件生成分析表示，后续把确认的 RFEM 改动应用到相应 GH 参数，再生成 Rhino 对象。

| 插件 | 可独立使用的能力 | 在本场景中的用法 |
| --- | --- | --- |
| `rhino` | Rhino/GH 参数化建模、构件信息与几何核对、实体修改 | 当用户需要结构分析或后续回写时，生成或补录构件身份、节点、分析表示、实体参数和建筑几何约束 |
| `dlubal-rfem` | RFEM 结构建模、模型变更与读回。现有包也具备求解和结果读取等独立能力 | 根据 Rhino 的分析表示创建对应结构模型，按用户指定修改结构并读取实际差异，交给 Rhino 侧应用 |
| OpenDesign 主智能体 | 理解用户任务、读取 Skill、委派并核对执行结果 | 「参数化建模」在主会话指导派遣。现有 `rhino-modeler` 和 `grasshopper-builder` 分别完成 Rhino 文档和 GH 定义的工作，主智能体根据回执衔接两者。跨软件联动再按任务组合插件。 |

每个 Skill 由自身软件插件维护、独立选用。模型采用与任务相称的参数化粒度，简单零件和复杂建筑共享建模方法。构件身份用于追溯建模输出，分析表示为需要联动的结构对象派生。此次范围为指定结构的建模、编辑、实际差异读取与回传。优化 Skill、优化角色和寻优流程留待后续独立需求。

本次按三个阶段推进，上一阶段完成后进入下一阶段。

| 阶段 | 工作 | 完成条件 |
| --- | --- | --- |
| 一 · Rhino 插件 | 验收「参数化建模」与 `rhino-modeler`、`grasshopper-builder`。云桂亭完整转换可见构造，木凉亭从零生成。 | R1–R8 通过，交付两个 Rhino 基准模型、配套 `.gh` 和可读的构件及分析表示。 |
| 二 · RFEM 插件 | 验收「结构建模」与现有 `rfem-analyst`。从两个 Rhino 基准分别生成对应结构模型。 | R9–R10 通过，交付两个 RFEM 基准模型，确认模型可重开且双侧对象可追溯。 |
| 三 · RFEM 改模并回传 | 对两案各做一次明确的结构编辑并另存。读回修改后的 `.rf6`，把实际差异应用到每案的 Rhino 对照版本。 | R11–R13 通过，增交两个 RFEM 对照模型与两个 Rhino 对照模型，保留四个基准模型供比较。 |

日常联动在用户选定的 Rhino/GH 与 RFEM 模型上直接应用和保存已授权的修改。另存对照版本是本次验收设置。案例尺寸、测试文件名、版本数量、测试提示和 API 预算留在工程与实施计划中。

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

McNeel 官方资料 [SetUserText](https://docs.mcneel.com/rhino/8/help/en-us/commands/setusertext.htm) · [ObjectTable](https://developer.rhino3d.com/api/rhinocommon/type/rhino.docobjects.tables.objecttable/) · [RhinoDoc](https://developer.rhino3d.com/api/rhinocommon/type/rhino.rhinodoc/) · [Plugin User Data](https://developer.rhino3d.com/en/guides/rhinocommon/plugin-user-data/)

模型组织与表达依据 [Rhino 模型组织与绘图](https://docs.mcneel.com/rhino/8/help/en-us/information/welcome_to_rhinoceros.htm) · [剖切与图面](https://docs.mcneel.com/rhino/8/help/en-us/toolbarmap/sections_toolbar.htm) · [布局与标注](https://docs.mcneel.com/rhino/8/help/en-us/commands/layout.htm) · [buildingSMART IFC 对象分类](https://standards.buildingsmart.org/IFC/RELEASE/IFC4_3/HTML/annex-b1.html)

Dlubal 官方资料 [RFEM 结构对象](https://apidocs.dlubal.com/source/rst_objects/rfem/structure_core.html) · [对象读取](https://apidocs.dlubal.com/source/rst_methods/rfem/get_object_list.html) · [对象创建](https://apidocs.dlubal.com/source/rst_methods/rfem/create_object_list.html) · [对象更新](https://apidocs.dlubal.com/source/rst_methods/rfem/update_object_list.html) · [对象删除](https://apidocs.dlubal.com/source/rst_methods/rfem/delete_object_list.html) · [模型保存](https://apidocs.dlubal.com/source/rst_methods/rfem/save_model.html) · [模型主数据](https://apidocs.dlubal.com/source/rst_objects/rfem/base_data.html) · [Member](https://apidocs.dlubal.com/source/rst_objects/rfem/structure_core/member.html)

RFEM 工程建模资料 [截面和局部轴](https://www.dlubal.com/en/downloads-and-information/documents/online-manuals/rfem-6/004142) · [铰](https://www.dlubal.com/en/downloads-and-information/documents/online-manuals/rfem-6/000051) · [偏心](https://www.dlubal.com/en/downloads-and-information/documents/online-manuals/rfem-6/000052) · [厚度](https://www.dlubal.com/en/downloads-and-information/documents/online-manuals/rfem-6/000036) · [模型检查](https://www.dlubal.com/en/downloads-and-information/documents/online-manuals/rfem-6/000437) · [重编号](https://www.dlubal.com/en/downloads-and-information/documents/online-manuals/rfem-6/003184)

### 仓库现状与实操核对点

主仓基线为 `0e52981b`，独立插件仓基线为 `1deb4f4`。下面的实机结论引自既有验收记录。本次工作读取源码和配置，并核对设计文档。

| 层 | 已有、可复用 | 实操核对点 |
| --- | --- | --- |
| OpenDesign 主程序 | 主图通过现有中间件加载签名 Skill 并具备角色派遣工具。插件子图从签名安装读取角色指令和获准工具范围。 | 验证主智能体读到新版 Skill 后，能把适用指引交给两个签名子角色，并用实际子线程回执衔接工作。新建和重建两个案例都要证明这条路径。 |
| `rhino` 0.1.28 | 现有签名 Rhino Bridge、Python Connector、User Text、对象替换、Undo、GH 图编辑和求解回读；状态页首条记载市场版 75 项实机调用。 | 用这些工具验证构件实体、节点、分析表示和控制条件如何记录与读回。GH 预览和模型对象计数可帮助定位，最终以目标构件回读为准。 |
| `dlubal-rfem` 0.2.4 | 已有 `rfem-analyst` 与八项签名工具。`write_rfem_model` 用 10 类白名单对象创建新模型，当前实现逐对象 `create_object` 或更新新模型的同编号预置对象。执行回执保留模型 GUID 和部分失败状态。近期历史验收使用 RFEM 6.16 与 SDK 2.16.5。 | 本次核对实际装机版本、按批构建、结构对象读回、现有模型编辑、`.rf6` 保存重开，以及实际变更怎样传到 Rhino。 |

主仓证据 [当前状态](../../status.md) · [原生验收](../../development/testing.md) · [Agent 架构](../../../apps/backend/docs/agent.md) · [RFEM 验收清单](../../../apps/desktop/tests/e2e/dlubal-rfem-plugin-tauri-checklist.md) · [MCP 结构结果与准入](../../../apps/backend/src/agent/plugins/admission/tools.py)

插件源码 [Rhino 目录](https://github.com/XIAOYUGAN666/opendesign-plugins/tree/1deb4f4/plugins/rhino) · [RFEM 写入和计算](https://github.com/XIAOYUGAN666/opendesign-plugins/blob/1deb4f4/plugins/dlubal-rfem/connector/dlubal_mcp/rfem/model_operations.py) · [RFEM 工具与结果边界](https://github.com/XIAOYUGAN666/opendesign-plugins/blob/1deb4f4/plugins/dlubal-rfem/connector/dlubal_mcp/rfem/tools.py) · [执行记录](https://github.com/XIAOYUGAN666/opendesign-plugins/blob/1deb4f4/plugins/dlubal-rfem/connector/dlubal_mcp/rfem/execution.py)

### 现有工具与适用边界

| 操作 | 本地代码可复用的部分 | 使用时要核对什么 |
| --- | --- | --- |
| Rhino 读取、标识与更新实体 | `get_context` 读取模型单位及环境；对象属性工具读写 User Text；`modify_object` 对现有几何应用平移、旋转或缩放。 | RhinoCommon 有底层对象替换接口，当前 MCP `modify_object` 封装的是对原几何变换，不能传任意新 Brep 或截面参数。构件是否能再生取决于原参数来源及实际建模做法。 |
| Grasshopper 参数与 Rhino 实体 | 现有参数工具和 `gh_run_solution` 可编辑并求解定义。`GrasshopperDocument.cs` 的 `has_baked_rhino_objects` 由 Rhino 文档对象数量判断。 | GH 参数变化后的模型验收要按目标构件定位实际 Rhino 对象并核对新尺寸和标识。已有文档对象或 GH 预览只能帮助定位。McNeel 提供带目标文档、对象属性和输出对象 ID 的 Bake 接口，仍要在项目锁定的 Rhino 8/GH 版本实测；原生更新可以复用对象替换与属性读回。 |
| 建筑图面与表达 | 当前签名目录可用图层、`section_profile`、视口图像等工具检查模型和剖切几何。 | `section_profile` 的几何结果和 Rhino 原生的命名剖切、图纸布局、标注是不同的交付。完整出图及改参后图面更新以实际核对为准；按任务记录自动生成、原生操作及待完成项。 |
| 更新既有 RFEM 模型 | `write_rfem_model` 调用 `create_model`。其内部 `update_object` 处理新模型自带的默认对象。已有 `BoundApplication`、执行回执、按 GUID 查询结果和受现有权限管控的脚本入口。 | 既有模型可沿用当前授权路径，按模型 GUID 读取、修改指定对象并回读。Dlubal SDK 的 `get_object_list` 与 `update_object` / `update_object_list` 可支撑这类操作。若实际用例需要稳定结构化交付，再依据实录评估接口封装。 |
| RFEM 保存与现有对象读回 | 当前签名目录中的普通对象读取、现有对象编辑与 `.rf6` 保存尚无专用类型化入口。现有已授权 `run_rfem_script` 可针对已明确 GUID 的目标调用 SDK；`get_rfem_execution` 读取本地持久执行状态。 | 优先验证现有授权路径能否支持批量读写和原生打开保存。可复用缺口在 RFEM 插件补齐。模型检查、保存和关闭重开分别取证。 |
| 独立交付 Skill | Rhino 打包脚本复制 `skills/`。RFEM 当前打包脚本复制 `agents/` 与 `assets/`，源码还没有自身的 `skills/`。 | 阶段二按现有签名目录约定补齐 RFEM 打包，核对正文和相对资源在签名清单、市场制品和实际 Run 可读。 |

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
| 配对恢复 | 项目构件表保存成对的 Rhino/GH 与 RFEM 模型标识、已核对的版本或字段基准，以及工程 ID 对应。结合 Rhino User Text 和 RFEM 可用属性定位对象。重开或另存后，从实际文档核对定位信息，必要时更新本次 RFEM GUID 和编号。出现重号或多个匹配时，报出候选及证据供项目人员确认。 |
| 度量与参考系 | 交换使用明确 SI 值，展示按项目单位转换。记录 Rhino WCS 到项目框架、项目到 RFEM 全局轴及逆变换，分别验证长度、角、力、力矩、偏心、局部方向和起止顺序。为几何拟合、节点候选、实际合并和验收设独立有单位容差，来源由项目记录。对比尺度依项目容差，写入保留软件侧有效数值精度。 |
| 文档对象表示 | 入参区分设计与分析分类、表示角色、分析参考线/面、实体生成参数、上下游依赖、是否可回写、适配版本以及字段证据。记录截面族和尺寸、轴框架、偏置、顶底/内外约束、材料和开洞，复杂数据保留软件事实与降级原因。 |
| 工程分析表示 | 记录截面开始/结束及变截面分布，杆件方向、释放、偏心，板厚、层组与局部轴。材料使用 RFEM 回读、明确库标识/版本或已确认的工程映射。加载、支承、工况、组合、设计标准及其附加模块设置保留原归属。 |
| 两侧变化记录 | 以最后一次两边均已确认的版本或相关字段读数为差异起点，保存目标、对象范围、旧值、新值、依赖、保存与回读状态。小任务用对象读回与差异表即可完成。完整模型按项目规模使用分页或当前工具可读取的项目交付物。 |

目标端发现编号重排时先核对持久身份和参考关系，再更新定位。实体拆成多个分析段保留原实体 ID 和分段 ID，对共享材料、共享截面、荷载从属、支座、铰、开洞和构件组逐项核对影响。多个分析段的实际修改无法表达为同一物理构件时，记录受影响范围和可表达的变截面或分件方案，保留原映射直到处理方式已确定并验证。

### 5.2 字段写入方向

| 字段或决策 | 默认权威及反向更新条件 |
| --- | --- |
| 建筑轴网、标高、屋面外皮、门窗和净空 | Rhino。RFEM 的位移结果可以显示成分析叠图，设计几何移动由单独的方案确认。 |
| 设计拓扑、未变形位置、构件配置与材料意图 | Rhino 可发起。RFEM 中已实际保存的节点、拓扑、截面或材料编辑可以形成反向差异，核对几何约束、被编辑构件和连接影响后按已授权范围应用。 |
| 铰、偏心的计算定义、支承、释放、接触、荷载、工况和组合 | RFEM。Rhino 可保存预期连接与作为回读标签的分析摘要。任何更新影响这些依赖时，计划指出保留、重定位、确认或断开的项目。 |
| 截面、板厚、材料、截面方向及对齐 | 同步字段，双方都可提案。建筑约束和 RFEM 实际定义分别验收；固定顶面导致参考线与重心偏置变化时，必须反映在 RFEM 验算模型的偏心或几何上。 |
| 内力、位移、利用率与规范校核 | RFEM。附载荷/组合、方向、位置、单位、模型摘要和计算状态，可映射回 Rhino 作为视图及报告。 |

### 5.3 一次可以核对的交接

下表举例说明一根已经选中的木构件在两边需要交接什么。具体接口使用各自插件的现有类型，规模较大的交付也可以使用用户已有的构件表或项目文件。

| 来源与交付内容 | 木构件示例 |
| --- | --- |
| Rhino 构件与分析表示 | `UC01` 的稳定标识，与实体及轴线的对应；节点 `N01 → N04`；截面 `160 × 240 mm`、材料等级、截面局部方向、上表面对齐及已核对的连接意图。 |
| RFEM 建模回执 | 模型定位及杆件号、实际赋予的截面和材料、起止节点、旋转及偏心，用于确认分析假设与 Rhino 提供的表示是否一致。 |
| RFEM 实际变更 | 已保存模型中该杆件真实引用的原截面与新截面、尺寸、局部轴、偏心、涉及的工程构件 ID。写明用于比较的基准和修改后模型标识，以及受影响的共享定义、节点或相邻杆件。 |
| Rhino 修改回执 | 修改的是哪个托管构件、变更前后截面、实体重建后的参考面、屋面或洞口的几何影响，以及文件是否已保存。 |

当 RFEM 多根杆件共用同一截面定义时，修改该定义会影响引用它的杆件。只调整选定杆件时，优先为它分配已有或经确认的新截面，保留其他杆件引用。使用共享定义调整整组时，先核对全部引用者；变截面分别读取起始、终止及中间截面。回读比较包含实际截面引用、尺寸和局部轴。 [RFEM Member 字段](https://apidocs.dlubal.com/source/rst_objects/rfem/structure_core/member.html) · [截面分布与方向](https://www.dlubal.com/en/downloads-and-information/documents/online-manuals/rfem-6/004142)

### 5.4 回写基准从项目约束得出

Dlubal 允许按相对截面对齐、局部或全局坐标偏心来表达构件和分析节点的关系，还可选择铰位于节点或偏心后的杆端。由此区分三个量：建筑控制线或面、RFEM 分析参考线或面、Rhino 实体的位置与朝向。截面变大是否移动参考线、重心或实体边界，取决于当前项目已明确的约束和连接位置。 [RFEM 截面对齐与偏心](https://www.dlubal.com/en/downloads-and-information/documents/online-manuals/rfem-6/000052) · [RFEM 表面偏心](https://www.dlubal.com/en/downloads-and-information/documents/online-manuals/rfem-6/000061)

| 已确认的控制条件 | 回写时怎样检查 |
| --- | --- |
| 节点或轴线已由结构布置确定 | 保持所选参考节点或参考线，按原截面对齐方式比较新旧实体的边界变化。居中截面加深时两侧各增加一部分；原来已有偏心时核对其实际设置。 |
| 屋面外皮、楼面标高或控制面已确定 | 维持相应的控制面。实体的重心或参考面可能需要调整。核对新增偏置、檩条支承、墙板接口、梁端连接及室内净高，RFEM 侧确认实际偏心或端部几何。 |
| 净空、洞口、柱网外缘或连接面受控 | 按实际受检位置测量净距，并核对邻接件和开洞。板墙厚度变化还要确认固定的是轴线、一个面还是限定空间，保持层组和板材局部方向。 |
| 约束未确定或彼此冲突 | 分别显示保持相关基准时会产生的变化及受影响对象，由工程师确认可变的条件。既有模型可从已知对齐和已记录的工程条件提出候选。 |

新建模型时可随构件记录确认过的对齐方式。已有源模型从明示的 GH 驱动、实体测量或项目图纸核对控制条件，写入新定义后作为重建及回写依据。RFEM 返回的位移与变形图可作为检查证据，实体的设计坐标变化需另有设计依据。

### 5.5 Rhino 到 RFEM 建模，再从 RFEM 读回变更

| 交接 | 执行与继续条件 |
| --- | --- |
| Rhino → 主智能体 → RFEM | 读取已验收的 Rhino/GH 模型和构件记录。向 `rfem-analyst` 交付目标、单位与坐标转换、工程构件 ID、节点、杆或面分析几何、局部轴、截面或厚度、材料及已确认的连接信息。先核对输入完整性、重复节点、材料/截面库、面边界与实际 SDK 对象支持，再按依赖批量构建。建筑装饰保留在 Rhino 范围内，分析对象以实际建模范围为准。 |
| RFEM → 主智能体 | 读取新模型真实对象与引用，按工程构件 ID 记录 RFEM 模型及对象类型、编号和拓扑。工程 ID 是持续对应线索，RFEM 编号及当前打开的 GUID 用于本次定位。保存并重开后读回实际身份及对应关系。构件未建、缺参数或存在歧义时保留明确缺项。 |
| 修改后 RFEM → 主智能体 | RFEM 变更可以由用户在 RFEM 内编辑，也可以由获准的 RFEM 角色执行。读取确认的基准记录与当前修改后的模型，按构件 ID 计算真实差异。测试时从另存并重开的 `.rf6` 读回，以实际保存内容为准。比较实际对象引用与字段，识别共享定义及连接传播、编号变化和无法唯一映射的对象。 |
| 主智能体 → GH → Rhino | 主智能体根据第 5.2、5.4 节核对可回写范围，从构件 ID 找到 GH 参数及预期建筑基准。`grasshopper-builder` 应用参数差异并交付可定位的求解输出，`rhino-modeler` 更新并读回同一目标对象与受影响表达，按任务保存。最终比对 RFEM 实际值、GH 参数和 Rhino 测量值。 |

本次贯通两案均使用可以明确映射到 Rhino 几何参数的指定结构编辑。支座、荷载、释放、结果或仅分析用途的偏心按原软件语义保留；实际影响 Rhino 位置或尺寸时才按已确认的建筑约束处理。对无明确对应、超出当前字段支持或在双方都被改动的对象，报告局部冲突并保留其现状。测试两案使用各自的工作版本；日常对已确认配对的模型执行相同的读回与更新方法。 [Dlubal 批量创建](https://apidocs.dlubal.com/source/rst_methods/rfem/create_object_list.html) · [批量读取](https://apidocs.dlubal.com/source/rst_methods/rfem/get_object_list.html) · [批量更新](https://apidocs.dlubal.com/source/rst_methods/rfem/update_object_list.html) · [保存模型](https://apidocs.dlubal.com/source/rst_methods/rfem/save_model.html)

**实际传输。** 小批数据可随子任务消息交付，包含来源与目标标识、构件 ID、单位、几何或字段值、生成及核对状态。较大批次沿用现有可读取的项目清单或工具输出，先由接收角色验证能定位和读取一批，再扩大范围。GH 向 Rhino 交接时，用一个实际输出验证接收角色能取得几何并在指定文档落地。现有 `gh_run_solution` 返回求解状态、告警和错误，实际几何传递与写入要独立确认。若角色读不到交付物或工具缺少可用的几何路径，按第 8.2 节定位最小通用缺口。 [GH 求解返回](https://github.com/XIAOYUGAN666/opendesign-plugins/blob/1deb4f4/plugins/rhino/native/Functions/GrasshopperSolution.cs#L9)

## 6. Rhino 实机验收的两个案例

两个案例使用同一个 Rhino Skill 和第 4 节的模型标准。每轮市场安装后，在当前 OpenDesign 给每个案例各开一个新验收会话，按第 10 节选择 GPT-6.1 Terra，提交自然建模请求和案例输入，由主智能体选择 Skill、派遣角色。两案使用各自的源、目标和构件清单。交付保存至用户指定的 `02-测试模型` 目录，分别为 `云桂亭-标准参数化.3dm`、`云桂亭-标准参数化.gh` 与 `木结构凉亭-标准参数化.3dm`、`木结构凉亭-标准参数化.gh`，各配构件对应与校核记录。模型类型、构造形式和数值是案例输入及验证条件。

### 6.1 云桂亭 · 已有 Rhino 模型重建

以用户提供的 `04-云桂亭-建筑-终版.3dm` 为原件。用 Rhino 打开并核对当前文档后发起「把这份 Rhino 建筑的全部可见构造重建成可编辑的新模型，保留原件」。主智能体先派 Rhino 角色做只读盘点。原件约 980 MB，图层、几何和外部依赖以实际分页盘点为准，重建文件另存为新的目标文档。

1. **建立全量构件清单。** 在 Rhino 本地打开原件，通过 OpenDesign 读取单位、公差、图层和对象类型。按楼层、部位或图层分页检查，各视角的可见构造落到清单里。如有嵌套块或链接块，检查块定义内的构件及其实际实例位置，核对图层和可见状态。如有隐藏对象、外部引用或可用的原 GH 定义，记录它们与建筑的关系。确认实际构造后再确定构件类别。 [McNeel 块和实例](https://docs.mcneel.com/rhino/8/help/en-us/commands/block.htm)
2. **提取可追溯的生成条件。** 用原模型、可用设计资料和实测值确定建筑基准，再逐类提取轮廓、截面、局部坐标、连接或附着位置、重复规则和可调尺寸。常规构件用定位线、截面或边界生成，重复细部用共享定义加实例参数，独特细部按实测轮廓、剖面或控制点重建。区分已测、用户确认、推定和缺失，记录拟合容差及需要补证的部位。
3. **生成整座建筑并逐项对应。** 在新 GH 定义里按建筑基准、构件和细部的依赖关系求解，将实际几何写入新的 `.3dm`。覆盖清单逐项记录来源定位、GH 生成关系和目标对象编号。源对象与新构件允许拆分、合并或共享定义，记录实际关系。分析线或参考面单独从相关构件的几何和参数派生。未能生成或仍待核对的可见构造保持未验收。
4. **逐类验证后交付。** 用原件和新模型对照各类构造的外形、位置、数量和连接，按对应条目核对轮廓、剖面、标高、净距及适用容差。关闭原件后仅加载交付定义及其依赖，在新目标文档重新生成，核对清单中的全部输出。再验证建筑基准变更引起的关联更新，并按不同生成方式验证代表构件的自身参数。若多个实例同用一套规则，改参验证该规则，核对全部实例的编号、定位和输出。确认实际 Rhino 几何及其与分析表示的关系，保留原件及验收记录。

### 6.2 木结构凉亭 · 从零在 Rhino 新建模型

发起「在 Rhino 里从零做一个木结构凉亭」，随任务给出下表中的案例设计条件，让主智能体在首次写入前确认范围、基准、构件、表达和可编辑参数。该请求从零进入，可在可确认的新目标文档开始。验收基线为开放式四柱方亭及单檐四坡攒尖屋面，带台基、柱、圈梁、斜撑、角梁、椽条、屋面面层和屋顶交汇节点。数值用于几何和改参核对，实际结构选型留到后续分析。

| 参数组 | 方案输入或派生规则 |
| --- | --- |
| 建筑基准 | Rhino 模型单位 mm。台基中心为平面原点，台基顶为 +0。暂定台基 4200 × 4200、厚 150。X、Y 两向柱轴跨度均为 3600，四柱位于 `(±1800, ±1800)`。 |
| 柱梁及斜撑 | 暂定柱截面 180 × 180、圈梁截面 140 × 240、斜撑截面 100 × 140。圈梁顶标高 +2700；梁底、柱顶和斜撑的端点按定位及连接关系推导。斜撑位置按梁柱局部坐标和端部定位生成。 |
| 屋架 | 四坡屋面的承托参考面经过相应柱轴线处圈梁顶部定位线，坡度 30°。初始出檐为柱轴线外 450，屋面参考线在檐口处的方形投影为 4500 × 4500。参考面自支承线往外降低、自支承线往中心升高；实际椽条、角梁、面层据该参考面及截面/厚度生成，明确各自装配面。 |
| 椽条、屋面及交接 | 暂定角梁 120 × 200、普通椽 60 × 140，屋面面层厚 30，厚度方向用本坡面法向。椽条间距为可调参数，初取 450，端部止于角梁或屋顶交汇区域。按构件编号输出柱、梁、斜撑、角梁及普通椽的位置、截面及连接意图。 |
| 构件编号 | 层级分组涵盖台基、柱、圈梁、斜撑、角梁、椽条和屋面。构件编号作为 GH 数据与 Rhino 对象的共同标识，屋面或装饰的分析角色按方案说明。 |
| 建筑表达 | 根据模型组织基准、主体、屋面及实际采用的细部和材质。以平面、立面和关键剖面核对柱网、立面高度、出檐和屋面构造，以三维视图和构件清单核对细部的位置与附着。场地、室内及机电等分类按案例实际范围记录。 |

用参数试改验证方案质量。将出檐从 450 改为 600，核对屋面参考檐口投影由 4500 × 4500 变为 4800 × 4800，柱网保持 3600；按固定圈梁顶及坡度的约定，参考檐口标高降低约 86.6 mm。还原出檐后，将指定圈梁组从 140 × 240 改为 140 × 260，保持梁顶 +2700，核对梁底标高由 +2460 变为 +2440，以及相邻柱梁和斜撑端点、实体新旧对应。把这些变更保存、重开并回读，记录所选参数在 GH 和新 Rhino 模型里的位置。

移交 RFEM 前，两个案例均恢复各自已验收的 Rhino/GH 建模基线，保存、重开并核对参数、实体和清单一致。木凉亭基线使用表中的初始出檐 450 mm 和圈梁 140 × 240 mm。云桂亭基线以原件对照通过的重建版为准。改参验证的数值及截图留在验收记录。

### 6.3 通过 OpenDesign 执行的顺序

| 顺序 | 实机操作及证据 |
| --- | --- |
| 分别开新会话 | 当前安装版本和 Rhino 原生连接通过第 11 节核对后，用 GPT-6.1 Terra 分别启动两个案例。从已有模型重建时选择本案原件，从零新建时提供本案设计条件。记录主 Run、市场安装版本与每案输入。自动匹配验收采用自然请求。 |
| 锁定源与新目标 | 主智能体确定需求、源与产物范围，派 `rhino-modeler` 核对当前 Rhino 文档、单位、坐标和新目标。已有模型时只读盘点和测量原件，交回可追溯的构造与测量依据。从零新建时交回目标和基准。 |
| 建立参数和求解 | 主智能体把已核对的输入交给 `grasshopper-builder`，由其确认新的 GH 定义和目标 Rhino 上下文，建图、设参、求解并读回。按构件清单交回输出定位、编号、几何预期、适用的分析表示和待解决项。 |
| 写入与保存 | 主智能体确认 GH 结果能由 Rhino 侧定位和实际使用后，续派 `rhino-modeler`，由其核对目标、写入实际对象与属性并保存 `.3dm`。`grasshopper-builder` 保存并读回 `.gh`。主智能体核对两份文件对应同一模型基线。当前工具目录中的新文档、按构件 Bake 及保存能力待实机核对，见第 8.2 节。 |
| 重开、改参及留证 | 两个角色重开各自文件并交回版本与状态。主智能体每次发出一项明确改动并列出保持量。GH 角色改参、求解、读回后交新结果，Rhino 角色照对应关系更新并独立复测。云桂亭须在原件关闭后重新生成。保存并再次重开核对生效结果后，主智能体归档模型、交接和 R1–R8 证据。 |

[GH 文档保存 API](https://developer.rhino3d.com/api/grasshopper/html/M_Grasshopper_Kernel_GH_DocumentIO_SaveQuiet.htm) · [Rhino 文档 API](https://developer.rhino3d.com/api/rhinocommon/type/rhino.rhinodoc/) · [Rhino 签名工具目录](https://github.com/XIAOYUGAN666/opendesign-plugins/blob/1deb4f4/published/rhino/tool-preview.json)

## 7. 联动任务中的核对和恢复

下列要求针对实际配对与变更操作。单软件建模、求解、查看结果等任务按该软件的原有工具和项目设置运行。

| 情况 | 本场景需要记录的事实 |
| --- | --- |
| 用户只要建模、查询或比较 | 完成用户请求的对应部分，呈现构件或差异即可。需要联动写入时，显示准备修改的目标、对象和建筑或分析影响，依照现有权限及用户意图执行。 |
| 现有模型首次配对或缺少比较基准 | 从用户选定的实际模型和工程构件编号建立对应。已有明确指定的同步字段可比较两端当前值并按授权应用。需要判断历史差异或确认覆盖关系时，使用可核实的旧值或基准，保留其他待确认项。 |
| 两边都有人编辑或现场目标切换 | 在写入前对照最后确认基准和当前目标字段。目标已达到拟应用值时回报已一致。目标有同字段独立改动、引用冲突或对象去向不明时保留该项并列出影响；与之无依赖的已授权项可继续。 |
| 写入已完成 | 由修改方读回受影响对象，记录实际值与保存状态。双方都已核对保存后，更新配对记录中的共同基准。任何一侧的分析输入变化时，标明旧结果已经对应哪个基准、是否需要重算。 |
| 连接失败或执行情况不确定 | 先用原执行回执及原软件确认已写、未写和未知范围。实际后条件已经满足的部分沿用；明确未执行的部分才重试。保留仍未知的项目与证据。Rhino Undo 与 RFEM 的模型修改分别核对。 |

在已启用联动的工程文件上保留构件对应及最近一次核对的状态，以便关闭重开后继续比较。具体保存格式由软件插件设计，其余任务沿用原有保存流程。

## 8. 各插件的 Skill 与角色设计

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

**主智能体怎么交接。** 主智能体通过现有 `spawn_agent` 选择已发现的签名角色，用 `followup_task` 在同一验收会话续派，用现有任务状态与回执确认前序工作后再推进。每份任务写清动作、当前模型或定义标识、需要处理的构件、单位、公差、基准、适用 Skill 条款及预期的读回。按需附上实测记录或受控可访问的清单，大模型可以分批。交接不要求新的数据协议。 [现有协作工具](../../../apps/backend/src/agent/subagents/collaboration/tools.py#L167)

| 交接方向 | 主智能体实际传递的信息与继续条件 |
| --- | --- |
| `rhino-modeler` → `grasshopper-builder` | 交接 Rhino 源或新目标的已确认标识、单位、公差及坐标基准。重建增加来源定位、构件 ID、测量值、附着关系和未决输入；新建增加用户意图、设计条件与准备采用的参数。主智能体验证本批输入可定位、可建模，再派发建图。 |
| `grasshopper-builder` → `rhino-modeler` | 交接实际求解的 GH 定义或图标识、参数名称和值、可定位且可实际使用的输出、构件 ID 及预期几何，适用时交接分析表示。主智能体确认输出对应本次求解与当前目标 Rhino 文档，再派发写入。显示预览或口头描述的结果仍须核对实际几何传递路径。 |
| `rhino-modeler` → 主智能体 | 交回实际 Rhino 对象 ID、构件对应、尺寸、数量、适用表达和 `.3dm` 保存状态。主智能体与 GH 角色返回的 `.gh` 状态和求解结果对照。若需改参，交代旧值、新值、会变化和必须保持的项。Rhino 一侧发现偏差时，根据回执决定回到 GH 修正规则或复核写入。 |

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

### 8.4 RFEM「结构建模」与 `rfem-analyst`

RFEM 插件增加「结构建模」（`structural-modeling`）。将创建、编辑和读回结构模型作为一个可独立使用的工作单元。来自 Rhino 的分析数据是可选输入之一，其他任务也可提供结构尺寸、构件表或已打开的 RFEM 模型。主智能体按意图加载正文与相关参考，再给现有 `rfem-analyst` 派发本软件工作。 [Agent Skills 工作单元与参考资料](https://agentskills.io/skill-creation/best-practices#design-coherent-units) · [RFEM 已有角色](https://github.com/XIAOYUGAN666/opendesign-plugins/blob/1deb4f4/plugins/dlubal-rfem/agents/rfem-analyst.md)

```yaml
---
name: structural-modeling
description: 在 Dlubal RFEM 中创建或修改结构模型、核对实际对象及其引用，或准备结构变更数据用于与其他设计模型同步时使用。
metadata:
  display-name: 结构建模
---
```

| 文件 | 内容与使用时机 |
| --- | --- |
| `SKILL.md` | 识别新建、编辑和已改模型读回三种任务。指引主智能体核对输入、目标、用户指定的操作与验证范围，派发并收集 RFEM 结果。联动时按第 5.5 节转交适用字段。 |
| `references/model-mapping.md` | 创建模型或核对对象关系时读。包含单位与轴向、节点与线、杆与面、材料截面、连接、编号映射、批量依赖和部分失败回读。 |
| `references/model-changes.md` | 编辑现有模型、保存重开、比较并准备回传时读。包含共享引用、基准选择、实际对象和差异证据、受影响范围、冲突及未确认对象的处置。 |
| `agents/rfem-analyst.md` | 补齐现有角色的任务输入、明确目标模型、批量建模、指定编辑、保存重开、实际回执。保持 `model: inherit` 和既有 RFEM 工具授权机制。已有独立求解与读结果能力按用户请求使用。 |

`rfem-analyst` 接收主智能体传来的适用规则、目标、工程构件 ID 和应返回的证据。它负责 RFEM 模型创建、编辑、读取、保存状态与差异，回执带目标 GUID、对象号和实际字段，必要时附原执行 ID 及未完成范围。主智能体负责跨软件配对及派发，`grasshopper-builder` 与 `rhino-modeler` 继续负责各自文档。案例名、对照另存规则、测试模型选择及订阅额度只进入验收文档和当轮测试指令。

## 9. 三阶段需要改动的项目文件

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

以上为阶段一规划新增的 Rhino Skill 文件。阶段二新增下面的 RFEM Skill，阶段三按实际复测结果修订已经新增的说明及必要通用能力。

```text
opendesign-plugins/plugins/dlubal-rfem/skills/structural-modeling/
├── SKILL.md
└── references/
    ├── model-mapping.md
    └── model-changes.md
```

发布实测版时更新相应插件版本，并用现有发行流程生成对应文件。以下路径相对于 `opendesign-plugins` 仓库根。

| 文件 | 变更用途 |
| --- | --- |
| `plugins/rhino/agents/rhino-modeler.md` | 补齐调查测量、接收 GH 输出、Rhino 写入与保存、实测回执及阻塞处理。 |
| `plugins/rhino/agents/grasshopper-builder.md` | 补齐接收基准和构件条件、建立并保存 GH 定义、求解读回及输出交接。 |
| `plugins/dlubal-rfem/agents/rfem-analyst.md` | 补齐 RFEM 建模、现有模型读改、保存及回传交接指引。 |
| `plugins/dlubal-rfem/connector/scripts/build_plugin.py`、`plugins/dlubal-rfem/connector/tests/test_packaging_contract.py` | 让 RFEM 发行制品包含自己的 `skills/`，验证正文、引用资源和清单。 |
| `plugins/rhino/plugin.json` | 更新 Rhino 插件本轮的发行版本。 |
| `plugins/rhino/packaging/release-input.json` | 由现有脚本从根清单和发行序列重新生成。 |
| `plugins/dlubal-rfem/plugin.json`、`plugins/dlubal-rfem/connector/pyproject.toml`、`plugins/dlubal-rfem/connector/uv.lock`、`plugins/dlubal-rfem/packaging/release-input.json`、`plugins/dlubal-rfem/connector/packaging/release-input.json` | 按现有版本校验和生成流程更新 RFEM 发行输入。 |
| 当前发布包的 `published/rhino/` 或 `published/dlubal-rfem/`，以及 `.agents/plugins/marketplace.json`、`.agents/plugins/marketplace.snapshot.json`、`.agents/plugins/marketplace.agent.snapshot.json` | 按阶段从签名制品生成正式发行视图，和市场索引、两个快照在同一提交发布。 |

若实机确认现有工具有通用能力缺口，再将实际受影响的连接器文件记入本节。发布步骤和授权沿用独立插件仓库已有流程。 [插件发行说明](https://github.com/XIAOYUGAN666/opendesign-plugins/blob/1deb4f4/docs/releasing.md#final-publication-and-failure-preservation)

## 10. 三阶段验收

正式市场版本的两条建模路线及实机回归使用 OpenDesign 模型选择器中的 **GPT-6.1 Terra**（`openai:gpt-6.1-terra`）。两个案例各自在发送前确认所选模型，同一组对比复测沿用已记录的推理强度。`rhino-modeler` 与 `grasshopper-builder` 沿用 `model: inherit`，派遣时省略模型覆盖。证据包括主 Run 和两个角色实际模型及推理强度，模型菜单只证明选择。若实际使用了其他模型，以 Terra 重跑对应验收。Terra 是本项目的验收条件，通用 Skill 与角色仍用现有模型选择机制。 [OpenDesign 模型目录](../../../apps/backend/src/agent/models/catalog.py#L13) · [角色模型选择](../../../apps/backend/src/agent/subagents/collaboration/model.py#L14)

| 编号 | 验收点 | 通过条件 |
| --- | --- | --- |
| R1 | 云桂亭原件与全量清单确认 | OpenDesign 实际读取用户给定模型，记录单位、图层、对象、嵌套实例、测量依据及全部可见构造的清单，注明独立参照的用途。对比转换前后的原件指纹。 |
| R2 | 云桂亭全量参数化重建 | 清单内每项可见构造都有已核对的 GH 生成关系和新 `.3dm` 对象。按适用的轮廓、剖面、标高、数量、位置和容差分类比对。任何遗漏、静态复制、仅引用源几何或尚未核对的构造均为验收缺项。 |
| R3 | 木凉亭从零在 Rhino 新建 | 从简短建模意图进入，在写入几何前建立基准和可编辑条件。第 6.2 节定义的全部可见构造均由 GH 生成并写入 Rhino。用相应平面、立面、剖面与模型回读核对柱轴跨度、出檐投影、屋面坡度、标高和构造关系。 |
| R4 | 重开后仍可编辑 | 分别保存并重开两套新 Rhino 和 GH 文件。云桂亭在原件关闭的情况下按第 6.1 节测试建筑基准和不同生成方式的局部改参，覆盖各类细部的参数和附着关系。木凉亭执行出檐及圈梁改参。核对实际几何、受影响的建筑表达和适用的分析表示，重复写入同一变更后核对对象数量和身份。 |
| R5 | 结构数据可读 | 逐项核对参与分析的实体编号、GH 生成输入和分析轴线/参考面，以及单位、坐标、局部轴、截面/厚度和对象关系。其余可见构造以建筑输出、编号与生成关系完成验收。 |
| R6 | Rhino Skill 可用且适用范围正确 | 候选包可发现并加载「参数化建模」，按正文指引读取资料及模板。第 6.1 和 6.2 节的两条自然请求分别命中对应入口，以实机操作留证。用其他类型的新建请求检查共用方法是否可触发，例如“在 Rhino 里做一个尺寸可改的支架”。用“查看当前 Rhino 视口”检查查询仍可直接完成。 |
| R7 | 正式市场分发闭环 | 通过真实 OpenDesign 桌面市场刷新并下载、安装或更新最终签名 Rhino 包。核对市场推荐版本、安装版本、包摘要、Skill 名称与资源、当前 Run 实际加载的版本一致。正常启用并连上真实 Rhino/GH 后，在该版本上完成两个案例的验收。 |
| R8 | 主智能体派遣与两角色交接 | 在两个案例的实际 OpenDesign 会话追溯主智能体如何把 Skill 指引交给两名子智能体、如何使用 Rhino 盘点或基准建立 GH 定义、如何把 GH 输出交回 Rhino 写入和独立读回。核对主 Run 与子任务的 GPT-6.1 Terra 实际模型、派遣顺序、角色分工、目标及构件编号，以实际子任务消息、工具回执和文件为证。写入条件变化或结果未知时，先核对状态再继续。 |

本阶段的验收证据来自 OpenDesign 会话、原生 Rhino/GH 中的实际模型、保存重开与回读。测试前后核对工程文件和当前文档身份。Skill 正文保留两条路线共用且经实际验证的方法，模型各自的尺寸和特殊处置记录在工程案例。文档从仓库根执行 `pwsh -NoProfile -File scripts/check-docs.ps1` 与 `git diff --check`。

### 阶段衔接与 RFEM 联动验收

R1–R8 与两个 Rhino 基准模型均完成后，才执行 RFEM 插件开发和实测。两份 RFEM 基准都完成后，再做修改与回传。阶段二、三沿用 GPT-6.1 Terra，并记录新增 RFEM 角色与参与回传的两名 Rhino 角色的实际模型。

| 编号 | 验收点 | 通过条件 |
| --- | --- | --- |
| R9 | RFEM Skill 与既有角色市场交付 | 从市场安装阶段二的 RFEM 包。OpenDesign 能发现「结构建模」、读取其参考、派发同版的 `rfem-analyst`，在 Terra 的新 Run 读回所用工具和目标连接。用独立 RFEM 请求验证已打开模型的定位和对象读取可以单独使用。 |
| R10 | 两份对应 RFEM 基准 | 两案分别由已验收 Rhino 的分析表示建立实际 `.rf6`。将实际对象、编号和引用与已确认的结构构件清单逐项对照，保存重开后核对模型身份及映射。必需结构对象或引用缺失计入未通过项，约定仅做几何联动且尚未确定的分析输入独立登记。 |
| R11 | 两份 RFEM 修改版 | 对每案做一项能映射到 Rhino 的指定结构编辑，另存后重开，按实际对象和引用读回差异。测试至少含一次从 RFEM 原生界面作出的修改，验证可从已修改模型读取。 |
| R12 | 两份 Rhino 回传版 | 从 R11 的两个实际修改后的 RFEM 模型读回差异，通过原先映射更新 GH 参数及真实 Rhino 实体，另存并重开，核对修改值、应保持的基准及未改构件。 |
| R13 | 八个模型对照与交付 | 两案各保留 Rhino 基准、RFEM 基准、RFEM 修改版、Rhino 回传版，以及能按构件编号查看的前后值、应保持项和量测结果。四个基准及配套定义保持与阶段移交时一致，正常工作流按授权直接更新指定模型。最终使用的 Rhino 与 RFEM 安装版本均有可追溯的联合验收证据。 |

每个 Rhino 模型有自己的配套 `.gh`。八个模型是两案的验收版本数，`.gh`、构件清单和校核记录是各版本的配套文件，用户提供的云桂亭源模型作为输入保留。

## 11. 发布、安装与桌面实测循环

发布和验收由任务执行者在当前会话完成。实际建模在 OpenDesign 内通过主智能体派遣两名子智能体执行。先盘点云桂亭全部可见构造，并从木凉亭的建模意图确定新模型的基准、参数、构造与表达。初步实操用于核对新 Rhino/GH 目标、按构件写入和成对保存的能力，以及修订 Skill 与角色指引。每个进入市场实测的修订版均按以下流程验证实际制品。

### 11.1 从源码到市场制品

1. **修订与构建。** 在 Rhino 插件源码中修改 Skill 正文、必要资源和两份角色说明。核对触发描述、相对资源链接、角色工具范围以及对应文件能否进入包。按独立仓库的构建与验证命令执行，使用本轮版本和发行序列构建，记录源码提交、发行版本、归档 SHA-256 和文件清单摘要。涉及连接器或 Bridge 的变更，运行所属项目的相应检查。
2. **签名与发布。** 按现有发布流程准备制品、签名回执和市场更新，以实际可匿名下载的归档校验长度和摘要，再发布对应的市场索引、签名快照和投影。核对市场所指提交与本轮审核的制品一致。签名草稿、源码目录及本地候选的结果分别记作开发证据。实际市场下载只对正式市场上可用的版本取证。 [插件发行说明](https://github.com/XIAOYUGAN666/opendesign-plugins/blob/1deb4f4/docs/releasing.md#final-publication-and-failure-preservation)
3. **从桌面重新安装测试版本。** 在当前开发测试环境打开修改后的 OpenDesign，用正式市场发现并下载本轮版本。按当前安装状态执行安装或更新，读取安装终态和实际版本。完成启用和真实软件连接后开启新 Run，确认主智能体能读到本轮 Skill 与资源、发现同版本的两个角色并派遣任务。检查 Rhino 原生 Bridge 的实际加载状态与共享组件占用。 [OpenDesign 插件交付](../../architecture/plugin-delivery.md)

### 11.2 实际操作与取证

| 入口 | 执行和取证 |
| --- | --- |
| **Tauri MCP** | 连接实际 OpenDesign 开发态的本地调试 Bridge，在真实 WebView 操作市场刷新、选版、下载或更新、启用、查看包内 Skill。验收会话选择 GPT-6.1 Terra 后发送请求，记录界面选择和实际 Run 模型。市场版本、进度、终态及错误用安装与 Run 回执对照。连接地址按本轮运行发现。 |
| **agent-desktop** | 读取 Windows 原生窗口和对话框，核对 Rhino 与 Grasshopper 实例、打开和保存的目标文档、原生提示及重开状态。每次写入前核对窗口和目标，操作后读回。 |
| **OpenDesign 的子任务、Rhino MCP 与原生文件** | 核对主智能体实际派遣、两名子智能体的关联任务及交接回执。由角色执行测量、建图、生成、写入和改参，以对象 ID、编号、量值、更新后的图面或适用分析表示、实际文件保存及重开为证据。 |

Tauri MCP 是开发态桥接工具，正式分发使用相同的签名市场和安装流程。 [Tauri 开发态 MCP](../../../apps/desktop/docs/tauri-engineering.md#开发态-tauri-mcp-bridge) · [Rhino 实机验收清单](../../../apps/desktop/tests/e2e/rhino-plugin-tauri-checklist.md)

### 11.3 每轮市场安装后的复测范围

| 顺序 | 复测内容与通过条件 |
| --- | --- |
| 1. 确认实际安装版本 | 从当前桌面市场刷新、下载并安装或更新，等待安装终态；核对市场提交、包版本与归档摘要。确认已启用、Rhino/GH 可连接、实际 Bridge 对应本轮包。按现有方式处理需要重启的进程，确认本轮 Skill 资料及两个角色可用。 |
| 2. 用 Terra 复测上一轮失败项 | 准备原输入与已知基线，为两个案例分别开新验收会话。核对主 Run 与两个角色实际使用 Terra。优先按同一输入和复现步骤跑上轮失败项，比较实际输出及目标文档状态。首轮先跑木凉亭再跑云桂亭，建立两案验收基线。 |
| 3. 两个入口都检查 | 木凉亭检查从零入口、实际派遣、出檐改参和 Rhino 回读。云桂亭检查已有模型入口、只读定位原件，从上轮清单选一个可重复的构件批次验证「测量 → GH 重建 → Rhino 写入与测量」，同时覆盖本轮受影响的复杂构造和修复项。每个案例都走实际交接和回读。已有基线用于复测，输出写入已确认的目标。 |
| 4. 按修改影响扩大范围 | Skill 入口与角色指令变更复验匹配和实际交接。涉及目标定位、编号、生成、写入或保存的共用能力时，两案均复验受影响构件与文件，实测重开和重复写入。发生参数或构造变化时，以第 6 节对应案例的预期作比较。 |
| 5. 最终同版全量验收 | 用同一最终市场版和 Terra 从自然请求复验两案，按第 10 节完成对应 R1–R8。云桂亭全量覆盖、原件关闭后重建，木凉亭从零生成并执行两项改参。以实际主子 Run、两套项目文件、构件清单与复测量值为证。 |

上述步骤使用本轮安装后的新 Run。两案共用同一 Rhino 实例时，先结束一案的写入并核对保存状态，再切换并确认下一案的 Rhino 与 GH 目标。记录每案所用的原件或验收基线、目标文件对应与结果。代表构件批次的结果适用于本轮复测，云桂亭全量完成以最终清单为准。

### 11.4 失败后修订与复测

每轮维护一份简明验收记录，关联市场提交、插件版本及归档摘要、安装操作、主 Run 和子任务的实际模型及推理强度、文件版本、测量结果和项目状态。模型不可用或实际选用了其他模型时，从现有模型配置与 Run 证据定位后以 Terra 重跑。下载、安装或写入结果不明确时，先读回当前安装或目标文档及构件状态，再决定继续原操作、重新尝试或修订。分清问题属于签名与分发、桌面显示、Skill 指引、角色交接和能力、连接器或模型数据，在相应位置修复。Skill、角色或制品发生变化后，重新走发布与安装流程。Rhino 按第 11.3 节、RFEM 按第 11.5 节复测。记录经排查仍需外部处理的具体阻塞及尚未通过的验收项。

### 11.5 RFEM 市场回装与有限 API 额度下的验证

阶段二、三沿用第 11.1、11.2 节的正式市场路径，发布范围以实际修改的插件为准。每次回装 RFEM 后，先核对签名安装、Skill 资源、角色及 Terra 新 Run，再按本轮改动复测实际场景。阶段二先用木凉亭验证最小有代表性的结构批次，核对实际结果和消耗后继续完成该模型，再建云桂亭。阶段三复用阶段二保存后的对应关系和基准回读，针对变更范围复测。对仅涉及角色说明、资源或发行的修订，先通过无工程连接的检查定位问题，真实 RFEM 复测使用可证明该改动的最小范围。最终两个基准与两个回传对照都须有实际保存回读证据，并记录所用市场版本。

阶段三若更新任一插件，以最终实际安装的两个插件版本验证两案联合回传。先检查变化是否影响早先验收的模型输入、对象对应、参数生成或文档保存。受影响的基准与关联步骤重新验收并核对交付物；可沿用的实测证据注明对应文件、版本及适用范围。模型建立、保存和改参均在经核对的目标上进行，市场回装后的试验产物单独归属本轮，已完成阶段的基准供对照。

Dlubal 官方订阅按 `Core` 方法调用计入月度额度，`Service` 请求单独跟踪。已调用的 Core 方法即使返回错误也计入用量。`get_subscription_info` 属于 Service，执行时可用官方 Extranet 的 API & Cloud 或现有授权的 Service 查询核对剩余。一个 MCP 工具调用可能发出多个 SDK 请求。建模前根据实际对象及已确认 SDK 列表能力估算，优先批量创建、读取和更新，计入模型定位、初始化、截面护栏读回、保存重开及失败核对的开销。未知写入先查本地执行 ID，再对明确模型有针对性地读回。额度分配、预留和达到上限时的处理只用于本次验收，见实施计划。 [Dlubal 订阅计量](https://apidocs.dlubal.com/pricing.html) · [订阅信息方法](https://apidocs.dlubal.com/source/rst_methods/rfem/get_subscription_info.html) · [RFEM 本地执行记录工具](https://github.com/XIAOYUGAN666/opendesign-plugins/blob/1deb4f4/plugins/dlubal-rfem/connector/dlubal_mcp/rfem/tools.py#L89)

## 12. 完成后清理与保留

三阶段 R1–R13 全部通过后，把 Rhino 和 RFEM 的发布身份、可重现的验收步骤、最终结果及已确认的长期行为收敛到已有验收记录和相关长期文档。工程原件、八个最终验收模型及配套 `.gh`、构件清单和差异记录留在工程项目。正式发布及其签名证据保留在现有发行记录中。

随后清理本任务产生的废弃 Spec 或 Plan 草稿、重复截图和过程日志、临时候选包与解包目录、已替代的试验模型，以及测试专用临时配置或会话。先确认必要证据已归档、相关安装和 Run 已结束、待清理项由本任务产生，再按现有工具释放或删除。检查主仓和插件仓的工作区、测试临时目录及安装状态，保留最终验收所需文件和现有用户内容。本 Spec 的结论移入长期记录并完成交接后清理该过程文档。 [文档治理](../../governance.md)
