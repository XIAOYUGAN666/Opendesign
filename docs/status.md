Last verified: 2026-08-28

# Current Status

This page summarizes current capability maturity from repository code, configuration, and tests. It is navigation evidence, not a promise that an unverified environment or external engineering system is available.

## Status legend

| Status | Meaning |
| --- | --- |
| 已实现并接通 | Code exists, participates in the current product path, and has executable verification. |
| 已实现但未接通 | Component code and tests exist, but the current user path does not use it. |
| 部分实现 | Only part of the capability exists or a material boundary remains incomplete. |
| 未实现 | No verifiable implementation exists; only a gap or intended outcome is known. |

## Capability matrix

| Capability | Status | Current evidence | Concrete limitation |
| --- | --- | --- | --- |
| Desktop interaction | 已实现并接通 | [`chat-runtime-provider.tsx`](../apps/desktop/src/features/chat/components/chat-runtime-provider.tsx) creates the assistant stream runtime and thread adapter used by the current workbench. | The Agent Server must already be reachable, and the React path does not initiate local runtime lifecycle through Tauri. |
| Desktop/Tauri lifecycle | 已实现但未接通 | [`lib.rs`](../apps/desktop/src-tauri/src/lib.rs) registers Agent start and RFEM Provider install, start, stop, health, visibility, and log commands. | Current React source does not invoke those commands; Agent shutdown and application-exit cleanup are not a complete symmetric lifecycle. |
| Agent Runtime | 已实现并接通 | [`langgraph.json`](../apps/backend/agent-server/langgraph.json) exports the compiled `agent`, and [`test_agent_export.py`](../apps/backend/agent-server/tests/agent/test_agent_export.py) verifies its assembly. | Local use still requires a separately healthy server and configured model credentials; only one graph is exported. |
| Runtime Context/model selection | 已实现并接通 | [`schema.py`](../apps/backend/agent-server/app/agent/params/context_schema/schema.py) defines the strict per-run context, while [`model-selector.tsx`](../apps/desktop/src/components/assistant-ui/model-selector.tsx) submits supported model and reasoning choices. | The context is limited to the implemented fields and model catalog; both configured model-provider keys are currently required when the graph loads. |
| MCP discovery | 部分实现 | [`test_runtime_mcp_middleware.py`](../apps/backend/agent-server/tests/agent/test_runtime_mcp_middleware.py) verifies runtime discovery, connector identity, isolation, and execution routing. | Connections are limited to validated loopback HTTP/SSE entries; lifecycle UI is not connected, remote/authenticated MCP is rejected, and an unavailable declared endpoint remains unavailable at discovery time. |
| HITL | 已实现并接通 | [`test_approval_hitl_integration.py`](../apps/backend/agent-server/tests/agent/test_approval_hitl_integration.py) verifies batched interrupt/resume and the post-resume gate; [`tool-fallback.tsx`](../apps/desktop/src/components/assistant-ui/tool-fallback.tsx) submits the current Desktop approval response. | Current decisions are `approve` or `reject`; edit-in-place is not supported, and only policy-selected calls enter human review. |
| RFEM Provider | 已实现但未接通 | [`test_app.py`](../apps/backend/mcp-providers/dlubal-rfem/tests/test_app.py) verifies the FastMCP app and its three Provider-owned tool contracts. | It is the only Provider, the Desktop user flow does not manage it, its worker guardrails are not an OS sandbox, and automated tests do not prove a real RFEM result. |
| Windows packaging | 部分实现 | [`tauri.conf.json`](../apps/desktop/src-tauri/tauri.conf.json) defines the Desktop build input and currently sets `bundle.active` to `false`. | Production bundling, packaged Agent/Provider runtimes, installation, update, migration, and recovery flows are absent; current launch paths depend on the development workspace. |
| Real RFEM E2E | 未实现 | The current [`Provider test suite`](../apps/backend/mcp-providers/dlubal-rfem/tests/) exercises contracts and adapters without a live RFEM instance. | There is no repeatable evidence that a real user intent reaches RFEM, performs an approved operation, and verifies the resulting external state. |
| Business API | 未实现 | The current [`apps/backend` source tree](../apps/backend/) contains Agent Server and MCP Provider units but no business API implementation. | There is no business-data service, business database, authentication boundary, or business-task API; no implementation approach is assumed by this status. |

## Verification snapshot

The following is the 2026-08-28 audit baseline. It is evidence from that audit, not a diagnosis and not a substitute for rerunning the commands in [Testing](development/testing.md):

- Agent: `230 passed, 4 skipped`
- Provider: `129 passed`
- Desktop TS / 64-test / build pass
- cargo check pass
- full cargo test fails `mcp_command_tests` `0xc0000139 STATUS_ENTRYPOINT_NOT_FOUND`

The full Tauri suite is therefore not marked passing. The audit did not establish the cause of the test-binary startup failure.
