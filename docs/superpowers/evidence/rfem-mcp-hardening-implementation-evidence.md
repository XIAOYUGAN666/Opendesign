# RFEM MCP Hardening Implementation Evidence

## Scope

- Provider one-shot worker: code and automated contract verification completed.
- Tauri control token: code and focused unit/request verification completed.
- Windows process-tree cleanup: code compiles; runtime integration remains blocked on this machine.
- Agent Server boundary regression: automated verification completed.
- Real RFEM 6 E2E: blocked until a local RFEM/API credential environment is deliberately exercised.

## Safety wording

- The AST component is a validator/guardrail, not a complete sandbox.
- Timeout confirms the local worker exited; it does not claim RFEM transaction rollback or calculation cancellation.
- The first release does not impose worker CPU or memory quotas.
- A Windows Job Object limits the tracked provider process tree; it is not a complete malicious-code sandbox.

## Commands and results

| Timestamp (Asia/Shanghai) | Command | Exit | Result / blocker |
| --- | --- | --- | --- |
| 2026-07-14 | `apps/mcp-providers/dlubal-rfem: uv run --extra test python -W error::DeprecationWarning -m pytest tests/test_introspection.py -q` | 0 | 21 passed; no deprecation warnings. |
| 2026-07-14 | `apps/mcp-providers/dlubal-rfem: uv run --extra test python -m pytest -q` | 0 | 126 passed; no warnings. |
| 2026-07-14 | `apps/agent-server: uv run python -m pytest tests/agent/test_mcp.py tests/agent/test_runtime_mcp_config.py tests/agent/test_runtime_mcp_middleware.py -q` | 0 | 38 passed. Production `app/` and `.mcp.example.json` diff was empty. |
| 2026-07-14 | `apps/agent-server: uv run python -m pytest -q` | 0 | 141 passed. A preceding smoke run observed one non-reproduced cache timestamp failure; the single test then passed 10 consecutive runs before this full passing run. |
| 2026-07-14 | `apps/desktop-host: npm test` | 0 | 29 files / 84 tests passed. |
| 2026-07-14 | `apps/desktop-host: npm run build` | 0 | TypeScript and Vite production build passed; Vite reported its existing large-chunk warning. |
| 2026-07-14 | `apps/desktop-host/src-tauri: cargo test --test mcp_tool_visibility_tests` | 0 | 3 passed; confirms Bearer header on visibility request. |
| 2026-07-14 | `apps/desktop-host/src-tauri: cargo test --lib control_token_uses_32_bytes_and_is_unique_per_generation -- --nocapture` | 0 | 1 passed; confirms 32-byte token hex length, uniqueness and redacted debug output. |
| 2026-07-14 | `apps/desktop-host/src-tauri: cargo test --test rfem_runtime_tests` | 0 | 14 passed. |
| 2026-07-14 | `apps/desktop-host/src-tauri: cargo check` | 0 | Windows Job Object code path compiled. |
| 2026-07-14 | `apps/desktop-host/src-tauri: cargo test --test mcp_server_runtime_tests` | 1 | Blocked before assertions: test executable exits with `STATUS_ENTRYPOINT_NOT_FOUND` (`0xc0000139`). |
| 2026-07-14 | `apps/desktop-host/src-tauri: cargo test --test mcp_command_tests` | 1 | The same process-start failure occurs before assertions. Focused visibility, library, and RFEM runtime test binaries run. |
| 2026-07-14 | `./scripts/smoke-mainline-local.ps1` | 0 (misleading) | It printed the Agent timestamp failure and `mcp_command_tests` loader failure but continued and returned zero. Treat this run as diagnostic evidence, not a clean smoke pass. |

## Automated boundary scan

On 2026-07-14, a production-code scan found zero matches for all of the
following: provider `exec()` outside `worker.py`, provider global
`sys.stdout` replacement, legacy `bool(payload.get("enabled"))` visibility
parsing, and Agent Server references to the Desktop control token/Bearer
header.

## Remaining manual E2E evidence

- Start provider while RFEM is stopped; invoke `health_check` and `inspect_rfem_api`.
- Start/configure RFEM; verify `health_check.apiStatus == "connected"`.
- Run a read-only script and record orientation plus structured result.
- Observe worker cleanup and RFEM connection close.
- In a working Windows test environment, verify explicit stop and unexpected provider exit both remove descendants.
- Verify destructive script approve/reject through official Agent Server interrupt/resume.
