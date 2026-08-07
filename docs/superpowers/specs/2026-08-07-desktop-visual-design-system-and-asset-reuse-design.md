---
title: "Desktop Visual Design System & Design Asset Reuse"
owner: "desktop-team"
status: "written spec pending user review"
ssot_level: "desktop durable design"
last_updated: "2026-08-07"
---

# Desktop Visual Design System & Design Asset Reuse

## 1. 文档定位

本文档定义 OpenDesign Desktop Host 的视觉设计系统、Figma 模板、设计资产复用、Token 管理、组件契约、Figma 与 React 的同步方式以及视觉验收边界。

本设计系统完全重新建立，不继承或采纳 2026-08-03-opendesign-desktop-figma-redesign-design.md 的页面、颜色、字体、尺寸、布局、组件选择或资产结论。

唯一的外部设计参考是：

- Figma Community file：[Obra shadcn/ui kit](https://www.figma.com/community/file/1514746685758799870)
- Obra documentation：[How to use the kit](https://shadcn.obra.studio/documentation/how-to-use)
- Figma design-system guidance：[Introduction to design systems](https://help.figma.com/hc/en-us/articles/14552901442839-Overview-Introduction-to-design-systems)

参考范围是完整复制该 Community Edition 作为 OpenDesign 的初始模板。OpenDesign 后续可以在其上建立自己的语义层和品牌层。

## 2. 目标

1. 完整复制参考 Community file，作为 OpenDesign 的初始 Design System Library 模板。
2. 保留其 Variables、Styles、Components、Variants、Properties、Slots、Auto Layout、主题模式和图标资产。
3. 让 OpenDesign 可以先使用完整基线，再在未来通过语义 Token 层切换自己的品牌。
4. 将 Figma 组件与 React 共享组件建立可追踪的视觉 contract。
5. 让全局资产与 feature 私有资产拥有明确归属，避免复制和漂移。
6. 支持长期维护、Library 发布、产品文件消费、版本记录和视觉 QA。

## 3. 非目标

- 不复制旧 OpenDesign Figma spec 的任何产品页面或视觉结论。
- 不在第一阶段重新设计一套替代参考文件的基础 UI kit。
- 不要求第一阶段把 Figma 中全部组件一次性实现为 React 组件。
- 不让 Figma 取代 React 的运行时行为、类型、无障碍实现或业务状态。
- 不在没有许可的情况下复制 Pro Edition、付费 Pro Blocks 或其他受限内容。
- 不在初始阶段强行确定最终品牌颜色、品牌字体或品牌图形语言。

## 4. 完整模板复制策略

OpenDesign 需要将用户指定的 Community Edition 文件完整复制为自己的设计系统模板。

完整复制范围包括：

- 所有 Variable Collections 与 Variables。
- 所有 Styles。
- 所有基础 Components。
- 所有 Component Sets、Variants、Properties 和 Slots。
- 所有 Auto Layout 与组件内部结构。
- 所有随 Community Edition 提供的图标和设计资产。
- 所有现有组件说明、文档页和示例结构。
- 所有 Light/Dark 主题模式。

复制后的文件应作为 OpenDesign 私有工作文件和 Library 源文件维护，不在产品页面文件中重复建立平行基础系统。

## 5. 设计系统三层

    Obra Baseline
        ↓
    OpenDesign Semantic Layer
        ↓
    OpenDesign Product Components

### 5.1 Obra Baseline

Obra Baseline 是完整复制的 Community Edition 基线。

初始阶段：

- 保持原始 Variable、Style 和组件结构。
- 不对基础组件逐个 detach 后重新制作。
- 不把产品业务组件混入原始基础组件族。
- 保留原始文档、来源说明和许可证信息。

### 5.2 OpenDesign Semantic Layer

OpenDesign Semantic Layer 是未来品牌化的唯一入口。

初始阶段：

- Semantic Tokens 全部 Alias 到 Baseline。
- 产品使用的语义颜色、排版、间距和状态引用 Semantic Layer。
- 初始渲染效果保持与 Baseline 一致。

未来建立 OpenDesign 品牌语义时：

- 修改 Semantic Layer 的映射。
- 尽量不直接改动每一个基础组件实例。
- 不在产品页面内创建局部颜色和尺寸替代值。
- 必要时再增加 Component Tokens。

### 5.3 OpenDesign Product Components

产品组件在 Baseline 之上单独建立，包括但不限于：

- Desktop Shell
- Title Bar
- Activity Bar
- Context Sidebar
- Workspace Panel
- Agent Workspace
- Task Composer
- Task Message
- Run Status
- Approval Request
- Connector Card
- Tool Result
- Engineering Artifact

产品组件可以组合 Baseline Components，但不得复制一套相同的基础 Button、Input、Dialog 或 Tooltip。

## 6. Token 架构

采用三层 Token：

    Primitive Tokens
        ↓
    Semantic Tokens
        ↓
    Component Tokens

### 6.1 Primitive Tokens

保存原始颜色、尺寸、间距、圆角、字号、字重、阴影和动效值。

Primitive Tokens 只由设计系统内部使用，产品页面不得直接引用。

### 6.2 Semantic Tokens

表达设计用途，例如：

- surface.canvas
- surface.panel
- content.primary
- content.muted
- border.default
- action.primary
- status.success
- status.warning
- status.danger

产品页面和大多数组件只引用 Semantic Tokens。

### 6.3 Component Tokens

仅当组件需要稳定的独立语义时创建，例如：

- button.primary.background
- sidebar.item.selected.background
- composer.input.border

不得为每一个组件机械创建 Token。

## 7. 主题与模式

设计系统支持：

- Light
- Dark

React 运行时额外支持 System，由 Desktop Host 根据系统偏好选择 Light 或 Dark。

Light 与 Dark 使用同一套组件和同一套 Component API，不复制两套组件。

未来可在不改变组件 API 的情况下增加：

- Compact / Comfortable density
- High Contrast
- 多品牌主题

新增模式必须先证明它是系统级需求，不能为单个页面临时增加模式。

## 8. 组件契约

Figma 组件属性与 React 组件 API 保持对应：

| Figma | React |
|---|---|
| Component | React component |
| Component Property | prop |
| Variant property | variant prop |
| Slot / Instance Swap | children 或 slot prop |
| Visual state | visual state prop/class |
| Prototype interaction | 产品交互实现或原型说明 |

组件变体必须使用独立、可组合的属性，例如：

- Type：Primary / Secondary / Ghost
- Size：Small / Medium / Large
- State：Default / Hover / Focus / Pressed / Disabled

不得把多个维度压成不可组合的单一值，例如 Primary Large Disabled。

视觉状态不等于业务状态。Running、Waiting Approval、Failed 等运行状态由 feature 和官方 runtime 提供，设计系统只定义它们的视觉表达。

## 9. Figma 文件结构

初始模板复制后保留参考文件的完整页面和组织方式，并增加 OpenDesign 扩展区域：

    OpenDesign Design System
    ├── Copied Baseline
    ├── OpenDesign Semantic
    ├── OpenDesign Product Components
    ├── OpenDesign Layout Patterns
    ├── OpenDesign Feature Patterns
    ├── OpenDesign Assets
    ├── OpenDesign Documentation
    └── Changelog

要求：

- Copied Baseline 初始阶段保持完整且可追溯。
- OpenDesign 新内容与 Baseline 分区维护。
- 产品文件消费发布后的 OpenDesign Library。
- 产品 screen 不反向修改 Library。
- 页面和原型文件不建立第二套基础 Variables、Styles 或 Components。

## 10. 设计资产归属

### 10.1 Figma

完整复制的 Community 资产归 Design System Library。

OpenDesign 新增的基础扩展、产品组件和全局资产也归 Design System Library，但必须放在 OpenDesign 自有分区，不混入 Baseline。

### 10.2 React

全局资产：

    apps/desktop/src/assets/

Feature 私有资产：

    apps/desktop/src/features/<feature>/assets/

资产规则：

- 全局 Logo、全局图标、字体和共享插图只能有一个代码归属。
- Chat、MCP Manager、Settings 的专用资产由对应 feature 拥有。
- 页面截图、Figma 原型素材和设计说明图不进入运行时资产目录。
- 代码中的资产名称应能追溯到 Figma Library 中的资产名称。
- 不在多个 feature 复制同一份资产。

## 11. Figma 与 React 同步

采用双事实源、单一设计契约：

- Figma 是视觉 Token、组件结构、视觉变体和设计说明的事实源。
- React 是组件行为、类型、无障碍、运行时状态和业务交互的事实源。
- Figma Variable 与 CSS Variable 通过稳定命名映射。
- Figma Component Property 与 React Props 通过组件 contract 映射。
- Figma Slot 与 React children 或 slot props 映射。

初始阶段使用显式映射和人工审阅：

    Figma change
        ↓
    Token / component contract review
        ↓
    Figma Library update
        ↓
    Library publish
        ↓
    React token/component update
        ↓
    visual and accessibility QA

未来可以引入 Token 导出或同步工具，但生成文件只能作为构建或同步产物，不能形成第二个手工事实源。

## 12. React 实现范围

完整 Figma Library 不等于第一阶段必须完整实现全部 React 组件。

React 第一阶段：

1. 审计现有 src/components/ui/。
2. 对齐当前产品实际使用的基础组件。
3. 建立全局 Token 和主题映射。
4. 实现当前工作区需要的 Layout Patterns。
5. 实现当前 Chat、MCP Manager 和 Settings 使用的 Product Components。
6. 保持 Figma Component API 与 React Props 可追踪。
7. 为未来组件扩展保留相同的命名和状态模型。

未被产品使用的 Baseline 组件保留在 Figma Library 中，后续按需求进入 React。

## 13. 版本与维护

Library 维护必须记录：

- Baseline 来源和复制日期。
- OpenDesign Semantic Layer 变更。
- Product Component 新增和修改。
- Component Property 和 Variant 的变更。
- Token 的新增、修改和弃用。
- Figma Library 发布记录。
- React 实现版本和视觉 QA 结果。

变更分类：

- Patch：说明、文档、示例或非行为元数据。
- Minor：新增 Token、组件、Variant 或可选属性。
- Major：删除或重命名 Token、破坏组件 Props、改变现有组件语义。

Baseline 更新不得直接覆盖 OpenDesign Semantic Layer 或 Product Components，必须经过差异审阅。

## 14. 许可证与来源

按照 Obra 官方 Credits 页面，Community Edition 保持 MIT License；完整复制和分发时必须保留版权及许可证文本。

Lucide 图标属于独立的 ISC License，必须保留对应的来源和许可证声明。

本规范不引入 Obra Pro Edition 或 Pro Blocks。若未来使用受限内容，必须另行确认许可和范围。

参考：

- [Obra Credits](https://shadcn.obra.studio/credits)
- [Obra Community Edition changelog](https://shadcn.obra.studio/changelog/community)
- [Obra Components](https://shadcn.obra.studio/documentation/components)

## 15. 无障碍与视觉 QA

每个被 React 实现的共享组件和产品组件必须验证：

- Default、Hover、Focus、Pressed、Disabled 状态。
- Light 与 Dark 模式。
- 键盘访问和焦点顺序。
- 可访问名称和状态表达。
- 颜色对比度。
- Reduced Motion 行为。
- 文本裁切、溢出和最小可读宽度。
- Figma 实例与 React 渲染结果的主要结构一致。

状态不得只依赖颜色，必须同时有文字、图标、结构或辅助技术可识别的信息。

## 16. 验收标准

设计系统 spec 执行完成后必须满足：

- Community Edition 已完整复制为 OpenDesign 初始模板。
- Baseline、Semantic Layer 和 Product Components 分区清晰。
- 初始 Semantic Layer 与 Baseline 视觉值一致。
- 未来品牌修改可以主要通过 Semantic Layer 完成。
- Figma Library 与 Product Design File 分离。
- React 共享组件与 Figma contract 可追踪。
- 全局资产与 feature 私有资产归属清晰。
- 许可证和第三方资产来源保留。
- 第一阶段 React 实现范围与产品实际使用范围一致，不要求盲目实现全部 Figma 组件。
- 相关组件、主题和布局通过测试、构建和视觉 QA。

## 17. 文档关系

- 本文档约束视觉系统和设计资产复用。
- 2026-08-07-desktop-frontend-architecture-and-dependency-boundaries-design.md 约束 React 代码目录与依赖方向。
- 当前会话 implementation plan 放在 docs/superpowers/plans/。
- plan 执行完成后，形成两份长期文档到 apps/desktop/docs/。

