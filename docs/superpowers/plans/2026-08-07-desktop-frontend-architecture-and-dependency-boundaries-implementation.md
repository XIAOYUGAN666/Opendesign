# Desktop Frontend Architecture & Dependency Boundaries Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox syntax for tracking.

**Goal:** 将当前 Desktop Frontend 从 Chat 自包含布局迁移为由 app/routes 组装的 DesktopShell，并建立可长期扩展的主侧边栏、Workbench、右侧辅助面板和底部停靠区域。

**Architecture:** app/routes 负责页面组合；components/layouts 只负责空间与外壳；Chat feature 提供任务历史、Thread 和 Composer 内容。最终空间关系为 DesktopShell → PrimarySidebarLayout + WorkbenchLayout → Main Content + AuxiliaryPaneLayout (optional) + BottomDockLayout (optional)。

**Tech Stack:** React 19.2.7, TypeScript 6 strict mode, Vite 8.0.16, Tailwind CSS 4.3.1, assistant-ui 0.15.4, @langchain/react 1.0.26, Tauri v2 API, Vitest 4.1.9, Testing Library, ESLint and Prettier.

## Global Constraints

- 前端只负责用户意图输入、assistant-ui 状态展示、模型与连接器状态展示和 HITL resume 提交。
- 依赖方向固定为 app → features → shared；app 可以组合 features 和 shared；shared 不得导入 features 或 app；feature 不得导入 app 或其他 feature。
- 页面和工作区组合固定发生在 apps/desktop/src/app/routes/。
- 共享基础组件位于 apps/desktop/src/components/ui/；共享布局位于 apps/desktop/src/components/layouts/。
- 初始 layouts 只包含 desktop-shell.tsx、title-bar.tsx、primary-sidebar-layout.tsx、workbench-layout.tsx、auxiliary-pane-layout.tsx 和 bottom-dock-layout.tsx。
- 不创建 split-view-layout.tsx、overlay-layer.tsx 或 status-bar-layout.tsx。
- auxiliary-pane-layout.tsx 是单个可选的右侧辅助面板，不是通用多栏 split view。
- bottom-dock-layout.tsx 只提供底部停靠空间；Chat Composer 仍归 Chat feature 所有。
- Thread 切换必须使用 assistant-ui 官方 ThreadList primitives 和 runtime，不复制 selectedThreadId，不生成自定义 LangGraph thread ID。
- 不修改 Agent Server、api-server、Tauri Core 或 MCP Provider。
- 不删除、覆盖或重置工作区中与本任务无关的用户变更。
- Node.js 版本满足 package.json 的 >=20，验证命令使用 npm run typecheck、npm test、npm run lint、npm run build。

---

## File Map

### Existing files to modify

- apps/desktop/src/app/app.tsx — 保留配置错误处理和 Provider 装配，改为渲染 app route composition。
- apps/desktop/src/features/chat/components/chat-workspace.tsx — 移除全局 grid/sidebar 责任，只渲染 Chat Thread 内容。
- apps/desktop/src/features/chat/components/chat-sidebar.tsx — 保留为 Chat feature 的任务历史内容，去除全局布局责任。
- apps/desktop/src/components/assistant-ui/thread.tsx — 增加关闭内置 Composer 区域的能力，让 Composer 可以注入 BottomDock。
- apps/desktop/src/components/assistant-ui/thread-list.tsx — 保留官方 thread list selection，整理任务历史分组和可访问名称。
- apps/desktop/src/components/layout/app-layout.tsx — 迁移为 desktop-shell.tsx，不再作为最终入口文件。
- apps/desktop/src/components/layout/title-bar.tsx — 迁移到最终 layouts 目录并保持 Tauri window behavior。
- apps/desktop/src/app/__tests__/app.test.tsx — 更新 shell/route landmark 断言。
- apps/desktop/src/features/chat/__tests__/chat-workspace.test.tsx — 更新 Chat content 和 task history 断言。
- apps/desktop/src/components/layout/__tests__/title-bar.test.tsx — 迁移到 layouts 测试目录。

