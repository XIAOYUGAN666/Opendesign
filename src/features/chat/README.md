# Chat Feature Module

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-06-05
Scope: frontend

This module owns the Web chat workbench for the LangGraph Agent Server. The legacy entry at `src/components/ChatLayout.tsx` is now a thin re-export; implementation lives here.

## Entry Points

- `ChatLayout.tsx`: stateful container for `@langchain/react useStream`, thread lifecycle, capability persistence, approval responses, and tool-call grouping.
- `components/ChatShell.tsx`: three-column workbench shell and top run status header.
- `components/ThreadSidebar.tsx`: left session controls, thread metadata, history refresh, and switching.
- `components/ConversationPane.tsx`: empty state, message list, per-message tool timeline, and inline run events.
- `components/Composer.tsx`: input box, send button, and capability toggles.
- `components/RunEventsPanel.tsx`: run status, cancel button, Current Plan, background tasks, team members/protocols, and tool approval card.
- `components/ToolTimeline.tsx`: stream tool calls, AI tool_calls fallback display, Dlubal summary, and raw data details.
- `components/TaskBoard.tsx`: right-side persistent task board for `agent_tasks`.

## Pure Helpers

- `lib/agentState.ts`: `agent_todos`, `agent_tasks`, `background_tasks`, `team_members`, `team_messages`, and `team_protocols` normalizers, task filtering, blocked derivation, labels, and ids.
- `lib/toolCalls.ts`: tool output parsing, search/Dlubal summaries, raw data formatting, and status labels.
- `lib/messages.ts`: message role detection, text extraction, and render keys.
- `lib/values.ts`: shared unknown-value parsing and formatting helpers.
- `types.ts`: frontend projection of graph state, interrupts, and tool-call view types.

## Styles

- `chat.css` keeps shell, conversation, markdown, runtime-error, and shared animation styles.
- Component CSS lives next to its component: `task-board.css`, `tool-timeline.css`, `run-events-panel.css`, `composer.css`, and `thread-sidebar.css`.

## Tests

Feature tests are split by responsibility:

- `chat-layout.test.tsx`
- `thread-sidebar.test.tsx`
- `run-events.test.tsx`
- `tool-timeline.test.tsx`
- `task-board.test.tsx`
- shared setup in `chat-harness.tsx`
