# Tool UI And Streaming Redesign Design

> Status note (2026-06-14): This file is a historical Superpowers plan/spec and is not the current implementation reference. Current runtime facts live in `docs/architecture/*`, `docs/reference/*`, and `docs/decisions/20260611-022-deep-agents-clean-core.md`.

## Goal

Refactor OpenDesign's chat streaming status, tool-call timeline, and approval UI into a local assistant-ui-inspired structure without installing or importing `assistant-ui`.

The implementation should learn from assistant-ui's Tool UI, ToolGroup, and ToolFallback information architecture:

- consecutive tool calls are grouped;
- specific tools render dedicated UI;
- unknown tools use a consistent fallback;
- every execution state is visible and accessible;
- streaming output stays readable while tool activity remains inspectable.

Reference docs:

- https://www.assistant-ui.com/docs/tools/tool-ui
- https://www.assistant-ui.com/docs/ui/tool-group
- https://www.assistant-ui.com/docs/ui/tool-fallback

## Current Context

The existing chat runtime is already functional and should not be rewritten.

- `src/features/chat/ChatLayout.tsx` owns `@langchain/react` `useStream`, thread lifecycle, capability persistence, run cancellation, approval responses, and tool-call grouping.
- `src/features/chat/components/ConversationPane.tsx` renders the message list, inline tool calls, unassigned run events, and empty state.
- `src/features/chat/components/ToolTimeline.tsx` currently normalizes tool snapshots and renders tool-specific summaries plus raw-data disclosure.
- `src/features/chat/components/RunEventsPanel.tsx` currently renders the large operational state block, plans, background tasks, team state, approval card, and unassigned tool calls.
- `src/features/chat/lib/toolCalls.ts` and `src/features/chat/lib/toolCallViews.ts` already contain useful parsing and grouping logic that should be preserved unless the UI contract needs a small adjustment.

The current visual issue is not runtime behavior. It is hierarchy: run state and tools appear as a heavy operational panel, unknown tool details can become JSON-heavy, and approvals feel visually separate from normal tool execution.

## Confirmed Direction

The selected direction is a local implementation of assistant-ui's tool rendering structure:

```text
Assistant message
  Markdown/content stream
  LocalToolGroup
    LocalToolGroupTrigger
    LocalToolGroupContent
      Dedicated tool UI when known
      LocalToolFallback when unknown
      Approval card when action is required
```

Key choices confirmed through visual review:

- Use grouped tool calls, not isolated cards scattered through the message.
- Default tool density is readable summary: tool name, status, important args, and concise result.
- Raw input/output/error details are available behind disclosure controls.
- Streaming text remains clean; tool state lives in tool groups/cards instead of a large run panel.
- The implementation must be local React/CSS using current project dependencies only.

## Scope

In scope:

- Tool-call UI inside assistant messages.
- Unassigned/live tool calls from `stream.toolCalls`.
- Tool group trigger, collapsed/expanded behavior, and active loading treatment.
- Dedicated renderers for:
  - Dlubal knowledge search;
  - web search/Tavily-like search;
  - dynamic MCP tools.
- Generic fallback for unknown tools.
- Approval and human confirmation UI as a `requires-action` style tool surface.
- Running, waiting, complete, error, cancelled, and requires-action states.
- Tests for grouping, fallback, status labels, approval behavior, and raw-data disclosure.

Out of scope:

- Installing `assistant-ui`, shadcn component packages, Radix, or `class-variance-authority`.
- Rewriting `useStream` or backend LangGraph contracts.
- Redesigning the composer, sidebar, right-side persistent task board, admin pages, connectors page, or backend tools.
- Adding fake tool capabilities not supported by the backend.

## UX Design

### Tool Group

Tool groups wrap consecutive tool calls under the assistant message they belong to. A group should render as a restrained rounded border block with a single trigger row.

Trigger content:

- loading spinner when any child tool is running or waiting;
- label such as `3 个工具调用`;
- compact status counts when useful, such as `1 运行中`, `1 完成`, `1 失败`;
- chevron indicating expanded/collapsed state.

Default open behavior:

- running, waiting, error, and requires-action groups are open by default;
- fully completed groups may stay open by default for the latest assistant turn and can be collapsed by the user;
- user toggles should be respected for the current render lifecycle.

The group should visually echo assistant-ui's `ToolGroup` pattern, but use local CSS and current `lucide-react` icons.

### Tool Cards

Each tool card renders inside a group. The default card density is:

- icon;
- readable tool label;
- status badge;
- one or two key arguments;
- concise result summary;
- optional disclosure for raw data.

The default view should not show full JSON. Raw data is available through a button or disclosure labelled clearly, for example `查看原始数据`.

### Dedicated Tool UI

Dlubal knowledge search:

- show query, index/status code, citation count, top citations, and readable error if no index or no hits exists;
- avoid raw Chroma/vector payloads in the summary view;
- keep current parsing helpers where possible.

Web search:

- show query, top result titles, URLs, snippets, and generated answer/summary when available;
- show running/waiting copy when result data has not arrived;
- cap visible results to a small number in the summary view.

MCP tools:

- parse server and tool names from dynamic MCP names;
- show server, tool, control/connected-service label, status, and short result/error;
- keep raw input/output behind disclosure.

Unknown tools:

- use a local fallback equivalent to assistant-ui's `ToolFallback`;
- trigger row says the tool was used and includes name/status;
- content disclosure contains args, result, and error sections;
- error and cancelled states are visible without requiring users to inspect JSON.

### Approval And Human Input

Approval is treated as a tool state rather than a separate operational panel.

For active interrupts:

- render a requires-action card in the relevant tool group when it can be associated with a tool call;
- otherwise render it in a small unassigned tool group near the live assistant turn;
- preserve the existing approve, edit-and-approve, reject, disabled-while-submitting, duplicate-response prevention, and consumed-interrupt hiding behavior.

