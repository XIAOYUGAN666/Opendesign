# Dlubal RFEM

Independent RFEM-only Provider package initialized from the verified official source described in [ORIGIN.md](ORIGIN.md). Its self-contained signed runtime, eight-tool MCP contract and exact RFEM `6.14.0013.249` path have passed Provider, Agent and native Tauri P1 acceptance.

The user approved the official SDK value-only path, including its internal INI reads/name lookup. The SDK is unmodified. `tests/test_sdk_credential_boundary.py` uses a test-owned INI to verify that explicit values are retained and the file is unchanged; a missing manual credential cannot fall back to INI. Native startup passes the manually entered value through the anonymous startup pipe and keeps it out of files, environment variables, process arguments, Agent state and diagnostics.

The package uses its own Python 3.12.10 environment and lock. The first artifact targets only RFEM `6.14.0013.249` with `dlubal.api==2.14.13`. No legacy Provider or global RFEM Python environment is used.

```powershell
uv sync --frozen --extra test --python 3.12.10
uv run --frozen --extra test python -m pytest -q
uv lock --check
```

Managed startup is reserved for Tauri's verified anonymous-pipe envelope. A user must enter the key manually in Desktop; this package does not import credentials. The published `0.1.0` artifact is installed and supervised by Tauri, while Agent discovers and calls the Provider through authenticated standard MCP. See the [Provider architecture](../docs/architecture.md) for boundaries and the validation matrix.
