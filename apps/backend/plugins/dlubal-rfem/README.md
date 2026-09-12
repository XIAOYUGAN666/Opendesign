# Dlubal RFEM

Independent RFEM-only Provider package initialized from the verified official source described in [ORIGIN.md](ORIGIN.md). The managed runtime and eight-tool business chain are under implementation; source inventory is not runtime acceptance.

The user approved the official SDK value-only path, including its internal INI reads/name lookup. The SDK is unmodified. `tests/test_sdk_credential_boundary.py` uses a test-owned INI to verify that explicit values are retained and the file is unchanged; a missing manual credential cannot fall back to INI. Managed startup/authentication is under verification; packaging, Host/Agent integration and real RFEM acceptance remain incomplete.

The package uses its own Python 3.12.10 environment and lock. The first artifact targets only RFEM `6.14.0013.249` with `dlubal.api==2.14.13`. No legacy Provider or global RFEM Python environment is used.

```powershell
uv sync --frozen --extra test --python 3.12.10
uv run --frozen --extra test python -m pytest -q
uv lock --check
```

Managed startup is reserved for Tauri's verified anonymous-pipe envelope. A user must enter the key manually in Desktop; this package does not import credentials. Installation, process supervision, signed artifacts and real RFEM acceptance remain separate gates. See the [Provider architecture](../docs/architecture.md) for boundaries and the full validation matrix.
