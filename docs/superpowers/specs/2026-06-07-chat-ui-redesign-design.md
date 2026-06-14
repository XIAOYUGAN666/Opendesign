# Chat UI Redesign Design

> Status note (2026-06-14): This file is a historical Superpowers plan/spec and is not the current implementation reference. Current runtime facts live in `docs/architecture/*`, `docs/reference/*`, and `docs/decisions/20260611-022-deep-agents-clean-core.md`.

## Goal

Refactor the OpenDesign main chat experience into a cleaner assistant interface inspired by assistant-ui's composition model, shadcn's restrained visual language, and ChatGPT's composer ergonomics.

The implementation must not use the `assistant-ui` package or make the frontend depend on that component ecosystem. It should learn from the pattern: keep runtime state, thread shell, message rendering, composer, tool menu, and sidebar as separate local components.

## Current Context

The existing frontend is a React, Vite, Tailwind, and Tauri-oriented app. The main chat implementation already has the runtime behavior that should be preserved:

- `src/features/chat/ChatLayout.tsx` owns `@langchain/react` `useStream`, thread lifecycle, capability persistence, approval responses, and tool-call grouping.
- `src/features/chat/components/ChatShell.tsx` owns the current three-column shell.
- `src/features/chat/components/ThreadSidebar.tsx` owns new chat, thread history, search, refresh, switch, and delete.
- `src/features/chat/components/ConversationPane.tsx` owns the empty state, message list, inline tool timeline, and run events.
- `src/features/chat/components/Composer.tsx` owns the textarea, submit/stop action, and current capability toggles.
- `src/features/chat/components/RunEventsPanel.tsx` owns run status, plan/current-task display, background tasks, team status, tool approval, and unassigned tool calls.
- `src/features/chat/components/TaskBoard.tsx` is a separate persistent task board surface and is outside this redesign scope.

The existing data flow is working and should remain the foundation. This redesign is a UI and component-boundary refactor, not a runtime rewrite.

## Confirmed Scope

In scope:

- Main chat screen at `/`.
- Left conversation sidebar.
- Chat header controls needed for the main assistant surface.
- Message display style.
- Composer and tools dropdown.
- Desktop and mobile responsive behavior for these surfaces.
- Tests covering the revised UI interactions.

Out of scope:

- Right-side persistent task board redesign.
- Connectors page redesign.
- Admin page redesign.
- New backend capabilities.
- Fake menu items such as image generation, deep research, or long-thinking modes before backend support exists.
- Installing or importing `assistant-ui`.

## Design Direction

### Layout

Use a ChatGPT-like centered main conversation layout:

- A left sidebar is visible by default on desktop.
- The main area stays calm and centered, with a constrained conversation column.
- The composer is pinned to the bottom of the main area and uses a large rounded container.
- The empty state greets the user near the center with a short heading and two or three prompt suggestions.

The layout should feel closer to shadcn and ChatGPT than the current workbench panel layout: neutral, restrained, low-shadow, and readable.

### Sidebar

Desktop behavior:

- Show the full conversation sidebar by default.
- Provide a top-header icon button to collapse or expand the sidebar.
- When collapsed, the main conversation should recenter and use the freed width.
- Preserve the existing sidebar capabilities: new chat, thread history, search, refresh, switch, and delete.
- Keep navigation to connectors available, but do not redesign the connectors page.

Mobile behavior:

- Sidebar opens as a drawer overlay.
- The backdrop closes the drawer.
- The sidebar must not permanently consume mobile viewport width.

### Header

The header should be minimal:

- Sidebar toggle icon.
- Model or assistant selector-style control, visually similar to ChatGPT's model pill.
- Export/copy conversation icon button when available.
- Avoid large product branding in the main header; the sidebar can carry the OpenDesign label.

If the app does not yet support real model switching, the selector displays the active assistant label as a non-interactive pill. It must not imply unavailable model choices.

### Messages

Use a ChatGPT reading mode:

- User messages render as compact right-aligned light bubbles.
- Assistant messages render as readable left-aligned content with minimal chrome.
- Assistant Markdown remains first-class: code blocks, tables, lists, math, and long prose must stay readable.
- Avoid boxing every message in cards.
- Keep tool calls and run events inline in the conversation flow as collapsible or compact structured blocks.
- Tool approval remains visible and actionable inside the run-events area.

### Composer

Use the selected command-menu style composer:

- Large rounded input container similar to ChatGPT.
- No voice input button.
- Textarea auto-grows up to a reasonable limit.
- Left side has a plus/action icon button matching the ChatGPT composer shape. In the first implementation it is disabled with an accessible label until a real attachment or action workflow exists.
- Right side has a prominent `Tools` button and a round send/stop button.
- `Enter` submits and `Shift+Enter` inserts a newline, preserving current behavior.
- Empty input while loading triggers stop behavior, preserving current submit/stop semantics.

The composer should be implemented locally in `Composer.tsx` and `composer.css`, not through an external assistant component package.

### Tools Menu

The first tools menu contains exactly three items:

- `联网搜索`: toggle capability backed by `web_search_enabled`.
- `Dlubal 知识库`: toggle capability backed by `dlubal_knowledge_enabled`, including readiness checks and status text.
- `连接器`: link to `/connectors`.

Behavior:

