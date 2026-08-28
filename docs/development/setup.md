# Development Setup

Last verified: 2026-08-28

This guide is the current local-development entry point for the implemented OpenDesign runtime. Commands assume PowerShell on Windows and start from the repository root unless a command changes directory explicitly.

## Prerequisites

- Windows with Git and PowerShell.
- Python 3.12.10 and `uv`. Python 3.12.10 is repository policy. `apps/backend/agent-server/pyproject.toml` currently accepts `>=3.11`; this is a tracked manifest-policy mismatch, not permission to create a shared or differently versioned environment.
- Node.js 20 or newer and npm, as declared by `apps/desktop/package.json`.
- A Rust toolchain plus the Windows and WebView2 prerequisites required by Tauri v2.
- RFEM 6 and its installed Dlubal Python API/schema files only when developing or exercising the RFEM Provider against real software.
- Valid model credentials for the Agent Server. Its current environment loader requires both `OPENAI_API_KEY` and `DEEPSEEK_API_KEY`.

Each Python deployable unit owns its own environment. The supported environments are `apps/backend/agent-server/.venv` and `apps/backend/mcp-providers/dlubal-rfem/.venv`; do not create or use a repository-root virtual environment.

## Repository setup

From the repository root, synchronize the two Python projects:

```powershell
cd (git rev-parse --show-toplevel)
.\scripts\sync-python-environments.ps1
```

The script creates or reuses each project's uv-managed `.venv`, runs the corresponding locked sync, installs the RFEM Provider in editable mode with its test extra, and then installs the local Dlubal schema. The schema step is the default and expects compatible files from an installed RFEM distribution. Use `-SkipDlubalSchema` only when intentionally preparing an environment that will not import or run the real RFEM adapter:

```powershell
cd (git rev-parse --show-toplevel)
.\scripts\sync-python-environments.ps1 -SkipDlubalSchema
```

Install the Desktop dependencies from its own package lock:

```powershell
cd (git rev-parse --show-toplevel)
cd apps\desktop
npm ci
```

Do not share lock files, `.venv` directories, or environment files between Agent Server and Provider projects.

## Agent Server

Create the local environment file without overwriting an existing one, then fill in the required secrets. Do not commit `.env`.

```powershell
cd (git rev-parse --show-toplevel)
cd apps\backend\agent-server
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

`langgraph.json` exports graph `agent` from `app/agent/agent.py:agent`. Start the local server on the address used by the current Tauri control-plane command:

```powershell
cd (git rev-parse --show-toplevel)
cd apps\backend\agent-server
uv run langgraph dev --no-browser --host 127.0.0.1 --port 2024
```

Confirm readiness before starting a Desktop conversation:

```powershell
Invoke-WebRequest http://127.0.0.1:2024/ok
```

Runtime MCP discovery reads `apps/backend/agent-server/.mcp.json`. Tauri owns the normal validated write path for that file; `.mcp.example.json` documents the accepted loopback HTTP shape for isolated diagnosis.

## RFEM Provider

Prepare the Provider-local environment file and supply an RFEM API key there, or configure a named key in Dlubal's supported `config.ini`. Do not commit `.env`.

```powershell
cd (git rev-parse --show-toplevel)
cd apps\backend\mcp-providers\dlubal-rfem
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

For terminal-only diagnosis, start the FastMCP Provider with its own environment and package entry point:

```powershell
cd (git rev-parse --show-toplevel)
cd apps\backend\mcp-providers\dlubal-rfem
$env:OPENDESIGN_ENV_FILE = (Resolve-Path .env).Path
$env:PORT = "8765"
uv run python -m dlubal_rfem_mcp
```

`PORT` is the Provider's MCP HTTP port; it defaults to `8765`. `DLUBAL_RFEM_API_PORT` is the separate RFEM application API port and defaults to `9000`. The Agent connection entry and the running MCP port must agree.

## Desktop

Create `apps/desktop/.env` if needed and verify both required values before starting:

- `VITE_LANGGRAPH_API_URL` must point to the Agent Server actually running, normally `http://127.0.0.1:2024` for the command above.
- `VITE_LANGGRAPH_ASSISTANT_ID` must identify the graph/assistant exposed by that server; the local graph key in `langgraph.json` is `agent`.

Run the Tauri development host from the Desktop project:

```powershell
cd (git rev-parse --show-toplevel)
cd apps\desktop
npm run tauri dev
```

Tauri's `beforeDevCommand` starts the Vite development server on strict port `1420`, so do not run a second `npm run dev` instance on that port.

## What is not automatic

- The current React source does not invoke the registered Tauri `start_agent_server` command. `npm run tauri dev` starts Vite and the Tauri host, but the Agent Server must already be healthy or be started separately during current frontend development.
- The current React source also does not invoke the registered Provider lifecycle commands. A terminal-started Provider is not automatically registered as healthy process state in Tauri.
- Starting a Provider manually does not by itself create or validate the Agent Server `.mcp.json` entry. Tauri's control plane is the normal owner of that connection configuration.
- Installing Python dependencies does not install or start RFEM 6, create API credentials, or establish a real RFEM end-to-end result.
- `apps/backend/api-server` is a target container and is not present in the current repository, so there is no local business API to set up.
