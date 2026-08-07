# Desktop Visual Design System & Design Asset Reuse Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox syntax for tracking.

**Goal:** 将指定的 Figma Community Edition 文件完整复制为 OpenDesign 初始设计系统模板，并把它的 Token、主题和组件契约映射到 Desktop React 代码。

**Architecture:** Figma Design System Library 保留完整 Copied Baseline；OpenDesign Semantic Layer 初始 Alias 到 Baseline，未来品牌化只修改语义层；React 以 CSS Variables、共享 UI 组件和布局组件消费同一套语义契约。Figma 负责视觉结构和视觉状态，React 负责行为、类型、无障碍和运行时状态。

**Tech Stack:** Figma Community Edition source file, Figma Variables and Libraries, CSS custom properties, Tailwind CSS 4.3.1, React 19.2.7, TypeScript 6, Zustand 5.0.14, Storybook 10.5.6, Vitest 4.1.9, Testing Library.

## Global Constraints

- 完整复制 https://www.figma.com/community/file/1514746685758799870 作为 OpenDesign 初始模板，不只参考方法。
- 不继承 2026-08-03-opendesign-desktop-figma-redesign-design.md 的颜色、字体、尺寸、布局、组件或资产结论。
- 保留 Community Edition 的 Variables、Styles、Components、Variants、Properties、Slots、Auto Layout、Light/Dark 模式、图标资产、文档和许可证声明。
- Community Edition 是设计基线；OpenDesign Semantic Layer 初始 Alias 到 Baseline，未来品牌修改主要通过 Semantic Layer 完成。
- 不复制或引入 Obra Pro Edition、Pro Blocks 或其他未确认授权内容。
- 保留 Obra Community Edition 的 MIT License 声明和 Lucide 图标的 ISC License 声明。
- 不要求第一阶段把 Figma 中的全部组件实现为 React；React 只实现当前产品实际消费的组件。
- Figma Component Property 对应 React Props；Figma Variant 对应 React variant；Figma Slot 对应 children 或 slot props。
- 前端不得在 feature 内复制全局 Token、基础 UI 组件或全局资产。
- 主题支持 Light、Dark 和 System；System 只负责选择 Light 或 Dark。
- 不引入新的 Token 管理框架或代码生成依赖；优先使用现有 CSS Variables、Tailwind、Zustand 和 Storybook。
- 不修改 Agent Server、api-server、Tauri Core 或 MCP Provider。

## File Map

### External design-system deliverables

- Figma source: https://www.figma.com/community/file/1514746685758799870
- Create: OpenDesign Design System Figma file, full copied baseline plus OpenDesign extension pages.
- Create or update: OpenDesign Product Design Figma file that consumes the published OpenDesign Design System Library.

### Existing code files to modify

- apps/desktop/src/index.css — 保留当前 shadcn-compatible variables，增加 OpenDesign semantic aliases 和 Tailwind mappings。
- apps/desktop/src/app/providers/app-providers.tsx — 装配 ThemeProvider。
- apps/desktop/src/components/ui/avatar.tsx
- apps/desktop/src/components/ui/button.tsx
- apps/desktop/src/components/ui/collapsible.tsx
- apps/desktop/src/components/ui/command.tsx
- apps/desktop/src/components/ui/dialog.tsx
- apps/desktop/src/components/ui/dropdown-menu.tsx
- apps/desktop/src/components/ui/input.tsx
- apps/desktop/src/components/ui/popover.tsx
- apps/desktop/src/components/ui/scroll-area.tsx
- apps/desktop/src/components/ui/separator.tsx
- apps/desktop/src/components/ui/sheet.tsx
- apps/desktop/src/components/ui/skeleton.tsx
- apps/desktop/src/components/ui/textarea.tsx
- apps/desktop/src/components/ui/tooltip.tsx
- apps/desktop/src/components/layouts/desktop-shell.tsx
- apps/desktop/src/components/layouts/primary-sidebar-layout.tsx
- apps/desktop/src/components/layouts/workbench-layout.tsx
- apps/desktop/src/components/layouts/auxiliary-pane-layout.tsx
- apps/desktop/src/components/layouts/bottom-dock-layout.tsx

