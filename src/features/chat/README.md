# Chat Feature Module

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-06-13
Scope: frontend

This module owns the Web chat workbench for the LangGraph Agent Server. The legacy entry at `src/components/ChatLayout.tsx` is now a thin re-export; implementation lives here.

## Entry Points

- `ChatLayout.tsx`: stateful container for `@langchain/react useStream`, thread lifecycle, capability persistence, approval responses, and tool-call grouping.
- `components/ChatShell.tsx`: three-column workbench shell and top run status header.
- `components/ThreadSidebar.tsx`: left session controls, thread metadata, history refresh, and switching.
- `components/ConversationPane.tsx`: empty state, message list, per-message tool timeline, and inline run events.
- `components/Composer.tsx`: input box, send button, and capability toggles.
- `components/McpThreadDialog.tsx`: thread-scoped MCP connector and tool selection dialog.
- `components/RunEventsPanel.tsx`: run status, cancel button, Current Plan, subagent activity, MCP run snapshot, and tool approval card.
- `components/ToolTimeline.tsx`: stream tool calls, AI tool_calls fallback display, Dlubal summary, and raw data details.
- `components/TaskBoard.tsx`: right-side current plan board for run-scoped todos.
- `tools/registry.ts`: MCP tool renderer registry and generic descriptor fallback.

### MCP Runtime

聊天界面通过 MCP Runtime API 管理 thread 级连接器、profile 和工具选择。
`ChatLayout.tsx` 从 `/api/threads/{thread_id}/mcp` 加载当前会话的 MCP 设置，
连接器目录来自 `/api/mcp/connectors`。提交消息时在 `useStream.submit` 的
`context` 中传递下一次运行的 MCP server/tool-group 快照，并通过
`src/features/chat/tools` 下的工具渲染 registry
展示 MCP tool calls。

## Pure Helpers

- `lib/agentState.ts`: Deep Agents todo normalization, labels, and task-board helpers.
- `lib/deepAgentStream.ts`: `stream.subagents` and `stream.values.mcp_snapshot` selectors and normalizers.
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

## Deep Agents Event Streaming

The chat UI consumes official LangGraph/Deep Agents event streaming through
`@langchain/react useStream`.

- Coordinator messages come from `stream.messages`.
- Todo state comes from `stream.values.todos`.
- Subtasks and team-style activity come from `stream.subagents`.
- Tool activity is consumed through `stream.toolCalls` from the official event stream,
  including root and subagent tool calls.
- Approval UI is based on official interrupt/resume state.

The old OpenDesign custom run-events/team/task protocol is not a compatibility target.
