---
title: "Desktop Frontend Architecture & Dependency Boundaries"
owner: "desktop-team"
status: "written spec pending user review"
ssot_level: "desktop durable design"
last_updated: "2026-08-07"
---

# Desktop Frontend Architecture & Dependency Boundaries

## 1. 文档定位

本文档定义 OpenDesign Desktop Host React/Vite 前端的长期代码组织、页面组装方式、依赖方向、状态所有权和共享组件边界。

本文档只覆盖 Desktop Frontend，不重新定义 Tauri Core、api-server、agent-server 或 MCP Provider 的内部架构。跨单元通信继续遵循项目根目录 AGENTS.md 与 docs/architecture/windows-desktop-agent-core-loop.md。

本文档是本次重新设计的全新前端架构规范。它不以旧的前端目录作为目标结构；当前代码与工作区中的未提交变更只作为迁移输入，最终实现必须以本文档为准。

## 2. 目标

1. 采用以用户可感知业务能力为单位的 feature-based architecture。
2. 保持 Bulletproof React 风格的 application layer、shared layer 和 feature layer 分离。
3. 将页面/路由组装固定在 src/app/routes。
4. 将可复用的基础 UI 与应用布局从具体 feature 中剥离。
5. 让 Chat、MCP Manager、Settings、未来的 Artifacts、Projects 等能力可以独立增长。
6. 保持前端只负责意图输入、运行态展示和 HITL resume 提交，不承载 Agent runtime、工具执行或业务规则。
7. 让视觉设计系统规范可以通过稳定的 shared component contract 进入代码，而不改变 feature 依赖边界。

## 3. 非目标

- 不把 React 前端改造成模型、工具或 Agent 编排层。
- 不在前端复制 LangGraph checkpoint、thread、run、interrupt/resume 状态机。
- 不让 Tauri command 变成通用 shell 或进程执行入口。
- 不将所有状态迁移到一个全局 Zustand store。
- 不在本文档中定义具体品牌颜色、字体或 Figma 视觉数值；这些内容由视觉设计系统 spec 定义。
- 不在本文档中实现新的业务 feature。

## 4. 分层模型

前端依赖方向固定为：

    app
      ↓
    features
      ↓
    shared

其中 app 可以同时组合 features 和 shared；shared 不得依赖 features 或 app；feature 不得依赖 app 或其他 feature。

### 4.1 Application layer

位置：apps/desktop/src/app/

职责：

- 应用入口与顶层 Provider 组合。
- Router 配置。
- Route/page 级别的页面组装。
- 将多个 feature 与 shared layout 组合为用户可访问的 screen。
- 装配全局主题、运行时、错误边界和应用级基础设施。

应用层可以知道具体 feature，但 feature 不得反向导入 app。

### 4.2 Route / Screen layer

位置：apps/desktop/src/app/routes/

职责：

- 定义 route 对应的 screen 或 page。
- 组合 DesktopShell、features 和页面级配置。
- 处理 route 参数、导航上下文和页面级空状态。
- 通过 props、slots 或 route context 把页面上下文传给 feature。

Route 文件不承载：

- Chat、MCP 或 Settings 的业务规则。
- 具体 Agent 调用。
- Tauri 进程生命周期。
- 自己维护的跨页面状态机。
- 复制 shared component 的视觉实现。

工作区应由 route 组装，而不是由 Chat feature 私自拥有整个应用外壳。

### 4.3 Shared layer

共享层包括：

- src/components/ui/：无业务归属的基础 UI 与稳定复合 UI。
- src/components/layouts/：可复用的应用布局与空间模式。
- src/components/assistant-ui/：assistant-ui 的共享渲染适配与展示组件。
- src/assets/：全局资产。
- src/config/：全局配置与环境导出。
- src/hooks/：跨 feature 的共享 hooks。
- src/lib/：预配置第三方库与基础客户端。
- src/stores/：真正全局的 client state。
- src/types/：跨 feature 的稳定类型。
- src/utils/：跨 feature 的纯函数工具。
- src/testing/：公共测试 setup、fixtures、mocks 和 render helpers。

共享层不得导入：

