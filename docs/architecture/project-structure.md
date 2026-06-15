# 项目结构

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-06-15
Review Due: 2026-06-28
Scope: cross-cutting

当前仓库是前后端一体项目，核心运行态由 Vite Web UI、LangGraph Agent Server、Deep Agents backend 和 auxiliary FastAPI API 组成。

## 顶层目录

```text
.
├── backend/
│   ├── app/
│   │   ├── agent/
│   │   ├── api/
│   │   ├── attachments/
│   │   ├── core/
│   │   ├── integrations/
│   │   ├── knowledge/
│   │   └── mcp_runtime/
│   ├── skills/
│   ├── tests/
│   └── requirements.txt
├── docs/
├── e2e/
├── src/
├── langgraph.json
├── package.json
└── vite.config.ts
```

## Backend

```text
backend/app/agent/
├── graph.py                 # Agent Server graph factory
├── coordinator/
│   ├── __init__.py          # public coordinator exports
│   ├── factory.py           # build_opendesign_coordinator
│   ├── backends.py          # CompositeBackend / attachments backend
│   ├── context.py           # OpenDesignRunContext
│   ├── hitl.py              # interrupt_on and RuntimeMcpToolPolicy
│   ├── middleware.py        # run-scoped dynamic MCP middleware
│   ├── modeling.py          # configurable model middleware
│   ├── prompts.py           # static coordinator system prompt
│   ├── state.py             # OpenDesignCoordinatorState
│   ├── subagents.py         # Deep Agents declarative subagents
│   └── tools.py             # tool grouping / capability middleware
├── rag/
│   └── knowledge.py
├── runtime/
│   └── persistence.py
backend/app/core/
├── __init__.py
└── settings.py              # AppSettings / env loading
backend/app/capabilities/
├── catalog.py               # shared LangChain tool catalog / descriptors
├── factory.py               # capability catalog construction
├── mcp.py                   # MCP loading and control tools
├── policy.py                # generic read-only / high-risk helpers
└── web.py                   # web search tools
```

- `backend/app/agent/coordinator/` - current Deep Agents coordinator mainline.
- `backend/app/agent/runtime/` - LangGraph persistence glue only.
- `backend/app/core/` - application settings and environment loading.
- `backend/app/capabilities/` - shared LangChain tool catalog, MCP loading, web tools, and tool risk policy.
- Model selection uses LangChain runtime context middleware in `coordinator/modeling.py`; there is no backend model registry package.

旧的自研 `tasks.py`、`todos.py`、`team.py`、`compact.py`、`prompting.py`、`context.py` 和
`agent/tools/` 等文件不再是当前主线源码；若在 `__pycache__` 中看到同名 `.pyc`，不要据此编写文档或实现。

## Auxiliary API

```text
backend/app/api/
├── app.py
└── routers/
    ├── attachments.py
    ├── health.py
    ├── knowledge_admin.py
    ├── mcp_runtime_connectors.py
    ├── thread_capabilities.py
    └── thread_mcp.py
```

## MCP Runtime

```text
backend/app/mcp_runtime/
├── adapters/
│   ├── remote_http.py
│   └── rfem.py
├── manifests/
│   └── rfem.yaml
├── catalog.py
├── manifest.py
├── profiles.py
├── service.py
└── thread_settings.py
```

## Skills

Deep Agents skills live under `backend/skills/*/SKILL.md`:

- `attachment-analysis`
- `dlubal-rfem`
- `engineering-reporting`
- `knowledge-citation`
- `rfem-approval-safety`
- `rfem-modeling`

## Frontend

```text
src/
├── main.tsx
├── features/
│   ├── admin/
│   ├── chat/
│   │   ├── ChatLayout.tsx
│   │   ├── components/
│   │   ├── extensions/attachments/
│   │   ├── lib/
│   │   └── tools/
│   └── connectors/
└── test/
```

`src/features/chat/lib/deepAgentStream.ts` 是前端读取 Deep Agents state 的关键文件。

## Tests

- Backend pytest：`backend/tests`
- Frontend Vitest：`src/test`
- Agent Server E2E：`e2e/chat-runtime-e2e.spec.ts`

常用命令：

```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests -q
npm test
npm run build
npm run agent:check
```
