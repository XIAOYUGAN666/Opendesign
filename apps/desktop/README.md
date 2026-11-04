# OpenDesign Desktop

OpenDesign Desktop 是由 Tauri v2 承载的本地优先智能体界面。Frontend 使用 Next.js App Router 并静态导出到 `out/`；Tauri 加载该目录，负责窗口权限、开发态 Agent/API lifecycle 与插件 Host lifecycle。理解前端分工和设计方法可从 [Desktop 文档入口](docs/README.md#从哪里开始理解前端)开始；后续改进见[前端路线](../../docs/roadmap.md#desktop-前端设计与工程改进)。

## 当前结构

```text
apps/desktop/
├── public/                                  # 用户真实静态资源
├── src/
│   ├── app/
│   │   ├── layout.tsx                       # 唯一 Root Layout
│   │   ├── (knowledge)/knowledge/page.tsx # `/knowledge`
│   │   ├── plugins/{layout,page}.tsx      # `/plugins`
│   │   ├── plugins/skills/page.tsx        # `/plugins/skills`
│   │   └── (chat)/
│   │       ├── layout.tsx                   # children + @sidepanel Resizable
│   │       ├── (conversation)/layout.tsx    # 对话区域布局
│   │       ├── (conversation)/page.tsx      # `/` 对话页面
│   │       └── @sidepanel/{layout,page}.tsx  # 只读子智能体会话区域
│   ├── components/
│   │   ├── MyAssistant.tsx               # 唯一 runtime/provider 与官方 Thread
│   │   ├── api-server-provider.tsx        # 共用 API lifecycle
│   │   ├── app-title-bar.tsx                # 全局标题栏 UI
│   │   ├── app-sidebar.tsx                  # shadcn 主侧边栏与 Thread List
│   │   ├── chat/                          # 聊天呈现与 sidepanel/ 子会话组件
│   │   ├── knowledge/                     # 知识库产品组件
│   │   ├── plugins/                       # 插件/技能产品组件与 Host 投影
│   │   ├── assistant-ui/elements/           # assistant-ui 官方 registry
│   │   └── ui/                              # shadcn 官方 registry
│   ├── hooks/                               # 官方 hooks 与 lifecycle hook
│   └── lib/
│       ├── api-server/                     # typed public clients
│       ├── desktop/                         # Tauri 窗口能力适配层
│       └── agent-server/                    # typed lifecycle client 与 thread adapter
└── src-tauri/
```

Root Layout 提供 `ThemeProvider`、唯一全局 `Toaster`、标题栏、`ApiServerProvider → PluginRuntimeProvider → MyAssistantProvider → SidebarProvider` 和主导航；`(chat)/layout.tsx` 使用 Next.js Parallel Route 的 `@sidepanel` slot，通过 shadcn Resizable 及窄窗 Sheet 呈现对话与按需只读子会话区域。lifecycle ready 后，provider 创建唯一的官方 assistant-ui LangGraph runtime，并同时提供给 `AppSidebar` 的 Thread List 与 `MyAssistant` 的 Thread 界面。

## 运行

```powershell
cd apps\desktop
pnpm install --frozen-lockfile
pnpm run tauri dev
```

Tauri 的 `beforeDevCommand` 启动 Next dev；Tauri application `setup` 启动并在自身进程生命周期内持有开发态 API/Agent Server。React mount/refresh 只观察 lifecycle，用户明确点击时才提交 retry。生产构建使用 `pnpm run build` 生成 `out/`，Tauri 配置的 `frontendDist` 为 `../out`；`productName` 与 `mainBinaryName` 均为 `OpenDesign`，因此内部 package/crate 名称不改变安装产物名称。当前不运行 Next Node server。

## 验证

```powershell
pnpm run typecheck
pnpm test
pnpm run lint
pnpm run format:check
pnpm run build
pnpm run test:e2e
```

Playwright 使用本地 deterministic LangGraph server 验证 browser wiring、流式文本、取消、再次发送、布局和主题；它不替代真实 model、Tauri WebView、credential 或 RFEM smoke。Thread List、重命名/删除、项目编辑、工具活动与 Approval Card 已有产品接线；归档展示不代表完整归档/恢复操作路径，真实产物 preview、Settings 和 production installer 完整验收仍是缺口。各能力成熟度与证据见[当前状态](../../docs/status.md)，界面验收方法见[测试](../../docs/development/testing.md#前端视觉与交互验收)。

详见 [Desktop 文档](docs/README.md)、[当前架构](docs/architecture.md)、[Frontend 工程规范](docs/frontend-engineering.md)、[Design System](docs/design-system.md) 和仓库级 [开发环境](../../docs/development/setup.md)。
