# Desktop Design System

最后核实：2026-08-28

本文记录 Desktop 源码中已实现的 design-system contract。它只以 code、CSS、test 和 Storybook 为证据，不以外部 design file 或未来 asset 承诺为依据。

## 事实源

| 关注点 | 已实现来源 |
| --- | --- |
| Theme preference type | src/types/theme.ts |
| Theme state | src/stores/theme-store.ts |
| DOM theme application | src/app/providers/theme-provider.tsx |
| color、radius、font token | src/index.css |
| shared primitive | src/components/ui/ |
| assistant rendering component | src/components/assistant-ui/ |
| Desktop spatial component | src/components/layouts/ |
| component example | .storybook/main.ts 加载的同目录 *.stories.tsx |

ThemePreference 为 light | dark | system；解析后的 DOM theme 为 light | dark。Zustand store 默认 system，ThemeProvider 用 prefers-color-scheme 解析系统偏好、切换 root class 并设置 color-scheme。当前偏好只在 memory 中，未实现 persistence、settings UI、多 window sync 或 operating-system theme command。

src/index.css 是 runtime token source。它以 OKLCH 定义 light/dark variable，并用 @theme inline 暴露 Tailwind v4 name。可用既有 base mapping，例如 bg-background、text-foreground、border-border、ring-ring，以及 OpenDesign semantic alias：surface、content、border、input、action、status 与 focus token。radius scale 从 --radius 派生 sm、md、lg、xl；font stack 是 Geist/Noto Sans SC 和 Geist Mono/JetBrains Mono。

## 组件层次

- components/ui/：可复用 primitive。多数 interactive primitive 包装 Base UI，保持其 accessibility/keyboard behavior；Button variant 使用 class-variance-authority。不得读取 Chat 或 Agent state。
- components/assistant-ui/：以 assistant-ui primitive 渲染 thread、message、Markdown、code、file、image、source、reasoning、tool、approval 和 composer。
- components/layouts/：定义 Desktop 空间，包括 DesktopShell、TitleBar、PrimarySidebarLayout、WorkbenchLayout、AuxiliaryPaneLayout 和 BottomDockLayout。通过 props/children 接收内容，不拥有 feature data。
- features/：拥有 feature-specific composition。当前 chat 选择共享 primitive/layout，而不重新定义 primitive library。

把 semantic styling 放在 token 和 shared variant；把 loading、approval、failure、thread 等 runtime behavior 放在所属 feature 或 assistant runtime，不编码为 global design-system state。

## Storybook、asset 与评审

Storybook 发现 src/**/*.stories.ts 与 src/**/*.stories.tsx，加载 src/index.css，当前无 addon。现有 story 覆盖 Button、Input/Textarea、Dialog、DesktopShell 与 assistant-ui Thread/ThreadList 的 light/dark scenario。运行 npm run storybook，静态 build 使用 npm run build-storybook。它是 component inspection surface；未配置 visual-regression service 或发布的 design-system site。

当前 tree 没有 src/assets/ 或 feature-private runtime asset directory。font 来自 npm package，icon 主要来自 lucide-react 和当前 assistant logo component。asset 添加后，application-wide asset 放 src/assets/，feature-only asset 放 features/<feature>/assets/；避免重复 export，并记录影响再分发的 license 或 generation source。

评审建议：优先使用 semantic token；保持 sidebar、central workbench、auxiliary pane、bottom dock 的层级；不要只靠颜色区分 focus、hover、selected、disabled、running、approval、success、warning、error；检查 light/dark、keyboard、visible focus、text scaling、窄窗口和长/streaming content。只有 code、type、lint/test 或其他 automation 已验证的建议才可称为强制要求。

## 验证

~~~powershell
cd apps\\desktop
npm run typecheck
npm test
npm run build-storybook
~~~

若改动影响 application composition 或 Tauri behavior，使用本模块 [README](README.md) 中更完整的验证命令。
