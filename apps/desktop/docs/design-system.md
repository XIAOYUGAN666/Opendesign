# Desktop Design System

最后文档复核：2026-11-02（知识库视觉基线与官方组件主题；各项验收以实际记录为准）

Desktop 的 UI 基线是 Next.js App Router 的 Tailwind CSS v4、shadcn/ui Base Nova + Base UI，以及 assistant-ui 官方 Elements。本页基于现有 shadcn 主题层，统一 semantic colors、radius、字体、产品界面状态与视觉验收方法，不引入独立的组件文档平台。代码、registry 配置和可执行测试是当前事实源；设计稿只作为视觉参考，不替代运行证据。

本页区分当前视觉基线和后续设计/验收要求；后者尚未由本轮 UI 测试证明。实施顺序见[前端改进路线](../../../docs/roadmap.md#desktop-前端设计与工程改进)，组件、状态与性能规则见[Frontend 工程规范](frontend-engineering.md#组件与状态设计)。

## 产品界面与信息层级

知识库的卡片、文档表和原文/分块双栏共用标题及操作行节奏；返回统一 `Undo2` 与“返回”。格式图标按实际 MIME 使用带 MIT 许可的 vscode-icons。状态点紧邻文字，固定状态宽度及行高；可选进度位于下方，取消/重试靠进度，信息眼睛位于其后。批量栏位于所属内容区域中下方。

筛选复用同一官方 Popover/Checkbox，带多选、计数、清空及应用，组内为或、组间为且。Dialog/AlertDialog 居中；保留必要风险/数据流说明，删除原型自述。Base UI/shadcn Toast 中上方按操作身份更新，三条折叠、五条展开，排序/搜索等即时动作不提示成功。卡片排序目标改为独立手柄：悬停／聚焦显示，鼠标移动 6px 启动；正文点击进入、三点打开菜单。水平浮层、邻卡让位、Escape 和键盘/reduced-motion 保持等价结果。省略模式仅折叠过长的文本、代码和辅助内容。

2026-11-02 的知识库专项浏览器验收覆盖 1280×840 与 820×620、浅深主题、实际长按/邻卡动画、混合状态固定槽、提示顺序和七类分块。reader 在主侧栏右侧保持双栏，窄窗口通过内容区域水平滚动到达两侧工具栏；它不覆盖主侧栏，也不把主导航挪进 reader。Tauri MCP 已核对真实三页 PDF 和原始图表，不将合成页面截图当作全部系统缩放比例的证明。

OpenDesign 的界面应让工程师随时理解：正在处理哪个项目/会话、有哪些可用上下文、当前任务处于什么阶段、是否需要自己决定，以及结果有什么证据。首要操作是表达意图、查看过程和作出决定。

| 当前页面               | 主任务与主要区域                            | 设计重点                                             |
| ---------------------- | ------------------------------------------- | ---------------------------------------------------- |
| `/` 对话               | 项目/会话树、消息、Composer、工具活动与审批 | 阅读和输入优先；审批是唯一决定入口；产物区当前为占位 |
| `/knowledge` 知识库    | 目录、文档、摄取与发布状态                  | 区分上传/处理/可检索；显示失败出口和真实数据处理边界 |
| `/plugins` 插件        | 目录、专属详情、安装与连接状态              | 分开表达安装、软件可用、Provider 与 Agent attachment |
| `/plugins/skills` 技能 | 目录、文件预览、安装/信任/启用              | 安装不等于启用；导入与信任有明确确认                 |

以上布局由当前 route 和产品组件拥有，不新增导航壳层。窗口标题栏处理本机窗口操作；主侧边栏处理导航及项目/会话；页面内容处理当前任务；Dialog/Popover 只承载局部决定或补充信息。避免把同一状态重复堆到全局 banner、消息和 Composer。

对话消息视口贴底时持续跟随流式回答；用户上滑阅读较早内容时暂停，回到底部后恢复跟随。Composer 保持在 Thread viewport footer 内，最新回答显示在输入区上方。

采用已确认的知识库第 31 轮原型配色与现有字体加载方式。主要操作、普通操作、风险操作使用现有组件 variant；风险和失败同时有文字与图标，不能仅靠红色。只在内容确实独立时使用 Card，已有树、表格、列表和工具时间线保持各自容器模型；不为美观添加假指标、未接通按钮或营销区块。

## Composer 技能／插件菜单

插件与技能目录采用相同的卡片尺寸、两行简介截断和页面间距；技能包使用默认图标。插件目录与插件详情均在侧栏右侧的内容区域内水平居中，最大宽度为 `max-w-6xl`，窄窗口保留页面内边距。详情中的技能按图标、名称和简介排列，信息区仅展示已有字段，外部链接使用图标入口。技能包的更新与卸载由现有操作负责，状态未确认时不显示常驻同步提示。

插件和技能包的技能详情共用阅读弹窗：顶部保留技能名称与可用的启用开关，信息卡展示名称和描述，正文区域独立滚动并隐藏已在信息卡呈现的 frontmatter。未安装的技能预览不显示启用开关。

官方 `composer-trigger-popover.aui.tsx` 保留 adapter、matcher、选择及键盘机制，只定制展示：面板与 Composer 同宽，标准总高 320px，上方间距 8px，标题固定、候选列表内部滚动；可视区不足时降低最大高度。每行是图标、名称与单行截断说明，不分来源或分类。技能直接使用 lucide `Boxes`；插件菜单通过 `iconMap` 图片组件使用 Host 已验证的 `composerIcon`，不按软件名称维护静态图片映射。列表和详情使用同版本的 `logo`；深色主题优先对应深色变体，缺失或加载失败回退 lucide `Box`。品牌色仅作局部点缀，不覆盖主题、正文和状态色。

输入胶囊采用 npm `LexicalComposerInput` 的 `directiveChip` 展示扩展，历史用户文本采用官方 `createDirectiveText`。两者共享默认 formatter，使用紧凑的蓝色文字与浅色底区分普通正文；技能显示 `Boxes`，插件按身份读取已有 `composerIcon` 并保留缺失时的回退图标。超过 50 项时官方列表尚无虚拟化，当前实现不声称满足该规模的仓库要求。

## 来源与目录

| 层                            | 当前来源                                                                                               |
| ----------------------------- | ------------------------------------------------------------------------------------------------------ |
| Font loader                   | `src/app/layout.tsx`                                                                                   |
| Global CSS 与 semantic tokens | `src/app/globals.css`                                                                                  |
| shadcn primitives             | `src/components/ui/`，由官方 registry 生成                                                             |
| assistant-ui Elements         | `src/components/assistant-ui/elements/`，由 assistant-ui registry 生成                                 |
| 全局产品组件                  | `src/components/app-title-bar.tsx`、`src/components/app-sidebar.tsx`、`src/components/MyAssistant.tsx` |
| Desktop 能力适配层            | `src/lib/desktop/window.ts`，跨组件复用的 Tauri 窗口能力                                               |
| Chat route 组件               | `src/components/chat/conversation/` 与 `src/components/chat/artifact/`                                 |
| Workspace/approval 产品组合   | `src/components/chat/`                                                                                 |
| Knowledge 产品组合            | `src/components/knowledge/`                                                                            |
| Plugin/skill 产品组合         | `src/components/plugins/`                                                                              |
| Runtime/theme composition     | `src/components/MyAssistant.tsx`、`theme-provider.tsx`、`mode-toggle.tsx`                              |
| hooks 与 typed lifecycle      | `src/hooks/`、`src/lib/agent-server/`                                                                  |

`components.json` 保持官方 aliases：`components: "@/components"`、`ui: "@/components/ui"`、`hooks: "@/hooks"`、`lib: "@/lib"`、`utils: "@/lib/utils"`。官方生成文件保持 registry 的路径、名称和大小写；产品组合写在相邻 owner 中。主 Composer 是记录的窄例外：官方 Thread 没有 Composer slot，因而仅在本地 `thread.aui.tsx` 的主 Composer 区域采用官方 `ComposerPrimitive` Runtime 示例，不引入产品私有 state、slot 或 adapter。

Todo 的局部组合也保留在 Elements 内：官方 `TodoList` 与产品 `TodoListPopover` 同放 `todo-list.tsx`，后者只接入官方状态 Hook 与现有 Popover。底部控件挂载在 `thread.aui.tsx`，不另建浮窗组件文件；官方 registry 更新需要保留这两处已确认的组合。

## Tokens 与主题

`src/app/globals.css` 定义 `background`、`foreground`、`card`、`muted`、`border`、`ring` 以及 sidebar family 的 semantic tokens。产品组件只使用这些 tokens，不把颜色值散落在 JSX 中。

全局视觉角色以已确认的知识库第 31 轮原型为基准，取代旧中性主题。主操作 `primary` 保持深色／深色主题下的浅色；交互强调 `brand` 独立用于文件夹、勾选、开关、进度、定位和链接，不能把全部按钮改成蓝色。

| 角色                     | 浅色                  | 深色                  |
| ------------------------ | --------------------- | --------------------- |
| background / foreground  | `#ffffff` / `#202329` | `#1c1d20` / `#e5e7ec` |
| muted / muted-foreground | `#f7f8fa` / `#737985` | `#23252a` / `#9a9fab` |
| border                   | `#e7e9ed`             | `#33363d`             |
| brand / accent           | `#3c5dcb` / `#edf1fd` | `#9cadf9` / `#303951` |
| sidebar / hover          | `#f8f9fb` / `#f5f7fb` | `#191a1d` / `#282b32` |
| status-success           | `#377a59`             | `#8fcca9`             |

成功、失败和一般反馈分别使用 `feedback-*` 的背景、前景和边框角色；阴影集中为 `elevation-*`，不在业务 JSX 散落原始颜色。默认操作和输入控件高 38px，紧凑控件／返回高 32px；控件圆角 6px、目录卡片 10px、Dialog／AlertDialog 14px。普通弹窗宽 480px、内边距 24px；分块编辑宽 940px，受可视区约束。官方 owner 内统一调整外观，保留 Base UI 的 Portal、焦点管理、关闭和键盘行为。

目录默认三列，1200px 以下两列、800px 以下一列；卡片高 146px、间距 20px、文件夹底座 36px。2026-11-03 已确认目标改为 dnd-kit Sortable／DragOverlay 拥有传感器、碰撞与过渡，移除旧整卡长按和自写 Pointer Events／RAF／WAAPI 引擎。手柄位于左边缘，不挤动图标、名称或三点；浮层无旋转、缩放 1.02、落下约 180ms。只在松手提交完整 ID 顺序，取消不提交；实际完成与验证仍以源码和测试为准。

主题由 shadcn Next.js 推荐的 `next-themes` 方案拥有：`ThemeProvider` 使用 `attribute="class"`、`defaultTheme="system"`、`enableSystem`、`disableTransitionOnChange`；Root `html` 使用 `suppressHydrationWarning`。`ModeToggle` 提供浅色、深色和跟随系统三个选项，浏览器可见的 class 与 reload 持久化由 Playwright 覆盖。

## Typography

字体是 Desktop Design System 的全局基础，不由单个组件加载。`src/app/layout.tsx` 是唯一 font loader owner，直接调用 `Noto_Sans_SC` 与 `Geist_Mono`，避免重复调用 `next/font`。

| 字体                  | 官方加载配置                                                                            | 角色                  | fallback                                   |
| --------------------- | --------------------------------------------------------------------------------------- | --------------------- | ------------------------------------------ |
| Noto Sans SC Variable | `Noto_Sans_SC`、`display: "swap"`、`preload: false`，不指定 `weight`/`subsets`          | 中文正文、界面和标题  | `ui-sans-serif`、`system-ui`、`sans-serif` |
| Geist Mono Variable   | `Geist_Mono`、`display: "swap"`、`preload: true`、`subsets: ["latin"]`，不指定 `weight` | 代码、命令、路径和 ID | Noto Sans SC 后接系统 monospace family     |

两者都使用 `next/font/google` 的 Variable Font 默认 weight 范围，并保留 Next.js 默认 `adjustFontFallback`。当前 Next.js 16.3.3 的 `Noto_Sans_SC` 类型没有中文 subset 名称，因此不填写虚构的 `chinese-simplified`；`preload: false` 避免在没有可声明中文 subset 时产生不恰当的全量 preload。字体在构建阶段从 Google Fonts 获取，Next/Tauri 静态产物从本地 `out/_next/static/media/` 提供，产品运行时不请求 Google。

Root Layout 将两个 `.variable` class 与 `antialiased` 放在 `<html>`；Tailwind CSS v4 在现有 `@theme inline` 中公开稳定接口：

```css
--font-sans: var(--font-noto-sans-sc), ui-sans-serif, system-ui, sans-serif;
--font-heading: var(--font-noto-sans-sc), ui-sans-serif, system-ui, sans-serif;
--font-mono:
  var(--font-geist-mono), var(--font-noto-sans-sc), ui-monospace,
  SFMono-Regular, Menlo, Monaco, Consolas, "Liberation Mono", "Courier New",
  monospace;
```

`html` 使用 `font-sans`；`h1`–`h6` 使用 `font-heading`；`pre`、`code`、`kbd`、`samp` 使用 `font-mono`。中文出现在代码中时，Geist Mono 无对应 glyph 后回退到 Noto Sans SC。

| 语义角色                    | 当前尺度与字重                              |
| --------------------------- | ------------------------------------------- |
| Welcome/Display             | `text-2xl font-medium tracking-tight`       |
| Markdown H1/H2              | `text-xl`/`text-lg` + `font-semibold`       |
| Markdown H3/H4              | `text-base` + `font-semibold`/`font-medium` |
| Markdown H5/H6              | `text-sm` + `font-semibold`/`font-medium`   |
| 对话正文                    | `text-sm leading-relaxed`                   |
| Composer                    | `text-base`                                 |
| 标题栏、Panel、主要控件     | `text-sm font-medium`                       |
| 状态和辅助说明              | `text-sm font-normal`                       |
| Caption、metadata、duration | `text-xs`；数字按需使用 `tabular-nums`      |
| Code block/inline code      | assistant-ui 官方比例，统一继承 `font-mono` |

`components/ui/**` 与 `components/assistant-ui/elements/**` 仍由各自官方 registry 拥有。assistant-ui Markdown element map 是富文本排版 owner；其中 `text-[13px]`、`text-[0.85em]` 等上游特殊比例原样保留，不再叠加 shadcn Typeset。产品正文使用上表的 Tailwind scale；经确认的原型组件比例在官方 owner 中统一定义（例如弹窗标题 19px、操作反馈 13px），不得由各业务弹窗自行叠加。

禁止在其他文件重复调用相同 font loader、安装 `@next/font`/`@fontsource`、添加 Google Fonts `<link>` 或 CSS CDN `@import`、手写 font metrics、建立第二套 Typography token，以及让 `--font-sans`/`--font-heading`/`--font-mono` 自引用。

## 组件组合

- shadcn `Sidebar` 提供主导航的可折叠、ARIA 和移动端基础行为；`AppSidebar` 组合新对话、历史 Thread List 和历史分组状态。
- shadcn `Resizable` 提供 `(chat)` 的横向对话/产物区域和可聚焦键盘分隔条；初始空 Thread 仅渲染占满可用宽度的对话区域，不渲染产物 slot 或分隔条。当前 Thread 非空后，对话区域为 70% 默认、40%–80% 边界，产物区域为 30% 默认、20%–60% 边界；`ConversationHeader` 使用 `PanelRight` 切换产物区域可见性，该状态仍由 route layout 持有，不另建 panel/session framework。
- assistant-ui `Thread`、Composer、Markdown、attachment、reasoning、tool fallback 等由官方 registry source 组合；主 Composer 使用官方 `ComposerPrimitive`、`AuiIf` 与 shared surface tokens，采用 `20rem` 理想最小宽度、`48rem` 最大宽度并在对话 viewport 中水平居中，空会话与已有消息使用同一尺寸规则。`MyAssistant.tsx` 中 `MyAssistantProvider` 的官方 runtime 继续管理 draft、send、cancel 与 running state；`MyAssistant` 只渲染 `Thread`。
- Composer action row 的左侧顺序固定为 `size-8` 加号/附件槽、权限选择器；附件控件按 runtime 实际 capability 显示，不可用时仍保留该槽位。右侧顺序固定为模型选择、按 capability 显示的语音输入、发送/停止。权限选择器使用紧凑 shadcn `Button` 触发器和从上方左对齐展开的 `DropdownMenuRadioGroup`；每项显式启用官方 `closeOnClick`，鼠标或键盘选中即关闭，普通策略重复选择不重复保存。策略展示以服务端读回结果为准，关闭菜单不表示保存成功。“完全访问权限”使用 `text-destructive` 与警示图标，选中后收起菜单并打开确认 Dialog，取消不提交、确认才保存；已选完全访问权限时仍可重开说明。loading、不可用、更新中和 recovery-blocked 状态不得虚构当前权限。
- grouped reasoning 使用官方 `ReasoningRoot/Trigger/Content/Text`；Run Activity 接受后端根运行事实，通用 Task Card 读取原生嵌套消息，TaskTray 位于折叠区外。折叠摘要按“状态与用时、展开箭头”的顺序展示；局部折叠选择不复制任务状态。
- `SidebarHeader`、`ConversationHeader`、`ArtifactHeader` 统一使用 `h-12` 标题栏高度；`ConversationHeader` 从 assistant-ui active thread state 读取与历史记录对应的真实标题，并提供 `PanelRight` 产物开关；`ArtifactEmpty` 是本产品 route 专属叶子，产物仍是可审查的 Empty 占位，不宣称已有 preview/data。
- `TitleBar`（位于 `components/app-title-bar.tsx`）将 ModeToggle 与 `lib/desktop/window.ts` 提供的 Tauri window controls 组合进全局标题栏。

- Todo 摘要位于 Composer 上方、居中箭头/等待指示器的左侧；点击或悬停展开完整官方列表，浮窗受可用 viewport 宽高约束并允许内部滚动。使用 semantic tokens、完成计数和官方状态图标；不虚构后端未提供的 revision。停止、失败或等待确认保留实际任务状态。

组件必须覆盖 keyboard/focus、ARIA、contrast、disabled/loading/error、窄窗口和长文本。每个组件的测试就近放在其 `__tests__/`。

### 工具行与展开内容

运行过程采用统一节奏：顶层思考、commentary 与工具组之间间隔 12px，同一 source 内外保持一致；思考/工具组标题及工具行高 24px（16px 图标、上下各 4px），展开组标题和首行之间及相邻工具行之间不叠加额外 gap。详情面板紧跟所属工具行，保留原内容 padding 和有界滚动。

思考栏默认复用无边框 ghost 外观，标题及正文为 12px，类型图标为 16px、1.75 stroke，箭头为 12px，悬停/键盘聚焦/展开可见规则与工具行相同。运行时标题为“正在深度思考”并使用现有 shimmer，完成后为“已思考”且停止闪光；未提供活动状态的通用标题为“思考”。保留原思考自动开闭、手动选择和滚动行为。

工具行与工具组的标题统一使用小字号（text-xs，12px），展开箭头统一为 12px；操作类型图标保持 16px。

工具行及工具组的展开箭头在收起且未悬停时隐藏，鼠标悬停当前触发器或键盘聚焦时显示，展开后持续显示；收起并移开鼠标后重新隐藏。保留箭头占位以避免文字跳动，父组展开或悬停不揭示其子工具的箭头。

工具类型图标使用 16px 单色线框、1.75 stroke，运行状态单独表达，不用 spinner、勾或叉替换类型。运行中的工具标题和工具组摘要使用官方 shimmer；减少运动时停动画并保留文字。工具组显示按出现顺序去重的操作摘要和真实失败数，保留 commentary 分隔、官方折叠与键盘行为。运行时自动展开，source 封口且组内全部结束后自动收起；用户选择优先，收组后重开保留单次详情选择。

展开内容按实际数据分类：命令采用 TerminalBlock，文件阅读采用内容面板，编辑采用只读 CodeDiff，查询采用结果行，网页采用轻链接列表，知识返回采用正文，Todo/Task 复用现有 owner，MCP 参数与返回结果上下同时可见。面板使用中性低饱和背景、细边框、圆角及有界滚动；没有事实的耗时、行号、退出码和统计不补造。编辑差异缺失、冲突或超限时说明不可用并保留原工具结果，不能将沙箱 diff 表述为本机文件已写回。

## 官方 CLI

新增 shadcn 或 assistant-ui 组件前先阅读当前官方文档，再执行 `view`、`--dry-run` 和对应的 `add`。当前安装的 registry source 可能与已锁定的 runtime package 有版本差异；发现 API 不兼容时记录版本边界，不能把未发布 API 手工混入产品组件。

```powershell
cd apps\desktop
pnpm exec shadcn info --json
```

## 界面状态与反馈

以下是产品组件设计与验收要求，不表示所有页面已满足。

| 状态              | 用户应看到什么                               | 行为与 owner 约束                                      |
| ----------------- | -------------------------------------------- | ------------------------------------------------------ |
| 首次加载          | 与最终布局对应的 Skeleton/Spinner 和明确标签 | 不用空白冒充空目录；避免焦点与内容跳动                 |
| 无数据/无搜索结果 | Empty、原因与已接通的下一步                  | 区分首次使用和筛选无结果；不伪造示例项目或文件         |
| 可用/选中         | 主任务、选中项和当前上下文                   | 选中状态有语义；保持原列表顺序和当前会话绑定           |
| 提交中            | 保留原按钮标签并显示 Spinner                 | 同一请求防重复；不阻断无关区域，不暗示已经成功         |
| 长任务            | 真实阶段、已知字节/计数、适用的取消          | 未知总量用不确定 Progress；导航不停止后台任务          |
| 等待审批          | 动作、必要风险说明和明确决定                 | 决定只从 ApprovalPresentation 提交，工具卡片不重复批准 |
| 成功              | 权威确认的结果与可检查证据                   | “请求已受理”“已完成”“结果已验证”分别表达               |
| 错误/不可用       | 安全原因、影响范围、适用的重试/恢复          | 就地反馈；没有接通的恢复能力不提供假按钮               |
| 取消/状态未确认   | 已确认取消或“状态未确认”                     | 不把流停止、页面卸载或本地计时结束当作完成             |

行内信息适合字段错误和持续状态，Alert 适合阻断/需要行动的问题，Dialog 适合明确决定，Popover/Tooltip 适合补充说明。关键失败、审批和操作终态不能只显示在短暂 toast 中。需要 tooltip 才能理解的主要操作应优先改进标签。

项目删除文案说明从列表移除、保留文件和会话绑定；会话删除遵循独立 Agent contract，不混称项目归档。权限保存只影响新运行，已有任务保留冻结权限。中文按钮用具体动作，状态用简短事实；技术诊断不得把 token、命令、环境值或未经允许的本地路径呈现给用户。

## 布局与可访问性验收

以下是验收目标。现有尺寸仍以本页“组件组合”与 owning source 为准，设计稿不能自行改变 runtime 边界。

- 用固定 CSS viewport 检查 1440×900 标准桌面、1024×768 窄桌面、1920×1080 宽桌面与 390×844 浏览器响应式回归；后者不构成移动端产品支持承诺。Windows WebView 另检查 100%/125%/150% 系统缩放及键盘使用。
- 窄窗口优先保住阅读与输入。用 `min-w-0`、换行/截断、现有 Sidebar/Resizable 和内部滚动处理空间；超过容器的表格/代码可局部横向滚动，主要按钮、审批决定和 Dialog footer 不被裁切。新的 pane 折叠策略需先设计并验收，不能当作当前能力。
- 浅色、深色、系统主题分别检查；hover、focus、selected、disabled、loading、error 都有可辨差异。控件文字采用已定义的 Typography，避免靠逐处任意字号修复布局。
- 采用 [WCAG 2.2 AA](https://www.w3.org/TR/WCAG22/) 作为可访问性验收目标：普通文本对比度至少 4.5:1，大文本至少 3:1；必要控件边界/状态与相邻颜色至少 3:1。APCA 可辅助视觉评估，不能代替此目标或据此声明符合标准。
- 优先复用 Base UI 的键盘与焦点机制，遵循 [WAI-ARIA APG](https://www.w3.org/WAI/ARIA/apg/patterns/)。Tab 顺序符合阅读顺序；焦点可见且不被 sticky 区域遮挡；Dialog 标题、Escape、焦点归还和 keyboard-only 路径逐项验证。
- 命中区域按产品规则至少 24×24 CSS px，触控布局优先 44×44；小图标可以扩展 hit area。复杂手势有点击/键盘替代，不禁用缩放。表单 label、description、invalid 状态保持关联。
- 流式回答避免逐 token 重复朗读；同一状态只保留一个 live announcement。图标有可访问名称，状态不只靠颜色；日期、时长、大小按 locale 显示，数值比较使用 `tabular-nums`。
- 动画解释展开、定位和状态变化；优先 `transform`/`opacity`，明确 transition 属性，支持 `prefers-reduced-motion`。保留已安装组件必要的展开行为，不为规则机械改写官方动画。
- 长名称、长中文/英文混排、长 Markdown、无内容和密集列表都要检查。Composer 的中文 IME、主/编辑输入、粘贴与 mention 菜单分别验收；官方读屏缺口保持披露，不能因采用 primitive 就宣称整页无障碍已通过。

## 设计到实现的工作流

按 Build Web Apps 的完整界面设计与比对思路，在现有产品中以一个可验收的使用流程为单位推进。

1. **确定流程。** 写清入口、用户动作、权威状态、成功/失败出口、允许文案和本次改动区域；先截图记录当前界面，保留真实信息架构。
2. **设计完整表面。** 主要 redesign 使用 Image Gen 生成完整主屏和必要的审批、错误、窄窗口细节；现有设计系统内的小修直接用现有界面作参考。图中的数据仅是明确标记的设计示例，不增加产品能力或虚构工程证据。
3. **确定可审查的设计基准。** 视觉方案明确后再实现。提取布局、背景/semantic token 映射、Typography、间距、图标、组件 variants、允许文案和响应式行为；新的颜色/角色只由现有 token owner 定义，不建立第二份 token 表。
4. **按 owner 实现。** 复用 shadcn/Base UI、assistant-ui 官方 API 和现有 clients；输入、控件、导航均为真实代码。实现范围是被设计的流程，placeholder、无动作按钮和静态截图不能充当产品 UI。
5. **比对并修正。** 用同尺寸、同主题、同数据状态的真实渲染截图检查文案、布局、字体、颜色、间距/容器、图标、窄窗口和重要状态。记录差异、证据、修正或明确限制；主要内容裁切、死按钮和错误 overlay 必须处理。
6. **分层验收。** focused 行为测试、仓库全量门禁、浏览器交互/截图和适用的 Tauri 原生流程分别形成证据。build 通过不能代替视觉验收，图片相似也不能证明审批与工程软件操作正确。

具体检查与报告格式见[前端视觉与交互验收](../../../docs/development/testing.md#前端视觉与交互验收)。截图和临时 QA 脚本默认放仓库外；稳定规则回写本页与工程规范，不为每次修图建立永久报告或组件平台。

## 当前缺口

- 真实产物 preview/data、Settings 和生产 installer 完整验收仍缺失；工具活动、Approval Card 与 Thread 重命名/删除已有接线，归档展示不等于完整归档/恢复操作路径。
- Composer 引用菜单的大规模列表和完整读屏关联仍有官方兼容限制；本轮未测量所有页面的性能或无障碍符合性。
- 附件原生输入、插件/技能、真实 model 与工程软件的验证边界见[当前状态](../../../docs/status.md)及对应 native checklist，不能由 Jest/浏览器 fixture 代替。

## Portal 层级与插件交互

Select 默认在触发器下方展开并右侧对齐，不按当前选中项覆盖触发器；长列表最大 320px，在窗口边缘由 Base UI 避让并保留内部滚动。知识库文档与分块共用筛选面板，滚动区域预留稳定滚动条槽，数量列与滚动条之间至少留出 12px。

插件与知识库共用基础控件、Toast 和卡片 hover 阴影；插件路径与说明按钮采用 `soft-selected` 深灰 variant，不改变全局 primary。`selection-surface/foreground` 与 `catalog-card-hover-*` 在 globals.css 中同源声明，卡片动作槽使用 `catalog-action` 尺寸。

页面内 sticky 使用局部 isolation；普通菜单、Dialog、Dialog 内菜单和 Toast 分别消费 `layer-menu/dialog/dialog-menu/toast`。菜单 Positioner 通过只负责界面层级的 React context 跟随 Dialog，避免 Portal 丢失 CSS 继承导致遮挡。此 context 不持有业务状态、操作或安装数据；焦点和 modal 行为仍由 Base UI 拥有。

目录卡片统一 104px 高、18px 内边距、36px 图标与操作命中区，动作图标为 22px，描述保留两行空间；悬停/聚焦/菜单打开只改变 token 控制的边框和阴影，不改变几何尺寸。设置 Dialog 约 560px，技能 Markdown Dialog 约 674px；二者使用同一 modal 行为与 overlay roles，页面滚动容器保留 stable gutter。
