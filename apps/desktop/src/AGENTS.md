# Desktop Frontend 作用域说明

适用于 `apps/desktop/src/**`。修改目录、路由或组件前阅读 [Frontend 工程规范](../docs/frontend-engineering.md)、[Desktop 架构](../docs/architecture.md) 和 [Design System](../docs/design-system.md)。

## 所有权与目录

- `app/` 是 routing-only：`layout.tsx`、`globals.css`、`(chat)` Route Group、`(conversation)` segment、`@artifact` Parallel Route、`page.tsx` 与就近 `__tests__/`。
- `components/app-title-bar.tsx` 放全局标题栏 UI；`components/MyAssistant.tsx` 放唯一的 assistant-ui LangGraph runtime/provider 与 Thread composition；`components/api-server-provider.tsx` 放 Workspace/Knowledge 共用的唯一 API lifecycle context；`lib/desktop/window.ts` 放 Tauri 窗口能力适配层；`components/app-sidebar.tsx` 放 shadcn 主侧边栏；`components/chat/**` 与 `components/knowledge/**` 分别放聊天和知识库 route 的产品组件。
- `components/MyAssistant.tsx` 导出 Root Layout 使用的 `MyAssistantProvider`、对话页使用的 `MyAssistant` 以及同一 provider 下的窄状态 hooks；`components/assistant-ui/elements/` 与 `components/ui/` 保留官方 registry 文件及文件名。
- `hooks/` 放官方 hooks、Agent/API lifecycle、Workspace 与 Knowledge server-authoritative hooks；`lib/api-server/` 放 Workspace/Knowledge 的 runtime-validated public clients；`lib/agent-server/` 放 typed lifecycle 与 Thread adapter；`lib/workspaces/` 放 Workspace selection/send gate；`lib/desktop/` 放跨组件复用的窄 Desktop/Tauri 能力适配器。
- `public/` 不属于 `src/`，位于 `apps/desktop/public/`，只接收用户真实静态资源。

依赖方向是 `app → components/hooks/lib`：路由可以组合外部 owner；外部 owner 不得 import `@/app`，聊天 conversation 与 artifact 组件互不依赖。不要创建额外的 route abstraction、第二个 runtime/provider 文件或集中式 unit-test tree；共享 provider 只由 `MyAssistant.tsx` 拥有。

## App Router 规则

- `src/app/layout.tsx` 是唯一 Root Layout，并声明 `html`、`body`、metadata、global CSS、`ThemeProvider` 与全局 Desktop shell。
- `src/app/(chat)/layout.tsx` 直接接收隐式 `children` 和 `@artifact` named slot，用 shadcn Resizable 组成两个并列区域。
- `src/app/(knowledge)/knowledge/page.tsx` 形成静态 `/knowledge`，只用经校验的 `?base=<uuid>` 恢复选择；不得创建动态 segment、第二 assistant runtime 或第二 API lifecycle owner。
- `(conversation)/layout.tsx` 与 `@artifact/layout.tsx` 只负责各自区域的 header/viewport；两个 page 分别拥有 `/` 的对话页面和产物占位页面。
- 默认使用 Server Component；hooks、browser/Tauri API、`next-themes` 或 assistant-ui runtime 的最小文件才使用 `"use client"`。
- 保持 Next static export；不使用依赖 Node server 的服务器文件约定。

## Runtime 与安全

- `next-themes` 是唯一主题状态 owner，支持 Light/Dark/System；不要恢复自研 theme store。
- assistant-ui 使用官方 registry Elements、单一 `useStreamRuntime`、`AssistantRuntimeProvider` 与 LangGraph thread-list adapter，不复制 message/stream protocol。
- Agent Server 在 Tauri application setup 时启动并由 Tauri process lifetime 持有；`use-agent-server-lifecycle.ts` 只通过 `lib/agent-server` typed client 订阅/查询状态并提交显式 retry。Frontend 不在 mount/refresh 时启动或监督 process、不复制 thread/checkpoint，也不调用 raw Tauri command。
- 所有外部 response/event 做 runtime validation；错误只向用户暴露安全的 owner/category/message，不泄露 secret、credential、raw command、environment 或控制 token。
- Knowledge Frontend 只呈现 public catalog/job 并提交 picker/URL/confirm/retry/delete 意图；不得获得 raw path、provider body、artifact key、Qdrant client/credential 或复制权威 ingestion state。Tauri 2.11.2 的原生 drag event 会暴露路径，因此 Phase 1 禁止 drag/drop。