### New files to create

- apps/desktop/src/app/routes/app/root.tsx — 应用级 root route，组合 DesktopShell 与主工作区。
- apps/desktop/src/app/routes/app/workspace.tsx — Workspace route，提供 Chat feature 内容、辅助面板插槽和 BottomDock 插槽。
- apps/desktop/src/app/router.tsx — 薄的应用路由入口，导出当前 root route，不引入新的路由状态或线程状态。
- apps/desktop/src/components/layouts/desktop-shell.tsx — 顶层桌面外壳。
- apps/desktop/src/components/layouts/primary-sidebar-layout.tsx — 左侧主导航空间。
- apps/desktop/src/components/layouts/workbench-layout.tsx — 主工作区空间。
- apps/desktop/src/components/layouts/auxiliary-pane-layout.tsx — 单个可选右侧辅助面板。
- apps/desktop/src/components/layouts/bottom-dock-layout.tsx — 工作区底部停靠区域。
- apps/desktop/src/components/layouts/__tests__/desktop-shell.test.tsx — 外壳区域组合测试。
- apps/desktop/src/components/layouts/__tests__/primary-sidebar-layout.test.tsx — 侧边栏 slot 和折叠测试。
- apps/desktop/src/components/layouts/__tests__/workbench-layout.test.tsx — Workbench slot 顺序测试。
- apps/desktop/src/components/layouts/__tests__/auxiliary-pane-layout.test.tsx — 右侧面板开关和内容测试。
- apps/desktop/src/components/layouts/__tests__/bottom-dock-layout.test.tsx — 底部停靠插槽测试。

### Files to remove after migration

- apps/desktop/src/components/layout/app-layout.tsx
- apps/desktop/src/components/layout/title-bar.tsx
- apps/desktop/src/components/layout/__tests__/title-bar.test.tsx

删除只允许发生在对应新文件、导入和测试全部迁移后；不得影响工作区中其他未提交文件。

## Interfaces

### DesktopShell

    export interface DesktopShellProps {
      readonly titleBar?: React.ReactNode;
      readonly sidebar?: React.ReactNode;
      readonly children: React.ReactNode;
      readonly ariaLabel?: string;
    }

DesktopShell 只控制窗口外壳、标题栏和主框架，不读取 feature 数据。

### PrimarySidebarLayout

    export interface PrimarySidebarLayoutProps {
      readonly children: React.ReactNode;
      readonly collapsed?: boolean;
      readonly onCollapsedChange?: (collapsed: boolean) => void;
    }

该组件只负责左侧栏宽度、折叠状态、滚动和边界。

### WorkbenchLayout

    export interface WorkbenchLayoutProps {
      readonly main: React.ReactNode;
      readonly header?: React.ReactNode;
      readonly auxiliaryPane?: React.ReactNode;
      readonly bottomDock?: React.ReactNode;
    }

main 是中心工作内容；auxiliaryPane 和 bottomDock 是可选区域。Workbench 不知道内容属于哪个 feature。

### AuxiliaryPaneLayout

    export interface AuxiliaryPaneLayoutProps {
      readonly children: React.ReactNode;
      readonly title?: React.ReactNode;
      readonly toolbar?: React.ReactNode;
      readonly open?: boolean;
      readonly onClose?: () => void;
    }

该组件提供右侧面板的 header、toolbar、close action、宽度约束、独立滚动和 content slot；具体 DocumentPreview、ReviewPanel、RunDetails 或 ArtifactInspector 不在此实现。

### BottomDockLayout

    export interface BottomDockLayoutProps {
      readonly children: React.ReactNode;
      readonly className?: string;
    }

该组件提供工作区底部的停靠表面和内容边距；不依赖 Chat。

## Execution Order

### Task 1: 建立迁移基线和安全边界

