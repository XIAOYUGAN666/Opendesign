# Desktop Plugin Management and Dlubal RFEM Implementation Plan

> **For Codex:** REQUIRED SUB-SKILL: Use `superpowers:executing-plans` to execute this plan task by task in the current session and current branch. The user explicitly requires no subagents and no worktree. Do not stage, commit, merge, push, reset, clean, discard, or overwrite unrelated tracked/untracked work unless separately authorized. Every task ends with a proposed commit boundary for review only; do not create that commit without authorization.

**Goal:** 交付一个由 Tauri Rust 直接管理的本地插件系统：Desktop 在“新对话”下提供 `/plugins` 页面；用户安装、手动配置、启动和停止首个 **Dlubal RFEM** 插件；Tauri 安装与监督一个自包含 RFEM MCP Provider；Agent Server 通过现代 `langchain.mcp.MCPAdapter` 发现并调用完整 8 个 RFEM 工具；后续同一包可携带经过签名、预览、启用和只读挂载的 Deep Agents skills。

**Architecture:** 插件包是交付单元，RFEM Provider 是独立 Python runtime process。Frontend 只表达用户意图与展示安全状态；Tauri Core 是安装、软件检测、凭据、端口、进程树和 Host→Agent reconciliation 的唯一 owner；Agent Server 是 MCP discovery、run-scoped tool catalog、工具选择、审批、执行 gate 与 skill activation 的唯一 owner；Provider 是 RFEM session、工具 schema、操作 journal 和工程软件错误的唯一 owner。首版链路不经过 `api-server`，也不增加 FastAPI 或第二层 Rust service。

**Tech Stack:** Windows 11；Tauri 2 / Rust / Tokio；Next.js 16、React 19、TypeScript 6、assistant-ui 0.15；Python 3.12.10；Dlubal RFEM 6；`dlubal.api` exact-build variants；FastMCP 4 / MCP Python SDK 2；LangChain 1.4 `langchain.mcp`；LangGraph/Deep Agents；Pydantic v2；pytest、Jest、Playwright、Cargo tests。

**Spec:** [Desktop 插件管理、Agent MCP 接入与 RFEM 首包设计](../specs/2026-09-06-desktop-plugin-management-design.md)

**Current architecture inputs:**

- [仓库目标架构](../../architecture/target-architecture.md)
- [当前架构](../../architecture/overview.md)
- [Desktop 架构](../../../apps/desktop/docs/architecture.md)
- [Frontend 工程规范](../../../apps/desktop/docs/frontend-engineering.md)
- [Tauri 工程规范](../../../apps/desktop/docs/tauri-engineering.md)
- [Agent Server 架构](../../../apps/backend/agent-server/docs/architecture.md)
- [测试合同](../../development/testing.md)

**Official references checked on 2026-09-12:**

