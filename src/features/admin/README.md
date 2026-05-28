# Admin Feature Module

This module implements the local admin workbench for Dlubal knowledge indexing
and RFEM MCP operations.

## Scope
- `AdminPage` loads and renders knowledge sources, index jobs, RFEM MCP config,
  tool policies, and audit logs.
- Source scanning and full index rebuild actions call FastAPI routes mounted
  into the LangGraph Agent Server through `langgraph.json` `http.app`.
- The default admin API base URL follows `VITE_LANGGRAPH_API_URL`, then falls
  back to `http://127.0.0.1:2024`. `VITE_OPENDESIGN_ADMIN_API_URL` can override
  it for diagnostics.

## Entry
- `index.ts` exposes the module-level metadata contract.
- `api.ts` owns typed admin API calls.
