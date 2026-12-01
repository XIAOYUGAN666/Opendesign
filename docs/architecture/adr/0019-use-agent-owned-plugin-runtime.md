# ADR 0019: Use an Agent Server-owned plugin runtime

- Status: Accepted
- Scope: Official marketplace, package installation and setup, Skills, MCP and approvals

## Context

Plugin installation, enablement and per-chat tool availability have separate lifecycles. Local software adapters also need to ship their own setup, dependency and native component changes. The accepted design is recorded in the [plugin runtime Spec](https://github.com/XIAOYUGAN666/Opendesign/blob/0e52981b257d09407c97ff9e038227abf64cf095/docs/superpowers/specs/2026-11-11-codex-style-plugin-runtime-design.md). The [current architecture](../overview.md) describes implementation status during the cutover.

## Decision

- Agent Server owns the official marketplace, verified version cache, installation and recovery records, enablement and approval preferences, Skills and MCP. The Desktop plugin page uses scoped Agent management HTTP. Tauri owns Agent process lifecycle and native input to Windows Credential Manager.
- Official portable packages carry signed setup entrypoints and software-specific behavior. Agent Server runs setup as short-lived local processes and receives versioned JSONL. A declared component step may request Windows UAC within the same operation. Ordinary steps use the current user. API keys for setup travel through a separate one-time anonymous pipe.
- Agent Server starts package-local stdio MCP servers and connects directly to remote HTTPS MCP servers. OAuth uses public clients. Thread-scoped MCP sessions and Run admission remain separate from installation. An invalidated tool binding fails through the normal tool result path.
- The cutover replaces the old Tauri plugin Host and its generated contracts. Keep ordinary chat history and use the existing execution journal to settle already-dispatched calls. Installed packages are reinstalled from the official market. An already authorized Windows credential may be read at the same signed slot during cutover. Normal uninstall clears plugin data and credentials.

## Consequences

The plugin package owns native software detection, dependency selection, Bridge setup and component cleanup. Agent Server provides one management contract. Live implementation and native acceptance are recorded after the corresponding code and test changes.
