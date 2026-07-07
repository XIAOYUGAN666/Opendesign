# Runtime MCP Config Registry Design

Owner: OpenDesign Team  
Status: Approved design  
Date: 2026-07-07  
Supersedes: `docs/superpowers/specs/2026-07-01-runtime-mcp-tool-registration-design.md` for Agent Server runtime MCP configuration and tool ownership.

## Summary

Agent Server will stop treating runtime MCP tools as a hard-coded RFEM-only path. Instead, it will read a local, official-shape MCP config from `apps/agent-server/.mcp.json`, discover tools from configured local MCP endpoints at each Agent run boundary, build a run-scoped MCP tool registry, and inject only the discovered and allowed tools into the model request.

The registry is the only authority for deciding whether `awrap_tool_call` should handle a tool as an MCP tool. If a tool call name is not in the run-scoped registry, the middleware passes it through to the normal LangChain/Deep Agents tool handler. This removes the current need for hard-coded tool names such as `health_check`, `inspect_rfem_api`, and `run_rfem_script`, and prevents native tools such as `glob`, `grep`, `ls`, and `read_file` from being misclassified as MCP tools.

This design intentionally remains Agent Server scoped. Desktop/Tauri continues to manage local MCP server lifecycle, health, ports, process state, logs, and the existing plugin tool visibility UI. This spec does not add a Desktop/Tauri `.mcp.json` editor.

## Official Basis

- LangChain MCP adapters expose `MultiServerMCPClient` for loading tools across one or more MCP servers and returning LangChain-compatible tools through `get_tools()`: https://docs.langchain.com/oss/python/langchain/mcp
- `MultiServerMCPClient` defaults `tool_name_prefix=False`; prefixing is the official adapter option for avoiding duplicate names, but this design keeps the official default and relies on reviewed config.
- Deep Agents Code documents `.mcp.json` as an official MCP config shape, including `mcpServers`, `allowedTools`, and `disabledTools`: https://docs.langchain.com/oss/python/deepagents/code/mcp-tools
- Deep Agents Code also documents project-level trust concerns for `.mcp.json`; this design avoids those risks in the first version by disallowing `stdio`, remote hosts, auth headers, and user-level config discovery.

## Goals

1. Replace RFEM-specific runtime MCP configuration with a generic Agent Server `.mcp.json` config source.
2. Remove hard-coded MCP tool names from middleware logic.
3. Keep all MCP tool schema, annotations, tags, and tool visibility sourced from the MCP protocol and FastMCP servers.
4. Preserve Desktop/Tauri as the only local MCP process lifecycle control plane.
5. Support future first-party local MCP providers by editing `apps/agent-server/.mcp.json`.
6. Keep native LangChain/Deep Agents tools isolated from MCP discovery failures.
7. Preserve annotation-driven HITL approval for all runtime MCP tools.

## Non-Goals

- No user-level `~/.deepagents/.mcp.json` discovery.
- No repo-root `.mcp.json` discovery.
- No Desktop/Tauri UI for editing `.mcp.json`.
- No `stdio` MCP support in the first version.
- No remote MCP endpoints in the first version.
- No OAuth, API key, header interpolation, or secret-bearing MCP config support.
- No duplicate tool-name conflict handling beyond relying on reviewed config.
- No `list_runtime_mcp_tools` or other new diagnostic tool in the first version.
- No long-lived or cross-run MCP tool registry cache.
- No per-session Desktop/Tauri MCP visibility model.

## Config Source

Agent Server reads MCP configuration only from:

```text
D:\AI\Opendesign\apps\agent-server\.mcp.json
```

The committed example file will be:

```text
D:\AI\Opendesign\apps\agent-server\.mcp.example.json
```

`.mcp.example.json` is committed to git. `.mcp.json` is local private configuration and must not be committed.

If `.mcp.json` is missing, Agent Server starts normally with no runtime MCP tools and logs an informational message. Missing MCP configuration is not an application startup error.

