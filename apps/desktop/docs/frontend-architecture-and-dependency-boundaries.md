# OpenDesign Desktop Frontend Architecture and Dependency Boundaries

## 1. 文档定位

本文是 apps/desktop 前端架构的长期事实文档，记录当前已经落地的 React/Vite Desktop Host 组织方式、依赖方向、布局空间模型、assistant-ui 状态边界和验证结果。

本文不描述 Tauri Core、Agent Server、api-server 或 MCP Provider 的内部实现。它们的职责以正式架构文档和 AGENTS.md 为准。

对应的设计 spec：

docs/superpowers/specs/2026-08-07-desktop-frontend-architecture-and-dependency-boundaries-design.md

## 2. 当前目标

Desktop Frontend 负责：

- 接收用户意图；
- 渲染 assistant-ui thread、message、runtime 和连接器状态；
- 提交 HITL resume；
- 组合可复用的应用外壳与工作区空间。

Desktop Frontend 不负责：

- 模型推理或工具执行；
- LangGraph Agent 编排；
- 自定义 Agent 状态机；
- Agent Server checkpoint、run、interrupt/resume 的复制；
- MCP Provider 生命周期；
- 业务数据库和业务规则。

## 3. 依赖方向

前端使用单向依赖：

app → features → shared

其中：

- app 可以组合 features 和 shared；
- features 可以依赖 shared；
- shared 不得导入 features 或 app；
- feature 不得直接导入其他 feature；
- 需要跨 feature 组合时，由 app route 组合；
- 稳定的跨 feature 契约才可以提取到真正 shared 层。

Shared 层包括：

- components/ui：基础 UI primitive 和无业务组件；
- components/assistant-ui：assistant-ui 交互渲染适配；
- components/layouts：应用外壳和空间布局；
- hooks：真正跨 feature 的 hooks；
- lib：预配置的第三方库和客户端；
- stores：真正应用级 client state；
- types：真正跨 feature 的类型；
- utils：真正跨 feature 的纯工具。

Feature 层按用户可感知能力垂直组织。当前 Chat feature 拥有：

- ChatWorkspace；
- ChatSidebar；
- ChatComposer；
- ChatSubmissionProvider；
- Agent Server API 和 thread list adapter；
- Chat 私有测试与类型。

## 4. 应用组合入口

当前入口关系如下：

    src/app/app.tsx
      └── AppProviders
          └── AppRouter
              └── AppRootRoute
                  ├── DesktopShell
                  │   ├── TitleBar
                  │   ├── PrimarySidebarLayout
                  │   │   └── ChatSidebar
                  │   │       └── ThreadList
                  │   └── WorkspaceRoute
                  │       └── ChatSubmissionProvider
                  │           └── WorkbenchLayout
                  │               ├── ChatWorkspace
                  │               │   └── Thread(showComposer=false)
                  │               └── BottomDockLayout
                  │                   └── ChatComposer

src/app/app.tsx 只负责：

- 读取 Vite 环境配置；
- 展示配置错误；
- 装配 AppProviders；
- 渲染 AppRouter。

src/app/router.tsx 是当前应用路由入口。它是薄组合层，不拥有 URL 状态、thread 状态或 feature 状态，也不引入自定义路由状态机。

src/app/routes/app/root.tsx 负责应用级 DesktopShell 组合。

src/app/routes/app/workspace.tsx 负责 Workspace 场景组合，并在 Thread 与 Composer 的共同上层创建唯一的 ChatSubmissionProvider。

## 5. DesktopShell 空间模型

当前布局文件固定为：

    src/components/layouts/
    ├── desktop-shell.tsx
    ├── title-bar.tsx
    ├── primary-sidebar-layout.tsx
    ├── workbench-layout.tsx
    ├── auxiliary-pane-layout.tsx
    └── bottom-dock-layout.tsx

当前不创建以下抽象：

- split-view-layout.tsx；
- overlay-layer.tsx；
- status-bar-layout.tsx。

空间关系：

    ┌─────────────────────────────────────────────────────┐
    │ TitleBar                                             │
    ├───────────────┬─────────────────────────────────────┤
    │ Primary       │ Workbench                           │
    │ Sidebar       │ ┌─────────────────────────────────┐ │
    │               │ │ optional workbench header      │ │
    │               │ ├─────────────────┬───────────────┤ │
    │               │ │ main content    │ auxiliary     │ │
    │               │ │                 │ pane          │ │
    │               │ ├─────────────────┴───────────────┤ │
    │               │ │ optional BottomDock              │ │
    │               │ └─────────────────────────────────┘ │
    └───────────────┴─────────────────────────────────────┘

