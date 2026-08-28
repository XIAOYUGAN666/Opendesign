# Current Architecture

Last verified: 2026-08-28

This document describes the runtime that exists in the repository at the verification date. Product direction is defined separately in `docs/PRODUCT_POSITIONING.md`; planned containers and capabilities are not current architecture.

## System context

OpenDesign is currently a Windows desktop engineering-agent application composed of a React/Vite webview, a Tauri v2 local host, a LangGraph Agent Server, and an independently packaged Dlubal RFEM FastMCP Provider. The React frontend is the user-facing task surface. It connects directly to Agent Server for threads, runs, streaming, and resume operations. Tauri is a separate local control plane for approved processes, local health, logs, permissions, and MCP connection configuration.

The only implemented real engineering-software Provider is Dlubal RFEM. The Provider translates MCP calls into the installed RFEM API and returns the software's real results and errors. OpenDesign is not redefined around these current implementation choices; they are the present means of delivering the product direction.

## Runtime containers

| Container | Current implementation | Runtime responsibility |
| --- | --- | --- |
| Desktop frontend | React 19, Vite, assistant-ui, `@assistant-ui/react-langchain`, and `@langchain/langgraph-sdk` under `apps/desktop/src/` | Captures user intent and renders task, message, stream, tool-call, and approval UI. It creates a LangGraph SDK client and stream runtime using the configured Agent Server URL. |
| Tauri local host | Rust/Tauri v2 under `apps/desktop/src-tauri/` | Registers narrow IPC commands; supervises the local Agent Server and approved MCP Provider processes; performs readiness checks; holds process/log state; and writes validated loopback MCP connection entries. |
| Agent Server | LangGraph Agent Server and a compiled Deep Agent under `apps/backend/agent-server/` | Owns graph execution, threads, runs, checkpoints, runtime context, middleware, tool selection, and interrupt/resume behavior. It discovers MCP tools at runtime. |
| Dlubal RFEM Provider | Independent FastMCP package under `apps/backend/mcp-providers/dlubal-rfem/` | Owns RFEM API adaptation, provider lifecycle/session behavior, tool declarations, input/output schema, annotations, and RFEM-specific errors. It serves MCP over loopback HTTP at `/mcp`. |
| RFEM 6 | External engineering software | Owns the engineering model and other live software state. The Provider reads or changes that state through the installed Dlubal API. |

```mermaid
flowchart LR
    User[User] --> UI[React + assistant-ui webview]
    UI -->|LangGraph SDK HTTP and streams| Agent[LangGraph Agent Server]
    UI -->|typed Tauri IPC| Tauri[Tauri local control plane]
    Tauri -->|spawn and supervise| Agent
    Tauri -->|spawn, health, logs, visibility| Provider[Dlubal RFEM FastMCP Provider]
    Tauri -->|write validated mcpServers entry| Config[agent-server/.mcp.json]
    Config -->|runtime config snapshot| Agent
    Agent -->|MCP tools/list and tools/call over loopback HTTP| Provider
    Provider -->|Dlubal Python API| RFEM[RFEM 6]
```

## Responsibility and state ownership

| State or decision | Owner | Current boundary |
| --- | --- | --- |
| Component-local presentation and interaction state | Desktop frontend | React and assistant-ui render the current server state; they do not execute model tools or create a second Agent state machine. |
| Task messages, runs, graph state, checkpoints, interrupts, and resumes | Agent Server/LangGraph | The frontend addresses Agent Server threads directly. Tauri and Providers do not copy this state. |
| Per-run model/runtime context and Agent middleware state | Agent Server | `AgentRuntimeContext` is validated in the Agent package and passed to the compiled Deep Agent. |
| Local child processes, readiness, ports, lifecycle logs, and control tokens | Tauri | These are local control-plane facts and are not exposed as Agent state or Provider schema. |
| MCP connection configuration | Tauri writes; Agent Server reads | Tauri writes `apps/backend/agent-server/.mcp.json` entries under `mcpServers` using a stable connector instance ID and validated `127.0.0.1` HTTP endpoint. Agent Server validates and consumes that file; it does not read Tauri's process registry. |
| MCP tool identity and run-scoped discovery registry | Agent Server | Runtime middleware uses `langchain-mcp-adapters` to discover the tools visible from configured servers and prefixes names with the connector instance ID. |
| Tool descriptions, schemas, tags, and risk annotations | Provider | FastMCP exports the Provider's typed declarations. Tauri may toggle server-level visibility, and Agent Server may apply approval policy, but neither owns a duplicate tool schema. |
| RFEM model, selection, and other live engineering state | RFEM, accessed through the Provider | Live state is queried when needed. It is not inferred from Desktop UI state or persisted as a second authoritative copy. |

## Allowed communication paths

