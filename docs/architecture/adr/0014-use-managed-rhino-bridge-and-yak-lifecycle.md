# ADR 0014: Manage the Rhino Bridge and Provider with Tauri and Yak

- Status: Superseded by [ADR 0019](0019-use-agent-owned-plugin-runtime.md)
- Date: 2026-09-20
- Scope: Rhino 8 Windows plug-in delivery, Bridge authentication, Provider and Agent attachment lifecycle

## Context

RhinoMCP needs to adapt a Rhino-hosted RhinoCommon/Grasshopper API to the existing managed MCP Provider architecture. The application manages the integration boundary; it is not a Rhino launcher or a Rhino document/project manager. Rhino plug-in loading is controlled by Rhino and Yak package installation, and the user decides when Rhino starts or closes.

The integration also shares a plugin manager with Dlubal RFEM. Generic artifact trust, immutable installation, Provider supervision and Agent attachment belong to the shared Tauri Host. Rhino-specific software identity, Yak recovery, Bridge protocol and native release validation belong to the Rhino package. Current code and real-system evidence are recorded separately in [current status](../../status.md), [Desktop architecture](../../../apps/desktop/docs/architecture.md), and the [Rhino acceptance checklist](../../../apps/desktop/tests/e2e/rhino-plugin-tauri-checklist.md).

## Decision

| Owner | Responsibility |
| --- | --- |
| Desktop Frontend | Submit typed installation/lifecycle intent and display safe discriminated state plus actual Agent-discovered tools; never call RhinoCommon or start Rhino. |
| Shared Tauri Host | Verify signed catalog/archive, install immutable Provider/native artifacts, supervise one Provider process, own generation and Agent snapshot/lease/drain. |
| Tauri Rhino package | Detect the compatible Rhino 8 installation, invoke its bundled Yak with fixed non-shell operations, reconcile the Yak journal, authenticate the Rhino-loaded Bridge, and translate Bridge/Provider/Rhino failures to safe categories. |
| Rhino-loaded Bridge | Validate the bounded native protocol, dispatch on Rhino's owned UI/session context, expose only the authenticated ephemeral loopback control/data endpoint and report its signed release identity. |
| Agent Server | Perform standard MCP discovery and own tool catalog, preferences, disabled defaults, approval, execution admission, drain and uncertainty policy. |
| Rhino Provider | Own the 70-tool / 4-resource / 2-prompt MCP contract, input validation, per-call Rhino context and engineering errors; never own Tauri lifecycle or Agent policy. |

The source tree keeps `plugins/rhino/provider/rhino_mcp/` in the independent official plugin repository as the direct flat Python package, and `apps/desktop/src-tauri/src/plugins/rhino/` as a sibling of `host/` and `dlubal_rfem/`. No `provider/` or `src/` wrapper is introduced. Rhino-specific archive URL, software compatibility and native identity policy stay in the Rhino package; the shared Host contains only package-neutral trust, installation and process contracts.

Rhino artifacts use the fixed neutral release destination `XIAOYUGAN666/rhino-mcp-releases`; the package owner pins its exact tag and asset URL, while the shared Host validates the signed HTTPS release contract. This intentionally does not reuse the existing product-branded RFEM distribution path. The neutral Rhino repository is not yet provisioned; signing, upload and publication remain closed until it exists and the protected uploader is available.

The Rhino 8 Windows Bridge targets `net48;net8.0`, following [McNeel's current multi-target guidance](https://developer.rhino3d.com/guides/rhinocommon/moving-to-dotnet-core/). The target is Rhino 8; Rhino 9's .NET 10 direction is outside this accepted support scope and must be handled as a separate release decision.

After the user requests installation, Tauri verifies and installs the signed composite Provider/Yak artifact. Yak installation or removal is not treated as proof that a Bridge is already loaded: `activationPending`, waiting-for-Rhino, authenticated Bridge, Provider-ready and Agent-attached remain distinct states. The user manually starts/restarts Rhino when appropriate. Tauri never starts, closes or restarts the Rhino application.

Update and uninstall first quiesce the managed connection before touching Yak-owned files: stop new Agent admission, drain bounded in-flight work, confirm a Host snapshot without the Rhino connector, stop/reap the Provider, and invalidate the old Bridge generation/token. Only then may Yak update/uninstall run; the outer release record is committed only after exact native-version verification. A barrier timeout or an unconfirmed snapshot aborts before Yak mutation. An interrupted post-dispatch call is `resultUnknown` and is never replayed. This ordering protects the running Rhino document while preventing the loaded old Bridge from restoring stale Agent access.

When Rhino is running, the Rhino package accepts only a current-user named-pipe peer that matches the expected Rhino executable, process/build and signed Bridge identity. The Bridge registration binds the release's plug-in ID, protocol/contract digest and capability digest. The Bridge then binds an ephemeral IPv4 loopback endpoint and requires its separate in-memory bearer before reading a frame. The Host starts one fixed Provider connection only after this registration passes; the Agent attaches through the standard MCP runtime, not through a Tauri tool proxy.

Tauri owns Bridge/Provider credentials and connection generation, Agent owns its runtime access and approval state, and the Provider owns the request context and native operation result. Credentials are distinct, held in memory or sent only through bounded authenticated local channels, and are excluded from files, process arguments, environment variables, URLs, diagnostics and public errors. If transport is lost after a command may have dispatched, the result is `resultUnknown`; no owner automatically replays the mutation. Agent's `run_command`, `execute_rhinoscript_python_code` and `execute_rhinocommon_csharp_code` defaults remain disabled, and enabling a preference does not bypass the Agent permission/approval gate.

There is no Rhino file, OpenDesign Project, document, workspace or multi-instance binding. The Rhino software package selects only an unambiguous compatible installation; ambiguity fails closed rather than adding instance-selection UI. This is a single managed Rhino integration, not a general process-control API.

## Consequences

- Yak is the supported Rhino package installation mechanism; no raw plug-in copying or user-facing manual MCP listener command is part of setup.
- Rhino restarts remain an explicit user action. Installing or uninstalling may leave the Bridge loaded until Rhino's next start, so the manager records pending/recovery state instead of trying to control the application.
- Host, Rhino, Agent and Provider retain separate state/error ownership and independently testable contracts.
- The currently bundled production catalog contains no signed Rhino release. Deterministic builds/tests do not establish production publication or live Tauri/Rhino acceptance; the checklist keeps every unrun real-system case open.

## Alternatives rejected

- Launching, closing or restarting Rhino from Tauri: this crosses the user-owned software lifecycle and is unnecessary for installing a Yak package or managing MCP connectivity.
- Binding the connector to a Rhino file, OpenDesign Project, document or workspace: MCP exposes software capability, not project/file ownership.
- Supporting multiple Rhino instances or adding an instance selector: the approved product flow manages one detected compatible Rhino identity; ambiguity fails closed.
- Routing MCP tool calls through Tauri or maintaining a second tool schema: Agent directly discovers the authenticated Provider through standard MCP, so a private proxy would duplicate protocol and execution authority.
- Public PyPI/`uvx`, arbitrary package URLs or manual plugin copying: these bypass the signed immutable release, locked private runtime and Yak reconciliation boundaries.

## Verification

Deterministic current evidence and open external gates are maintained in [current status](../../status.md) and [testing](../../development/testing.md). The required real Windows Tauri/Rhino cases are enumerated in the [acceptance checklist](../../../apps/desktop/tests/e2e/rhino-plugin-tauri-checklist.md); fixture tests, assembly tests and local machine inventory do not close those cases.
