# Desktop 作用域说明

适用于 `apps/desktop/**`。修改运行时边界前阅读 [Desktop 架构](docs/architecture.md)；修改 Frontend 规则或目录前阅读 [Frontend 工程规范](docs/frontend-engineering.md) 与 [Design System](docs/design-system.md)。修改 `src/**` 或 `src-tauri/**` 时继续遵循各自目录中的 `AGENTS.md`。

## 责任与边界

- Next.js App Router Frontend 负责用户意图、页面组合、assistant-ui 呈现以及 approval/resume submission；不执行 model/tool、不复制 Agent state、不管理 connector process，也不直接访问工程软件。
- Tauri Core 当前负责窗口权限、开发态 Agent/API lifecycle、原生 folder picker 与退出清理，插件功能仅管理 Windows 安全凭据输入，签名槽位由 Agent Server 校验。
- Agent Server 负责 LangGraph graph、model run、Runtime Context、thread、checkpoint、middleware、tool selection 与 interrupt/resume，并拥有官方插件市场、安装、配置、Skills 和各 Thread 的 MCP。
- MCP Connector 负责单个工程软件 API 的 typed tool contract、validation、session、risk annotation 和外部软件 error。
- deployable unit 之间只使用 typed Tauri IPC、LangGraph SDK/HTTP 或标准 MCP contract；不得使用跨项目 import、私有文件通信或重复权威 state。

## Desktop Frontend 目录边界

`src/app` 保存根布局、路由组、路径段、并行路由、`default.tsx` 回退、全局样式与就近测试。产品组件和通用代码位于 `src` 的同级目录。

- components/ 保存全局标题栏、导航和主题，以及 assistant-ui、shadcn 的既有生成路径。
- features/ 按聊天、Workspace、知识库、附件、插件和权限放置功能组件、hooks、客户端、契约和就近测试。
- lib/backend/ 维护生命周期订阅、状态转换和传输；lib/desktop/ 保存跨功能复用的原生接口。页面使用功能可用状态和恢复动作。
- features/chat/MyAssistant.tsx 继续拥有唯一 assistant-ui Runtime 和 Thread 组合；public/ 保存真实静态资源。

唯一的 `src/app/layout.tsx` 拥有 `html` 和 `body`。`(chat)` 将 `@sidepanel` 限定在首页，并为主区和右侧栏提供各自的 `default.tsx`。聊天功能模块拥有布局交互和唯一的 `MyAssistantProvider`。`knowledge/` 与 `plugins/` 直接对应各自的 URL 路径段。

## 官方组件 CLI 的 Windows 路径归位

- assistant-ui Elements 继续使用组件页面给出的官方命令；不要为了绕过路径问题修改 `components.json` 的 alias、改回旧目录或复制一套自维护组件。

  ```powershell
  cd apps\desktop
  pnpm dlx shadcn@latest add "@assistant-ui/<element-name>"
  ```

- 已知上游缺陷：Windows 版 shadcn CLI 在处理 registry `files[].path` 的嵌套 `/` 路径时，可能把文件错误展平到 alias 根目录（例如把 `src/components/assistant-ui/elements/message-branches.tsx` 生成为 `src/components/message-branches.tsx`）。这不是 `src/` 或本项目 alias 配置造成的；跟踪 [shadcn/ui issue #8778](https://github.com/shadcn-ui/ui/issues/8778)。
- 每次官方 CLI 执行完成后，都必须检查 CLI 输出和 `git status --short`。若出现路径展平，按 registry item 的 `target`（若存在）、`type` 以及 `components.json` alias 恢复官方目标路径，然后删除错误位置的原文件，不得保留根目录副本。只修复落盘路径；保留 CLI 生成的文件内容、依赖、CSS 更新和 import 变换，并在移动后确认 import 仍指向目标路径。

  ```powershell
  # 示例：仅当 registry item 的 files[].path 确认目标为该路径时使用
  Move-Item -LiteralPath 'src\components\message-branches.tsx' `
    -Destination 'src\components\assistant-ui\elements\message-branches.tsx'
  ```

- `--path` 是官方的“覆盖目标目录”选项，不是本缺陷的通用修复；一个 item 可能同时包含 `components`、`lib` 或 `hooks` 文件，不能用它替代 registry 的目标解析。`--dry-run` 只用于预览，Windows 上的展平结果应视为缺陷信号，不能据此改变项目 alias。
- 上游修复发布后，继续使用同一官方命令并以 CLI 输出为准；届时移除本节的人工归位步骤。

## 工程规则

- 默认使用 Server Component；只有 hooks、browser/Tauri API、主题切换或 assistant-ui runtime 所需的边界添加 `"use client"`。
- `next-themes` 是主题状态 owner，采用 Light/Dark/System 与 `attribute="class"`；不建立第二套主题 store。
- assistant-ui 使用官方 Elements、`MyAssistant.tsx` 中的单一共享 runtime 和 LangGraph thread-list adapter；`MyAssistantProvider` 接收 Tauri 校验后的 connection，`MyAssistant` 渲染官方 Thread。
- Tauri IPC 集中在 `lib/backend/lifecycle/agent-server-lifecycle.ts` 与 `features/workspaces/desktop-client.ts` 等 typed adapters；组件不调用 raw `invoke`。外部 response/event 必须 runtime validation，错误转换为安全边界表示。
- `OpenDesign` 保留为窗口和安装产物的品牌；运行字段、事件、E2E environment variable 和 browser storage key 使用 framework 官方或职责名称，不添加产品前缀。
- 测试文件就近放在 owner 的 `__tests__/`；浏览器端流程只放 `tests/e2e/`，不把 E2E 当作 unit/component evidence。
- 保持 `output: "export"`，Tauri 只加载 `out/`；不得添加依赖 Next Node server 的 Route Handler、Server Action、Middleware、ISR 或运行时 Image Optimization。
- 全程使用 pnpm，并使用仓库现有的 TypeScript、Jest 和 Playwright scripts。

## 验证

```powershell
cd apps\desktop
pnpm run typecheck
pnpm test
pnpm run lint
pnpm run format:check
pnpm run build
pnpm run test:e2e
```

只报告实际运行的命令。deterministic E2E 不等同于真实 model、Tauri WebView、credential 或 RFEM smoke。

<!-- BEGIN:nextjs-agent-rules -->

# This is NOT the Next.js you know

This version has breaking changes — APIs, conventions, and file structure may all differ from your training data. Read the relevant guide in `node_modules/next/dist/docs/` (resolved from this file's directory; in monorepos the `next` package may not be visible from the repo root) before writing any code. Heed deprecation notices.

This block is written and re-added by `next dev` — verify at `node_modules/next/dist/server/lib/generate-agent-files.js`. Removing it from a diff only re-creates the uncommitted change; committing it with your work keeps the tree clean.

<!-- END:nextjs-agent-rules -->