**Files:**
- Read: apps/desktop/src/app/app.tsx
- Read: apps/desktop/src/features/chat/components/chat-workspace.tsx
- Read: apps/desktop/src/features/chat/components/chat-sidebar.tsx
- Read: apps/desktop/src/components/assistant-ui/thread-list.tsx
- Read: apps/desktop/src/components/assistant-ui/thread.tsx
- Read: apps/desktop/src/components/layout/app-layout.tsx
- Read: apps/desktop/src/components/layout/title-bar.tsx

- [ ] **Step 1: Record the current working tree boundary**

Run:

    git status --short
    git diff -- apps/desktop/src/app/app.tsx apps/desktop/src/features/chat apps/desktop/src/components

Expected: unrelated user changes are listed and remain outside the task patch.

- [ ] **Step 2: Record current frontend verification baseline**

Run:

    cd D:\AI\Opendesign\apps\desktop
    npm run typecheck
    npm test

Expected: record the actual current result in the implementation handoff. If a command fails before migration, preserve the failure as a baseline and do not silently attribute it to the new layout work.

- [ ] **Step 3: Verify the baseline commit boundary**

Run:

    git status --short

Expected: do not stage unrelated files. This step creates no code change by itself.

### Task 2: Create the six layout primitives with failing tests first

**Files:**
- Create: apps/desktop/src/components/layouts/desktop-shell.tsx
- Create: apps/desktop/src/components/layouts/primary-sidebar-layout.tsx
- Create: apps/desktop/src/components/layouts/workbench-layout.tsx
- Create: apps/desktop/src/components/layouts/auxiliary-pane-layout.tsx
- Create: apps/desktop/src/components/layouts/bottom-dock-layout.tsx
- Move: apps/desktop/src/components/layout/title-bar.tsx to apps/desktop/src/components/layouts/title-bar.tsx
- Create: apps/desktop/src/components/layouts/__tests__/desktop-shell.test.tsx
- Create: apps/desktop/src/components/layouts/__tests__/primary-sidebar-layout.test.tsx
- Create: apps/desktop/src/components/layouts/__tests__/workbench-layout.test.tsx
- Create: apps/desktop/src/components/layouts/__tests__/auxiliary-pane-layout.test.tsx
- Create: apps/desktop/src/components/layouts/__tests__/bottom-dock-layout.test.tsx
- Move: apps/desktop/src/components/layout/__tests__/title-bar.test.tsx to apps/desktop/src/components/layouts/__tests__/title-bar.test.tsx

**Interfaces:**
- Consumes: the exact props interfaces in the File Map section.
- Produces: layout components that render only structural regions and slots.

- [ ] **Step 1: Write failing shell region tests**

Test assertions must verify:

    render(
      <DesktopShell
        sidebar={<nav aria-label="工程任务列表" />}
        titleBar={<header aria-label="窗口标题栏" />}
      >
        <section aria-label="当前工作区" />
      </DesktopShell>,
    );

    expect(screen.getByRole("banner", { name: "窗口标题栏" })).toBeInTheDocument();
    expect(screen.getByRole("navigation", { name: "工程任务列表" })).toBeInTheDocument();
    expect(screen.getByRole("region", { name: "当前工作区" })).toBeInTheDocument();

Also assert that the layout does not render Chat, Thread, MCP or Settings content by itself.

- [ ] **Step 2: Write failing Workbench and right-pane tests**

Test the following cases:

    render(
      <WorkbenchLayout
        header={<header aria-label="工作区工具栏" />}
        main={<main aria-label="主工作区内容" />}
        auxiliaryPane={
          <aside aria-label="右侧辅助面板">文档预览</aside>
        }
        bottomDock={<form aria-label="底部停靠区域" />}
      />,
    );

    expect(screen.getByRole("main", { name: "主工作区内容" })).toBeInTheDocument();
    expect(screen.getByRole("complementary", { name: "右侧辅助面板" })).toBeInTheDocument();
    expect(screen.getByRole("form", { name: "底部停靠区域" })).toBeInTheDocument();