### New code files to create

- apps/desktop/src/types/theme.ts — ThemePreference and ResolvedTheme types.
- apps/desktop/src/stores/theme-store.ts — app-level theme preference state.
- apps/desktop/src/app/providers/theme-provider.tsx — system preference resolution and document class application.
- apps/desktop/src/app/providers/__tests__/theme-provider.test.tsx — theme mode and system preference tests.
- apps/desktop/src/stores/__tests__/theme-store.test.ts — theme store contract tests.
- apps/desktop/src/components/ui/button.stories.tsx — Button states and variants.
- apps/desktop/src/components/ui/input.stories.tsx — Input, Textarea and focus states.
- apps/desktop/src/components/ui/dialog.stories.tsx — Dialog, Alert Dialog and destructive states.
- apps/desktop/src/components/layouts/desktop-shell.stories.tsx — shell, sidebar, workbench, right pane and bottom dock composition.

### Durable documentation to create after implementation

- apps/desktop/docs/visual-design-system-and-asset-reuse.md

## Interfaces

### Theme types

    export type ThemePreference = "light" | "dark" | "system";
    export type ResolvedTheme = "light" | "dark";

### Theme store

    type ThemeStore = {
      readonly preference: ThemePreference;
      readonly setPreference: (preference: ThemePreference) => void;
    };

The store owns only the application client preference. It does not own Agent, thread, feature or business state.

### ThemeProvider

    type ThemeProviderProps = {
      readonly children: React.ReactNode;
    };

ThemeProvider must:

- resolve System through window.matchMedia("(prefers-color-scheme: dark)");
- apply light or dark class to document.documentElement;
- set document.documentElement.style.colorScheme;
- subscribe and unsubscribe to system preference changes only while preference is system;
- avoid importing any feature.

## Execution Order

### Task 1: Create the full Figma baseline and preserve source licensing

**Files / external assets:**
- Source: https://www.figma.com/community/file/1514746685758799870
- Create: OpenDesign Design System Figma file.
- Create or update: OpenDesign Product Design Figma file.
- Documentation source: https://shadcn.obra.studio/credits
- Documentation source: https://shadcn.obra.studio/documentation/how-to-use

- [ ] **Step 1: Duplicate the complete Community Edition file**

In Figma:

1. Duplicate the complete Community Edition file into the OpenDesign-owned workspace.
2. Name the working library OpenDesign Design System.
3. Preserve all source pages, Variables, Styles, Components, Component Sets, Properties, Slots, Auto Layout, Light/Dark modes, icons and documentation.
4. Do not detach the copied baseline components during the duplication step.
5. Record the source URL and copy date in the Library documentation page.

Expected: the copied file contains the full reference baseline, not a hand-selected subset.

- [ ] **Step 2: Add OpenDesign extension pages without changing the baseline**

Add these separate areas/pages:

    OpenDesign Semantic
    OpenDesign Product Components
    OpenDesign Layout Patterns
    OpenDesign Feature Patterns
    OpenDesign Assets
    OpenDesign Documentation
    Changelog

Expected: baseline and OpenDesign-owned content can be diffed independently.

- [ ] **Step 3: Preserve license and third-party source notices**

Keep the Community Edition MIT notice in the copied Library. Add a source note for Lucide icons and their ISC License. Do not include Pro Edition or Pro Blocks.

- [ ] **Step 4: Publish the copied Library and create the consuming product file**

Publish OpenDesign Design System as the shared Library. Configure OpenDesign Product Design to consume the published Library instead of creating duplicate base Variables or Components.

Expected: product screens use Library instances and do not create a parallel primitive system.

- [ ] **Step 5: Record the Library version and visual baseline**

Record:

- Library name and URL;
- source Community file URL;
- copied baseline version/date;
- Light/Dark availability;
- license notices;
- first published Library version.

