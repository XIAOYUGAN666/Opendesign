# Dlubal RFEM native plugin acceptance

Last run: 2026-09-14

This checklist separates completed self-contained Provider and Agent MCP evidence from native WebView evidence. It contains no credential, bearer, canonical installation path, model content, or user RFEM data.

## Candidate identity

- Artifact SHA-256: `574da922bf1cde35fd719db492d375dbc6e3d141c0c6b29b4aef691b9d4691f2`
- Provider build ID: `sha256:d0e33d8004242a10e8348fa3250ebaf5631470ed08a666be9e5b470aa882adae`
- Tool catalog digest: `sha256:083c48e74100c7508a34f64eb730953e4650a2f410bb8c13be6475468ef63a94`
- RFEM: `6.14.0013.249`
- Runtime: CPython `3.12.10` x86-64, FastMCP `4.0.3`, MCP `2.2.0`, `dlubal.api 2.14.13`
- Two independent frozen builds produced the same artifact digest.
- The `publisher-v1` production catalog signature and fixed HTTPS release asset were published after explicit authorization.

## Completed real RFEM evidence

- [x] Production detector identified the installed x86-64 RFEM build and valid Dlubal Authenticode publisher.
- [x] The exact self-contained artifact passed archive inventory, isolated import, runtime version, SBOM and tool-catalog verification.
- [x] `health_check`, `get_rfem_application_info`, `inspect_rfem_api`, `write_rfem_model`, `calculate_rfem_model`, `run_rfem_script`, `get_rfem_execution` and `read_rfem_results` passed in that order.
- [x] The write target was a uniquely named disposable model. Calculation returned success, script output contained its unique marker, journal lookup returned the same model identity, and result reading returned calculated status plus state/result hashes.
- [x] Every disposable model created during successful and diagnostic runs was closed without saving. Test-owned Provider processes and ports were stopped.
- [x] The real Agent `langchain.mcp.MCPAdapter` validated the complete signed catalog, exposed eight tools and executed a read plus a disposable mutation through `ExecutionGate`.
- [x] Provider `isError` became an error ToolMessage; closed transport became `connectorCallFailed`; drain blocked new calls; generation 2 rejected the generation 1 tool object and reattached successfully.
- [x] The live runs did not place the Dlubal key in files, environment variables, command arguments or process output.

## Native WebView and publication gate

- [x] The production catalog downloaded and installed the signed release through the real `/plugins` WebView. The manually entered key was saved through Windows Credential Manager; the Provider started, attached to Agent Server and exposed all eight tools.
- [x] A current approval card was shown for a real `health_check`, and `Once` dispatched exactly one tool call. After Windows was unlocked and RFEM was restarted as a single instance, the fixed native Provider diagnostic returned `Provider 连接验证通过`; the production package remained running, attached and discoverable with eight tools.
- [x] Rejecting representative write and calculate cards returned `PERMISSION_ACTION_DENIED`; the connector execution journal remained empty after the rejected write. The script rejection must be repeated because its run stopped at workspace-lease recovery before an approval card appeared.
- [x] An occupied preferred port failed with `portInUse`; native reassignment then started the Provider on another loopback port. Killing the owned Provider detached it, and killing/restarting Agent Server reattached the same live Provider generation.
- [x] Gracefully stopping the Provider and closing the app left no owned Provider, Agent Server, API Server, Next development server or MCP bridge listener. No clean-user or clean-VM reinstall/start is required for this acceptance run by explicit user direction; it is recorded as skipped rather than passed.
- [x] The authorized fixed HTTPS GitHub Release and bundled production catalog are published with the candidate digests above.
- [x] The installed package had exactly one private-Python Provider worker and one loopback listener after restart.
- [x] An elevated Procmon capture covered the unlocked Provider diagnostic. A separate sentinel scan read 19,142 files and 3,120,364,330 bytes across the trace and app-private state and found zero copies of the 51-byte Credential Manager value; 31 concurrently locked files were unreadable.
- [ ] Repeat script rejection; approve disposable write/calculate/script calls and verify their RFEM postconditions and no-save cleanup. The fresh unlocked attempt reached the current approval card, but resume failed before tool execution with `SANDBOX_SESSION_LOST` after the E2B connect endpoint closed the connection. This is an Agent Workspace-execution blocker, not RFEM success evidence.
- [ ] Verify disabled-tool/current-run behavior, busy graceful stop, explicit force-stop uncertainty and native durable journal restart/unknown/no-replay behavior. The single-worker/listener portion is complete above.
- [ ] Repeat the Windows trace with a process-scoped capture filter so the observed system-wide `config.ini` strings can be attributed. The completed unfiltered trace and zero-secret sentinel scan do not prove that ownership boundary by themselves.
- [ ] Repeat the final production-catalog start/attach/eight-tool discovery, one read and one approved disposable mutation after the unlocked RFEM checks.

The production release is published, but P1 remains partially verified until the approval resume blocker and remaining native items pass. The clean-user/VM reinstall/start remains explicitly skipped. P2 and P3 remain outside this task.