Test AuxiliaryPaneLayout with open={false} and assert its content is not rendered; test open={true} and assert title, toolbar, close callback and body are rendered.

- [ ] **Step 3: Run the focused tests and verify failure**

Run:

    cd D:\AI\Opendesign\apps\desktop
    npm test -- src/components/layouts/__tests__

Expected: FAIL because the new files and exports do not exist yet.

- [ ] **Step 4: Implement the minimal structural components**

Implementation requirements:

- Use React.ReactNode slots, not feature imports.
- Use min-w-0, min-h-0 and overflow boundaries so a long Thread cannot expand the shell.
- Keep the right pane as one optional region inside Workbench; do not create a generic split-view abstraction.
- Keep BottomDock inside Workbench so the global sidebar does not own Composer.
- Preserve the existing Tauri title-bar behavior while moving its file.

- [ ] **Step 5: Run focused tests and typecheck**

Run:

    npm test -- src/components/layouts/__tests__
    npm run typecheck

Expected: PASS.

- [ ] **Step 6: Commit the isolated layout primitive change**

Run:

    git add apps/desktop/src/components/layouts/desktop-shell.tsx apps/desktop/src/components/layouts/title-bar.tsx apps/desktop/src/components/layouts/primary-sidebar-layout.tsx apps/desktop/src/components/layouts/workbench-layout.tsx apps/desktop/src/components/layouts/auxiliary-pane-layout.tsx apps/desktop/src/components/layouts/bottom-dock-layout.tsx apps/desktop/src/components/layouts/__tests__/desktop-shell.test.tsx apps/desktop/src/components/layouts/__tests__/title-bar.test.tsx apps/desktop/src/components/layouts/__tests__/primary-sidebar-layout.test.tsx apps/desktop/src/components/layouts/__tests__/workbench-layout.test.tsx apps/desktop/src/components/layouts/__tests__/auxiliary-pane-layout.test.tsx apps/desktop/src/components/layouts/__tests__/bottom-dock-layout.test.tsx apps/desktop/src/components/layout/app-layout.tsx apps/desktop/src/components/layout/title-bar.tsx apps/desktop/src/components/layout/__tests__/title-bar.test.tsx
    git commit -m "refactor: establish desktop shell layout primitives"

### Task 3: Refactor the assistant Thread to support an external BottomDock

**Files:**
- Modify: apps/desktop/src/components/assistant-ui/thread.tsx
- Modify: apps/desktop/src/features/chat/components/chat-workspace.tsx
- Modify: apps/desktop/src/features/chat/__tests__/chat-workspace.test.tsx
- Create or modify: apps/desktop/src/components/assistant-ui/__tests__/thread.test.tsx

**Interfaces:**
- Consumes: Thread and ChatComposer existing assistant-ui primitives.
- Produces: Thread with an explicit option to render message content without its internal composer region.

- [ ] **Step 1: Write a failing test for the external-composer mode**

Add a test that renders:

    render(<Thread showComposer={false} />);

Assert that the Thread viewport is present and the internal composer region is absent. Keep the existing default behavior test if one exists, so the component remains backwards compatible until the route migration is complete.

- [ ] **Step 2: Run the focused test to verify failure**

Run:

    npm test -- src/components/assistant-ui/__tests__/thread.test.tsx

Expected: FAIL because showComposer is not defined.

- [ ] **Step 3: Implement the explicit composer visibility contract**

Add a boolean prop with default true:

    type ThreadProps = React.ComponentPropsWithoutRef<
      typeof ThreadPrimitive.Root
    > & {
      readonly composer?: React.ReactNode;
      readonly showComposer?: boolean;
    };

Render the existing follow-up and composer wrapper only when showComposer is true. Do not move assistant-ui message state into a custom store.