## Config Shape

The file uses the official MCP config shape under `mcpServers`:

```json
{
  "mcpServers": {
    "dlubal_rfem": {
      "type": "http",
      "url": "http://127.0.0.1:8765/mcp",
      "allowedTools": [
        "health_check",
        "inspect_rfem_api",
        "run_rfem_script"
      ]
    }
  }
}
```

Implementation may normalize `type` to the `transport` field expected by `langchain-mcp-adapters`. The example should prefer `type` because that is the documented `.mcp.json` field used by Deep Agents Code.

### Supported Server Fields

First version supports:

- `type`: `"http"` or `"sse"`.
- `transport`: accepted as an alias for `type` when present.
- `url`: required loopback URL.
- `allowedTools`: optional non-empty list of literal names or `fnmatch` patterns.
- `disabledTools`: optional non-empty list of literal names or `fnmatch` patterns.

First version rejects or skips entries using unsupported fields that would move lifecycle or trust boundaries into Agent Server:

- `command`
- `args`
- `env`
- `headers`
- `auth`
- `oauth`
- remote non-loopback URLs
- any transport other than `http` or `sse`

`allowedTools` and `disabledTools` are mutually exclusive for a server. Empty arrays are invalid. Invalid server entries are skipped and logged; they do not prevent native tools from working.

## URL Trust Boundary

First version only allows local loopback MCP endpoints:

- `http://127.0.0.1:<port>/...`
- `http://localhost:<port>/...`

Remote MCP servers, arbitrary LAN hosts, `0.0.0.0`, and secret-bearing headers are out of scope. HTTPS is also out of scope for the first version because the accepted scope is local Desktop/Tauri-started MCP providers.

For local HTTP/SSE MCP access, Agent Server must keep using an HTTP client that ignores environment and system proxy settings. This preserves the `trust_env=False` fix that prevents Windows system proxy settings from sending `127.0.0.1` MCP requests through an external proxy.

## Tool Naming

Agent Server does not set `tool_name_prefix`. It keeps the LangChain adapter default:

```python
tool_name_prefix=False
```

The model sees the bare MCP tool names exposed by the MCP server after filtering. Duplicate tool names are not handled in the first version because `.mcp.json` is manually reviewed. The runtime registry records ownership of the discovered tools for middleware scoping only; it does not rename tools or enforce conflict policy.

Reviewed config must avoid both MCP-to-MCP duplicate tool names and MCP-to-native duplicate tool names such as `glob`, `grep`, `ls`, `read_file`, `write_file`, and `edit_file`.

If future provider growth makes duplicate names likely, a later spec can opt into LangChain's official `tool_name_prefix=True` behavior or add explicit conflict validation. That is not part of this design.

## Intersection Filtering Model

Effective tools are the intersection of server-side visibility and Agent Server config filtering:

```text
FastMCP server full tool set
 -> Desktop/Tauri server-side visibility
 -> MCP tools/list response
 -> Agent Server .mcp.json allowedTools/disabledTools
 -> run-scoped runtime MCP registry
 -> model injection and MCP tool execution
```

This means:

- Desktop/Tauri disabled tools never reach Agent Server because they are absent from MCP `tools/list`.
- `.mcp.json` can further narrow tools that the server currently advertises.
- A tool must pass both layers to be injected into the model.
- `allowedTools` entries that match no currently advertised tool are logged as warnings or info, not fatal errors.
- `.mcp.json` never starts, stops, enables, or disables MCP tools at the server. It only controls Agent Server consumption.

## Runtime Discovery

At the start of each Agent run, the middleware checks the modification time of `apps/agent-server/.mcp.json`. If the file changed since the last loaded snapshot, Agent Server reloads and validates the config before discovering tools.

Runtime MCP discovery is run-scoped:

1. Load the current validated config snapshot.
2. Discover tools from each configured MCP server.
3. Apply `allowedTools` or `disabledTools` to that server's discovered tool list.
4. Build a registry keyed by final bare tool name.
5. Reuse that registry for model-call injection and subsequent MCP tool-call handling in the same run.