- Toggle items show enabled state with a checkmark, switch, or selected styling.
- Dlubal keeps the existing readiness logic: unavailable knowledge status prevents a false enabled state and displays a warning.
- The menu stays open after toggles so users can enable multiple tools, and closes after selecting the connectors link, pressing Escape, or clicking outside.
- The menu must support keyboard interaction: open with button, close with Escape, focusable items, and outside-click dismissal.

### Visual System

Use a neutral shadcn/ChatGPT-like palette:

- Dominant colors: white, near-white, neutral gray, black text.
- Use OpenDesign's existing cyan only for focus rings, running status, enabled tool accents, and subtle active states.
- Avoid heavy gradients, decorative backgrounds, oversized brand marks, and nested cards.
- Border radii should stay moderate: generally 8px for controls/cards and larger only for the ChatGPT-style composer and message bubbles.
- Keep typography compact and readable; do not use viewport-scaled font sizes.

## Architecture

Keep the existing stateful container and refactor UI around it.

Recommended component shape:

```text
ChatLayout
  ChatShell
    ThreadSidebar
    ChatHeader
    ConversationPane
      EmptyState
      MessageList
      RunEventsPanel
      ToolTimeline
    Composer
      ComposerTextarea
      ComposerToolMenu
```

Implementation notes:

- `ChatLayout.tsx` should continue to own `useStream`, thread IDs, capabilities, knowledge status, approvals, and submission logic.
- `ChatShell.tsx` should own sidebar open/collapsed state and responsive shell layout.
- `Composer.tsx` should own only UI state for the tools menu and textarea sizing; capability data still comes from `ChatLayout`.
- `ThreadSidebar.tsx` should keep thread filtering and grouping logic.
- Existing tool-call grouping and message normalization utilities should stay unchanged unless UI needs a narrow prop adjustment.

## State And Data Flow

Preserve current runtime contracts:

- `stream.submit` still receives `{ messages, ...capabilitiesRef.current }`.
- Thread capability persistence still uses the existing localStorage and auxiliary API flow.
- Dlubal status checks still happen before enabling `dlubal_knowledge_enabled`.
- Thread switch, new thread, delete, and refresh behavior continue through existing callbacks.
- Tool approval still uses `stream.respond`.
- Run cancellation still uses the current stop flow.

No UI component should directly call LangGraph APIs except through callbacks from `ChatLayout`.

## Accessibility

Required accessibility behavior:

- Sidebar toggle has clear `aria-label` and `aria-expanded`.
- Mobile drawer has a backdrop button and does not trap users in an inaccessible state.
- Tools menu button has `aria-haspopup="menu"` and `aria-expanded`.
- Menu items are reachable by keyboard and visible focus styles are retained.
- Send/stop button has state-specific labels.
- Icon-only buttons use `aria-label` and `title` where appropriate.
- Text contrast remains readable in neutral and cyan-accent states.

## Responsive Behavior

Desktop:

- Sidebar visible by default at a stable width around 260-280px.
- Main chat column is centered and constrained for reading.
- Composer width aligns with the conversation column.

Tablet and small desktop:

- Sidebar can collapse to preserve message width.
- Header controls must not wrap awkwardly or overlap.

Mobile:

- Sidebar uses drawer overlay.
- Composer stays usable with the tools button and send button on the bottom row.
- Prompt suggestions wrap cleanly.
- Message bubbles and code blocks do not overflow the viewport.

## Testing Plan

Frontend tests should cover:

- Sidebar defaults open on desktop layout and can be collapsed.
- Sidebar opens as an overlay/drawer path on narrow layout where testable.
- New chat, thread switch, delete, refresh, and search still render and call existing callbacks.
- Tools menu opens and shows exactly `联网搜索`, `Dlubal 知识库`, and `连接器`.
- Web search toggle calls `onToggleCapability("web_search_enabled")`.
- Dlubal toggle calls the existing status-gated capability path.
- Connectors item links to `/connectors`.
- Composer has no voice button.
- Send and stop button labels and disabled states match current behavior.
- User messages render as right-aligned light bubbles.
- Assistant Markdown remains readable and does not get wrapped in a heavy card.
- Empty state prompt buttons still populate the draft.

Manual verification should include:

- `npm run build`.
- Focus and keyboard pass for tools menu.
- Visual check at desktop, tablet, and mobile widths.
- A live local chat smoke test if the LangGraph dev server is available.

## Acceptance Criteria

- The main chat surface visually matches the chosen direction: centered ChatGPT-like main pane, full desktop sidebar, command-menu composer, light user bubbles, readable assistant messages, and neutral shadcn-like styling with subtle cyan accents.
- No `assistant-ui` package is installed, imported, or required.
- The existing `useStream` runtime, thread lifecycle, capability persistence, approval, and cancellation behavior still work.
- The tools menu contains only the three confirmed entries and does not advertise unsupported capabilities.
- The voice input button does not exist.
- Sidebar collapse and mobile drawer behavior are functional.
- Existing message rendering features, tool timeline, run events, and approval controls remain usable.
- Automated tests cover the main interaction changes.
- Build completes successfully.

## Implementation Boundaries

- Keep changes scoped to the chat feature and shared styles needed for the chat feature.
- Avoid unrelated admin, connector, backend, or task board refactors.
- Prefer editing current components over creating a parallel duplicate chat app.
- Use lucide-react icons already available in the project.
- Keep generated brainstorming artifacts out of commits.
