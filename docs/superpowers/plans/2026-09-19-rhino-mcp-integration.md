# Rhino MCP Complete Integration Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use `superpowers:executing-plans` to implement this plan task-by-task in the current session. The user requires no subagents and no worktree. Do not stage, commit, merge, push, reset, clean, discard, or overwrite unrelated tracked/untracked work unless separately authorized. Every task ends with a proposed commit checkpoint for review only; do not create that commit without explicit user authorization.

**Goal:** 将 Rhino 8 + Grasshopper 作为第二个受管工程软件插件完整接入现有插件体系，同时尽量完整保留一次性转换 census 中的 70 个 MCP tools、4 个 resources、2 个 prompts、69 个 native routines 及其 guidance、contract、undo、perception 和 Grasshopper 能力；Bridge 的 schema-backed dispatch 以本地 protocol 定义的 65 个 command 为准。

**Architecture:** Desktop Frontend 只提交安装、更新、卸载、刷新、重试和工具偏好意图；Tauri Core 拥有签名 release、Yak、本机 Rhino 检测、same-user control pipe、Provider process/generation/token 与 Agent attachment；独立 `rhino_mcp` Provider 拥有 MCP contract、严格 schema 校验和 Bridge client；`RhinoMcpBridge` 在 Rhino UI thread 上拥有 RhinoCommon/Grasshopper 操作。正常工具数据路径是 `Agent → MCP Provider → authenticated framed loopback TCP → Rhino Bridge`，不经过 Tauri，也不绑定 Project、文件或 Rhino 实例。

**Tech Stack:** Windows x64；Rhino 8 Desktop + bundled Grasshopper；C# / RhinoCommon，`net48;net8.0`；Python 3.12.10；MCP Python SDK 2.2.0 Streamable HTTP；Tauri 2 / Rust / Tokio / Windows APIs；Next.js 16 / React 19 / TypeScript 6；LangChain 1.4 `MCPAdapter`；pytest、dotnet test、Cargo tests、Jest、Playwright。

**Spec:** [Rhino MCP 插件完整集成设计](../specs/2026-09-18-rhino-mcp-integration-design.md)

## Global Constraints

1. **Approved execution plan.** 用户已批准本计划；本文件仍不证明任何能力已经实现，实际完成状态以实现代码、测试与 SDD ledger 为准。
2. **Current branch/session only.** 不建立 subagent、worktree、临时 feature branch 或第二份仓库 checkout；每步先检查当前 worktree，保留所有无关用户改动。
3. **Exact flat package.** Python import root 必须直接是 `apps/backend/plugins/rhino/rhino_mcp/`。不得创建 `apps/backend/plugins/rhino/provider/` 或 `apps/backend/plugins/rhino/src/`。
4. **One-time internal conversion.** 一次性读取选定源码后，本仓库即为唯一事实源。不得保留 upstream remote、mirror、comparison checkout、sync/update script、patch queue、`ORIGIN*`、upstream README/CHANGELOG、license/copyright/author/project-URL metadata 或源码更新检查。
5. **No branded technical namespace.** `OpenDesign` 仅可保留为产品、窗口、安装包和用户可见品牌；本功能的新目录、module、assembly、namespace、route、event、environment variable、Store key、artifact、pipe 和 protocol sentinel 不使用产品名。
6. **No Rhino application control.** Tauri 不安装、启动、关闭、重启或升级 Rhino；UI 不显示“启动 Rhino”按钮。安装/update/uninstall 需要重启 Rhino 时，只显示 `activationPending` 和人工操作说明。
7. **No Project/file/instance model.** 不增加 Project、Workspace、`.3dm`、文档路径、实例 ID、实例选择、多实例路由或 standalone `/rhino` 页面。
8. **One connection.** 只建模一个已认证 Bridge、一个 Provider process 和一个 Agent attachment；额外 Bridge 注册不得替换当前连接。
9. **Two secret boundaries.** Agent→Provider bearer 与 Provider→Bridge generation token 必须独立、不可互换、仅驻留内存、随 generation 轮换，且不进入文件、参数、环境、URL、日志、diagnostics、checkpoint 或 WebView。
10. **No replay after dispatch.** 请求一旦可能到达 Bridge，timeout、socket drop、Provider crash 或 Rhino exit 均映射为 `resultUnknown`，包括 read-only tool；任何层都不得自动重放。
11. **Preserve RFEM.** Host 提取必须保持现有签名 RFEM catalog canonical serialization、安装、凭据、生命周期、Agent attachment 和 `/plugins` UI 行为；Rhino 不能以散落 `if package_id == "rhino"` 的方式污染 RFEM owner。
12. **Official extension points.** MCP capability 来自真实标准 discovery；Tauri 不保存第二份 tool schema、不代理 tool call、不写 `.mcp.json`、不暴露通用 shell/process/filesystem/HTTP command。
13. **Evidence separation.** deterministic tests、self-contained artifact、真实 Tauri WebView、真实 Rhino 8 和 production publication 分开报告。只有实际运行的检查可更新 `docs/status.md`。
14. **Tests first.** 每个任务先增加会因缺失行为而失败的 focused test，再做最小实现，再跑 focused 和 owner-level regression；不得先批量复制后以“以后补测试”收尾。
15. **Commit checkpoints are inert.** 下列 commit 命令只是审阅边界；未经用户明确授权不得运行。

## Review Focus

实施和审阅必须特别证明以下五条，而不是只证明 happy path：

1. **Stale Bridge rejection:** update/uninstall 后仍驻留 Rhino 内存中的旧 Bridge 尝试重连时，因 release/generation/contract identity 过期被拒绝，不能启动 Provider、不能 attach Agent。
2. **Unknown result, never replay:** tool 已发送到 Bridge 后连接丢失，Provider 返回 `resultUnknown`，Tauri/Agent 不重启或重放该 request ID。
3. **Stable RequestContext:** 一次调用期间用户切换 Rhino/Grasshopper active document，当前调用继续使用进入 UI thread 时捕获的 context，下一次调用才看到新文档。
4. **Yak journal conflict:** `yak list`、journal 和 active outer release 不一致时进入 `repairRequired`，保留旧 release，不启动 Provider、不猜测修复。
5. **RFEM regression boundary:** Host 目录提取和新的 discriminated DTO 不改变既有 RFEM signed manifest bytes、credential flow、start/stop、tool discovery 或 RFEM-specific UI。

---

## Planning Status and Baseline

这是 forward-looking implementation plan。计划生成时的只读基线：

```text
date:   2026-09-19
branch: 005-desktop-agent-product
HEAD:   c3b85b8d3688a8c15d9c71e034b802b82f7a6f96
status: clean
```

The sole transient conversion input is the source tree represented by commit `70b63a2b86e4f92f3250f9a5e4a5813c2a38c163` of the repository named in the approved Spec. It may be read once from a temporary location during Task 1. No remote, checkout, commit marker, source URL, origin note, sync script or comparison workflow is retained under `apps/backend/plugins/rhino`, in a release artifact or in runtime metadata.

执行任一任务前重新运行：

```powershell
git status --short
git rev-parse --abbrev-ref HEAD
git rev-parse HEAD
```

若 worktree 已变化，将新改动视为用户所有，先重新读取受影响文件及其 diff；不得通过 restore、checkout、reset、clean 或覆盖式生成消除它们。

## Official References Rechecked for This Plan