- [ ] **Step 4: Refactor ChatWorkspace to render only the Chat Thread**

ChatWorkspace must stop rendering:

- the grid-cols-[18rem_minmax(0,1fr)] global shell;
- ChatSidebar;
- ChatSubmissionProvider; the Workspace route owns the single provider boundary around Thread and Composer;
- a second global width or height model.

It must render the Thread with showComposer={false} while preserving the existing runtime and message renderer.

- [ ] **Step 5: Run focused Chat tests**

Run:

    npm test -- src/components/assistant-ui/__tests__/thread.test.tsx src/features/chat/__tests__/chat-workspace.test.tsx

Expected: PASS with ChatWorkspace rendering the current conversation region and no global history sidebar.

- [ ] **Step 6: Commit the Thread contract change**

Run:

    git add apps/desktop/src/components/assistant-ui/thread.tsx apps/desktop/src/components/assistant-ui/__tests__/thread.test.tsx apps/desktop/src/features/chat/components/chat-workspace.tsx apps/desktop/src/features/chat/__tests__/chat-workspace.test.tsx
    git commit -m "refactor: allow chat composer to mount in workbench dock"

### Task 4: Create app route composition for the DesktopShell

**Files:**
- Create: apps/desktop/src/app/routes/app/root.tsx
- Create: apps/desktop/src/app/routes/app/workspace.tsx
- Create: apps/desktop/src/app/router.tsx
- Modify: apps/desktop/src/app/app.tsx
- Create: apps/desktop/src/app/routes/app/__tests__/root.test.tsx

**Interfaces:**
- Consumes: DesktopShell, PrimarySidebarLayout, WorkbenchLayout, ChatSidebar, ChatWorkspace, ChatComposer, and ChatSubmissionProvider.
- Produces: a route-level composition where app owns layout assembly and Chat owns its feature content.

- [ ] **Step 1: Write failing route composition tests**

The root route test must verify:

    render(<AppRootRoute />);

    expect(screen.getByRole("banner", { name: "窗口标题栏" })).toBeInTheDocument();
    expect(screen.getByRole("navigation", { name: "工程任务列表" })).toBeInTheDocument();
    expect(screen.getByRole("region", { name: "当前对话" })).toBeInTheDocument();
    expect(screen.getByRole("form", { name: "发送消息" })).toBeInTheDocument();

The test must not require a backend tool call; use the existing runtime test helper or mock only the Agent Server thread search request.

- [ ] **Step 2: Run the route test to verify failure**

Run:

    npm test -- src/app/routes/app/__tests__/root.test.tsx

Expected: FAIL because the route files do not exist.

- [ ] **Step 3: Implement Workspace route composition**

The Workspace route must establish the only ChatSubmissionProvider around both Thread and Composer:

    <ChatSubmissionProvider>
      <WorkbenchLayout
        main={<ChatWorkspace />}
        bottomDock={
          <BottomDockLayout>
            <ChatComposer />
          </BottomDockLayout>
        }
      />
    </ChatSubmissionProvider>

The root route must inject the Chat task history into PrimarySidebarLayout and inject the Workspace route into DesktopShell. Do not let DesktopShell import Chat.

- [ ] **Step 4: Add the thin application router entry**

Create apps/desktop/src/app/router.tsx as the application composition entry. It may export an AppRouter component that renders AppRootRoute, but it must not introduce a custom router dependency, URL state, selectedThreadId, or feature imports beyond the app route composition already defined in root.tsx.

- [ ] **Step 5: Delegate App to the root route**

Keep App responsible for:

- reading Vite configuration;
- rendering configuration errors;
- creating AppProviders;
- rendering the root route.

Move no Agent runtime logic into the route module.

- [ ] **Step 6: Run focused route and app tests**

Run:

    npm test -- src/app/__tests__/app.test.tsx src/app/routes/app/__tests__/root.test.tsx
    npm run typecheck

Expected: PASS.