### 5.1 desktop-shell.tsx

DesktopShell 是整个桌面应用的最外层空间。它负责：

- 窗口级高度和宽度；
- 顶部 title bar slot；
- 左侧 sidebar slot；
- 主工作区 slot；
- overflow 和 min-width/min-height 边界。

DesktopShell 不导入 Chat、MCP、Settings 或其他具体 feature，也不决定每个区域展示什么业务。

### 5.2 title-bar.tsx

TitleBar 是 Windows 窗口顶部区域，负责：

- 应用标识和标题；
- Tauri 拖动区域；
- 最小化；
- 最大化或还原；
- 关闭；
- 非 Tauri 浏览器环境下的静默降级。

TitleBar 属于共享 Desktop shell，不属于 Chat feature。

### 5.3 primary-sidebar-layout.tsx

PrimarySidebarLayout 是左侧主导航空间，负责：

- 左侧栏宽度；
- 折叠和展开；
- 滚动边界；
- 主侧边栏的视觉边界。

它不拥有任务历史、项目列表、MCP 列表或其他具体业务内容。内容通过 children 注入。

当前 ChatSidebar 作为 feature content 注入 PrimarySidebarLayout，因此未来可以在同一空间中组合 Project、MCP、Artifact 或其他 feature 的导航内容，而不修改布局组件。

### 5.4 workbench-layout.tsx

WorkbenchLayout 负责中心工作区的空间关系：

- 可选的顶部工具区；
- 中央 main content；
- 可选的右侧 auxiliary pane；
- 可选的底部 dock。

WorkbenchLayout 只处理空间和 overflow，不知道 main、auxiliary pane 或 bottom dock 属于哪个 feature。

### 5.5 auxiliary-pane-layout.tsx

AuxiliaryPaneLayout 是单个可选的右侧辅助面板，位于 Workbench 的 main content 右侧。

它负责：

- 面板显示和关闭；
- 标题区域；
- toolbar slot；
- 固定宽度约束；
- 独立滚动；
- content slot。

它不是通用多栏 split view，也不实现 DocumentPreview、ReviewPanel、RunDetails、ArtifactInspector 或其他业务内容。未来这些业务组件由 feature 提供，再由 app route 注入此 slot。

### 5.6 bottom-dock-layout.tsx

BottomDockLayout 位于 Workbench 主内容区域的底部，提供：

- 底部停靠表面；
- 顶部边界；
- 内容边距；
- 独立的 slot 注入点。

ChatComposer 仍归 Chat feature 所有，但由 WorkspaceRoute 注入 BottomDockLayout。这样 Composer 不再由 ChatWorkspace 私自决定全局空间位置。

## 6. Chat feature 与 assistant-ui 边界

ChatWorkspace 现在只渲染当前对话区域：

- 不渲染任务历史；
- 不渲染全局 grid；
- 不维护侧边栏尺寸；
- 不创建 ChatSubmissionProvider；
- 使用 Thread(showComposer=false)；
- 保留 assistant-ui message、Markdown、tool、reasoning、attachment 等渲染能力。

ChatComposer 仍属于 Chat feature，负责：

- composer 输入；
- attachment；
- model selector；
- 发送和取消；
- 首次发送时通过 ChatSubmissionProvider 初始化 Agent Server thread；
- 复用已有 external thread ID。

Thread 支持 showComposer：

- 默认值为 true，保留独立 Thread 的兼容行为；
- route 组合工作区时设为 false；
- 当为 false 时只渲染 message viewport，不渲染内置 Composer 区域。

## 7. 任务历史与线程切换

任务历史由 ChatSidebar 和 ThreadList 提供。ThreadList 使用 assistant-ui 官方：

- ThreadListPrimitive.Root；
- ThreadListPrimitive.Items；
- ThreadListItemPrimitive.Root；
- ThreadListItemPrimitive.Trigger；
- ThreadListItemPrimitive.Title；
- Archive；
- Unarchive；
- Delete；
- LoadMore；
- New。

点击历史项时，当前 thread 由 assistant-ui runtime 和官方 thread list adapter 切换。前端不创建：