- [MCP Python SDK v2](https://py.sdk.modelcontextprotocol.io/)
- [MCPServer / Streamable HTTP API](https://py.sdk.modelcontextprotocol.io/api/mcp/server/mcpserver/server/)
- [MCP deployment and Host-header protections](https://py.sdk.modelcontextprotocol.io/run/deploy/)
- [MCP tools discovery](https://modelcontextprotocol.io/specification/2026-07-28/server/tools)
- [Rhino PlugInLoadTime](https://developer.rhino3d.com/api/RhinoCommon/html/T_Rhino_PlugIns_PlugInLoadTime.htm)
- [Rhino Project ID](https://developer.rhino3d.com/guides/scripting/projects-create/)
- [Yak CLI](https://developer.rhino3d.com/guides/yak/yak-cli-reference/)
- [Installing and managing Yak packages](https://developer.rhino3d.com/guides/yak/installing-and-managing-packages/)
- [Yak package anatomy](https://developer.rhino3d.com/en/guides/yak/the-anatomy-of-a-package/)
- [Rhino .NET Core / .NET 8 transition](https://developer.rhino3d.com/guides/rhinocommon/moving-to-dotnet-core/)
- [Microsoft .NET target framework guidance](https://learn.microsoft.com/en-us/dotnet/standard/library-guidance/cross-platform-targeting)
- [.NET PipeOptions.CurrentUserOnly](https://learn.microsoft.com/en-us/dotnet/api/system.io.pipes.pipeoptions)
- [Windows named-pipe security](https://learn.microsoft.com/en-us/windows/win32/ipc/named-pipe-security-and-access-rights)
- [GetNamedPipeClientProcessId](https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-getnamedpipeclientprocessid)

Official guidance is applied as follows: Bridge uses `PlugInLoadTime.AtStartup`; Yak is invoked only with fixed local install/list/uninstall commands; Bridge is dual-targeted for Rhino 8's supported .NET transition; the control pipe is current-user restricted on both ends, rejects remote clients, and Tauri verifies the OS-reported client PID instead of trusting payload identity.

## Frozen Identity and Version Matrix

| Concern | Frozen value |
| --- | --- |
| package / connector ID | `rhino` |
| release version | `0.1.0` |
| Python distribution | `rhino-mcp-provider` |
| Python import package | `rhino_mcp` |
| managed entry module | `rhino_mcp.managed_bootstrap` |
| Python | CPython `3.12.10` x86-64 private runtime |
| CPython embeddable input | official `python-3.12.10-embed-amd64.zip`, 11,133,606 bytes, SHA-256 `4acbed6dd1c744b0376e3b1cf57ce906f9dc9e95e68824584c8099a63025a3c3` |
| MCP SDK | `mcp==2.2.0` |
| C# assembly / namespace | `RhinoMcpBridge` |
| stable Rhino plug-in GUID | `74a1e8f4-1134-4686-a3e5-ee8bf393dec9` |
| native target frameworks | `net48;net8.0` |
| Yak package | `rhino-mcp-bridge` |
| outer archive | `rhino-0.1.0-windows-x86_64.zip` |
| control pipe protocol | `rhino-mcp-control-v1` |
| Bridge frame | 4-byte unsigned big-endian length + UTF-8 JSON |
| maximum Bridge frame | `67_108_864` bytes (64 MiB) |
| startup/ready envelope maximum | `65_536` bytes (64 KiB) |
| Agent→Provider transport | authenticated Streamable HTTP on canonical `127.0.0.1` |
| Provider→Bridge transport | authenticated framed TCP on Bridge-assigned ephemeral loopback port |

The GUID above is generated once for this plan and is permanent across all later Rhino plugin versions. It must appear identically in assembly metadata, Yak/release manifest, registration handshake and tests.

## Runtime Topology

```mermaid
flowchart LR
  UI[Desktop /plugins] -->|narrow typed IPC| Host[Tauri PluginManager]
  Host -->|fixed Yak CLI| Yak[Rhino Yak package state]
  Bridge[RhinoMcpBridge in Rhino 8] -->|same-user named pipe registration| Host
  Host -->|bounded stdin envelope| Provider[rhino_mcp Provider]
  Host -->|HostSnapshotV1| Agent[Agent Server]
  Agent -->|Streamable HTTP + bearer| Provider
  Provider -->|framed TCP + bridge token| Bridge
  Bridge -->|InvokeOnUiThread + captured context| Rhino[Active Rhino/GH document]
```

Tauri owns the control plane only. The tool data plane is `Agent → Provider → Bridge → Rhino`; Frontend and Tauri never see tool payloads.

## Target Source Map

### Independent Rhino provider project

```text
apps/backend/plugins/rhino/
├─ pyproject.toml
├─ uv.lock
├─ rhino_mcp/
│  ├─ __init__.py
│  ├─ build_identity.py
│  ├─ managed_bootstrap.py
│  ├─ server.py
│  ├─ bridge.py
│  ├─ validation.py
│  ├─ guidance.py
│  ├─ tools/                         # exact 41-module allowlist in Task 1
│  ├─ prompts/
│  │  └─ assert_general_strategy.py
│  ├─ guides/
│  │  ├─ organization.md
│  │  ├─ overview.md
│  │  ├─ planar_regions.md
│  │  ├─ recovery.md
│  │  ├─ transforms.md
│  │  └─ verification.md
│  └─ static/
│     ├─ rhinoscriptsyntax.py
│     └─ source/                     # exact 27-module allowlist in Appendix A
├─ contracts/
│  ├─ protocol.json
│  ├─ common/definitions.json
│  ├─ commands/                      # exact 65-schema allowlist in Appendix A
│  └─ responses/                     # exact 17-schema allowlist in Appendix A
├─ native/
│  ├─ RhinoMcpBridge.sln
│  ├─ RhinoMcpBridge.csproj
│  ├─ RhinoMcpBridgePlugin.cs
│  ├─ BridgeController.cs
│  ├─ BridgeServer.cs
│  ├─ ControlPipeClient.cs
│  ├─ RequestContext.cs
│  ├─ McpCommandAttribute.cs
│  ├─ Functions/                     # exact production-file allowlist in Task 6
│  ├─ Serializers/Serializer.cs
│  ├─ Properties/AssemblyInfo.cs
│  ├─ package/manifest.yml
│  └─ tests/
│     ├─ RhinoMcpBridge.Tests.csproj
│     ├─ BridgeProtocolTests.cs
│     ├─ CommandRegistryTests.cs
│     ├─ ControlPipeClientTests.cs
│     ├─ RequestContextTests.cs
│     └─ ShutdownTests.cs
├─ packaging/
│  ├─ runtime-lock.json
│  └─ release-template.json
├─ scripts/
│  ├─ build_release.py
│  ├─ build-release.ps1
│  ├─ verify_release.py
│  └─ verify-release.ps1
└─ tests/
   ├─ provider/
   ├─ contracts/
   ├─ native/
   ├─ integration/
   ├─ acceptance/
   └─ fixtures/
```

There is intentionally no `provider/`, no `src/`, no public console entry point, and no upstream-reference file.

### Tauri plugin ownership

```text
apps/desktop/src-tauri/src/plugins/
├─ host/
│  ├─ mod.rs
│  ├─ agent_connection.rs
│  ├─ catalog.rs
│  ├─ download.rs
│  ├─ installer.rs
│  ├─ process.rs
│  ├─ trust.rs
│  └─ types.rs
├─ dlubal_rfem/
│  ├─ mod.rs
│  ├─ lifecycle.rs
│  ├─ secrets.rs
│  └─ software.rs
├─ rhino/
│  ├─ mod.rs
│  ├─ bridge_control.rs
│  ├─ lifecycle.rs
│  ├─ software.rs
│  ├─ state.rs
│  └─ yak.rs
├─ commands.rs
├─ manager.rs
└─ mod.rs
```

`host/` contains only package-neutral trust/download/install/process/Agent-snapshot primitives. `dlubal_rfem/` and `rhino/` own all software-specific behavior. Root `manager.rs` contains a closed package registry and one dispatch point, not conditionals spread through individual operations.

### Frontend plugin ownership

```text
apps/desktop/src/components/plugins/
├─ plugins-page.tsx
├─ plugin-card.tsx
├─ plugin-detail.tsx
├─ plugin-status.tsx
├─ plugin-tools.tsx
├─ dlubal-rfem/
│  ├─ detail.tsx
│  └─ credential-panel.tsx
└─ rhino/
   ├─ detail.tsx
   └─ connection-panel.tsx
```

## Frozen Boundary Contracts

### Release extension without invalidating the signed RFEM catalog

The existing RFEM manifest fields and serialization order/omission semantics remain unchanged. Add only one omitted-when-absent field:

```rust
#[derive(Clone, Debug, Deserialize, Serialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct NativePackageV1 {
    pub package_id: String,
    pub version: Version,
    pub relative_path: String,
    pub sha256: String,
    pub contract_version: u32,
    pub contract_digest: String,
    pub plugin_id: Uuid,
}

pub struct ReleaseManifestV1 {
    // all existing fields remain byte-compatible
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub native: Option<NativePackageV1>,
}
```

The first test for this change compares the pre-change RFEM canonical manifest bytes and signature verification result to a checked-in fixture. `native: None` must emit no `native` key.

### Discriminated Host view

```rust
#[derive(Clone, Debug, Deserialize, Serialize, JsonSchema)]
#[serde(rename_all = "camelCase")]
pub struct PluginViewV1 {
    pub schema_version: u32,
    pub package_id: String,
    pub display_name: String,
    pub plugin_version: Option<Version>,
    pub connector_instance_id: Option<String>,
    pub generation: Option<u64>,
    pub revision: u64,
    pub operation_id: Option<String>,
    pub error: Option<PluginPublicErrorV1>,
    pub detail: PluginDetailV1,
}

#[derive(Clone, Debug, Deserialize, Serialize, JsonSchema)]
#[serde(tag = "kind", rename_all = "camelCase")]
pub enum PluginDetailV1 {
    DlubalRfem {
        software_state: SoftwareStateV1,
        installation_state: InstallationStateV1,
        process_state: ProcessStateV1,
        attachment_state: AttachmentStateV1,
        credential_configured: bool,
        secret_revision: Option<u64>,
        detected_software: Option<DetectedSoftwareV1>,
    },
    Rhino {
        software_state: RhinoSoftwareStateV1,
        installation_state: RhinoInstallationStateV1,
        connection_state: RhinoConnectionStateV1,
        provider_state: ProcessStateV1,
        attachment_state: AttachmentStateV1,
        native_package_version: Option<Version>,
        activation_required: bool,
        ready: bool,
    },
}
```

`PluginLifecycleHintV1` gains `package_id`. `InstallPluginRequestV1` becomes a `#[serde(tag = "packageId")]` enum: RFEM requires `softwareIdentity`; Rhino accepts no software selector, path, port or process input. `refresh_plugin` and `retry_plugin` are narrow generic commands. Existing RFEM `start_plugin`, `stop_plugin`, `reassign_plugin_port`, config and secret commands remain supported and reject `rhino` with a safe unsupported-operation category.

### Managed Provider startup

Tauri invokes only the verified private interpreter with fixed arguments:

```text
runtime/python/python.exe -I -s -m rhino_mcp.managed_bootstrap
```

It writes exactly one bounded stdin JSON document and closes stdin:

```json
{
  "schemaVersion": 1,
  "packageId": "rhino",
  "releaseVersion": "0.1.0",
  "providerBuildId": "sha256:0000000000000000000000000000000000000000000000000000000000000000",
  "connectorInstanceId": "ci_0123456789abcdef0123456789abcdef",
  "generation": 1,
  "mcp": {
    "host": "127.0.0.1",
    "port": 49152,
    "path": "/mcp",
    "bearerToken": "test-provider-token-aaaaaaaaaaaaaaaa"
  },
  "bridge": {
    "host": "127.0.0.1",
    "port": 50123,
    "token": "test-bridge-token-bbbbbbbbbbbbbbbbb"
  },
  "contractRoot": "C:\\fixture\\packages\\rhino\\0.1.0\\contracts",
  "requestTimeoutMs": 15000
}
```

Unknown fields, wrong package/version/build, non-IPv4-loopback host, path other than `/mcp`, out-of-range port, identical tokens, oversized input or missing contract root fail before either socket is opened. The single top-level unsigned 64-bit `generation` is authoritative for both Provider and Bridge; it is not duplicated inside `bridge`. `providerBuildId` identifies the exact generated Provider build and is also the Bridge authentication identity field. Provider hashes the validated `contracts/protocol.json` as `sha256:<lowercase-hex>` for `contractDigest`. Stdout emits one bounded lifecycle record only:

```json
{
  "schemaVersion": 1,
  "kind": "ready",
  "packageId": "rhino",
  "connectorInstanceId": "ci_0123456789abcdef0123456789abcdef",
  "generation": 1,
  "providerBuildId": "sha256:0000000000000000000000000000000000000000000000000000000000000000",
  "port": 49152
}
```

### Bridge registration and data protocol

Control-pipe registration contains only declared version/identity/capability fields; PID is deliberately absent because Tauri obtains it from Windows:

```json
{
  "schemaVersion": 1,
  "kind": "register",
  "protocol": "rhino-mcp-control-v1",
  "pluginId": "74a1e8f4-1134-4686-a3e5-ee8bf393dec9",
  "bridgeVersion": "0.1.0",
  "bridgeContractVersion": 1,
  "rhinoMajor": 8,
  "capabilityDigest": "sha256:1111111111111111111111111111111111111111111111111111111111111111"
}
```

After OS identity and release validation, Tauri sends a one-use lease containing `generation`, Bridge token and release/contract identities. Bridge then binds `TcpListener(IPAddress.Loopback, 0)`, reports the assigned port on the pipe, and accepts exactly one Provider connection. Its first framed message is:

```json
{
  "type": "authenticate",
  "generation": 1,
  "token": "test-bridge-token-bbbbbbbbbbbbbbbbb",
  "providerBuildId": "sha256:0000000000000000000000000000000000000000000000000000000000000000",
  "contractDigest": "sha256:2222222222222222222222222222222222222222222222222222222222222222"
}
```

Only a successful `authenticated` response permits command frames. The Bridge rejects zero-length, over-64-MiB, invalid UTF-8, invalid JSON, pre-auth command, stale generation and a second Provider connection. There is no unframed fallback.

### Public Rhino state and errors

```text
softwareState:     notDetected | compatible | unsupported
installationState:notInstalled | activationPending | installed | repairRequired
connectionState:   waitingForRhino | connecting | connected | reconnecting | error
attachmentState:   detached | discovering | attached | error
```

`ready` is derived and true only when compatible software, exact native version, authenticated Bridge, ready Provider, attached Agent and matching tool digest all hold simultaneously.

Only these Rhino categories cross IPC: `unsupportedRhinoVersion`, `yakUnavailable`, `nativePackageFailed`, `bridgeRejected`, `bridgeIncompatible`, `providerStartFailed`, `providerExited`, `attachmentRejected`, `toolCatalogMismatch`, `resultUnknown`. Raw PID, path, command line, token, environment, stack trace and tool payload never cross IPC.

## Spec Coverage Map

| Spec section | Planned enforcement |
| --- | --- |
| 1. Goal/scope | Goal, Tasks 1–20, Completion Gates |
| 2. Explicit non-goals | Global Constraints 6–8 and 12; Tasks 14, 17, 19 |
| 3. Technical naming | Frozen Identity Matrix; Tasks 1, 5, 9, 10 |
| 4. Current boundaries to correct | Tasks 8, 14, 15, 17 |
| 5. Overall architecture | Runtime Topology and Frozen Boundary Contracts |
| 6. Flat Provider structure | Task 1 source/layout/hygiene tests |
| 7. One-time conversion | Tasks 1–3 and 5–7; Appendices A/B |
| 8. Bridge lifecycle | Tasks 5–7, 12, 13 |
| 9. Python MCP Provider | Tasks 2–4, 10, 15 |
| 10. Tauri structure | Tasks 8–14 |
| 11. Detection and Yak | Task 11 |
| 12. Release/version | Tasks 9, 10, 18 |
| 13. Single-connection state | Tasks 11–14 |
| 14. Agent integration | Task 15 |
| 15. Desktop Frontend | Tasks 16–17 |
| 16. Security policy | Tasks 2, 4, 7, 9, 12–15 |
| 17. Test/acceptance | RED/GREEN steps in every task; Tasks 18–19 |
| 18. Long-lived docs/status | Task 20 |
| 19. Required order | Numbered task dependency order |
| 20. Definition of done | Completion Gates and Verification Matrix |

## Execution Tasks

### Task 1: Freeze the one-time source census and establish the flat Python project

**Files:**

- Create: `apps/backend/plugins/rhino/pyproject.toml`
- Create: `apps/backend/plugins/rhino/uv.lock`
- Create: `apps/backend/plugins/rhino/rhino_mcp/__init__.py`
- Create: `apps/backend/plugins/rhino/rhino_mcp/tools/__init__.py`
- Create: all 41 files under `apps/backend/plugins/rhino/rhino_mcp/tools/` listed below
- Create: `apps/backend/plugins/rhino/rhino_mcp/prompts/__init__.py`
- Create: `apps/backend/plugins/rhino/rhino_mcp/prompts/assert_general_strategy.py`
- Create: six files under `apps/backend/plugins/rhino/rhino_mcp/guides/`
- Create: `apps/backend/plugins/rhino/rhino_mcp/static/__init__.py`
- Create: `apps/backend/plugins/rhino/rhino_mcp/static/rhinoscriptsyntax.py`
- Create: 27 files under `apps/backend/plugins/rhino/rhino_mcp/static/source/` listed in Appendix A
- Create: `apps/backend/plugins/rhino/contracts/protocol.json`
- Create: `apps/backend/plugins/rhino/contracts/common/definitions.json`
- Create: 65 command and 17 response schema files listed in Appendix A
- Create: `apps/backend/plugins/rhino/tests/contracts/test_source_census.py`
- Create: `apps/backend/plugins/rhino/tests/contracts/test_source_hygiene.py`
- Create: `apps/backend/plugins/rhino/tests/provider/test_installed_layout.py`
- Create: `apps/backend/plugins/rhino/tests/fixtures/expected_source_census.json`
- Create: the exact 14 converted baseline test files listed in Appendix B

**Interfaces:** Consumes the approved Spec and a transient one-time read of the selected source snapshot. Produces the repository-owned package boundary and immutable first-conversion census; does not produce a runnable Provider yet.

Exact Python tool module allowlist:

```text
_grasshopper_common.py
advanced_geometry.py
analyze_objects.py
boolean_operations.py
capture_viewport.py
create_layer.py
create_object.py
create_objects.py
create_planar_region.py
curve_operations.py
delete_layer.py
delete_object.py
describe_capabilities.py
execute_rhinocommon_csharp_code.py
execute_rhinoscript_python_code.py
get_commands.py
get_document_summary.py
get_modeling_guidance.py
get_object_info.py
get_objects.py
get_or_set_current_layer.py
get_selected_objects_info.py
grasshopper_build.py
grasshopper_catalog.py
grasshopper_components.py
grasshopper_connections.py
grasshopper_document.py
grasshopper_graph.py
grasshopper_mutation.py
grasshopper_parameters.py
grasshopper_preview.py
grasshopper_solution.py
measure_objects.py
modify_object.py
modify_objects.py
object_attributes.py
rhinoscript_docs.py
run_command.py
section_profile.py
select_objects.py
undo.py
```

- [x] Write `test_source_census.py` first. It must assert: direct `rhino_mcp/`; no `provider/` or `src/`; 41 exact Python tool modules; six exact guides; 27 exact RhinoScript source-document modules; 65 exact command schemas; 17 exact response schemas; and the 14 converted baseline test identities in Appendix B. Task 3 separately owns runtime discovery counts of 70/4/2.

```python
def test_flat_layout_and_first_conversion_floor(project_root: Path) -> None:
    assert (project_root / "rhino_mcp" / "__init__.py").is_file()
    assert not (project_root / "provider").exists()
    assert not (project_root / "src").exists()
    assert _names(project_root / "rhino_mcp" / "tools", "*.py") - {"__init__.py"} == EXPECTED_TOOL_MODULES
    assert _names(project_root / "contracts" / "commands", "*.json") == EXPECTED_COMMAND_SCHEMAS
    assert _names(project_root / "contracts" / "responses", "*.json") == EXPECTED_RESPONSE_SCHEMAS
```

- [x] Write `test_source_hygiene.py` first. It must reject any file/directory named `LICENSE*`, `COPYING*`, `NOTICE*`, `ORIGIN*`, `.git`, `README*`, `CHANGELOG*`, `experiments`, any upstream repository URL, old `rhinomcp` import/distribution, `mcpstart|mcpstop|mcptest|mcpversion`, `RHINO_MCP_HOST|RHINO_MCP_PORT|RHINO_MCP_ALLOW_REMOTE`, public console scripts, and technical identifiers containing `opendesign` case-insensitively. The test must allow visible product copy only outside this project; inside this project the token is absent.
- [x] Write `test_installed_layout.py` first. It builds a wheel into pytest's temporary directory, lists wheel members, and asserts only `rhino_mcp/**` plus distribution metadata are packaged; `native/`, `contracts/`, `scripts/`, `tests/` and repository-root helper directories are excluded.
- [x] Run RED before creating source files:

```powershell
cd apps\backend\plugins\rhino
uv run --python 3.12.10 pytest tests/contracts/test_source_census.py tests/contracts/test_source_hygiene.py tests/provider/test_installed_layout.py -q
```

Expected: FAIL because the project/package/census does not yet exist. A collection error is acceptable only for this first RED run and must be replaced by assertions once `pyproject.toml` exists.

- [x] Create `pyproject.toml` with `setuptools.build_meta`, distribution `rhino-mcp-provider`, version `0.1.0`, `requires-python = ">=3.12,<3.13"`, direct constraints `mcp==2.2.0`, `jsonschema>=4.23,<5`, `pydantic>=2.13,<3`, `starlette>=1,<2` and `uvicorn[standard]>=0.30,<1`, plus test extras `build>=1,<2`, `httpx>=0.28,<1`, `mypy>=1.15,<2`, `pytest>=8,<10`, `pytest-asyncio>=1,<2` and `ruff>=0.12,<1`. Do not declare `[project.scripts]`, `readme`, `license`, `authors` or project URLs.
- [x] Configure only the flat package and required package data:

```toml
[tool.setuptools.packages.find]
where = ["."]
include = ["rhino_mcp*"]
namespaces = false

[tool.setuptools.package-data]
rhino_mcp = ["guides/*.md", "static/*.py", "static/source/*.py"]
```

- [x] Perform the one-time internal conversion into the exact allowlists. Rename every Python import from `rhinomcp` to `rhino_mcp` while copying. Do not copy any Git metadata, root documentation, CI, release metadata, experiments, assets, manual install scripts, public CLI or old packaging metadata. The transient source location must remain outside this repository and must be removed after the census is frozen; do not add a repeatable upstream importer or sync script.
- [x] Convert the 12 original Provider test modules, `contracts/test_schemas.py`, and the guidance/resource installation check into the 14 repository-owned baseline tests under `tests/provider/` and `tests/contracts/`; rename them for local ownership while preserving their assertions. Record their exact identities in `expected_source_census.json`.
- [x] Run GREEN after generating `uv.lock`:

```powershell
uv lock
uv lock --check
uv sync --frozen --extra test --python 3.12.10
uv run --frozen --extra test pytest tests/contracts/test_source_census.py tests/contracts/test_source_hygiene.py tests/provider/test_installed_layout.py -q
```

Expected: PASS for the physical source/schema/test census. Runtime discovery counts are introduced as failing tests and made GREEN entirely inside Task 3.

- [x] Run a repository-only forbidden-path scan:

```powershell
rg -n -i "github\.com/jingcheng-chen|\brhinomcp\b|mcpstart|mcpstop|mcptest|mcpversion|opendesign" apps/backend/plugins/rhino
Get-ChildItem apps/backend/plugins/rhino -Recurse -Force | Where-Object { $_.Name -match '^(LICENSE|COPYING|NOTICE|ORIGIN|README|CHANGELOG)' }
```

Expected: no matches. Test names may encode rejected behavior without embedding the forbidden source URL or old package token.

- [ ] **Commit checkpoint — do not execute without explicit user authorization:**

```powershell
git add -- apps/backend/plugins/rhino
git commit -m "feat(rhino): establish flat provider source boundary"
```

### Task 2: Replace the legacy socket behavior with strict authenticated Bridge transport

**Files:**

- Create: `apps/backend/plugins/rhino/rhino_mcp/bridge.py`
- Modify: `apps/backend/plugins/rhino/rhino_mcp/validation.py`
- Create: `apps/backend/plugins/rhino/tests/provider/test_bridge_protocol.py`
- Create: `apps/backend/plugins/rhino/tests/provider/test_bridge_authentication.py`
- Create: `apps/backend/plugins/rhino/tests/provider/test_result_unknown.py`
- Create: `apps/backend/plugins/rhino/tests/fixtures/bridge_contract.py`
- Modify: `apps/backend/plugins/rhino/rhino_mcp/server.py` to route current tool calls through the authenticated client
- Modify: `apps/backend/plugins/rhino/tests/provider/test_connection.py`, `test_integration.py`, `test_negative_zero.py`, `test_plugin_compatibility.py`, and `test_validation.py`
- Modify: `apps/backend/plugins/rhino/tests/fixtures/mock_rhino_server.py` to use only the authenticated framed contract

**Interfaces:** Consumes only the bounded Bridge endpoint/token/generation supplied by managed startup and the repository-owned JSON Schemas. Produces a synchronous serialized request/response client used by tool wrappers; never discovers host/port from environment.

- [x] Write framing tests first for fragmented header/payload, back-to-back frames, exact 64 MiB acceptance, zero/oversize rejection, invalid UTF-8, invalid JSON, pre-auth command rejection and no legacy unframed sniff/fallback.
- [x] Write auth tests first. They prove the first outgoing frame is `authenticate`; a wrong token/generation/build/contract digest closes the socket; successful auth happens once per socket; and no command can be sent before success.
- [x] Write the Review Focus `resultUnknown` test first. The fake Bridge reads the full command frame and closes without a response. Tests assert exactly one command frame was observed, the public error category is `resultUnknown`, and a second connection/request never occurs—even for `get_document_summary`.

```python
with pytest.raises(BridgeResultUnknown) as caught:
    client.call("get_document_summary", {})
assert caught.value.category == "resultUnknown"
assert fake_bridge.command_count == 1
assert fake_bridge.connection_count == 1
```

- [x] Run RED:

```powershell
uv run --frozen --extra test pytest tests/provider/test_bridge_protocol.py tests/provider/test_bridge_authentication.py tests/provider/test_result_unknown.py -q
```

Expected: FAIL because `rhino_mcp.bridge` does not yet implement the contract.

- [x] Implement `encode_frame`, `read_exact`, `read_frame`, strict response parsing and `BridgeClient`. Use one lock around each request/response pair. Take endpoint, timeout, generation, token, build ID and contract digest only through a validated `BridgeConfig`; managed bootstrap is a later task.
- [x] Distinguish errors precisely:

```python
class BridgeRejected(Exception): ...          # authentication rejected before dispatch
class BridgeProtocolError(Exception): ...     # malformed peer data / schema infrastructure
class BridgeResultUnknown(Exception): ...     # command may have executed
class RhinoCommandError(Exception): ...       # typed Rhino error response
```

Connection failure before any command bytes are written is retryable only as a new user/Agent request. Any failure after `sendall(frame)` begins is `BridgeResultUnknown`; the client itself never reconnects/retries.
- [x] Make `validation.py` resolve schemas only from the exact canonical `contractRoot`. Every declared command must have a command schema and an explicitly mapped response schema or explicit `noResultSchema` registry entry. Missing/unreadable `$ref` is `schemaInfrastructureError`; a post-dispatch response violation is reported as a contract violation without claiming the Rhino action did not occur.
- [x] Run GREEN and the converted connection/validation/error regressions:

```powershell
uv run --frozen --extra test pytest tests/provider/test_bridge_protocol.py tests/provider/test_bridge_authentication.py tests/provider/test_result_unknown.py tests/provider/test_connection.py tests/provider/test_tool_errors.py tests/provider/test_validation.py -q
```

Expected: PASS with no retry assertion and no access to environment-based host/port.

- [ ] **Commit checkpoint — do not execute without explicit user authorization:**

```powershell
git add -- apps/backend/plugins/rhino/rhino_mcp/bridge.py apps/backend/plugins/rhino/rhino_mcp/validation.py apps/backend/plugins/rhino/tests
git commit -m "feat(rhino): enforce authenticated framed bridge protocol"
```

### Task 3: Register the complete MCP tool, resource, prompt, guidance and static-doc surface

**Files:**

- Modify: `apps/backend/plugins/rhino/rhino_mcp/__init__.py`
- Modify: `apps/backend/plugins/rhino/rhino_mcp/server.py`
- Modify: all 41 `apps/backend/plugins/rhino/rhino_mcp/tools/*.py` modules
- Modify: `apps/backend/plugins/rhino/rhino_mcp/prompts/assert_general_strategy.py`
- Create: `apps/backend/plugins/rhino/rhino_mcp/guidance.py`
- Modify: six `apps/backend/plugins/rhino/rhino_mcp/guides/*.md` files
- Modify: `apps/backend/plugins/rhino/rhino_mcp/static/rhinoscriptsyntax.py`
- Modify: 27 `apps/backend/plugins/rhino/rhino_mcp/static/source/*.py` files
- Create: `apps/backend/plugins/rhino/tests/provider/test_mcp_census.py`
- Create: `apps/backend/plugins/rhino/tests/provider/test_mcp_annotations.py`
- Create: `apps/backend/plugins/rhino/tests/provider/test_resources_prompts.py`
- Modify: `apps/backend/plugins/rhino/tests/provider/test_installed_layout.py`
- Modify: converted baseline tests under `apps/backend/plugins/rhino/tests/provider/`
- Create: `apps/backend/plugins/rhino/tests/fixtures/expected_mcp_catalog.json`

**Interfaces:** Consumes `BridgeClient` and repository contracts. Produces the authoritative MCP discovery surface: 70 tools, 4 resources and 2 prompts. Tauri and Agent consume only real discovery/digests, never a hand-maintained copy.

- [ ] Write `test_mcp_census.py` first against an in-process MCP client. Compare the sorted discovered native names to `expected_mcp_catalog.json`, not only the count; also assert exactly 70 tools, 4 resources and 2 prompts.
- [ ] Freeze `expected_mcp_catalog.json` by enumerating the one-time converted decorators before behavior edits, then review the list against command/resource/prompt source. The fixture contains names and normalized descriptions/schemas/annotations, but no origin metadata.
- [ ] Write annotation tests first. Every discovered tool must have a description and complete MCP annotations. Cross-check its read-only/mutation classification with the command contract and later C# `McpCommandAttribute` fixture; unknown or contradictory risk is a hard failure. Assert the three high-risk tools are present: `run_command`, `execute_rhinoscript_python_code`, `execute_rhinocommon_csharp_code`.
- [ ] Write resource/prompt tests first for exactly four registrations—`rhinoscript://modules`, `rhinoscript://module/{module_name}`, `rhinoscript://function/{function_name}` and `rhino://guidance/{topic}`—and exactly two prompts—`asset_general_strategy` and `rhinoscript_workflow`. The guidance resource is the MCP-readable projection of the retained six packaged guides; it accepts only the six fixed topic names. Assert guides/static documentation load through `importlib.resources` from the wheel installed into an isolated temporary target, with locked test dependencies supplied by the Provider test environment.
- [ ] Run RED:

```powershell
uv run --frozen --extra test pytest tests/provider/test_mcp_census.py tests/provider/test_mcp_annotations.py tests/provider/test_resources_prompts.py tests/provider/test_installed_layout.py -q
```

Expected: FAIL because the converted modules still import/register the old package/server behavior or lack normalized annotations.

- [ ] Replace implicit `pkgutil` auto-import with one explicit ordered registration table in `server.py`. The table imports every public tool callable and registers it exactly once. Private `_grasshopper_common.py` remains a helper. A duplicate name, missing expected callable or extra unreviewed callable fails startup and the census test.
- [ ] Preserve full tool descriptions, typed inputs, return data, dry-run support, capability/version gate, negative-zero normalization, `_delta`/`_health`, Grasshopper batch semantics, undo/redo and actionable errors. Replace only invalid operational advice: no `mcpstart`, public package manager, `uvx`, fixed port or upstream update wording.
- [ ] Make every tool receive the process-owned `BridgeClient` through MCP lifespan/application context; no module may create a socket or read transport environment variables.
- [ ] Keep guidance solely in `rhino_mcp/guides/`. `get_modeling_guidance` and both prompts load it via `importlib.resources`; do not create a second root `guidance/`.
- [ ] Run GREEN and the complete converted 14-test baseline:

```powershell
uv run --frozen --extra test pytest tests/provider tests/contracts -q
```

Expected: PASS; census reports exactly `70 tools / 4 resources / 2 prompts / 41 tool modules / 65 command schemas / 17 response schemas`.

- [ ] Run static checks:

```powershell
uv run --frozen --extra test ruff format --check rhino_mcp tests
uv run --frozen --extra test ruff check rhino_mcp tests
uv run --frozen --extra test mypy rhino_mcp
```

Expected: PASS.

- [ ] **Commit checkpoint — do not execute without explicit user authorization:**

```powershell
git add -- apps/backend/plugins/rhino/rhino_mcp apps/backend/plugins/rhino/tests apps/backend/plugins/rhino/contracts
git commit -m "feat(rhino): preserve complete MCP capability surface"
```

### Task 4: Implement the bounded managed Streamable HTTP bootstrap

**Files:**

- Create: `apps/backend/plugins/rhino/rhino_mcp/managed_bootstrap.py`
- Create: `apps/backend/plugins/rhino/rhino_mcp/build_identity.py`
- Modify: `apps/backend/plugins/rhino/rhino_mcp/server.py`
- Create: `apps/backend/plugins/rhino/tests/provider/test_managed_bootstrap.py`
- Create: `apps/backend/plugins/rhino/tests/provider/test_mcp_auth.py`
- Create: `apps/backend/plugins/rhino/tests/integration/test_streamable_http.py`
- Create: `apps/backend/plugins/rhino/tests/integration/test_process_bootstrap.py`

**Interfaces:** Consumes the exact 64-KiB stdin envelope from Tauri. Produces one lifecycle-only stdout ready record and an authenticated canonical `/mcp` endpoint. It never accepts CLI flags, environment configuration, non-loopback bind, alternate path or remote callers.

- [ ] Write envelope RED tests for unknown/missing fields, wrong schema/package/release/build, malformed connector ID/digest, equal tokens, non-`127.0.0.1` host, port outside `1024..65535`, path other than `/mcp`, noncanonical/missing contract directory and payload over 64 KiB.
- [ ] Write auth RED tests that issue MCP initialize/tools-list with: no `Authorization`; wrong scheme; wrong bearer; query token; valid bearer. In the deterministic fixture, only exact `Authorization: Bearer test-provider-token-aaaaaaaaaaaaaaaa` succeeds. Host validation must reject non-loopback/invalid Host values while accepting the actual canonical loopback authority.
- [ ] Write process RED test spawning `python -I -s -m rhino_mcp.managed_bootstrap`, writing one envelope then closing stdin. Assert exactly one JSON ready line, no secret echo, matching identity, working initialize/tools/list/resources/list/prompts/list, and clean shutdown.
- [ ] Run RED:

```powershell
uv run --frozen --extra test pytest tests/provider/test_managed_bootstrap.py tests/provider/test_mcp_auth.py tests/integration/test_streamable_http.py tests/integration/test_process_bootstrap.py -q
```

Expected: FAIL because the managed module/server is absent.

- [ ] Implement an exact Pydantic/dataclass envelope with `extra="forbid"`, bounded stdin read, zeroized best-effort secret containers, safe errors and no logging of the input. Validate `contractRoot` and release/build identity before opening Bridge or MCP listeners.
- [ ] Configure MCP SDK 2.2.0 Streamable HTTP directly. Bind canonical IPv4 loopback only and use its first-party `TokenVerifier`, `BearerAuthBackend` and `RequireAuthMiddleware` with exact Host/Origin validation. This opaque bearer is a short-lived Tauri-issued app credential, not an OAuth grant; do not invent an unreachable OAuth issuer or advertise an OAuth flow. Keep `/mcp` as the only HTTP route. No health/debug endpoint may expose configuration; readiness remains stdout plus Host-side authenticated MCP initialize.
- [ ] Emit ready only after Bridge authentication succeeds and the MCP listener is accepting requests. If Bridge is unavailable/rejected, exit with a safe categorized stderr record and never claim ready.
- [ ] Run GREEN, then full Provider gates:

```powershell
uv lock --check
uv run --frozen --extra test pytest -q
uv run --frozen --extra test ruff format --check rhino_mcp tests
uv run --frozen --extra test ruff check rhino_mcp tests
uv run --frozen --extra test mypy rhino_mcp
```

Expected: all deterministic Provider/contract tests PASS; real Rhino acceptance remains explicitly not run.

- [ ] **Commit checkpoint — do not execute without explicit user authorization:**

```powershell
git add -- apps/backend/plugins/rhino/rhino_mcp apps/backend/plugins/rhino/tests apps/backend/plugins/rhino/pyproject.toml apps/backend/plugins/rhino/uv.lock
git commit -m "feat(rhino): add managed authenticated MCP bootstrap"
```

### Task 5: Create the permanent Rhino plug-in identity and official multi-target native solution

**Files:**

- Create: `apps/backend/plugins/rhino/native/RhinoMcpBridge.sln`
- Create: `apps/backend/plugins/rhino/native/RhinoMcpBridge.csproj`
- Create: `apps/backend/plugins/rhino/native/RhinoMcpBridgePlugin.cs`
- Create: `apps/backend/plugins/rhino/native/Properties/AssemblyInfo.cs`
- Create: `apps/backend/plugins/rhino/native/package/manifest.yml`
- Create: `apps/backend/plugins/rhino/native/tests/RhinoMcpBridge.Tests.csproj`
- Create: `apps/backend/plugins/rhino/native/tests/PluginIdentityTests.cs`
- Create: `apps/backend/plugins/rhino/tests/native/test_native_source_hygiene.py`

**Interfaces:** Establishes the Rhino-loaded assembly/Yak identity only. It does not yet implement the control pipe or command execution.

- [ ] Write `PluginIdentityTests.cs` first. Assert assembly/namespace `RhinoMcpBridge`, GUID `74a1e8f4-1134-4686-a3e5-ee8bf393dec9`, version `0.1.0`, both target framework build outputs, identical GUID/assembly name across TFMs, and `RhinoMcpBridgePlugin.LoadTime == PlugInLoadTime.AtStartup`.
- [ ] Write native hygiene tests first. Require the official `net48;net8.0` target matrix and a C# language version that supports nullable annotations for both targets. Reject stale `net7.0`, old assembly/namespace, `Commands/`, `MCPStartCommand`, `MCPStopCommand`, `MCPTestCommand`, `MCPVersionCommand`, `TestAllFunctions` or `TestGrasshopperFunctions` in production, `install.sh`, `launchSettings.json`, remote-host switches and technical product-brand tokens.
- [ ] Run RED:

```powershell
cd apps\backend\plugins\rhino
dotnet test native/RhinoMcpBridge.sln -c Release
uv run --frozen --extra test pytest tests/native/test_native_source_hygiene.py -q
```

Expected: FAIL because the native solution does not yet exist.

- [ ] Create an SDK-style plugin project with:

```xml
<PropertyGroup>
  <TargetFrameworks>net48;net8.0</TargetFrameworks>
  <LangVersion>12.0</LangVersion>
  <AssemblyName>RhinoMcpBridge</AssemblyName>
  <RootNamespace>RhinoMcpBridge</RootNamespace>
  <Version>0.1.0</Version>
  <Platforms>x64</Platforms>
  <EnableDynamicLoading>true</EnableDynamicLoading>
  <TargetExt>.rhp</TargetExt>
</PropertyGroup>
```

Pin `RhinoCommon==8.17.25066.7001` with runtime assets excluded, `Grasshopper==8.17.25066.7001`, `Newtonsoft.Json==13.0.3`, `Microsoft.CodeAnalysis.CSharp.Scripting==4.8.0` and `System.Drawing.Common==8.0.0`. Suppress only the documented RhinoCommon `NU1701` fallback warning, following McNeel's current SDK-style sample. Do not add a Mac target or post-build install target. Rhino 8.20 defaults to .NET 8; Rhino 8 Windows .NET Framework fallback remains available but is deprecated for Rhino 9.
- [ ] Implement the identity-only `RhinoMcpBridgePlugin` with `LoadTime` returning `AtStartup`; this task's `OnLoad` only returns success. It performs no blocking I/O, Python/Rhino/Desktop launch, UI, command registration, or connector startup; the control connector is added in its later native lifecycle task.
- [ ] Create a top-level Yak `manifest.yml` with package name `rhino-mcp-bridge`, version `0.1.0`, Rhino 8 compatibility, stable GUID, required `authors: [Rhino MCP Developer]` and `description`, and no public source/repository/update/license/copyright metadata. Omit the optional Yak `icon` field (Yak package icons must be PNG/JPEG); no custom visual asset is needed for plug-in identity. The packaged TFM directories are populated by Task 10, not by post-build copies into Rhino directories.
- [ ] Run GREEN:

```powershell
dotnet build native/RhinoMcpBridge.sln -c Release
dotnet test native/RhinoMcpBridge.sln -c Release
uv run --frozen --extra test pytest tests/native/test_native_source_hygiene.py -q
```

Expected: both `net48` and `net8.0` build; identity/hygiene tests PASS without warnings.

- [ ] **Commit checkpoint — do not execute without explicit user authorization:**

```powershell
git add -- apps/backend/plugins/rhino/native apps/backend/plugins/rhino/tests/native
git commit -m "feat(rhino): establish dual-target bridge identity"
```

### Task 6: Convert all production native handlers onto one captured RequestContext

**Files:**

- Create: `apps/backend/plugins/rhino/native/RequestContext.cs`
- Create: `apps/backend/plugins/rhino/native/McpCommandAttribute.cs`
- Create: `apps/backend/plugins/rhino/native/Functions/AdvancedGeometry.cs`
- Create: `apps/backend/plugins/rhino/native/Functions/AnalyzeObjects.cs`
- Create: `apps/backend/plugins/rhino/native/Functions/BooleanOperations.cs`
- Create: `apps/backend/plugins/rhino/native/Functions/CaptureViewport.cs`
- Create: `apps/backend/plugins/rhino/native/Functions/CreateLayer.cs`
- Create: `apps/backend/plugins/rhino/native/Functions/CreateObject.cs`
- Create: `apps/backend/plugins/rhino/native/Functions/CreateObjects.cs`
- Create: `apps/backend/plugins/rhino/native/Functions/CreatePlanarRegion.cs`
- Create: `apps/backend/plugins/rhino/native/Functions/CurveOperations.cs`
- Create: `apps/backend/plugins/rhino/native/Functions/DeleteLayer.cs`
- Create: `apps/backend/plugins/rhino/native/Functions/DeleteObject.cs`
- Create: `apps/backend/plugins/rhino/native/Functions/DescribeCapabilities.cs`
- Create: `apps/backend/plugins/rhino/native/Functions/ExecuteRhinoCommonCSharp.cs`
- Create: `apps/backend/plugins/rhino/native/Functions/ExecuteRhinoscript.cs`
- Create: `apps/backend/plugins/rhino/native/Functions/GetCommands.cs`
- Create: `apps/backend/plugins/rhino/native/Functions/GetDocumentSummary.cs`
- Create: `apps/backend/plugins/rhino/native/Functions/GetObjectInfo.cs`
- Create: `apps/backend/plugins/rhino/native/Functions/GetObjects.cs`
- Create: `apps/backend/plugins/rhino/native/Functions/GetOrSetCurrentLayer.cs`
- Create: `apps/backend/plugins/rhino/native/Functions/GetSelectedObjectsInfo.cs`
- Create: `apps/backend/plugins/rhino/native/Functions/GrasshopperBuild.cs`
- Create: `apps/backend/plugins/rhino/native/Functions/GrasshopperCatalog.cs`
- Create: `apps/backend/plugins/rhino/native/Functions/GrasshopperComponents.cs`
- Create: `apps/backend/plugins/rhino/native/Functions/GrasshopperConnections.cs`
- Create: `apps/backend/plugins/rhino/native/Functions/GrasshopperDocument.cs`
- Create: `apps/backend/plugins/rhino/native/Functions/GrasshopperGraph.cs`
- Create: `apps/backend/plugins/rhino/native/Functions/GrasshopperGraphHelpers.cs`
- Create: `apps/backend/plugins/rhino/native/Functions/GrasshopperHelpers.cs`
- Create: `apps/backend/plugins/rhino/native/Functions/GrasshopperMutation.cs`
- Create: `apps/backend/plugins/rhino/native/Functions/GrasshopperParameters.cs`
- Create: `apps/backend/plugins/rhino/native/Functions/GrasshopperPreview.cs`
- Create: `apps/backend/plugins/rhino/native/Functions/GrasshopperSolution.cs`
- Create: `apps/backend/plugins/rhino/native/Functions/MeasureObjects.cs`
- Create: `apps/backend/plugins/rhino/native/Functions/ModifyObject.cs`
- Create: `apps/backend/plugins/rhino/native/Functions/ModifyObjects.cs`
- Create: `apps/backend/plugins/rhino/native/Functions/ObjectAttributes.cs`
- Create: `apps/backend/plugins/rhino/native/Functions/Perception.cs`
- Create: `apps/backend/plugins/rhino/native/Functions/RunCommand.cs`
- Create: `apps/backend/plugins/rhino/native/Functions/SectionProfile.cs`
- Create: `apps/backend/plugins/rhino/native/Functions/SelectObjects.cs`
- Create: `apps/backend/plugins/rhino/native/Functions/UndoRedo.cs`
- Create: `apps/backend/plugins/rhino/native/Functions/_Registry.cs`
- Create: `apps/backend/plugins/rhino/native/Functions/_utils.cs`
- Create: `apps/backend/plugins/rhino/native/Serializers/Serializer.cs`
- Create: `apps/backend/plugins/rhino/native/tests/CommandRegistryTests.cs`
- Create: `apps/backend/plugins/rhino/native/tests/RequestContextTests.cs`
- Create: `apps/backend/plugins/rhino/native/tests/UndoPerceptionTests.cs`
- Create: `apps/backend/plugins/rhino/tests/contracts/test_native_contract_completeness.py`

**Interfaces:** Consumes validated command JSON and a single UI-thread-captured `RequestContext`. Produces typed Rhino/Grasshopper results, undo/perception metadata, exactly 65 schema-backed Bridge command handlers, and the 69-routine source census evidence.

- [ ] Write command registry tests first. Reflection/source census must find exactly 65 unique `[McpCommand]` dispatch handlers and match the 65 names in both `protocol.json` and `contracts/commands/*.json`. Every Provider Bridge call resolves to exactly one handler. Compare read-only/mutation/dry-run metadata to Provider annotations; mismatch is fatal. The historical 69 count is preserved as a native-routine census, not expanded into four undocumented protocol commands.
- [ ] Write RequestContext tests first using test seams around document/canvas access. The critical Review Focus test must arrange document A, enter the dispatch callback, switch the global active document/canvas to B, and prove handler, undo, tolerance, serializer, perception and postcondition all observed A. A second call must observe B.

```csharp
[Fact]
public async Task Active_document_change_does_not_retarget_in_flight_call()
{
    harness.SetActive(docA, canvasA);
    var call = harness.DispatchPausedAfterCapture("create_object");
    harness.SetActive(docB, canvasB);
    harness.Resume(call);
    Assert.Same(docA, call.Context.RhinoDocument);
    Assert.Same(canvasA, call.Context.GrasshopperDocument);
    Assert.Same(docB, (await harness.Dispatch("get_document_summary")).Context.RhinoDocument);
}
```

- [ ] Write tests for no active Rhino document (`noActiveDocument`), no active Grasshopper document, one undo record per mutation, rollback/cleanup rules, dry-run allowlist, `_delta`/`_health`, negative zero and serializer contract.
- [ ] Run RED:

```powershell
dotnet test native/RhinoMcpBridge.sln -c Release --filter "FullyQualifiedName~CommandRegistryTests|FullyQualifiedName~RequestContextTests|FullyQualifiedName~UndoPerceptionTests"
uv run --frozen --extra test pytest tests/contracts/test_native_contract_completeness.py -q
```

Expected: FAIL because handlers/registry/context are not converted.

- [ ] Convert only the listed production function files. Do not include `TestAllFunctions.cs` or `TestGrasshopperFunctions.cs`; port their useful assertions into `native/tests/`.
- [ ] Define `RequestContext` as an immutable record containing the captured `RhinoDoc`, optional GH document/canvas, tolerance/unit data required by handlers, request ID and cancellation token. Construct it once inside `RhinoApp.InvokeOnUiThread`; pass it explicitly to every handler/helper/serializer. Ban direct `RhinoDoc.ActiveDoc`, active canvas/document lookup outside the single factory via source scan test.
- [ ] Preserve complete geometry, object attributes, analysis, measurement, viewport, curve, advanced geometry, selection, undo/redo, arbitrary code/command and Grasshopper behavior. Preserve the 69 native-routine census where evidenced, the exact 65-handler dispatch set, and all contract-compatible result fields.
- [ ] Run GREEN:

```powershell
dotnet test native/RhinoMcpBridge.sln -c Release
uv run --frozen --extra test pytest tests/contracts/test_native_contract_completeness.py -q
```

Expected: PASS; both TFMs compile and exactly 65 schema-backed command handlers are discovered.

- [ ] **Commit checkpoint — do not execute without explicit user authorization:**

```powershell
git add -- apps/backend/plugins/rhino/native apps/backend/plugins/rhino/tests/contracts
git commit -m "feat(rhino): preserve native handlers with stable request context"
```

### Task 7: Implement the same-user control client and authenticated ephemeral Bridge listener

**Files:**

- Create: `apps/backend/plugins/rhino/native/ControlPipeClient.cs`
- Create: `apps/backend/plugins/rhino/native/BridgeController.cs`
- Create: `apps/backend/plugins/rhino/native/BridgeServer.cs`
- Modify: `apps/backend/plugins/rhino/native/RhinoMcpBridgePlugin.cs`
- Create: `apps/backend/plugins/rhino/native/tests/ControlPipeClientTests.cs`
- Create: `apps/backend/plugins/rhino/native/tests/BridgeProtocolTests.cs`
- Create: `apps/backend/plugins/rhino/native/tests/ShutdownTests.cs`
- Create: `apps/backend/plugins/rhino/tests/integration/test_provider_bridge_process.py`

**Interfaces:** Bridge connects outward to the fixed local control pipe as a current-user client; after receiving a valid lease it exposes one authenticated ephemeral loopback TCP listener to the Provider. It never launches Desktop/Python and never listens remotely.

- [ ] Write control-client tests first. Assert `NamedPipeClientStream` uses fixed name `rhino-mcp-control-v1`, local machine only, `PipeOptions.CurrentUserOnly | PipeOptions.Asynchronous`, bounded exponential retry while Desktop is absent, safe cancellation, and no error-state escalation for ordinary waiting.
- [ ] Write Bridge listener tests first for `IPAddress.Loopback` + port `0`, assigned-port report only after bind, auth-first framing, 64-MiB limit, invalid UTF-8/JSON, stale generation, wrong token/build/contract, one active Provider connection and rejection of a second connection.
- [ ] Write disconnect/shutdown tests first. Control pipe loss must invalidate token, close listener and Provider socket, then return to waiting. Plugin shutdown must cancel retries and close all sockets without blocking the Rhino UI thread.
- [ ] Run RED:

```powershell
dotnet test native/RhinoMcpBridge.sln -c Release --filter "FullyQualifiedName~ControlPipeClientTests|FullyQualifiedName~BridgeProtocolTests|FullyQualifiedName~ShutdownTests"
```

Expected: FAIL because control/listener implementation is absent.

- [ ] Implement the control pipe client. Registration includes protocol/GUID/version/Rhino major/contract/digest only. It never self-reports PID. Enforce 64-KiB pipe messages and exact JSON fields.
- [ ] Implement `BridgeServer` using only IPv4 loopback, ephemeral port and big-endian framed messages. Authentication is the first frame and consumes the lease token for this generation. Route every later command through `InvokeOnUiThread`, capture one `RequestContext`, validate/dispatch/serialize and return one framed response.
- [ ] Never accept legacy bare JSON. Never retry a command after dispatch. If the Provider socket disappears during response delivery, finish/abort native cleanup as defined by the handler but do not cache a response for replay.
- [ ] Run GREEN plus real two-process fake-Rhino-free protocol integration:

```powershell
dotnet test native/RhinoMcpBridge.sln -c Release
uv run --frozen --extra test pytest tests/integration/test_provider_bridge_process.py -q
```

Expected: PASS. This proves wire interoperability using the native test host, not real Rhino API behavior.

- [ ] **Commit checkpoint — do not execute without explicit user authorization:**

```powershell
git add -- apps/backend/plugins/rhino/native apps/backend/plugins/rhino/tests/integration
git commit -m "feat(rhino): add secure bridge control and data channels"
```

### Task 8: Extract the package-neutral Tauri Host and isolate the existing RFEM owner

**Files:**

- Create/move to: `apps/desktop/src-tauri/src/plugins/host/mod.rs`
- Move/modify: `apps/desktop/src-tauri/src/plugins/agent_connection.rs` → `apps/desktop/src-tauri/src/plugins/host/agent_connection.rs`
- Move/modify: `apps/desktop/src-tauri/src/plugins/catalog.rs` → `apps/desktop/src-tauri/src/plugins/host/catalog.rs`
- Move/modify: `apps/desktop/src-tauri/src/plugins/download.rs` → `apps/desktop/src-tauri/src/plugins/host/download.rs`
- Move/modify: `apps/desktop/src-tauri/src/plugins/installer.rs` → `apps/desktop/src-tauri/src/plugins/host/installer.rs`
- Create: `apps/desktop/src-tauri/src/plugins/host/process.rs` from package-neutral process portions of current lifecycle
- Move/modify: `apps/desktop/src-tauri/src/plugins/trust.rs` → `apps/desktop/src-tauri/src/plugins/host/trust.rs`
- Move/modify: `apps/desktop/src-tauri/src/plugins/types.rs` → `apps/desktop/src-tauri/src/plugins/host/types.rs`
- Create: `apps/desktop/src-tauri/src/plugins/dlubal_rfem/mod.rs`
- Move/modify: `apps/desktop/src-tauri/src/plugins/lifecycle.rs` → `apps/desktop/src-tauri/src/plugins/dlubal_rfem/lifecycle.rs`
- Move/modify: `apps/desktop/src-tauri/src/plugins/secrets.rs` → `apps/desktop/src-tauri/src/plugins/dlubal_rfem/secrets.rs`
- Create: `apps/desktop/src-tauri/src/plugins/dlubal_rfem/software.rs` from `software_detection.rs` + `software_windows.rs`
- Modify: `apps/desktop/src-tauri/src/plugins/mod.rs`
- Modify: `apps/desktop/src-tauri/src/plugins/manager.rs`
- Modify: existing `apps/desktop/src-tauri/tests/plugin_*.rs`
- Create: `apps/desktop/src-tauri/tests/plugin_host_boundaries.rs`
- Create: `apps/desktop/src-tauri/tests/fixtures/plugins/rfem_manifest_canonical.json`

**Interfaces:** Refactors ownership only. Produces shared Host primitives and a behavior-identical RFEM package handler. No Rhino behavior is added in this task.

- [ ] Before moving code, capture the current signed RFEM release canonical manifest bytes and signature-verification outcome in `rfem_manifest_canonical.json`; add a test that compares exact bytes, not just parsed values.
- [ ] Add RED architecture tests that reject imports of `secrets`, RFEM detection/build names or RFEM startup-envelope fields from `plugins::host`; reject Rhino/RFEM business conditionals in Host files; and require all current RFEM operations to dispatch through `dlubal_rfem`.
- [ ] Run RED for the new boundary test before moving files:

```powershell
cd apps\desktop\src-tauri
cargo test --test plugin_host_boundaries
```

Expected: FAIL because the package-neutral Host and sibling RFEM owner do not yet exist.
- [ ] Run current RFEM baseline before edits and record results:

```powershell
cd apps\desktop\src-tauri
cargo test --test plugin_contracts --test plugin_catalog_trust --test plugin_installer --test plugin_software_detection --test plugin_secrets --test plugin_lifecycle --test plugin_manager --test plugin_agent_connection
```

Expected: current baseline PASS. Any existing failure is recorded before refactor and not attributed to Rhino.

- [ ] Perform file moves with `apply_patch`; preserve history conceptually but do not use destructive git checkout/reset. `host/process.rs` accepts only verified entrypoint/startup-envelope/process-tree primitives. RFEM credential and exact software build logic remain under `dlubal_rfem/`.
- [ ] Implement one closed dispatch type in root manager, for example:

```rust
enum PackageRef<'a> {
    DlubalRfem(&'a dlubal_rfem::Package),
}

struct PackageRegistry {
    dlubal_rfem: dlubal_rfem::Package,
}
```

Task 11 atomically adds the real `Rhino(&rhino::Package)` variant and registry field with its tested implementation. Do not create an empty Rhino type and do not add an async-trait dependency. Each package owns its operation implementation; manager only resolves an exact package ID and delegates.
- [ ] Preserve every current Tauri command name/shape and RFEM response until Task 14 changes the generated contract atomically. Keep compatibility re-exports only inside Rust for this task, then remove them before Task 14.
- [ ] Run GREEN and exact canonical regression:

```powershell
cargo fmt --check
cargo test --test plugin_host_boundaries --test plugin_contracts --test plugin_catalog_trust --test plugin_installer --test plugin_software_detection --test plugin_secrets --test plugin_lifecycle --test plugin_manager --test plugin_agent_connection
cargo check
```

Expected: PASS; RFEM canonical bytes/signature and all behavior tests unchanged.

- [ ] **Commit checkpoint — do not execute without explicit user authorization:**

```powershell
git add -- apps/desktop/src-tauri/src/plugins apps/desktop/src-tauri/tests
git commit -m "refactor(plugins): separate shared host and rfem owner"
```

### Task 9: Extend the trusted release contract for an atomic Provider + Yak payload

**Files:**

- Modify: `apps/desktop/src-tauri/src/plugins/host/types.rs`
- Modify: `apps/desktop/src-tauri/src/plugins/host/catalog.rs`
- Modify: `apps/desktop/src-tauri/src/plugins/dlubal_rfem/mod.rs`
- Modify: `apps/desktop/src-tauri/src/plugins/host/installer.rs`
- Modify: `apps/desktop/src-tauri/src/plugins/host/trust.rs`
- Modify: `apps/desktop/src-tauri/tests/plugin_contracts.rs`
- Modify: `apps/desktop/src-tauri/tests/plugin_catalog_trust.rs`
- Modify: `apps/desktop/src-tauri/tests/plugin_installer.rs`
- Create: `apps/desktop/src-tauri/tests/plugin_rhino_release.rs`
- Create: `apps/desktop/src-tauri/tests/fixtures/plugins/rhino_release.rs`

**Interfaces:** Consumes a signed outer release with optional `native` metadata. Produces a verified immutable install tree. It does not invoke Yak; Rhino lifecycle consumes the verified local `.yak` in Task 11.

- [ ] Write the RFEM serialization regression first: deserialize and reserialize the existing RFEM fixture with `native=None`; assert byte equality and successful verification under the existing public key.
- [ ] Write Rhino manifest RED tests for exact IDs/version/GUID, `components = provider + native`, module `rhino_mcp.managed_bootstrap`, Streamable HTTP `/mcp`, Windows x86_64 Rhino 8 variant, safe relative `.yak` path, lower-case SHA-256, contract version/digest, signed native capability digest and no extra fields.
- [ ] Write installer RED tests. A bad outer signature/hash/length/file manifest/SBOM/provider build/native hash/contract digest/tool digest must fail before any native installer hook runs. Safe extraction must reject absolute paths, traversal, links/reparse entries, duplicate/case-colliding paths and unexpected executable entrypoints.
- [ ] Run RED:

```powershell
cargo test --test plugin_contracts --test plugin_catalog_trust --test plugin_installer --test plugin_rhino_release
```

Expected: FAIL for the new Rhino cases; all pre-existing RFEM cases remain PASS.

- [ ] Add `NativePackageV1` exactly as frozen above and `native: Option<NativePackageV1>` with `default + skip_serializing_if`. Make release validation package-profile-driven: RFEM keeps its exact requirements; Rhino requires the native payload and does not require RFEM configuration/credential preview files.
- [ ] Preserve trust order: signature and outer metadata → safe extraction → file manifest/SBOM/build/contract/tool/native digests → immutable staging. Do not run Yak/Python during generic verification.
- [ ] Do not require or package `NOTICES.txt`, upstream license/readme/source metadata for Rhino. Retain existing RFEM file requirements unchanged so published RFEM artifacts stay installable.
- [ ] Run GREEN:

```powershell
cargo test --test plugin_contracts --test plugin_catalog_trust --test plugin_installer --test plugin_rhino_release
```

Expected: PASS, including exact RFEM serialized bytes and Rhino fail-closed cases.

- [ ] **Commit checkpoint — do not execute without explicit user authorization:**

```powershell
git add -- apps/desktop/src-tauri/src/plugins/host apps/desktop/src-tauri/tests
git commit -m "feat(plugins): support signed native package payloads"
```

### Task 10: Build and verify the deterministic self-contained Provider + Yak release

**Files:**

- Create: `apps/backend/plugins/rhino/packaging/runtime-lock.json`
- Create: `apps/backend/plugins/rhino/packaging/release-template.json`
- Create: `apps/backend/plugins/rhino/scripts/build_release.py`
- Create: `apps/backend/plugins/rhino/scripts/build-release.ps1`
- Create: `apps/backend/plugins/rhino/scripts/verify_release.py`
- Create: `apps/backend/plugins/rhino/scripts/verify-release.ps1`
- Create: `apps/backend/plugins/rhino/tests/acceptance/test_release_layout.py`
- Create: `apps/backend/plugins/rhino/tests/acceptance/test_isolated_runtime.py`
- Create: `apps/backend/plugins/rhino/tests/acceptance/test_reproducible_release.py`
- Create: `apps/backend/plugins/rhino/tests/acceptance/test_release_hygiene.py`
- Create: `apps/backend/plugins/rhino/tests/fixtures/release_manifest_v1.json`

**Interfaces:** Consumes frozen Python lock, dual-TFM native outputs, contracts and the real normalized MCP catalog. Produces `rhino-0.1.0-windows-x86_64.zip`, containing one private Python runtime and one local Yak package. Signing/catalog publication remains Task 18.

- [ ] Write release layout RED tests first. Expected outer layout:

```text
manifest.json
runtime/python/python.exe
rhino_mcp/**
native/rhino-mcp-bridge-0.1.0-rh8-win.yak
contracts/**
SBOM.spdx.json
file-manifest.json
```

Expected Yak layout (per McNeel multi-target package guidance):

```text
manifest.yml
net48/RhinoMcpBridge.rhp
net48/*.dll recorded in file-manifest.json
net8.0/RhinoMcpBridge.rhp
net8.0/*.dll recorded in file-manifest.json
```

- [ ] Write reproducibility test first: two builds from clean temporary output directories with fixed `SOURCE_DATE_EPOCH`, normalized file order/timestamps/permissions and identical inputs must be byte-identical and have the same SHA-256.
- [ ] Write hygiene test first. Reject manual commands, test assemblies, PDB/dev profiles/install scripts, public console entry points, fixed port 1999, upstream/source metadata, forbidden directories, global-Python/PyPI/`uvx` dependency, unexpected executable or remote configuration.
- [ ] Run RED:

```powershell
uv run --frozen --extra test pytest tests/acceptance/test_release_layout.py tests/acceptance/test_isolated_runtime.py tests/acceptance/test_reproducible_release.py tests/acceptance/test_release_hygiene.py -q
```

Expected: FAIL because build/verify scripts are absent.

- [ ] Implement the builder as a deterministic orchestrator: verify `uv.lock`; obtain `https://www.python.org/ftp/python/3.12.10/python-3.12.10-embed-amd64.zip` and require byte length `11133606` plus SHA-256 `4acbed6dd1c744b0376e3b1cf57ce906f9dc9e95e68824584c8099a63025a3c3` from `runtime-lock.json`; install only frozen runtime wheels into staging; build both native TFMs; read the actual native registry capability digest from each compiled assembly and require equality; assemble Yak; calculate contract/native/provider/tool/file/SBOM digests; write the canonical signed-capability manifest; zip in normalized order.
- [ ] Compute `providerBuildId` from canonical source/runtime/dependency/build-input identities, excluding timestamps, outer manifest and signature to avoid a cycle. Compute `toolCatalogDigest` by starting the staged Provider against a deterministic Bridge fixture and normalizing actual `tools/list` names, descriptions, schemas and annotations.
- [ ] Implement the verifier independently of the builder. It must re-hash every file, re-open nested Yak, validate both TFM identities/GUIDs and recompute each compiled registry digest against the signed manifest, execute private `python.exe -I -s -m rhino_mcp.managed_bootstrap` against a fake Bridge, run initialize/discovery and confirm 70/4/2.
- [ ] Run GREEN twice and record the actual archive digest in execution notes, not in this plan:

```powershell
pwsh -NoProfile -File scripts/build-release.ps1
pwsh -NoProfile -File scripts/verify-release.ps1
uv run --frozen --extra test pytest tests/acceptance -q
```

Expected: PASS; two archives are byte-identical. This is deterministic packaging evidence, not real Rhino or signed-publication evidence.

- [ ] **Commit checkpoint — do not execute without explicit user authorization:**

```powershell
git add -- apps/backend/plugins/rhino/packaging apps/backend/plugins/rhino/scripts apps/backend/plugins/rhino/tests/acceptance
git commit -m "build(rhino): create deterministic provider and yak release"
```

### Task 11: Add Rhino 8 detection, fixed Yak execution and crash-recoverable native-install journal

**Files:**

- Create: `apps/desktop/src-tauri/src/plugins/rhino/mod.rs`
- Create: `apps/desktop/src-tauri/src/plugins/rhino/software.rs`
- Create: `apps/desktop/src-tauri/src/plugins/rhino/state.rs`
- Create: `apps/desktop/src-tauri/src/plugins/rhino/yak.rs`
- Modify: `apps/desktop/src-tauri/src/plugins/mod.rs`
- Create: `apps/desktop/src-tauri/tests/plugin_rhino_software.rs`
- Create: `apps/desktop/src-tauri/tests/plugin_rhino_yak.rs`
- Create: `apps/desktop/src-tauri/tests/fixtures/plugins/rhino.rs`

**Interfaces:** Consumes Windows Rhino 8 installation evidence and a generic-Host-verified local `.yak` path. Produces safe software/native installation state. It never starts Rhino and never accepts a path/command from WebView.

- [ ] Write software detection RED tests for: no Rhino; supported Rhino 8 x64 with bundled `System\Yak.exe`; wrong major; wrong architecture; missing/mismatched `Rhino.exe`; missing/non-file/symlinked Yak; and safe DTO redaction. Detection returns a Host-owned opaque identity plus compatibility—not raw paths to UI.
- [ ] Write fixed invocation RED tests using a fake process adapter. The only accepted process shapes are:

```text
C:\fixture\Rhino 8\System\Yak.exe install C:\fixture\staging\rhino-mcp-bridge-0.1.0-rh8-win.yak
C:\fixture\Rhino 8\System\Yak.exe list
C:\fixture\Rhino 8\System\Yak.exe uninstall rhino-mcp-bridge
```

Assert no shell, `login`, `search`, `push`, source configuration, arbitrary package ID, WebView path or extra argument can enter the runner.
- [ ] Write journal RED tests for all four phases: `verified → nativeInstalling → nativeInstalled → committed`. Persist only safe release/native identities and phase—not process command or secret/path. Use atomic replace + fsync discipline already established by Host installer.
- [ ] Add the Review Focus conflict matrix:

| journal / outer release / `yak list` | expected recovery |
| --- | --- |
| expected exact native present | finish commit |
| expected exact native absent | abandon staging, keep old active release |
| different native present or ambiguous list | `repairRequired`, keep old release, do not start Provider |
| no journal, committed identities agree | normal state |

- [ ] Run RED:

```powershell
cd apps\desktop\src-tauri
cargo test --test plugin_rhino_software --test plugin_rhino_yak
```

Expected: FAIL because Rhino package modules are absent.

- [ ] Implement registry/filesystem detection behind a testable trait. Canonicalize only inside Tauri; verify `Rhino.exe` and its major version, derive Yak from that verified installation, and retain paths only in native state. Do not enumerate running Rhino instances here.
- [ ] Implement the exact Yak runner with timeout, bounded redacted stdout/stderr, Windows child-tree cleanup and exit-category mapping. Parse `yak list` into exact package-name/SemVer pairs; ambiguous/invalid output fails closed.
- [ ] Implement `RhinoPackageState` with the four public state dimensions and native journal recovery. Install/update returns `activationPending` after successful Yak install; uninstall revokes runtime first, runs exact uninstall and reports activation required if Rhino may still have the assembly loaded.
- [ ] Run GREEN and Host regressions:

```powershell
cargo fmt --check
cargo test --test plugin_rhino_software --test plugin_rhino_yak --test plugin_installer --test plugin_software_detection
cargo check
```

Expected: PASS; no command or test launches Rhino.

- [ ] **Commit checkpoint — do not execute without explicit user authorization:**

```powershell
git add -- apps/desktop/src-tauri/src/plugins/rhino apps/desktop/src-tauri/src/plugins/mod.rs apps/desktop/src-tauri/tests
git commit -m "feat(rhino): manage detection and local yak installation"
```

### Task 12: Secure the Windows control pipe and validate the real Rhino client process

**Files:**

- Create: `apps/desktop/src-tauri/src/plugins/rhino/bridge_control.rs`
- Modify: `apps/desktop/src-tauri/src/plugins/rhino/mod.rs`
- Modify: `apps/desktop/src-tauri/Cargo.toml`
- Create: `apps/desktop/src-tauri/tests/plugin_rhino_bridge_control.rs`
- Create: `apps/desktop/src-tauri/tests/plugin_rhino_pipe_windows.rs`

**Interfaces:** Tauri owns the fixed named-pipe server. It consumes a Bridge registration only after Windows proves the connecting process identity. It produces a one-generation lease and receives the assigned Bridge TCP port/capability identity. No pipe data reaches WebView or Agent.

- [ ] Write platform-neutral state-machine RED tests for registration order, 64-KiB bound, exact JSON, version/GUID/contract/capability mismatch, stale release, cancellation, duplicate/second registration and redacted errors.
- [ ] Write Windows-only RED tests against the real named-pipe implementation. Assert server ACL grants the current logon user and LocalSystem only as required, denies Everyone/Anonymous/Network, sets `PIPE_REJECT_REMOTE_CLIENTS`, uses overlapped/asynchronous I/O and gets PID via `GetNamedPipeClientProcessId`.
- [ ] Write process-identity RED tests behind a narrow Windows API adapter: current-user token SID matches; PID image canonical path exactly matches the compatible detected Rhino 8 executable; file/version metadata reports major 8; terminated/reused PID, AccessDenied, wrong user/elevation, renamed executable, wrong major and payload-spoofed identity are rejected.
- [ ] Run RED:

```powershell
cargo test --test plugin_rhino_bridge_control
cargo test --test plugin_rhino_pipe_windows -- --ignored --nocapture
```

Expected: FAIL for the state-machine test until implementation. Real Windows test is explicitly `#[ignore]` until run on Windows with its test helper; it must not be counted by ordinary `cargo test`.

- [ ] Add only the required `windows-sys` features for named pipes, overlapped I/O, token/SID inspection, process query and version metadata. Do not add a generic process-inspection or shell command surface.
- [ ] Construct the security descriptor from the current process token SID and the minimal LocalSystem entry; pass it in `SECURITY_ATTRIBUTES` to `CreateNamedPipeW`. After connection, inspect the actual pipe ACL in the native test and reject remote clients independently of ACL.
- [ ] Validate registration in this order: pipe security/connect → OS PID → process token SID → canonical image/version against `software.rs` → registration schema → GUID/release/contract/capability digest → current package state. Only then generate two distinct cryptographically random tokens and send the Bridge lease.
- [ ] Do not log PID/path/token or return them in public errors. Internal diagnostics may retain only stable category and safe version/identity hashes.
- [ ] Run GREEN:

```powershell
cargo fmt --check
cargo test --test plugin_rhino_bridge_control
cargo test --test plugin_rhino_pipe_windows -- --ignored --nocapture
cargo clippy --all-targets -- -D warnings
```

Expected: deterministic and real local Windows helper cases PASS. This proves OS pipe identity behavior, not registration from real Rhino.

- [ ] **Commit checkpoint — do not execute without explicit user authorization:**

```powershell
git add -- apps/desktop/src-tauri/Cargo.toml apps/desktop/src-tauri/Cargo.lock apps/desktop/src-tauri/src/plugins/rhino apps/desktop/src-tauri/tests
git commit -m "feat(rhino): authenticate bridge through secure control pipe"
```

### Task 13: Supervise Rhino Provider lifecycle, generation replacement and Agent attachment

**Files:**

- Create: `apps/desktop/src-tauri/src/plugins/rhino/lifecycle.rs`
- Modify: `apps/desktop/src-tauri/src/plugins/rhino/bridge_control.rs`
- Modify: `apps/desktop/src-tauri/src/plugins/rhino/state.rs`
- Modify: `apps/desktop/src-tauri/src/plugins/rhino/mod.rs`
- Modify: `apps/desktop/src-tauri/src/plugins/host/process.rs`
- Modify: `apps/desktop/src-tauri/src/plugins/host/agent_connection.rs`
- Create: `apps/desktop/src-tauri/tests/plugin_rhino_lifecycle.rs`
- Create: `apps/desktop/src-tauri/tests/plugin_rhino_stale_bridge.rs`
- Create: `apps/desktop/src-tauri/tests/plugin_rhino_result_unknown.rs`
- Create: `apps/desktop/src-tauri/tests/plugin_rhino_agent_connection.rs`

**Interfaces:** Consumes one authenticated compatible Bridge lease and one verified installed release. Starts one Provider with the bounded stdin envelope; after authenticated readiness publishes the existing standard `ConnectorDescriptorV1` to Agent. On disconnect it revokes attachment before process cleanup.

- [ ] Write lifecycle RED tests for the exact happy sequence:

```text
waitingForRhino → connecting → startingProvider → discoveringTools → ready
```

Assert Provider does not start for `notDetected`, `unsupported`, `notInstalled`, `activationPending`, `repairRequired`, unauthenticated/incompatible Bridge or missing Agent runtime credential.
- [ ] Write the stale-Bridge Review Focus test first. Install release A/connect generation A; activate update B; revoke A; then deliver a registration from still-loaded Bridge A. Assert `bridgeIncompatible`/stale identity, zero Provider starts, zero Agent snapshots and `activationPending` until a Bridge B registration arrives. Repeat for uninstall.
- [ ] Write Provider-crash tests first. First crash for one authenticated Bridge revokes tools, rotates both tokens/generation and auto-restarts exactly once. A second crash enters `providerExited` and waits for explicit `retry_plugin`; no unbounded restart loop.
- [ ] Write result-unknown propagation test first. Mark an execution lease admitted, simulate Provider/Bridge loss after dispatch, assert Agent drain/revocation, safe `resultUnknown`, no request replay and no claim that the action failed or succeeded.
- [ ] Write Agent restart test first. A healthy Bridge/Provider may remain; when Agent lifecycle gets a new runtime credential/Tauri reconnect, publish the current generation snapshot and rediscover. Do not restart Rhino/Bridge/Provider solely because Agent restarted.
- [ ] Run RED:

```powershell
cargo test --test plugin_rhino_lifecycle --test plugin_rhino_stale_bridge --test plugin_rhino_result_unknown --test plugin_rhino_agent_connection
```

Expected: FAIL because lifecycle orchestration is absent.

- [ ] Implement lifecycle ordering with one owner lock/state machine; never hold ordinary Rust lock guards across `.await`. The Provider launch uses only verified relative entrypoint and fixed `-I -s -m rhino_mcp.managed_bootstrap`, writes the 64-KiB envelope to anonymous stdin, closes it, validates the one stdout ready record and performs authenticated MCP readiness.
- [ ] Extend `AgentPluginClient` package validation from RFEM-only to the registered package set while retaining exact loopback `/mcp`, generation, digest and lease checks. Snapshot carries connector/package/release/build/generation/endpoint/bearer/digest only—never Bridge token/PID/path.
- [ ] Disconnect order is always: close Agent admission/publish removal → bounded drain → stop/reap Provider tree → invalidate Bridge lease/token/listener → public state transition. Desktop exit follows this sequence but does not send any Rhino close/quit command.
- [ ] Run GREEN plus RFEM lifecycle regression:

```powershell
cargo test --test plugin_rhino_lifecycle --test plugin_rhino_stale_bridge --test plugin_rhino_result_unknown --test plugin_rhino_agent_connection --test plugin_lifecycle --test plugin_agent_connection
cargo check
```

Expected: PASS; first crash restarts once, second awaits retry, stale Bridge cannot attach.

- [ ] **Commit checkpoint — do not execute without explicit user authorization:**

```powershell
git add -- apps/desktop/src-tauri/src/plugins apps/desktop/src-tauri/tests
git commit -m "feat(rhino): supervise provider and agent attachment"
```

### Task 14: Publish the two-plugin Tauri registry, discriminated DTO and narrow IPC commands

**Files:**

- Modify: `apps/desktop/src-tauri/src/plugins/manager.rs`
- Modify: `apps/desktop/src-tauri/src/plugins/commands.rs`
- Modify: `apps/desktop/src-tauri/src/plugins/mod.rs`
- Modify: `apps/desktop/src-tauri/src/lib.rs`
- Modify: `apps/desktop/src-tauri/build.rs`
- Modify: `apps/desktop/src-tauri/capabilities/default.json`
- Generate: `apps/desktop/src-tauri/permissions/autogenerated/refresh_plugin.toml`
- Generate: `apps/desktop/src-tauri/permissions/autogenerated/retry_plugin.toml`
- Modify: `apps/desktop/src-tauri/tests/plugin_manager.rs`
- Modify: `apps/desktop/src-tauri/tests/plugin_contracts.rs`
- Create: `apps/desktop/src-tauri/tests/plugin_rhino_manager.rs`
- Modify: `apps/desktop/src-tauri/tests/minimal_ipc_surface.rs`
- Modify: `apps/desktop/scripts/generate-plugin-contracts.mjs`
- Generate: `apps/desktop/src/lib/plugins/generated/host-contract.schema.json`
- Generate: `apps/desktop/src/lib/plugins/generated/host-contract.ts`

**Interfaces:** Exposes package-neutral public views and narrow intent commands to Frontend. Manager delegates to exactly one registered package owner. It does not expose path, executable, PID, port, URL, token, Yak command, MCP method or arbitrary tool input.

- [ ] Write manager RED tests first. `list_plugins()` returns exactly `dlubal-rfem` and `rhino` with independent revisions/states. `get_plugin` rejects unknown IDs. Simultaneous operations on distinct packages remain isolated; same-package mutation uses revision/request-id conflict rules.
- [ ] Write discriminated-contract RED tests for `PluginDetailV1` and tagged install request. Assert RFEM cannot omit `softwareIdentity`; Rhino cannot include it or any path/port/process field. Assert lifecycle event hint now includes package ID and remains only a refresh hint.
- [ ] Write IPC surface RED tests. The only additions are `refresh_plugin` and `retry_plugin`; all existing commands remain. No `start_rhino`, `stop_rhino`, `select_rhino_instance`, file/project binding, shell, process, URL or path command may appear in build permissions, capability or `generate_handler!`.
- [ ] Run RED:

```powershell
cargo test --test plugin_manager --test plugin_contracts --test plugin_rhino_manager --test minimal_ipc_surface
```

Expected: FAIL on missing Rhino view/discriminated DTO/new narrow commands.

- [ ] Implement the frozen `PluginViewV1`/`PluginDetailV1`. Include `packageId` in lifecycle hints. Keep the public error allowlist exact and map every internal Rhino error to a safe category/action.
- [ ] Reuse `install_plugin` for first install and update according to selected signed release; `uninstall_plugin` is generic. `refresh_plugin` reruns safe detection/state reconciliation. `retry_plugin` is accepted only in an explicit retryable Rhino state and starts no Rhino application.
- [ ] Preserve RFEM-specific start/stop/reassign/config/secret APIs. If called for Rhino, return a safe `unsupportedOperation` without side effects; Frontend must never offer them for Rhino.
- [ ] Register both new commands consistently in `build.rs`, generated permission files, `capabilities/default.json`, `lib.rs` imports and `generate_handler!`. Regenerate the Host schema/TypeScript from Rust; never hand-edit generated files.
- [ ] Run GREEN and drift checks:

```powershell
cargo fmt --check
cargo test --test plugin_manager --test plugin_contracts --test plugin_rhino_manager --test minimal_ipc_surface
cargo check
cd ..
pnpm run generate:plugin-contracts
pnpm run check:plugin-contracts
```

Expected: PASS and no generated-contract drift.

- [ ] **Commit checkpoint — do not execute without explicit user authorization:**

```powershell
git add -- apps/desktop/src-tauri apps/desktop/scripts/generate-plugin-contracts.mjs apps/desktop/src/lib/plugins/generated
git commit -m "feat(plugins): expose rhino through typed host registry"
```

### Task 15: Extend the shared Agent plugin runtime and default-disable only the three high-risk Rhino tools

**Files:**

- Modify: `apps/backend/agent-server/app/agent/plugin_runtime/types.py`
- Modify: `apps/backend/agent-server/app/agent/plugin_runtime/registry.py`
- Modify: `apps/backend/agent-server/app/agent/plugin_runtime/discovery.py`
- Modify: `apps/backend/agent-server/app/agent/plugin_runtime/catalog.py`
- Modify: `apps/backend/agent-server/app/agent/plugin_runtime/preferences.py`
- Modify: `apps/backend/agent-server/app/agent/plugin_runtime/execution_gate.py`
- Modify: `apps/backend/agent-server/app/control_api/plugin_runtime.py`
- Modify: `apps/backend/agent-server/tests/agent/test_plugin_runtime_types.py`
- Modify: `apps/backend/agent-server/tests/agent/test_plugin_registry.py`
- Modify: `apps/backend/agent-server/tests/agent/test_plugin_discovery.py`
- Modify: `apps/backend/agent-server/tests/agent/test_plugin_preferences.py`
- Modify: `apps/backend/agent-server/tests/agent/test_plugin_execution_gate.py`
- Modify: `apps/backend/agent-server/tests/integration/test_plugin_mcp_process.py`
- Modify: `apps/backend/agent-server/tests/integration/test_plugin_runtime_restart.py`
- Create: `apps/backend/agent-server/tests/integration/test_rhino_plugin_runtime.py`

**Interfaces:** Consumes the existing `HostSnapshotV1` with package `rhino` and standard authenticated MCP endpoint. Produces real-discovery tool catalog/preferences/call admission. It does not import `rhino_mcp`, know Yak/Bridge/Rhino process state or add a Rhino-specific transport.

- [ ] Write RED tests for a snapshot containing both RFEM and Rhino connectors. Assert independent discovery/catalogs/generations/leases; one connector failure does not remove the other; Rhino's 70 MCP tools coexist with RFEM's eight under official connector namespacing.
- [ ] Write digest mismatch RED test: signed expected digest versus actual normalized Rhino `tools/list`; mismatch yields `toolCatalogMismatch`, no callable catalog and no fallback to a manifest preview.
- [ ] Write preference RED tests. On first discovery, every Rhino tool defaults to `enabled=true, approval=ask` except exactly:

```python
RHINO_DEFAULT_DISABLED_TOOLS = frozenset({
    "run_command",
    "execute_rhinoscript_python_code",
    "execute_rhinocommon_csharp_code",
})
```

RFEM and every other package retain current defaults. Existing saved preferences win after validating native-name/digest/revision; enabling a high-risk tool still passes through permission profile, approval middleware and execution gate.
- [ ] Write no-replay/drain RED tests. If a Rhino tool lease was admitted then transport disappears, return the current unknown-result category and never invoke MCP a second time. Generation replacement rejects old admission and old resume.
- [ ] Run RED:

```powershell
cd apps\backend\agent-server
uv run --frozen pytest tests/agent/test_plugin_runtime_types.py tests/agent/test_plugin_registry.py tests/agent/test_plugin_discovery.py tests/agent/test_plugin_preferences.py tests/agent/test_plugin_execution_gate.py tests/integration/test_rhino_plugin_runtime.py -q
```

Expected: FAIL for the new two-package/default-disabled cases; existing RFEM cases PASS.

- [ ] Add package-aware default preference policy in `preferences.py`; do not hardcode Rhino behavior in registry/discovery/catalog/execution. The registry remains generic and accepts package IDs that satisfy the Host contract.
- [ ] Keep actual tools as the only availability source. Resources/prompts remain Provider/acceptance concerns for now; do not fabricate them into Agent tool catalog.
- [ ] Keep `/diagnostics/rfem` RFEM-only. Standard `/diagnostics/mcp` works for both through initialize + fresh `tools/list`; do not add a Rhino command-execution diagnostic.
- [ ] Run GREEN and full non-live Agent suite:

```powershell
uv run --frozen pytest tests/agent/test_plugin_runtime_types.py tests/agent/test_plugin_registry.py tests/agent/test_plugin_discovery.py tests/agent/test_plugin_preferences.py tests/agent/test_plugin_execution_gate.py tests/integration/test_plugin_mcp_process.py tests/integration/test_plugin_runtime_restart.py tests/integration/test_rhino_plugin_runtime.py -q
uv run --frozen pytest -q
```

Expected: PASS apart from existing documented opt-in/live skips; RFEM behavior remains unchanged.

- [ ] **Commit checkpoint — do not execute without explicit user authorization:**

```powershell
git add -- apps/backend/agent-server/app/agent/plugin_runtime apps/backend/agent-server/app/control_api/plugin_runtime.py apps/backend/agent-server/tests
git commit -m "feat(agent): attach rhino through shared mcp runtime"
```

### Task 16: Consume generated Host/Agent contracts in the Desktop plugin clients

**Files:**

- Modify: `apps/desktop/src/lib/plugins/client.ts`
- Modify: `apps/desktop/src/lib/plugins/agent-client.ts`
- Modify: `apps/desktop/src/lib/plugins/browser-fixture.ts`
- Modify: `apps/desktop/src/lib/plugins/e2e-client.ts`
- Modify: `apps/desktop/src/lib/plugins/plugin-error-guidance.ts`
- Modify: `apps/desktop/src/hooks/use-plugin-lifecycle.ts`
- Modify: `apps/desktop/src/lib/plugins/__tests__/client.test.ts`
- Modify: `apps/desktop/src/lib/plugins/__tests__/agent-client.test.ts`
- Modify: `apps/desktop/src/lib/plugins/__tests__/plugin-error-guidance.test.ts`
- Modify: `apps/desktop/src/hooks/__tests__/use-plugin-lifecycle.test.tsx`

**Interfaces:** Consumes generated Rust Host types and the existing generated Agent OpenAPI types. Produces runtime-validated frontend clients/hooks for two package IDs. It does not infer state, expose raw Tauri invoke, or create a browser-only production contract.

- [ ] Write client RED tests for both discriminated `detail.kind` variants, strict rejection of cross-plugin fields, tagged install request, package-aware event invalidation, `refresh_plugin`, `retry_plugin`, all ten Rhino error categories and unknown-category fail-closed behavior.
- [ ] Write Agent-client RED tests showing tools are empty/unavailable while detached and come only from the actual Agent connector tools route when attached. Remove any signed preview fallback from runtime presentation.
- [ ] Write fixture parity RED tests. Browser/E2E fixture contains RFEM and Rhino public states but no token, PID, path, port, Project/file/instance selector or fake tool schema. Fixture labels must be impossible to include in production static output when the explicit E2E flag is absent.
- [ ] Run RED:

```powershell
cd apps\desktop
pnpm test -- --runInBand src/lib/plugins/__tests__/client.test.ts src/lib/plugins/__tests__/agent-client.test.ts src/lib/plugins/__tests__/plugin-error-guidance.test.ts src/hooks/__tests__/use-plugin-lifecycle.test.tsx
```

Expected: FAIL on new Rhino DTO/commands/event/error behavior.

- [ ] Update `client.ts` to parse the generated discriminated union and expose narrow methods. It must not accept a caller-supplied Tauri command name or raw payload. Update lifecycle hook to invalidate/refetch by `hint.packageId` while treating list/get as recovery truth.
- [ ] Update safe error guidance with exact user actions. `activationPending`/`waitingForRhino` are normal informational states. `repairRequired` instructs an explicit retry/repair path without deleting data or starting Rhino. `resultUnknown` explicitly says the action may have run and must be inspected before any new request.
- [ ] Keep E2E/browser fixture activation behind the existing build-time alias/flag. Add a static output scan for fixture-only Rhino marker, fake endpoint/token and unsafe local fields.
- [ ] Run GREEN, contract drift and production build scan:

```powershell
pnpm run check:plugin-contracts
pnpm test -- --runInBand src/lib/plugins/__tests__/client.test.ts src/lib/plugins/__tests__/agent-client.test.ts src/lib/plugins/__tests__/plugin-error-guidance.test.ts src/hooks/__tests__/use-plugin-lifecycle.test.tsx
pnpm run typecheck
pnpm run build
rg -n "RHINO_E2E_FIXTURE_ONLY|browser-development-access-token|bridgeToken|canonicalPath|processId" out
```

Expected: tests/typecheck/build PASS and `rg` finds no production-output marker or unsafe fields.

- [ ] **Commit checkpoint — do not execute without explicit user authorization:**

```powershell
git add -- apps/desktop/src/lib/plugins apps/desktop/src/hooks
git commit -m "feat(desktop): consume two-plugin runtime contracts"
```

### Task 17: Refactor the shared `/plugins` UI and add the Rhino-specific detail experience

**Files:**

- Modify: `apps/desktop/src/components/plugins/plugins-page.tsx`
- Modify: `apps/desktop/src/components/plugins/plugin-card.tsx`
- Modify: `apps/desktop/src/components/plugins/plugin-detail.tsx`
- Modify: `apps/desktop/src/components/plugins/plugin-status.tsx`
- Modify: `apps/desktop/src/components/plugins/plugin-tools.tsx`
- Create: `apps/desktop/src/components/plugins/dlubal-rfem/detail.tsx`
- Move/modify: `apps/desktop/src/components/plugins/plugin-configuration.tsx` → `apps/desktop/src/components/plugins/dlubal-rfem/credential-panel.tsx`
- Create: `apps/desktop/src/components/plugins/rhino/detail.tsx`
- Create: `apps/desktop/src/components/plugins/rhino/connection-panel.tsx`
- Modify: `apps/desktop/src/components/plugins/__tests__/plugins-page.test.tsx`
- Modify: `apps/desktop/src/components/plugins/__tests__/plugin-detail.test.tsx`
- Create: `apps/desktop/src/components/plugins/__tests__/rhino-detail.test.tsx`
- Modify: `apps/desktop/tests/e2e/plugin-management.spec.ts`

**Interfaces:** Shared `/plugins` shell renders package-neutral catalog/install/status/tool UI, then delegates the discriminated detail to an RFEM or Rhino child. UI submits narrow client intents only.

- [ ] Write component RED tests for two cards, URL-restorable selection, RFEM credential panel unchanged and Rhino states `notInstalled`, `activationPending`, `waitingForRhino`, `connecting`, `ready`, `repairRequired`, each safe error, update and uninstall.
- [ ] Write negative UI assertions first. Rhino detail must not contain credential input, Provider start/stop, port input, Project/Workspace/file selector, instance selector/list, `mcpstart`/`mcpstop`, or any control that launches/closes/restarts Rhino.
- [ ] Write tools RED tests. When Agent is attached, display all actually discovered tools and current preference. The three high-risk tools start disabled, require explicit enable intent, and still display approval behavior. When detached, show an honest unavailable/empty state, not signed preview tools.
- [ ] Write accessibility/interaction tests for keyboard selection, focus return after confirmation, destructive uninstall confirmation, `aria-live` status, non-color-only state labels, safe long error text and reduced-motion behavior.
- [ ] Run RED:

```powershell
pnpm test -- --runInBand src/components/plugins/__tests__/plugins-page.test.tsx src/components/plugins/__tests__/plugin-detail.test.tsx src/components/plugins/__tests__/rhino-detail.test.tsx
```

Expected: FAIL because plugin detail is still RFEM-specific and Rhino components are absent.

- [ ] Refactor `plugin-detail.tsx` into an exhaustive switch over generated `detail.kind`; no scattered `packageId ===` rendering checks. RFEM detail receives only RFEM fields; Rhino detail receives only Rhino fields.
- [ ] Implement Rhino actions: install/update/uninstall, refresh, explicit retry and preference edits. Activation copy says the user must close/reopen Rhino themselves; there is no launch action. `waitingForRhino` is calm/neutral, not a failure.
- [ ] Keep shared plugin tools using Agent runtime identities/revisions. Any preference conflict refetches authoritative state; optimistic toggles roll back with inline safe error.
- [ ] Extend deterministic Playwright fixture flow: install → activationPending → simulated Bridge registration → ready → high-risk preference enable → disconnect/waiting → repair conflict → retry → uninstall. In every state assert prohibited controls are absent and RFEM card/detail still works.
- [ ] Run GREEN and Desktop owner gates:

```powershell
pnpm test -- --runInBand src/components/plugins src/lib/plugins src/hooks/__tests__/use-plugin-lifecycle.test.tsx
pnpm run typecheck
pnpm run lint
pnpm run format:check
pnpm run build
pnpm run test:e2e -- tests/e2e/plugin-management.spec.ts
```

Expected: PASS. Playwright fixture proves UI state transitions only, not Tauri/Yak/Rhino behavior.

- [ ] **Commit checkpoint — do not execute without explicit user authorization:**

```powershell
git add -- apps/desktop/src/components/plugins apps/desktop/tests/e2e/plugin-management.spec.ts
git commit -m "feat(desktop): add rhino plugin management experience"
```

### Task 18: Integrate the signed Rhino release, CI build and deterministic end-to-end matrix

**Files:**

- Create: `apps/backend/plugins/rhino/scripts/sign_catalog.py`
- Create: `apps/backend/plugins/rhino/tests/acceptance/test_catalog_signing.py`
- Modify: `apps/backend/plugins/rhino/tests/contracts/test_source_hygiene.py`
- Modify: `apps/backend/plugins/rhino/tests/fixtures/rhino_catalog_signer_v1.json`
- Create: `.github/workflows/build-rhino-plugin.yml`
- Modify: `apps/desktop/src-tauri/resources/plugins/catalog.v1.json`
- Modify: `apps/desktop/src-tauri/src/plugins/host/catalog.rs`
- Modify: `apps/desktop/src-tauri/src/plugins/dlubal_rfem/mod.rs`
- Modify: `apps/desktop/src-tauri/src/plugins/manager.rs`
- Modify: `apps/desktop/src-tauri/src/plugins/rhino/mod.rs`
- Modify: `apps/desktop/src-tauri/src/plugins/rhino/lifecycle.rs`
- Modify: `apps/desktop/src-tauri/tests/plugin_catalog_trust.rs`
- Modify: `apps/desktop/src-tauri/tests/plugin_rhino_lifecycle.rs`
- Modify: `apps/desktop/src-tauri/tests/plugin_rhino_manager.rs`
- Create: `apps/desktop/src-tauri/tests/plugin_rhino_command_e2e.rs`
- Create: `apps/backend/agent-server/tests/integration/test_rhino_release_process.py`
- Modify: `apps/desktop/tests/e2e/plugin-management.spec.ts`

**Interfaces:** Produces a publisher-signed fixed-HTTPS catalog entry for the atomic Rhino release and proves the deterministic Host→Provider→Agent flow with test doubles at only the external Rhino/Yak boundary. Actual release publication is an external side effect and requires a separate explicit user authorization during execution.

**Execution evidence (2026-09-21):** The user authorized one-time production signing/publication. `XIAOYUGAN666/rhino-mcp-releases` is public; v0.1.0 was signed with independent `rhino-publisher-v1`, published at the fixed URL below, downloaded without credentials, and independently reverified. The bundled catalog now includes the signed Rhino entry while preserving the original RFEM entry bytes. The release archive SHA-256 is `6a363ffa98aeaa55645a3e1e27a07aeee09c054ae88bd75370b0b8c6ae8de494`; signed catalog SHA-256 is `b31d215b029da2cb30b148efdda587abfb88e63742db9352e3dbbb0edc415915`. Live Rhino/Tauri acceptance remains Task 19. The broad authenticated GitHub CLI credential was used only for this one-time upload and was not persisted as a workflow secret; future cross-repository automated uploads require a fine-grained contents-write credential or GitHub App.

- [x] Write signer interoperability RED test: Python canonical payload/signature is accepted by Rust `rhino-publisher-v1` verifier. Assert package-aware fixed URL:

```text
https://github.com/XIAOYUGAN666/rhino-mcp-releases/releases/download/plugin-rhino-v0.1.0/rhino-0.1.0-windows-x86_64.zip
```

No caller may supply another origin/tag/asset name.
- [ ] Write command E2E RED test around `PluginManager` with real archive verification/installation and deterministic adapters for Yak, pipe, process and Agent. Cover install, `activationPending`, Bridge registration, Provider ready, 70-tool digest attach, refresh, first/second crash, retry, update/uninstall while attached (Agent admission/drain/snapshot removal → Provider stop → Bridge generation invalidation → Yak mutation), stale Bridge rejection, journal conflict/repair and app-exit cleanup. Assert mutation waits for listener-owned teardown, does not launch/close Rhino, and leaves the old Bridge unable to reattach.
- [ ] Write separate process integration test that launches the final private Python runtime/artifact, native protocol test host and real Agent `MCPAdapter`; prove bearer auth, 70-tool discovery, one read call, one mutation call, high-risk disabled defaults, drain, transport loss/resultUnknown and generation replacement. Do not call real Rhino in this deterministic test.
- [ ] Run RED:

```powershell
cd apps\backend\plugins\rhino
uv run --frozen --extra test pytest tests/acceptance/test_catalog_signing.py -q
cd ..\..\..\desktop\src-tauri
cargo test --test plugin_catalog_trust --test plugin_rhino_command_e2e
cd ..\..\backend\agent-server
uv run --frozen pytest tests/integration/test_rhino_release_process.py -q
```

Expected: FAIL before signer/workflow/catalog/E2E composition exists.

- [ ] Implement a package-local signer compatible with the existing Rust trust payload; do not import RFEM package code. Private signing key is read only from a workflow temporary file sourced from the existing protected secret mechanism and is never written to repository, artifact or logs.
- [ ] Add Windows CI workflow with exact order: checkout → Python 3.12.10/uv frozen sync → Provider tests/static checks → dual-TFM dotnet build/test → deterministic release build twice → release verifier → signer interoperability → upload unsigned review artifact. The publish/sign step is environment-gated and manual; it does not run on ordinary push/PR.
- [ ] Keep `expected_asset_url` closed within each package owner: each owner pins its fixed repository, tag and asset; shared Host does not carry a package release origin. Preserve the exact RFEM URL and add the exact Rhino URL in its neutral dedicated repository.
- [x] After all deterministic tests passed, the user explicitly authorized the one-time signing/upload. The neutral Rhino artifact repository `XIAOYUGAN666/rhino-mcp-releases` was created publicly; tag/release `plugin-rhino-v0.1.0` now contains the exact verified archive and signed catalog entry. Anonymous asset refetch reproduced both digests, package/archive and Tauri signature verifiers passed, and the signed entry was merged into the bundled catalog without changing the RFEM entry bytes. A persistent least-privilege workflow upload credential remains future release automation setup, not a prerequisite for the authorized one-time publication.
- [ ] Run GREEN across the complete deterministic gates:

```powershell
cd apps\backend\plugins\rhino
uv lock --check
uv run --frozen --extra test pytest -q
uv run --frozen --extra test ruff format --check rhino_mcp tests
uv run --frozen --extra test ruff check rhino_mcp tests
uv run --frozen --extra test mypy rhino_mcp
dotnet build native/RhinoMcpBridge.sln -c Release
dotnet test native/RhinoMcpBridge.sln -c Release
pwsh -NoProfile -File scripts/build-release.ps1
pwsh -NoProfile -File scripts/verify-release.ps1

cd ..\..\..\desktop\src-tauri
cargo fmt --check
cargo clippy --all-targets -- -D warnings
cargo test
cargo check

cd ..\..\backend\agent-server
uv run --frozen pytest -q

cd ..\..\desktop
pnpm run check:plugin-contracts
pnpm run typecheck
pnpm test
pnpm run lint
pnpm run format:check
pnpm run build
pnpm run test:e2e
```

Expected: all non-live gates PASS except pre-existing, independently evidenced limitations. Do not substitute focused checks for an unrun/failing full gate.

- [ ] **Commit checkpoint — do not execute without explicit user authorization:**

```powershell
git add -- apps/backend/plugins/rhino .github/workflows/build-rhino-plugin.yml apps/desktop/src-tauri/resources/plugins/catalog.v1.json apps/desktop/src-tauri/src/plugins/host/catalog.rs apps/desktop/src-tauri/tests apps/backend/agent-server/tests/integration/test_rhino_release_process.py apps/desktop/tests/e2e/plugin-management.spec.ts
git commit -m "build(rhino): integrate signed release pipeline"
```

### Task 19: Pass the real Windows Tauri + Rhino 8 acceptance gate

**Files:**

- Create: `apps/desktop/tests/e2e/rhino-plugin-tauri-checklist.md`
- Modify only for real defects found: owning source/tests from Tasks 1–18

**Interfaces:** Exercises the final signed archive in the real Tauri WebView, real Windows pipe/process identity, real Rhino 8/RhinoCommon/Grasshopper and real Agent runtime. This gate requires the user to perform Rhino start/restart/close actions manually; neither product code nor an acceptance helper may do so.

- [x] Before the live run, verify the exact installed Rhino 8 version, `Rhino.exe` path and bundled Yak belong to the intended test machine. Record safe versions only; do not record usernames, raw paths, PID or tokens in committed evidence. (Read-only inventory recorded in the checklist; no raw path was persisted.)
- [ ] Start the real application from `apps/desktop` with `pnpm run tauri dev`. From `/plugins`, install the final signed Rhino release and verify UI becomes `activationPending`. Observe that no Rhino process is created by the application.
- [ ] Ask the user to start/restart Rhino manually. Verify `RhinoMcpBridge` loads at startup, Tauri validates actual pipe PID/image/version/GUID/contract, one Provider starts, one Agent connector attaches, and actual discovery returns exactly 70 tools with the signed digest.
- [ ] Through standard MCP, separately list/confirm four resources and two prompts. Through the Agent UI run representative operations in a disposable unsaved test document: document summary/read-only, create/modify, undo, perception delta/health, viewport capture, curve/advanced geometry and a Grasshopper document/component/connect/solution path. Inspect actual Rhino/GH state after each mutation.
- [ ] Verify high-risk policy: all three tools are present but disabled; explicit enable changes preference only; a subsequent call still observes the current permission profile/approval gate. Do not run arbitrary code/command until a disposable document and explicit approval are active.
- [ ] Execute the RequestContext scenario: start a deliberately paused/instrumented test operation on document A, switch active Rhino/GH document to B while it is in flight, confirm the current result/mutation remains on A, then confirm the next call targets B. Remove instrumentation after the test and rerun deterministic tests.
- [ ] Execute lifecycle/fault scenarios one by one: close Rhino; reopen Rhino manually; close Desktop while Rhino stays open; crash Provider once; crash it a second time; explicit retry; Agent restart/reattach; update with old Bridge still loaded; uninstall with old Bridge still loaded; journal/Yak mismatch in a test-owned installation state; interrupted call after Bridge dispatch.
- [ ] For each scenario record observed public state, process/attachment ordering and whether the result is known. Specifically verify stale Bridge cannot reattach, conflict becomes `repairRequired`, and the interrupted request is `resultUnknown` with no duplicate native dispatch.
- [ ] Capture a bounded process/file/network trace scoped to the application, Provider and Rhino. Verify no bearer/Bridge token appears in command lines, environment, URLs, files, logs, diagnostics or WebView; all listeners are IPv4 loopback; control pipe is same-user; Desktop cleanup reaps Provider but never Rhino.
- [ ] Complete `rhino-plugin-tauri-checklist.md` with exact command/date/version/outcome for every item. A failure/skip remains open; screenshots, port-open checks, fixtures or native command success do not replace inspected Rhino geometry/Grasshopper state.
- [ ] Re-run every owner-level deterministic full gate after any live-found fix. Do not mark Task 19 complete until all 14 live cases in the Spec are evidenced or individually recorded as open limitations.
- [ ] **Commit checkpoint — do not execute without explicit user authorization:**

```powershell
git add -- apps/desktop/tests/e2e/rhino-plugin-tauri-checklist.md
git commit -m "test(rhino): record native tauri and rhino acceptance"
```

### Task 20: Update long-lived architecture, setup, testing and current status from actual evidence

**Files:**

- Modify: `apps/backend/plugins/docs/architecture.md`
- Modify: `apps/desktop/docs/architecture.md`
- Modify: `apps/desktop/docs/tauri-engineering.md`
- Modify: `apps/desktop/docs/frontend-engineering.md`
- Modify: `docs/architecture/overview.md`
- Create: `docs/architecture/adr/0014-use-managed-rhino-bridge-and-yak-lifecycle.md`
- Modify: `docs/architecture/adr/README.md`
- Modify: `docs/status.md`
- Modify: `docs/development/setup.md`
- Modify: `docs/development/testing.md`

**Interfaces:** Documents only behavior and evidence actually present at the end of execution. The Spec and this Plan remain historical workflow records, never current capability proof.

- [x] Write documentation assertions/checklist first: every changed runtime boundary has one authority owner; setup never instructs `mcpstart`, public PyPI/`uvx`, raw plugin copying or application-driven Rhino launch; testing separates deterministic/native/live/publication evidence; status links to exact source/config/test evidence.
- [x] Update Provider architecture with independent project/flat layout, MCP/Bridge contracts and release verifier. Update Desktop architecture/Tauri engineering with shared Host vs sibling package owners, Yak journal, control pipe and one-connection state. Update Frontend engineering with discriminated details and actual Agent tool list.
- [x] Record ADR 0014: why the long-lived difference from RFEM is a managed Rhino-loaded Bridge + local Yak lifecycle, why Rhino application control/file binding/multi-instance/private tool proxy were rejected, and how tokens/generation/no-replay are owned.
- [x] Update `docs/status.md` conservatively:
  - mark deterministic code/tests only if the full commands actually passed;
  - mark real Tauri/Rhino capability only if Task 19 passed;
  - mark publication only if the externally signed release was actually published and anonymously reverified;
  - list every failed/skipped external gate as partial/missing, not complete.
- [x] Run documentation and diff gates from repository root:

```powershell
pwsh -NoProfile -File scripts/check-docs.ps1
git diff --check
graphify update .
git status --short
```

Expected: documentation checker and diff check PASS; graph updates successfully; status shows only expected files plus graph output generated by the required update.

- [x] Inspect the complete change set by owner and confirm no forbidden structural/branding/source metadata:

```powershell
git diff --stat
git diff -- docs apps/backend/plugins/rhino apps/backend/agent-server/app/agent/plugin_runtime apps/desktop/src-tauri/src/plugins apps/desktop/src/components/plugins apps/desktop/src/lib/plugins .github/workflows/build-rhino-plugin.yml
Test-Path apps/backend/plugins/rhino/provider
Test-Path apps/backend/plugins/rhino/src
rg -n -i --glob '!**/obj/**' --glob '!**/bin/**' --glob '!**/dist/**' --glob '!**/.venv/**' "github\.com/jingcheng-chen|mcpstart|mcpstop|mcptest|mcpversion|opendesign" apps/backend/plugins/rhino apps/desktop/src-tauri/src/plugins/rhino
```

Expected: both `Test-Path` commands print `False`; forbidden scan has no production matches; diff contains only intended work.

- [ ] **Commit checkpoint — do not execute without explicit user authorization:**

```powershell
git add -- apps/backend/plugins/docs/architecture.md apps/desktop/docs docs/architecture docs/status.md docs/development graphify-out
git commit -m "docs(rhino): document managed plugin integration evidence"
```

## Appendix A: Frozen JSON Schema Inventory

### 65 command schemas

```text
analyze_objects.json
boolean_difference.json
boolean_intersection.json
boolean_union.json
capture_viewport.json
create_layer.json
create_object.json
create_objects.json
create_planar_region.json
delete_layer.json
delete_object.json
describe_capabilities.json
execute_rhinocommon_csharp_code.json
execute_rhinoscript_python_code.json
extrude_curve.json
get_commands.json
get_document_summary.json
get_object_attributes.json
get_object_info.json
get_objects.json
get_or_set_current_layer.json
get_selected_objects_info.json
gh_add_component.json
gh_batch_get_component_type_info.json
gh_batch_search_components.json
gh_build_graph.json
gh_capture_preview.json
gh_clear_canvas.json
gh_clear_graph.json
gh_connect_components.json
gh_create_document.json
gh_delete_component.json
gh_disconnect_components.json
gh_expire_solution.json
gh_get_available_components.json
gh_get_canvas_state.json
gh_get_component_info.json
gh_get_component_type_info.json
gh_get_document_info.json
gh_get_graph.json
gh_get_parameter_value.json
gh_layout_components.json
gh_list_component_categories.json
gh_list_components.json
gh_mutate_graph.json
gh_run_solution.json
gh_search_components.json
gh_set_parameter_value.json
gh_update_component.json
intersect_curves.json
loft.json
measure_objects.json
modify_object.json
modify_objects.json
offset_curve.json
pipe.json
project_curve.json
redo.json
run_command.json
section_profile.json
select_objects.json
split_curve.json
sweep1.json
undo.json
update_object_attributes.json
```

### 17 response schemas

```text
analyze_objects_result.json
boolean_result.json
capabilities.json
capture_viewport_result.json
change_delta.json
change_health.json
curve_operation_result.json
delete_result.json
document_summary.json
execute_script_result.json
get_objects_result.json
layer_info.json
measure_result.json
object_attributes.json
object_info.json
section_profile_result.json
select_result.json
```

### 27 RhinoScript source-document modules

```text
application.py
block.py
compat.py
curve.py
dimension.py
document.py
geometry.py
grips.py
group.py
hatch.py
layer.py
light.py
line.py
linetype.py
material.py
mesh.py
object.py
plane.py
pointvector.py
selection.py
surface.py
toolbar.py
transformation.py
userdata.py
userinterface.py
utility.py
view.py
```

The frozen count is **27**, matching the explicit list above. The authoritative first-conversion floors remain 70 tools, 4 resources, 2 prompts, 41 Python tool modules, 69 native routines, 65 unique protocol commands/Bridge handlers, 65 command schemas, 17 response schemas and 14 baseline Provider/contract tests.

## Appendix B: Converted Baseline Test Inventory

```text
tests/provider/test_connection.py
tests/provider/test_create_planar_region.py
tests/provider/test_curve_operations.py
tests/provider/test_integration.py
tests/provider/test_layer_parent_contract.py
tests/provider/test_modeling_guidance.py
tests/provider/test_negative_zero.py
tests/provider/test_plugin_compatibility.py
tests/provider/test_sweep_cap.py
tests/provider/test_tool_errors.py
tests/provider/test_tools.py
tests/provider/test_validation.py
tests/contracts/test_schemas.py
tests/provider/test_installed_guidance.py
```

These 14 files are the first-conversion regression floor. Tasks 2–4 and 10 add new managed-runtime, security, packaging and acceptance tests without changing that baseline identity list.

## Verification Matrix

| Layer | Deterministic proof | Real/external proof kept separate |
| --- | --- | --- |
| Provider | full pytest; 70/4/2 discovery; Ruff; mypy; installed-wheel resources; no replay | representative real Rhino calls and actual results |
| Native Bridge | dual-TFM build/test; 65-command handler census; 69-routine source census; framing/auth/context/undo/perception | real Rhino load/UI-thread/RhinoCommon/Grasshopper behavior |
| Release | two byte-identical builds; independent verifier; isolated private runtime; nested Yak inspection | signed fixed-HTTPS publication and anonymous refetch |
| Tauri | full Cargo; Windows pipe helper; Yak/process adapters; command E2E | real WebView, real PID/image/version, real Yak install and app-exit cleanup |
| Agent | full non-live pytest; two connectors; real artifact process integration | real Tauri snapshot and real Provider/Rhino tool calls |
| Frontend | generated drift; Jest; typecheck; lint/format/build; fixture Playwright | real Tauri WebView states/actions |
| RFEM regression | exact signed-manifest bytes plus existing focused/full suites | existing production RFEM behavior is not re-claimed unless re-run |
| Docs/status | `check-docs.ps1`, `git diff --check`, evidence links | current status only after actual gates |

## Completion Gates

The implementation is not complete until all of the following are true:

- `apps/backend/plugins/rhino/rhino_mcp/` is the direct Python package and neither `provider/` nor `src/` exists under `rhino/`.
- The repository contains no upstream checkout/remote/sync/comparison/source metadata or old manual connection commands.
- Automated census proves 70 tools, 4 resources, 2 prompts, 41 Python tool modules, 69 native routines, 65 unique protocol command handlers, 65 command schemas, 17 response schemas and the exact guide/static/test inventories.
- Bridge uses current-user control pipe, OS PID/image/version verification, ephemeral IPv4 loopback, auth-first framing and one Provider connection.
- Provider uses authenticated MCP SDK 2 Streamable HTTP, strict contracts, separate tokens and no replay after possible dispatch.
- Tauri installs/updates/uninstalls the Yak package and manages connection/Provider/Agent lifecycle without controlling Rhino itself.
- There is no Project/file/instance binding, no multi-instance feature and no standalone Rhino route.
- Agent uses standard shared discovery; exactly three high-risk Rhino tools default disabled and remain approval-gated after enable.
- Shared `/plugins` displays correct RFEM and Rhino details; prohibited Rhino controls are absent.
- Exact RFEM serialization/behavior regressions and every affected owner-level full quality gate pass.
- Real Tauri + Rhino 8 acceptance is complete, or status remains explicitly partial with each open item listed.
- Long-lived docs and graph reflect actual code/evidence, not this plan's intent.

## Plan Self-Review Checklist

Before execution approval, the plan author must run and record these plan-only checks:

- [x] Every Spec section 1–20 maps to at least one task or Global Constraint.
- [x] All five Review Focus scenarios have named failing tests before implementation.
- [x] Implementation Tasks 1–18 name exact create/modify/test files, consumed/produced interface, RED command/result, implementation boundary, GREEN command/result and inert commit checkpoint; Task 19 is the real-system evidence gate and Task 20 is the evidence-backed documentation gate.
- [x] No task asks Tauri to start/close/restart Rhino, bind a Project/file, select instances, proxy MCP tools or preserve an upstream relationship.
- [x] No production target introduces `provider/`, `src/`, product-branded technical identifiers, public CLI, fixed 1999 port or manual Rhino MCP commands.
- [x] RFEM signed serialization and existing behavior are explicitly protected before shared Host refactor.
- [x] No task treats fixture/UI/port/package tests as real Rhino proof.
- [x] No unfinished marker, analogy-only instruction, unassigned owner or unresolved design choice remains.
- [x] `pwsh -NoProfile -File scripts/check-docs.ps1` and `git diff --check` pass for this plan.
- [x] `graphify update .` runs after this documentation change.
