# Desktop Architecture

Last verified: 2026-08-28

This document describes the current React/Vite frontend and Tauri v2 host under `apps/desktop`. Cross-container responsibilities and product direction remain defined by the repository-level architecture and product documents.

## Container boundary

The Desktop project contains two cooperating runtimes:

| Runtime | Owns | Does not own |
| --- | --- | --- |
| React/Vite webview | User input, presentation, component-local UI state, assistant-ui rendering, and approval/resume submission | Model execution, tools, LangGraph state, Provider processes, or engineering-software state |
| Tauri v2 host | Window capabilities, approved local process lifecycle, readiness, local logs, control tokens, and validated Agent MCP configuration writes | Agent orchestration, checkpoint state, MCP tool schemas, or Provider business behavior |

The frontend communicates directly with Agent Server for chat runtime operations. Tauri is a separate local control plane; it is not an Agent Server proxy.

## Frontend composition

`src/main.tsx` mounts `App`. `src/app/app.tsx` reads the two required Vite settings and renders a configuration error before runtime composition if they are invalid. `AppProviders` installs `ThemeProvider` and `ChatRuntimeProvider`; `AppRouter` currently renders one application root and one workspace route.

The current composition is:

```text
main.tsx
└─ App
   └─ AppProviders
      ├─ ThemeProvider
      └─ ChatRuntimeProvider
         └─ AppRouter
            └─ AppRootRoute
               ├─ DesktopShell / TitleBar / PrimarySidebarLayout
               └─ WorkspaceRoute
                  └─ WorkbenchLayout
                     ├─ ChatWorkspace
                     ├─ AuxiliaryPaneLayout
                     └─ BottomDockLayout / ChatComposer
```

The dependency direction is `app -> features -> shared`. Application routes may compose features and shared layout/components. A feature may use shared components, types, utilities, and application-configured clients. Shared code under `components`, `lib`, `stores`, `types`, and similar roots must not import a feature or `app`. Cross-feature composition belongs in `app`, not in direct feature-to-feature imports.

## Assistant runtime and threads

`ChatRuntimeProvider` uses the configured Agent Server URL in two places:

- `createAgentServerClient` creates the official LangGraph SDK `Client` used for thread operations.
- `useStreamRuntime` from `@assistant-ui/react-langchain` owns the assistant stream runtime for the configured assistant ID.

`createAgentServerThreadListAdapter` adapts Agent Server thread create, search, fetch, metadata update, archive, delete, pagination, and local title generation to assistant-ui's `RemoteThreadListAdapter`. The frontend does not introduce a second selected-thread or run state machine.

`ChatSubmissionProvider` initializes a remote thread before the first send, then delegates message submission to assistant-ui. Tool approval rendering in `components/assistant-ui/tool-fallback.tsx` uses assistant-ui's approval response when available and calls `resume({ approved })` for interrupt-backed approval. Runs, checkpoints, interrupts, and resume semantics remain owned by Agent Server and LangGraph.

## Frontend state ownership

| State | Current owner |
| --- | --- |
| Thread, message, composer, attachment, and run presentation state | assistant-ui runtime |
| Remote thread records and metadata | Agent Server through the thread adapter |
| First-send initialization guard | `ChatSubmissionProvider` |
| Theme preference | the small global Zustand theme store |
| Sidebar and auxiliary-pane visibility | local route/layout state |
| LangGraph run, checkpoint, and interrupt state | Agent Server, not copied into Desktop stores |
| Provider process, health, logs, and control token | Tauri local control plane |

Zustand is not a general server-state or Agent-state container. Add state at the narrowest layer that can authoritatively own it.

## Tauri composition and commands

`src-tauri/src/main.rs` only calls `opendesign_desktop_host::run()`. `src-tauri/src/lib.rs` is the composition root and registers all application commands through one `tauri::generate_handler!` invocation.

The current command surface includes Agent Server start plus Provider install/uninstall, start/stop, health refresh, tool listing/visibility, and log retrieval/clear operations. Files in `commands/` are async Tauri adapters that translate command arguments and results; lifecycle and configuration work lives under `services/`, while stable process and Provider value types live under `domain/`.

The main control-plane services are:

- `process_supervisor.rs`: tracks child handles, process trees, readiness probes, and per-process control tokens.
- `mcp_server_runtime_registry.rs`: selects the registered Provider adapter, coordinates lifecycle/readiness, and exposes snapshots.
- `mcp_server_logs.rs`: owns the in-memory Provider log buffer and event emission.
- `connector_instance_registry.rs`: owns stable installed connector instance IDs in application data.
- `agent_mcp_config.rs`: validates connector IDs and loopback HTTP endpoints, then atomically updates Agent Server MCP configuration.

Only the RFEM runtime adapter is registered today. The registry abstraction is present, but it is not evidence of a general installation or packaging system.

## MCP configuration writing

Before starting Agent Server, Tauri bootstraps the first-party RFEM connector and synchronizes `apps/backend/agent-server/.mcp.json`. Starting a registered RFEM Provider through Tauri also writes its ready loopback endpoint. The stored entry has the official `mcpServers.<connector-instance-id>` HTTP shape. Writes validate the connector instance ID, require `127.0.0.1`, preserve unrelated configuration keys, and use the connector registry's atomic write helper.

The configuration file expresses connection intent. Process health remains in Tauri, and runtime tool discovery remains in Agent Server. Stopping a Provider does not currently remove its MCP entry; an unavailable endpoint is handled during Agent Server discovery.

## IPC and error boundary

The Rust command surface is registered, but current React source does not call the lifecycle commands. Its only Tauri API use is the narrow window API in `TitleBar`. A future frontend integration must centralize typed command declarations and runtime-validate payloads and responses rather than assembling raw `invoke` calls in components.

Current commands frequently convert internal errors with `error.to_string()`. That is a current gap: user-facing IPC errors require a stable, safe mapping that preserves actionable categories without exposing commands, paths, environment values, control tokens, or secrets. Provider, Agent Server, and engineering-software errors must not be flattened into one shared state machine.

`domain/tool_manifest.rs`, `domain/permission_policy.rs`, and `services/secret_store.rs` are compiled modules but have no active callers in the current runtime. They are not evidence of an enforced tool manifest, permission policy, or secret-storage capability. Current Tauri capabilities in `capabilities/default.json` grant the main window core/window operations only.

## Current packaging and integration gaps

- `tauri.conf.json` sets `bundle.active` to `false` and declares no bundle icons or packaged sidecars.
- Agent Server and RFEM Provider commands resolve repository-relative paths and developer-installed runtimes; production installation, update, migration, and recovery flows are absent.
- React does not initiate or render Agent/Provider process lifecycle, health, logs, installation, or tool visibility even though Rust commands exist.
- Plugin and settings buttons have no completed management route or workflow; the auxiliary pane contains placeholder content.
- The control plane has one built-in Provider adapter and no verified second-provider packaging path.
- The Tauri test suite has a machine-specific unresolved `mcp_command_tests` startup failure recorded in the repository testing guide.

## Related documents

- [Desktop module entry](README.md)
- [Desktop design system](design-system.md)
- [Current system architecture](../../../docs/architecture/overview.md)
- [Development setup](../../../docs/development/setup.md)
- [Testing](../../../docs/development/testing.md)
