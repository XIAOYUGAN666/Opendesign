# `create_deep_agent(...)` parameter adapters

Last verified: 2026-08-28

`app/agent/params/` maps OpenDesign's current Agent configuration onto official Deep Agents `create_deep_agent(...)` keyword arguments. [`assembly.py`](assembly.py) only collects factory outputs, and [`coverage.py`](coverage.py) is the executable inventory of the official signature and current ownership. This package is not a product workflow router, domain selector, connector framework, or custom runtime.

## Coverage groups

The names and status below are defined by `PARAMETER_COVERAGE` in `coverage.py`.

| Status | Parameters | Meaning |
| --- | --- | --- |
| `active` | `model`, `tools`, `system_prompt`, `middleware`, `subagents`, `skills`, `memory`, `permissions`, `backend`, `context_schema` | `assembly.py` passes values produced by the owning adapters. These names make up `ACTIVE_CREATE_DEEP_AGENT_PARAM_NAMES`. |
| `omitted_default` | `interrupt_on`, `response_format`, `state_schema`, `debug`, `name`, `cache` | Assembly deliberately omits them and relies on official behavior. Dynamic per-batch approval makes a static top-level `interrupt_on` unsafe; approval middleware contributes its own state schema. |
| `runtime_owned` | `checkpointer`, `store` | LangGraph Agent Server owns production provisioning; application assembly does not pass either value. |

`validate_assembled_params(...)` rejects unknown, missing-active, or unexpected kwargs. The root package mirrors all 18 official parameter names; only `__init__.py`, `assembly.py`, `coverage.py`, this README, and those parameter directories belong at the root.

## Maintenance rules

- Keep new behavior within an official parameter extension point. Do not add a parallel configuration model, streaming protocol, state machine, workflow router, or Provider lifecycle layer.
- Keep `assembly.py` synchronous and limited to kwargs collection and validation.
- Keep parameter `__init__.py` files as import-only facades. Put schemas, policy, factories, and implementation details in concrete modules.
- Prefer official LangChain, LangGraph, Deep Agents, and `langchain-mcp-adapters` abstractions.
- Keep runtime MCP discovery in middleware. Do not statically register Provider tools, import Provider Python packages, or accept process commands or standalone credential fields (`headers`, `auth`, `oauth`) through Agent configuration. Current loopback URL validation does not reject embedded userinfo; do not use it for credentials, and keep this limitation explicit until source enforcement exists.
- Leave checkpoint and Store lifecycle to the Agent Server runtime. Middleware may consume `runtime.store`; it must fail closed when the Store is unavailable.
- Keep mounted `/skills/` and `/memories/` resources read-only to the Agent.

## Enforced boundaries

- [`tests/agent/test_params.py`](../../../tests/agent/test_params.py) checks the official 18-name coverage, exact active kwargs, middleware order, runtime-owned omissions, backend mounts, permissions, and registered subagent.
- [`tests/agent/test_params_package_boundaries.py`](../../../tests/agent/test_params_package_boundaries.py) checks facade-only `__init__.py` files and public imports.
- [`tests/agent/test_agent_export.py`](../../../tests/agent/test_agent_export.py) checks that the module assembles and compiles the graph once at import.
- [`tests/test_langgraph_config.py`](../../../tests/test_langgraph_config.py) checks that `langgraph.json` exports only `app/agent/agent.py:agent`.
- [`tests/agent/test_schemas.py`](../../../tests/agent/test_schemas.py) checks the exact strict Runtime Context contract.

Run the focused boundary suite from `apps/backend/agent-server`:

```powershell
uv run python -m pytest -q tests/agent/test_params.py tests/agent/test_params_package_boundaries.py tests/agent/test_agent_export.py tests/test_langgraph_config.py tests/agent/test_schemas.py
```
