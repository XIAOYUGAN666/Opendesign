# 项目结构

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-06-14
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
│   │   ├── integrations/
│   │   ├── knowledge/
│   │   ├── mcp_runtime/
│   │   └── runtime/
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
├── deep/
│   ├── __init__.py          # build_opendesign_deep_agent
│   ├── backends.py          # CompositeBackend / attachments backend
│   ├── context.py           # OpenDesignRunContext
│   ├── hitl.py              # interrupt_on and RuntimeMcpToolPolicy
│   ├── mcp.py               # run-scoped dynamic MCP middleware
│   ├── modeling.py          # configurable model middleware
│   ├── state.py             # OpenDesignDeepAgentState
│   ├── subagents.py         # Deep Agents declarative subagents
│   └── tools.py             # tool grouping / capability middleware
├── rag/
│   └── knowledge.py
├── runtime/
│   ├── modeling.py
│   └── persistence.py
└── tools/
    ├── capabilities.py
    ├── mcp.py
    ├── registry.py
    └── web_search.py
```

旧的自研 `tasks.py`、`todos.py`、`team.py`、`compact.py` 等文件不再是当前主线源码；若在 `__pycache__` 中看到同名 `.pyc`，不要据此编写文档或实现。

## Auxiliary API

```text
backend/app/api/
├── app.py
└── routers/
    ├── attachments.py
    ├── health.py
    ├── knowledge_admin.py
    ├── mcp_runtime_connectors.py
    ├── models.py
    ├── thread_capabilities.py
    ├── thread_mcp.py
    └── thread_model_selection.py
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
