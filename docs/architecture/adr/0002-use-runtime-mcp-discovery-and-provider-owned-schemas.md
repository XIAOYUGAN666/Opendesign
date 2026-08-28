# ADR 0002: Use runtime MCP discovery and Provider-owned schemas

## Context

The set of enabled engineering connectors and visible tools can change while the desktop application and Agent Server are running. The Agent must use the tools actually exposed by each Provider, including their current names, input/output contracts, descriptions, and risk annotations.

Maintaining a second static tool catalog or schema in Desktop or Agent Server would drift from the Provider implementation. It would also bypass MCP's discovery semantics and make tool visibility appear to be a different source of truth from `tools/list`.

Current code already provides the needed ownership chain: Tauri writes validated loopback connections under `mcpServers`; Agent Server validates that configuration and uses `langchain-mcp-adapters` to discover tools; and the RFEM FastMCP Provider registers its own typed tool surface.

## Decision

Discover MCP tools at Agent runtime and keep the Provider as the schema authority.

- Tauri writes connection data only: a stable connector instance ID, supported loopback transport, and endpoint. It does not write tool manifests or input/output schemas.
- Agent Server reads the runtime MCP configuration, uses the official multi-server MCP adapter, and obtains the currently exposed tools from each Provider at runtime.
- Adapter-facing tool names are prefixed with the stable connector instance ID. Empty native names, malformed prefixes, and collisions with native or other Provider tools fail explicitly.
- The discovered registry is scoped to the Agent run and is refreshed before external execution where required. An unavailable Provider is reported as unavailable; its tools are not reconstructed from a cached private catalog.
- Each Provider owns tool names, descriptions, tags, annotations, and input/output contracts. FastMCP derives the protocol schema from Provider source declarations, including Python type annotations, `Annotated`/Pydantic fields and models, and docstrings or explicit descriptions adjacent to the tool.
- Desktop server-level visibility controls which tools the Provider exposes, while Agent Server approval controls whether a discovered call may execute. Visibility is not a duplicate schema registry or an approval decision.

This is a connector-contract decision, not a redefinition of the OpenDesign product around MCP or the current RFEM tool set. A future protocol can replace MCP only through a superseding decision that preserves a single schema owner and runtime truth.

## Consequences

Benefits:

- The Agent sees the Provider's current tool surface instead of a stale duplicated manifest.
- Schema, validation, documentation, and risk metadata change together in the Provider package.
- Multiple Provider instances can expose the same native tool name without losing connector identity.
- Tool availability follows real Provider visibility and connection state.

Costs:

- Discovery adds runtime I/O and can omit tools when a Provider is down or slow.
- Provider schema changes are immediately visible to new discovery and therefore require compatibility discipline and contract tests.
- Stable connector instance IDs and explicit collision handling become operational requirements.
- A run-scoped registry and approval checks add middleware complexity that must be tested across discovery, resume, and execution paths.

## Status

Accepted — 2026-08-28.
