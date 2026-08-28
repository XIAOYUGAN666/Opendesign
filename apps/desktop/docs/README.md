# Desktop Host

Last verified: 2026-08-28

## Responsibility

`apps/desktop` is the Windows desktop host for OpenDesign. The React/Vite frontend captures user intent and renders assistant-ui threads, messages, streams, tool calls, attachments, and approval interactions. The Tauri v2 host owns window permissions and the local control plane for approved Agent Server and MCP Provider processes.

The frontend does not run models or tools and does not own LangGraph checkpoints, runs, interrupts, or Provider lifecycle state. Tauri does not own Agent orchestration, MCP tool schemas, or engineering-software behavior.

## Current entry points

- `src/main.tsx` mounts the React application.
- `src/app/app.tsx` validates Vite configuration and composes application providers and routes.
- `src/features/chat/components/chat-runtime-provider.tsx` creates the assistant-ui stream runtime and the Agent Server thread adapter.
- `src/app/routes/app/root.tsx` and `workspace.tsx` compose the current shell and chat workbench.
- `src-tauri/src/main.rs` delegates to the Rust library entry point.
- `src-tauri/src/lib.rs` is the Tauri composition root and the only command-registration site.

## Run

Install dependencies and create `apps/desktop/.env` with `VITE_LANGGRAPH_API_URL` and `VITE_LANGGRAPH_ASSISTANT_ID`. The Agent Server must already be reachable for the current chat UI.

```powershell
cd apps\desktop
npm ci
npm run tauri dev
```

Tauri starts Vite through `beforeDevCommand`; do not start another Vite server on port `1420`. See the repository [setup guide](../../../docs/development/setup.md) for the complete multi-process procedure.

## Verify

Run frontend checks from `apps/desktop`:

```powershell
npm run typecheck
npm test
npm run build
```

Run Rust checks separately from `apps/desktop/src-tauri`:

```powershell
cargo check
cargo test
```

The current machine-level status and known Rust test startup failure are recorded in the repository [testing guide](../../../docs/development/testing.md).

## Current limitations

- The React source connects directly to Agent Server but does not yet invoke the registered Tauri Agent/Provider lifecycle commands.
- The visible plugin and settings controls are placeholders; their management UI and settings flows are incomplete.
- Only the RFEM Provider has a registered Tauri runtime adapter.
- Tauri process launch uses repository-relative development paths, and `tauri.conf.json` currently has bundling disabled. Packaged sidecars and production installation/update flows are not implemented.
- The theme preference is held in memory and is not persisted between application runs.

## Further reading

- [Desktop Architecture](architecture.md)
- [Desktop Design System](design-system.md)
- [Current system architecture](../../../docs/architecture/overview.md)
- [Development setup](../../../docs/development/setup.md)
- [Testing](../../../docs/development/testing.md)
- [Scoped Desktop instructions](../AGENTS.md)
