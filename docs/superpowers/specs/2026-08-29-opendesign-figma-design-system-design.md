# OpenDesign Figma 单文件设计系统改造 Spec

日期：2026-08-29

状态：已确认设计，待书面 Spec 审阅

目标文件：[OpenDesign Figma](https://www.figma.com/design/OCCCTRlop7gBwbAsobYIen/OpenDesign)

## 1. 目的

将现有 Obra shadcn/ui Figma 文件原地改造成 OpenDesign 唯一的 UI/UX 设计文件。改造完成后，文件不再区分 Obra、OpenDesign、assistant-ui、Windows/Fluent 或其他来源；所有被采用的资产都作为同一套 OpenDesign 设计系统的一部分维护。

本 Spec 规定单文件信息架构、现有资产迁移、Variables 与 Styles 归一化、命名、空间布局、安全约束和验收标准。它不决定 OpenDesign 的最终视觉基线或产品 UX 内容，也不授权在本阶段修改应用代码。

## 2. 产品与事实边界

- OpenDesign 的产品方向以 `docs/product.md` 为准：它是面向工程垂直领域的本地优先智能体工作台，不由 RFEM、单一厂商或当前 framework 定义。
- Desktop 当前实现以 `apps/desktop/docs/design-system.md`、代码和测试为准。Figma 文件不能被当作当前代码已经实现某项能力的证据。
- Figma 是 UI/UX 设计资产的事实源；运行时代码仍以代码、CSS、类型和测试为事实源。
- Figma 与代码的名称和 token 只在真实实现存在后建立映射，不为未来代码伪造 Code Syntax 或 Code Connect。

## 3. 已审计基线

### 3.1 文件结构

当前文件有 77 个 Page。它包含：

- 1 个 Thumbnail Page；
- About、Documentation、Changelog、Pro Blocks 等 Obra 专属说明 Page；
- Colors、Typography、Icons、Shadows 四个 Foundations Page；
- 59 个常规组件 Page；
- Backdrop、Decorative Icon、Internal Components；
- 5 个空白分隔 Page；
- 1 个没有有效组件内容的 `OC components` Page。

### 3.2 Variables 与 Styles

当前文件有 10 个 Variable Collection、573 个 Variable、22 个 Text Style 和 10 个 Effect Style。

| 当前 Collection | Variable 数量 | 结论 |
| --- | ---: | --- |
| `---` | 0 | 删除 |
| `---` | 0 | 删除 |
| `border radii` | 13 | 保留并归一化 |
| `theme` | 22 | 保留并归一化 |
| `raw tailwind colors` | 288 | 保留并归一化 |
| `shadcn colors` | 104 | 保留并归一化 |
| `shadows` | 51 | 保留并归一化 |
| `spacing` | 28 | 保留并归一化 |
| `typography` | 66 | 保留并归一化 |
| `meta` | 1 | 删除无引用的 `key` |

全量审计确认：没有重复 Variable 名称、缺失 Mode 值、断开的 Alias 或循环 Alias。全部 Variable 当前都没有 Code Syntax。

## 4. 范围

### 4.1 本次改造包含

- 将 77 个现有 Page 收敛为 7 个目标 Page；
- 将所有有效组件主件、组件集、Variant、Example 和说明内容迁移到单一 Components Page；
- 将 Foundations 内容迁移到单一 Foundations Page；
- 删除 Obra 专属说明、营销内容、Footer、Docs Button、来源后缀和空白 Page；
- 归一化 Variable Collection、Mode 和 Variable 名称；
- 保留并验证 Variable Alias、Variable Binding、Text Style、Effect Style、主组件和 Instance 关系；
- 创建空的 Patterns、UX Flows 和 Screens Page，供后续设计工作使用；
- 创建最小的 OpenDesign Cover 与 Documentation 内容；
- 生成迁移和验收报告。

### 4.2 本次改造不包含

- 重新定义颜色值、字体、字号、间距、圆角或阴影视觉基线；
- 设计 OpenDesign 的具体 Screen、UX Flow、Pattern 或 Prototype；
- 实现或修改 React、Tauri、Agent Server 或 Provider 代码；
- 为全部 Figma 组件创建对应代码；
- 发布跨文件 Figma Library；
- 创建 Code Connect；
- 删除仅因当前没有被产品使用的有效组件或 token；
- 建立 Current、Playground、Archive、Prototype 或来源专属 Page。

## 5. 最终单文件架构

目标文件继续使用现有文件，不创建第二份 Obra 或 OpenDesign 副本。最终 Page 顺序固定为：

```text
01 · Cover
02 · Documentation
03 · Foundations
04 · Components
05 · Patterns
06 · UX Flows
07 · Screens
```

### 5.1 `01 · Cover`

- 复用现有 Thumbnail 中可复用的构图，不保留 Obra 品牌、版本、授权或 Community/Pro 文案。
- 明确文件是 OpenDesign 的单一 UI/UX Master 文件。
- 只显示文件名称、用途和当前维护状态，不承担设计系统说明职责。

### 5.2 `02 · Documentation`

使用中文维护以下最小内容：

- 七个 Page 的用途；
- Page、Section、Frame、Component、Instance 的区别；
- Variables、Styles、Components、Patterns、Screens 的关系；
- 命名和来源归一化规则；
- Screens 与 Prototype 的维护方式；
- Figma 与代码的同步规则；
- 修改、验证和回滚规则。

不保留 About Obra、License、Changelog、Theming 教程、版本说明、营销文案或外部 Docs 链接。

### 5.3 `03 · Foundations`

按以下阅读顺序放置最小 Section：

1. Colors
2. Typography
3. Spacing
4. Radius
5. Shadows
6. Focus Rings
7. Icons

Section 只是画布定位和整体移动容器，不表达版本、来源或成熟度。

### 5.4 `04 · Components`

- 保存全部有效主组件、组件集、Variant、Example、Content 和说明矩阵。
- 每个独立的组件文档单元使用一个 Section。
- 通常一个旧组件 Page 对应一个 Section；若一个旧 Page 包含多个独立 `.Component Page Header` 文档单元，则每个文档单元对应一个 Section。
- 所有 Section 使用清理后的英文组件名称，并按不区分大小写的 A–Z 顺序排列。
- `Internal Components` 作为普通 Section 保留，不建立隐藏的第二组件库。

### 5.5 `05 · Patterns`

创建空 Page。后续只保存由多个组件组成、可跨 Screen 重用的交互模式，不复制组件主件。

### 5.6 `06 · UX Flows`

创建空 Page。后续保存任务流程、分支、错误路径和审批路径，不保存组件主件。

### 5.7 `07 · Screens`

创建空 Page。后续保存最终 Window、Screen、状态和 Prototype 连接。Prototype 直接连接 Screens 中的 Frame，不创建单独 Prototype Page。

## 6. 现有 Page 迁移

### 6.1 删除或替换

| 现有 Page | 处理 |
| --- | --- |
| `Thumbnail` | 替换为 `01 · Cover` |
| `📖 About & documentation` | 删除；以新的 `02 · Documentation` 替换 |
| `📖 Changelog` | 删除 |
| `About Obra Shadcn/ui Pro` | 删除 |
| `🔒 Pro Blocks Previews` | 删除 |
| `📖 OC components` | 删除 |
| 所有名为 `---` 的空白 Page | 删除 |

### 6.2 迁移到 Foundations

| 现有 Page | 目标 Section |
| --- | --- |
| `Colors` | Colors |
| `Typography` | Typography |
| `Icons` | Icons |
| `Shadows` | Shadows 与 Focus Rings |

Spacing 与 Radius 的文档视图根据现有 Variables 生成，不改变变量值。

### 6.3 迁移到 Components

以下名称在移除状态标记后成为目标 Section 或独立文档单元：

```text
Accordion
Alert
Alert Dialog
Aspect Ratio
Attachment
Avatar
Backdrop
Badge
Breadcrumb
Bubble
Button & Icon Button
Button Group
Card
Carousel
Chart
Checkbox
Collapsible
Combobox
Command
Context Menu
Data Table
Date Picker & Calendar
Decorative Icon
Dialog
Drawer
Dropdown Menu
Empty
Field
Hover Card
Input & Input Group
Input File
Input OTP
Internal Components
Item
Kbd
Label
Marker
Menubar
Message
Message Scroller
Navigation Menu
Pagination
Popover
Progress
Questionnaire
Radio
Resizable
Scroll Area
Select & Combobox
Separator
Sheet
Sidebar
Skeleton
Slider
Sonner
Spinner
Switch
Table
Tabs
Textarea
Toggle & Toggle Group
Tooltip
```

`Button & Icon Button` 等包含多个独立 Header 的来源 Page，以 Header 标题决定最终 Section 是否拆分；不以来源 Page 名强行合并本来独立的文档单元。

## 7. 组件文档单元迁移规则

### 7.1 保留

每个文档单元保留：

- `.Component Page Header` 中的 `Text`；
- Header 标题、用途说明、覆盖文本和布局；
- 名为 `Component`、`Components`、`Content`、`Examples` 的内容；
- Variant matrix、状态矩阵、尺寸矩阵和参数说明；
- 与示例视觉上关联但位于主 Frame 外的浮动 Overlay 或 Instance；
- 主组件、组件集、Variant、Instance 和嵌套 Instance 的关系；
- 不是 Obra 专属文案的通用使用说明。

保留判断不能只依赖节点名。实现必须检查节点层次、画布位置和与示例的视觉关联。

### 7.2 删除

每个文档单元删除：

- Header 中的 `Docs Button`；
- `View documentation` 文本、URL、交互和占位空间；
- Header 上仅用于控制 Docs Button 的 `Show docs button` 属性；
- `.Component Page Footer` Instance；
- 仅生成 Obra Autodocs Attribution 的 Footer 主组件；
- `Component documentation created using Obra Autodocs` 等归属文案。

删除 Docs Button 后必须重新验证 Header 的 Auto Layout，不能留下不可见占位或异常空白。

### 7.3 来源专属文本

删除或改写以下内容：

- Obra、Obra Shadcn、Community Edition、Pro、Pro Blocks；
- 原套件哪些颜色或组件“正在使用”的统计；
- 原套件版本和更新说明；
- 外部 Documentation 链接；
- 授权、归属和 Autodocs 生成说明。

通用的组件用途、Alpha Color 原理和交互解释可以保留其信息，但作为 OpenDesign 文档重写，不保留来源身份。

## 8. Components Page 空间布局

### 8.1 Section 边界

- Section 内容边界使用该文档单元全部保留节点的联合绝对边界计算。
- Section 在内容四周增加 64 px 安全内边距。
- 被保留节点的相对位置不变。
- Section 必须包含属于该示例的浮动节点，不能因其不在主 Frame 内而裁切。

### 8.2 排列算法

- 先对清理后的 Section 名称执行不区分大小写的稳定 A–Z 排序。
- 从画布原点附近开始按行放置，Section 之间保持 256 px 水平和垂直间距。
- 单行累计宽度上限为 12,000 px；放入下一个 Section 会越过上限时换行。
- 新行 Y 坐标等于上一行最高 Section 的底部加 256 px。
- 对异常宽的单个 Section 不缩放内容；该 Section 单独占一行。
- 所有坐标由实际 Section 宽高计算，不使用假设的固定组件宽度。

### 8.3 布局验收

- 任意两个 Section 的边界不得相交；
- 所有保留节点必须位于所属 Section 边界内；
- 不允许负宽高、NaN 坐标或意外裁切；
- 不因重新父子化而改变节点相对位置、Auto Layout、Constraint 或 Variant 关系。

## 9. Variables 目标架构

### 9.1 Collection 与 Mode

| 当前 Collection | 目标 Collection | 目标 Mode |
| --- | --- | --- |
| `raw tailwind colors` | `Color Primitives` | `Default` |
| `theme` | `Color Theme` | `Default` |
| `shadcn colors` | `Color Semantic` | `Light`, `Dark` |
| `border radii` | `Radius` | `Default` |
| `spacing` | `Spacing` | `Default` |
| `typography` | `Typography` | `Default` |
| `shadows` | `Shadows` | `Default` |

两个空 `---` Collection 和 `meta/key` 删除。删除后目标基线是 7 个 Collection、572 个 Variable、22 个 Text Style 和 10 个 Effect Style。

### 9.2 颜色 Alias

颜色关系固定为：

```text
Color Primitives → Color Theme → Color Semantic
```

- 288 个 Primitive Color 保持原值；
- 22 个 Theme Color 保持现有 Alias 目标；
- 27 个 Semantic Color 保持现有 Light/Dark 语义；
- 77 个 Alpha Color 保持 switch、no-switch 和 Light/Dark 行为；
- 不在本次迁移中改变中性色、Destructive 或 Chart Palette；
- 不将 Semantic Color 直接改为 literal value。

### 9.3 Variable 名称归一化

Variable 使用小写 kebab-case，斜杠只表示稳定语义层级；不保留 Collection 名的重复前缀。

| 当前模式 | 目标模式 | 示例 |
| --- | --- | --- |
| `tw-raw/<path>` | `<path>` | `tw-raw/neutral/50` → `neutral/50` |
| `theme/neutrals/<step>` | `neutral/<step>` | `theme/neutrals/900` → `neutral/900` |
| `theme/destructive/<step>` | `destructive/<step>` | `theme/destructive/600` → `destructive/600` |
| `chart colors/chart <n>` | `chart/<n>` | `chart colors/chart 1` → `chart/1` |
| `shadcn colors/<path>` | `<path>` | `shadcn colors/general/background` → `general/background` |
| 空格分隔语义 | kebab-case | `primary foreground` → `primary-foreground` |
| 重复属性名 | 单一属性名 | `heading 3/heading 3 weight` → `heading-3/weight` |
| `line height` | `line-height` | `paragraph/small/line height` → `paragraph/small/line-height` |
| `sm/shadow 2/x2` | `sm/shadow-2/x` | 修复错误属性名 |
| 逗号小数 | 连字符小数 | `out-of-scale/0,75` → `out-of-scale/0-75`（Figma 不允许变量名中的 `.`） |
| Alpha 重复前缀 | 简化级别 | `alpha/white/switch/alpha-85` → `alpha/white/switch/85` |

Radius 的 `radius-` 重复前缀移除；例如 `radius-lg (radius)` 归一化为 `lg`。标准 Spacing 名称 `3xs` 至 `10xl` 保留。

### 9.4 Scope 与 Code Syntax

- 本次结构迁移保留现有 Variable Scope，避免在没有实际产品设计基线时改变 authoring 行为。
- `ALL_SCOPES` 的进一步收敛是后续 token 治理任务，不与本次 Page/名称迁移混合。
- 当前 Code Syntax 保持为空。
- 只有真实代码 token 存在并完成核对后，才添加 WEB、Android 或 iOS Code Syntax。

## 10. Foundations 详细规则

### 10.1 Colors

Colors Section 包含四个连续文档区域：

1. Color Primitives：保留 288 个 Raw Color Swatch；
2. Color Theme：展示 22 个 Theme Alias 到 Primitive 的映射；
3. Color Semantic：展示 27 个 Semantic Color 的 Light/Dark 对照；
4. Alpha Colors：保留 77 个 Alpha Color 的 switch/no-switch 解释和样例。

删除原套件的 “In use” 统计。`tw-raw/white` 和 `tw-raw/black` 必须补入 Primitive 文档视图，因为当前 Raw Colors 画面没有展示这两个 Variable。

### 10.2 Typography

- 保留全部 22 个 Text Style 和现有示例矩阵；
- 保持 Geist、Geist Mono 和当前字号、行高、字重、字距的视觉值；
- 删除 `Note about fonts` 中针对原套件的说明；
- 统一 Variable 名称后继续让 Text Style 绑定 Variable；
- 以当前 Text Style 的可见值作为无视觉变化迁移基线，修复四个未绑定的 paragraph spacing：
  - Heading 2：Variable 调整为 28 并绑定；
  - Heading 3：Variable 调整为 24 并绑定；
  - Heading 4：Variable 保持 20 并绑定；
  - Caption：Variable 调整为 0 并绑定。

后续视觉设计可以重新定义这些值，但本次迁移不能产生排版变化。

### 10.3 Spacing 与 Radius

- 根据现有 Variable 自动生成完整的名称、数值和可视化样例；
- 保留标准 scale 和 out-of-scale token；
- 不因当前没有节点引用而删除 token；
- 文档视图使用归一化后的名称。

### 10.4 Shadows 与 Focus Rings

- 保留 51 个 Shadow Variable；
- 保留 7 个 elevation Effect Style：`shadow-2xs` 至 `shadow-2xl`；
- 保留并单独展示 3 个 Focus Ring Effect Style：`focus ring`、`focus ring sidebar`、`focus ring error`；
- 不改变效果层顺序、Alias、offset、blur、spread 或 color；
- 删除“阴影在 Dark Theme 中不可见”这一未经 OpenDesign 视觉基线确认的断言。

### 10.5 Icons

- 保留所有 24 × 24 Lucide 主组件；
- 保留 `Lucide / icon-name` 组件命名和 Used/Unused 布局；
- 删除 Obra、Pro Blocks、Obra Icons 和外部 Documentation 说明；
- 当前 111 个 Used Icon 和 1,586 个 Unused Icon 中，有一个重复的 `Lucide / square-dashed-mouse-pointer`；
- 使用 Used Grid 中的主组件 `1957:28606` 作为唯一主件；
- 将另一个主组件 `2017:7903` 的 Instance 重定向到唯一主件后删除重复主组件；
- 目标 Icons Section 有 1,696 个唯一 Lucide 主组件。

## 11. 命名与代码同步

### 11.1 Figma 命名

- Page、Section、Component、Component Property、Variant、Variable 和 Style 使用英文；
- Documentation 和解释性正文使用中文；
- 组件展示名保持与常见代码组件名一致的 PascalCase/Title Case 语义，不为视觉层强制使用文件名格式；
- Variable 使用小写 kebab-case 和斜杠分组；
- Lucide 图标保留 `Lucide / ...` 资产命名。

### 11.2 全局状态和来源清理

从 Page、Section、Component、Component Set、Variant、内部组件、Instance、Header 标题和其他名称字段中移除：

```text
•
- NEW
(OC)
- Nova
— Obra Autodocs
```

清理只删除上述标记及其相邻多余空格，不改写名称的其他部分。

### 11.3 与代码的关系

- Figma 可以存在尚未实现的组件和 token；
- 尚未实现不等于待删除；
- 当组件进入代码时，组件名、公开 Property、Variant 和状态必须建立语义对应；
- 代码内部 Helper 不要求在 Figma 中建立组件；
- Figma 名称和代码导出名不同时，使用真实 Code Connect 或 Code Syntax 记录差异；
- 本次迁移不创建虚假的代码映射。

## 12. 安全、失败与恢复

- 执行任何删除或批量重命名前，创建清晰命名的 Figma Version History 快照；
- 先完成只读 Inventory，再执行结构迁移；
- 按 Cover/Documentation、Foundations、Components、清理旧 Page、最终验证的顺序分阶段提交 Figma undo checkpoint；
- 删除节点前验证其 ID、类型、名称和预期父节点；
- 不按模糊文本或广泛正则直接删除节点；
- 任一阶段出现丢失主组件、断开 Alias、节点越界或数量异常时立即停止，不继续后续删除；
- 失败恢复优先使用当前阶段 Undo；跨阶段失败使用迁移前 Version History 快照。

## 13. 验收标准

### 13.1 信息架构

- 顶层恰好存在约定的 7 个 Page，名称和顺序完全一致；
- 不存在额外 `---`、About、Changelog、Pro、OC 或 Prototype Page；
- Patterns、UX Flows、Screens 在没有真实内容时保持空白，不填充虚构设计。

### 13.2 Components

- 所有有效来源组件都有明确目标 Section；
- Section 按稳定 A–Z 顺序排列；
- 没有 Section 重叠、越界或裁切；
- Header Text 保留，Docs Button 和 Footer 全部移除；
- Component、Examples、Variant matrix 和浮动示例内容完整；
- 主组件、Instance 和嵌套 Instance 关系有效；
- Assets 中可以检索全部保留组件。

### 13.3 Foundations

- 存在 7 个目标 Variable Collection 和 572 个 Variable；
- 没有 `Mode 1`、`shadcn` 或 `shadcn-dark` Mode 名；
- 没有断开、循环或缺失值 Alias；
- 22 个 Text Style 与 10 个 Effect Style 全部保留；
- Typography 四个 spacing Variable 与 Style 完成绑定且迁移前后视觉值不变；
- Icons 有 1,696 个唯一 Lucide 主组件且不存在重复名称；
- Colors 文档覆盖 Primitive、Theme、Semantic Light/Dark 和 Alpha；
- Shadows 文档覆盖 7 个 elevation 与 3 个 focus ring。

### 13.4 来源清理

全文件搜索不得发现：

- Obra、Obra Shadcn、Community Edition、Pro Blocks；
- `View documentation`、`Component documentation created using Obra Autodocs`；
- `(OC)`、`- Nova`、`- NEW`、`— Obra Autodocs`；
- `.Component Page Footer` Instance；
- Header 中的 `Docs Button`。

`Pro` 只能按完整来源短语或已确认的 Obra 页面识别，不能删除普通文案中无关的同名片段。

### 13.5 代码边界

- 仓库运行时代码没有因本次 Figma 迁移而变化；
- Spec、Plan 或一次 Figma 调用不得被描述为 Desktop 已实现新的 UI；
- 未创建未经验证的 Code Syntax 或 Code Connect。

## 14. 交付物

实施完成时应交付：

1. 改造后的同一个 OpenDesign Figma 文件；
2. 迁移前后的 Page、Collection、Variable、Style、Component 和 Instance 数量报告；
3. 删除和重命名清单；
4. Alias、Binding、重复名称、布局重叠和来源文本的验证结果；
5. 已知但明确留给后续视觉设计或代码同步的事项。

## 15. 后续阶段

本 Spec 获得书面确认后，下一步只编写实施 Plan。Plan 必须把 Figma 改造拆成可验证、可回滚的顺序步骤，并给出每一步的只读前置检查、修改范围和验证脚本。未经 Plan 确认，不执行 Figma 写入。
