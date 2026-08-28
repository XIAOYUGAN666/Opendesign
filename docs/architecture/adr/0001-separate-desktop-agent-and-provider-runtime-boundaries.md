# ADR 0001: Separate Desktop, Agent, and Provider runtime boundaries

## Context

OpenDesign combines a user-facing desktop application, local process supervision, an Agent runtime, and engineering-software adapters. These concerns have different authoritative state and failure modes:

- the React/assistant-ui frontend knows user intent and presentation state;
- Tauri knows local permissions, child processes, readiness, ports, logs, and local configuration paths;
- LangGraph Agent Server knows threads, runs, checkpoints, runtime context, tool execution, and interrupt/resume state;
- each FastMCP Provider knows its engineering-software API, session behavior, tool contract, and external-software errors.

Combining those responsibilities in one process or copying their state across layers would create competing sources of truth. Direct Python imports between independently deployable backend units would also bypass their runtime and protocol contracts.

## Decision

Keep Desktop/Tauri, Agent Server, and MCP Providers as separate runtime and protocol boundaries.

- The React frontend communicates directly with Agent Server through the LangGraph SDK/HTTP streaming APIs for threads, runs, and resume operations.
- The React frontend uses narrow, validated Tauri IPC for authorized local lifecycle and control-plane operations.
- Tauri owns Agent Server and approved Provider process supervision, local readiness and logs, and writing the official MCP connection configuration. It does not own model execution, LangGraph state, approval decisions, or MCP tool schemas.
- Agent Server is the only Agent application boundary. It owns Deep Agents composition, model and tool execution, checkpoints, and HITL interrupt/resume. It does not install, start, stop, or inspect private process state for Providers.
- Each Provider runs as an independent MCP server and owns its engineering-software adaptation. Providers do not own task state or cross-software orchestration.
- Agent Server and Providers communicate only through MCP. Independently deployable backend units do not import one another's code or share private runtime state.
- Tauri may use a narrow Provider control endpoint for server-level visibility, health, and lifecycle control, but that control plane does not replace MCP tool execution or Agent Server approval.

This decision preserves responsibility boundaries; it does not define OpenDesign's product in terms of Tauri, LangGraph, or FastMCP. A future technology replacement may implement the same product while retaining these ownership and protocol properties, or supersede this ADR explicitly.

## Consequences

Benefits:

- Every state and error has a layer that can know it authoritatively.
- Agent runs and external software adapters can evolve and fail independently.
- Desktop code cannot silently execute model tools, and Agent code cannot silently acquire general process-control authority.
- Protocol-level tests can verify IPC, LangGraph, and MCP boundaries without creating a private cross-layer runtime.

Costs:

- Local startup and shutdown require coordination across multiple processes.
- Connection configuration, readiness, and temporarily unavailable Providers must be handled explicitly.
- Features that cross boundaries need versioned contracts and integration tests rather than direct function calls.
- Operators must correlate logs from the Desktop host, Agent Server, Provider, and engineering software when diagnosing an end-to-end failure.

## Status

Accepted — 2026-08-28.