- [LangChain MCP overview](https://docs.langchain.com/oss/python/langchain/mcp)
- [LangChain MCP tools](https://docs.langchain.com/oss/python/langchain/mcp/tools)
- [LangChain MCP connections](https://docs.langchain.com/oss/python/langchain/mcp/connections)
- [LangChain MCP authentication](https://docs.langchain.com/oss/python/langchain/mcp/auth)
- [LangChain migration from `langchain-mcp-adapters`](https://docs.langchain.com/oss/python/migrate/langchain-mcp-adapters)
- [FastMCP HTTP transport](https://gofastmcp.com/deployment/running-server)
- [FastMCP bearer authentication](https://gofastmcp.com/clients/auth/bearer)
- [FastMCP token verification](https://gofastmcp.com/servers/auth/token-verification)
- [MCP Streamable HTTP transport](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports)
- [Dlubal MCP 1.0.14](https://pypi.org/project/dlubal-mcp/1.0.14/)
- [Dlubal Python client installation](https://apidocs.dlubal.com/installation_python.html)
- [Dlubal authentication](https://apidocs.dlubal.com/access_control.html)
- [Dlubal MCP installation](https://apidocs.dlubal.com/installation_mcp.html)
- [Tauri process model](https://v2.tauri.app/concept/process-model/)
- [Tauri capabilities](https://v2.tauri.app/security/capabilities/)
- [Deep Agents skills](https://docs.langchain.com/oss/python/deepagents/skills)

## Planning Status

This is a forward-looking implementation plan. No checkbox, expected result, fixture, build artifact, route, screenshot, or document statement in this file proves the capability exists. Only commands actually run and evidence recorded during execution can change `docs/status.md`.

Planning baseline:

```text
branch: 005-desktop-agent-product
HEAD:   d13ea47eead76ba996b4f28fdef2f0f04793f06a
```

The worktree is intentionally dirty with user-owned Phase 6 approval work, knowledge-module work, Desktop CSS work, and related tests/docs. Several planned Agent approval and Frontend files overlap that work. Before every edit, inspect the current file and its diff; merge into the accepted current implementation. Never restore a file from `HEAD`, copy an older plan over it, or use formatting on unrelated paths.

## Execution checkpoint — 2026-09-12

Current branch/session, no subagents/worktree/commit. Pre-existing approval and knowledge work remains user-owned.

- Task 1 complete: ADR/new Provider docs/registration, documentation checks and 28/28 checker tests.
- Task 2 complete as source initialization: official 1.0.14 archive/hash, RFEM/shared core, own project/environment/lock, six boundary tests and compile check.
- The user explicitly approved the unmodified SDK's value-only INI reads/name lookup. The proposed SDK patch was rejected and never applied. Manual credential input remains required; no Host/UI import or missing-key fallback is added. The three replacement SDK characterization tests use only a test-owned INI and verify retained manual values and unchanged file bytes.
- Provider Tasks 3–5 are complete at deterministic/package level: exact bounded bootstrap, FastMCP 4 authentication and loopback request guards, eight-tool source contract, session build checks, durable execution and process ownership lock. The full Provider suite passes 130 tests with one opt-in clean-artifact gate skipped; Ruff and package-source mypy pass. These are deterministic/MCP evidence, not real RFEM engineering acceptance.
- Agent Tasks 6–10 implementation is in progress: modern dependency/lock migration, removal of old file discovery, registry/lease/preferences, authenticated fixed routes, per-run catalog, post-approval execution gate, generated OpenAPI and native skill identities. Initial full Agent run: 424 passed, 38 skipped, one Windows test-process cleanup failure; isolated process-cleanup rerun: 4 passed and the recorded child had exited. The expanded complete Agent suite subsequently passed: 486 passed, 40 skipped (external/opt-in gates), with the official langchain.mcp beta warning. Process ownership in the test command harness now uses a Windows Job Object assigned before resume; success, timeout, interruption and sanitized-environment tests all passed.
- Current approval source supersedes the Spec's historical manual/auto/skip matrix. Plugin preferences never bypass the existing ask_user/auto_review/full_access action-bound permits; block denies early. The Spec now records this source-backed boundary.

- Tasks 11–17 are partially implemented: signed-catalog/install primitives, Credential Manager storage, exact RFEM detection, supervised process/Agent reconciliation, generated Rust/OpenAPI TypeScript contracts and `/plugins` UI are present with focused Rust/Jest/build/browser evidence. The bundled production catalog remains intentionally empty, so install/start fail closed until a publisher-signed release exists. A self-contained artifact was built twice with identical SHA-256 `d3afc7a68443a8d2c267a4e42a1a4341bc7afa65a444ed83bb494fec6de908d8` and passed the isolated-runtime gate; it is an unsigned review artifact.
- Tasks 18–22 remain outstanding as production/real-system gates: native Tauri end-to-end installation, a manually supplied real credential, Agent-to-Provider-to-RFEM engineering acceptance, signed skills, staged update/rollback/revocation and published distribution. The legacy Provider remains until those gates pass. Task checkboxes below are updated only for fully verified steps.
- 2026-09-13 continuation: a dedicated `publisher-v1` Ed25519 key was generated outside the repository with a restricted local ACL; only its public key is compiled into the Rust trust root. `PLUGIN_SIGNING_KEY_V1` is configured as a GitHub Environment secret and Python-signer/Rust-verifier interoperability passes. GitHub rejected required-reviewer protection with HTTP 422 because the repository plan does not support that rule, so the Environment is secret-scoped but not reviewer-protected. No release was dispatched or published. After explicit user authorization, the credential posted in chat was used only through an interactive no-echo stdin prompt and the Provider startup pipe for real RFEM acceptance; it was not written to repository files, environment variables, command arguments or output and must be revoked when this plugin development concludes.
- Task 19 Provider/Agent real gate is partially green. Two final self-contained builds are byte-identical at SHA-256 `574da922bf1cde35fd719db492d375dbc6e3d141c0c6b29b4aef691b9d4691f2`; isolated verification reports Provider build `sha256:d0e33d8004242a10e8348fa3250ebaf5631470ed08a666be9e5b470aa882adae` and tool digest `sha256:083c48e74100c7508a34f64eb730953e4650a2f410bb8c13be6475468ef63a94`. All eight tools passed against RFEM `6.14.0013.249`, including disposable write/calculate/script, durable journal, result identity/hash and no-save cleanup. The real Agent `MCPAdapter` and execution gate passed eight-tool discovery, one read/mutation/cleanup, error ToolMessage, transport loss, drain and generation replacement. Real Tauri WebView/Credential Manager/approval-card, Windows file trace and published fixed-HTTPS catalog repetition remain open; the Windows desktop was locked when native UI automation was attempted.
- Task 18 deterministic coverage is in progress: a fresh Agent registry starts with no callable connector until the Host reapplies and attachment succeeds; official Store preferences survive the process-local registry replacement; lease expiry and a new generation reject old admission. The complete Agent suite passes `489 passed, 41 skipped`, and a separate real two-process authenticated FastMCP test proves namespace and failure isolation. An explicit build-time Turbopack alias isolates the mutable browser fixture from production; plugin lifecycle Playwright passes 1 test and the production `out/` marker scan is clear. The complete Rust command E2E matrix remains outstanding.
- 2026-09-13 Host continuation: `PluginManager` no longer uses `CatalogUnavailable` placeholders for install/start. It now selects the highest stable exact-build release from the compiled catalog, verifies and downloads it, installs transactionally, revalidates RFEM and package bytes at start, passes the Credential Manager value only through startup stdin, monitors the child, publishes/replaces and renews Agent snapshots, drains before graceful stop, preserves or deletes configuration on uninstall, and exposes force stop only after a busy drain. Production catalog remains empty pending the explicit release write, so these paths are deterministic code/test evidence until the signed HTTPS asset is published. Serial full Cargo passed after a parallel run hit Windows page-file error 1455; Clippy, generated-contract drift, focused Jest, typecheck, ESLint and static build passed. A real two-process authenticated FastMCP isolation test was added and passed; complete Agent is now `489 passed, 41 skipped`.
- 2026-09-13 published P1 continuation: user-authorized release `plugin-dlubal-rfem-v0.1.0` is available from the anonymous-download public distribution repository `XIAOYUGAN666/opendesign-plugin-releases`; the production catalog is signed for that fixed HTTPS asset and the final ZIP remains SHA-256 `574da922bf1cde35fd719db492d375dbc6e3d141c0c6b29b4aef691b9d4691f2`. A real Tauri WebView downloaded and installed the release, stored the manually entered key in Windows Credential Manager, started the self-contained Provider, attached it to the real Agent after the operator PostgreSQL database was migrated through Alembic `0005`, displayed all eight Agent-discovered tools, passed the fixed Provider connection diagnostic and stopped cleanly. A Windows Store-hosted path regression was fixed by retaining the shell-visible app-data path for child launch/data while Installer alone retains the canonical path for containment and byte verification. Approval-card mutations, fault/restart/port-conflict matrix, Windows file tracing, final production rebuild and P2/P3 remain separate open gates.
- 2026-09-14 Task 19/20 continuation: the final production catalog again started one private-Python Provider worker on one loopback listener, attached to Agent and exposed eight tools against a single unlocked RFEM instance; the native fixed Provider diagnostic passed. Rejecting write/calculate, port reassignment, Provider crash, Agent restart/reattachment and app-exit cleanup passed. An elevated Procmon capture covered a Provider diagnostic, and a credential sentinel scan over 19,142 files/3,120,364,330 bytes found zero copies of the 51-byte Credential Manager value; the unfiltered trace cannot attribute system-wide `config.ini` strings, so the process-scoped trace gate remains open. A fresh approval card appeared after unlock, but `Once` resume failed before tool execution with `SANDBOX_SESSION_LOST` when E2B reconnect closed the connection; approved native mutation, script rejection, disabled/current-run, busy/force-stop and native journal gates therefore remain open. The clean-user/VM reinstall/start is explicitly skipped by user direction. Task 20 source/docs/helper migration and legacy-tree deletion are implemented and deterministically verified, while P1 status remains partial rather than being promoted.

## Frozen Decisions

1. **One runtime, one supervisor:** `dlubal-rfem` runs as one self-contained Python Provider process supervised by the existing Tauri process. There is no plugin FastAPI service, generic Rust daemon, MCP gateway, or `Frontend → Rust → FastAPI → MCP` chain.
2. **No `api-server` plugin module:** `api-server` remains Project/Workspace/business-data owner. Plugin installation and process control use typed Tauri IPC; Agent registration uses Agent Server custom routes; tool calls use standard MCP directly from Agent Server to Provider.
3. **New source tree:** create `apps/backend/plugins/dlubal-rfem`. The current `apps/backend/mcp-providers/dlubal-rfem` is deletion inventory only. Do not copy its modules, tests, fixtures, configs, error behavior, or lock.
4. **One-time official initialization:** initialize the new code tree once from the verified official `dlubal-mcp==1.0.14` sdist, SHA-256 `947fac2c183061a79bdb59ddab053a30aebd8ea7d23702202bf516c42c20b0b7`. Adopt RFEM/shared-core behavior and tests, omit RSTAB/RSECTION, then maintain the result as this repository's independent package. Do not add an upstream-sync job, vendored mirror, patch queue, or runtime dependency on `dlubal-mcp`.
5. **Complete first release:** the Provider registers, previews, and defaults to enabled all eight tools: `health_check`, `get_rfem_application_info`, `inspect_rfem_api`, `write_rfem_model`, `calculate_rfem_model`, `run_rfem_script`, `get_rfem_execution`, and `read_rfem_results`. Approval may pause a selected call; it may not hide or defer a tool.
6. **Modern MCP only:** Agent uses `langchain[mcp]==1.4.0`, `langchain.mcp.MCPAdapter`, FastMCP 4 and MCP SDK 2. Provider uses the same FastMCP/MCP major line. Remove `langchain-mcp-adapters`, FastMCP 3/MCP 1 constraints, old middleware, `.mcp.json` discovery and fallback code.
7. **Exact RFEM compatibility:** the first artifact is `windows-x86_64-rfem-6.14.0013.249-dlubal-api-2.14.13`; it embeds `dlubal.api==2.14.13`, whose wheel SHA-256 is `e0173100e796efd46a0208197bb3b2c235fa7a231a0a054ba961bd974d0c71d0`. It supports only RFEM build `6.14.0013.249` until another exact build has its own SDK mapping, artifact, and real RFEM evidence.
8. **Manual API key only:** the plugin page accepts a value the user types. Tauri stores it in Windows Credential Manager and passes it through an anonymous startup pipe. The unmodified official SDK may locate/read INI and reverse-resolve a name on the value-only path (explicit user approval). Host/UI do not import, write, delete or migrate INI; a missing manual credential cannot fall back to its default. The supplied key never enters files, command arguments, environment variables, URLs, Agent snapshots, checkpoints or diagnostics.
9. **Persisted preferred port:** a connector initially owns port `8765`. An occupied port produces `portInUse`; ordinary start does not silently use another endpoint. Only `reassign_plugin_port` selects and persists another Host-chosen loopback port.
10. **Full-state separation:** installation, process, Agent attachment, and RFEM readiness are independent dimensions. A stopped RFEM application does not make the plugin uninstalled; an unavailable Agent does not make the Provider process stopped.
11. **Run-scoped MCP:** Agent discovers tools inside its async graph factory. It creates one single-member FastMCP `ClientGroup` and one `MCPAdapter` per connector, preserving per-connector bearer auth, failure isolation and official `{server}_{tool}` namespacing. Initial attachment uses `cache_mode="refresh"`; normal new runs use `cache_mode="use"` after validating connector generation and expected digest.
12. **Skills are separate components:** MCP discovery supplies tools. Plugin skills are signed static instruction resources, validated by Tauri, activated in Agent Store and mounted read-only for new runs. They never travel through the MCP endpoint and never grant tool, filesystem, network or approval authority.
13. **No branded technical namespace:** `OpenDesign` remains valid only for visible product copy, window/installer identity and the existing application identifier. New directories, modules, distributions, classes, functions, DTO fields, events, routes, environment variables, Store namespaces, storage keys, Credential Manager targets, MCP server names and MCP tool names use official names or responsibility/domain terms such as `plugin`, `provider`, `connector`, `agent`, and `rfem`. The visible plugin name is exactly **Dlubal RFEM**.
14. **No generic host surface:** WebView cannot provide a URL, port, executable, interpreter, working directory, environment, command, arbitrary file path, MCP method, tool name for diagnostics, or raw Provider arguments. Every accepted value is an ID/revision enumerated by a signed catalog or typed Host state.
15. **No auto-start in P1:** application restart restores installation and credential status but does not start Provider. Application exit revokes attachment and reaps every Tauri-owned Provider process tree before Agent Server, then shuts down API Server.

## Version and Evidence Baseline

| Concern                   | Frozen P0 line                                           | Gate                                                                                                                   |
| ------------------------- | -------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------- |
| Official source blueprint | `dlubal-mcp==1.0.14` sdist with the SHA-256 above        | PyPI JSON + archive digest + AST/source inventory prove RFEM/shared core and all 8 tools                               |
| Provider Python           | CPython `3.12.10` x86-64 private runtime                 | Official embeddable archive digest stored in `packaging/runtime-lock.json`; clean-machine import without system Python |
| RFEM SDK                  | `dlubal.api==2.14.13`                                    | Exact RFEM `6.14.0013.249` documentation/package evidence plus live artifact test                                      |
| Agent bridge              | `langchain[mcp]==1.4.0`                                  | `from langchain.mcp import MCPAdapter` works in frozen Agent environment                                               |
| MCP implementation        | FastMCP `4.0.3`, MCP Python SDK `2.2.0`                  | Both independent locks resolve only these major lines; real two-process auth/discovery/call                            |
| Provider identity         | distribution `dlubal-rfem-mcp`, module `dlubal_rfem_mcp` | no collision with official distribution and no RSTAB/RSECTION exports                                                  |
| First plugin identity     | package ID `dlubal-rfem`, version `0.1.0`                | signed catalog/release/installation record agree                                                                       |

Before executing Task 2 or Task 6, query the official registries again. If a stable, non-yanked direct dependency has changed since this plan, record the resolver result and amend this plan/Spec at a review boundary before writing source or lock files. Never silently substitute a prerelease, a global latest `dlubal.api`, or an incompatible major.

## Runtime Topology

```mermaid
flowchart LR
  UI[Desktop Frontend /plugins] -->|typed IPC: install, key, start, stop| Host[Tauri Core PluginManager]
  UI -->|UI-scoped HTTP: tools, preferences, diagnostics| Agent[Agent Server]
  Host -->|spawn + anonymous startup pipe| Provider[Dlubal RFEM MCP Provider]
  Host -->|host snapshot, renew, drain| Agent
  Agent -->|Streamable HTTP + per-generation bearer| Provider
  Provider -->|dlubal.api exact version| RFEM[Dlubal RFEM 6]
  Agent -->|LangGraph run / approval resume| UI
```

The normal tool path is `model → Agent tool node → approval decision when required → PluginExecutionGate → MCPAdapter/FastMCP Client → http://127.0.0.1:<persisted-port>/mcp → Provider → dlubal.api → RFEM`. Frontend, Tauri and `api-server` are not tool-call proxies.

## Frozen Contract Summary

### Release and catalog contract

Rust `ReleaseManifestV1` is the authority and exports JSON Schema/TypeScript. `release.json` uses camelCase and rejects unknown fields. Required fields are:

```json
{
  "manifestSchemaVersion": 1,
  "packageId": "dlubal-rfem",
  "pluginVersion": "0.1.0",
  "releaseSequence": 1,
  "artifactVariantId": "windows-x86_64-rfem-6.14.0013.249-dlubal-api-2.14.13",
  "platform": { "os": "windows", "architecture": "x86_64" },
  "hostContract": { "min": 1, "max": 1 },
  "agentContract": { "min": 1, "max": 1 },
  "startupEnvelopeVersion": 1,
  "entrypoint": "runtime/python/python.exe",
  "module": "dlubal_rfem_mcp.managed_bootstrap",
  "components": [{ "kind": "provider", "id": "dlubal-rfem" }],
  "mcp": { "transport": "streamable-http", "path": "/mcp" },
  "software": {
    "product": "dlubal-rfem",
    "major": 6,
    "supportedBuilds": ["6.14.0013.249"]
  },
  "adapter": { "distribution": "dlubal.api", "version": "2.14.13" },
  "providerBuildId": "sha256:<64 lowercase hex>",
  "toolCatalogDigest": "sha256:<64 lowercase hex>",
  "configurationSchemaVersion": 1,
  "filesDigest": "sha256:<64 lowercase hex>",
  "sbomDigest": "sha256:<64 lowercase hex>"
}
```

The bundled catalog adds the exact GitHub Release HTTPS URL, archive byte length, archive SHA-256, publisher key ID, Ed25519 signature, release validity and revocation state. The production asset name is `dlubal-rfem-0.1.0-windows-x86_64-rfem-6.14.0013.249-dlubal-api-2.14.13.zip` under release tag `plugin-dlubal-rfem-v0.1.0` in the existing repository. The signature covers canonical manifest bytes, archive length/digest, file-manifest digest, variant ID, release sequence and contract versions; data inside the archive cannot self-authorize the archive.

`providerBuildId` is SHA-256 over a canonical manifest of Provider source, frozen wheel/runtime identities and build inputs, excluding timestamps, release signatures and `release.json` to avoid a hash cycle. `toolCatalogDigest` is SHA-256 over normalized runtime `tools/list`, ordered by native tool name and including the complete name, description, input schema, output schema when present and annotations. Canonical JSON is UTF-8, sorted keys, no insignificant whitespace, no NaN/Infinity and normalization version `toolCatalogNormalizationVersion=1`.

### Provider startup contract

Tauri launches only the verified relative entrypoint with fixed arguments `-I -s -m dlubal_rfem_mcp.managed_bootstrap`. It writes one length-bounded UTF-8 JSON object to anonymous stdin and closes the pipe:

```json
{
  "schemaVersion": 1,
  "connectorInstanceId": "ci_0123456789abcdef0123456789abcdef",
  "generation": 1,
  "bind": { "host": "127.0.0.1", "port": 8765, "path": "/mcp" },
  "bearerToken": "<generation secret>",
  "credential": {
    "fieldId": "dlubal-api-key",
    "revision": 1,
    "value": "<manual secret>"
  },
  "data": { "executionDatabase": "<Host-owned canonical path>" },
  "software": { "safeIdentity": "si_<opaque>", "build": "6.14.0013.249" },
  "providerBuildId": "sha256:<64 lowercase hex>"
}
```

The envelope maximum is 64 KiB; all fields are exact and unknown keys fail. The raw path and secrets are process-boundary data, never UI or log data. Provider emits exactly one bounded stdout bootstrap message before normal service and sends structured redacted logs to stderr:

```json
{
  "schemaVersion": 1,
  "kind": "ready",
  "connectorInstanceId": "ci_0123456789abcdef0123456789abcdef",
  "generation": 1,
  "providerBuildId": "sha256:<64 lowercase hex>",
  "port": 8765
}
```

Stdout/bootstrap is lifecycle-only. All tool discovery and calls use standard MCP; there is no private Host tool protocol.

### Host to Agent contract

Tauri uses the existing Agent runtime credential. Agent Server owns these exact host routes:

- `PUT /plugin-runtime/host-snapshot`
- `GET /plugin-runtime/status`
- `POST /plugin-runtime/renew`
- `POST /plugin-runtime/connectors/{connector_id}/drain`

A snapshot has `schemaVersion=1`, a UUID `hostGeneration`, a strictly increasing positive `revision`, fixed `leaseTtlSeconds=30`, and zero or more `ConnectorDescriptorV1` entries. Tauri renews every 10 seconds. Agent uses its monotonic clock for lease expiry and never trusts a Host wall-clock timestamp. Each descriptor carries only connector/package/version/variant/build/generation identity, canonical `http://127.0.0.1:<port>/mcp`, the generation bearer token, expected tool digest and safe RFEM identity. It carries no PID, executable, install path, Dlubal key or arbitrary headers. Responses never echo the bearer token.

Agent accepts only exact loopback IPv4 HTTP URLs with path `/mcp`, no userinfo/query/fragment, and ports `1024..65535`. A new host revision atomically replaces availability; a connector enters the callable registry only after fresh authenticated discovery matches its signed digest. Lease expiry or a newer generation immediately closes admission for new calls.

### Agent UI contract

Frontend uses the existing UI credential and these exact Agent routes:

- `GET /plugin-runtime/connectors`
- `GET /plugin-runtime/connectors/{connector_id}/tools`
- `PUT /plugin-runtime/connectors/{connector_id}/tool-preferences`
- `POST /plugin-runtime/connectors/{connector_id}/diagnostics/mcp`
- `POST /plugin-runtime/connectors/{connector_id}/diagnostics/rfem`
- `GET /plugin-runtime/skills` and `PUT /plugin-runtime/skills/{skill_id}/activation` in P2

`diagnostics/mcp` performs only authenticated initialize + fresh `tools/list`. `diagnostics/rfem` invokes only the fixed no-argument `health_check`/application-info validation path defined by the Agent service. Neither route accepts a URL, MCP method, tool name, script or arbitrary arguments. Tool preference writes use expected revision and native identity; all eight first-release tools default to `enabled=true`. Approval preference remains `ask | always_allow | block` under the existing Agent policy and does not change registration.

### Frontend to Tauri contract

Rust types are authoritative for these exact commands:

- `list_plugins`, `get_plugin`
- `install_plugin`, `cancel_plugin_operation`, `get_plugin_operation`
- `set_plugin_config`, `set_plugin_secret`, `delete_plugin_secret`
- `start_plugin`, `stop_plugin`, `reassign_plugin_port`
- `activate_plugin_update`, `uninstall_plugin`
- `export_plugin_diagnostics`

Every mutation carries an idempotent `requestId` and the applicable `expectedRevision`. Install input contains only package ID and detected software safe identity; start/stop input contains only connector ID/revision and an enum. `stop_plugin` defaults to `graceful`; `force` is a separate explicit user action. The sole event name is `plugin-lifecycle`; it is a refresh hint containing safe identity/generation/revision/operation ID, while `list_plugins`/`get_plugin_operation` remain recovery truth.

### Public state model

```text
installationState = notInstalled | installing | installed | failed | tampered
processState      = stopped | starting | running | stopping | failed
attachmentState   = detached | waitingAgent | attaching | attached | capabilityDrift | leaseExpired | failed
softwareState     = notDetected | compatible | unsupported | notRunning | ready | failed
```

Public error categories are stable lower-camel values: `catalogUnavailable`, `signatureInvalid`, `artifactDigestMismatch`, `unsupportedSoftwareVersion`, `installationTampered`, `credentialMissing`, `credentialStoreUnavailable`, `revisionConflict`, `operationConflict`, `portInUse`, `providerStartFailed`, `providerExited`, `agentUnavailable`, `attachmentRejected`, `capabilityDrift`, `pluginBusy`, `rfemUnavailable`, and `diagnosticFailed`. Internal errors keep more detail in bounded redacted logs.

---

## Task 1: Record the new runtime boundary before implementation

**Files:**

- Create: `docs/architecture/adr/0013-use-tauri-hosted-plugin-runtime.md`
- Modify: `docs/architecture/target-architecture.md`
- Create: `apps/backend/plugins/AGENTS.md`
- Create: `apps/backend/plugins/docs/README.md`
- Create: `apps/backend/plugins/docs/architecture.md`
- Modify: `scripts/tests/check-docs.ps1`
- Modify: `scripts/check-docs.ps1`

**Interfaces:** ADR 0013 freezes the four owners, direct Agent→MCP data path, Host snapshot/lease/drain control path, independent package environments, exact-build artifacts, manual secret path, and `api-server` exclusion. It names only `Dlubal RFEM` as visible plugin copy and uses responsibility names for technical contracts.

- [x] Read the current diff for every overlapping architecture/checker file and list all pre-existing changes that must be preserved.
- [x] Add the new required provider-doc paths to the documentation checker first; run `pwsh -NoProfile -File scripts/tests/check-docs.ps1` and capture the expected RED result for missing files.
- [x] Write ADR 0013 with status `Accepted`, the decision above, alternatives rejected for technical reasons, migration ordering, crash/unknown-result semantics and the fact that this ADR is target architecture until later tasks pass.
- [x] Create `apps/backend/plugins/AGENTS.md` with independent `pyproject.toml`/`uv.lock`/`.venv`, no cross-project import, full-package tests, secret rules, official naming and the ban on using the legacy Provider as implementation input.
- [x] Create provider architecture docs with the Provider-owned session/tool/journal boundary, managed bootstrap, standard MCP endpoint and exact validation commands.
- [x] Update target architecture to show `plugins/<package-id>` and Tauri's accepted future Host responsibility. Do not update current architecture/status to claim implementation.
- [x] Run both documentation checkers and `git diff --check -- docs/architecture/adr/0013-use-tauri-hosted-plugin-runtime.md docs/architecture/target-architecture.md apps/backend/plugins scripts/check-docs.ps1 scripts/tests/check-docs.ps1`.

**Review boundary (proposed commit):** `docs: accept tauri-hosted plugin runtime boundary`

## Task 2: Initialize the independent RFEM-only package from the verified official source

**Files:**

- Create: `apps/backend/plugins/dlubal-rfem/pyproject.toml`
- Create: `apps/backend/plugins/dlubal-rfem/uv.lock`
- Create: `apps/backend/plugins/dlubal-rfem/README.md`
- Create: `apps/backend/plugins/dlubal-rfem/ORIGIN.md`
- Create: `apps/backend/plugins/dlubal-rfem/.env.example`
- Create: `apps/backend/plugins/dlubal-rfem/dlubal_rfem_mcp/__init__.py`
- Create: `apps/backend/plugins/dlubal-rfem/dlubal_rfem_mcp/__main__.py`
- Create: `apps/backend/plugins/dlubal-rfem/dlubal_rfem_mcp/core/**`
- Create: `apps/backend/plugins/dlubal-rfem/dlubal_rfem_mcp/rfem/**`
- Create: `apps/backend/plugins/dlubal-rfem/tests/test_origin_boundary.py`
- Create: `apps/backend/plugins/dlubal-rfem/tests/test_package_boundary.py`

**Interfaces:** distribution `dlubal-rfem-mcp`; import root `dlubal_rfem_mcp`; console entry invokes the managed bootstrap introduced next. No runtime dependency/import named `dlubal-mcp`, `dlubal_mcp`, `rstab`, or `rsection` remains after namespace conversion.

- [x] Outside the repository, query PyPI JSON for the current stable non-yanked `dlubal-mcp`, download the sdist without dependencies, compute SHA-256, and assert it still equals the frozen `1.0.14` evidence. If it changed, amend the reviewed baseline before continuing.
- [x] Audit the verified archive directly and record in execution evidence that `core/server.py`, `rfem/model_operations.py`, and `rfem/tools.py` collectively define all eight frozen tools. The README's shorter public list is not the source contract.
- [x] Write `test_origin_boundary.py` first. It must require the exact source version/hash/acquisition date in `ORIGIN.md`, the RFEM/shared-core file set, the eight native tool definitions, and the absence of RSTAB/RSECTION trees. Run it and capture RED.
- [x] Write `test_package_boundary.py` first. It must reject imports from `apps/backend/mcp-providers`, Agent Server, API Server, official `dlubal_mcp`, and other plugin packages. Run it and capture RED.
- [x] From a clean staging directory, establish the new RFEM/shared-core source tree using the official archive as the one-time blueprint. Rename only the package boundary; preserve official RFEM file/function/class/tool names wherever they still apply.
- [x] Exclude `dlubal_mcp/rstab`, `dlubal_mcp/rsection`, their extras, unified product dispatch and their tests/docs. Do not consult the legacy repository package to fill gaps.
- [x] Create a modern project definition for Python `>=3.12,<3.13`, FastMCP `==4.0.3`, MCP SDK `==2.2.0`, `dlubal.api==2.14.13`, Pydantic v2 and focused test/type/lint groups. Do not carry the official package's FastMCP `<3` or Pydantic `<2.12` constraints into the new lock.
- [x] Generate the package-local `uv.lock`; assert the lock has no FastMCP 3, MCP 1, `dlubal-mcp`, editable cross-project path or global-latest `dlubal.api` resolution.
- [x] Make `ORIGIN.md` a one-time provenance record, not an upstream policy: adopted RFEM/shared-core/test concepts, excluded products, initial framework rewrite and independent-maintenance statement.
- [x] Run the two boundary tests, `uv lock --check`, and an AST/compile check over `dlubal_rfem_mcp`; the package may not import unconverted framework composition yet.

**Review boundary (proposed commit):** `feat(rfem): initialize independent rfem-only provider source tree`

## Task 3: Build the managed FastMCP 4 bootstrap, authentication and configuration boundary

**Files:**

- Create: `apps/backend/plugins/dlubal-rfem/dlubal_rfem_mcp/managed_bootstrap.py`
- Modify: `apps/backend/plugins/dlubal-rfem/dlubal_rfem_mcp/__main__.py`
- Modify: `apps/backend/plugins/dlubal-rfem/dlubal_rfem_mcp/core/auth.py`
- Modify: `apps/backend/plugins/dlubal-rfem/dlubal_rfem_mcp/core/config.py`
- Modify: `apps/backend/plugins/dlubal-rfem/dlubal_rfem_mcp/core/logging_config.py`
- Modify: `apps/backend/plugins/dlubal-rfem/dlubal_rfem_mcp/core/rate_limit.py`
- Modify: `apps/backend/plugins/dlubal-rfem/dlubal_rfem_mcp/core/sandbox.py`
- Modify: `apps/backend/plugins/dlubal-rfem/dlubal_rfem_mcp/core/server.py`
- Modify: `apps/backend/plugins/dlubal-rfem/dlubal_rfem_mcp/core/introspection/**`
- Create: `apps/backend/plugins/dlubal-rfem/tests/test_managed_bootstrap.py`
- Create: `apps/backend/plugins/dlubal-rfem/tests/test_managed_auth.py`
- Create: `apps/backend/plugins/dlubal-rfem/tests/test_managed_secret_boundary.py`
- Adapt: `apps/backend/plugins/dlubal-rfem/tests/test_http_auth.py`
- Adapt: `apps/backend/plugins/dlubal-rfem/tests/test_runtime_version.py`

**Interfaces:** exact startup-envelope v1 and ready-message v1 from this plan; Streamable HTTP at `127.0.0.1:<Host port>/mcp`; per-generation bearer; direct `api_key_value`; source-development settings remain separate and explicit.

- [ ] Write failing tests for the 64 KiB limit, exact field set, connector/generation/build validation, loopback-only bind, `/mcp` path, and unknown envelope/version rejection.
- [ ] Test the approved unmodified SDK value-only INI reads/name lookup using a test-owned file; prove no write or substitution of the manual value. Managed configuration rejects missing credentials and ignores `.env`/inherited key variables; Host/UI do not perform credential discovery.
- [ ] Write failing auth tests for missing/wrong bearer, URL userinfo, non-loopback Host/Origin, redirect attempts and a valid generation token. Do not use FastMCP debug/static token verifiers in production composition.
- [ ] Implement immutable Pydantic startup/settings models with `extra="forbid"`, bounded strings, safe IDs and `SecretStr`. Keep the Dlubal key and MCP bearer as distinct values.
- [ ] Implement the FastMCP 4 server composition and custom token-verification extension. Bind only canonical IPv4 loopback and the Host-selected port, expose only `/mcp`, and reject permissive CORS/Host behavior.
- [ ] Pass the typed Dlubal value directly into RFEM session construction. Never supply a key name together with the value, because that official path can persist to INI.
- [ ] Emit one ready object on stdout only after the server owns the port and validates its build/runtime identity. Send bounded redacted logs to stderr; ensure exceptions never render startup models or secrets.
- [ ] Keep `.env.example` restricted to source-development composition. Prove `managed_bootstrap` ignores it and refuses an absent stdin envelope.
- [ ] Run the focused tests, then `uv run --frozen --extra test python -c "from importlib.metadata import version; print(version('fastmcp'), version('mcp'), version('dlubal.api'))"` and assert exactly `4.0.3`, `2.2.0`, `2.14.13`.

**Review boundary (proposed commit):** `feat(rfem): add authenticated managed fastmcp bootstrap`

## Task 4: Port the complete RFEM session, introspection, typed model and result behavior

**Files:**

- Modify: `apps/backend/plugins/dlubal-rfem/dlubal_rfem_mcp/rfem/config.py`
- Modify: `apps/backend/plugins/dlubal-rfem/dlubal_rfem_mcp/rfem/session.py`
- Modify: `apps/backend/plugins/dlubal-rfem/dlubal_rfem_mcp/rfem/model_binding.py`
- Modify: `apps/backend/plugins/dlubal-rfem/dlubal_rfem_mcp/rfem/model_operations.py`
- Modify: `apps/backend/plugins/dlubal-rfem/dlubal_rfem_mcp/rfem/results.py`
- Modify: `apps/backend/plugins/dlubal-rfem/dlubal_rfem_mcp/rfem/state_fingerprint.py`
- Modify: `apps/backend/plugins/dlubal-rfem/dlubal_rfem_mcp/rfem/tools.py`
- Adapt: `apps/backend/plugins/dlubal-rfem/tests/test_bound_connection.py`
- Adapt: `apps/backend/plugins/dlubal-rfem/tests/test_introspection.py`
- Adapt: `apps/backend/plugins/dlubal-rfem/tests/test_model_operations.py`
- Adapt: `apps/backend/plugins/dlubal-rfem/tests/test_rfem_results.py`
- Create: `apps/backend/plugins/dlubal-rfem/tests/test_rfem_tool_contract.py`

**Interfaces:** preserve native names, complete descriptions, Pydantic input/output schemas, defaults, annotations, rate/operation rules, binding semantics and errors for `health_check`, `get_rfem_application_info`, `inspect_rfem_api`, `write_rfem_model`, `calculate_rfem_model`, and `read_rfem_results`.

- [ ] Generate a golden contract fixture from the verified official source for the six tools in this task: name, full description, normalized input/output schema and annotations. Store only contract data, never official package code or a synchronization script.
- [ ] Write failing tests comparing the new Provider's six runtime `tools/list` entries to the golden fixture and rejecting abbreviated descriptions, removed fields, default changes or annotation drift.
- [ ] Port the official RFEM connection/session and model-binding behavior into the new namespace, replacing only obsolete framework composition. Ensure the exact `dlubal.api` package comes from the package environment.
- [ ] Port introspection index/render/resolve behavior with bounded queries and the official installed-API semantics.
- [ ] Port typed write/calculate behavior including preconditions, partial-write/result-unknown states, operation limits and state fingerprints. Do not substitute a generic `run_python` tool.
- [ ] Port complete result reading including selectors, validation, output bounds and structured errors; do not replace it with a narrow results helper.
- [ ] Preserve `isError`/structured-content behavior expected by MCPAdapter. Keep transport errors distinct from Provider-declared tool errors.
- [ ] Run the adapted official tests and contract test. Assert exactly six expected tools at this intermediate boundary and no RSTAB/RSECTION symbols.

**Review boundary (proposed commit):** `feat(rfem): port complete typed rfem operations and results`

## Task 5: Restore the official durable RFEM script/execution lifecycle and freeze all eight tools

**Files:**

- Modify: `apps/backend/plugins/dlubal-rfem/dlubal_rfem_mcp/core/operation_control.py`
- Modify: `apps/backend/plugins/dlubal-rfem/dlubal_rfem_mcp/core/product_execution.py`
- Modify: `apps/backend/plugins/dlubal-rfem/dlubal_rfem_mcp/rfem/execution.py`
- Modify: `apps/backend/plugins/dlubal-rfem/dlubal_rfem_mcp/rfem/model_binding.py`
- Modify: `apps/backend/plugins/dlubal-rfem/dlubal_rfem_mcp/rfem/tools.py`
- Create: `apps/backend/plugins/dlubal-rfem/tests/fixtures/tool-catalog-v1.json`
- Adapt: `apps/backend/plugins/dlubal-rfem/tests/test_operation_control.py`
- Adapt: `apps/backend/plugins/dlubal-rfem/tests/test_rfem_execution.py`
- Adapt: `apps/backend/plugins/dlubal-rfem/tests/test_tool_permissions.py`
- Create: `apps/backend/plugins/dlubal-rfem/tests/test_tool_catalog_digest.py`

**Interfaces:** Provider-process thread execution, connector-owned SQLite journal, OS worker lock, single-flight admission, 120-second call wait, stable execution ID, `running/completed/failed/unknown`, no blind replay, and full registration of `run_rfem_script` plus `get_rfem_execution`.

- [ ] Write failing tests for journal-before-worker admission, cross-instance worker lock, same-execution polling, timeout to `running`, startup recovery to `unknown`, cleanup uncertainty, cancellation semantics and no automatic replay.
- [ ] Add a process-observation test that fails if script execution creates a second Python process, listener, worker executable or private tool protocol.
- [ ] Port the official execution/operation model to the renamed package. Keep the worker as a durable thread in the Provider process and keep its state database at the Host-supplied connector data path.
- [ ] Fix managed composition so `run_rfem_script` is always registered. Remove or isolate any `allow_scripts=false` path from the signed managed artifact; Agent tool selection remains the only user disable switch.
- [ ] Normalize all eight runtime tools with normalization version 1 and generate `tool-catalog-v1.json`. Assert exact order-independent digest, complete description/schema/annotation coverage, and no secret or machine path.
- [ ] Add a regression that starts the server twice against one connector journal: the second process must fail its worker lock and must not redispatch unfinished work.
- [ ] Run the full Provider test suite. The final discovery assertion is exactly the eight frozen native names; neither a three-tool mode nor hidden script mode is accepted.

**Review boundary (proposed commit):** `feat(rfem): complete durable execution and eight-tool contract`

## Task 6: Replace the Agent's deprecated MCP dependency line and remove the old discovery path

**Files:**

- Modify: `apps/backend/agent-server/pyproject.toml`
- Modify: `apps/backend/agent-server/uv.lock`
- Modify: `apps/backend/agent-server/app/agent/params/assembly.py`
- Modify: `apps/backend/agent-server/app/agent/params/middleware/factory.py`
- Modify: `apps/backend/agent-server/app/agent/params/middleware/runtime/__init__.py`
- Delete: `apps/backend/agent-server/app/agent/params/middleware/runtime/mcp.py`
- Delete: `apps/backend/agent-server/app/agent/params/middleware/runtime/mcp_config.py`
- Delete: `apps/backend/agent-server/tests/agent/test_mcp.py`
- Delete: `apps/backend/agent-server/tests/agent/test_runtime_mcp_config.py`
- Delete: `apps/backend/agent-server/tests/agent/test_runtime_mcp_middleware.py`
- Modify: `apps/backend/agent-server/tests/agent/test_params.py`
- Modify: `apps/backend/agent-server/tests/agent/test_params_package_boundaries.py`
- Create: `apps/backend/agent-server/tests/agent/test_mcp_dependency_baseline.py`

**Interfaces:** `langchain[mcp]==1.4.0` is the only LangChain MCP bridge. This task intentionally leaves Agent with no runtime MCP tools until Task 8; native Agent tools and all non-MCP behavior remain green.

- [ ] Write the dependency-baseline test first. It must import `MCPAdapter`, `fastmcp.client.Client` and `fastmcp.client.group.ClientGroup`; assert the frozen direct/locked versions; and reject the old distribution/import names.
- [ ] Write boundary tests that fail on `.mcp.json` file watching, `MultiServerMCPClient`, `RuntimeMCPToolsMiddleware`, `include_runtime_mcp`, legacy connector aliases or an old `handle_tool_errors` compatibility flag.
- [ ] Replace `langchain==1.4.0` plus `langchain-mcp-adapters` with `langchain[mcp]==1.4.0`; remove the direct FastMCP 3 dev constraint; regenerate the package-local lock to FastMCP 4/MCP 2.
- [ ] Remove old middleware/config composition and its tests in one change. Do not retain a deprecated compatibility adapter or fallback reader.
- [ ] Update Agent parameter assembly/coverage so an empty runtime plugin catalog is a valid explicit input, while the single `create_deep_agent` call remains in `composition.py`.
- [ ] Run the import/version command, focused Agent tests, full Agent suite and `uv lock --check`. Use `rg` to prove old package/import/config symbols are absent from active Agent source/tests/lock.

**Review boundary (proposed commit):** `refactor(agent): replace deprecated mcp adapter baseline`

## Task 7: Add the Agent-owned plugin registry, leases, preferences and authenticated control routes

**Files:**

- Create: `apps/backend/agent-server/app/agent/plugin_runtime/__init__.py`
- Create: `apps/backend/agent-server/app/agent/plugin_runtime/types.py`
- Create: `apps/backend/agent-server/app/agent/plugin_runtime/registry.py`
- Create: `apps/backend/agent-server/app/agent/plugin_runtime/composition.py`
- Create: `apps/backend/agent-server/app/agent/plugin_runtime/preferences.py`
- Create: `apps/backend/agent-server/app/control_api/plugin_runtime.py`
- Modify: `apps/backend/agent-server/app/control_api/app.py`
- Modify: `apps/backend/agent-server/app/control_api/auth.py`
- Modify: `apps/backend/agent-server/app/security/auth.py`
- Modify: `apps/backend/agent-server/app/project_runtime/environment.py`
- Create: `apps/backend/agent-server/tests/agent/test_plugin_runtime_types.py`
- Create: `apps/backend/agent-server/tests/agent/test_plugin_registry.py`
- Create: `apps/backend/agent-server/tests/agent/test_plugin_preferences.py`
- Create: `apps/backend/agent-server/tests/integration/test_plugin_runtime_control_api.py`
- Modify: `apps/backend/agent-server/tests/integration/test_phase0_security.py`

**Interfaces:** host routes and lease timings frozen above; Store namespace `("plugin-runtime", "tool-preferences")`; record key is connector ID; UI Store access stays denied; custom routes use the official SDK Store adapter with the existing internal runtime credential.

- [ ] Write strict Pydantic v1-contract tests for IDs, semver, revisions, generations, digest format, exact URL grammar, token redaction and unknown-field rejection.
- [ ] Write registry RED tests for monotonic host revisions, one active host generation, 30-second Agent-owned lease, 10-second renewal behavior, stale renewal rejection, sleep/expiry, connector replacement, generation revocation and per-connector drain/in-flight counters.
- [ ] Write Store tests for default-all-enabled projection, exact connector/native-tool addressing, expected-revision conflicts, malformed state fail-closed and independent approval preference values.
- [ ] Implement one process-local `PluginRuntimeComposition` with registry, writer lock and injected monotonic clock. Do not put bearer tokens in Pydantic serialization, logging or Store.
- [ ] Implement `PublicPluginPreferenceStoreAdapter` on the same public LangGraph SDK Store path already used by permission profile. Do not create a new `InMemoryStore`, database, local JSON file or `api-server` record.
- [ ] Extend runtime auth with only `plugin-runtime:host` and exact Store namespace access. Extend UI identity with only `plugin-runtime:ui`; continue denying direct UI Store operations.
- [ ] Implement host snapshot/status/renew/drain routes with bounded bodies, exact host checks and safe errors. A valid snapshot can report a failed connector without discarding independently valid connectors.
- [ ] Add security tests that runtime cannot access UI routes, UI cannot mutate host state, other roles cannot read tokens, and neither role can widen Store namespaces.
- [ ] Run focused control/auth/registry tests followed by the complete Agent suite.

**Review boundary (proposed commit):** `feat(agent): add leased plugin runtime registry`

## Task 8: Discover modern MCP tools per run and compose them into the sole Agent graph

**Files:**

- Create: `apps/backend/agent-server/app/agent/plugin_runtime/connections.py`
- Create: `apps/backend/agent-server/app/agent/plugin_runtime/discovery.py`
- Create: `apps/backend/agent-server/app/agent/plugin_runtime/catalog.py`
- Modify: `apps/backend/agent-server/app/agent/agent.py`
- Modify: `apps/backend/agent-server/app/agent/composition.py`
- Modify: `apps/backend/agent-server/app/agent/params/assembly.py`
- Modify: `apps/backend/agent-server/app/agent/params/coverage.py`
- Modify: `apps/backend/agent-server/app/agent/params/middleware/approval/normalizer.py`
- Modify: `apps/backend/agent-server/app/agent/params/middleware/approval/types.py`
- Modify: `apps/backend/agent-server/skills/rfem-timber-engineering/SKILL.md`
- Modify: `apps/backend/agent-server/skills/rfem-timber-engineering/references/rfem-execution.md`
- Modify: `apps/backend/agent-server/skills/rfem-timber-engineering/references/task-routing.md`
- Modify: `apps/backend/agent-server/tests/agent/test_rfem_timber_skill.py`
- Create: `apps/backend/agent-server/tests/agent/test_plugin_connections.py`
- Create: `apps/backend/agent-server/tests/agent/test_plugin_discovery.py`
- Create: `apps/backend/agent-server/tests/agent/test_plugin_tool_catalog.py`
- Create: `apps/backend/agent-server/tests/integration/test_plugin_graph_factory.py`
- Modify: `apps/backend/agent-server/tests/integration/test_phase3_graph_factory_contract.py`

**Interfaces:** one single-member `ClientGroup({connector_id: Client(...)})` and one `MCPAdapter` per connector; official `{connector_id}_{native_tool_name}` adapter names; immutable `PluginToolCatalog` maps adapter tool to `ToolIdentity(connector_instance_id, native_tool_name)`, generation, schema digest, risk and actual `BaseTool`.

- [ ] Build in-process FastMCP 4 fixtures with two connectors exposing the same native tool, distinct bearer tokens and controllable discovery/call failures.
- [ ] Write RED tests for canonical loopback transport, `trust_env=False`, redirects disabled, bearer scoping, one connector failure not clearing another, namespacing, generation-isolated cache and full teardown.
- [ ] Write RED tests that read modern metadata only from `metadata["mcp"]["tool"]["annotations"]` with snake-case hints. Missing/contradictory annotations classify as `unknown`; Provider metadata never grants authority.
- [ ] Implement a prebuilt FastMCP `Client` with `StreamableHttpTransport`, per-generation bearer and a safe HTTP client factory. Do not accept config dicts, script paths, stdio, remote URLs or caller-supplied headers.
- [ ] Implement fresh attachment discovery and normalization. Any missing, added or changed tool/description/schema/annotation produces `capabilityDrift` and excludes the whole connector from callable state.
- [ ] Implement `PluginRunScope` in the async graph factory: snapshot eligible connectors/preferences, discover each with `cache_mode="use"`, freeze the run catalog, and pass the selected tools into the existing `build_agent_graph`/`assemble_agent_params` path.
- [ ] Preserve the no-execution-runtime introspection path: schema/export requests return a graph without contacting any Provider.
- [ ] Keep `create_deep_agent` in `composition.py` as the sole call and preserve Project execution/session middleware. Plugin tools are available in both project and non-project runs unless policy rejects the specific call.
- [ ] Update approval normalization to use the new immutable catalog and native identity without copying Provider schemas.
- [ ] Until P2 moves the existing RFEM engineering skill into the signed package, replace its hard-coded legacy adapter names with the eight native identities and instructions to select the currently attached connector-prefixed tool. Update its focused tests; do not create a second skill copy.
- [ ] Run all new tests, the existing graph factory/access/approval tests and the complete Agent suite.

**Review boundary (proposed commit):** `feat(agent): discover plugin tools with langchain mcp`

## Task 9: Gate every plugin invocation against current generation, selection and approval state

**Files:**

- Create: `apps/backend/agent-server/app/agent/plugin_runtime/execution_gate.py`
- Modify: `apps/backend/agent-server/app/agent/plugin_runtime/catalog.py`
- Modify: `apps/backend/agent-server/app/agent/plugin_runtime/discovery.py`
- Modify: `apps/backend/agent-server/app/agent/params/middleware/approval/factory.py`
- Modify: `apps/backend/agent-server/app/agent/params/middleware/approval/middleware.py`
- Modify: `apps/backend/agent-server/app/agent/params/middleware/approval/policy.py`
- Modify: `apps/backend/agent-server/app/agent/params/middleware/approval/grants.py`
- Modify: `apps/backend/agent-server/app/agent/params/middleware/approval/interrupts.py`
- Modify: `apps/backend/agent-server/app/agent/params/middleware/approval/presentation.py`
- Create: `apps/backend/agent-server/tests/agent/test_plugin_execution_gate.py`
- Create: `apps/backend/agent-server/tests/integration/test_plugin_approval_execution.py`
- Modify: current approval tests adjacent to the files above

**Interfaces:** wrapped MCP tools preserve native metadata and LangChain result semantics. After any required approval has resumed, wrapper admission atomically verifies connector generation, lease, drain state, tool selection, policy revision and schema digest, increments in-flight, calls the underlying tool, and decrements in `finally`.

- [ ] Inspect and preserve all current uncommitted Phase 6 approval changes before editing overlapping files. Characterize the accepted interrupt/resume contract first.
- [ ] Write RED ordering tests proving a paused/rejected approval has zero plugin in-flight calls and zero MCP request; approval must happen before execution-gate acquisition.
- [ ] Write race tests for drain versus call, lease expiry, Host snapshot replacement, tool disable in an already-built run, schema revision change, Provider exit and force stop. Repeat contested cases without sleep-based synchronization.
- [ ] Implement a gate wrapper around each actual adapted `BaseTool`, preserving `metadata`, input schema, structured artifact and `ToolMessage(status="error")` for Provider `isError=true`. Let transport/session failures raise as connector failures.
- [ ] Map read-only/destructive hints into the existing approval policy. Keep every tool registered/default enabled; `run_rfem_script`, `write_rfem_model` and `calculate_rfem_model` may enter the existing approval interrupt but are not removed from the catalog.
- [ ] Bind grants/permits to connector instance, generation, native tool, argument digest, schema digest and policy revision so restart/update/selection changes cannot reuse broader authority.
- [ ] Ensure graceful drain rejects new admissions and reports current in-flight count; force revocation causes outstanding/unfinished calls to resolve as explicit result-unknown/connector-stopped categories and never auto-replay.
- [ ] Run the new integration tests, all approval tests and the full Agent suite.

**Review boundary (proposed commit):** `feat(agent): gate plugin calls by generation and approval`

## Task 10: Add fixed Agent UI routes, diagnostics and generated contract artifacts

**Files:**

- Modify: `apps/backend/agent-server/app/control_api/plugin_runtime.py`
- Create: `apps/backend/agent-server/app/agent/plugin_runtime/diagnostics.py`
- Create: `apps/backend/agent-server/schema/plugin-runtime.openapi.json`
- Create: `apps/backend/agent-server/scripts/export_plugin_runtime_openapi.py`
- Create: `apps/backend/agent-server/tests/agent/test_plugin_diagnostics.py`
- Modify: `apps/backend/agent-server/tests/integration/test_plugin_runtime_control_api.py`
- Modify: `apps/backend/agent-server/tests/integration/test_project_thread_authorization.py`

**Interfaces:** exact UI routes frozen above; OpenAPI is generated from the Pydantic authority models. MCP diagnostic accepts only connector ID plus expected generation/revision; RFEM diagnostic has enum `health | applicationInfo`, with no arbitrary tool or args.

- [ ] Write RED route tests for safe connector/tool projections, expected-revision preference updates, fixed diagnostics, bounded response content, Agent unavailable state and permission separation.
- [ ] Add negative cases for arbitrary URL, headers, method, tool name, script, arguments, PID, local path and unknown fields; none may reach a FastMCP client.
- [ ] Implement connector/tool projection from the registry and Store. Return native name, adapted name, complete runtime schema/description/annotations, enabled state, approval preference, digest and safe status; never return bearer or Dlubal key.
- [ ] Implement `diagnostics/mcp` as fresh initialize + `tools/list` + digest check. Implement RFEM diagnostic as a service-owned call to the fixed read-only native tool selected by enum.
- [ ] Generate `schema/plugin-runtime.openapi.json` deterministically from Pydantic models and add a drift test that fails if regeneration changes tracked output.
- [ ] Run focused route/security tests and the full Agent suite.

**Review boundary (proposed commit):** `feat(agent): expose safe plugin tools and diagnostics routes`

---

## Task 11: Define the Rust release authority, signed catalog and transactional installer

**Files:**

- Modify: `apps/desktop/src-tauri/Cargo.toml`
- Modify: `apps/desktop/src-tauri/Cargo.lock`
- Create: `apps/desktop/src-tauri/src/plugins/mod.rs`
- Create: `apps/desktop/src-tauri/src/plugins/types.rs`
- Create: `apps/desktop/src-tauri/src/plugins/catalog.rs`
- Create: `apps/desktop/src-tauri/src/plugins/trust.rs`
- Create: `apps/desktop/src-tauri/src/plugins/installer.rs`
- Create: `apps/desktop/src-tauri/resources/plugins/catalog.v1.json`
- Modify: `apps/desktop/src-tauri/tauri.conf.json`
- Create: `apps/desktop/src-tauri/tests/plugin_contracts.rs`
- Create: `apps/desktop/src-tauri/tests/plugin_catalog_trust.rs`
- Create: `apps/desktop/src-tauri/tests/plugin_installer.rs`
- Create: `apps/desktop/src-tauri/tests/fixtures/plugins/**`

**Interfaces:** Rust `ReleaseManifestV1`, `CatalogV1`, `PluginSnapshotV1`, `PluginOperationV1` and error enums are the Host authority. Installation root is `appLocalDataDir/plugins`; records use schema version 1, revisions and operation journals.

- [ ] Write serialization/golden tests first for exact camelCase fields, unknown-field rejection, semver/release sequence, digest/signature grammar, contract intersection, artifact variant and public state/error enums.
- [ ] Write catalog RED tests for unknown package/version, untrusted key, bad signature, expired/revoked release, downgrade, same-version different bytes, non-HTTPS origin, redirect, platform/contract mismatch and URL supplied by WebView.
- [ ] Write installer RED tests for length/hash mismatch, partial download, disk full, cancellation, absolute/parent path, duplicate entry, symlink/reparse escape, oversized entry/archive, undeclared executable, immutable-directory collision and crashes at each journal phase.
- [ ] Add current stable non-prerelease Rust dependencies for semver, SHA-256, Ed25519, UUID, zeroization, safe ZIP extraction and file locking; freeze exact resolved versions in `Cargo.lock`. Reject prerelease/yanked selection in the dependency review evidence.
- [ ] Implement canonical release/catalog decoding with `serde(deny_unknown_fields)`. Keep the publisher public key in compiled Rust data; test keys exist only under test configuration.
- [ ] Implement a downloader that accepts only catalog-owned HTTPS URLs, disables redirects by default, disables ambient proxy credential use, bounds response/body time and verifies byte length/hash before extraction.
- [ ] Implement strict extraction into `staging/<operation-id>`, then `files.json` verification, immutable package-directory publication and atomic `installations.json` active-record replacement. Journal every phase before side effects and recover only owned staging/orphan paths.
- [ ] Acquire an exclusive Host lock under the fixed plugin data root before mutation so a second process cannot become another installer/process owner.
- [ ] Revalidate release/files/config/tool-preview/skills on every launch; extra executable or missing/changed file sets `tampered` and prevents start.
- [ ] Export JSON Schema from Rust authority types and add drift tests. TypeScript generation is wired in Task 15.
- [ ] Run focused Rust integration tests, then Cargo fmt/Clippy/test/check.

**Review boundary (proposed commit):** `feat(tauri): add signed plugin catalog and installer`

## Task 12: Detect exact RFEM installations and resolve only verified artifact variants

**Files:**

- Create: `apps/desktop/src-tauri/src/plugins/software_detection.rs`
- Modify: `apps/desktop/src-tauri/src/plugins/catalog.rs`
- Modify: `apps/desktop/src-tauri/src/plugins/types.rs`
- Create: `apps/desktop/src-tauri/tests/plugin_software_detection.rs`
- Create: `apps/desktop/src-tauri/tests/fixtures/plugins/rfem-registry/**`

**Interfaces:** `SoftwareIdentityV1` exposes only `safeIdentity`, display name, product, exact build, architecture and compatibility state. Host-private records retain validated registry/executable data. Catalog selection is exact `supportedBuilds` membership followed by highest stable plugin release; `adapter.version` never participates in global-latest sorting.

- [ ] Write detector RED tests for zero, one and multiple installations; registry/file-version disagreement; missing executable; wrong architecture; invalid publisher signature; path substitution; duplicate identity and upgraded/removed software between install and start.
- [ ] Write resolver RED tests that map only `6.14.0013.249` to the frozen first artifact and `dlubal.api==2.14.13`; nearby `6.14` builds and the newer global SDK version must remain unsupported.
- [ ] Implement Windows registry enumeration under the documented Dlubal RFEM keys, canonicalize the executable privately, inspect product/file version and architecture, and verify Authenticode publisher identity before issuing a safe opaque ID.
- [ ] Derive `safeIdentity` from stable Host-private evidence plus a random installation record salt; never send the canonical path, registry key or signer certificate details to WebView/Agent.
- [ ] Re-run detection at install selection, every start and every RFEM session attachment. A changed build invalidates the selected variant rather than silently downloading another SDK.
- [ ] Return all detected compatible/unsupported display entries so the user can choose among multiple RFEM installs without typing a path.
- [ ] Run focused detector/resolver tests, then full Cargo gates.

**Review boundary (proposed commit):** `feat(tauri): resolve exact rfem plugin variants`

## Task 13: Store the manually entered Dlubal key in Windows Credential Manager

**Files:**

- Create: `apps/desktop/src-tauri/src/plugins/secrets.rs`
- Modify: `apps/desktop/src-tauri/src/plugins/types.rs`
- Modify: `apps/desktop/src-tauri/Cargo.toml`
- Modify: `apps/desktop/src-tauri/Cargo.lock`
- Create: `apps/desktop/src-tauri/tests/plugin_secrets.rs`

**Interfaces:** internal `PluginSecretStore` trait; field ID fixed to `dlubal-api-key`; Credential Manager target `plugin-runtime/connector/<connector-id>/field/dlubal-api-key`; Windows `Local` persistence; public state exposes only configured flag, revision and verification state.

- [ ] Write an in-memory adapter contract test for create/replace/read-for-start/delete, expected revisions, concurrent writers, missing entry, OS error, rollback and zero public secret serialization.
- [ ] Write Windows ignored integration tests against unique test-owned targets and exact cleanup in `finally`; never enumerate or delete credentials outside the generated test target.
- [ ] Add and configure `keyring-core` plus `windows-native-keyring-store` with default credential-search features disabled and `Local` persistence selected. Add `zeroize` for Host buffers.
- [ ] Implement target construction entirely inside Rust from validated connector ID and fixed field ID. Do not use a WebView string, product brand, package script or Provider value as a target segment.
- [ ] Implement serialized per-target reads/writes/deletes and optimistic revisions in the Host installation record. Do not implement key enumeration, import, export or Dlubal INI discovery.
- [ ] Ensure secret wrappers have no `Debug`, `Display`, serde or event representation; clear mutable buffers after Credential Manager/write-pipe use.
- [ ] Return `storedUnverified` after save. Only the explicit RFEM diagnostic can mark the current revision verified; replacing a key resets that state.
- [ ] Run deterministic tests, the opt-in Windows Credential Manager test on a unique target, cleanup verification and complete Cargo gates.

**Review boundary (proposed commit):** `feat(tauri): add credential-manager plugin secrets`

## Task 14: Supervise Provider lifecycle, persisted ports and Agent reconciliation in Tauri

**Files:**

- Create: `apps/desktop/src-tauri/src/plugins/lifecycle.rs`
- Create: `apps/desktop/src-tauri/src/plugins/agent_connection.rs`
- Modify: `apps/desktop/src-tauri/src/plugins/mod.rs`
- Modify: `apps/desktop/src-tauri/src/process_tree.rs`
- Modify: `apps/desktop/src-tauri/src/loopback_port.rs`
- Modify: `apps/desktop/src-tauri/src/agent_server/lifecycle.rs`
- Modify: `apps/desktop/src-tauri/src/lib.rs`
- Create: `apps/desktop/src-tauri/tests/plugin_lifecycle.rs`
- Create: `apps/desktop/src-tauri/tests/plugin_agent_connection.rs`
- Create: `apps/desktop/src-tauri/tests/plugin_process_tree.rs`
- Create: `apps/desktop/src-tauri/tests/fixtures/plugin_provider_probe.py`

**Interfaces:** one application-managed `PluginManager`; one operation per connector; default port 8765; generation increments on each successful process start; startup stdin and ready stdout contracts; Host snapshot/renew/drain routes; shutdown order Provider→Agent→API.

- [ ] Write a deterministic probe Provider that validates the startup envelope, binds `/mcp`, emits ready, supports delayed exit/crash and records only safe observations. Keep it under tests and prove it is absent from production resources/bundle.
- [ ] Write RED lifecycle tests for double-click idempotency, concurrent start/stop, missing key, tampered install, incompatible RFEM, port occupied by an unrelated process, explicit reassign, bind race, ready timeout, wrong ready identity, child crash and retry with a new generation.
- [ ] Write RED reconciliation tests for Agent unavailable at start (`running + waitingAgent`), Agent recovery, snapshot rejection, renewal loss, Agent restart, stale revision, attachment drift, drain with zero/in-flight calls and force stop.
- [ ] Reuse/refactor the existing Windows Job Object process-tree owner so the verified Provider entry and any descendants are killed on Host loss. Do not add a generic process command or shell plugin.
- [ ] Spawn the fixed private Python entry with a minimal environment, fixed args and piped stdin/stdout/stderr. The environment contains neither Dlubal key nor Host management token; command line contains no secret/path supplied by UI.
- [ ] Reserve the persisted preferred port contract. Ordinary start on conflict returns `portInUse`; reassign selects one Host-owned candidate, persists it, then the next explicit start uses it.
- [ ] On ready, publish the connector descriptor with a fresh bearer token and generation. If Agent is unavailable, keep Provider running and retry only Host snapshot attachment with bounded backoff; never restart the Provider just to reconnect Agent.
- [ ] Renew the Agent lease every 10 seconds while the generation is running. Child exit immediately removes the connector from the next snapshot and stops renewal.
- [ ] Graceful stop: request Agent drain, wait up to 30 seconds for zero in-flight, remove descriptor, stop child, confirm process tree gone. If still busy, return `pluginBusy`; only explicit force continues and records result uncertainty.
- [ ] Application exit: stop accepting plugin operations, attempt a 5-second bounded drain, revoke descriptors, reap Provider trees, then shut down Agent Server and API Server. Do not wait on the UI.
- [ ] Run lifecycle/reconciliation/process-tree tests repeatedly to expose races, then full Cargo gates.

**Review boundary (proposed commit):** `feat(tauri): supervise plugin providers and agent attachment`

## Task 15: Expose the narrow Tauri command/event surface and generate TypeScript contracts

**Files:**

- Create: `apps/desktop/src-tauri/src/plugins/commands.rs`
- Modify: `apps/desktop/src-tauri/src/plugins/mod.rs`
- Modify: `apps/desktop/src-tauri/src/lib.rs`
- Modify: `apps/desktop/src-tauri/build.rs`
- Modify: `apps/desktop/src-tauri/capabilities/default.json`
- Generate: `apps/desktop/src-tauri/permissions/autogenerated/*.toml` for plugin commands
- Create: `apps/desktop/src-tauri/tests/plugin_commands.rs`
- Modify: `apps/desktop/src-tauri/tests/minimal_ipc_surface.rs`
- Generate: `apps/desktop/src/lib/plugins/generated/host-contract.ts`
- Create: `apps/desktop/scripts/generate-plugin-contracts.mjs`
- Modify: `apps/desktop/package.json`
- Modify: `apps/desktop/pnpm-lock.yaml`

**Interfaces:** exact Tauri commands and `plugin-lifecycle` event from the frozen contract. Generated TypeScript is derived from Rust JSON Schema; it is never independently edited.

- [ ] Write command-boundary RED tests for exact request keys, body/string bounds, revisions, request idempotency and safe response/error serialization. Reject arbitrary URL/path/port/command/environment/tool/diagnostic input.
- [ ] Extend the minimal IPC surface test first so it fails until every plugin command is enumerated in `build.rs`, `generate_handler!`, autogenerated permission and main-window capability, with no shell/filesystem/http plugin grant.
- [ ] Implement thin commands that delegate to `PluginManager`; no command owns state or reads package files directly.
- [ ] Emit the one lifecycle event after state mutation, never before durable records. Event payloads contain no secret, raw path, stderr, script, model content or bearer.
- [ ] Export Rust schemas and generate `host-contract.ts`. Add a CI/test command that regenerates to a temporary file and byte-compares it with the tracked output.
- [ ] Add Agent OpenAPI TypeScript generation to the same script, producing `apps/desktop/src/lib/plugins/generated/agent-contract.ts` from `apps/backend/agent-server/schema/plugin-runtime.openapi.json` without hand-maintained duplicate types.
- [ ] Run the generator drift check, focused Rust tests, Cargo gates and Desktop typecheck.

**Review boundary (proposed commit):** `feat(desktop): expose typed plugin host contracts`

## Task 16: Build, verify and sign the self-contained RFEM artifact

**Files:**

- Create: `apps/backend/plugins/dlubal-rfem/packaging/runtime-lock.json`
- Create: `apps/backend/plugins/dlubal-rfem/packaging/release-input.json`
- Create: `apps/backend/plugins/dlubal-rfem/packaging/configuration.schema.json`
- Create: `apps/backend/plugins/dlubal-rfem/scripts/build-plugin.ps1`
- Create: `apps/backend/plugins/dlubal-rfem/scripts/verify-plugin.ps1`
- Create: `apps/backend/plugins/dlubal-rfem/tests/test_packaging_contract.py`
- Create: `apps/backend/plugins/dlubal-rfem/tests/test_clean_runtime.py`
- Create: `.github/workflows/build-dlubal-rfem-plugin.yml`
- Modify: `apps/desktop/src-tauri/resources/plugins/catalog.v1.json`

**Interfaces:** immutable ZIP asset named above; private CPython 3.12.10 x86-64; `python312._pth` isolation; frozen wheels; release/files/tool-preview/config/SBOM/notices; Ed25519 publisher signature; no source `.env`, venv, cache, key or absolute build path.

- [ ] Write packaging RED tests against a deliberately incomplete fixture: missing runtime, wrong SDK version, system-Python dependence, non-isolated import, stale tool digest, files not covered by manifest, executable outside allowlist and secret/path sentinels.
- [ ] Fetch the official Python 3.12.10 Windows embeddable distribution and record its official URL/byte length/SHA-256 in `runtime-lock.json`; verify before unpacking. Record every wheel filename/hash/platform in the same lock.
- [ ] Build an isolated runtime containing only the embeddable interpreter, required standard-library archive, Provider package and wheels from `uv.lock`. Configure `python312._pth` so user/site/system/RFEM Python paths cannot participate.
- [ ] Launch the built runtime with `-I -s`; assert `sys.executable`, `sys.path`, architecture and distribution versions all belong to the staging artifact, with exactly `dlubal.api==2.14.13`, FastMCP 4.0.3 and MCP 2.2.0.
- [ ] Generate `configuration.schema.json` from Provider settings and expose only the fixed manual secret field plus safe non-secret settings. Generate runtime `tool-preview.json` through authenticated `/mcp` `tools/list`, then assert the eight-tool digest matches the Provider contract fixture.
- [ ] Generate `providerBuildId`, `files.json`, SPDX SBOM and notices from actual staged bytes. Rebuild twice from the same inputs and require byte-identical canonical metadata/content digests; timestamps may exist only in external build provenance.
- [ ] Validate all output against the Rust-generated release schema. Sign the catalog/release input with the publisher key held outside the repository; only the public key enters Tauri source.
- [ ] Add a manually dispatched GitHub Actions workflow with a protected release environment and secret `PLUGIN_SIGNING_KEY_V1`. It builds/tests/verifies the same asset and uploads to the exact `plugin-dlubal-rfem-v0.1.0` release only after real compatibility evidence is attached.
- [ ] Run `verify-plugin.ps1` on a clean Windows account/VM with no system Python and no source checkout. Prove import/server/auth/discovery work and no undeclared file appears.
- [ ] Do not publish or switch the production catalog URL until Task 19's real artifact/RFEM gate passes and the user authorizes the external GitHub Release write.

**Review boundary (proposed commit):** `build(rfem): package signed self-contained provider artifact`

---

## Task 17: Build the `/plugins` route, sidebar entry and complete Dlubal RFEM UI

**Files:**

- Create: `apps/desktop/src/app/(plugin)/plugins/page.tsx`
- Modify: `apps/desktop/src/components/app-sidebar.tsx`
- Create: `apps/desktop/src/components/plugins/plugins-page.tsx`
- Create: `apps/desktop/src/components/plugins/plugin-card.tsx`
- Create: `apps/desktop/src/components/plugins/plugin-detail.tsx`
- Create: `apps/desktop/src/components/plugins/plugin-status.tsx`
- Create: `apps/desktop/src/components/plugins/plugin-tools.tsx`
- Create: `apps/desktop/src/components/plugins/plugin-configuration.tsx`
- Create: `apps/desktop/src/hooks/use-plugin-lifecycle.ts`
- Create: `apps/desktop/src/lib/plugins/client.ts`
- Create: `apps/desktop/src/lib/plugins/agent-client.ts`
- Create: `apps/desktop/src/lib/plugins/browser-fixture.ts`
- Modify: `apps/desktop/src/components/__tests__/app-sidebar.test.tsx`
- Create: `apps/desktop/src/components/plugins/__tests__/plugins-page.test.tsx`
- Create: `apps/desktop/src/components/plugins/__tests__/plugin-detail.test.tsx`
- Create: `apps/desktop/src/hooks/__tests__/use-plugin-lifecycle.test.tsx`
- Create: `apps/desktop/src/lib/plugins/__tests__/client.test.ts`
- Create: `apps/desktop/src/lib/plugins/__tests__/agent-client.test.ts`

**Interfaces:** thin App Router page; existing root shell and sole `MyAssistantProvider`; generated Host/Agent types; Tauri for lifecycle/secret actions; Agent HTTP for discovered tools/preferences/diagnostics. UI copy is Chinese and visible package name is “Dlubal RFEM”.

- [ ] Write sidebar RED tests for a “插件” button directly below “新对话”, icon-collapsed tooltip, `/plugins` active state, navigation back to conversation and availability even while Agent Server is unavailable.
- [ ] Write page RED tests for catalog loading, RFEM not detected/unsupported/compatible states, installation operations, four independent runtime dimensions, refresh recovery and safe errors.
- [ ] Write detail RED tests for overview/publisher/version/compatibility, complete eight-tool preview, release-versus-runtime labels, manual key form, start/stop/reassign/uninstall and accessible Dialog focus/Escape behavior.
- [ ] Keep `page.tsx` routing-only and compose the page under the existing global layout. Do not add another assistant runtime/provider or modify `MyAssistant.tsx` ownership.
- [ ] Implement the sidebar entry with `Link`/`usePathname`; creating/opening the plugin page must not create a Thread or reset Project history.
- [ ] Implement `client.ts` as the sole typed `invoke`/event boundary. Validate generated response contracts at runtime, refetch authoritative snapshots after events and make request IDs/revisions explicit.
- [ ] Implement `agent-client.ts` on the existing Agent lifecycle/UI credential path. It may call only the frozen plugin-runtime UI routes and must not proxy through Tauri or `api-server`.
- [ ] Implement the key card with password input, show/hide while editing, Save/Replace/Delete and a separate “验证 Dlubal 密钥” action. Clear the input after invoke completes; never hydrate the old value. Opening, saving or background refreshing must make zero Dlubal API requests.
- [ ] Render installation/process/attachment/RFEM states separately. When Provider runs but Agent is down, show “运行中，等待 Agent”；when RFEM is closed, preserve installed/running/attached states and show RFEM unavailable.
- [ ] Render all eight tools from signed preview before install/runtime discovery when available. After attachment, render Agent runtime names/schema/descriptions/annotations, default enabled toggles and approval preferences. A user toggle affects the next run and current-run gate, not Provider registration.
- [ ] Graceful stop shows busy state; force stop requires a second explicit destructive action and explains result uncertainty. Uninstall offers retain configuration by default and an explicit delete-configuration choice.
- [ ] In ordinary browser development, show the catalog and “请在桌面应用中使用” for native actions. Enable deterministic fixture mutation only under the existing explicit E2E build flag and include a production-bundle marker scan.
- [ ] Run focused Jest/Testing Library tests, TypeScript, ESLint/Prettier on affected files and the static Next build.

**Review boundary (proposed commit):** `feat(desktop): add plugin page and rfem controls`

## Task 18: Prove deterministic Host, Agent and browser integration before touching real RFEM

**Files:**

- Create: `apps/backend/agent-server/tests/integration/test_plugin_mcp_process.py`
- Create: `apps/backend/agent-server/tests/integration/test_plugin_runtime_restart.py`
- Create: `apps/desktop/src-tauri/tests/plugin_end_to_end.rs`
- Create: `apps/desktop/tests/e2e/plugin-management.spec.ts`
- Modify: `apps/desktop/tests/e2e/browser-development.spec.ts`
- Create: `apps/desktop/tests/fixtures/plugins/**`
- Create: `apps/desktop/tests/e2e/dlubal-rfem-plugin-tauri-checklist.md`

**Interfaces:** test-owned signed catalog/artifact, FastMCP 4 probe Provider, real Agent custom routes, real Tauri commands and deterministic browser fixture. Test doubles stay at external software/download boundaries and cannot bypass production validation/gates.

- [ ] Write an Agent two-process test that starts two authenticated FastMCP 4 servers and the real plugin registry/graph composition. Prove same-name tools are namespaced, all eight RFEM fixture contracts load, one connector failure is isolated and bearer/cache do not cross generation.
- [ ] Write restart tests: Host snapshot → Agent restart → no callable connector until Host reapplies; preferences survive in the official Store; lease expiry closes calls; a fresh generation invalidates old tools/grants.
- [ ] Write a Rust end-to-end test with a test-key-signed archive and real HTTP test server. Exercise download, verify, install, save fake secret via test adapter, start probe process, attach, renew, drain, stop, restart Host state and uninstall.
- [ ] Include crash injection after every installer journal phase and Provider state transition. Recovery may remove only the operation's own staging/orphan and cannot corrupt an active package.
- [ ] Add Playwright coverage for sidebar navigation, catalog/detail, manual-key controls, all public states, operations, complete eight-tool list, preferences, diagnostics, responsive layout, keyboard focus and light/dark themes.
- [ ] Ensure browser fixture explicitly identifies itself and never claims native install, Credential Manager, process, MCP or RFEM success. Scan `out/` for fixture readiness, fake secret, runtime token and Provider probe filenames.
- [ ] Run Agent focused/full suites, Cargo focused/full gates and Desktop typecheck/Jest/lint/format/build/standard/browser Playwright. Record exact pass/fail/skip counts; no deterministic result is labeled RFEM evidence.

**Review boundary (proposed commit):** `test(plugin): cover deterministic desktop agent lifecycle`

## Task 19: Pass the real signed-artifact and complete eight-tool RFEM gate

**Files:**

- Create: `apps/backend/plugins/dlubal-rfem/tests/live/test_rfem_complete_contract.py`
- Create: `apps/backend/plugins/dlubal-rfem/scripts/run-live-contract.ps1`
- Create: `apps/backend/agent-server/tests/live/test_dlubal_rfem_plugin.py`
- Modify: `apps/desktop/tests/e2e/dlubal-rfem-plugin-tauri-checklist.md`
- Modify after evidence: `apps/desktop/src-tauri/resources/plugins/catalog.v1.json`

**Interfaces:** exact RFEM build `6.14.0013.249`; exact signed candidate artifact and `providerBuildId`; manual Credential Manager key revision; disposable RFEM model; complete Agent→MCP→Provider→RFEM path; no key or raw installation/model path in evidence.

- [x] Confirm RFEM identity through the production detector and require the exact supported build/architecture. Do not accept a nearby build or replace `dlubal.api` online.
- [x] Use a test-owned disposable RFEM model and record a bounded cleanup plan before the first mutating call. Never use an existing user model as the write/calculate/script target.
- [x] Run `run-live-contract.ps1`; it obtains the key from a secure interactive input or the test-owned Credential Manager entry and writes it only through the Provider startup pipe. The harness never imports a Dlubal INI or writes the key to environment/file/command output; the official SDK may perform its approved internal read.
- [x] From the self-contained candidate artifact, verify private Python/import paths and call all eight tools in this order: `health_check`, `get_rfem_application_info`, `inspect_rfem_api`, `write_rfem_model`, `calculate_rfem_model`, `run_rfem_script`, `get_rfem_execution`, `read_rfem_results`.
- [x] For each tool, assert its complete runtime schema/digest first, then verify a concrete safe postcondition. For script execution, capture the stable execution ID, `running` if it exceeds the call wait, terminal journal state and the expected model marker. For result reading, verify calculated result identity/value shape rather than only a non-error string.
- [x] Repeat discovery/calls through Agent Server's real `MCPAdapter` connection and execution gate. Prove Provider `isError` becomes an error ToolMessage, transport loss raises connector failure, and a restarted generation cannot reuse cached tools.
- [x] In a real Tauri WebView, type the key manually, save, start and attach. Reject and then approve representative `write_rfem_model`, `calculate_rfem_model` and `run_rfem_script` calls through the current approval card/resume path; rejected calls must produce zero RFEM mutation.
- [x] Verify disabled-tool/current-run gating, graceful busy stop, explicit force-stop uncertainty, Provider crash, Agent restart/re-attachment, port conflict/reassignment and app-exit process-tree cleanup.
- [x] Observe Provider file-access events with a test-scoped Windows trace and distinguish approved official SDK INI reads from forbidden Host/UI import or key writes. Do not expose user INI contents. Also inspect owned process command/environment, logs, IPC, Agent snapshot/checkpoint and exported diagnostics for secret sentinels.
- [x] Confirm the execution journal is inside the connector data directory, survives Provider restart, and marks unfinished work unknown without replay. Confirm no second Python worker process/listener exists.
- [x] Clean the disposable RFEM model/test records and all test-owned Provider processes, ports, staging and credentials in `finally`; verify zero owned residue without broad deletion.
- [x] Attach sanitized evidence and exact artifact digests to the protected release job. Present the concrete release/tag/asset/catalog diff for final authorization, then publish the GitHub Release and switch the bundled catalog to its fixed HTTPS URL.
- [x] Rebuild Desktop from the production catalog and repeat native install/start/attach/eight-tool discovery plus one read and one approved mutation. Only this result can close P1's real end-to-end gate.

Task 19 closed on 2026-09-14 on RFEM `6.14.0013.249`. The production
catalog artifact installed from its fixed HTTPS release, started from the compact
verified package directory, exposed one Provider process/listener and attached all
eight signed tools to the Agent. The real WebView approval path rejected one script
before Provider dispatch, then approved a disposable write, calculation and cleanup
script. The connector journal contained exactly those three successful executions,
survived Provider/Desktop restarts and never replayed them. Provider crash,
graceful/force stop, Agent restart, occupied-port failure, explicit reassignment and
app-exit cleanup were repeated against the native Host; each replacement used a new
generation and the final exit left zero owned processes/listeners.

A Microsoft-signed Process Monitor 4.11 trace covered the final native Provider
startup. It contained the approved official SDK `config.ini` path marker, while the
file's last-write timestamp remained 2026-07-20 and exact credential-value scans of
the trace, Desktop plugin data and owned command lines found zero matches. The trace,
downloaded utility, disposable model and test listeners were removed. The user's
Credential Manager entry was retained by explicit request, and the user waived the
otherwise planned clean-Windows-user/VM reinstall repetition.

**Review boundary (proposed commit):** `test(rfem): verify complete signed plugin path`

## Task 20: Remove the legacy provider tree and update current documentation only after P1 is green

**Files:**

- Delete: `apps/backend/mcp-providers/**`
- Modify: `AGENTS.md`
- Modify: `README.md`
- Modify: `docs/README.md`
- Modify: `docs/status.md`
- Modify: `docs/governance.md`
- Modify: `docs/architecture/overview.md`
- Modify: `docs/architecture/target-architecture.md`
- Modify: `docs/architecture/adr/0001-separate-desktop-agent-and-provider-runtime-boundaries.md`
- Modify: `docs/development/setup.md`
- Modify: `docs/development/testing.md`
- Modify: `apps/desktop/AGENTS.md`
- Modify: `apps/desktop/src-tauri/AGENTS.md`
- Modify: `apps/desktop/docs/architecture.md`
- Modify: `apps/desktop/docs/tauri-engineering.md`
- Modify: `apps/backend/agent-server/AGENTS.md`
- Modify: `apps/backend/agent-server/docs/architecture.md`
- Modify: `scripts/check-docs.ps1`
- Modify: `scripts/tests/check-docs.ps1`
- Modify: `scripts/sync-python-environments.ps1`
- Modify or delete: `scripts/install-dlubal-pydantic-schema.ps1`
- Modify: `apps/backend/api-server/tests/unit/test_project_boundary.py`
- Modify only for historical-link hygiene: older Specs that link directly to deleted Provider files

**Interfaces:** active repository path is `apps/backend/plugins`; current docs distinguish implemented P1 evidence from P2/P3 targets. Historical documents may say the old path existed, but must not link to it as current source or drive setup/check scripts.

- [x] Before deletion, run `rg` over the entire legacy directory only to inventory paths/references. Do not open its implementation to make design choices or copy any content.
- [ ] Require the new Provider full suite, clean-runtime artifact test, Agent modern MCP full suite, Tauri full suite, Desktop full suite and real Task 19 gate to be green before deleting the old directory.
- [x] Remove the complete `apps/backend/mcp-providers` tree in one scoped change. Do not leave a compatibility package, re-export, symlink or deprecated runtime fallback.
- [x] Update root/local AGENTS and active architecture/setup/testing/governance maps to `apps/backend/plugins`, new Tauri ownership, direct Agent MCP path and package-local verification commands.
- [x] Update current status with literal evidence levels: source package, signed artifact, native install/process, Agent discovery, individual live RFEM calls and UI approval are separate claims. Record anything skipped as `未验证`, not implemented.
- [x] Update environment/helper scripts to the new independent package path. Remove a helper entirely if it implies installing against RFEM/system Python instead of the package's own environment.
- [x] Keep `api-server` free of plugin dependencies/modules and extend its boundary test to reject both legacy and new Provider package imports.
- [x] Update documentation checkers so the new provider docs are mandatory and no deleted current path is required. Historical Specs can retain explicit migration prose but no live Markdown link to deleted files.
- [x] Run current-doc scans for stale ownership statements and old adapter names, both doc checkers, target Prettier where applicable, scoped `git diff --check`, and all affected owner test suites.
- [x] Run `graphify update .` after code/path deletion and verify the graph contains `apps/backend/plugins/dlubal-rfem` with edges to Tauri lifecycle and Agent MCP contracts, not cross-project imports.

**Review boundary (proposed commit):** `refactor(backend): replace mcp-providers with plugin packages`

## Task 21: Add P2 signed skill components, activation and read-only Agent mounts

**Files:**

- Move and revise: `apps/backend/agent-server/skills/rfem-timber-engineering/**` → `apps/backend/plugins/dlubal-rfem/skills/rfem-timber-engineering/**`
- Modify: `apps/backend/plugins/dlubal-rfem/pyproject.toml`
- Modify: `apps/backend/plugins/dlubal-rfem/packaging/release-input.json`
- Create: `apps/desktop/src-tauri/src/plugins/skills.rs`
- Modify: `apps/desktop/src-tauri/src/plugins/installer.rs`
- Modify: `apps/desktop/src-tauri/src/plugins/types.rs`
- Modify: `apps/desktop/src-tauri/src/agent_server/launcher.rs`
- Create: `apps/backend/agent-server/app/agent/plugin_runtime/skills.py`
- Modify: `apps/backend/agent-server/app/agent/plugin_runtime/preferences.py`
- Modify: `apps/backend/agent-server/app/agent/params/backend/factory.py`
- Modify: `apps/backend/agent-server/app/agent/params/skills/factory.py`
- Modify: `apps/backend/agent-server/app/agent/params/skills/paths.py`
- Modify: `apps/backend/agent-server/app/agent/agent.py`
- Modify: `apps/backend/agent-server/app/control_api/plugin_runtime.py`
- Modify: `apps/backend/agent-server/app/security/auth.py`
- Modify: `apps/desktop/src/components/plugins/plugin-detail.tsx`
- Create: `apps/desktop/src/components/plugins/plugin-skills.tsx`
- Create: focused Rust/Python/Frontend tests for each file group above

**Interfaces:** plugin version `0.2.0`; skill ID `dlubal-rfem/rfem-timber-engineering`; Store namespace `("plugin-runtime", "skill-activation")`; Agent child environment `PLUGIN_CONTENT_ROOT`; virtual mount `/plugin-skills/dlubal-rfem/rfem-timber-engineering/`; static UTF-8 Markdown/text/images/templates only, no executable `scripts/`.

- [ ] Write Host validator RED tests for path escape, symlink/reparse point, hidden executable, dynamic library, script extension, invalid UTF-8/frontmatter, duplicate/global name, excessive file count/size and digest mismatch.
- [ ] Move the existing skill source to the plugin package and revise hard-coded legacy adapter names to native RFEM tool identities plus `requiresTools`. Do not keep a second built-in copy in Agent Server.
- [ ] Add a signed skill component to release metadata with relative path, digest, target `main-agent`, content limits and required native tools. Build a clean-install 0.2.0 artifact; this task does not claim in-place 0.1.0 update support.
- [ ] Let Tauri pass one fixed verified package-content root to Agent child startup. Runtime snapshots carry only relative skill path/digest/component identity; WebView cannot submit a path.
- [ ] Implement `ReadOnlyPluginSkillsBackend` and CompositeBackend routes. Reject write/edit/upload/delete under `/plugin-skills/**`; do not execute skill `scripts` or import Python from the content root.
- [ ] Implement activation records with expected revision and digest consent. New/changed digest defaults off; unchanged digest preserves activation. Missing connector/required tool prevents loading without disabling the Provider.
- [ ] In graph factory, intersect signed Host availability, Agent activation and current selected tools. Pass active virtual paths alongside built-in `/skills/`; apply changes only to new runs.
- [ ] Add UI preview of publisher/package/version/digest, complete `SKILL.md` text and resource list before enable. Explain current-run/new-run behavior and unmet tool conditions.
- [ ] Characterize top-level and general-purpose subagent inheritance on the frozen Deep Agents version. Custom subagents receive a skill only when manifest target explicitly names them.
- [ ] Add adversarial skill text asserting permissions or asking for secrets and prove it changes no tool selection, approval mode, Store auth, file/network capability or system instruction priority.
- [ ] Run Host validation tests, Agent mount/activation/graph tests, Frontend tests and a deterministic “install → preview → enable → new run sees → disable → next run absent” E2E.

**Review boundary (proposed commit):** `feat(plugin): add signed rfem skill components`

## Task 22: Add P3 staged updates, rollback, revocation, diagnostics and production distribution

**Files:**

- Create: `apps/desktop/src-tauri/src/plugins/updater.rs`
- Create: `apps/desktop/src-tauri/src/plugins/diagnostics.rs`
- Modify: `apps/desktop/src-tauri/src/plugins/catalog.rs`
- Modify: `apps/desktop/src-tauri/src/plugins/trust.rs`
- Modify: `apps/desktop/src-tauri/src/plugins/installer.rs`
- Modify: `apps/desktop/src-tauri/src/plugins/lifecycle.rs`
- Modify: `apps/desktop/src-tauri/src/plugins/commands.rs`
- Modify: `apps/desktop/src/components/plugins/plugin-detail.tsx`
- Modify: `.github/workflows/build-dlubal-rfem-plugin.yml`
- Create: update/rollback/revocation/GC/diagnostics tests in Tauri, Agent and Desktop suites
- Modify after gates: production setup/testing/status documents

**Interfaces:** update sequence `download → verify → stage → drain → stop → activate → start → attach`; last-known-good rollback only when software/contract still compatible; signed catalog key rotation/revocation; configuration migration by schema version; GC retains active plus last-known-good; diagnostics export goes only to a user-selected file.

- [ ] Write RED tests for newer release, explicit downgrade, same-version replacement, revoked active release, signing-key rotation, incompatible Host/Agent/startup/config contract, crash at every activation step and failed rollback.
- [ ] Implement staged immutable installation without touching the running generation. Activation first drains/removes/stops, atomically switches active record, starts a new generation and requires successful Agent attachment before declaring complete.
- [ ] If activation fails, roll back only to a still-trusted, exact-RFEM-compatible last-known-good. Otherwise remain stopped with `needsConfiguration`/recovery state; never start an unverified mixture.
- [ ] Add versioned non-secret config migration with backup and rollback. Secret revisions remain in Credential Manager and are never serialized into migration payloads.
- [ ] Implement catalog/public-key rotation only when authorized by the compiled current root or a newer Desktop release. Revocation blocks new install/start and offers a safe stopped-state recovery path.
- [ ] Implement bounded storage GC after successful activation, retaining active + last-known-good + in-flight operation directories. Never delete connector data/journal/credentials without the explicit delete-configuration choice.
- [ ] Implement diagnostics export with allowlisted manifest/state/version/error categories and bounded redacted log excerpts. Exclude secrets, bearers, script/model contents, raw arguments, tracebacks, PIDs and canonical local paths.
- [ ] Complete installer bundling/signing on a clean Windows user profile and test offline startup of an already installed plugin. Failed catalog/download access must leave the active version unchanged.
- [ ] Update long-lived docs/status only with fresh production evidence and run the final matrix below.

**Review boundary (proposed commit):** `feat(plugin): add staged updates and production recovery`

---

## Final Verification Matrix

Run each command from its named project. Record exact exit code/counts and distinguish deterministic, native-host, real MCP and real RFEM evidence.

### Provider package

```powershell
cd apps\backend\plugins\dlubal-rfem
uv lock --check
uv sync --frozen --extra test --python 3.12.10
uv run --frozen --extra test python -c "from importlib.metadata import version; print(version('fastmcp'), version('mcp'), version('dlubal.api'))"
uv run --frozen --extra test python -m pytest -q
uv run --frozen --extra test ruff format --check dlubal_rfem_mcp tests
uv run --frozen --extra test ruff check dlubal_rfem_mcp tests
uv run --frozen --extra test mypy dlubal_rfem_mcp
pwsh -NoProfile -File scripts\build-plugin.ps1
pwsh -NoProfile -File scripts\verify-plugin.ps1
```

Expected dependency output is FastMCP `4.0.3`, MCP `2.2.0`, `dlubal.api` `2.14.13`. The complete suite must assert exactly eight native tools and no RSTAB/RSECTION/legacy-source/runtime fallback.

### Agent Server

```powershell
cd apps\backend\agent-server
uv lock --check
uv sync --frozen --python 3.12.10
uv run --frozen python -c "from importlib.metadata import version; from langchain.mcp import MCPAdapter; from fastmcp.client.group import ClientGroup; print(version('langchain'), version('fastmcp'), version('mcp'))"
uv run --frozen python -m pytest -q tests/agent tests/test_langgraph_config.py tests/settings
uv run --frozen python -m pytest -q
uv run --frozen python scripts/export_plugin_runtime_openapi.py --check
```

The full suite must cover two live test processes, separate auth/failure/cache, leases, generation replacement, selection, approval-before-gate, drain races, fixed diagnostics and no Provider import/process management.

### Tauri Core

```powershell
cd apps\desktop\src-tauri
cargo fmt --check
cargo clippy --all-targets -- -D warnings
cargo test
cargo check
```

Focused ignored Windows credential/real child tests run only with unique test-owned targets and must prove exact cleanup. `cargo test` cannot be replaced by a unit-only subset.

### Desktop Frontend

```powershell
cd apps\desktop
pnpm run generate:plugin-contracts --check
pnpm run typecheck
pnpm test
pnpm run lint
pnpm run format:check
pnpm run build
pnpm run test:e2e
pnpm run test:e2e:browser
pnpm tauri build --no-bundle
```

Static build and browser fixture do not prove Credential Manager, process supervision, Agent MCP or RFEM. `tauri build --no-bundle` proves compilation only; the Task 19 checklist is the native/business evidence.

### Source, naming and ownership scans

```powershell
cd D:\AI\Opendesign
rg -n "langchain_mcp_adapters|langchain-mcp-adapters|MultiServerMCPClient|RuntimeMCPToolsMiddleware|include_runtime_mcp|\.mcp\.json" apps/backend/agent-server
rg -n "fastmcp[^\r\n]*(<3|3\.)|name = \"mcp\"[^\r\n]*1\." apps/backend/agent-server apps/backend/plugins/dlubal-rfem
rg -n "mcp-providers" AGENTS.md README.md docs/README.md docs/status.md docs/governance.md docs/architecture docs/development apps/desktop/AGENTS.md apps/desktop/src-tauri/AGENTS.md apps/desktop/docs scripts
rg -n "OpenDesign|opendesign" apps/backend/plugins apps/backend/agent-server/app/agent/plugin_runtime apps/backend/agent-server/app/control_api/plugin_runtime.py apps/desktop/src-tauri/src/plugins apps/desktop/src/lib/plugins/generated
rg -n "config\.ini|DLUBAL.*KEY|api[_-]?key" apps/backend/plugins/dlubal-rfem/dlubal_rfem_mcp/managed_bootstrap.py apps/desktop/src-tauri/src/plugins apps/backend/agent-server/app/agent/plugin_runtime
```

Interpretation is scoped: the first four commands expect no forbidden active runtime/technical-name matches. The final secret scan is manually reviewed because fixed field IDs and explicit deny tests are legitimate; it must find no Host/UI INI import path or key serialization/logging/environment/argument use; approved official SDK value-only reads are allowed.

### Real RFEM and native Desktop gate

- Build and verify the exact signed candidate before publishing.
- Use only RFEM `6.14.0013.249` with the artifact's `dlubal.api==2.14.13`.
- Enter the key manually in the real plugin page and inspect no secret-bearing output.
- Discover and call all eight tools through the self-contained Provider and modern Agent adapter.
- Verify write/calculate/script approvals and RFEM postconditions on a disposable model.
- Verify Provider/Agent restart, port conflict, drain/force stop, journal unknown semantics and process-tree cleanup.
- Install again from the final fixed HTTPS catalog asset in a real Tauri WebView.
- Record failed/skipped external checks literally; do not infer success from fixture, import, build or `/mcp` connection alone.

### Documentation and graph

```powershell
cd D:\AI\Opendesign
pwsh -NoProfile -File scripts/tests/check-docs.ps1
pwsh -NoProfile -File scripts/check-docs.ps1
git diff --check -- AGENTS.md README.md docs apps/desktop apps/backend scripts .github
graphify update .
```

Review unrelated dirty changes before using a broad path. If an unrelated user-owned file causes a check failure, report the exact file/result and run a scoped affected-file check; never format or discard it to make the gate green.

## Plan Completion Gates

| Gate                 | Required result                                                                                          | Blocks                       |
| -------------------- | -------------------------------------------------------------------------------------------------------- | ---------------------------- |
| G0 Architecture      | ADR accepted, owners/contracts/naming frozen, docs checks green                                          | all source work              |
| G1 Source origin     | verified official sdist, new RFEM-only tree, no legacy reuse                                             | Provider adaptation          |
| G2 Provider contract | FastMCP 4/MCP 2, manual key boundary, durable execution, exact 8 tools                                   | artifact/Agent P1            |
| G3 Agent bridge      | old adapter deleted, per-run MCP discovery/gate/preferences/approval green                               | UI callable state            |
| G4 Host trust        | exact RFEM resolver, signed atomic install, Credential Manager, process/lease/drain green                | native install               |
| G5 Artifact          | isolated Python/SDK, reproducible metadata, signature/SBOM/8-tool digest green                           | release publication          |
| G6 Product UI        | `/plugins`, manual key, state/action/tool/preferences flows green                                        | native acceptance            |
| G7 Real RFEM P1      | all 8 real calls, approval/postconditions, no secret leakage/INI writes/old runtime, final HTTPS install | legacy deletion/status claim |
| G8 Migration         | old directory/runtime references removed; active docs and graph updated                                  | P1 complete                  |
| G9 Skills P2         | signed preview/activation/read-only/new-run behavior green                                               | P2 complete                  |
| G10 Update P3        | staged activation/rollback/revocation/GC/diagnostics/clean install green                                 | production complete          |

## Plan Self-Review Checklist

- [ ] Every Spec P0/P1/P2/P3 item maps to a numbered task and a completion gate.
- [ ] The plan contains no alternative architecture, reduced tool set, unapproved INI credential-import path, generic process/HTTP/file IPC, `api-server` plugin role or old adapter fallback.
- [ ] All eight RFEM tool names appear in Provider contract, UI and real acceptance tasks.
- [ ] Current dirty approval files are explicitly preserved and merged rather than restored.
- [ ] `OpenDesign` appears only in explanatory product/brand/current-repository context, never as a proposed technical identifier; visible plugin copy is Dlubal RFEM.
- [ ] File actions are marked Create/Modify/Delete/Move/Generate and each task has focused RED, minimal implementation, GREEN and broader regression steps.
- [ ] Real RFEM, native Tauri, Agent MCP and deterministic fixture evidence are kept distinct.
- [ ] No checkbox is pre-checked and no task text claims unexecuted behavior is current.
- [ ] Run `rg -n "TO[D]O|TB[D]|FIXM[E]|placeholde[r]|later decid[e]|待[定]|以后再[定]" docs/superpowers/plans/2026-09-12-desktop-plugin-management-dlubal-rfem.md`; expected result is no unresolved planning marker.
- [ ] Run both documentation checkers and scoped `git diff --check` for this plan before handing it off.
