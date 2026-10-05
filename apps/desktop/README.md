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
│   │   ├── MyAssistant.tsx               # 唯一 runtime/provider 与官方 Thread
│   │   ├── app-title-bar.tsx                # 全局标题栏 UI
│   │   ├── app-sidebar.tsx                  # shadcn 主侧边栏与 Thread List
│   │   ├── chat/{conversation,artifact}/   # 聊天 route 专属组件
│   │   ├── assistant-ui/elements/           # assistant-ui 官方 registry
│   │   └── ui/                              # shadcn 官方 registry
│   ├── hooks/                               # 官方 hooks 与 lifecycle hook
│   └── lib/
│       ├── desktop/                         # Tauri 窗口能力适配层
│       └── agent-server/                    # typed lifecycle client 与 thread adapter
└── src-tauri/
```

Root Layout 提供 `ThemeProvider`、标题栏、`MyAssistant.tsx` 导出的共享 `MyAssistantProvider` 和主导航；`(chat)/layout.tsx` 使用 Next.js Parallel Route 的 `@artifact` slot，并通过 shadcn Resizable 同时呈现对话与产物区域。lifecycle ready 后，provider 创建唯一的官方 assistant-ui LangGraph runtime，并同时提供给 `AppSidebar` 的 Thread List 与 `MyAssistant` 的 Thread 界面。

## 运行

```powershell
cd apps\desktop
pnpm install --frozen-lockfile
pnpm run tauri dev
```

Tauri 的 `beforeDevCommand` 启动 Next dev；Tauri application `setup` 异步启动并在自身进程生命周期内持有开发态 Agent Server。React mount/refresh 只观察 lifecycle，用户明确点击时才提交 retry。生产构建使用 `pnpm run build` 生成 `out/`，Tauri 配置的 `frontendDist` 为 `../out`；`productName` 与 `mainBinaryName` 均为 `OpenDesign`，因此内部 package/crate 名称不改变安装产物名称。当前不运行 Next Node server。

## 验证

```powershell
pnpm run typecheck
pnpm test
pnpm run lint
pnpm run format:check
pnpm run build
pnpm run test:e2e
```

Playwright 使用本地 deterministic LangGraph server 验证 browser wiring、流式文本、取消、再次发送、布局和主题；它不替代真实 model、Tauri WebView、credential 或 RFEM smoke。Thread List 已实现基础加载、切换、分页和基于 `metadata.title` 的标题持久化；归档/重命名 UI、真实产物 preview、完整 tool/approval 产品 UI 和 production installer 仍未实现。

详见 [Desktop 文档](docs/README.md)、[当前架构](docs/architecture.md)、[Frontend 工程规范](docs/frontend-engineering.md)、[Design System](docs/design-system.md) 和仓库级 [开发环境](../../docs/development/setup.md)。