The card should show:

- risk level and tool name;
- human-readable message;
- parameter disclosure;
- editable JSON textarea only when edit is allowed;
- approval actions with visible loading/disabled states;
- validation errors inline.

### Run Events Panel

The current large `RunEventsPanel` should be narrowed.

Keep:

- runtime errors;
- submit/copy status messages;
- agent plan, background task, team, and protocol sections when data exists;
- stop action when a run is active.

Change:

- remove the heavy always-visible `运行状态` header as the primary tool surface;
- move unassigned tool calls into the same `LocalToolGroup` treatment as message-attached tool calls;
- keep operational sections compact and below the current assistant turn.

### Streaming Output

Assistant markdown should continue to stream as normal readable content. Tool UI should avoid jarring partial rendering:

- lightweight running/waiting rows may render immediately;
- summary fields may update as output arrives;
- raw details should not force large layout shifts;
- expensive or visually rich dedicated renderers should wait until the tool is complete.

## Architecture

Recommended local component structure:

```text
ConversationPane
  MessageList
    AssistantMessage
      MarkdownMessage
      LocalToolGroup
        LocalToolCard
          DlubalToolSummary
          WebSearchToolSummary
          McpToolSummary
          LocalToolFallback
          ApprovalToolCard
  RunEventsPanel
    LocalToolGroup for unassigned tool calls
```

Implementation files should remain in the chat feature:

- `src/features/chat/components/ToolTimeline.tsx` can be split if it becomes too large:
  - `ToolGroup.tsx` for group shell and trigger;
  - `ToolCallCard.tsx` for status chrome and disclosure;
  - `tool-renderers.tsx` for Dlubal, web search, MCP, fallback, and approval renderers.
- `src/features/chat/components/tool-timeline.css` should own tool group/card styling.
- `src/features/chat/components/RunEventsPanel.tsx` should focus on operational non-tool state and delegate unassigned tools to the group renderer.
- `src/features/chat/lib/toolCalls.ts` should keep parsing/formatting helpers.

No component should call LangGraph directly. Runtime actions continue to flow through callbacks from `ChatLayout.tsx`.

## State And Data Flow

Existing state contracts remain:

- `stream.toolCalls` and message-derived tool calls continue feeding `buildToolCallGroups`.
- `ToolCallView` snapshots remain the renderer input.
- `stream.respond` remains the approval response path.
- `stopRun` remains the cancellation path.
- `latestRunLabel`, `isLoading`, `isRunCancelling`, `streamError`, and `submitError` stay owned by `ChatLayout.tsx`.

New UI state should be local and shallow:

- group open/closed state;
- raw-data disclosure open state;
- copied input/output status;
- approval textarea local draft remains owned where it already is unless a narrow prop adjustment improves boundaries.

## Status Model

Map project states to local display states:

- `running`: spinner, active group, running badge, `aria-live="polite"`;
- `waiting`: clock/wait badge, group open by default;
- `finished`: check icon, complete badge;
- `error`: error icon, red badge, error text visible;
- `cancelled`: muted/cancelled treatment;
- `requires-action`: warning icon, action-required badge, approval actions visible.

Every status must have an accessible label and visible text.

## Accessibility

Required behavior:

- group trigger is a real button with `aria-expanded` and `aria-controls`;
- active/running labels use polite live regions where appropriate;
- icon-only buttons have `aria-label` and `title`;
- raw-data copy buttons announce copied state in visible text;
- approval actions remain keyboard reachable;
- focus styles use the existing cyan accent;
- collapsed content is not keyboard focusable.

## Visual System

Use the existing neutral ChatGPT/shadcn-like chat styling:

- white and near-white surfaces;
- neutral borders;
- cyan only for active/running/focus states;
- green for complete, amber for waiting/requires-action, red for errors;
- 8-12px radii for tool cards and group blocks;
- compact 11-13px metadata text;
- no gradients, decorative backgrounds, or nested heavy cards.

## Testing Plan

Automated tests should cover:

- consecutive tool calls render inside one grouped tool surface;
- running group is open and has a loading accessible label;
- completed group can be collapsed and expanded;
- Dlubal renderer shows query, status, citations, and errors without exposing verbose raw fields by default;
- web search renderer shows query and summarized results without raw JSON by default;
- MCP renderer shows server/tool names and short result/error;
- unknown tool uses fallback and can reveal args/result/error on demand;
- raw input/output copy still works;
- active approval renders as requires-action UI and still submits approve, edit, and reject responses;
- duplicate approval response prevention still works;
- consumed interrupt errors still hide stale approval UI;
- runtime errors remain readable and do not render `[object Object]`;
- no `assistant-ui` import or dependency is introduced.

Manual verification should include:

- `npm run test -- src/test/tool-timeline.test.tsx src/test/run-events.test.tsx`;
- `npm run build`;
- desktop and mobile visual pass of a running tool call, completed grouped calls, unknown fallback, and approval card;
- keyboard pass for group toggles, raw-data disclosure, copy buttons, and approval actions.

## Acceptance Criteria

- Tool calls visually match the approved assistant-ui-inspired hierarchy: grouped calls, dedicated renderers, fallback cards, and compact status handling.
- The frontend does not install, import, or require `assistant-ui`.
- Current LangGraph runtime behavior is preserved.
- Tool UI no longer depends on a large always-visible run-status card for normal tool activity.
- Unknown tools are understandable without dumping raw JSON by default.
- Approval actions remain functional and are visually integrated with tool execution.
- Running, waiting, complete, error, cancelled, and requires-action states are represented with accessible labels.
- Existing chat message markdown remains readable while tools stream.
- Automated tests and build pass.
