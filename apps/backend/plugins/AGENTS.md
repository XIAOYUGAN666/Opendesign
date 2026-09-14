# Plugin package scope

Read [Provider architecture](docs/architecture.md) and [ADR 0013](../../../docs/architecture/adr/0013-use-tauri-hosted-plugin-runtime.md) before editing this subtree. These rules govern the accepted new package boundary; directory presence does not establish runtime completion.

- Each package owns an independent `pyproject.toml`, `uv.lock`, `.venv`, configuration, secret boundary and full test suite. Never create a root/shared backend environment or import Agent Server, API Server or another Provider.
- Provider owns one engineering API, typed tools, validation, session, durable execution journal and engineering errors. Tauri owns installation, trusted artifact, credential, port and process tree. Agent owns reasoning, MCP discovery, selection, approval and execution admission.
- Use standard authenticated MCP and official framework extension points; generate tool schemas from authoritative types/docstrings. Do not add private tool protocols or duplicate runtime schemas.
- Dlubal RFEM was initialized once from the verified official source. The former `apps/backend/mcp-providers` tree has been deleted; never restore or consult it as an implementation, test, fixture, configuration or lock source.
- Keep all eight native RFEM tools and their full typed contracts. Omit RSTAB/RSECTION. Preserve applicable official technical names; use domain/responsibility names for additions, never product branding in technical identifiers.
- Managed startup consumes a bounded, exact anonymous-pipe envelope. The manually entered Dlubal key is passed as `api_key_value`, without a key name. User-approved official SDK value-only behavior may locate/read Dlubal `config.ini` and reverse-resolve its key name; do not patch or bypass that SDK behavior. Host/UI do not import credentials or write/delete/migrate INI. Never substitute an INI default, key environment variable or `.env` value for the required manual credential in managed mode.
- Never serialize secrets into files, arguments, environment, URLs, logs, errors, checkpoints or diagnostics. Bearer authentication and Dlubal credential are separate. Fail closed on missing credentials and untrusted/incompatible build identity.
- Keep script execution inside the Provider process with journal-before-dispatch and a cross-instance worker lock. Uncertain execution becomes unknown; never auto-replay.
- Signed skills are static UTF-8 instruction resources, not executable code or authority. They never alter tool permissions.
- Run package-local frozen lock checks, full pytest, Ruff and mypy before claiming completion; report real RFEM/native checks separately. Exact commands and unimplemented boundaries are in the architecture document.
