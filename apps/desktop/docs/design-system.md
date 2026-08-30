# Desktop Design System

最后核实：2026-08-30

本文记录当前代码和 Figma Workbench MVP 证据中的视觉 contract。Figma 是 OpenDesign 视觉权威；assistant-ui 是 interaction primitive/runtime 的行为来源。Figma 的 prototype 或计划不等同于已实现产品能力。

## 视觉事实源

| 层                           | 当前来源                                                                                                     |
| ---------------------------- | ------------------------------------------------------------------------------------------------------------ |
| Theme                        | `src/types/theme.ts`、`src/stores/theme-store.ts`、`src/app/providers/theme-provider.tsx`                    |
| CSS/token                    | `src/index.css`（OKLCH light/dark variables、Tailwind v4 mapping）                                           |
| OpenDesign primitives        | `src/components/ui/`（shadcn/Base UI wrappers）                                                              |
| assistant-ui registry source | `src/components/`、`src/hooks/`、`src/lib/range.ts`，由 shadcn CLI 生成                                      |
| Product composition          | `src/app/shell/`、`src/app/routes/workbench/`、`src/features/conversation/ui/`、`src/features/artifacts/ui/` |
| Figma evidence               | Task 2 Patterns、Task 3 UX Flows/Screens 的固定 JSON、node IDs 与 PNG                                        |

当前主题偏好为 `light | dark | system`，默认 `system`；ThemeProvider 将解析后的主题应用到 root class 和 `color-scheme`。偏好仍只在 memory 中，没有 Settings UI、persistence 或多窗口同步。

## Token 与组件规则

`src/index.css` 提供 surface/content/border/input/action/status/focus 等 semantic aliases，并从 `--radius` 派生 radius scale。字体使用 Geist/Noto Sans SC 与 Geist Mono/JetBrains Mono。新 UI 应使用 semantic token，不以局部硬编码颜色复制 Figma 外观。

`components/ui/` 只承载 feature-agnostic primitive；`features/` 负责产品语义。assistant-ui 组件使用官方 primitives/runtime/adapter，不复制 chat protocol 或建立第二 message store。Markdown 由 `@assistant-ui/react-markdown`/`react-markdown` 路径负责；当前 Workbench MVP 产品验收先覆盖普通文本。

assistant-ui registry package 必须按官方 manifest 通过精确命令安装，例如：

```powershell
npx shadcn@latest add "@assistant-ui/thread"
npx shadcn@latest add "@assistant-ui/elements-streaming-text"
```

不能手动搬移或重建 registry source。实测 shadcn `4.19.0` 的 `add` 输出扁平落在 `src/components/`、`src/hooks/` 和 `src/lib/range.ts`，即使 `view` 输出仍展示嵌套路径；实际 `add` 清单是当前事实。已有 `components/ui` 文件被 CLI prompt 保护，未被覆盖。

## Workbench 视觉组合

当前页面以 Desktop `AppShell`（TitleBar、PrimarySidebar、RouteViewport）为长期 application frame；Workbench Route 在 RouteViewport 内组合中心 Conversation 与可选 ArtifactPane。左侧是可增长的 application navigation sidebar，当前只显示 New Conversation/Thread History；中间下方 Composer 固定在 conversation 区域；右侧是可开合、可调整宽度的空产物框架，不承载对话状态。

Figma Task 2 建立 9 个 exact Pattern component sets / 36 variants，复用已有 OpenDesign semantic Variables；Task 3 建立 6 个 UX Flow Sections 和 8 个 acceptance Screens（1440×900 及 1024×720），并对滚动、空状态、窄屏与 sidebar controls 做了结构/视觉检查。实现侧已覆盖这些页面骨架和文本对话路径；无需声称动画帧或像素级相等。

## 状态、可访问性与 Storybook

组件 contract 应同时检查 light/dark、keyboard/focus、ARIA、contrast、disabled/loading/error、text scaling、窄窗口和长文本。状态语义属于 feature/runtime，不塞进 global design-system state。Workbench 的 lifecycle unavailable/degraded 状态由中间 conversation 和 TitleBar 现有组合呈现；工具调用、审批、任务状态和真实产物 UI 尚未实现。

Storybook 从 `src/**/*.stories.ts(x)` 加载组件与 Workbench route scenario：

```powershell
cd apps\desktop
npm run build-storybook
```

它是组件检查 surface；当前没有 visual-regression service 或发布的 design-system site。Figma 截图证据位于 `.superpowers/sdd/2026-08-29-opendesign-workbench-mvp/task-2-pattern-screenshots/` 和 `task-3-screen-screenshots/`，其 Version History API 在当前执行面不可用，不能提供 machine-returned Version ID。

## 当前缺口

- assistant-ui 的 tool、approval、reasoning、follow-up 等 registry source 已安装，但未宣称都已接入当前产品路径。
- ArtifactPane 只有 empty shell，没有文件/代码/图像 preview、selection 或 artifact persistence contract。
- Settings、Plugins、Projects、project folder workspace 和 production packaging 不在当前实现。

## 验证

```powershell
cd apps\desktop
npm run typecheck
npm test
npm run build-storybook
```
