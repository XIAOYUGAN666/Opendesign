# Desktop Design System

Last verified: 2026-08-28

This document records the design-system contract implemented in Desktop source. It intentionally avoids external design-file state and future asset promises; code, CSS, tests, and Storybook are the current evidence.

## Sources of truth

| Concern | Implemented source |
| --- | --- |
| Theme preference type | `src/types/theme.ts` |
| Theme state | `src/stores/theme-store.ts` |
| DOM theme application | `src/app/providers/theme-provider.tsx` |
| Color, radius, and font tokens | `src/index.css` |
| Shared primitives | `src/components/ui/` |
| Assistant rendering components | `src/components/assistant-ui/` |
| Desktop spatial components | `src/components/layouts/` |
| Component examples | co-located `*.stories.tsx` files loaded by `.storybook/main.ts` |

## Enforced theme contract

The `ThemePreference` contract is `light | dark | system`; resolved DOM themes are `light | dark`. The Zustand store defaults to `system` and exposes `setPreference`. `ThemeProvider` resolves the system preference through `prefers-color-scheme`, toggles the root `light`/`dark` classes, and sets `color-scheme`. It listens for operating-system changes only while `system` is selected.

This preference is currently in-memory only. Persistence, settings UI, synchronization across windows, and operating-system theme commands are not implemented.

## Enforced tokens

`src/index.css` is the runtime token source. Base light/dark variables use OKLCH values and expose Tailwind v4 names through `@theme inline`. Product code may use the base mappings such as `bg-background`, `text-foreground`, `border-border`, and `ring-ring` or the existing OpenDesign semantic aliases:

| Semantic purpose | CSS variable | Tailwind mapping |
| --- | --- | --- |
| Canvas, panel, popover | `--surface-canvas`, `--surface-panel`, `--surface-popover` | `bg-surface-canvas`, `bg-surface-panel`, `bg-surface-popover` |
| Primary, secondary, muted, inverse content | `--content-*` | `text-content-*` |
| Default and subtle borders | `--border-default`, `--border-subtle` | `border-border-default`, `border-border-subtle` |
| Default input | `--input-default` | `border-input-default` or other Tailwind color utilities |
| Primary action and content | `--action-primary`, `--action-primary-content` | `bg-action-primary`, `text-action-primary-content` |
| Success, warning, danger | `--status-success`, `--status-warning`, `--status-danger` | `text-status-*`, `bg-status-*`, or `border-status-*` |
| Focus | `--focus-ring` | `ring-focus-ring` |

The enforced radius scale derives `sm`, `md`, `lg`, and `xl` from `--radius`. The enforced font stacks are Geist plus Noto Sans SC for sans-serif and Geist Mono plus JetBrains Mono for monospace. `main.tsx` also imports the CJK and JetBrains packages; `index.css` imports the Geist packages.

Tokens are enforced only where components consume these variables or generated utilities. A semantic alias existing in CSS does not prove that every component or state uses it consistently.

## Component layers

- `components/ui/` contains reusable primitives. Most interactive primitives wrap Base UI and preserve its accessibility/keyboard behavior; Button variants use class-variance-authority. These components may depend on stable shared utilities but must not read Chat or Agent state.
- `components/assistant-ui/` renders thread lists, messages, Markdown, code, files, images, sources, reasoning, tools, approvals, and composer-related elements using assistant-ui primitives.
- `components/layouts/` defines Desktop space: `DesktopShell`, `TitleBar`, `PrimarySidebarLayout`, `WorkbenchLayout`, `AuxiliaryPaneLayout`, and `BottomDockLayout`. Layouts accept content through props/children and do not own feature data.
- `features/` owns feature-specific composition. Current chat components choose which shared primitives and layouts appear; they do not redefine the primitive library.

Keep semantic styling in tokens and shared variants. Keep runtime behavior, loading, approval, failure, and thread state in the owning feature or assistant runtime rather than encoding them as global design-system state.

## Storybook evidence

Storybook discovers `src/**/*.stories.ts` and `src/**/*.stories.tsx`, loads `src/index.css`, and has no addons configured. Current stories cover:

- Button, Input/Textarea, and Dialog in explicit light and dark examples.
- DesktopShell composition in light and dark examples.
- assistant-ui Thread and ThreadList rendering scenarios.

Run Storybook with `npm run storybook` and produce a static build with `npm run build-storybook`. Storybook is a component inspection surface; there is no configured visual-regression service or published design-system site.

## Assets

There is no `src/assets/` or feature-private runtime asset directory in the current tree. Fonts come from npm packages, and icons come primarily from `lucide-react` plus the current assistant logo components. Do not cite a design export, screenshot, or external library as a runtime asset until it is present in the repository and consumed by code.

If assets are added, place application-wide assets in `src/assets/` and feature-only assets under the owning `features/<feature>/assets/`. Avoid duplicate checked-in exports and document any licensing or generation source that affects redistribution.

## Visual recommendations (not enforced)

The following are review guidance, not guaranteed code behavior:

- Prefer semantic surface/content/status tokens over new page-local color systems.
- Preserve clear hierarchy among the sidebar, central workbench, auxiliary pane, and bottom dock.
- Keep focus, hover, selected, disabled, running, approval, success, warning, and error states distinguishable without relying on color alone.
- Check both light and dark themes, keyboard operation, visible focus, text scaling, narrow-window behavior, and long/streaming content.
- Add or update a co-located story when a reusable primitive or layout gains a meaningful visual state.

Treat a recommendation as enforced only after code, types, linting/tests, or another automated check makes it verifiable.

## Verification

For changes to tokens, theme runtime, or components, run at least:

```powershell
cd apps\desktop
npm run typecheck
npm test
npm run build-storybook
```

Use the broader [Desktop verification commands](README.md#verify) when the change can affect application composition or Tauri behavior.
