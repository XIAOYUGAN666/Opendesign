# OpenDesign Desktop

OpenDesign Desktop 是由 Tauri v2 承载的本地优先智能体界面。Frontend 使用 Next.js App Router 并静态导出到 `out/`；Tauri 加载该目录，负责窗口权限和已批准的本地 Agent Server lifecycle。

## 当前结构

```text
apps/desktop/
├── public/                                  # 用户真实静态资源
├── src/
│   ├── app/
│   │   ├── layout.tsx                       # 唯一 Root Layout
│   │   └── (chat)/
│   │       ├── layout.tsx                   # children + @artifact Resizable
│   │       ├── (conversation)/layout.tsx    # 对话区域布局
│   │       ├── (conversation)/page.tsx      # `/` 对话页面
│   │       └── @artifact/{layout,page}.tsx  # 产物区域与占位页
│   ├── components/
│   │   ├── app/                             # 全局窗口与主导航
│   │   ├── chat/{conversation,artifact}/   # 聊天 route 专属组件
│   │   ├── assistant-ui/elements/           # assistant-ui 官方 registry
│   │   └── ui/                              # shadcn 官方 registry
│   ├── hooks/                               # 官方 hooks 与 lifecycle hook
│   ├── lib/agent-server/                    # typed lifecycle client
│   └── stories/                             # route-independent Storybook
└── src-tauri/
```

Root Layout 提供 `ThemeProvider`、标题栏和主导航；`(chat)/layout.tsx` 使用 Next.js Parallel Route 的 `@artifact` slot，并通过 shadcn Resizable 同时呈现对话与产物区域。对话页面在 lifecycle ready 后将 Tauri 校验的 `apiUrl`、`assistantId` 传给 `components/MyAssistant.tsx`，由 assistant-ui 官方 LangGraph runtime 负责消息、composer 和 run presentation。

## 运行

```powershell
cd apps\desktop
pnpm install --frozen-lockfile
pnpm run tauri dev
```

Tauri 的 `beforeDevCommand` 启动 Next dev。生产构建使用 `pnpm run build` 生成 `out/`，Tauri 配置的 `frontendDist` 为 `../out`；当前不运行 Next Node server。

## 验证

```powershell
pnpm run typecheck
pnpm test
pnpm run lint
pnpm run format:check
pnpm run build
pnpm run build-storybook
pnpm run test:e2e
```

Playwright 使用本地 deterministic LangGraph server 验证 browser wiring、流式文本、取消、再次发送、布局和主题；它不替代真实 model、Tauri WebView、credential 或 RFEM smoke。当前尚未实现多会话 Thread List、真实产物 preview、完整 tool/approval 产品 UI 和 production installer。

详见 [Desktop 文档](docs/README.md)、[当前架构](docs/architecture.md)、[Frontend 工程规范](docs/frontend-engineering.md)、[Design System](docs/design-system.md) 和仓库级 [开发环境](../../docs/development/setup.md)。