- Desktop frontend to Agent Server: direct LangGraph SDK/HTTP communication for thread operations and assistant streaming. The current `ChatRuntimeProvider` passes `langGraphApiUrl` to both the SDK client and `useStreamRuntime`.
- Desktop frontend to Tauri: registered, narrow Tauri commands for local lifecycle and control-plane operations. The current Rust host registers Agent start and Provider install/start/stop/health/tool-visibility/log commands; the current React `src/` does not yet invoke those lifecycle commands.
- Tauri to Agent Server: local process spawn, readiness supervision, and MCP configuration-file preparation. Tauri does not call model tools or own LangGraph run state.
- Tauri to Provider: local process lifecycle, health checks, log capture, and the Provider's bearer-protected visibility control route. Tauri does not define MCP tool input/output schema.
- Agent Server to Provider: official MCP through `langchain-mcp-adapters`, using local loopback HTTP endpoints read from `.mcp.json`. Agent Server does not import Provider Python packages.
- Provider to RFEM: the Dlubal Python API and provider-local worker/session adapters.

No current path authorizes the frontend to call RFEM directly, the Agent Server to manage Provider processes, a Provider to access LangGraph checkpoints, or backend deployable units to import one another's code.

## Current core flow

1. Tauri exposes `start_agent_server` and approved Provider control commands. Before spawning Agent Server, `start_agent_server` bootstraps the first-party RFEM connector and synchronizes its MCP connection configuration.
2. When the RFEM Provider is started through Tauri and passes its `/mcp` readiness check, Tauri writes an atomic `.mcp.json` entry shaped as `mcpServers.<connector-instance-id> = { "type": "http", "url": "http://127.0.0.1:<port>/mcp" }`. Uninstall removes that connector entry. Stopping the process does not currently remove the entry, so runtime discovery must tolerate an unavailable endpoint.
3. `apps/backend/agent-server/langgraph.json` exports `app/agent/agent.py:agent`. Importing that module assembles supported parameters and creates one compiled graph with `create_deep_agent(...)` for the Agent Server process.
4. The Desktop frontend creates a LangGraph SDK client and assistant-ui stream runtime against the configured Agent Server URL. User messages and resumes therefore go directly from the webview to Agent Server rather than being proxied through Tauri.
5. At a model call, `RuntimeMCPToolsMiddleware` reads a validated snapshot of `.mcp.json`, creates official multi-server MCP clients, calls runtime tool discovery, and merges discovered tools with the Agent's native tools. Discovery failures leave that Provider unavailable for the call rather than converting Tauri process state into Agent state.
6. The MCP adapter prefixes each discovered tool with its stable connector instance ID. Duplicate names or collisions with native tools fail explicitly. Before an MCP tool call, the run-scoped registry supplies the discovered Provider tool to the Agent execution path.
7. The RFEM Provider validates MCP input, executes the appropriate health, API-inspection, or RFEM-script adapter, and returns structured output or a Provider/RFEM error. Modifying operations are subject to Agent Server approval and LangGraph interrupt/resume handling; Tauri visibility is not a substitute for that run-level decision.

## Current integration gaps

- `api-server` is absent. There is no current local FastAPI business-data service, business database, authentication service, or business-task container in this runtime.
- The current React `apps/desktop/src/` task surface connects to Agent Server but does not call the registered Tauri lifecycle and connector-management commands. Those Rust commands and services exist without a completed current-frontend integration.
- Dlubal RFEM is the only real engineering-software Provider. A second real Provider and a real cross-software end-to-end workflow have not been implemented and verified.
- Automated RFEM Provider tests cover contracts, validation, visibility, and mocked adapters, but they do not establish a completed real RFEM end-to-end run in this workspace.
- MCP runtime registration is currently specialized around the first-party RFEM server even though Agent Server can consume multiple validated MCP entries.
- A stopped Provider can remain declared in `.mcp.json`; Agent Server handles this as discovery-time unavailability. The config file is connection intent, not authoritative process-health state.

## Module details

- Desktop frontend: `apps/desktop/src/features/chat/components/chat-runtime-provider.tsx`, `apps/desktop/src/features/chat/api/agent-server-client.ts`, and `apps/desktop/src/features/chat/api/agent-server-thread-list-adapter.ts`.
- Tauri composition and commands: `apps/desktop/src-tauri/src/lib.rs`, `apps/desktop/src-tauri/src/commands/agent_server.rs`, and `apps/desktop/src-tauri/src/commands/mcp_servers.rs`.
- Tauri process and MCP configuration services: `apps/desktop/src-tauri/src/services/process_supervisor.rs`, `apps/desktop/src-tauri/src/services/mcp_server_runtime_registry.rs`, and `apps/desktop/src-tauri/src/services/agent_mcp_config.rs`.
- Agent composition: `apps/backend/agent-server/langgraph.json`, `apps/backend/agent-server/app/agent/agent.py`, and `apps/backend/agent-server/app/agent/params/assembly.py`.
- Runtime MCP discovery: `apps/backend/agent-server/app/agent/params/middleware/runtime_mcp.py` and `runtime_mcp_config.py` in the same directory.
- RFEM Provider: `apps/backend/mcp-providers/dlubal-rfem/dlubal_rfem_mcp/server.py`, `tools.py`, `session.py`, `script_runner.py`, and `introspection/`.
- Durable boundary decisions: [ADR 0001](adr/0001-separate-desktop-agent-and-provider-runtime-boundaries.md) and [ADR 0002](adr/0002-use-runtime-mcp-discovery-and-provider-owned-schemas.md).
