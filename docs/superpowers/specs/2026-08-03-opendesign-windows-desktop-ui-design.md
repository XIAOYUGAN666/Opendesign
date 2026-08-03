# OpenDesign Windows 桌面端 UI 设计规格

Owner: OpenDesign Team
Status: Proposed
Date: 2026-08-03
Deliverable: Figma 设计文件 `dCHqM2hehtRut3QYO4n4W7`

## 1. 目标

重新设计 OpenDesign 的 Windows 桌面端 UI 与核心交互逻辑。设计以 Claude Desktop 的克制、聚焦式任务体验为交互参考，以 OpenDesign 的跨软件工程任务为产品主线，并使用两套已订阅的 shadcn/ui Community 资源与统一的 Lucide 图标语言构建可交付的 Figma 设计。

本规格只定义产品界面与 Figma 交付，不参考或复刻当前前端源代码，也不要求现有实现结构限制设计方案。

## 2. 设计事实源与参考边界

### 2.1 产品事实源

OpenDesign 是面向建筑、结构和工程设计工作的跨软件 AI Cowork。用户创建持续任务，通过自然语言描述完整工程目标，OpenDesign 在同一任务中协调 RFEM、Rhino、Revit 等工程软件连接器，展示计划、执行、审批、验证、错误和结果。

用户界面的核心对象是“任务”，不是项目、工作区、线程、MCP Server 或工具调用。

### 2.2 视觉和组件参考

- Claude Community UI Kit：参考可折叠主导航、任务列表、聚焦式对话、复合输入器、思考状态、消息操作和 App 容器结构。
- `shadcn/ui components with variables & Tailwind classes - Updated January 2026 (Community)`（Community 文件 `1342715840824755935`）：提供变量、Tailwind class 对照和覆盖面广的新版 shadcn/ui 组件。
- `Obra shadcn/ui kit community edition (1.6.0)`（Community 文件 `1514746685758799870`）：提供状态丰富、结构成熟的 shadcn/ui 组件和组件属性。
- `@shadcn/ui - Design System (Community)`（Community 文件 `1203061493325953101`）：提供简洁的基础组件、正文样式、命名和交互语义参照。
- `Lucide Icons`（Community 插件 `939567362549682242`）：所有产品图标统一使用 Lucide 语义、线宽和视觉尺寸。

三个 shadcn/ui Community 文件都属于本次设计资源。每个组件族在检查视觉质量、变体覆盖、组件属性、Light/Dark 支持和可编辑性后择优选用；同一组件族只选一个来源，避免把不同库的 Button、Input 或 Dialog 状态混在一起。

Claude 的商标、品牌橙色、Anthropic 字体、专有图形和文案不进入 OpenDesign 设计。

## 3. 设计原则

1. 任务优先：主界面首先帮助用户开始、理解、继续和复核一项工程任务。
2. 过程透明：计划、连接器活动、审批和结果可见，但不挤占正常对话。
3. 风险明确：任何修改性或结果未知的工程操作，在确认界面中说明影响对象、目标软件和风险。
4. 渐进披露：普通对话保持简洁；运行细节在右侧上下文面板和可展开的活动卡片中出现。
5. 跨软件表达：连接器状态和执行步骤按软件清楚分组，不制造“所有软件共享同一模型”的错觉。
6. Windows 友好：支持窗口拖动区、最小化、最大化、关闭、键盘导航、清晰焦点和高密度桌面布局。
7. 主题一致：Light 与 Dark 使用同一语义变量体系和组件结构，禁止分别手工维护两套颜色。

## 4. 信息架构

### 4.1 全局区域

```text
Windows Title Bar
└── Application Body
    ├── Task Sidebar
    ├── Conversation Workspace
    └── Context Inspector（按需展开）
```

### 4.2 左侧任务导航

展开宽度 264px，折叠宽度 72px。

主要入口：

- 新建任务
- 任务
- 连接器
- 设置

任务列表按“置顶”“最近”分组。账户与全局状态位于底部。折叠后仅保留图标、活动指示和 Tooltip，不保留截断文字。