This information is consumed by the final durable Desktop visual-system document.

### Task 2: Create the OpenDesign Semantic Layer as aliases to the baseline

**Files / external assets:**
- Modify: OpenDesign Design System Figma file, OpenDesign Semantic area.
- Read: copied baseline Variable Collections and Styles.
- Modify later: apps/desktop/src/index.css.

- [ ] **Step 1: Inventory the copied baseline collections**

Record the actual collection names and modes for:

- colors and neutrals;
- chart colors;
- alpha values;
- typography;
- border radii;
- spacing;
- shadows;
- Light and Dark modes.

Do not rename or delete baseline variables in this step.

- [ ] **Step 2: Define semantic aliases**

Create semantic names for the product contract:

    surface.canvas
    surface.panel
    surface.popover
    content.primary
    content.secondary
    content.muted
    content.inverse
    border.default
    border.subtle
    input.default
    action.primary
    action.primaryContent
    status.success
    status.warning
    status.danger
    focus.ring

Initially alias each semantic variable to the matching copied baseline value so the first rendering is visually unchanged from the baseline.

- [ ] **Step 3: Define component-level tokens only where required**

Create component aliases only for stable component semantics that cannot be expressed by the semantic layer, such as:

    button.primary.background
    sidebar.item.selected.background
    composer.input.border
    auxiliaryPane.background

Do not create a component token for every CSS property.

- [ ] **Step 4: Verify the alias graph**

Check that:

- product screens use semantic or component aliases;
- no product component directly depends on a raw primitive unless it is a baseline component implementation;
- Light/Dark modes resolve without duplicating components;
- OpenDesign aliases can be changed without editing every product screen.

### Task 3: Map Figma semantic tokens to the React CSS contract

**Files:**
- Modify: apps/desktop/src/index.css
- Create: apps/desktop/src/types/theme.ts
- Create: apps/desktop/src/stores/theme-store.ts
- Create: apps/desktop/src/app/providers/theme-provider.tsx
- Modify: apps/desktop/src/app/providers/app-providers.tsx
- Create: apps/desktop/src/stores/__tests__/theme-store.test.ts
- Create: apps/desktop/src/app/providers/__tests__/theme-provider.test.tsx

**Interfaces:**
- Consumes: Figma semantic names from Task 2.
- Produces: CSS semantic aliases and a ThemeProvider consumed by the app shell and shared components.

- [ ] **Step 1: Write failing theme-store tests**

Test the exact state contract:

    expect(useThemeStore.getState().preference).toBe("system");
    useThemeStore.getState().setPreference("dark");
    expect(useThemeStore.getState().preference).toBe("dark");

The store must not contain thread, route, sidebar content or feature state.

- [ ] **Step 2: Write failing ThemeProvider tests**

Mock matchMedia and assert:

- light preference applies class light and color-scheme light;
- dark preference applies class dark and color-scheme dark;
- system follows matchMedia;
- the media listener is removed on unmount or preference change;
- the provider renders children unchanged.

- [ ] **Step 3: Run tests to verify failure**

Run:

    cd D:\AI\Opendesign\apps\desktop
    npm test -- src/stores/__tests__/theme-store.test.ts src/app/providers/__tests__/theme-provider.test.tsx

Expected: FAIL because the theme types, store and provider do not exist.

- [ ] **Step 4: Implement the theme store and provider**

Use existing Zustand. Do not add next-themes or another theme package. Apply the resolved mode to document.documentElement and keep the provider independent from feature code.

- [ ] **Step 5: Add semantic CSS aliases**

Keep the existing baseline variables and add semantic aliases with this contract:

    --surface-canvas: var(--background);
    --surface-panel: var(--card);
    --surface-popover: var(--popover);
    --content-primary: var(--foreground);
    --content-muted: var(--muted-foreground);
    --content-inverse: var(--primary-foreground);
    --border-default: var(--border);
    --input-default: var(--input);
    --action-primary: var(--primary);
    --action-primary-content: var(--primary-foreground);
    --status-danger: var(--destructive);
    --focus-ring: var(--ring);