- src/features/*
- src/app/*
- 具体页面或 route

### 4.4 Feature layer

位置：apps/desktop/src/features/<feature>/

每个 feature 是一个垂直切片，集中拥有自己的：

    api/
    assets/
    components/
    hooks/
    stores/
    __tests__/
    types/
    utils/

初始 feature 可以包括：

- chat/
- mcp-manager/
- settings/

未来可以独立增加：

- artifacts/
- projects/
- task-history/
- activity/

Feature 只允许导入 shared layer 和自己的内部模块，不得直接导入其他 feature。跨 feature 协作必须由 app layer 组合，或把稳定的共同契约提升到 shared。

## 5. 目标目录结构

    apps/desktop/src/
    ├── app/
    │   ├── routes/
    │   ├── app.tsx
    │   ├── index.tsx
    │   ├── provider.tsx
    │   └── router.tsx
    ├── assets/
    ├── components/
    │   ├── assistant-ui/
    │   ├── layouts/
    │   │   ├── desktop-shell.tsx
    │   │   ├── title-bar.tsx
    │   │   ├── primary-sidebar-layout.tsx
    │   │   ├── workbench-layout.tsx
    │   │   ├── auxiliary-pane-layout.tsx
    │   │   └── bottom-dock-layout.tsx
    │   └── ui/
    ├── config/
    ├── features/
    │   └── <feature>/
    │       ├── api/
    │       ├── assets/
    │       ├── components/
    │       ├── hooks/
    │       ├── stores/
    │       ├── __tests__/
    │       ├── types/
    │       └── utils/
    ├── hooks/
    ├── lib/
    ├── stores/
    ├── testing/
    ├── types/
    └── utils/

components/layouts/ 是共享布局目录，不是页面组装目录。页面组装固定发生在 app/routes/。

## 6. Shared UI 与 Layout 边界

### 6.1 components/ui/

只放不属于任何业务 feature 的 UI 基础组件和稳定复合组件，例如：

- Button
- Input
- Dialog
- Tooltip
- Tabs
- Badge
- Empty State
- Status Indicator
- Resizable primitives

这些组件不读取 Chat、MCP、Settings 的业务数据，不拥有 Agent 状态，也不直接调用 Tauri。

### 6.2 components/layouts/

放可复用的空间与外壳模式：

- desktop-shell.tsx
- title-bar.tsx
- primary-sidebar-layout.tsx
- workbench-layout.tsx
- auxiliary-pane-layout.tsx
- bottom-dock-layout.tsx

布局组件通过 slots、children 或明确的区域 props 接收内容，不直接决定当前页面展示哪个 feature。

### 6.3 DesktopShell 空间模型

DesktopShell 是整个桌面应用的外壳，组合标题栏、左侧主导航和主工作区：

    DesktopShell
    ├── TitleBar
    └── MainFrame
        ├── PrimarySidebarLayout
        │   └── App / Feature Navigation Content
        └── WorkbenchLayout
            ├── Workbench Header
            ├── Workbench Content
            │   ├── Main Content
            │   └── AuxiliaryPaneLayout (optional)
            │       ├── Pane Header
            │       ├── Pane Toolbar
            │       └── Pane Content
            └── BottomDockLayout (optional)
                └── Feature Content

WorkbenchLayout 负责主内容区、可选右侧辅助面板和可选底部停靠区的空间关系。

auxiliary-pane-layout.tsx 是右侧可选辅助面板布局，适用于文档预览、审阅结果、运行详情、Artifact 或 Tool Output 等内容。它不是通用多栏 split view，也不拥有上述业务内容。

bottom-dock-layout.tsx 只负责工作区底部停靠区域。Chat feature 可以把 Composer 注入其中，但 Composer 仍归 Chat feature 所有。

初始布局目录不建立 split-view-layout.tsx、overlay-layer.tsx 或 status-bar-layout.tsx。命令面板、Dialog、Popover 等属于 components/ui 或应用级交互组件；状态栏暂不作为独立布局区域。

### 6.4 布局与业务内容边界

- primary-sidebar-layout.tsx 只负责左侧主导航空间的宽度、折叠和滚动；具体导航、项目和任务历史由 app 与 feature 注入。
- workbench-layout.tsx 不知道当前是 Chat、MCP、Settings 还是其他工作区。
- auxiliary-pane-layout.tsx 只负责右侧面板的展开、关闭、宽度、头部和内容插槽。
- desktop-shell.tsx 不拥有任何业务内容，只负责组合外壳。
- 右侧面板中的 DocumentPreview、ReviewPanel、RunDetails、ArtifactInspector 和 ToolOutput 仍归对应 feature。

### 6.5 Feature components

业务组件保留在 feature 内，例如：

- Chat Composer
- Chat Message
- Thread History
- Connector Card
- Connector Log
- Settings Navigation

只有当组件的视觉结构稳定、至少跨两个独立场景复用、没有 feature 数据依赖、并且具有明确 Props/Slots contract 时，才允许晋升到 shared。

## 7. 状态所有权

状态必须留在实际知道它的层：

| 状态 | 所有者 |
|---|---|
| assistant-ui thread/message/runtime | 官方 assistant-ui runtime |
| LangGraph thread/run/checkpoint/interrupt/resume | Agent Server / LangGraph |
| Provider 进程、健康、日志句柄 | Tauri Core |
| 组件局部展开、焦点、临时输入 | 组件或 feature |
| URL 参数和导航 | Router |
| Server cache | 官方 query/cache 方案 |
| 全局主题、窗口偏好等 client state | 应用级 client store |
| 业务数据 | api-server |

禁止把同一状态复制到 app、feature、Tauri 或 Agent Server。

## 8. 跨层通信边界

- Frontend → Tauri Core：集中、类型化且有运行时校验的 Tauri IPC adapter。
- Desktop/Tauri → Agent Server：LangGraph SDK 或 HTTP。
- Desktop/Tauri → api-server：明确的 HTTP API。
- 前端不得执行模型工具、MCP 工具或本地进程。
- 前端不得直接读写业务数据库、Tauri 私有 runtime 文件或 Provider 配置。
- 前端不定义 MCP tool schema，不复制 Agent Server 的工具策略。

IPC 适配、Agent client 和业务 HTTP client 必须分别归属对应 feature 或 shared 基础客户端，不在页面组件中拼接原始 payload。

## 9. 视觉系统契约

前端代码遵循 2026-08-07-desktop-visual-design-system-and-asset-reuse-design.md：

- 基础视觉 Token 进入全局样式和主题适配，不在 feature 中重复定义。
- Figma Component Properties 与 React Props 保持可追踪映射。
- Figma Variants 对应稳定的 React variant contract。
- Figma Slots 对应 children 或明确的 slot props。
- Figma 视觉状态不替代运行时业务状态。
- 页面不得直接写硬编码颜色、尺寸或重复基础组件。

## 10. Import 约束

允许：

    app → features
    app → shared
    features → own feature modules
    features → shared
    shared → shared

禁止：

    shared → features
    shared → app
    feature A → feature B
    feature → app
    route → another route
    UI component → Agent runtime state machine
    UI component → direct Tauri process control

需要跨 feature 的稳定类型、纯函数或视觉组件必须先判断是否应提升到 shared；不能通过别名或 barrel export 隐藏违规依赖。

## 11. 迁移原则

后续实现计划必须：

1. 先盘点当前文件的真实职责和依赖。
2. 保留用户未提交但与本任务无关的变更。
3. 将当前承担全局工作区职责的 Chat 组件拆分为布局壳和 Chat feature 内容。
4. 将现有布局目录迁移到规范的 components/layouts/ 目标位置，若当前变更使用其他临时路径，必须在 plan 中明确迁移步骤。
5. 让 route 负责组合 Workspace，而不是让 Chat feature 负责应用导航。
6. 为新增或移动的组件更新测试和导入路径。
7. 每次迁移后执行与风险相称的前端测试和构建验证。

不得通过全量重写、删除用户变更或建立第二套运行时来完成迁移。

## 12. 验收标准

实现完成后必须满足：

- app/routes/ 是页面和工作区组合入口。
- components/ui/ 不依赖 feature。
- components/layouts/ 不依赖具体业务 feature。
- feature 之间没有直接 import。
- Chat 不再拥有全局工作区布局。
- Agent、MCP、Tauri 和业务 API 的职责没有被搬入 React。
- 主题与视觉 Token 没有在 feature 内重复定义。
- 共享组件拥有明确的 Props、状态和无障碍 contract。
- 受影响测试通过，生产构建通过。

## 13. 文档关系

本文档与视觉设计系统 spec 是两个相互引用但独立的规范：

- 本文档约束代码组织和依赖边界。
- 视觉设计系统 spec 约束 Token、组件契约、Figma Library 和资产复用。
- 当前会话的执行计划放在 docs/superpowers/plans/。
- 最终长期文档在 plan 执行完成后生成到 apps/desktop/docs/。