The tool set must not change in the middle of a single Agent run. Changes to `.mcp.json` or Desktop/Tauri visibility become visible on the next user-message run boundary.

Per-server discovery should be isolated so one unavailable MCP server does not suppress tools from other available configured servers. Discovery failures are logged with server name and endpoint. Failed servers contribute no tools to the current registry.

## Runtime Registry

The run-scoped registry records at least:

- final tool name
- source MCP server name from `.mcp.json`
- transport
- URL
- LangChain `BaseTool` object returned by the MCP adapter
- tool metadata and annotations
- derived HITL review policy

The registry is internal Agent Server state for one run. It is not persisted, not exposed to the model as a diagnostic tool, and not written to Desktop/Tauri runtime state.

## Middleware Behavior

### `awrap_model_call`

`awrap_model_call` builds or obtains the run-scoped registry, then merges registry tools into `request.tools`.

Existing native tools remain unchanged. If an MCP tool has the same name as an existing native tool, the first version relies on reviewed config and does not add special conflict behavior.

If config loading or discovery fails, the middleware logs the error and calls the downstream handler with the original native tools.

### `awrap_tool_call`

`awrap_tool_call` must not call MCP discovery and then infer RFEM ownership from hard-coded names. Instead:

1. Read the current run-scoped registry.
2. Look up `request.tool_call["name"]`.
3. If the name is absent from the registry, call the downstream handler unchanged.
4. If the name is present, apply the runtime MCP HITL policy and execute using the registry's MCP `BaseTool`.

This is the key fix for false positives. Native tools such as `glob`, `grep`, `ls`, `read_file`, `write_file`, and `edit_file` are outside the registry and therefore bypass runtime MCP handling entirely.

## HITL Policy

All runtime MCP tools use the existing annotations-driven review policy, generalized from RFEM to all MCP providers:

| MCP metadata | Behavior | Decisions |
| --- | --- | --- |
| `readOnlyHint == True` | Execute without interrupt | none |
| `readOnlyHint != True` and `destructiveHint == False` | Interrupt before execution | `approve`, `edit`, `reject` |
| `destructiveHint == True` | Interrupt before execution | `approve`, `reject` |
| Metadata missing or unparsable | Treat as high risk and interrupt | `approve`, `reject` |

`edit` may change tool arguments but must not change the tool name. Unsupported resume decisions remain errors.

Static Deep Agents tools such as `write_file` and `edit_file` continue to use the static `interrupt_on` configuration. Runtime MCP tools are not added to static `interrupt_on`.

## Error Handling

The first version keeps the model tool surface clean:

- Missing `.mcp.json`: log info, no runtime MCP tools.
- Invalid JSON: log error, no runtime MCP tools.
- Invalid server entry: skip that server and log validation details.
- Unsupported transport or non-loopback URL: skip that server and log validation details.
- MCP discovery failure for a server: log failure, no tools from that server in the current run.
- MCP tool execution error returned by the MCP server: rely on `langchain-mcp-adapters` `handle_tool_errors=True` default so execution errors become tool messages the model can react to.
- Transport/session/content-conversion failures during execution may raise through the normal LangChain path and should be visible in logs/traces.

The middleware must not return RFEM-specific error messages for non-RFEM or native tools.

## Desktop/Tauri Boundary

Desktop/Tauri remains responsible for:

- installing first-party local MCP packages
- starting and stopping local MCP server processes
- health checks
- port/process ownership
- stdout/stderr/lifecycle logs
- existing provider tool visibility toggles through FastMCP custom routes

Desktop/Tauri does not:

- execute model tools
- inject tool schemas into Agent Server
- edit `apps/agent-server/.mcp.json` in this spec
- pass process id, command, cwd, env, or private lifecycle state to Agent Server

Agent Server consumes only the local `.mcp.json` config and the official MCP protocol exposed by already-running local MCP servers.

