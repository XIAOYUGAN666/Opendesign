# Plugin Provider architecture

Status: RFEM P1 remains implemented with its own production evidence. Rhino has a separate Provider/Bridge/release integration and Tauri/Agent/UI owner path; Rhino MCP v0.1.2 is signed with its package-owned `rhino-publisher-v1` key, publicly released and anonymously reverified. Live Tauri/Rhino installation and connection are proven on v0.1.1, but its response contract blocks all tool calls; v0.1.2 live tool acceptance remains open. See [ADR 0013](../../../../docs/architecture/adr/0013-use-tauri-hosted-plugin-runtime.md), [ADR 0014](../../../../docs/architecture/adr/0014-use-managed-rhino-bridge-and-yak-lifecycle.md), and [current status](../../../../docs/status.md). Those legacy milestones did not include signed Skills or staged update; the current common Host capabilities and remaining replacement gates are distinguished below.

## Ownership and communication

The unified RFEM migration now has an independent source project at `D:/AI/opendesign-plugins/plugins/dlubal-rfem/provider/`, with its own lock, tests, public builder and plugin-owned workflow Skill. The old main-repository RFEM source remains read-only until real replacement acceptance and the later retirement gate; it is not a runtime fallback. Rhino now has its independent Provider at `D:/AI/opendesign-plugins/plugins/rhino/provider/`, with native Bridge, contracts and locked SDK selection at the sibling plugin root. Both old main-repository source trees remain until replacement acceptance; common Host integration is still a separate gate. Installed artifacts do not import either checkout.

The common Host now consumes signed plugin Skills and supports protected staged update/uninstall through its existing journal and Agent maintenance authority; the earlier P2/P3 statement above describes the legacy delivery milestone, not the current common Host. Real engineering and native replacement acceptance remain separate gates.

The current protected Host uses only `rfem-publisher-v1` and `rhino-publisher-v1` with independently rotated keys. The old bundled release entries and the unused positive fixture for the retired Rhino production key were removed after normal Host uninstall and maintenance settlement. Historical release status above does not authorize installation with old keys; current public draft receipts verify under the new roots. Stable publication remains a separate final approval. Migration/alias and retained-key support are not part of the development baseline.

`plugins/<package-id>` is a delivery/source boundary with its own Python environment. Tauri supervises one self-contained Provider process and its process tree; Agent Server calls it directly using authenticated standard MCP. Frontend never calls engineering tools through IPC. API Server has no role in installation, attachment or Provider lifecycle.

Provider owns typed tools, validation, engineering session, durable execution and engineering errors. It does not own Agent orchestration, user tool preferences, approval, business data or installation. It cannot import sibling projects. Authoritative tool schema, description and annotations come from Provider types and docstrings, while the signed release digest attests to the discovered catalog rather than supplying an alternate schema.

The first package is Dlubal RFEM. Its initial source came once from verified `dlubal-mcp==1.0.14` RFEM/shared core, excluding RSTAB/RSECTION. The former repository Provider tree was deleted after P1 acceptance. The new source, configuration and tests are authoritative; provenance is historical, with no ongoing upstream mirror or runtime dependency.

## Managed process boundary

Host chooses a verified exact-build artifact, fixed relative interpreter/module and persisted loopback port. The first target pairs RFEM `6.14.0013.249` with `dlubal.api==2.14.13` and private CPython `3.12.10` x86-64. No global interpreter, SDK or package fallback is allowed.

Managed startup reads at most 64 KiB from an anonymous pipe and rejects unknown fields/versions, unsafe identities, non-loopback binds or an incompatible build. It receives the MCP generation bearer, explicit Dlubal credential and connector-owned execution database path. A bounded ready message is emitted only after binding and identity validation; stdout is lifecycle-only and stderr is bounded/redacted.

Tauri stores the manually entered key in current-user Windows Credential Manager. Provider passes only `api_key_value` to the unmodified SDK. The user explicitly approved official SDK INI reads/name lookup on 2026-09-12. Provider configuration never imports an INI default, `.env` or inherited credential variable; a manual value is required. The value-only SDK path does not persist the supplied key. Secrets do not enter files, command arguments, environment, URLs, public errors or Agent state. Saving a credential does not call RFEM; verification requires explicit user intent.

MCP serves only canonical IPv4 loopback at the Host-selected port and `/mcp`. A custom reviewed token verifier enforces per-generation bearer authentication. Host/Origin handling rejects remote access; redirects and permissive CORS are not allowed. Host startup messages carry no tools; discovery and calls use MCP only.

## Native tools and durable execution

The migrated RFEM bootstrap uses the signed V2 envelope and Provider-owned lifecycle declaration. A controlled build-only metadata mode lists the real eight tools without a business Key or SDK construction, but rejects every engineering call. Normal engineering bootstrap requires the manually supplied Key; no environment, INI default or workspace credential fallback is added. Fixed connection verification uses only bounded read-only SDK calls and preserves explicit vendor reasons; a saved Key is not verified connectivity. Lifecycle frames derive idle/running/unknown from the same OperationControl/journal owner, never a second execution registry.

