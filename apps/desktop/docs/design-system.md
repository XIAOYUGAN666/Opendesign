# Desktop Design System

最后核实：2026-09-14

Desktop 的 UI 基线是 Next.js App Router 的 Tailwind CSS v4、shadcn/ui Base Nova + Base UI，以及 assistant-ui 官方 Elements。这里的 Design System 指 shadcn 主题层：semantic colors、radius、字体变量和组件状态的统一，不引入独立的组件文档平台。代码、registry 配置和可执行测试是当前事实源；设计稿只作为视觉参考，不替代运行证据。

## Composer 技能／插件菜单

官方 `composer-trigger-popover.aui.tsx` 保留 adapter、matcher、选择及键盘机制，只定制展示：面板与 Composer 同宽，标准总高 320px，上方间距 8px，标题固定、候选列表内部滚动；可视区不足时降低最大高度。每行是图标、名称与单行截断说明，不分来源或分类。技能直接使用 lucide `Boxes`；插件菜单直接读取项目根 `public/plugin-icons/rhino.svg`、`dlubal-rfem.svg`。

输入胶囊采用 npm `LexicalComposerInput`，历史用户文本采用官方 `createDirectiveText`。两者共享默认 formatter；品牌图标仅菜单按条目区分，历史／输入胶囊沿用官方按 type 与 fallback 的能力。超过 50 项时官方列表尚无虚拟化，当前实现不声称满足该规模的仓库要求。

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
| Runtime/theme composition     | `src/components/MyAssistant.tsx`、`theme-provider.tsx`、`mode-toggle.tsx`                              |
| hooks 与 typed lifecycle      | `src/hooks/`、`src/lib/agent-server/`                                                                  |

`components.json` 保持官方 aliases：`components: "@/components"`、`ui: "@/components/ui"`、`hooks: "@/hooks"`、`lib: "@/lib"`、`utils: "@/lib/utils"`。官方生成文件保持 registry 的路径、名称和大小写；产品组合写在相邻 owner 中。主 Composer 是记录的窄例外：官方 Thread 没有 Composer slot，因而仅在本地 `thread.aui.tsx` 的主 Composer 区域采用官方 `ComposerPrimitive` Runtime 示例，不引入产品私有 state、slot 或 adapter。

Todo 的局部组合也保留在 Elements 内：官方 `TodoList` 与产品 `TodoListPopover` 同放 `todo-list.tsx`，后者只接入官方状态 Hook 与现有 Popover。底部控件挂载在 `thread.aui.tsx`，不另建浮窗组件文件；官方 registry 更新需要保留这两处已确认的组合。

## Tokens 与主题

`src/app/globals.css` 定义 `background`、`foreground`、`card`、`muted`、`border`、`ring` 以及 sidebar family 的 semantic tokens。产品组件只使用这些 tokens，不把颜色值散落在 JSX 中。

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
| 对话正文与 Composer         | `text-base`；长正文使用 `leading-relaxed`   |
| 标题栏、Panel、主要控件     | `text-sm font-medium`                       |
| 状态和辅助说明              | `text-sm font-normal`                       |
| Caption、metadata、duration | `text-xs`；数字按需使用 `tabular-nums`      |
| Code block/inline code      | assistant-ui 官方比例，统一继承 `font-mono` |

`components/ui/**` 与 `components/assistant-ui/elements/**` 仍由各自官方 registry 拥有。assistant-ui Markdown element map 是富文本排版 owner；其中 `text-[13px]`、`text-[0.85em]` 等上游特殊比例原样保留，不再叠加 shadcn Typeset。产品自有组件只使用上表中的官方 Tailwind scale，不新增任意像素字号。

禁止在其他文件重复调用相同 font loader、安装 `@next/font`/`@fontsource`、添加 Google Fonts `<link>` 或 CSS CDN `@import`、手写 font metrics、建立第二套 Typography token，以及让 `--font-sans`/`--font-heading`/`--font-mono` 自引用。

## 组件组合

