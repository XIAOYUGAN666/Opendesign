# Configuration Reference

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-06-15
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

- `@langchain/react`
- `@langchain/core`
- `react`
- `vite`
- `vitest`
- `@playwright/test`

## Frontend environment

Common environment variables:

```text
VITE_LANGGRAPH_API_URL=http://127.0.0.1:2024
VITE_LANGGRAPH_ASSISTANT_ID=agent
VITE_LANGGRAPH_USER_ID=local-user
VITE_LANGGRAPH_ORGANIZATION_ID=local-organization
VITE_LANGGRAPH_WORKSPACE_ID=local-workspace
VITE_LANGGRAPH_PROJECT_ID=local-project
```

The frontend model selector catalog is local code in
`src/features/chat/components/model-selector/modelCatalog.ts`. It does not fetch backend model
catalog data.

## Model configuration

Backend model construction uses LangChain official model identifiers:

```text
DEFAULT_MODEL=openai:gpt-5.4-mini
```

Manual frontend model selection is passed per run as `context.model`; when omitted, the backend
uses `DEFAULT_MODEL`. Do not add backend model registry, custom provider adapters, retry/fallback
policies, or model-selection persistence.

Attachment upload capability metadata is separate from model construction:

```text
OPENDESIGN_ATTACHMENT_CAPABILITIES_JSON={"models":{"openai:gpt-5.4-mini":{"image":true,"pdf":true,"text":true}}}
```

## Run context defaults

If the frontend does not provide values, backend defaults are:

- `user_id`: `local-user`
- `organization_id`: `local-organization`
- `workspace_id`: `local-workspace`
- `project_id`: `local-project`
- `permissions`: `[]`
- `model`: backend `DEFAULT_MODEL`
- `web_search_enabled`: `false`
- `dlubal_knowledge_enabled`: `false`
- `enabled_mcp_servers`: `[]`
- `enabled_tool_groups`: `[]`
- `attachment_refs`: `[]`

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

Important semantics:

- connector enabled but zero enabled tools means no dynamic tools in the next run;
- enabled tools are passed as `enabled_tool_groups` in run context;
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