Expose the semantic names through Tailwind v4 theme mappings. The aliases must resolve through the current Light/Dark baseline values rather than hardcoding new page-specific colors.

- [ ] **Step 6: Mount ThemeProvider in AppProviders**

The provider order must keep ChatRuntimeProvider responsible for assistant-ui runtime and ThemeProvider responsible for document theme only. Neither provider may import the other feature’s internal state.

- [ ] **Step 7: Run theme tests and typecheck**

Run:

    npm test -- src/stores/__tests__/theme-store.test.ts src/app/providers/__tests__/theme-provider.test.tsx
    npm run typecheck

Expected: PASS.

- [ ] **Step 8: Commit the token and theme contract**

Run:

    git add apps/desktop/src/index.css apps/desktop/src/types/theme.ts apps/desktop/src/stores/theme-store.ts apps/desktop/src/app/providers/theme-provider.tsx apps/desktop/src/app/providers/app-providers.tsx apps/desktop/src/stores/__tests__ apps/desktop/src/app/providers/__tests__
    git commit -m "feat: add semantic theme token contract"

### Task 4: Align shared UI components with the copied baseline contract

**Files:**
- Modify: apps/desktop/src/components/ui/avatar.tsx
- Modify: apps/desktop/src/components/ui/button.tsx
- Modify: apps/desktop/src/components/ui/collapsible.tsx
- Modify: apps/desktop/src/components/ui/command.tsx
- Modify: apps/desktop/src/components/ui/dialog.tsx
- Modify: apps/desktop/src/components/ui/dropdown-menu.tsx
- Modify: apps/desktop/src/components/ui/input.tsx
- Modify: apps/desktop/src/components/ui/popover.tsx
- Modify: apps/desktop/src/components/ui/scroll-area.tsx
- Modify: apps/desktop/src/components/ui/separator.tsx
- Modify: apps/desktop/src/components/ui/sheet.tsx
- Modify: apps/desktop/src/components/ui/skeleton.tsx
- Modify: apps/desktop/src/components/ui/textarea.tsx
- Modify: apps/desktop/src/components/ui/tooltip.tsx
- Modify: apps/desktop/src/components/ui/__tests__/command.test.tsx
- Modify: apps/desktop/src/components/ui/__tests__/popover.test.tsx

**Interfaces:**
- Consumes: semantic CSS aliases from Task 3 and the copied Figma component properties.
- Produces: React shared components with stable visual variants, states and accessible names.

- [ ] **Step 1: Build a component contract inventory**

For each current UI component, record:

- Figma baseline component name;
- React file;
- supported variant props;
- supported size props;
- supported visual states;
- Light/Dark token dependencies;
- keyboard and accessible-name behavior;
- whether it is currently consumed by a feature.

Do not create a second primitive component for a baseline component that already exists.

- [ ] **Step 2: Write or extend focused component tests**

Cover the components that participate in the DesktopShell first:

- Button: default, secondary, destructive, disabled, focus;
- Dialog: open, close, focus and destructive action;
- Input/Textarea: placeholder, focus, disabled and error;
- Tooltip/Popover/Command: trigger name, open state and keyboard access;
- ScrollArea/Separator: structural rendering and accessible boundaries.

- [ ] **Step 3: Run focused tests before visual changes**

Run:

    npm test -- src/components/ui/__tests__/command.test.tsx src/components/ui/__tests__/popover.test.tsx

Expected: capture current failures separately from new visual contract work.

- [ ] **Step 4: Update component class contracts**

Replace page-specific hardcoded values with semantic Tailwind classes or CSS aliases. Preserve the existing Radix/Base UI behavior and public component exports. Keep visual variants composable and do not encode multiple dimensions into one variant string.

- [ ] **Step 5: Verify states and accessibility**

Run:

    npm test -- src/components/ui
    npm run typecheck

