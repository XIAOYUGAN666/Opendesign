# Documentation Map

This page routes each question to its durable source. Current behavior is proven by code, configuration, and tests; roadmap outcomes and historical records never prove that a capability exists.

## Find the source for a question

| Question | Source of truth |
| --- | --- |
| What is the product, who is it for, and what is deliberately out of scope? | [`docs/product.md`](product.md) |
| What works now, at what maturity, and with which limitation? | [`docs/status.md`](status.md), backed by linked code/config/tests |
| How do current runtime units communicate and own state? | [`docs/architecture/overview.md`](architecture/overview.md) and the nearest module architecture |
| Why is a durable architecture boundary in place? | [`docs/architecture/adr/README.md`](architecture/adr/README.md) and the accepted ADRs |
| How do I install, run, verify, or troubleshoot the repository? | [`docs/development/setup.md`](development/setup.md), [`docs/development/testing.md`](development/testing.md), and [`docs/development/troubleshooting.md`](development/troubleshooting.md) |
| What outcome should be solved next? | [`docs/roadmap.md`](roadmap.md) |
| What notable user-visible change is not yet released? | [`docs/CHANGELOG.md`](CHANGELOG.md) |
| What did an old task or commit do? | Git history, not a permanent implementation diary |
| What rules apply before editing? | Root [`AGENTS.md`](../AGENTS.md), followed by the nearest scoped instructions |

## Permanent repository documents

| Area | Documents |
| --- | --- |
| Repository entry | [`README.md`](../README.md), [`AGENTS.md`](../AGENTS.md), [`docs/README.md`](README.md) |
| Product and delivery | [`docs/product.md`](product.md), [`docs/status.md`](status.md), [`docs/roadmap.md`](roadmap.md), [`docs/CHANGELOG.md`](CHANGELOG.md) |
| Current architecture | [`docs/architecture/overview.md`](architecture/overview.md) |
| Decisions | [`docs/architecture/adr/README.md`](architecture/adr/README.md), [`docs/architecture/adr/0001-separate-desktop-agent-and-provider-runtime-boundaries.md`](architecture/adr/0001-separate-desktop-agent-and-provider-runtime-boundaries.md), [`docs/architecture/adr/0002-use-runtime-mcp-discovery-and-provider-owned-schemas.md`](architecture/adr/0002-use-runtime-mcp-discovery-and-provider-owned-schemas.md) |
| Development | [`docs/development/setup.md`](development/setup.md), [`docs/development/testing.md`](development/testing.md), [`docs/development/troubleshooting.md`](development/troubleshooting.md) |

## Permanent module documents

| Module | Entry and architecture |
| --- | --- |
| Desktop Host | [`apps/desktop/docs/README.md`](../apps/desktop/docs/README.md), [`apps/desktop/docs/architecture.md`](../apps/desktop/docs/architecture.md), [`apps/desktop/docs/design-system.md`](../apps/desktop/docs/design-system.md) |
| Agent Server | [`apps/backend/agent-server/docs/README.md`](../apps/backend/agent-server/docs/README.md), [`apps/backend/agent-server/docs/architecture.md`](../apps/backend/agent-server/docs/architecture.md), [`apps/backend/agent-server/app/agent/params/README.md`](../apps/backend/agent-server/app/agent/params/README.md) |
| MCP Providers | [`apps/backend/mcp-providers/docs/README.md`](../apps/backend/mcp-providers/docs/README.md), [`apps/backend/mcp-providers/docs/architecture.md`](../apps/backend/mcp-providers/docs/architecture.md), [`apps/backend/mcp-providers/dlubal-rfem/README.md`](../apps/backend/mcp-providers/dlubal-rfem/README.md) |

Scoped editing rules live beside their modules: [`apps/desktop/AGENTS.md`](../apps/desktop/AGENTS.md), [`apps/backend/agent-server/AGENTS.md`](../apps/backend/agent-server/AGENTS.md), and [`apps/backend/mcp-providers/AGENTS.md`](../apps/backend/mcp-providers/AGENTS.md).

## Status language

Use only these labels for implementation maturity:

| Label | Use when |
| --- | --- |
| 已实现并接通 | Code exists, is in the current product path, and has executable verification. |
| 已实现但未接通 | Component code and tests exist, but the current user path does not use it. |
| 部分实现 | A meaningful part exists, with a material limitation still open. |
| 未实现 | No verifiable implementation exists. |

Do not use a roadmap item, proposed directory, or old design record as implementation evidence.

## Update triggers

| Change | Update the nearest source |
| --- | --- |
| Users, problems, value, principles, or product boundary change | Product; Roadmap when expected outcomes also change |
| Capability maturity or verification evidence changes | Status |
| Runtime responsibility, protocol, state ownership, or failure boundary changes | System/module Architecture; add an ADR only for a durable decision |
| Prerequisites, configuration, startup, validation, or repeatable diagnosis changes | Development guide and the owning module README |
| A notable user-visible behavior is added, changed, fixed, removed, or secured | Changelog |
| An internal refactor leaves boundaries, behavior, and operations unchanged | Usually no permanent document update |

## Documentation workflow

1. Classify the change as product, status, architecture, operation, decision, release, or internal implementation.
2. Verify current claims against the owning code, configuration, and tests.
3. Update only the nearest permanent source and its incoming navigation when needed.
4. Keep current facts separate from gaps and intended outcomes.
5. Run the documentation check from the repository root:

```powershell
pwsh -NoProfile -File scripts/check-docs.ps1
```

Git preserves history. Remove obsolete, duplicated, and completed task documents from the working tree instead of creating archive directories; retrieve them from Git when historical investigation is actually needed. Active task specifications and plans are temporary working records and are removed after their accepted decisions and operational facts have been incorporated into permanent sources.
