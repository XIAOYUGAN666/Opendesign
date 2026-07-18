# Desktop Font Preferences Design

Owner: OpenDesign Team  
Status: Approved design; pending written review  
Date: 2026-07-18  
Scope: `apps/desktop-host` appearance settings and renderer typography

## 1. Goal

Add two persistent font selectors to the Desktop Host appearance page:

- UI font: Follow system, Noto Sans SC, Microsoft YaHei UI, DengXian.
- Code font: Follow system, Cascadia Mono, Consolas, JetBrains Mono.

Selections apply immediately across the renderer and survive application restarts. Noto Sans SC and JetBrains Mono ship with the application so their corresponding choices behave consistently on every installation.

## 2. Product and architecture fit

Font preferences are local Desktop Host presentation state. They do not enter LangGraph runtime context, messages, checkpoints, MCP configuration, Tauri lifecycle state, or Agent Server state.

The implementation remains inside `apps/desktop-host`:

- React renders the selectors and owns the in-process preference context.
- Browser local storage persists the two preferences on the current device.
- Document attributes and CSS variables apply typography to the renderer.
- Bundled font assets are resolved by Vite and packaged with the Tauri application.

No Tauri command or backend change is required.

## 3. Approved interaction

The appearance page keeps the existing theme cards. A new “字体” section appears below them as two compact rows matching the supplied reference:

1. “UI 字体” on the left and a right-aligned dropdown.
2. “代码字体” on the left and a right-aligned dropdown.

Each dropdown uses a styled native HTML `select` and:

- exposes a visible label and native keyboard interaction;
- shows the selected option in the closed control;
- applies a selection immediately without closing the settings page;
- uses a compact rounded trigger consistent with the existing card styling;
- remains usable at the existing responsive settings width.

The selector options and persisted values are fixed:

| Preference | Visible label | Stored value |
|---|---|---|
| UI | 跟随系统 | `system` |
| UI | Noto Sans SC | `noto-sans-sc` |
| UI | 微软雅黑 UI | `microsoft-yahei-ui` |
| UI | 等线 | `dengxian` |
| Code | 跟随系统 | `system` |
| Code | Cascadia Mono | `cascadia-mono` |
| Code | Consolas | `consolas` |
| Code | JetBrains Mono | `jetbrains-mono` |

## 4. State and persistence design

A dedicated font preference module is preferred over extending `ThemeProvider` or letting `SettingsView` manipulate global state directly.

The module exposes:

- `UiFontPreference` and `CodeFontPreference` string unions;
- parsers that accept only the approved stored values;
- read/write helpers for `opendesign.uiFont` and `opendesign.codeFont`;
- DOM application helpers;
- `initializeFonts()` for pre-React startup;
- `FontProvider` and `useFonts()` for React consumers.

`FontProvider` keeps the two selected values in React state. Its setters update state, apply the corresponding document attribute, and attempt to persist the value. Storage failure does not prevent the current-session selection from working.

`initializeFonts()` runs beside `initializeTheme()` before React renders. It reads both stored values and applies these attributes to `document.documentElement`:

- `data-ui-font="<stored value>"`
- `data-code-font="<stored value>"`

Missing, unknown, or unreadable stored values resolve to `system`.

## 5. Typography application

Global CSS defines two semantic variables:

- `--font-ui`
- `--font-code`

The document attributes select the stacks:

| Value | CSS stack |
|---|---|
| UI `system` | `ui-sans-serif, system-ui, sans-serif` plus existing emoji fallbacks |
| UI `noto-sans-sc` | `"Noto Sans SC Variable", "Microsoft YaHei UI", sans-serif` |
| UI `microsoft-yahei-ui` | `"Microsoft YaHei UI", "Microsoft YaHei", sans-serif` |
| UI `dengxian` | `DengXian, "Microsoft YaHei UI", sans-serif` |
| Code `system` | `ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace` |
| Code `cascadia-mono` | `"Cascadia Mono", Consolas, monospace` |
| Code `consolas` | `Consolas, "Cascadia Mono", monospace` |
| Code `jetbrains-mono` | `"JetBrains Mono Variable", "Cascadia Mono", Consolas, monospace` |

The UI variable applies to normal renderer text. The code variable becomes Tailwind’s `font-mono` family and also covers semantic `code`, `kbd`, `samp`, and `pre` elements. Existing explicit `font-mono` usages therefore follow the code preference without component-by-component edits.

If Cascadia Mono, Consolas, Microsoft YaHei UI, or DengXian is absent on a machine, the CSS stack falls through to its safe system fallback. The stored selection remains unchanged. Bundled Noto Sans SC and JetBrains Mono do not depend on system installation.

## 6. Font assets

Use the variable Fontsource packages:

- `@fontsource-variable/noto-sans-sc`
- `@fontsource-variable/jetbrains-mono`

Both packages use the SIL Open Font License 1.1. Their CSS and WOFF2 assets are bundled locally by Vite; the desktop application must not fetch runtime fonts from a CDN.

Only the two approved bundled families are added. Cascadia Mono, Consolas, Microsoft YaHei UI, and DengXian remain system-font choices with explicit fallbacks.

## 7. Error and edge behavior

- Invalid stored values resolve to `system`.
- A local-storage read exception initializes the affected preference as `system`.
- A local-storage write exception leaves the current-session selection applied but does not claim persistence succeeded.
- Missing system fonts fall through the declared CSS stack.
- Font changes do not modify theme mode or respond to theme media-query changes.
- Theme changes do not reset either font preference.
- Code-font changes do not alter normal UI text, and UI-font changes do not override monospace content.

## 8. Verification strategy

Tests cover:

1. Exact parsing of the four UI and four code preference values.
2. Safe fallback for invalid values and storage exceptions.
3. Reading and writing the two fixed local-storage keys.
4. Applying both data attributes to the document root.
5. Pre-React initialization from stored preferences.
6. Provider restoration, immediate updates, and persistence.
7. Appearance-page dropdown labels, exact option counts, current values, and user selection.
8. CSS wiring for UI, semantic code elements, and Tailwind `font-mono` content.
9. Desktop Host unit tests and production build.

The implementation must preserve all unrelated dirty-worktree changes and update the graph with `graphify update .` after code changes.

## 9. Non-goals

- No arbitrary font-name text input.
- No operating-system font enumeration.
- No font-size, line-height, weight, ligature, or letter-spacing settings.
- No per-thread, per-message, or per-connector font preferences.
- No Tauri, Agent Server, LangGraph, MCP, or model-runtime changes.

## 10. Acceptance criteria

- The appearance page contains exactly one UI-font dropdown and one code-font dropdown.
- Each dropdown contains exactly the four approved options.
- A selection visibly applies without reload and remains after remount/restart.
- Noto Sans SC and JetBrains Mono render without requiring system installation or network access.
- Normal interface text and monospace/code text can be changed independently.
- Invalid persisted values and storage failures do not break application startup.
- `npm test` and `npm run build` pass in `apps/desktop-host`.