## 文件与验证

- 测试就近放在对应目录的 `__tests__/`；assistant-ui/shadcn 官方生成文件不能为旧测试手工改写。
- 组件和运行行为变更后，在 `apps/desktop` 执行：

```powershell
pnpm run typecheck
pnpm test
pnpm run lint
pnpm run format:check
pnpm run build
pnpm run test:e2e
```

只以实际命令输出报告通过或限制。

# Concise rules for building accessible, fast, delightful UIs. Use MUST/SHOULD/NEVER to guide decisions.

## Interactions

### Keyboard

- MUST: Full keyboard support per [WAI-ARIA APG](https://www.w3.org/WAI/ARIA/apg/patterns/)
- MUST: Visible, unobscured focus rings (`:focus-visible`; group with `:focus-within`); sticky/fixed elements never cover focus
- MUST: Manage focus (trap, move, return) per APG patterns
- NEVER: `outline: none` without visible focus replacement

### Targets & Input

- MUST: Hit target ≥24px (mobile ≥44px); if visual <24px, expand hit area
- MUST: Mobile `<input>` font-size ≥16px to prevent iOS zoom
- NEVER: Disable browser zoom (`user-scalable=no`, `maximum-scale=1`)
- MUST: `touch-action: manipulation` to prevent double-tap zoom
- SHOULD: Set `-webkit-tap-highlight-color` to match design

### Forms

- MUST: Hydration-safe inputs (no lost focus/value)
- NEVER: Block paste in `<input>`/`<textarea>`
- MUST: Loading buttons show spinner and keep original label
- MUST: Enter submits focused input; in `<textarea>`, ⌘/Ctrl+Enter submits
- MUST: Keep submit enabled until request starts; then disable with spinner
- MUST: Accept free text, validate after—don't block typing
- MUST: Allow incomplete form submission to surface validation
- MUST: Errors inline next to fields; on submit, focus first error
- MUST: `autocomplete` + meaningful `name`; correct `type` and `inputmode`
- SHOULD: Disable spellcheck for emails/codes/usernames
- SHOULD: Placeholders end with `…` and show example pattern
- MUST: Warn on unsaved changes before navigation
- MUST: Compatible with password managers & 2FA; allow pasting codes
- MUST: Trim values to handle text expansion trailing spaces
- MUST: No dead zones on checkboxes/radios; label+control share one hit target

### State & Navigation

- MUST: URL reflects state (deep-link filters/tabs/pagination/expanded panels)
- MUST: Back/Forward restores scroll position
- MUST: Links use `<a>`/`<Link>` for navigation (support Cmd/Ctrl/middle-click)
- NEVER: Use `<div onClick>` for navigation

### Feedback

- SHOULD: Optimistic UI; reconcile on response; on failure rollback or offer Undo
- MUST: Confirm destructive actions or provide Undo window
- MUST: Use polite `aria-live` for toasts/inline validation
- SHOULD: Ellipsis (`…`) for options opening follow-ups ("Rename…") and loading states ("Loading…")

### Touch & Drag

- MUST: Generous targets, clear affordances; avoid finicky interactions
- MUST: Delay first tooltip; subsequent peers instant
- MUST: `overscroll-behavior: contain` in modals/drawers
- MUST: During drag, disable text selection and set `inert` on dragged elements
- MUST: Drag/swipe/pinch/path gestures have a tap/click and keyboard alternative unless essential
- MUST: If it looks clickable, it must be clickable

### Autofocus

- SHOULD: Autofocus on desktop with single primary input; rarely on mobile

## Animation

- MUST: Honor `prefers-reduced-motion` (provide reduced variant or disable)
- SHOULD: Prefer CSS > Web Animations API > JS libraries
- MUST: Animate compositor-friendly props (`transform`, `opacity`) only
- NEVER: Animate layout props (`top`, `left`, `width`, `height`)
- NEVER: `transition: all`—list properties explicitly
- SHOULD: Animate only to clarify cause/effect or add deliberate delight
- SHOULD: Choose easing to match the change (size/distance/trigger)
- MUST: Animations interruptible and input-driven; autoplay only for muted, non-essential loops
- MUST: Autoplay motion >5s alongside other content has pause, stop, or hide controls
- MUST: Correct `transform-origin` (motion starts where it "physically" should)
- MUST: SVG transforms on `<g>` wrapper with `transform-box: fill-box`

## Layout

- SHOULD: Optical alignment; adjust ±1px when perception beats geometry
- MUST: Deliberate alignment to grid/baseline/edges—no accidental placement
- SHOULD: Balance icon/text lockups (weight/size/spacing/color)
- MUST: Verify mobile, laptop, ultra-wide (simulate ultra-wide at 50% zoom)
- MUST: Respect safe areas (`env(safe-area-inset-*)`)
- MUST: Avoid unwanted scrollbars; fix overflows
- SHOULD: Flex/grid over JS measurement for layout

## Content & Accessibility

- SHOULD: Inline help first; tooltips last resort
- MUST: Skeletons mirror final content to avoid layout shift
- MUST: `<title>` matches current context
- MUST: No dead ends; always offer next step/recovery
- MUST: Design empty/sparse/dense/error states
- SHOULD: Curly quotes (“ ”); avoid widows/orphans (`text-wrap: balance`)
- MUST: `font-variant-numeric: tabular-nums` for number comparisons
- MUST: Redundant status cues (not color-only); icons have text labels
- MUST: Accessible names exist even when visuals omit labels
- MUST: Use `…` character (not `...`)
- MUST: `scroll-margin-top` on headings; "Skip to content" link; hierarchical `<h1>`–`<h6>`
- MUST: Resilient to user-generated content (short/avg/very long)
- MUST: Locale-aware dates/times/numbers (`Intl.DateTimeFormat`, `Intl.NumberFormat`)
- SHOULD: `translate="no"` on brand names, code tokens, & identifiers to prevent garbled auto-translation
- MUST: Accurate `aria-label`; decorative elements `aria-hidden`
- MUST: Icon-only buttons have descriptive `aria-label`
- MUST: Prefer native semantics (`button`, `a`, `label`, `table`) before ARIA
- MUST: Media has captions/transcripts/descriptions as applicable; controls are keyboard-operable; decorative media hidden from assistive tech
- MUST: Non-breaking spaces: `10&nbsp;MB`, `⌘&nbsp;K`, brand names

## Content Handling

- MUST: Text containers handle long content (`truncate`, `line-clamp-*`, `break-words`)
- MUST: Flex children need `min-w-0` to allow truncation
- MUST: Handle empty states—no broken UI for empty strings/arrays

## Performance

- SHOULD: Test iOS Low Power Mode and macOS Safari
- MUST: Measure reliably (disable extensions that skew runtime)
- MUST: Track and minimize re-renders (React DevTools/React Scan)
- MUST: Profile with CPU/network throttling
- MUST: Batch layout reads/writes; avoid reflows/repaints
- MUST: Mutations (`POST`/`PATCH`/`DELETE`) target <500ms
- SHOULD: Prefer uncontrolled inputs; controlled inputs cheap per keystroke
- MUST: Virtualize large lists (>50 items)
- MUST: Preload above-fold images; lazy-load the rest
- MUST: Prevent CLS (explicit image dimensions)
- SHOULD: `<link rel="preconnect">` for CDN domains
- SHOULD: Critical fonts: `<link rel="preload" as="font">` with `font-display: swap`
- SHOULD: `<video autoplay muted loop playsinline>` over animated GIF; provide still/reduced-motion alternative
- SHOULD: Short non-essential loops include a Safari H.264 MP4 `<picture>` source, `prefers-reduced-motion` media condition, and still fallback

## Dark Mode & Theming

- MUST: `color-scheme: dark` on `<html>` for dark themes
- SHOULD: `<meta name="theme-color">` matches page background
- MUST: Native `<select>`: explicit `background-color` and `color` (Windows fix)

## Hydration

- MUST: Inputs with `value` need `onChange` (or use `defaultValue`)
- SHOULD: Guard date/time rendering against hydration mismatch

## Design

- SHOULD: Layered shadows (ambient + direct)
- SHOULD: Crisp edges via semi-transparent borders + shadows
- SHOULD: Nested radii: child ≤ parent; concentric
- SHOULD: Hue consistency: tint borders/shadows/text toward bg hue
- MUST: Accessible charts (color-blind-friendly palettes)
- MUST: Meet contrast—prefer [APCA](https://apcacontrast.com/) over WCAG 2
- MUST: Increase contrast on `:hover`/`:active`/`:focus`
- SHOULD: Match browser UI to bg
- SHOULD: Avoid dark color gradient banding (use background images when needed)