## Example First-Party Config

`apps/agent-server/.mcp.example.json` should document the RFEM local provider:

```json
{
  "mcpServers": {
    "dlubal_rfem": {
      "type": "http",
      "url": "http://127.0.0.1:8765/mcp",
      "allowedTools": [
        "health_check",
        "inspect_rfem_api",
        "run_rfem_script"
      ]
    }
  }
}
```

Users can copy this file to `.mcp.json` and edit it locally. Future local providers can be added as additional `mcpServers` entries after review.

## Migration From Current RFEM Path

Implementation should replace the current RFEM-only constants and helpers with generic config-driven equivalents:

- Remove `RFEM_MCP_ENDPOINT` as the runtime source of truth.
- Remove `RFEM_MCP_TOOL_NAMES`.
- Replace `build_rfem_mcp_server_config()` with an Agent Server MCP config loader.
- Replace `create_rfem_mcp_client()` with a generic `MultiServerMCPClient` factory based on validated `.mcp.json` entries.
- Keep the local no-proxy HTTP client factory for loopback HTTP/SSE connections.
- Rename RFEM-specific log messages and HITL errors to generic MCP wording.
- Update tests that assert RFEM-specific tool names.

The current RFEM provider remains a first-party MCP server, but it is no longer special-cased in Agent Server middleware.

## Testing Requirements

Agent Server tests should cover:

- Missing `.mcp.json` yields no MCP tools and does not fail native tools.
- Valid `.mcp.json` with RFEM example builds the expected MCP client config.
- `http` and `sse` loopback URLs are accepted.
- `stdio`, remote URLs, headers, env, command, and args are rejected or skipped.
- `allowedTools` filters literal names and `fnmatch` patterns.
- `disabledTools` filters literal names and `fnmatch` patterns.
- `allowedTools` and `disabledTools` together are invalid.
- Empty `allowedTools` or `disabledTools` is invalid.
- Desktop/Tauri visibility and `.mcp.json` filtering compose as an intersection by filtering only tools returned from MCP discovery.
- Config mtime changes reload on the next run boundary.
- The same run uses one registry for model injection and MCP tool execution.
- A failed MCP server does not cause native tools to be misclassified.
- A failed MCP server does not suppress successfully discovered tools from other configured servers.
- `awrap_tool_call` passes through non-registry tools unchanged.
- Runtime MCP HITL policy still follows annotations for read-only, non-destructive write, destructive, and missing metadata cases.
- Local MCP HTTP client keeps `trust_env=False`.

Focused validation should include:

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest tests/agent/test_runtime_mcp_middleware.py tests/agent/test_mcp.py -q
uv run python -m pytest -q
```

If implementation updates architecture docs or code graph metadata, also run the relevant project validation commands documented in `docs/architecture/windows-desktop-agent-core-loop.md`.

## Acceptance Criteria

1. Adding a reviewed local MCP server to `apps/agent-server/.mcp.json` makes its discovered and allowed tools available to the model on the next run, assuming the server is already running and visible through MCP `tools/list`.
2. Removing or changing `.mcp.json` takes effect on the next run boundary.
3. Native tools are never blocked by MCP discovery failures.
4. Runtime MCP middleware contains no hard-coded RFEM tool-name allowlist.
5. RFEM remains usable through the example config without special Agent Server code paths.
6. Desktop/Tauri lifecycle and visibility controls continue to work independently of `.mcp.json`.
7. All runtime MCP write/destructive tools still use annotation-driven HITL approval.

## Future Work

These items need separate design before implementation:

- User-managed MCP configuration UI.
- User-level or repo-root `.mcp.json` discovery.
- `stdio` MCP support and trust prompts.
- Remote MCP endpoints, auth, headers, OAuth, and secret handling.
- Duplicate tool-name conflict policy or `tool_name_prefix=True`.
- Per-session Desktop/Tauri tool visibility.
- Agent-visible MCP diagnostic tooling.
