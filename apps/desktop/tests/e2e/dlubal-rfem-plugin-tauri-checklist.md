# Dlubal RFEM native plugin acceptance

Last run: 2026-09-13

This checklist separates the completed self-contained Provider and Agent MCP evidence from the still-required native WebView and published-catalog evidence. It contains no credential, bearer, canonical installation path, model content, or user RFEM data.

## Candidate identity

- Artifact SHA-256: `574da922bf1cde35fd719db492d375dbc6e3d141c0c6b29b4aef691b9d4691f2`
- Provider build ID: `sha256:d0e33d8004242a10e8348fa3250ebaf5631470ed08a666be9e5b470aa882adae`
- Tool catalog digest: `sha256:083c48e74100c7508a34f64eb730953e4650a2f410bb8c13be6475468ef63a94`
- RFEM: `6.14.0013.249`
- Runtime: CPython `3.12.10` x86-64, FastMCP `4.0.3`, MCP `2.2.0`, `dlubal.api 2.14.13`
- Two independent frozen builds produced the same artifact digest.
- A local `publisher-v1` catalog signature was created with the repository-external release key; the production catalog remains empty until publication authorization.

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

- [ ] Unlock the Windows desktop and launch the current Tauri development build.
- [ ] Install the signed candidate through the real `/plugins` WebView, manually enter and save the Dlubal key, start the Provider, and attach it to Agent Server.
- [ ] Reject representative write/calculate/script approval cards and verify zero mutation; then approve them and verify the disposable-model postconditions.
- [ ] Verify disabled-tool behavior, busy graceful stop, force-stop uncertainty, Provider crash, Agent restart/reattachment, occupied-port reassignment and app-exit process-tree cleanup in the native app.
- [ ] Capture a test-scoped Windows file trace and confirm any Dlubal `config.ini` access belongs only to the unmodified SDK value lookup; confirm no Host/UI write or credential import.
- [ ] Present the tag, asset and catalog diff for final authorization; publish the fixed HTTPS GitHub Release only after approval.
- [ ] Rebuild from the published catalog and repeat native install/start/attach, eight-tool discovery, one read and one approved disposable mutation.

Until every item in the final section passes, the production catalog stays empty and the legacy Provider tree stays present.
