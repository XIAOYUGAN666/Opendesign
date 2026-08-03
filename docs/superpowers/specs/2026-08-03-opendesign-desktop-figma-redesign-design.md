# OpenDesign 桌面端 Figma 重设计规格

- Owner: OpenDesign Team
- Status: Design approved; written spec pending user review
- Date: 2026-08-03
- Product file: `Desktop UI UX` (`VVtksH7vuLAVTlOCavVa8s`)
- Design-system file: new Figma file named `UI Library`

## 1. 文档地位

本规格记录用户逐节确认并最终批准的 OpenDesign Windows 桌面端 Figma 重设计方案。它是后续 Figma 执行计划的事实源，但不是执行计划本身；在用户审阅并确认本文档之前，不开始准备 Figma 计划，也不修改任何 Figma 文件。

本规格取代 `docs/superpowers/specs/2026-08-03-opendesign-windows-desktop-ui-design.md` 对本次 Figma 目标、组件来源、文件结构、页面范围、布局、主题和交互的约束。历史文档保留用于追溯，不删除、不改写。

## 2. 目标

重新设计 OpenDesign Windows 桌面端，使它成为面向工程任务的 AI Agent 工作台，并形成可供后续前端开发长期消费的 Figma 设计系统。

具体目标：

1. 围绕“任务 → 执行 → 授权 → 继续 → 结果”形成清晰主线。
2. 让用户理解 Agent 正在做什么、当前是否需要介入、任务为什么停止以及下一步能做什么。
3. 降低 LangGraph、MCP、Tool Call、Interrupt 等实现术语在普通界面中的暴露程度。
4. 以当前代码、架构文档和真实运行状态为功能事实源，不把尚未实现的能力设计成已完成能力。
5. 以 Obra shadcn/ui kit 为唯一基础设计系统，严格遵循其“独立 Library 文件 → 发布 → 产品文件消费”的推荐工作流。
6. 为全部核心页面提供 Light 与 Dark 两个主题版本。

## 3. 事实源与参考边界

发生冲突时按以下优先级处理：

1. 当前代码、正式产品定位、当前架构文档和真实运行状态：功能与状态事实源。
2. Obra shadcn/ui kit community edition 1.6.0：变量、样式、组件、主题和设计系统事实源。
3. Obra Community 文件 `1514746685758799870`：产品视觉、布局和交互质量标准。
4. `MCP Apps for Claude (Community)`：只研究桌面端信息架构、层级与空间组织。

参考文件：

