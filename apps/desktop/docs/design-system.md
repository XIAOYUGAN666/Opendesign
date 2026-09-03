# Desktop Design System

最后核实：2026-09-03

Desktop 的 UI 基线是 Next.js App Router 的 Tailwind CSS v4、shadcn/ui Base Nova + Base UI，以及 assistant-ui 官方 Elements。代码、registry 配置和可执行测试是当前事实源；设计稿只作为视觉参考，不替代运行证据。

## 来源与目录

| 层                            | 当前来源                                                                  |
| ----------------------------- | ------------------------------------------------------------------------- |
| Global CSS 与 semantic tokens | `src/app/globals.css`                                                     |
| shadcn primitives             | `src/components/ui/`，由官方 registry 生成                                |
| assistant-ui Elements         | `src/components/assistant-ui/elements/`，由 assistant-ui registry 生成    |
| 全局产品组件                  | `src/components/app/`，窗口标题栏、Tauri controls、主导航                 |
| Chat route 组件               | `src/components/chat/conversation/` 与 `src/components/chat/artifact/`    |
| Runtime/theme composition     | `src/components/MyAssistant.tsx`、`theme-provider.tsx`、`mode-toggle.tsx` |
| hooks 与 typed lifecycle      | `src/hooks/`、`src/lib/agent-server/`                                     |

`components.json` 保持官方 aliases：`components: "@/components"`、`ui: "@/components/ui"`、`hooks: "@/hooks"`、`lib: "@/lib"`、`utils: "@/lib/utils"`。官方生成文件保持 registry 的路径、名称、大小写和内容；产品组合写在相邻 owner 中，不修改生成源码来承载产品语义。

## Tokens 与主题

`src/app/globals.css` 定义 `background`、`foreground`、`card`、`muted`、`border`、`ring` 以及 sidebar family 的 semantic tokens。产品组件只使用这些 tokens，不把颜色值散落在 JSX 中。

主题由 shadcn Next.js 推荐的 `next-themes` 方案拥有：`ThemeProvider` 使用 `attribute="class"`、`defaultTheme="system"`、`enableSystem`、`disableTransitionOnChange`；Root `html` 使用 `suppressHydrationWarning`。`ModeToggle` 提供浅色、深色和跟随系统三个选项，浏览器可见的 class 与 reload 持久化由 Playwright 覆盖。

## 组件组合

- shadcn `Sidebar` 提供主导航的可折叠、ARIA 和移动端基础行为；`PrimarySidebar` 只组合当前 Chat 入口。
- shadcn `Resizable` 提供 `(chat)` 的横向对话/产物区域和可聚焦键盘分隔条；不另建 panel/session framework。
- assistant-ui `Thread`、Markdown、attachment、reasoning、tool fallback 等由官方 registry source 组合；`MyAssistant` 只负责 LangGraph runtime/provider 边界。
- `ConversationHeader`、`ArtifactHeader`、`ArtifactEmpty` 是本产品 route 专属叶子；产物仍是可审查的 Empty 占位，不宣称已有 preview/data。
- `TitleBar` 将 ModeToggle 与 Tauri window controls 组合进全局标题栏；浏览器 Storybook 使用安全的 controls fixture。

组件必须覆盖 keyboard/focus、ARIA、contrast、disabled/loading/error、窄窗口和长文本。每个组件的测试就近放在其 `__tests__/`。

## Storybook 与官方 CLI

Storybook 使用 `@storybook/nextjs`，`src/stories/chat-layout.stories.tsx` 展示 global shell 与 Chat route composition，不导入 `src/app`、真实 runtime 或 Agent Server。Light/Dark story 只切换主题 class，不复制产品路由。

新增 shadcn 或 assistant-ui 组件前先阅读当前官方文档，再执行 `view`、`--dry-run` 和对应的 `add`。当前安装的 registry source 可能与已锁定的 runtime package 有版本差异；发现 API 不兼容时记录版本边界，不能把未发布 API 手工混入产品组件。

```powershell
cd apps\desktop
pnpm exec shadcn info --json
pnpm run build-storybook
```

## 当前缺口

- 产品多会话/Thread List、真实产物 preview/data、完整工具与审批 UI 尚未实现。
- 真实 Tauri WebView 和 model credential smoke 由对应 owner 验证，不由 Storybook 或 Jest 代替。
- `apps/desktop/public/` 等待用户提供真实静态资源；在资源加入前，资源请求 E2E 保持明确未满足。
