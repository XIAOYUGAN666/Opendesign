# Desktop Visual Design System & Design Asset Reuse

## 1. 当前基线

OpenDesign Desktop 使用用户提供的 Obra shadcn/ui Community Edition 文件作为初始视觉模板：

- Community source: [Obra shadcn/ui kit Community Edition](https://www.figma.com/community/file/1514746685758799870)
- Working Figma file: [Obra shadcn/ui kit Community Edition 1.6.0](https://www.figma.com/design/oTLnpYHCMI4rNOUz8BU1Qp/Obra-shadcn-ui-kit-community-edition--1.6.0---Community-?m=auto&t=DJ3cav3XmTTBNAZM-6)
- Figma file key: `oTLnpYHCMI4rNOUz8BU1Qp`
- Baseline copy date: `2026-08-07`

该文件已确认是完整 Duplicate，而不是缩略图：包含 66 个页面、Colors、Typography、Shadows、Button、Sidebar、Dialog、Sheet、Tabs 等页面，以及本地 Variables、Styles、Components、Variants、Properties 和 Light/Dark 模式。

Figma 中已新增并与 Copied Baseline 分离的 OpenDesign 页面：

| 页面 | Figma node ID |
|---|---|
| OpenDesign Semantic | `3008:2` |
| OpenDesign Product Components | `3008:3` |
| OpenDesign Layout Patterns | `3008:4` |
| OpenDesign Feature Patterns | `3008:5` |
| OpenDesign Assets | `3008:6` |
| OpenDesign Documentation | `3008:7` |

Baseline 页面、组件和原始变量未被改写。Documentation 页面保留了来源、复制日期、Community Edition MIT 声明、Lucide ISC 声明，以及不包含 Pro Edition/Pro Blocks 的范围说明。

## 2. 设计系统层级

```text
Obra Copied Baseline
        ↓ alias
OpenDesign Semantic Layer
        ↓ contract
OpenDesign Product Components
        ↓ composition
Desktop React Features and Routes
```

Baseline 保留完整的 Community Edition 资产。OpenDesign Semantic 是未来品牌化的入口；产品页面和大多数组件不直接依赖 raw primitive。产品组件可以组合 Baseline UI，但不复制 Button、Input、Dialog、Tooltip 等基础组件。

当前 Figma Semantic Collection：

- Collection: `OpenDesign Semantic`
- Modes: `Light`, `Dark`
- Variables: 16
- 所有变量均是 Baseline Alias
- 所有变量均有精确作用域和 `WEB` code syntax
- Alias 验证结果：0 个断链、0 个非 Alias 模式值

## 3. Token 与 React CSS 契约

`apps/desktop/src/index.css` 保留现有 shadcn-compatible 基础变量，并增加 OpenDesign 语义别名。React 通过 CSS Variables 消费这些别名，不在页面内创建局部颜色系统。

| Figma Semantic | CSS Variable | Baseline 映射 |
|---|---|---|
| `surface/canvas` | `--surface-canvas` | `general/background` |
| `surface/panel` | `--surface-panel` | `card/card` |
| `surface/popover` | `--surface-popover` | `popover/popover` |
| `content/primary` | `--content-primary` | `general/foreground` |
| `content/secondary` | `--content-secondary` | `general/secondary foreground` |
| `content/muted` | `--content-muted` | `general/muted foreground` |
| `content/inverse` | `--content-inverse` | `general/primary foreground` |
| `border/default` | `--border-default` | `general/border` |
| `border/subtle` | `--border-subtle` | `general/border` |
| `input/default` | `--input-default` | `general/input` |
| `action/primary` | `--action-primary` | `general/primary` |
| `action/primary-content` | `--action-primary-content` | `general/primary foreground` |
| `status/success` | `--status-success` | `green/600` |
| `status/warning` | `--status-warning` | `amber/600` |
| `status/danger` | `--status-danger` | `general/destructive` |
| `focus/ring` | `--focus-ring` | `focus/ring` |

Semantic aliases are exposed through Tailwind v4 mappings such as `bg-surface-canvas`, `bg-surface-panel`, `text-content-primary`, `border-border-default` and `ring-focus-ring`.

Figma typography uses Geist and Geist Mono. React now bundles `@fontsource-variable/geist` and `@fontsource-variable/geist-mono`, while retaining the existing CJK and fallback fonts.

## 4. Theme runtime

Theme runtime files:

- `apps/desktop/src/types/theme.ts`
- `apps/desktop/src/stores/theme-store.ts`
- `apps/desktop/src/app/providers/theme-provider.tsx`
- `apps/desktop/src/app/providers/app-providers.tsx`

The store owns only `light | dark | system`. `ThemeProvider` resolves System with `prefers-color-scheme`, applies the `light`/`dark` class and `color-scheme` to the document root, and removes the media listener when it is no longer needed. In non-browser test environments without `matchMedia`, it falls back to Light without changing the Desktop runtime contract.

Light and Dark share the same React component API. System is a runtime selection mode, not a third visual component set.

## 5. Figma ↔ React component contract

| Figma concept | React contract |
|---|---|
| Component | React shared component |
| Component Property | typed React prop |
| Variant property | independent variant prop |
| Instance Swap / Slot | `children` or an explicit slot prop |
| Visual state | visual state class or prop |
| Prototype interaction | React interaction and runtime behavior |

Figma remains the visual source of truth. React remains the source of truth for behavior, TypeScript types, accessibility, keyboard interaction and assistant runtime state. Running, approval, failure and thread state are feature/runtime state, not design-system state.

React implementation currently covers product-used primitives and layouts rather than the entire Figma catalog:

- Semantic styles are consumed by Desktop Shell, Title Bar, primary sidebar, workbench, auxiliary pane, bottom dock, Button, Input and Textarea.
- Existing shadcn/Base UI primitives retain their behavior and accessible APIs.
- Storybook references were added for Button, Input/Textarea, Dialog and Desktop Shell in Light and Dark variants.
- Figma has the complete catalog available for future product-driven implementation.

## 6. Desktop layout asset composition

The shared layout model is implemented in `apps/desktop/src/components/layouts/`:

- `desktop-shell.tsx`: application frame and global surface.
- `title-bar.tsx`: Windows title/drag/control region.
- `primary-sidebar-layout.tsx`: width, collapse, scrolling and navigation shell; no business list.
- `workbench-layout.tsx`: header, main workbench, optional right pane and bottom dock relationship.
- `auxiliary-pane-layout.tsx`: one optional right-side surface for inspector, artifact preview or review context.
- `bottom-dock-layout.tsx`: bottom injection surface for Chat Composer and future docked tools.

There is intentionally no generic `split-view-layout.tsx`, `overlay-layer.tsx` or `status-bar-layout.tsx` in the initial system. The right-side behavior is represented by the explicit Auxiliary Pane model used by Codex/Claude-like workspaces.

## 7. Asset ownership

The current Desktop source tree contains no runtime `assets/` directory and no feature-private asset files. Therefore no asset was moved or duplicated during this implementation.

Future ownership rules:

- Global logos, fonts, shared icons and shared illustrations belong in `apps/desktop/src/assets/`.
- Chat, MCP Manager and Settings-only assets belong in `apps/desktop/src/features/<feature>/assets/`.
- Figma screenshots, prototype exports and documentation images do not enter runtime asset folders.
- A shared asset has one code owner and one traceable Figma asset identity.

## 8. Maintenance workflow

```text
Figma baseline or semantic change
        ↓
Token/component contract review
        ↓
Update Figma Library source
        ↓
Update CSS aliases or React props
        ↓
Storybook visual review
        ↓
Accessibility and runtime tests
```

Brand changes should primarily modify `OpenDesign Semantic` aliases and their CSS mappings. Baseline updates must be reviewed separately and must not overwrite OpenDesign pages or product components.

The supplied Figma connector can edit and inspect the working file, but the current account/seat cannot verify or perform Library publishing through Code Connect, and no separate Product Design file was supplied in this session. The working Figma URL above is therefore the verified design-system source; publication and product-file consumption remain an explicit Figma workspace operation.

## 9. Verification evidence

Successful checks after the implementation:

- `npm run typecheck`
- `npm test` — 25 test files, 64 tests passed
- `npm run build`
- `npm run build-storybook`
- ESLint over all changed Desktop Frontend files — no errors
- Figma semantic alias validation — 16 variables, two modes, 0 broken aliases

The repository-wide `npm run lint` still reports five pre-existing errors in assistant-ui files (`mermaid-diagram.test.tsx`, `sources.test.tsx`, `file.tsx`, `sources.tsx`) and existing Fast Refresh warnings. Those unrelated diagnostics were not changed as part of the visual-system implementation.