- 产品文件：[Desktop UI UX](https://www.figma.com/design/VVtksH7vuLAVTlOCavVa8s/Desktop-UI-UX?node-id=0-1&p=f&m=dev)
- Obra 源文件：[Obra shadcn/ui kit community edition 1.6.0](https://www.figma.com/design/YuluzWgcf2p86APcaHFsVG/Obra-shadcn-ui-kit-community-edition--1.6.0---Community-?node-id=842-49174&p=f&t=7Pq4xlhiMzyxZ6Pz-0)
- Obra Community 页面：[1514746685758799870](https://www.figma.com/community/file/1514746685758799870)
- 结构研究参考：[MCP Apps for Claude (Community)](https://www.figma.com/design/3SGacpfROj3tJ7dLwiQ3kv/MCP-Apps-for-Claude--Community-?m=dev)

边界：

- Obra 源文件 URL 中的 `842:49174` 只是 Accordion 文档页入口；复制范围是整个 Obra 文件，不是该节点。
- Claude 套件不提供变量、组件、颜色、字体、图标、文案或资产。
- 不复制 Claude 或 Anthropic 品牌元素。
- 所有 Current 与 Proposed 行为必须在 Figma 标注中明确区分。

## 4. Figma 文件架构

### 4.1 `UI Library`

新建独立 Figma 文件，名称必须是 `UI Library`。它是变量、样式、基础组件和 OpenDesign 复用组件的唯一来源。

页面结构：

1. `Cover / Guide / License`
2. `Colors`
3. `Typography`
4. `Icons`
5. `Shadows`
6. `Obra Components`
7. `OpenDesign / Shell & Navigation`
8. `OpenDesign / Conversation`
9. `OpenDesign / Task Status`
10. `OpenDesign / Approval`
11. `OpenDesign / Connectors`
12. `OpenDesign / Settings`
13. `Internal`

Library 规则：

- 删除 Obra 的蓝色说明画板，但保留 MIT License、必要署名和 Library 使用说明。
- Library 内部不得依赖外部变量、样式或组件。
- 主题通过变量模式切换，不复制 Light/Dark 两套组件。
- 优先使用 Slot、嵌套实例、组件属性和 Instance Swap。
- 间距、圆角、颜色、阴影和尺寸尽量绑定变量。
- 只使用 Lucide 图标。
- 产品业务组件可以封装 Obra 基础组件，但不 detach 后重复维护相同基础组件。

### 4.2 `Desktop UI UX`

现有 `Desktop UI UX` 只作为产品页面和交互原型文件。它消费已发布的 `UI Library`，不在本文件中复制或新建平行变量体系。

页面结构：

1. `Cover & Flow Map`
2. `Light Screens`
3. `Dark Screens`
4. `Prototype / Task Flow`
5. `Prototype / Connector Flow`
6. `Prototype / Task Management`
7. `Explorations / Archive`

本次执行由 Agent 复制、发布 `UI Library` 并在 `Desktop UI UX` 启用该 Library；最终交付会附上用户以后手动发布、启用和接受更新的维护步骤。

## 5. Obra 迁移范围

`UI Library` 必须复刻 Obra 的全部变量、基础样式与完整组件系统，而不是只挑选当前屏幕需要的少数组件。

### 5.1 变量

共 12 个集合、564 个变量：

| 集合 | 数量 | 要求 |
|---|---:|---|
| Raw Colors | 244 | 保留原始色阶、名称和代码映射 |
| Radii | 10 | 保留语义关系和作用域 |
| Spacing | 27 | 保留语义间距与 Alias |
| Semantic | 54 | 保留 `shadcn` / `shadcn-dark` 模式 |
| Typography | 58 | 保留排版变量、类型和作用域 |
| Shadows | 51 | 保留阴影结构及 Alias |
| Separator | 0 | 保留集合本身，不伪造变量 |
| Absolute Spacing | 37 | 保留绝对值层 |
| Absolute Radii | 10 | 保留绝对值层 |
| Chart | 11 | 保留 Light/Dark 模式 |
| Brand | 28 | 保留 Obra 原始结构；产品不新增自定义蓝色体系 |
| Alpha | 34 | 保留透明度语义 |

每个变量必须保留并核对：

- 名称与层级
- 类型
- Scope
- 模式
- Alias 关系
- 数值或颜色值
- Code Syntax

### 5.2 样式

- 18 个文字样式全部迁移。
- 10 个效果样式全部迁移。
- 迁移后检查样式是否仍绑定正确变量和字体。

### 5.3 组件

- 迁移 Obra 完整基础组件系统及其属性、变体和交互状态。
- 在其上新增 OpenDesign 的 Shell、Navigation、Conversation、Task Status、Approval、Connectors 和 Settings 组件。
- 同一基础组件族只有 Obra 一个来源，不再混用其他 shadcn Community 套件。

## 6. 桌面框架与响应式规则

采用 A1 双层导航结构：

- Windows 标题栏：40px。
- 固定 App Rail：56px。
- 可折叠上下文侧栏：240px。
- 中央任务对话区：正文最大宽度约 720px。
- R1 任务进度面板：默认约 304px，可折叠。
- Composer 固定在对话区底部。
- 产品基准画板：1440 × 900px。

App Rail 一级入口：

- 任务
- 连接器
- 设置

布局规则：

1. 1440 × 900 基准画布必须能够同时容纳 App Rail、任务历史侧栏、对话区和 R1 进度面板。
2. 中央内容不得因右侧面板开启而低于安全可读宽度。
3. 当窗口接近约 900px，或对话区将低于安全宽度时，优先自动折叠上下文侧栏，保留 56px App Rail。
4. R1 面板在更窄窗口可自动折叠，但 1440px 不能因完整历史侧栏存在而被强制关闭。
5. 标题栏保留拖动区域与 Windows 最小化、最大化/还原、关闭控制。

## 7. 任务与对话体验

### 7.1 任务历史

任务历史按时间分组：

- 今天
- 最近 7 天
- 更早

首条消息发送后生成或提取有意义的任务标题。无法生成时使用“新任务”，不得长期显示 `New Chat`。用户可以重命名、标记未读、归档和删除任务；相关 Dialog、菜单和无障碍名称统一使用“任务”，不使用“会话”或“线程”。

### 7.2 任务标题栏

固定任务标题栏包含：

- 任务标题
- 权威运行状态
- 进度面板开关
- 更多操作菜单

用户滚动长对话时仍能确认当前任务身份与状态。

### 7.3 消息区

- 用户消息使用右侧气泡。
- Assistant 消息使用平面正文布局。
- 思考过程和工具操作以可折叠分组展示。
- 代码、表格、文件和工具结果使用 Obra 组件承载。
- 工具详情和原始异常采用渐进披露，不作为主要叙事内容。
- 工具输出不在 R1 进度面板中重复出现。

### 7.4 Composer

Composer 包含：

- 多行输入与附件预览
- 左侧：添加附件、搜索、授权模式
- 右侧：模型、推理强度、发送/停止

行为：

1. 首次发送时创建远程任务。
2. 创建失败时保留草稿并提供重试。
3. 运行中发送按钮切换为停止按钮。
4. 所有可见标签、Tooltip 和无障碍名称完整中文化。
5. 卡片整体可点击时，内部图标不得拦截主要点击目标。

## 8. R1 任务进度面板

R1 是右侧任务进度面板，默认折叠，由用户手动打开；不增加 Activity 或 Results 标签页。

只展示后端有权威依据的任务步骤：

- 步骤名称
- 当前状态
- 已完成数量与总数
- 失败、停止或未获授权原因

状态一致性规则：

1. 运行级状态是权威来源。
2. 运行失败后不得继续显示步骤“进行中”。
3. 授权被拒绝后对应步骤显示“未获授权”。
4. 任务停止后显示“已停止”。
5. 没有计划或步骤时提供有解释、有下一步的空状态，不显示无意义的 `0/0` 或空白面板。

## 9. H1 Composer 上方内联授权区

授权请求固定显示在 Composer 上方，不使用阻断整个任务的全屏弹窗。多个待处理请求可以同时存在，每个请求独立处理。

每个授权请求显示：

- 工具名称
- 用户可理解的操作描述
- 影响对象与目标连接器
- 风险等级
- 来源任务步骤
- 可折叠参数与技术详情

用户选择：

1. 拒绝
2. 仅允许这一次
3. 允许此任务
4. 允许所有任务

约束：

- 高风险、不可逆或保留操作不得提供长期授权，只允许“拒绝”和“仅允许这一次”。
- 授权被拒绝是正常任务分支，主文案为“操作未获授权”，不是系统崩溃。
- 拒绝后提供重新请求授权、修改任务或继续其他步骤。
- 本次真实运行审计没有待处理 Interrupt，因此不为了截图创建、恢复或批准真实运行；H1 的状态依据现有代码行为和已确认产品规则设计。

## 10. 连接器体验

连接器工作区采用上下文列表加主内容区：

- 连接器目录
- 已安装连接器
- 当前连接器详情

详情区标签页：

1. 概览
2. 工具
3. 日志

普通用户优先看到：

- 连接器名称
- 能做什么
- 安装与运行状态
- 可用工具数量
- 推荐的下一步操作

Server ID、Endpoint、版本、端口和低层元数据统一放入“高级信息”。

生命周期状态：

- 未安装
- 安装中
- 已安装但未启动
- 启动中
- 健康运行
- 已停止
- 安装失败
- 启动失败
- 健康检查失败

工具策略：

- 始终允许
- 每次询问
- 阻止

日志支持：

- 暂停
- 刷新
- 清空
- 空状态
- 加载状态
- 错误状态

卸载等破坏性操作进入次级菜单，并通过 Obra Alert Dialog 二次确认。

## 11. 设置工作区

设置是 App Rail 的一级工作区，不再是临时 Modal。

上下文侧栏包含：

- 外观
- 已归档任务

外观页面支持：

- 浅色
- 深色
- 跟随系统
- 当前主题状态与预览

已归档任务支持：

- 可操作的空状态
- 归档任务列表
- 恢复任务
- 永久删除确认

## 12. 视觉系统

整体采用 Obra 的中性、紧凑 shadcn 视觉语言：

- 使用 Obra Slate 语义颜色。
- 不建立自定义蓝色品牌体系。
- Light/Dark 完全由变量模式驱动。
- 英文和数字使用 Inter。
- 中文使用 Noto Sans SC。
- 代码和日志使用等宽字体。
- Lucide 是唯一产品图标库。
- 边框以 1px 为主。
- 阴影克制，只用于必要层级。
- 使用小圆角和 Obra 圆角变量。
- 常规控件高度 32px 或 36px。
- 主要操作高度 40px。
- 避免装饰性渐变、营销式卡片和无意义的大面积阴影。

## 13. 产品画板范围

首轮包含 15 个核心页面；每页分别制作 Light 与 Dark，共 30 个 1440 × 900 产品画板。

### 13.1 任务与对话：8 个场景

1. 新任务空状态
2. 正常对话
3. Streaming / 思考中
4. 正在运行并展开进度面板
5. 等待授权
6. 已完成
7. 运行失败与重试
8. Agent Server 不可用或任务初始化错误

### 13.2 连接器：5 个场景

1. 连接器目录
2. 未安装
3. 安装中
4. 健康运行
5. 已停止或错误并查看日志

### 13.3 设置：2 个场景

1. 外观
2. 已归档任务

### 13.4 双主题组件状态板

额外建立 Light/Dark 组件状态板：

- 模型与推理强度
- 历史菜单、重命名、归档、删除
- Composer 附件、搜索、授权模式
- 授权请求卡片
- 任务加载、空状态、未读状态
- Banner、Toast、错误和恢复
- 连接器策略、健康状态和日志

状态板不计入 30 个核心产品画板。

## 14. 可点击原型

制作三条主原型：

1. 新建任务 → 运行 → 请求授权 → 继续 → 完成
2. 连接器目录 → 安装 → 启动 → 查看工具和日志
3. 任务菜单 → 重命名 → 归档 → 从设置恢复

每条原型都必须提供 Light 与 Dark 两个完整入口，并能在对应主题下走完主路径；不得只把 Dark 画板作为静态展示。主路径上的导航、按钮、标签页、菜单、输入、授权选择和状态切换必须可点击。非主路径可以停留在明确标注的视觉状态。

## 15. 错误、拒绝与恢复

所有错误采用两层表达：

1. 用户层：中文摘要、影响范围和下一步操作。
2. 技术层：可展开的原始异常、工具参数和执行结果。

关键规则：

- Agent Server 不可用时快速显示持久 Banner，不无限显示 Skeleton。
- 消息级错误放在对应消息位置。
- 运行失败提供重试、修改输入或新建任务。
- 授权拒绝提供重新请求、修改任务或继续其他步骤。
- 连接器错误提供重新检查、重启或查看日志。
- 所有失败保留用户输入和草稿。
- 不把 `RemoteProtocolError` 等异常作为主要用户文案。
- 工具操作失败或被拒绝时不得留下无解释的空白 Assistant 消息。
- Copy、Export 等不可用操作必须有禁用原因或不显示。

## 16. 术语与状态

统一术语：

| 实现术语 | 产品术语 |
|---|---|
| Thread | 任务 |
| MCP Provider / MCP Server | 连接器 |
| Tool Call | 工具操作 |
| Interrupt | 等待授权 |
| Resume | 继续任务 |
| Runtime Error | 运行失败 |
| Conversation Title | 任务标题 |
| Reasoning | 思考过程 |

任务状态：

- 正在创建
- 准备就绪
- 运行中
- 等待授权
- 已完成
- 已停止
- 运行失败

状态不得只依靠颜色表达，必须同时提供图标和文字。

## 17. 无障碍与 Figma 标注

目标为 WCAG 2.2 AA：

- Light/Dark 均检查文字、图标和控件对比度。
- 主要操作支持键盘访问。
- Focus Ring 清晰可见。
- 常用交互目标至少约 24px，关键桌面控件优先使用 32px 以上实际点击区域。
- 图标按钮提供中文可访问名称与 Tooltip。
- 错误、状态和授权变化可被辅助技术识别。
- 动效尊重 Reduced Motion。
- 状态不只依赖颜色。

每个核心画板或组件状态必须按需标注：

- 状态入口与退出条件
- 用户操作
- 键盘与焦点顺序
- 响应式行为
- 错误与恢复逻辑
- 对应 `UI Library` 组件
- Current 与 Proposed
- 后端或运行状态依赖

## 18. 真实运行审计约束

设计已通过本地 Tauri、Vite 和 Agent Server 的只读运行审计校正。审计证据位于：

`output/playwright/current-ui-audit-20260803/live-runtime/`

已纳入规格的事实：

1. 17 个真实历史任务全部显示 `New Chat`，任务身份不可辨认。
2. 长对话滚动后缺少常驻任务身份和权威状态。
3. 当前界面混用中文和 `Reasoning`、`tool call`、`Add Attachment` 等英文。
4. 重命名 Dialog 使用“会话标题”，与“任务”术语冲突。
5. 一类失败直接展示原始协议异常。
6. 一类失败或授权拒绝在未展开工具详情前表现为空白消息。
7. 模型调用失败后，进度面板仍可能显示步骤“进行中”。
8. 当前 1440px 布局无法稳定同时展示完整历史侧栏和进度面板。
9. 当前连接器页面优先暴露 Server ID、Endpoint 等低层信息，日志空状态缺乏解释。
10. 审计期间没有待处理 Interrupt，因此不创建新的真实运行来制造授权截图。

## 19. 非目标

- 不修改当前前端代码。
- 不修改 Tauri、Agent Server、LangGraph、LangChain、Deep Agents 或 MCP provider 行为。
- 不设计当前后端没有权威数据来源的 Activity 或 Results 面板。
- 不从 Claude 套件复制任何资产或设计系统元素。
- 不在 `Desktop UI UX` 中重复 Library 变量。
- 不替用户变更 Figma 团队成员、席位、项目权限或计费设置。
- 不把 Knowledge/RAG、长期记忆、用户自管理 MCP、真实 RFEM E2E 等未完成能力描述为已完成。
- 不在用户确认本文档之前准备 Figma 执行计划。

## 20. 交付验收

### 20.1 `UI Library`

- 文件名称准确为 `UI Library`。
- 12 个变量集合、564 个变量完整。
- 18 个文字样式、10 个效果样式完整。
- 变量名称、类型、Scope、模式、Alias、值和 Code Syntax 已核对。
- Obra 完整组件系统已迁移。
- OpenDesign 业务组件按清晰边界组织。
- Library 内不存在外部组件、变量或样式依赖。
- Light/Dark 通过变量模式工作。
- MIT License 和必要署名保留。

### 20.2 `Desktop UI UX`

- 产品文件只消费 `UI Library`。
- 15 个核心页面全部完成 Light/Dark，共 30 个画板。
- 三条主原型均可在 Light 与 Dark 下完整点击。
- 1440 × 900 下完整桌面布局成立。
- 任务、授权、进度、错误和连接器状态没有逻辑冲突。
- 所有主要文案、Tooltip 和可访问名称统一中文化。
- Current 与 Proposed 有明确标注。
- Claude 套件只留下结构层面的借鉴。

### 20.3 视觉与无障碍 QA

- 无文本裁切、重叠、错误 Auto Layout、错误圆角或异常 padding。
- Light/Dark 均通过关键对比度检查。
- 交互状态包含 Default、Hover、Focus、Pressed、Disabled 及业务状态。
- 键盘顺序、Focus、错误恢复和 Reduced Motion 已标注。
- 每个产品实例能追溯到 `UI Library` 组件或明确说明为何是页面专用结构。

## 21. 后续门禁

本文档经用户审阅确认后，下一步才是编写详细 Figma 执行计划。计划应按“先 `UI Library`，后 `Desktop UI UX`，最后原型与 QA”的依赖顺序拆分，并继续遵守本规格，不得直接进入代码实现。