- selectedThreadId；
- 自定义 thread 状态机；
- 自定义 LangGraph thread ID；
- 重复的 checkpoint、run、interrupt 或 resume 状态。

当前 Agent Server thread list adapter 负责线程列表、初始化、读取、重命名、归档、恢复、删除和标题生成的协议适配。前端只负责展示与交互。

## 8. 状态所有权

状态归实际知道它的层所有：

| 状态 | 所有者 |
| --- | --- |
| assistant-ui thread/message/runtime | assistant-ui runtime |
| LangGraph thread/run/checkpoint/interrupt/resume | Agent Server / LangGraph |
| Chat 首次发送初始化状态 | ChatSubmissionProvider |
| Chat thread list 远程数据 | official thread list adapter |
| Layout slot 内容 | app route composition |
| Sidebar 折叠状态 | PrimarySidebarLayout 的受控或本地 UI 状态 |
| 业务数据 | api-server 或对应 feature API |

不得使用一个全局 Zustand store 承载所有状态，也不得把 Agent Server 状态复制到 layout 或 app store。

## 9. Layout 组件接口原则

Layout 组件使用 ReactNode children、明确的区域 props 或 slots：

- DesktopShell：titleBar、sidebar、children；
- PrimarySidebarLayout：children、collapsed、onCollapsedChange；
- WorkbenchLayout：header、main、auxiliaryPane、bottomDock；
- AuxiliaryPaneLayout：title、toolbar、children、open、onClose；
- BottomDockLayout：children、className。

布局组件只定义空间，不直接导入 feature。

## 10. UI 与视觉系统边界

components/ui 只放基础 UI primitive 和稳定共享组件，例如：

- Button；
- Input；
- Dialog；
- Tooltip；
- Tabs；
- Badge；
- Empty State；
- Status Indicator；
- Resizable primitives。

共享 UI 不读取 Chat、MCP 或 Settings 业务数据，不拥有 Agent 状态，也不直接调用 Tauri。

视觉 Token、Figma Library、Light/Dark/System 主题、Figma-to-React 组件契约和资产归属由独立文档维护：

apps/desktop/docs/visual-design-system-and-asset-reuse.md

## 11. 验证结果

本次架构迁移验证结果：

- npm run typecheck：通过；
- npm test：通过，23 个测试文件、59 个测试；
- npm run build：通过；
- 本次迁移涉及文件的 ESLint：通过；
- npm run lint：仍有 5 个既存错误和 15 个既存警告，未在本次架构迁移中扩大修复范围。

既存 lint 错误集中在：

- src/components/assistant-ui/__tests__/mermaid-diagram.test.tsx；
- src/components/assistant-ui/__tests__/sources.test.tsx；
- src/components/assistant-ui/file.tsx；
- src/components/assistant-ui/sources.tsx。

本次新增布局测试、route 测试、Thread 外置 Composer 测试和工作区生命周期测试均已通过。

## 12. 迁移后的维护规则

新增页面或工作区场景时：

1. 在 src/app/routes/ 下建立场景组合；
2. 从 features 注入业务内容；
3. 从 components/layouts 注入空间；
4. 让 shared 保持 feature-agnostic；
5. 不把业务列表、thread 状态或 Agent 状态塞入 layout；
6. 新增右侧业务面板时复用 AuxiliaryPaneLayout；
7. 新增底部交互区域时复用 BottomDockLayout；
8. 新增任务历史能力时复用 assistant-ui 官方 thread list runtime。

如果一个布局组件开始需要知道 Chat、MCP、Settings 或其他 feature 的具体数据，应停止继续扩展该组件，并将业务组合移回 app route。

## 13. 文档关系

- AGENTS.md：项目最高工程约束；
- docs/PRODUCT_POSITIONING.md：产品方向事实源；
- docs/architecture/windows-desktop-agent-core-loop.md：当前跨单元架构事实源；
- docs/superpowers/specs/2026-08-07-desktop-frontend-architecture-and-dependency-boundaries-design.md：本次架构设计 spec；
- docs/superpowers/plans/2026-08-07-desktop-frontend-architecture-and-dependency-boundaries-implementation.md：本次架构实现 plan；
- apps/desktop/docs/visual-design-system-and-asset-reuse.md：视觉设计系统与资产复用事实文档。
