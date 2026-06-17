# Configuration Reference

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-06-17
Review Due: 2026-06-28
Scope: cross-cutting

## Scripts

```powershell
npm run dev          # Vite on 127.0.0.1:1420
npm run agent:dev    # LangGraph Agent Server on 127.0.0.1:2024
npm test
npm run build
npm run agent:check
```

`npm run agent:dev` sets:

- `FF_V2_EVENT_STREAMING=true`
- `PYTHONUTF8=1`
- `PYTHONIOENCODING=utf-8`

## LangGraph

`langgraph.json`:

- graph id: `agent`
- graph factory: `./backend/app/agent/graph.py:make_graph`
- env file: `./backend/.env`
- python: `3.11`
- auxiliary app: `./backend/main.py:app`
- CORS: `http://localhost:1420`, `http://127.0.0.1:1420`

`make_graph` builds the shared `app.agent.capabilities` catalog, then delegates Deep Agents
construction to `app.agent.coordinator`.

## Python packages

Key package constraints in `backend/requirements.txt`:

- `langgraph>=1.2.0,<1.3.0`
- `langgraph-api==0.9.0`
- `langgraph-runtime-inmem==0.29.0`
- `langgraph-sdk>=0.4.2,<0.5.0`
- `langchain>=1.3.1,<1.4.0`
- `langchain-core>=1.4.0,<2.0.0`
- `deepagents>=0.6.8,<0.7.0`
- `langchain-mcp-adapters>=0.3.0,<0.4.0`

Do not install `langgraph-cli[inmem]`.

## Frontend packages

Key packages in `package.json`:

- `@assistant-ui/react`
- `@assistant-ui/react-langchain`
- `@assistant-ui/react-markdown`
- `@assistant-ui/react-mcp`
- `@assistant-ui/store`
- `@langchain/react`
- `@langchain/langgraph-sdk`
- `@langchain/core`
- `react`
- `vite`
- `vitest`
- `@playwright/test`

## Frontend environment

Admin/connectors API clients read:

```text
VITE_OPENDESIGN_ADMIN_API_URL=http://127.0.0.1:2024
VITE_LANGGRAPH_API_URL=http://127.0.0.1:2024
```

Current chat runtime options are defined in `src/features/chat/runtime/OpenDesignRuntimeProvider.tsx`:

- `apiUrl`: `http://127.0.0.1:2024`
- `assistantId`: `agent`
- `messagesKey`: `messages`

The current chat composer does not include the old local model selector. If a model selector is
added again, implement it as an assistant-ui runtime/context extension and keep backend model
construction owned by `DEFAULT_MODEL` plus optional per-run `context.model`.

## Model configuration

Backend model construction uses LangChain official model identifiers:

```text
DEFAULT_MODEL=openai:gpt-5.4-mini
```

Manual frontend model selection, if reintroduced, should be passed per run as `context.model`; when
omitted, the backend uses `DEFAULT_MODEL`. Do not add backend model registry, custom provider
adapters, retry/fallback policies, or model-selection persistence.

## Run context defaults

If the frontend does not provide values, backend defaults are:

- `user_id`: `local-user`
- `organization_id`: `local-organization`
- `workspace_id`: `local-workspace`
- `project_id`: `local-project`
- `thread_id`: `""`
- `permissions`: `[]`
- `model`: backend `DEFAULT_MODEL`
- `web_search_enabled`: `false`
- `knowledge_enabled`: `false`
- `enabled_mcp_servers`: `[]`
- `enabled_tool_groups`: `[]`

## MCP Runtime

Manifest directory:

```text
backend/app/modules/connectors/manifests
```

Runtime root:

```text
.run/mcp-runtime
```

Current manifest:

- `rfem.yaml`

Thread MCP settings are stored through `ThreadMcpSettingsStore` and exposed through:

```text
GET /api/threads/{thread_id}/mcp
PUT /api/threads/{thread_id}/mcp
```

The current assistant-ui composer uses a separate storage bridge:

```text
GET /api/threads/{thread_id}/mcp/storage
PUT /api/threads/{thread_id}/mcp/storage
```

Important semantics:

- assistant-ui storage only loads servers with `connected: true`;
- run context `enabled_mcp_servers` and optional `enabled_tool_groups` remain supported for run-scoped filtering;
- unknown dynamic MCP tools are rejected until manifest/discovery policy includes them.

## Skills

Deep Agents skill directory:

```text
backend/skills
```

Configured through `create_deep_agent(skills=[str(settings.skills_dir)])`.

Current skills:

- `attachment-analysis`
- `dlubal-rfem`
- `engineering-reporting`
- `knowledge-citation`
- `rfem-approval-safety`
- `rfem-modeling`

## Persistence

The graph opens SQLite checkpointer and Store via `backend/app/agent/runtime/persistence.py`.

Deep Agents backend routes are configured in `backend/app/agent/coordinator/backends.py`:

- `/memories/`
- `/project/`
- `/attachments/`

Attachment metadata and blobs use the configured attachment DB path and storage root.

## Verification

```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests -q
npm test
npm run build
npm run agent:check
```
