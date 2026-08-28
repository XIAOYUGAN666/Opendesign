Last verified: 2026-08-28

# Agent Server

## Responsibility

`apps/backend/agent-server` is the LangGraph application boundary. It exports one compiled Deep Agent, owns graph execution and Agent state semantics, selects models and tools from validated runtime context, discovers MCP tools at run time, and applies interrupt/resume approval policy.

It does not install, start, stop, or supervise MCP Provider processes. Those lifecycle concerns belong to the Desktop Host; this service only consumes validated local MCP connection configuration and the MCP protocol.

## Run

From the repository root, enter this project and use its own `uv` environment. Repository policy is Python 3.12.10.

```powershell
cd apps/backend/agent-server
uv sync
Copy-Item .env.example .env
uv run langgraph dev --no-browser --host 127.0.0.1 --port 2024
```

Set `OPENAI_API_KEY` and `DEEPSEEK_API_KEY` in the ignored `.env` before importing the graph. The Desktop development command does not implicitly start this server.

## Configuration

| Source | Current contract |
| --- | --- |
| [`langgraph.json`](../langgraph.json) | Registers only `agent`, exported from `./app/agent/agent.py:agent`, and loads `.env`. |
| [`.env.example`](../.env.example) | Documents model, Neo4j, and LangSmith environment variables without credentials. `TAVILY_API_KEY` is optional at runtime; without it, the native `web_search` tool is not registered. |
| [`.mcp.example.json`](../.mcp.example.json) | Shows the accepted `mcpServers` shape for isolated diagnosis. The normal `.mcp.json` write path is owned by Tauri. |
| [`app/agent/params/coverage.py`](../app/agent/params/coverage.py) | Records which official `create_deep_agent(...)` parameters are active, defaulted, or runtime-owned. |

Runtime MCP accepts only loopback HTTP URLs with `http` or `sse` transport. It rejects remote URLs, `stdio`, independent credential fields (`headers`, `auth`, `oauth`), commands, environment data, and tool visibility fields. Current URL validation checks only scheme and hostname, so it does not reject userinfo embedded in an otherwise loopback URL; do not place credentials in the URL, and treat this as a current validation limitation.

## Verify

Run the complete Agent Server suite from this directory:

```powershell
uv run python -m pytest -q
```

The suite covers graph export, parameter boundaries, Runtime Context, model and native-tool selection, runtime MCP discovery, approval/HITL behavior, the knowledge-graph subagent contract, and failure paths. Tests marked `live_knowledge_graph` require local Neo4j and real provider credentials and are skipped when that environment is unavailable.

## Current resources

- [`skills/rfem-timber-engineering/SKILL.md`](../skills/rfem-timber-engineering/SKILL.md) is the only built-in domain skill. It supplies RFEM timber-engineering instructions; it is not a callable tool or workflow engine.
- [`memories/AGENTS.md`](../memories/AGENTS.md) is the current manually maintained memory resource, mounted read-only at `/memories/AGENTS.md`.

## Further reading

- [Agent Server architecture](architecture.md)
- [`params/` maintenance contract](../app/agent/params/README.md)
- [System architecture](../../../../docs/architecture/overview.md)
- [Development setup](../../../../docs/development/setup.md)
- [Testing](../../../../docs/development/testing.md)
- [Troubleshooting](../../../../docs/development/troubleshooting.md)
