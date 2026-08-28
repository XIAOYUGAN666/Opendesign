# OpenDesign repository instructions

These instructions apply to the whole repository. A nearer `AGENTS.md` adds rules for its directory; when work crosses scopes, read and follow every applicable file.

## Product baseline

OpenDesign is a local-first agent workbench for engineering verticals. It turns engineering intent into reviewable, recoverable, and verifiable operations in authoritative engineering software. The product is not defined by one discipline, vendor, provider, or current framework choice. RFEM is the first validation vertical, not the permanent product boundary.

Use [Product](docs/product.md) for the stable product statement, principles, success signals, and non-goals. Do not infer product direction from an implementation detail, historical plan, or a single vertical.

## Fact sources

Use the narrowest authoritative source needed for the claim:

| Question | Fact source |
| --- | --- |
| Why does the product exist and what is out of scope? | [Product](docs/product.md) |
| What is implemented, connected, partial, or absent now? | [Current Status](docs/status.md) and its linked code, configuration, and tests |
| Which runtime units communicate, and who owns state? | [Current Architecture](docs/architecture/overview.md) and the nearest module architecture |
| How is the current repository installed and started? | [Development Setup](docs/development/setup.md) |
| Which commands verify each deployable unit? | [Testing](docs/development/testing.md) |
| Where is other maintained documentation? | [Documentation Index](docs/README.md) |

Current code, configuration, and freshly executed tests are evidence for implementation claims. Product and roadmap documents describe direction. ADRs record durable decisions. Specifications, plans, changelog entries, and archived material are background; they do not override current evidence or active architecture.

## Before changing code

1. Classify each affected responsibility as Desktop Frontend, Tauri Core, Agent Server, MCP Provider, or documentation/testing.
2. Read the nearest scoped `AGENTS.md`, the relevant current architecture page, and the source, configuration, and tests that own the behavior.
3. Identify the allowed communication protocol, authoritative state owner, error owner, and verification commands before designing the change.
4. Separate observed current behavior from desired behavior. If a target capability is absent, describe it as absent until implementation and verification exist.
5. Treat unrelated tracked or untracked worktree changes as user-owned. Do not overwrite, delete, stage, format, or commit them.

If a requested change requires a lasting exception to these boundaries, state the scope and cost before implementation and record the approved decision in the appropriate architecture documentation or ADR.

## Repository-wide boundaries

- Desktop Frontend owns user intent, UI composition, assistant presentation, and approval/resume submission. It communicates with Tauri through narrow typed and runtime-validated IPC and with the Agent Server through the supported LangGraph SDK/HTTP path. It does not execute models or tools, supervise processes, access engineering software directly, or copy authoritative Agent state.
- Tauri Core owns Windows/webview permissions and approved local Agent/Provider lifecycle, readiness, logs, control tokens, and validated MCP configuration writes. It does not own model reasoning, Agent orchestration, engineering workflows, or Provider tool schemas.
- Agent Server owns the LangGraph graph, model runs, runtime context, threads, checkpoints, middleware, tool selection, and interrupt/resume semantics. It discovers Provider capabilities through validated standard MCP configuration. It does not import Provider packages or install, start, stop, or supervise Provider processes.
- Each MCP Provider adapts one real engineering-software API and owns its typed tool contracts, validation, risk annotations, sessions, and external-software errors. A Provider does not own Agent orchestration, product data, user-interface state, or its Desktop-managed process lifecycle.
- Communicate across deployable units only through explicit Tauri IPC, LangGraph SDK/HTTP, or standard MCP contracts. Do not replace those contracts with cross-project imports, shared runtime state, duplicated schemas, or direct access to another unit's private files.
- State and errors remain with the layer that actually knows them. Preserve meaningful error categories and expose only safe boundary representations; do not flatten cross-layer failures into a generic product error or leak secrets, credentials, raw commands, environment values, or unnecessary local paths.
- `apps/backend` is an organizational directory, not a shared Python project. Agent Server and every Provider keep independent dependencies, locks, virtual environments, configuration, secrets, and tests. Do not create a repository-root Python environment or a shared backend runtime.
- Prefer official framework protocols and extension points over private compatibility layers. Structured contracts must come from their authoritative typed source rather than a hand-maintained duplicate reference.

## Scoped instructions

| Work area | Required local instructions | Local architecture |
| --- | --- | --- |
| Desktop Frontend or Tauri Core under `apps/desktop/**` | [Desktop instructions](apps/desktop/AGENTS.md) | [Desktop Architecture](apps/desktop/docs/architecture.md) |
| Agent Runtime under `apps/backend/agent-server/**` | [Agent Server instructions](apps/backend/agent-server/AGENTS.md) | [Agent Server Architecture](apps/backend/agent-server/docs/architecture.md) |
| Any Provider under `apps/backend/mcp-providers/**` | [MCP Provider instructions](apps/backend/mcp-providers/AGENTS.md) | [Provider Architecture](apps/backend/mcp-providers/docs/architecture.md) |

For a cross-scope change, follow every matching local instruction file and verify every affected owner. Local rules refine these repository boundaries; they do not transfer ownership between layers.

## Verification and completion

- Run the focused and full commands required by each applicable scoped instruction and [Testing](docs/development/testing.md). Report only commands actually executed and preserve failures or skipped external checks as explicit limitations.
- For documentation changes, run `pwsh -NoProfile -File scripts/check-docs.ps1` from the repository root and use `git diff --check` on the affected paths.
- Update maintained documentation in the same change when runtime boundaries, public contracts, setup, verification, or user-visible behavior changes. Do not create implementation diaries or append a document for every feature.
- Never present a target, roadmap item, planned directory, mock result, or successful tool invocation as current verified capability. Use the status vocabulary and evidence rules in [Current Status](docs/status.md).
- Before committing, inspect `git status --short` and the staged diff. Stage only intended files, preserve unrelated work, and do not claim completion until the relevant checks have run or their limitation is recorded.
