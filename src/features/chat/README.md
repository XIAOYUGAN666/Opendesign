# Chat Feature Module

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-06-01
Scope: frontend

This module hosts the lightweight chat UI helpers used by the LangGraph Agent Server chat surface.

## Scope

- Markdown/GFM/math message rendering.
- App navigation used outside the root chat page.
- Module-level metadata export.

The main chat runtime is implemented in `src/components/ChatLayout.tsx`, not inside this feature folder.

## Runtime Responsibilities

`ChatLayout.tsx` owns:

- `@langchain/react` `useStream` integration.
- Thread history and thread switching.
- Run cancel through `stream.client.runs.cancel(..., "interrupt")`.
- Tool call status visualization.
- Dlubal knowledge, RFEM MCP, and web search capability toggles.
- RFEM high-risk approval UI.

## Entry

- `index.ts` exposes module-level metadata.
- `components/MarkdownMessage.tsx` renders assistant/user message content.
- `components/AppNav.tsx` renders role-aware navigation for admin pages.
