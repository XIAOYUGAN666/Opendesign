# Desktop instructions

These instructions apply to `apps/desktop/**`. Read [Desktop Architecture](docs/architecture.md) before changing runtime boundaries; use [Design System](docs/design-system.md) for theme and shared-component work.

## Responsibilities

- React/Vite owns user intent, UI composition, assistant-ui presentation, and approval/resume submission. It must not run models or tools, copy LangGraph state, manage Provider processes, or access engineering software directly.
- Tauri owns window permissions and approved local Agent/Provider lifecycle, readiness, logs, control tokens, and validated MCP configuration writes. It must not own Agent orchestration, MCP tool schemas, or engineering behavior.

## Frontend structure and state

- Keep dependency direction `app -> features -> shared`. Shared roots must not import `features` or `app`; features must not import `app` or another feature. Compose cross-feature behavior in `app`.
- Keep component-local state local. assistant-ui owns thread/message/run presentation, Agent Server owns runs/checkpoints/interrupts, and Tauri owns process state. Use Zustand only for genuine application-wide client state; do not duplicate authoritative remote state.
- Put server clients and request adapters in the owning feature's `api/`; keep shared components feature-agnostic.

## Tauri and IPC

- Keep `src-tauri/src/lib.rs` as the composition root and sole command-registration site. Commands must be thin adapters; put lifecycle/configuration work in services and stable local types/policies in domain modules.
- Expose only narrow commands. Centralize frontend IPC declarations, use typed payloads, and runtime-validate all untrusted command inputs and responses. Components must not assemble ad hoc `invoke` payloads.
- Validate identifiers, paths, endpoints, and scopes at the trusted Rust boundary. Do not expose general shell or process execution to the webview.
- Map internal failures to stable, safe IPC errors. Preserve useful error ownership, but never return secrets, control tokens, environment values, raw commands, or unnecessary local paths to the frontend.

## Verification

For frontend changes, run from `apps/desktop`:

```powershell
npm run typecheck
npm test
npm run build
```

For Tauri changes, also run from `apps/desktop/src-tauri`:

```powershell
cargo check
cargo test
```

For documentation-only changes, run the relevant link/governance check from the repository root and `git diff --check -- apps/desktop/AGENTS.md apps/desktop/docs`.
