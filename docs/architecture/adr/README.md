# Architecture Decision Records (ADR)

This directory records durable architecture decisions. An ADR explains why a boundary or integration rule exists; it does not replace the current architecture description or turn a current implementation detail into product positioning.

## Statuses

- `Proposed`: under review and not yet an adopted constraint.
- `Accepted`: adopted and expected to guide implementation until superseded.
- `Superseded`: replaced by a later ADR; the replacement must be linked.
- `Rejected`: considered and explicitly not adopted.

## Template

Every ADR uses these four sections:

```markdown
# ADR NNNN: Decision title

## Context

## Decision

## Consequences

## Status
```

Record both benefits and costs under `Consequences`. Once accepted, keep the decision record immutable except for status and replacement links. A changed decision receives a new ADR.

## Accepted decisions

- [ADR 0001: Separate Desktop, Agent, and Provider runtime boundaries](0001-separate-desktop-agent-and-provider-runtime-boundaries.md) — Accepted, 2026-08-28.
- [ADR 0002: Use runtime MCP discovery and Provider-owned schemas](0002-use-runtime-mcp-discovery-and-provider-owned-schemas.md) — Accepted, 2026-08-28.