All eight tools are registered with complete descriptions, typed input/output, defaults and risk annotations: `health_check`, `get_rfem_application_info`, `inspect_rfem_api`, `write_rfem_model`, `calculate_rfem_model`, `run_rfem_script`, `get_rfem_execution`, `read_rfem_results`.

Agent owns selection and action-bound approval before execution admission. Provider validates RFEM binding/preconditions, rejects overlapping operations and records execution before starting its worker thread. No second Python worker process or private listener is introduced. A connector-owned SQLite journal and OS worker lock protect execution across starts; polling uses a stable execution ID. Timeout can return running, crash uncertainty becomes unknown, and no layer blindly replays a write or script. Partial-write and cleanup uncertainty stay distinguishable from transport failure.

Installation, process, Agent attachment and RFEM readiness are independent states. Lease expiry, generation replacement or drain immediately blocks new calls at Agent; admitted work must complete or be explicitly force-stopped. Application shutdown stops Providers before Agent and API. No Provider auto-start occurs in P1.

## Verification gates

Run from the individual package directory; packaging commands become available with the release tooling:

```powershell
uv lock --check
uv sync --frozen --extra test --python 3.12.10
uv run --frozen --extra test python -m pytest -q
uv run --frozen --extra test ruff format --check dlubal_rfem_mcp tests
uv run --frozen --extra test ruff check dlubal_rfem_mcp tests
uv run --frozen --extra test mypy dlubal_rfem_mcp
pwsh -NoProfile -File scripts/build-plugin.ps1
pwsh -NoProfile -File scripts/verify-plugin.ps1
```

The independent lock must resolve FastMCP `4.0.3`, MCP `2.2.0` and the exact SDK; artifact verification additionally checks isolated interpreter imports, file hashes, signature, SBOM and the complete eight-tool catalog digest. Automated tests cover envelope limits, auth/secret boundaries, session semantics, durable journal, lock contention, unknown result and all tool contracts.

Deterministic tests and imports do not prove real MCP calls, Windows credential/process behavior or RFEM postconditions. The P1 native acceptance installed the final fixed HTTPS signed artifact in a real Tauri WebView, manually supplied the key, discovered all eight tools through Agent and exercised the real RFEM read/write/calculate/script contract on disposable models. Restart, drain, occupied port, uncertainty and process-tree cleanup retain distinct evidence in the native checklist.

## Rhino Provider current source state

The independent Rhino project uses the existing official MCP SDK, authenticated managed Streamable HTTP, 70 tools / 1 resource plus 3 templates / 2 prompts, and strict Bridge command/response contracts. Its frozen local suite passed 442 tests without skips (two existing jsonschema deprecation warnings); Ruff, formatting, mypy and lock checks passed. The old main-repository flat import root remains only for the later verified retirement gate.

The V2 private startup envelope separates MCP bearer/resource generation from the authenticated native Bridge token/lease generation. A new Provider generation may reuse a still-live compatible Bridge lease only after old work is safely settled; these generations need not be equal. Host must supply context from the real authenticated session, never infer authority from an installed/active native component or synthesize a lease. This migrated Provider behavior does not yet prove common Host wiring.

Controlled metadata mode discovers declarations without constructing or connecting a Bridge and rejects all calls, including context-less guidance tools, through the official server call extension point. Once a dispatch may have reached the Bridge, transport/decoder uncertainty becomes sticky unknown in the same connection owner. Neither reconnect nor zero in-flight count clears it, and Provider death cannot establish that a Rhino write stopped. There is no automatic replay or invented cancellation/result-query protocol.

The migrated native project `plugins/rhino/native/` in the independent plugin repository contains the Rhino-loaded Bridge and 69 native routines. It builds both `net48` and `net8.0` with zero warnings/errors; The local controlled native suite passed all 46 tests; remote CI must be verified at the actual migrated commit. Release packaging reads the capability digest from each compiled Bridge registry, requires both TFMs to agree, and the independent verifier compares the signed manifest digest against both assemblies extracted from Yak. The historical legacy 37,821,154-byte v0.1.2 archive is signed with the independent `rhino-publisher-v1` key and published at the fixed neutral HTTPS release URL; anonymous download reproduced the published archive/catalog SHA-256 values, and the Tauri verifier accepts the production signature.

The Tauri `plugins/rhino/` package owns Rhino software identity, Yak install/recovery state, authenticated Bridge process/pipe validation, and the one Provider connection. Agent Server owns standard MCP discovery, tool preferences, approval, and execution admission. The shared `/plugins` UI renders Rhino's discriminated state and the actual attached Agent tool list. Real Tauri installed v0.1.1, loaded its Bridge, started the Provider, attached Agent and discovered 70 tools; four read-only calls then failed because native capability discovery violated the response contract. The signed v0.1.2 release corrects capability discovery and aligns object/layer/attribute responses, but live tool calls and cleanup must be verified separately. The production catalog contains signed Rhino releases through v0.1.2. See the [real-system checklist](../../../desktop/tests/e2e/rhino-plugin-tauri-checklist.md) and [current status](../../../../docs/status.md); the approved [Rhino integration Spec](../../../../docs/superpowers/specs/2026-09-18-rhino-mcp-integration-design.md) and [implementation Plan](../../../../docs/superpowers/plans/2026-09-19-rhino-mcp-integration.md) are workflow history, not current capability proof.