### 4.3 中央对话工作区

- 顶部任务栏：任务标题、运行状态、当前模型、上下文面板开关和更多菜单。
- 消息区：用户目标、Agent 回复、计划摘要、连接器活动、审批请求、错误和结果。
- 底部输入器：多行输入、附件、模型选择、Web Search 开关和发送/停止按钮。
- 正文内容最大宽度 840px；窗口足够宽时居中，右侧面板展开时保持最小可读宽度 640px。

### 4.4 右侧上下文面板

默认隐藏，在运行、审批或复核结果时自动建议打开，用户可手动关闭。固定宽度 360px。

面板包含三个页签：

- 计划：持续任务步骤、当前步骤和待处理步骤。
- 活动：按时间显示连接器、工具调用、耗时、成功、失败和等待确认。
- 结果：按 RFEM、Rhino、Revit 等软件分组展示实际产生或验证的结果。

## 5. 窗口和布局规格

- 基准画板：1440 × 900px。
- Windows 自定义标题栏：48px。
- 应用主体高度：852px。
- 左侧栏：264px 展开，72px 折叠。
- 任务顶部栏：56px。
- 右侧面板：360px。
- 对话内容：最大 840px，最小 640px。
- 输入器：最小高度 64px，最大输入高度 200px。
- 全局基础间距：4px 网格，主要节奏为 4、8、12、16、20、24、32px。
- 交互控件最小高度：32px；主要按钮和输入控件默认 36–40px。
- 圆角：6、8、12、16px 四个语义层级，避免无节制的大圆角。

## 6. 主题与颜色变量

### 6.1 Figma 变量架构

建立以下本地变量集合：

1. `Primitives`：单模式 `Value`，保存原始颜色。
2. `Color`：两个模式 `Light` 和 `Dark`，语义颜色全部别名到 `Primitives`。
3. `Dimension`：单模式 `Value`，保存 spacing、radius、size 和 stroke。
4. `Typography`：单模式 `Default`，保存可替换字体路径与字号、行高、字重语义。

所有变量设置明确 scopes 和 Web code syntax；不使用 `ALL_SCOPES`。

### 6.2 Light Mode

- `color/bg/window`: `#F7F8FA`
- `color/bg/sidebar`: `#F3F4F6`
- `color/bg/surface`: `#FFFFFF`
- `color/bg/elevated`: `#FFFFFF`
- `color/text/primary`: `#17191C`
- `color/text/secondary`: `#5F6670`
- `color/text/muted`: `#8A919B`
- `color/border/subtle`: `#E5E7EB`
- `color/border/default`: `#D7DBE0`
- `color/accent/primary`: `#2563EB`
- `color/accent/hover`: `#1D4ED8`
- `color/accent/soft`: `#EFF6FF`

### 6.3 Dark Mode

- `color/bg/window`: `#0F1115`
- `color/bg/sidebar`: `#12151A`
- `color/bg/surface`: `#171A20`
- `color/bg/elevated`: `#1D2128`
- `color/text/primary`: `#F3F5F7`
- `color/text/secondary`: `#B4BAC3`
- `color/text/muted`: `#7C848F`
- `color/border/subtle`: `#252A33`
- `color/border/default`: `#343B46`
- `color/accent/primary`: `#60A5FA`
- `color/accent/hover`: `#93C5FD`
- `color/accent/soft`: `#172554`

### 6.4 状态颜色

Light 与 Dark 分别提供可访问的 `success`、`warning`、`danger` 和 `info` 背景、文字、边框三元组。状态不能只依赖颜色，必须同时显示图标和文字标签。

## 7. 可替换字体路径

字体暂不作为品牌决策固定。设计先使用 Figma 环境中可稳定渲染的临时字体，但所有界面必须通过以下路径引用字体：

### 7.1 字体变量

- `typography/font-family/ui`
- `typography/font-family/content`
- `typography/font-family/mono`

