# Agent Server instructions

Scope: `apps/backend/agent-server/**`

- This project owns the LangGraph graph, run/thread/checkpoint semantics, Runtime Context, middleware, model calls, runtime tool selection, and interrupt/resume behavior. Do not copy that state into Desktop, Tauri, or a Provider.
- Extend the Agent only through official LangChain, LangGraph, Deep Agents, and `langchain-mcp-adapters` extension points. Keep `app/agent/params/` an adapter for `create_deep_agent(...)`, not a workflow router or custom runtime.
- Runtime MCP may consume only validated `.mcp.json` `mcpServers` entries using loopback HTTP URLs and `http`/`sse` transport. Reject remote endpoints, `stdio`, process commands, environment data, independent credential fields (`headers`, `auth`, `oauth`), and tool visibility lists. Current URL validation does not reject userinfo in an otherwise loopback URL; do not add or use URL-embedded credentials, and keep this limitation explicit until source enforcement exists.
- Do not install, start, stop, supervise, or health-check MCP Provider processes. Do not import Provider packages or redefine their tool schemas.
- Use this project's own Python 3.12.10 environment, `pyproject.toml`, `uv.lock`, `.venv`, and `.env`. Do not create a shared backend or repository-root Python environment.
- Keep Agent secrets in the ignored `.env`; never write credentials to source, tracked configuration, tests, logs, skills, or memory resources.
- Keep `skills/` and `memories/` as instruction resources, not Python modules or callable tools, and preserve their read-only Agent mounts.

Verify focused Agent contracts from this directory:

```powershell
uv run python -m pytest -q tests/agent tests/test_langgraph_config.py tests/settings
```

Before completing any Agent Server change, run the full suite:

```powershell
uv run python -m pytest -q
```
