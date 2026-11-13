# ADR 0013: Use a Tauri-hosted plugin runtime

- Status: Superseded by [ADR 0019](0019-use-agent-owned-plugin-runtime.md)
- Date: 2026-09-12
- Scope: Desktop plugin delivery, connector lifecycle and Agent MCP attachment

## Context

Desktop needs to install a trusted, self-contained engineering adapter without exposing process commands or credentials to its WebView. Installation, process readiness, Agent attachment and engineering-software readiness are different facts with different failure modes. The first package is Dlubal RFEM; the product boundary remains open to other engineering software.

This decision describes accepted target architecture. It does not prove a plugin runtime exists. Current implementation and evidence remain in [current status](../../status.md) and the [current architecture](../overview.md).

## Decision

| Owner            | Responsibility                                                                                                                                                                          |
| ---------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Desktop Frontend | User intent, safe state projection, manual credential entry, tool preferences and approval/resume presentation                                                                          |
| Tauri Core       | Signed catalog and immutable package verification, install journal, software detection, exact-build selection, Credential Manager, preferred port, process tree and Host reconciliation |
| Agent Server     | Authenticated MCP discovery, run-scoped catalog, selection, policy/approval, execution admission, drain, leases and skill activation                                                    |
| MCP Connector    | Typed engineering tools, validation, software session, execution journal and external software errors                                                                                   |

The source delivery location is the independent official repository at `plugins/<package-id>`; the main repository consumes signed self-contained artifacts. Each connector has its own Python project, lock, environment, configuration and tests. A package is a delivery unit; its connector is one independent process supervised directly by the existing Tauri process. No shared backend environment, cross-project import or new plugin service is introduced. `api-server` retains Project/Workspace/business ownership and has no plugin module.

Frontend installation and lifecycle intent uses constrained, runtime-validated Tauri IPC. Tauri publishes authenticated full Host snapshots to Agent custom HTTP routes and renews a monotonic lease. Snapshot replacement, lease expiry and generation changes close admission. Stop drains admitted calls, revokes attachment and then reaps the owned process tree. On application exit, connectors stop before Agent Server, followed by API Server. An enabled connector starts when OpenDesign starts; Host connection status is independent of Agent attachment and enablement.

Normal tool calls go directly from Agent Server through `langchain.mcp.MCPAdapter` and standard authenticated Streamable HTTP MCP to the connector. Tauri and the Business API are not tool proxies. Per-connector clients isolate authentication, failure and cache. Runtime discovery must match the signed tool-catalog digest before attachment. All eight RFEM native tools are registered; selection and approval remain separate controls. Existing action-bound permit requirements in [ADR 0012](0012-gate-model-tools-with-action-bound-permits.md) continue to apply.

Artifacts include a private runtime and an exact RFEM-build/SDK mapping. Compiled publisher trust authenticates catalog/release metadata; archive contents cannot authorize themselves. Verified immutable installation, anti-downgrade sequence, bounded extraction and atomic activation prevent a mixture of releases. A persisted preferred loopback port is never silently reassigned on ordinary start.

Release download follows the operator's system proxy, because a locked-down host may reach the fixed GitHub origin only through it. That does not widen the trust boundary: the archive origin is fixed by the signed catalog, the one permitted redirect target is the credential-free GitHub release CDN, no request carries a credential, the proxy value never comes from the WebView, and byte length plus SHA-256 must match the signed release before extraction. Transport failure, an unusable origin response and a mismatched artifact stay separate public categories so the UI can report an actionable cause instead of one opaque code.

The user types the Dlubal key explicitly. Tauri stores it only in current-user Windows Credential Manager and sends it once through a bounded anonymous startup pipe. The connector passes `api_key_value` directly to the unmodified SDK, without a key name. On 2026-09-12 the user explicitly accepted the official SDK's INI reads and name reverse lookup on this value-only path; no SDK patch or bypass is used. Host/UI do not import credentials, and a missing manual value fails closed instead of falling back to an INI default. The supplied value is never written to INI, arguments, environment variables, files, URLs, Agent state, logs or readback DTOs. MCP bearer and Dlubal key are distinct credentials. Saving a key does not confirm software connectivity; the shared Host connection control owns that confirmation.

Optional skills are signed static content, validated by Host, previewed and activated by the user, mounted read-only by Agent and applied to new runs. They do not grant execution, filesystem, network or approval authority and are not delivered over MCP.

Technical identifiers use responsibility/domain names. OpenDesign remains the application/window/installer brand and retains its existing application identifier; the visible plugin name is Dlubal RFEM.

## Recovery and consequences

Host owns installation/process and unified software-connection state; Agent owns attachment, catalog and admission errors; the connector owns RFEM errors and the durable execution journal. Public representations retain safe categories and never expose local paths, commands, PIDs or secrets. Installation, process, attachment and software states remain separate.

The connector journals execution before dispatch. Timeout may return a running execution ID; restart after an uncertain side effect marks its result unknown. Neither Host nor Agent blindly replays it. Connector journal and credential survive uninstall unless the user explicitly chooses deletion. Force stop closes admission and may leave an unknown result requiring inspection. Failed update rolls back only to a still-trusted compatible release, otherwise it stays stopped.

This adds native trust, lifecycle and credential responsibilities to Tauri and requires real Windows, MCP and RFEM verification in addition to deterministic tests. Signed release production requires a publisher signing identity and a fixed HTTPS catalog asset.

## Alternatives rejected

- A separate FastAPI plugin service or Rust daemon adds another supervisor, private protocol and recovery owner without a required business boundary.
- Generic WebView process/HTTP/file APIs transfer Host authority to untrusted intent.
- A shared connector environment or imports into Agent couple dependency, credential and lifecycle ownership.
- File-based MCP configuration as the managed control plane cannot express atomic generations, lease expiry and drain; the legacy reader is removed during Agent migration.
- A generic script-only adapter or reduced tool set loses the official typed RFEM contract.

## Migration and verification

Record this boundary first. Initialize RFEM/shared core once from the verified official sdist, never from the legacy repository implementation. Establish all eight tools and managed bootstrap, migrate Agent discovery, implement Host trust/lifecycle, produce a signed self-contained artifact, then connect the UI. Keep the legacy directory as deletion inventory until real native acceptance passes; it is not a fallback.

Only after authenticated Agent calls to all eight tools, real RFEM postconditions and final HTTPS installation pass may the legacy runtime be deleted and current capability claims change. Skill delivery and staged update/revocation gates follow separately. Failed or skipped native/external checks must be reported literally. See the [connector architecture](../plugin-delivery.md) for owner-specific verification.
