# Admin Feature Module

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-06-01
Scope: frontend

This module implements the local admin workbench for Dlubal knowledge indexing, RFEM MCP diagnostics, tool policy visibility, audit listing, and thread capability persistence.

## Scope

- `AdminPage` renders the local admin landing page.
- `KnowledgeAdminPage` manages Dlubal knowledge sources, source import, index jobs, and index status.
- `McpAdminPage` renders RFEM MCP config diagnostics, connection test, tool policies, and audit logs.
- `api.ts` owns typed calls to the auxiliary FastAPI app mounted by `langgraph.json` `http.app`.

## API Base URL

The default admin API base URL resolves in this order:

1. `VITE_OPENDESIGN_ADMIN_API_URL`
2. `VITE_LANGGRAPH_API_URL`
3. `http://127.0.0.1:2024`

## Role Guard

`src/main.tsx` only renders `/admin*` routes when:

```js
localStorage.getItem("app_role") === "admin"
```

This is a local workbench guard, not a production authentication system.

## Backend Endpoints

The module consumes:

- `/api/admin/knowledge/sources`
- `/api/admin/knowledge/sources/scan`
- `/api/admin/knowledge/sources/import`
- `/api/admin/knowledge/status`
- `/api/admin/knowledge/index/rebuild`
- `/api/admin/knowledge/index-jobs`
- `/api/admin/mcp/rfem`
- `/api/admin/mcp/rfem/test`
- `/api/admin/mcp/tools`
- `/api/admin/mcp/audit`
- `/api/threads/{thread_id}/capabilities`
