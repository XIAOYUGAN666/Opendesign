# Desktop Design System

最后核实：2026-09-01

当前 Agent UI 基线是 assistant-ui Elements + shadcn Base Nova/Base UI。代码、CLI 配置和运行验证是本阶段事实源；Figma 不再是当前实现或验收事实源，也不参与本阶段同步。

## 当前来源

| 层                            | 当前来源                                                                                   |
| ----------------------------- | ------------------------------------------------------------------------------------------ |
| Global CSS 与 semantic tokens | `src/app/globals.css`，由 Next/Tailwind/shadcn 初始化并由 registry 增量维护                |
| shadcn primitives             | `src/components/ui/`，Base Nova + Base UI                                                  |
| Agent UI Elements             | `src/components/assistant-ui/elements/`，assistant-ui style-aware registry                 |
| Product composition           | `src/app/_shell/`、`src/app/_workbench/`、`src/features/chat/`、`src/features/artifacts/`  |
| Theme state                   | `src/types/theme.ts`、`src/stores/theme-store.ts`、`src/app/_providers/theme-provider.tsx` |

旧 `--od-*` Figma tokens、字体覆盖、Thread 私有样式和 screenshot 对齐 CSS 已删除。OpenDesign 自有组件只使用 shadcn semantic tokens，例如 `background`、`foreground`、`card`、`muted`、`border`、`ring` 与 sidebar family。

## CLI 规则

`components.json` 固定 `style: "base-nova"`、`rsc: true`、Tailwind v4、Lucide、Base UI，并配置：

```json
{
  "registries": {
    "@assistant-ui": "https://r.assistant-ui.com/styles/{style}/{name}.json"
  }
}
```

使用组件前先阅读当日官方页面。有对应 assistant-ui Element 时执行页面给出的 CLI 命令，例如：

```powershell
pnpm dlx shadcn@latest view "@assistant-ui/thread"
pnpm dlx shadcn@latest add "@assistant-ui/thread" --dry-run
pnpm dlx shadcn@latest add "@assistant-ui/thread"
```

不批量预装 Elements，不使用 `assistant-ui init` 注入一整套 Quickstart UI，不用 `--path`，不在 feature 中复制官方 Thread。Thread manifest 带入的 Markdown、File、Image、Reasoning、Tooltip、Button 等属于 Thread 的传递组成。

当前 shadcn 4.19.1 与 assistant-ui registry 在自定义 `aliases.components` 下会把 registry 内已带 `assistant-ui/elements` 的 import 再加一次前缀。为保持“CLI 原样输出、无手工搬移、目标目录不变”，`tsconfig.json` 只对该重复前缀提供一条兼容映射。它不是新的组件规范；升级 CLI 时必须先用 `view`/`dry-run` 复核，若上游修复即可删除映射。

## 产品组合边界

- CLI source 不承载 OpenDesign route、bootstrap、business state 或 Artifact logic。
- `MyAssistant` 只建立 runtime/provider/Thread 组合。
- AppShell、Workbench、Chat 与 ArtifactPane 的布局属于 OpenDesign。
- Elements 没有覆盖的 Tauri 壳层或普通应用导航才使用 shadcn/Base UI。
- 当前不自定义 Message、Composer、Welcome 或 tool renderer；生成 Thread 中出现的官方术语不为了产品改词而重写。

## 可访问性与 Storybook

组件应检查 keyboard/focus、ARIA、contrast、disabled/loading/error、text scaling、窄窗口和长文本。Storybook 使用 `@storybook/nextjs` 的 Webpack framework，并从 `src/**/*.stories.tsx` 加载 OpenDesign-owned Workbench/AppShell/Artifact stories；不为 CLI Thread 建立复制 story。

```powershell
cd apps\desktop
pnpm run build-storybook
```

当前没有 visual-regression service，也不进行 Figma pixel comparison。

## 当前缺口

- 多会话、Thread List、恢复桥接未实现。
- 自定义 Message/Composer、工具 UI、审批 UI 未实现。
- ArtifactPane 只有 empty surface，无真实 preview/data/persistence。
- Theme preference 仍只在当前运行内保存，无 Settings UI 或跨窗口同步。