- [ ] **Step 7: Commit the route composition change**

Before staging, inspect the diff for apps/desktop/src/app/app.tsx and preserve any unrelated user hunks.

Run:

    git add apps/desktop/src/app/app.tsx apps/desktop/src/app/router.tsx apps/desktop/src/app/routes/app/root.tsx apps/desktop/src/app/routes/app/workspace.tsx apps/desktop/src/app/routes/app/__tests__/root.test.tsx apps/desktop/src/features/chat/components/chat-sidebar.tsx
    git commit -m "refactor: compose desktop shell from app routes"

### Task 5: Move task history into the primary sidebar without duplicating thread state

**Files:**
- Modify: apps/desktop/src/features/chat/components/chat-sidebar.tsx
- Modify: apps/desktop/src/components/assistant-ui/thread-list.tsx
- Modify: apps/desktop/src/features/chat/__tests__/chat-workspace.test.tsx
- Create or modify: apps/desktop/src/components/assistant-ui/__tests__/thread-list.test.tsx

**Interfaces:**
- Consumes: ThreadListPrimitive.Root, ThreadListPrimitive.Items, ThreadListItemPrimitive.Trigger, Archive, Unarchive, Delete, and LoadMore.
- Produces: a task-history panel that can be injected into PrimarySidebarLayout and switches the current Workbench thread through the official runtime.

- [ ] **Step 1: Write failing task-history interaction tests**

Test:

    renderWithRuntime(<ChatSidebar />);

Assert:

- the sidebar exposes navigation name 工程任务列表;
- 新建任务, 当前任务, and 已归档任务 are present;
- each item uses the official ThreadListItemPrimitive trigger;
- clicking an item does not create a custom selected-thread store;
- archive, restore, delete and load-more controls remain accessible.

- [ ] **Step 2: Run the focused test to verify failure or capture the current mismatch**

Run:

    npm test -- src/components/assistant-ui/__tests__/thread-list.test.tsx src/features/chat/__tests__/chat-workspace.test.tsx

Expected: either FAIL for the new navigation name/structure or expose the exact current mismatch. Do not add a custom thread state machine to make the test pass.

- [ ] **Step 3: Implement the task-history panel as feature content**

Keep history data and thread actions in Chat feature/official assistant-ui primitives. The layout layer receives the rendered panel as a slot:

    <PrimarySidebarLayout>
      <ChatSidebar />
    </PrimarySidebarLayout>

Do not add selectedThreadId to Zustand or component state. Do not generate a UUID when a history row is clicked. The official runtime remains the source of the active thread.

- [ ] **Step 4: Preserve current-session and server-boundary semantics**

The UI may render the official /threads/search result already supported by the runtime. Do not claim cross-restart enumeration, rename, archive or delete are complete unless the current Agent Server adapter supports the operation. Keep unsupported operations disabled or represented by the existing official primitive behavior.

- [ ] **Step 5: Run task-history and full frontend tests**

Run:

    npm test -- src/components/assistant-ui/__tests__/thread-list.test.tsx src/features/chat/__tests__/chat-workspace.test.tsx
    npm test

Expected: PASS.

- [ ] **Step 6: Commit the primary-sidebar history change**

Run:

    git add apps/desktop/src/features/chat/components/chat-sidebar.tsx apps/desktop/src/components/assistant-ui/thread-list.tsx apps/desktop/src/components/assistant-ui/__tests__/thread-list.test.tsx apps/desktop/src/features/chat/__tests__/chat-workspace.test.tsx
    git commit -m "feat: mount official task history in primary sidebar"

### Task 6: Remove the legacy layout boundary and update tests

**Files:**
- Remove after migration: apps/desktop/src/components/layout/app-layout.tsx
- Remove after migration: apps/desktop/src/components/layout/title-bar.tsx
- Remove after migration: apps/desktop/src/components/layout/__tests__/title-bar.test.tsx
- Modify: apps/desktop/src/components/layouts/__tests__/title-bar.test.tsx
- Modify: apps/desktop/src/app/__tests__/app.test.tsx
- Modify: apps/desktop/src/features/chat/__tests__/chat-workspace.test.tsx

