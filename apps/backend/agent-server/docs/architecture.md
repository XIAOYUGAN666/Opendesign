Last verified: 2026-08-28

# Agent Server architecture

Scope: `apps/backend/agent-server`

## Composition and lifecycle

[`langgraph.json`](../langgraph.json) exports one graph named `agent` from [`app/agent/agent.py`](../app/agent/agent.py). Importing that module loads the fixed model environment, synchronously assembles the supported kwargs, and calls `create_deep_agent(...)` once. The resulting compiled graph is reused by the Agent Server process.

[`app/agent/params/`](../app/agent/params/README.md) is an adapter for official `create_deep_agent(...)` parameters. `assembly.py` is the only kwargs aggregation point; each parameter package owns the implementation for its official extension point. This package is not a product workflow router, connector framework, or separate Agent runtime.

The assembly passes `model`, `tools`, `system_prompt`, `middleware`, `subagents`, `skills`, `memory`, `permissions`, `backend`, and `context_schema`. It does not pass a top-level `interrupt_on`. `checkpointer` and `store` are also not passed: production provisioning belongs to the LangGraph Agent Server runtime. The active `CompositeBackend` uses `StateBackend` for ordinary Agent files and read-only `FilesystemBackend` mounts for skills and memory.

## Runtime Context and model selection

`AgentRuntimeContext` is strict, forbids extra fields, and contains exactly:

| Field | Type and default | Effect |
| --- | --- | --- |
| `model` | allowed model ID or `None` | Selects the model per model call; `None` resolves to `deepseek:deepseek-v4-flash`. |
| `reasoning_effort` | supported effort or `None` | Validated against the selected model, then bound with provider-specific arguments. |
| `web_search_enabled` | `bool`, default `false` | Exposes the optional native `web_search` tool to the model for that runtime. |
| `user_time_zone` | valid IANA zone or `None` | Adds current user-local time context through middleware. |
| `approval_mode` | `manual`, `auto`, `skip`, or `None` | Overrides the approval mode for the active run when present. |

The model catalog currently allows `deepseek:deepseek-v4-flash`, `deepseek:deepseek-v4-pro`, `openai:gpt-5.6-luna`, and `openai:gpt-5.4-nano`. Unknown models and unsupported reasoning efforts fail validation; there is no silent fallback from an invalid request. `OPENAI_API_KEY` and `DEEPSEEK_API_KEY` are required when the graph module loads.

## Tools, skills, memory, and subagents

The startup `tools=` parameter contains only native LangChain tools. At present that means `web_search`, and only when `TAVILY_API_KEY` is configured; runtime middleware hides it unless `web_search_enabled=true`.

Runtime MCP tools are discovered separately and are never copied into the startup tool list. Deep Agents skills are instruction resources mounted from `/skills/`, not callable tools. The current memory source is `/memories/AGENTS.md`; filesystem permissions deny Agent writes to both `/skills/**` and `/memories/**`.

One `knowledge-graph-researcher` subagent is registered for bounded, read-only evidence research. It isolates Neo4j retrieval and graph-query context, returns a structured `ResearchResult`, and uses its own call, retry, and deadline limits. Registration does not make Neo4j available: live use still depends on the configured local Neo4j service and provider credentials.

## Runtime MCP discovery

[`runtime_mcp_config.py`](../app/agent/params/middleware/runtime_mcp_config.py) reads the ignored `.mcp.json` file and validates its official `mcpServers` object. A server key must be a stable `ci_` connector instance ID followed by 32 lowercase hexadecimal characters; `dlubal_rfem` remains a logged legacy migration key. Connections must use `http` or `sse` transport and an `http://127.0.0.1` or `http://localhost` URL. Lifecycle and credential fields such as `command`, `args`, `env`, `headers`, `auth`, and `oauth` are rejected, as are `allowedTools` and `disabledTools`.

[`runtime_mcp.py`](../app/agent/params/middleware/runtime_mcp.py) uses `MultiServerMCPClient` with prefixed tool names. It discovers visible tools for a run, records their native and adapter identities plus Provider annotations, injects them for model calls, and only overrides execution for tools present in that run's registry. Connector failures are isolated; missing prefixes and name collisions fail explicitly. The registry is refreshed before an external tool call.

The Agent Server does not know Provider commands, working directories, process IDs, ports allocated by the host, or environment secrets. It neither manages Provider processes nor derives authorization from Desktop-private state.

## Approval and interrupt/resume

`ApprovalPolicyMiddleware` evaluates runtime-discovered MCP calls and trusted Agent-owned reserved actions. Stored tool policy and the validated runtime `approval_mode` select deterministic routes; auto mode allows annotated read-only calls and reviews other MCP calls. An unavailable Store falls back to the ordinary `ask` policy, and a reviewer failure requires human approval.

For each model-produced batch, the middleware builds a fresh official `HumanInTheLoopMiddleware` configuration containing only calls whose outcome is `human_required`. The only emitted decisions are `approve` and `reject`; `edit` is not supported. A mixed batch produces one official interrupt, and no call in that batch executes before resume. After resume, the final tool gate matches the call ID, connector identity, tool name, current registry, policy, evaluation, and exact approval resolution before execution. Blocked, denied, rejected, stale, ambiguous, or unavailable calls return safe tool errors.

## Evidence in tests

- [`test_agent_export.py`](../tests/agent/test_agent_export.py) proves module-load assembly and one compilation.
- [`test_params.py`](../tests/agent/test_params.py) and [`test_params_package_boundaries.py`](../tests/agent/test_params_package_boundaries.py) enforce official parameter coverage, package shape, mounts, permissions, middleware ordering, and active kwargs.
- [`test_schemas.py`](../tests/agent/test_schemas.py) enforces the exact Runtime Context fields and strict validation.
- [`test_runtime_mcp_config.py`](../tests/agent/test_runtime_mcp_config.py) and [`test_runtime_mcp_middleware.py`](../tests/agent/test_runtime_mcp_middleware.py) enforce connection restrictions, discovery identity, run isolation, and execution boundaries.
- [`test_approval_hitl.py`](../tests/agent/test_approval_hitl.py) and [`test_approval_hitl_integration.py`](../tests/agent/test_approval_hitl_integration.py) enforce batch `approve`/`reject` interrupts and the post-resume gate.
- [`test_subagent_stream.py`](../tests/agent/test_subagent_stream.py) enforces the knowledge-graph subagent registration and structured response behavior.