这些 STRING 变量设置 `FONT_FAMILY` scope。临时值仅用于渲染，不代表最终品牌字体。

### 7.2 语义文字样式

- `Display/Task`
- `Title/Window`
- `Title/Section`
- `Body/Default`
- `Body/Medium`
- `Label/Default`
- `Caption/Default`
- `Code/Default`

组件和界面文本只引用语义文字样式，不直接依赖具体字体名称。更换字体时，先更新三个字体变量，再校正上述八个语义样式的字重、行高和字宽，不逐屏修改。

### 7.3 字体替换验收

- 不存在以具体字体名称命名的组件或画板。
- 组件说明记录 UI、Content、Mono 三类映射关系。
- 更换字体后，设计师只需调整变量与八个文字样式。
- 字体替换后重新检查中文、英文、数字、软件名称和等宽代码的截断与行高。

## 8. 组件体系

### 8.1 直接复用

- Community 文件 `1342715840824755935`：新版变量体系、Button、Input Group、Textarea、Select、Dropdown Menu、Popover、Dialog、Alert Dialog、Tooltip、Separator 等候选组件。
- Community 文件 `1514746685758799870`：Obra 的 Button、Icon Button、Input、Textarea、Dialog、Alert Dialog、Tooltip、Skeleton 等状态丰富的候选组件。
- Community 文件 `1203061493325953101`：简洁的 Button、Textarea、Dialog、Dropdown Menu、Tooltip、正文样式及基础交互候选。
- Lucide Icons 插件 `939567362549682242`：导航、消息、面板、状态和工程软件活动图标。

优先保持远程组件实例，不立即 detach。只有属性 API 或视觉模型与 OpenDesign 不兼容时，使用本地 wrapper component。

选择组件时遵循以下规则：

1. 同一组件族只使用一个 Community 来源，例如所有 Button 状态来自同一个库。
2. 优先选择具有完整 Default、Hover、Focus、Pressed、Disabled 和 Dark Mode 状态的组件。
3. 当多个库同样完整时，优先选择视觉更克制、属性 API 更清晰且与 Claude 参考密度更接近的版本。
4. 远程组件与 OpenDesign 信息架构不匹配时，保留远程实例并创建本地 wrapper；不为追求统一而批量 detach。
5. 每个被选用的组件在 Components 页面标注来源文件和组件名称，便于后续替换或升级。

### 8.2 OpenDesign 本地组件

- `Window/Title Bar`
- `Navigation/Sidebar`
- `Navigation/Task Item`
- `Task/Status Badge`
- `Task/Header`
- `Chat/User Message`
- `Chat/Agent Message`
- `Chat/Composer`
- `Run/Plan Step`
- `Run/Activity Item`
- `Approval/Card`
- `Result/Software Group`
- `Connector/Status Item`
- `Inspector/Panel`

重复结构必须使用组件实例；图标通过 INSTANCE_SWAP 暴露，不为每个图标创建变体。

### 8.3 关键状态

- Default
- Hover
- Focus
- Pressed
- Disabled
- Selected
- Running
- Waiting approval
- Success
- Error

焦点环在 Light 和 Dark 中都必须清晰可见。

## 9. 核心界面

每个核心界面制作 Light 与 Dark 两个主题实例，使用变量模式切换，不复制硬编码颜色。

### 9.1 New Task

- 清晰说明 OpenDesign 可以协调多个工程软件完成一个持续任务。
- 提供带示例目标的空状态和主输入器。
- 显示已启用连接器的只读状态，不要求用户预先选择或绑定软件。

### 9.2 Running Task

- 展示真实感工程目标：从 Rhino 读取大厅几何，在 RFEM 建模和计算，再将确认后的构件信息同步到 Revit。
- 中央对话保持简洁，右侧计划与活动面板显示执行进度。
- 输入器在运行中切换为停止状态，但仍允许用户查看上下文。

### 9.3 Waiting Approval

- 审批卡片显示操作类型、目标软件、影响对象、不可逆性、Agent 建议和来源步骤。
- 主操作为“批准并继续”；次操作为“拒绝”；支持输入修改要求。
- 审批只代表本次操作，不暗示连接器启用等于永久授权。