- [ ] **Step 1: Search for legacy imports**

Run:

    rg -n "components/layout|AppLayout|ChatWorkspace" apps/desktop/src

Expected: no remaining imports of the removed components/layout directory or AppLayout; ChatWorkspace appears only as the feature content consumed by the Workspace route.

- [ ] **Step 2: Remove only migrated legacy files**

Delete the three legacy files listed above after the search shows that all imports point to components/layouts.

- [ ] **Step 3: Add architecture boundary checks to tests**

Add tests that assert:

- the root route contains one primary sidebar and one main workbench;
- the auxiliary pane is optional and does not render when absent;
- the bottom dock contains the Chat Composer only through injection;
- ChatWorkspace does not render the task history navigation itself;
- the app still renders the configuration remediation alert.

- [ ] **Step 4: Run validation**

Run:

    cd D:\AI\Opendesign\apps\desktop
    npm run typecheck
    npm run lint
    npm test
    npm run build

Expected: all commands pass. If an existing unrelated test is still failing, record the exact failure and isolate it from the architecture changes.

- [ ] **Step 5: Commit the migration cleanup**

Run:

    git add apps/desktop/src/components/layout/app-layout.tsx apps/desktop/src/components/layout/title-bar.tsx apps/desktop/src/components/layout/__tests__/title-bar.test.tsx apps/desktop/src/components/layouts/__tests__/title-bar.test.tsx apps/desktop/src/app/__tests__/app.test.tsx apps/desktop/src/features/chat/__tests__/chat-workspace.test.tsx
    git commit -m "refactor: complete desktop frontend layout migration"

### Task 7: Create the durable Desktop frontend architecture document

**Files:**
- Create: apps/desktop/docs/frontend-architecture-and-dependency-boundaries.md
- Read: docs/superpowers/specs/2026-08-07-desktop-frontend-architecture-and-dependency-boundaries-design.md
- Read: docs/architecture/windows-desktop-agent-core-loop.md

- [ ] **Step 1: Copy the approved architecture contract into the durable Desktop docs**

The durable document must preserve:

- the app/features/shared dependency graph;
- the final six-file layouts list;
- the DesktopShell space model;
- the right-side auxiliary-pane-layout.tsx behavior;
- the BottomDock injection boundary;
- the task-history ownership and official assistant-ui selection rule;
- the state ownership and cross-layer communication constraints.

- [ ] **Step 2: Add implementation evidence**

Record the final paths, tests, typecheck, lint and build commands that passed. Do not describe unimplemented routes, persistent thread catalog behavior or backend capabilities as complete.

- [ ] **Step 3: Verify the durable document**

Run:

    git diff --check -- apps/desktop/docs/frontend-architecture-and-dependency-boundaries.md
    Select-String -Path apps/desktop/docs/frontend-architecture-and-dependency-boundaries.md -Pattern "TODO|TBD"
    @("split-view-layout.tsx", "overlay-layer.tsx", "status-bar-layout.tsx") | ForEach-Object { Test-Path "apps/desktop/src/components/layouts/$_" }

Expected: no placeholders, and each rejected layout path returns False.

- [ ] **Step 4: Commit the durable architecture document**

Run:

    git add apps/desktop/docs/frontend-architecture-and-dependency-boundaries.md
    git commit -m "docs: publish desktop frontend architecture"

## Final Verification

Run from D:\AI\Opendesign\apps\desktop:

    npm run typecheck
    npm run lint
    npm test
    npm run build

Verify with source search:

    rg -n "components/layout/|AppLayout|split-view-layout|overlay-layer|status-bar-layout" src

Expected: no legacy layout imports and no rejected layout files in the final source tree.