Expected: PASS.

- [ ] **Step 6: Commit the shared UI alignment**

Run:

    git add apps/desktop/src/components/ui/avatar.tsx apps/desktop/src/components/ui/button.tsx apps/desktop/src/components/ui/collapsible.tsx apps/desktop/src/components/ui/command.tsx apps/desktop/src/components/ui/dialog.tsx apps/desktop/src/components/ui/dropdown-menu.tsx apps/desktop/src/components/ui/input.tsx apps/desktop/src/components/ui/popover.tsx apps/desktop/src/components/ui/scroll-area.tsx apps/desktop/src/components/ui/separator.tsx apps/desktop/src/components/ui/sheet.tsx apps/desktop/src/components/ui/skeleton.tsx apps/desktop/src/components/ui/textarea.tsx apps/desktop/src/components/ui/tooltip.tsx apps/desktop/src/components/ui/__tests__/command.test.tsx apps/desktop/src/components/ui/__tests__/popover.test.tsx
    git commit -m "refactor: align shared UI with design-system tokens"

### Task 5: Add Storybook visual reference stories

**Files:**
- Create: apps/desktop/src/components/ui/button.stories.tsx
- Create: apps/desktop/src/components/ui/input.stories.tsx
- Create: apps/desktop/src/components/ui/dialog.stories.tsx
- Create: apps/desktop/src/components/layouts/desktop-shell.stories.tsx

**Interfaces:**
- Consumes: shared components and layouts from the architecture plan.
- Produces: reusable Light/Dark visual reference states for design-to-code review.

- [ ] **Step 1: Create Button, Input and Dialog stories**

Each story must show:

- default;
- hover-ready;
- focus-visible;
- disabled;
- destructive or error state where supported;
- Light and Dark theme wrappers.

Use the existing Storybook React/Vite setup; do not introduce a separate demo application.

- [ ] **Step 2: Create the DesktopShell composition story**

Render:

    <DesktopShell
      titleBar={<TitleBar />}
      sidebar={<PrimarySidebarExample />}
    >
      <WorkbenchLayout
        main={<MainContentExample />}
        auxiliaryPane={<AuxiliaryPaneExample />}
        bottomDock={<BottomDockLayout>Composer example</BottomDockLayout>}
      />
    </DesktopShell>

The story must demonstrate the chosen Codex/Claude-like space model without adding split-view-layout.tsx.

- [ ] **Step 3: Verify Storybook**

Run:

    npm run build-storybook

Expected: PASS and the stories render without feature runtime or backend dependencies.

- [ ] **Step 4: Commit the visual reference stories**

Run:

    git add apps/desktop/src/components/ui/button.stories.tsx apps/desktop/src/components/ui/input.stories.tsx apps/desktop/src/components/ui/dialog.stories.tsx apps/desktop/src/components/layouts/desktop-shell.stories.tsx
    git commit -m "docs: add desktop design-system visual references"

### Task 6: Record asset ownership and perform visual QA

**Files:**
- Read: apps/desktop/src/assets/
- Read: apps/desktop/src/features/
- Modify if assets exist: apps/desktop/src/assets/
- Modify if feature assets exist: apps/desktop/src/features/<feature>/assets/
- Read: OpenDesign Design System Figma file.
- Read: OpenDesign Product Design Figma file.

- [ ] **Step 1: Inventory current runtime assets**

Run:

    Get-ChildItem -LiteralPath apps/desktop/src -Recurse -File | Where-Object { $_.FullName -match "\\assets\\" } | Select-Object -ExpandProperty FullName

Classify each asset as global or feature-private. Do not move a user-owned asset without recording its current importers.

- [ ] **Step 2: Apply asset ownership rules**

Global assets belong in apps/desktop/src/assets/. Feature-private assets belong in apps/desktop/src/features/<feature>/assets/. Remove duplicate copies only after all importers are updated and tests pass.

- [ ] **Step 3: Compare Storybook and Figma states**

Check:

- Light and Dark mode;
- component dimensions and spacing;
- focus rings;
- text truncation and overflow;
- right auxiliary pane open/closed behavior;
- bottom dock injection;
- sidebar collapsed/expanded behavior;
- keyboard target names.

Record mismatches in the implementation commit or durable documentation; do not silently alter Figma baseline values.

- [ ] **Step 4: Run final visual-system validation**

Run:

    cd D:\AI\Opendesign\apps\desktop
    npm run typecheck
    npm run lint
    npm test
    npm run build
    npm run build-storybook

Expected: all commands pass.

### Task 7: Create the durable Desktop visual-system document

**Files:**
- Create: apps/desktop/docs/visual-design-system-and-asset-reuse.md
- Read: docs/superpowers/specs/2026-08-07-desktop-visual-design-system-and-asset-reuse-design.md
- Read: OpenDesign Design System Figma file and its Changelog.
- Read: OpenDesign Product Design Figma file.

- [ ] **Step 1: Copy the approved visual-system contract into the durable Desktop docs**

The durable document must preserve:

- complete Community Edition baseline-copy rule;
- Baseline, Semantic Layer and Product Components separation;
- exact Token hierarchy and Light/Dark/System behavior;
- Figma-to-React component contract;
- asset ownership rules;
- Library publishing and product-file consumption;
- licensing and third-party asset notices;
- the actual OpenDesign Library URL/version;
- the actual implemented React component scope.

- [ ] **Step 2: Add implementation evidence**

Record:

- Figma Library source and published version;
- token mapping implemented in index.css;
- ThemeProvider and store paths;
- Storybook stories;
- tests, typecheck, lint, build and build-storybook results;
- assets that were actually moved or added.

Do not claim the complete Figma catalog is implemented in React if only product-used components were implemented.

- [ ] **Step 3: Verify the durable document**

Run:

    git diff --check -- apps/desktop/docs/visual-design-system-and-asset-reuse.md
    Select-String -Path apps/desktop/docs/visual-design-system-and-asset-reuse.md -Pattern "TODO|TBD|2026-08-03-opendesign-desktop-figma-redesign-design"

Expected: no placeholders and no dependency on the rejected old Figma spec.

- [ ] **Step 4: Commit the durable visual-system document**

Run:

    git add apps/desktop/docs/visual-design-system-and-asset-reuse.md
    git commit -m "docs: publish desktop visual design system"

## Final Verification

Run from D:\AI\Opendesign\apps\desktop:

    npm run typecheck
    npm run lint
    npm test
    npm run build
    npm run build-storybook

Expected: all commands pass, the Figma Library is published and the two durable Desktop docs accurately describe only delivered behavior.

## Inline Execution Record — 2026-08-07

- [x] Task 1 baseline discovery and OpenDesign Figma extension pages completed in the supplied working file. The six OpenDesign pages and source/license note were added without changing the copied baseline.
- [x] Task 2 `OpenDesign Semantic` Figma collection created with Light/Dark modes and 16 validated aliases to baseline variables.
- [x] Task 3 React semantic CSS contract, Geist font loading, Zustand theme store, ThemeProvider and tests completed.
- [x] Task 4 product-used shared UI/layout alignment completed. Existing Base UI behavior and accessibility contracts were preserved.
- [x] Task 5 Button, Input/Textarea, Dialog and Desktop Shell Light/Dark Storybook references completed.
- [x] Task 6 asset inventory completed; no runtime assets currently exist that require relocation or deduplication.
- [x] Task 7 durable Desktop visual-system document created at `apps/desktop/docs/visual-design-system-and-asset-reuse.md`.

External Figma publication and creation of a separate Product Design file were not represented as completed: the supplied connector does not expose publishing for the current account/seat, and no Product Design file was supplied. The verified working Figma file remains the source recorded by the durable Desktop document.

Repository-wide lint has five unrelated pre-existing errors in assistant-ui files; typecheck, full tests, production build, Storybook build and changed-file lint passed.