### 9.4 Partial Success

- 按软件明确列出成功、失败和未执行结果。
- 说明已经发生的外部修改不会因后续失败自动撤销。
- 给出可安全继续、重新查询状态或停止的下一步。

### 9.5 Connector Center

- 以 Dialog 或独立内容视图展示官方/审核连接器。
- 每个连接器显示软件名称、运行状态、版本、健康状态和启动/停止操作。
- 技术术语 MCP、Provider、Schema 不作为普通用户主标签。

## 10. 交互原型

首轮原型包含：

1. 新建任务 → 发送目标 → 进入运行中。
2. 运行中 → 打开/关闭右侧上下文面板。
3. 运行中 → 等待审批 → 批准并继续。
4. 运行中 → 部分成功 → 查看按软件分组结果。
5. 左侧栏展开/折叠。
6. Light/Dark 模式切换。
7. 打开连接器中心与关闭 Dialog。
8. 输入器模型菜单、更多菜单和 Tooltip 状态。

主路径的导航、页签、按钮、菜单和输入状态必须在原型中可操作；非主路径可以是视觉状态。

## 11. Figma 文件结构

```text
00 — Cover
01 — Foundations
02 — Components
03 — Windows Shell
04 — Core Screens
05 — States & Overlays
06 — Prototype Flow
```

`01 — Foundations` 展示 Light/Dark 色板、语义变量、间距、圆角、阴影、图标尺寸和可替换字体路径。`02 — Components` 展示关键组件及状态。核心屏幕按 Light/Dark 成对排列，命名中包含场景和主题。

## 12. 可访问性与 Windows 行为

- 正文和交互文字满足 WCAG AA 对比度。
- 键盘焦点顺序与视觉顺序一致。
- 所有图标按钮提供 Tooltip 和可读名称。
- 关键点击目标不小于 32 × 32px。
- 标题栏保留拖动区域，窗口控制按钮位于 Windows 习惯位置。
- 危险操作不以颜色作为唯一提示。
- 动画仅用于状态连续性；尊重减少动态效果偏好。
- 侧栏折叠、面板开关和主题选择均有明确选中状态。

## 13. 验证与验收

### 13.1 结构验收

- 所有颜色、间距和圆角通过变量绑定。
- Color 集合包含 Light 与 Dark 两个模式。
- 字体经过变量与语义文字样式间接引用。
- 重复 UI 使用组件和实例。
- 无重复、未命名或不可识别的关键节点。

### 13.2 视觉验收

- 每个核心屏幕分别截图检查 Light 和 Dark。
- 不存在文本裁切、零宽文本、重叠、错误圆角或异常 padding。
- 右侧面板展开和隐藏时中央内容均保持可读。
- 对照 Claude 参考检查信息密度和安静程度，但保留 OpenDesign 自有品牌与工程语义。

### 13.3 交互验收

- 核心原型路径可从 New Task 完整走到 Approval 和 Result。
- 主题切换、侧栏折叠、面板页签、Dialog 和菜单可操作。
- 所有审批分支都提供批准与拒绝路径。

## 14. 非目标

- 不实现前端代码。
- 不复刻 Claude 品牌或专有资产。
- 不设计用户自管理任意 MCP 市场。
- 不把 Engineering Project、Workspace 或本地文件夹设计成任务的必需前置对象。
- 不在首轮中覆盖完整设置中心、账户计费或企业管理后台。
- 不固定最终品牌字体。

## 15. 实施阶段

1. Foundations：变量、Light/Dark、Typography 路径、文本与效果样式。
2. File Structure：页面骨架和 Foundations 文档。
3. Components：复用 shadcn/ui 并创建 OpenDesign 本地组件。
4. Screens：逐个创建五个核心场景的 Light/Dark 版本。
5. Prototype：连接主路径与覆盖层。
6. QA：逐屏截图、结构检查、字体路径检查和主题一致性检查。
