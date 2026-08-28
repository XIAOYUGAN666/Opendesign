# Troubleshooting

Last verified: 2026-08-28

Use these diagnostics to distinguish process, environment, and configuration failures without moving state ownership across runtime boundaries.

## Agent Server is unavailable when Desktop starts

**Symptom**

The Desktop opens, but thread loading, message submission, or streaming fails against the configured LangGraph URL.

**Check**

Read `VITE_LANGGRAPH_API_URL` in `apps/desktop/.env`, then probe the same host and port. For the repository's current local control-plane default:

```powershell
Invoke-WebRequest http://127.0.0.1:2024/ok
```

The current React source does not call Tauri's registered `start_agent_server` command, so an open Tauri window is not proof that Agent Server is running.

**Next action**

Start Agent Server explicitly and keep that process open, then retry the readiness probe and Desktop request:

```powershell
cd (git rev-parse --show-toplevel)
cd apps\backend\agent-server
uv run langgraph dev --no-browser --host 127.0.0.1 --port 2024
```

If the Desktop uses another URL, align `VITE_LANGGRAPH_API_URL` with the server you actually started.

## A project `.venv` is missing or out of sync

**Symptom**

`uv run`, a Python import, or a test command reports a missing interpreter, missing package, or lock/environment mismatch.

**Check**

Verify the interpreter inside each project; one successful check does not validate the other project:

```powershell
$OpenDesignRoot = git rev-parse --show-toplevel
Test-Path (Join-Path $OpenDesignRoot 'apps\backend\agent-server\.venv\Scripts\python.exe')
Test-Path (Join-Path $OpenDesignRoot 'apps\backend\mcp-providers\dlubal-rfem\.venv\Scripts\python.exe')
```

**Next action**

Run the repository synchronizer from the root. It manages only these two allowed environments and uses each project's own lock file:

```powershell
cd (git rev-parse --show-toplevel)
.\scripts\sync-python-environments.ps1
```

Do not repair this by creating a root `.venv` or by pointing one project at the other's interpreter.

## RFEM Provider port and Agent MCP configuration disagree

**Symptom**

Agent runtime MCP discovery cannot list RFEM tools, or `.mcp.json` points to a loopback endpoint where no Provider is listening.

**Check**

List the configured MCP URLs, identify the RFEM connector entry, and test the host and port derived from that exact URL:

```powershell
$OpenDesignRoot = git rev-parse --show-toplevel
$McpConfigPath = Join-Path $OpenDesignRoot 'apps\backend\agent-server\.mcp.json'
$McpServers = (Get-Content $McpConfigPath -Raw | ConvertFrom-Json).mcpServers
$McpServers.PSObject.Properties | ForEach-Object {
    [pscustomobject]@{ ConnectorId = $_.Name; Url = $_.Value.url }
} | Format-Table
$RfemMcpUrl = Read-Host 'Paste the RFEM MCP URL shown above'
$RfemMcpUri = [uri]$RfemMcpUrl
Test-NetConnection -ComputerName $RfemMcpUri.Host -Port $RfemMcpUri.Port
```

For a manually started process, compare that derived port with the `PORT` value used at launch. The Provider uses MCP port `8765` only when `PORT` is not set. Do not confuse it with `DLUBAL_RFEM_API_PORT`, which defaults to `9000` and addresses the RFEM application API.

**Next action**

Stop the mismatched process, start the Provider on the endpoint intended for the connector, and use the Tauri control-plane path to write the validated `.mcp.json` entry when that UI integration is available. For terminal-only diagnosis, make the manual `PORT` and loopback MCP URL agree; do not treat the file as authoritative process-health state.

## The local Dlubal schema cannot be imported

**Symptom**

RFEM Provider import or startup fails for `dlubal.pydantic_schema` or generated `google.protobuf.*_p2p` modules.

**Check**

Run the import with the Provider's interpreter:

```powershell
cd (git rev-parse --show-toplevel)
cd apps\backend\mcp-providers\dlubal-rfem
.\.venv\Scripts\python.exe -c "import dlubal.pydantic_schema, google.protobuf.any_p2p"
```

Also verify that the installed RFEM `site-packages` contains the schema paths expected by `scripts/install-dlubal-pydantic-schema.ps1`.

**Next action**

Re-run the normal environment synchronization without `-SkipDlubalSchema`:

```powershell
cd (git rev-parse --show-toplevel)
.\scripts\sync-python-environments.ps1
```

If RFEM is installed outside the installer's default location, pass the verified RFEM `site-packages` and Provider `.venv` paths to `scripts/install-dlubal-pydantic-schema.ps1`. Do not copy schema files from an unknown RFEM/API version.

## Tauri test binary exits with `0xc0000139 STATUS_ENTRYPOINT_NOT_FOUND`

**Symptom**

On the 2026-08-28 audited Windows machine, `cargo test` compiled but `mcp_command_tests` exited during test-binary startup with `0xc0000139 STATUS_ENTRYPOINT_NOT_FOUND` before reporting a Rust assertion failure.

**Check**

Confirm compilation independently and reproduce the focused binary from the Tauri project:

```powershell
cd (git rev-parse --show-toplevel)
cd apps\desktop\src-tauri
cargo check
cargo test --test mcp_command_tests
```

Capture the exact exit status plus `rustc -Vv` and `cargo -V` for a dedicated diagnosis. A passing `cargo check` does not convert the failing test run into a pass.

**Next action**

Keep the failure marked unresolved and investigate the Windows test-binary startup environment separately. This documentation task has not established whether the missing entry point comes from the toolchain, a native runtime dependency, or another machine-specific component, so it must not name or apply a speculative fix.
