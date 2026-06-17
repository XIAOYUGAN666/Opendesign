# AI / Agent Strategy

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-06-17
Review Due: 2026-06-28
Scope: backend

当前 AI 策略基于 Deep Agents clean core。OpenDesign 不再维护旧的自研 agent loop、手写 todo/task/team/compact 工具链作为主线。

## Framework layer

| Need | Current layer |
| --- | --- |
| Coordinator agent | Deep Agents `create_deep_agent` |
| Todo planning | Deep Agents built-in todo state |
| Subtasks | Deep Agents declarative subagents |
| Filesystem/memory | Deep Agents backend |
| HITL | LangChain / Deep Agents `interrupt_on` |
| MCP dynamic tools | LangChain middleware runtime tool registration |
| RAG tools | LangChain tools exposed through capability middleware |

## Coordinator prompt

The coordinator is `opendesign-coordinator`. It is instructed to:

- use Deep Agents built-in todos, filesystem, skills, subagents and HITL;
- delegate knowledge retrieval, RFEM engineering and attachment analysis to dedicated subagents;
- avoid direct mutation unless a tool is approved through the official HITL flow.

## Subagent policy

| Subagent | Purpose | Dynamic MCP access |
| --- | --- | --- |
| `knowledge-researcher` | OpenDesign project knowledge, historical decisions, attachment index, generic docs | none |
| `rfem-docs-researcher` | RFEM/Dlubal docs, API, examples | read-only known tools |
| `rfem-engineer` | RFEM model read/analyze/write | all known RFEM tools, high-risk via HITL |
| `attachment-analyst` | attachment read, summary, structured extraction | none |

All declarative subagents receive `CapabilityScopedToolsMiddleware`, `RunScopedMcpToolsMiddleware`, and an explicit `interrupt_on` policy.

## Model strategy

- Default model is read from backend settings.
- Current assistant-ui composer does not include the old model selector.
- Submit context may include `model` if a future assistant-ui runtime extension reintroduces manual selection.
- `configurable_model` middleware uses LangChain `wrap_model_call`, `init_chat_model(...)`,
  and `request.override(model=...)`.
- Backend does not maintain self-built model catalog, provider adapter, routing, retry/fallback,
  model-selection state, or model trace.

## Tool grouping

`group_tools_for_deep_agent(...)` groups runtime tools into:

- coordinator tools
- knowledge tools
- RFEM tools
- attachment tools
- high-risk tools

Static MCP tools are excluded from callable lists so they cannot bypass run-scoped MCP isolation. Their risk metadata may still contribute to `interrupt_on`.

Legacy replaced tools are filtered out:

- `todo_write` / `write_todos`
- `load_skill`
- `compact` / `compact_context`
- old `task`
- persistent task system tools
- agent team tools

## MCP tool strategy

Dynamic MCP tools are discovered at runtime with `langchain-mcp-adapters`.

Security rules:

- tool exposure is per run, based on `OpenDesignRunContext`;
- empty `enabled_mcp_servers` means no tools;
- assistant-ui MCP storage must contain a matching `connected: true` server for thread-scoped config;
- non-empty `enabled_tool_groups` narrows exposure to matching canonical tool names/groups;
- unknown tools that appear after graph build are rejected;
- direct calls to disabled MCP tools return an error `ToolMessage`;
- high-risk known tools are included in `interrupt_on`.

## HITL policy

`build_interrupt_policy(...)` handles high-risk static tools.

`build_runtime_mcp_tool_policy(...)` builds:

- `known_tool_names`
- `read_only_tool_names`
- `high_risk_tool_names`

`build_runtime_mcp_interrupt_policy(...)` converts high-risk MCP tools to official interrupt config:

```python
{"allowed_decisions": ["approve", "edit", "reject"]}
```

No current backend path should implement a custom approval protocol for high-risk tool calls.

## Memory strategy

Deep Agents memory paths:

- `/memories/` for user-level long-term preferences.
- `/project/` for project-scoped material.
- `/attachments/` for read-only attachment content.

Store namespaces:

- memories: `(trusted_user, "memories")`
- project: `(trusted_user, project_id, "project")`

`trusted_user` comes from Agent Server server info when available.

## Knowledge strategy

Dlubal knowledge remains available as a RAG tool gated by `knowledge_enabled`. The current Deep Agents graph does not hand-roll a query rewrite / rerank / verify LangGraph subgraph; if retrieval quality needs deterministic workflow later, that should be designed separately.

## Evaluation expectations

- Agent Server stream emits `messages` and `values`.
- `values.todos` renders as an assistant-ui data part.
- `stream.subagents` renders as an assistant-ui data part.
- `values.mcp_snapshot` reflects run context and renders as an assistant-ui data part.
- RFEM high-risk tools interrupt before execution.
- Attachments are visible only through `/attachments/...`.
