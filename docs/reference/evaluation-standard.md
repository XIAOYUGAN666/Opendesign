# Evaluation Standard

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-06-14
Review Due: 2026-06-28
Scope: cross-cutting

This document defines minimum evidence before claiming the current Deep Agents runtime is healthy.

## Required verification

```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests -q
npm test
npm run build
npm run agent:check
```

Expected:

- backend tests pass;
- frontend tests pass;
- production build passes, chunk-size warnings are non-blocking unless newly introduced;
- `agent:check` confirms event streaming capability.

## Agent Server smoke

For runtime changes:

```powershell
npm run agent:dev
$env:OPENDESIGN_AGENT_E2E="1"
npx playwright test e2e/chat-runtime-e2e.spec.ts
```

Expected:

- SDK stream sees `messages`.
- SDK stream sees `values`.
- `values.mcp_snapshot` is present.
- Playwright E2E reports `1 passed`.

## Functional criteria

### Deep Agents stream

- User message submits through `@langchain/react useStream`.
- Assistant messages render from official stream.
- `stream.values.todos` renders in the task board.
- `stream.subagents` renders in subagent activity panel.
- `stream.values.mcp_snapshot` renders enabled connector/tool snapshot.

### MCP

- Empty `enabled_mcp_servers` exposes no dynamic MCP tools.
- Empty `enabled_tool_groups` exposes no dynamic MCP tools.
- Enabled server/tool names expose only matching tools.
- Unknown tools discovered after graph build are rejected.
- Disabled direct MCP tool calls return error `ToolMessage`.

### HITL

- High-risk static tools are in root `interrupt_on`.
- High-risk dynamic MCP tools are in root and subagent `interrupt_on`.
- `rfem-engineer` has approval coverage for dynamic and static high-risk tools.
- Approval/resume uses official LangGraph interrupts.

### Memory / filesystem

- `/memories/` is scoped by trusted user.
- `/project/` is scoped by trusted user and project id.
- `/attachments/` is read-only and does not expose real storage paths.

### Frontend regressions

- No custom stream protocol is reintroduced.
- No UI path expects old `agent_tasks`, `team_messages`, or custom todo protocol as current runtime state.
- Attachment upload still occurs before stream submit.

## Metrics to track

- first stream event latency;
- run success rate;
- high-risk tool interrupt rate;
- disabled MCP tool rejection rate;
- attachment read success rate;
- frontend test pass rate.
