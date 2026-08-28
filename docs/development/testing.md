# Testing

Last verified: 2026-08-28

Run tests inside the deployable unit that owns their dependencies. The matrix below is the current canonical local verification set; it does not imply that a mocked Provider test is a real RFEM end-to-end run.

| Unit | Working directory | Expected scope | Command |
| --- | --- | --- | --- |
| Agent Server | `apps/backend/agent-server` | Graph export, runtime context, middleware, HITL, MCP adapter, and failure paths | `uv run python -m pytest -q` |
| RFEM Provider | `apps/backend/mcp-providers/dlubal-rfem` | FastMCP contracts, validation, lifecycle, and RFEM adapters with test dependencies | `uv run --extra test python -m pytest -q` |
| Desktop frontend | `apps/desktop` | TypeScript checking, Vitest behavior, and production Vite build | `npm run typecheck`; `npm test`; `npm run build` |
| Tauri host | `apps/desktop/src-tauri` | Rust compilation and local control-plane tests | `cargo check`; `cargo test` |

Use these working-directory-qualified commands:

```powershell
cd apps/backend/agent-server
uv run python -m pytest -q
```

```powershell
cd apps/backend/mcp-providers/dlubal-rfem
uv run --extra test python -m pytest -q
```

```powershell
cd apps/desktop
npm run typecheck
npm test
npm run build
```

```powershell
cd apps/desktop/src-tauri
cargo check
cargo test
```

## Verification snapshot

The following results are evidence from the 2026-08-28 repository audit, not an append-only implementation log. Re-run the matrix against the current code before making a present-tense claim about health.

| Unit and command | Snapshot result |
| --- | --- |
| Agent Server pytest | 230 passed, 4 skipped |
| RFEM Provider pytest | 129 passed |
| Desktop typecheck | Passed |
| Desktop tests | 25 files, 64 tests passed |
| Desktop build | Passed; Vite reported a large-chunk warning |
| Tauri check | Passed |
| Tauri tests | Not fully passed: `mcp_command_tests` exited with `0xc0000139 STATUS_ENTRYPOINT_NOT_FOUND` |

The Tauri result is an unresolved test-binary startup failure on the audited machine. It is not evidence that the full Rust test suite passes, and this documentation does not assign a root cause.