- shadcn `Sidebar` 提供主导航的可折叠、ARIA 和移动端基础行为；`AppSidebar` 组合新对话、历史 Thread List 和历史分组状态。
- shadcn `Resizable` 提供 `(chat)` 的横向对话/产物区域和可聚焦键盘分隔条；初始空 Thread 仅渲染占满可用宽度的对话区域，不渲染产物 slot 或分隔条。当前 Thread 非空后，对话区域为 70% 默认、40%–80% 边界，产物区域为 30% 默认、20%–60% 边界；`ConversationHeader` 使用 `PanelRight` 切换产物区域可见性，该状态仍由 route layout 持有，不另建 panel/session framework。
- assistant-ui `Thread`、Composer、Markdown、attachment、reasoning、tool fallback 等由官方 registry source 组合；主 Composer 使用官方 `ComposerPrimitive`、`AuiIf` 与 shared surface tokens，采用 `20rem` 理想最小宽度、`48rem` 最大宽度并在对话 viewport 中水平居中，空会话与已有消息使用同一尺寸规则。`MyAssistant.tsx` 中 `MyAssistantProvider` 的官方 runtime 继续管理 draft、send、cancel 与 running state；`MyAssistant` 只渲染 `Thread`。
- Composer action row 的左侧顺序固定为 `size-8` 加号/附件预留槽、权限选择器；即使当前未启用附件能力也保留该槽位。右侧顺序固定为模型选择、语音输入、发送/停止。权限选择器使用紧凑 shadcn `Button` 触发器和从上方左对齐展开的 `DropdownMenuRadioGroup`；每项显式启用官方 `closeOnClick`，鼠标或键盘选中即关闭，普通策略重复选择不重复保存。策略展示以服务端读回结果为准，关闭菜单不表示保存成功。“完全访问权限”使用 `text-destructive` 与警示图标，选中后收起菜单并打开确认 Dialog，取消不提交、确认才保存；已选完全访问权限时仍可重开说明。loading、不可用、更新中和 recovery-blocked 状态不得虚构当前权限。
- grouped reasoning 固定使用 assistant-ui 官方 [Static ReasoningPanel](https://www.assistant-ui.com/elements/reasoning)：`reasoning-panel.aui.tsx` 从同一条 assistant message 的 `group.indices` 按顺序读取 reasoning parts，标题使用 `unstable_summary ?? "Thinking"`，正文使用原始 `text`。流式时默认展开，用户手动展开/收起后保留选择，未手动操作的面板在流式结束后收起；该 UI presentation 不改变模型的 `reasoning_effort`。
- `SidebarHeader`、`ConversationHeader`、`ArtifactHeader` 统一使用 `h-12` 标题栏高度；`ConversationHeader` 从 assistant-ui active thread state 读取与历史记录对应的真实标题，并提供 `PanelRight` 产物开关；`ArtifactEmpty` 是本产品 route 专属叶子，产物仍是可审查的 Empty 占位，不宣称已有 preview/data。
- `TitleBar`（位于 `components/app-title-bar.tsx`）将 ModeToggle 与 `lib/desktop/window.ts` 提供的 Tauri window controls 组合进全局标题栏。

- Todo 摘要位于 Composer 上方、居中箭头/等待指示器的左侧；点击或悬停展开完整官方列表，浮窗受可用 viewport 宽高约束并允许内部滚动。使用 semantic tokens、完成计数和官方状态图标；不虚构后端未提供的 revision。停止、失败或等待确认保留实际任务状态。

组件必须覆盖 keyboard/focus、ARIA、contrast、disabled/loading/error、窄窗口和长文本。每个组件的测试就近放在其 `__tests__/`。

## 官方 CLI

新增 shadcn 或 assistant-ui 组件前先阅读当前官方文档，再执行 `view`、`--dry-run` 和对应的 `add`。当前安装的 registry source 可能与已锁定的 runtime package 有版本差异；发现 API 不兼容时记录版本边界，不能把未发布 API 手工混入产品组件。

```powershell
cd apps\desktop
pnpm exec shadcn info --json
```

## 当前缺口

- 真实产物 preview/data、完整工具与审批 UI 尚未实现；Thread List 已接入 LangGraph thread API，但仍缺少归档/重命名 UI。
- 真实 Tauri WebView 和 model credential smoke 由对应 owner 验证，不由 Jest 或 Playwright 代替。
- `apps/desktop/public/` 是用户提供真实静态资源的可选目录；资源请求当前不属于 Phase 2 E2E 门禁。
