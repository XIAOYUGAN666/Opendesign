# OpenDesign Documentation Governance Rebuild Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace OpenDesign's stale, implementation-diary-heavy documentation with a concise evidence-backed system that separates product intent, current state, architecture, operations, decisions, and roadmap.

**Architecture:** Treat code, configuration, and tests as implementation evidence; maintain small hand-written documents for intent, explanation, operations, and decisions. Add a dependency-free PowerShell governance check, split Codex instructions by repository scope, and make Graphify output an ignored reproducible cache.

**Tech Stack:** Markdown, PowerShell 7, Git, existing npm/Vitest/Vite, uv/pytest, Cargo, Graphify.

**Spec:** `docs/superpowers/specs/2026-08-28-documentation-governance-redesign-design.md`

## Global Constraints

- Product baseline: OpenDesign is a general intelligent-agent workbench for engineering vertical domains; structural engineering and RFEM are the first validation domain, not the permanent product boundary.
- React, Tauri, LangGraph, LangChain, Deep Agents, FastMCP, and RFEM are implementation choices or validation assets, not the product definition.
- Current-state claims must be supported by code, configuration, or executable tests.
- Use only these capability states: `已实现并接通`, `已实现但未接通`, `部分实现`, `未实现`.
- Do not modify Desktop, Tauri, Agent Server, or Provider product behavior, dependencies, protocols, secrets, or test expectations.
- Do not create `apps/backend/api-server`; describe it only as absent when that fact is relevant.
- Do not create an archive for deleted documents. Git is the history store.
- Preserve all user changes that predate execution. Execution should begin in an isolated worktree created with `superpowers:using-git-worktrees`.
- Use `apply_patch` for source-controlled text edits. Bulk removal of explicitly approved tracked documents may use `git rm` after absolute target validation.
- Every commit must contain only the files listed by its task.
- Root `AGENTS.md` plus any one scoped `AGENTS.md` must remain below 32 KiB; target a maximum of 24 KiB per chain to retain headroom.
- `graphify-out` must have no tracked files after migration. Local regenerated output remains ignored.
- Do not claim the full Tauri test suite is green while `mcp_command_tests` exits with `0xc0000139 STATUS_ENTRYPOINT_NOT_FOUND`.

This remains one coordinated plan because the target files share one required-document registry, one link graph, one instruction hierarchy, and one final cleanup gate. Splitting execution into independent plans would allow conflicting partial truth systems to coexist.

## File Responsibility Map

### Create

- `README.md`: public project value, maturity, minimal start, and navigation.
- `docs/product.md`: stable product intent and non-goals.
- `docs/status.md`: evidence-linked current capability snapshot.
- `docs/roadmap.md`: Now/Next/Later outcomes and completion evidence.
- `docs/architecture/overview.md`: current C4-level system structure and flows.
- `docs/architecture/adr/0001-separate-desktop-agent-and-provider-runtime-boundaries.md`: runtime separation decision.
- `docs/architecture/adr/0002-use-runtime-mcp-discovery-and-provider-owned-schemas.md`: MCP discovery and schema ownership decision.
- `docs/development/setup.md`: prerequisites, environment setup, and startup.
- `docs/development/testing.md`: current verification matrix and commands.
- `docs/development/troubleshooting.md`: repeatable current diagnostics.
- `apps/desktop/AGENTS.md`: Desktop Frontend and Tauri-specific rules.
- `apps/desktop/docs/architecture.md`: current Desktop/Tauri implementation.
- `apps/desktop/docs/design-system.md`: code-backed visual rules.
- `apps/backend/agent-server/AGENTS.md`: Agent Server-specific rules.
- `apps/backend/mcp-providers/AGENTS.md`: Provider-specific rules.
- `.graphifyignore`: Graphify-only corpus exclusions.
- `scripts/check-docs.ps1`: repository documentation gate.
- `scripts/tests/check-docs.ps1`: dependency-free checker regression harness.

### Rewrite in place

- `AGENTS.md`
- `docs/README.md`
- `docs/CHANGELOG.md`
- `docs/architecture/adr/README.md`
- `apps/desktop/docs/README.md`
- `apps/backend/agent-server/docs/README.md`
- `apps/backend/agent-server/docs/architecture.md`
- `apps/backend/agent-server/app/agent/params/README.md`
- `apps/backend/mcp-providers/docs/README.md`
- `apps/backend/mcp-providers/docs/architecture.md`
- `apps/backend/mcp-providers/dlubal-rfem/README.md`

### Modify

- `.gitignore`: ignore `graphify-out/`.
- `scripts/smoke-mainline-local.ps1`: invoke the documentation gate before product suites.

### Remove after replacement

- `docs/PRODUCT_POSITIONING.md`
- `docs/architecture/README.md`
- `docs/architecture/agent-harness-contract.md`
- `docs/architecture/current-architecture.md`
- `docs/architecture/windows-desktop-agent-core-loop.md`
- `docs/development/DEVELOPMENT_TESTING.md`
- `docs/development/python-environments.md`
- `apps/desktop/docs/frontend-architecture-and-dependency-boundaries.md`
- `apps/desktop/docs/visual-design-system-and-asset-reuse.md`
- `docs/_archive/`
- `docs/templates/`
- Historical files under `docs/superpowers/specs/` and `docs/superpowers/plans/`.
- The active Spec and this Plan only after all implementation and verification tasks finish.

---

### Task 1: Add a dependency-free documentation governance gate

**Files:**
- Create: `scripts/check-docs.ps1`
- Create: `scripts/tests/check-docs.ps1`

**Interfaces:**
- Produces CLI: `pwsh -NoProfile -File scripts/check-docs.ps1 [-RepositoryRoot <absolute-or-relative-path>]`
- Success contract: print `Documentation checks passed.` and exit `0`.
- Failure contract: print one `ERROR: ...` line per violation and exit `1`.
- Produces regression command: `pwsh -NoProfile -File scripts/tests/check-docs.ps1`.

- [ ] **Step 1: Write the checker regression harness before the checker exists**

Create a plain PowerShell test harness with these helpers and cases:

```powershell
$ErrorActionPreference = "Stop"

$repositoryRoot = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$checker = Join-Path $repositoryRoot "scripts\check-docs.ps1"
$temporaryRoots = [System.Collections.Generic.List[string]]::new()

function Assert-Equal {
  param([object] $Actual, [object] $Expected, [string] $Message)
  if ($Actual -ne $Expected) {
    throw "$Message Expected '$Expected', got '$Actual'."
  }
}

function Invoke-Checker {
  param([string] $FixtureRoot)
  $output = & pwsh -NoProfile -File $checker -RepositoryRoot $FixtureRoot 2>&1 | Out-String
  [pscustomobject]@{ ExitCode = $LASTEXITCODE; Output = $output }
}
```

`New-ValidFixture` must create every path in the required-document list from Step 3, write all four status labels into `docs/status.md`, write portable links for every permanent document into `docs/README.md`, initialize Git, and return the absolute fixture path. Use a GUID-named directory below `[System.IO.Path]::GetTempPath()` and record it in `$temporaryRoots`.

Run these isolated cases, recreating the fixture each time:

1. Valid fixture exits `0` and prints `Documentation checks passed.`.
2. A link to `missing.md` exits `1` and prints `broken local link`.
3. A `file:///D:/private/doc.md` link exits `1` and prints `non-portable local path`.
4. Force-adding `graphify-out/graph.json` exits `1` and prints `tracked graphify output`.
5. Writing 33,000 ASCII bytes to root `AGENTS.md` exits `1` and prints `AGENTS instruction chain`.
6. Creating `docs/_archive/README.md` exits `1` and prints `forbidden documentation directory`.
7. Removing `docs/product.md` exits `1` and prints `required document missing`.
8. Writing 301 content lines to a permanent document still exits `0` but prints `WARNING: review long document`.
9. Creating `docs/unregistered.md` exits `1` and prints `unregistered permanent document`.

Use `try/finally` to remove only the GUID directories recorded in `$temporaryRoots`. Resolve each directory and verify it starts with `[System.IO.Path]::GetTempPath()` before `Remove-Item -Recurse -Force -LiteralPath`.

- [ ] **Step 2: Run the harness and verify it fails because the checker is absent**

Run:

```powershell
pwsh -NoProfile -File scripts/tests/check-docs.ps1
```

Expected: non-zero exit with a message that `scripts/check-docs.ps1` cannot be found.

- [ ] **Step 3: Implement the checker with the exact required document registry**

Start `scripts/check-docs.ps1` with:

```powershell
param(
  [Parameter()]
  [string] $RepositoryRoot = (Split-Path -Parent $PSScriptRoot)
)

$ErrorActionPreference = "Stop"
$root = [System.IO.Path]::GetFullPath($RepositoryRoot)
$violations = [System.Collections.Generic.List[string]]::new()

$requiredDocuments = @(
  "README.md",
  "AGENTS.md",
  "docs/README.md",
  "docs/product.md",
  "docs/status.md",
  "docs/roadmap.md",
  "docs/CHANGELOG.md",
  "docs/architecture/overview.md",
  "docs/architecture/adr/README.md",
  "docs/architecture/adr/0001-separate-desktop-agent-and-provider-runtime-boundaries.md",
  "docs/architecture/adr/0002-use-runtime-mcp-discovery-and-provider-owned-schemas.md",
  "docs/development/setup.md",
  "docs/development/testing.md",
  "docs/development/troubleshooting.md",
  "apps/desktop/AGENTS.md",
  "apps/desktop/docs/README.md",
  "apps/desktop/docs/architecture.md",
  "apps/desktop/docs/design-system.md",
  "apps/backend/agent-server/AGENTS.md",
  "apps/backend/agent-server/docs/README.md",
  "apps/backend/agent-server/docs/architecture.md",
  "apps/backend/agent-server/app/agent/params/README.md",
  "apps/backend/mcp-providers/AGENTS.md",
  "apps/backend/mcp-providers/docs/README.md",
  "apps/backend/mcp-providers/docs/architecture.md",
  "apps/backend/mcp-providers/dlubal-rfem/README.md"
)
```

Implement these checks without third-party modules:

- Every registry path exists as a file.
- Every Markdown file below `docs` (except `docs/superpowers`), the three governed module `docs` directories, and the explicitly governed near-code README locations appears in the registry; any extra file produces `unregistered permanent document`.
- `docs/_archive` and `docs/templates` do not exist.
- Markdown link targets are parsed from the registry files, URL fragments are stripped, `http`, `https`, `mailto`, and anchor-only links are skipped, and every remaining target resolves within `$root` to an existing path.
- `file:///`, drive-letter links, and links into a user profile produce `non-portable local path`.
- `apps/desktop-host` and `apps/agent-server` in permanent documents produce `obsolete repository path`.
- `docs/README.md` text names every registered permanent document except scoped `AGENTS.md`; root `AGENTS.md` must name each scoped `AGENTS.md`.
- `docs/status.md` contains all four approved status labels.
- For each scoped AGENTS file, UTF-8 byte count of root `AGENTS.md` plus scoped file is less than `32768`.
- If `$root/.git` exists, `git -C $root ls-files -- graphify-out` must return no paths.
- A permanent document longer than 300 lines prints `WARNING: review long document: <path> (<count> lines)` without adding a violation.
- Tracked Markdown below `docs/superpowers` prints an activity reminder without failing while the task is in progress.

Finish with:

```powershell
if ($violations.Count -gt 0) {
  $violations | Sort-Object -Unique | ForEach-Object {
    [Console]::Error.WriteLine("ERROR: $_")
  }
  exit 1
}

Write-Host "Documentation checks passed."
exit 0
```

- [ ] **Step 4: Run the regression harness and verify all cases pass**

Run:

```powershell
pwsh -NoProfile -File scripts/tests/check-docs.ps1
```

Expected: exit `0` and a final summary naming nine passed cases.

- [ ] **Step 5: Run the checker against the current repository as a migration red test**

Run:

```powershell
pwsh -NoProfile -File scripts/check-docs.ps1
```

Expected: exit `1`, primarily because target documents and scoped AGENTS files do not yet exist, forbidden legacy directories remain, and Graphify output is tracked. Save the output for comparison; do not weaken checks to make this run pass.

- [ ] **Step 6: Commit the checker and its regression harness**

```powershell
git add -- scripts/check-docs.ps1 scripts/tests/check-docs.ps1
git commit -m "test: add documentation governance checks"
```

### Task 2: Rebuild current architecture and durable decisions

**Files:**
- Create: `docs/architecture/overview.md`
- Rewrite: `docs/architecture/adr/README.md`
- Create: `docs/architecture/adr/0001-separate-desktop-agent-and-provider-runtime-boundaries.md`
- Create: `docs/architecture/adr/0002-use-runtime-mcp-discovery-and-provider-owned-schemas.md`

**Interfaces:**
- Consumes evidence from current Desktop, Agent Server, Provider code and tests.
- Produces the current architecture source linked by root and module documents.

- [ ] **Step 1: Reconfirm architecture evidence before writing**

Run:

```powershell
rg -n "invoke_handler|start_agent_server|write_mcp|mcpServers" apps/desktop/src-tauri/src
rg -n "create_deep_agent|AgentRuntimeContext|runtime_mcp" apps/backend/agent-server/app
rg -n "FastMCP|TOOL_DEFINITIONS|run_rfem_script|inspect_rfem_api" apps/backend/mcp-providers/dlubal-rfem/dlubal_rfem_mcp
```

Expected: evidence for Tauri command registration/config writing, the compiled Deep Agent and runtime MCP middleware, and Provider-owned FastMCP tools.

- [ ] **Step 2: Write `docs/architecture/overview.md`**

Use these sections and no additional feature diary:

```markdown
# Current Architecture

Last verified: 2026-08-28

## System context
## Runtime containers
## Responsibility and state ownership
## Allowed communication paths
## Current core flow
## Current integration gaps
## Module details
```

The document must state that the frontend currently connects directly to Agent Server, Tauri owns local process/config concerns, Agent Server owns LangGraph run/checkpoint/HITL concerns, and Provider owns engineering-software adaptation and tool schema. Include one Mermaid container/flow diagram. Show `api-server` only in the gap section as absent; do not draw it as a current container.

- [ ] **Step 3: Rewrite ADR guidance and create two ADRs**

`docs/architecture/adr/README.md` must define statuses `Proposed`, `Accepted`, `Superseded`, and `Rejected`, include the four-section template `Context`, `Decision`, `Consequences`, `Status`, and link both accepted ADRs.

ADR 0001 must record process/protocol separation between Desktop/Tauri, Agent Server, and Providers. ADR 0002 must record runtime MCP discovery and Provider-owned schema derived from type annotations, Pydantic, and docstrings. Each ADR must state benefits and costs; neither may redefine the product around the current stack.

- [ ] **Step 4: Validate architecture wording and links**

Run:

```powershell
rg -n "api-server.*(已实现|current container)|Desktop Host 不写入|apps/desktop-host|apps/agent-server" docs/architecture/overview.md docs/architecture/adr
git diff --check -- docs/architecture
```

Expected: the first command has no matches; `git diff --check` exits `0`.

- [ ] **Step 5: Commit architecture and decisions**

```powershell
git add -- docs/architecture/overview.md docs/architecture/adr/README.md docs/architecture/adr/0001-separate-desktop-agent-and-provider-runtime-boundaries.md docs/architecture/adr/0002-use-runtime-mcp-discovery-and-provider-owned-schemas.md
git commit -m "docs: document current system architecture"
```

### Task 3: Replace the development diary with executable guides

**Files:**
- Create: `docs/development/setup.md`
- Create: `docs/development/testing.md`
- Create: `docs/development/troubleshooting.md`

**Interfaces:**
- Consumes current manifests and scripts.
- Produces the operational source used by root and module README files.

- [ ] **Step 1: Verify every command source**

Read:

```powershell
Get-Content scripts/sync-python-environments.ps1
Get-Content scripts/smoke-mainline-local.ps1
Get-Content apps/desktop/package.json
Get-Content apps/backend/agent-server/pyproject.toml
Get-Content apps/backend/agent-server/langgraph.json
Get-Content apps/backend/mcp-providers/dlubal-rfem/pyproject.toml
```

Record that `sync-python-environments.ps1` installs the Dlubal schema unless its skip switch is used, `npm run tauri dev` does not currently invoke the custom Agent Server start command from React, and each Python unit owns its own environment.

- [ ] **Step 2: Write `setup.md`**

Begin with `Last verified: 2026-08-28`. Use sections `Prerequisites`, `Repository setup`, `Agent Server`, `RFEM Provider`, `Desktop`, and `What is not automatic`. Include working-directory-qualified commands. State Python 3.12.10 as repository policy while noting the Agent manifest currently accepts `>=3.11` as a tracked mismatch. Do not claim that Tauri dev automatically starts Agent Server.

- [ ] **Step 3: Write `testing.md`**

Begin with `Last verified: 2026-08-28`. Include one matrix with unit, command, expected scope, and command. Required commands:

```powershell
cd apps/backend/agent-server
uv run python -m pytest -q

cd apps/backend/mcp-providers/dlubal-rfem
uv run --extra test python -m pytest -q

cd apps/desktop
npm run typecheck
npm test
npm run build

cd apps/desktop/src-tauri
cargo check
cargo test
```

Document the 2026-08-28 audit snapshot once, including the Tauri failure, and explain that counts are evidence for that snapshot rather than an append-only log.

- [ ] **Step 4: Write `troubleshooting.md`**

Begin with `Last verified: 2026-08-28`. Include only repeatable diagnostics for:

- Agent Server not running when Desktop starts.
- Missing per-project `.venv` or unsynchronized uv environment.
- RFEM Provider port/config mismatch.
- Missing local Dlubal schema installation.
- Tauri `0xc0000139 STATUS_ENTRYPOINT_NOT_FOUND` test failure, explicitly labeled unresolved and not diagnosed by this documentation task.

Each entry must have `Symptom`, `Check`, and `Next action`; do not invent a root cause.

- [ ] **Step 5: Validate command and history hygiene**

Run:

```powershell
rg -n "每次提交|追加测试|自动启动 Agent Server|apps/desktop-host|apps/agent-server" docs/development/setup.md docs/development/testing.md docs/development/troubleshooting.md
git diff --check -- docs/development
```

Expected: no stale claims and no whitespace errors.

- [ ] **Step 6: Commit development guides**

```powershell
git add -- docs/development/setup.md docs/development/testing.md docs/development/troubleshooting.md
git commit -m "docs: rebuild development guides"
```

### Task 4: Align Desktop documentation and scoped instructions

**Files:**
- Rewrite: `apps/desktop/docs/README.md`
- Create: `apps/desktop/docs/architecture.md`
- Create: `apps/desktop/docs/design-system.md`
- Create: `apps/desktop/AGENTS.md`

**Interfaces:**
- Consumes current React/Vite, assistant-ui, and Tauri source.
- Produces the Desktop module entry and local coding rules.

- [ ] **Step 1: Reconfirm Desktop evidence**

Run:

```powershell
rg -n "useStreamRuntime|AgentServerThreadListAdapter|resume\(" apps/desktop/src
rg -n "invoke\(" apps/desktop/src
rg -n "generate_handler|start_agent_server|start_mcp_server|write_mcp" apps/desktop/src-tauri/src
```

Expected: frontend LangGraph/assistant-ui integration is present, custom Tauri invocation is absent from React, and Tauri control commands/config writing are present.

- [ ] **Step 2: Rewrite the Desktop README**

Begin with `Last verified: 2026-08-28`. Use sections `Responsibility`, `Current entry points`, `Run`, `Verify`, `Current limitations`, and `Further reading`. Link the new Architecture and Design System files plus root Setup and Testing. State that settings/plugin UI is incomplete and the frontend does not yet drive the Tauri process control plane.

- [ ] **Step 3: Write Desktop Architecture**

Cover frontend composition, assistant-ui runtime/thread adapter, direct LangGraph connection, Tauri composition root, thin commands, local process registry/config writing, and current packaging gaps. Do not present unused `tool_manifest.rs`, `permission_policy.rs`, or `secret_store.rs` as active security capabilities.

- [ ] **Step 4: Write the code-backed Design System**

Derive claims from theme provider/store, component source, Tailwind/CSS tokens, and Storybook files. Remove time-sensitive Figma state, external asset promises, and nonexistent directory claims. Separate enforced tokens from visual recommendations.

- [ ] **Step 5: Write `apps/desktop/AGENTS.md`**

Keep only local rules: frontend/Tauri responsibility boundary, dependency direction, state ownership, IPC validation, safe error mapping, and commands to verify Desktop changes. Link rather than duplicate the Desktop Architecture.

- [ ] **Step 6: Verify Desktop behavior and document integrity**

Run:

```powershell
Push-Location apps/desktop
npm run typecheck
npm test
Pop-Location
git diff --check -- apps/desktop/AGENTS.md apps/desktop/docs
```

Expected: TypeScript and 64-test baseline pass; documentation diff check passes.

- [ ] **Step 7: Commit Desktop documentation**

```powershell
git add -- apps/desktop/AGENTS.md apps/desktop/docs/README.md apps/desktop/docs/architecture.md apps/desktop/docs/design-system.md
git commit -m "docs: align desktop documentation"
```

### Task 5: Align Agent Server documentation and scoped instructions

**Files:**
- Rewrite: `apps/backend/agent-server/docs/README.md`
- Rewrite: `apps/backend/agent-server/docs/architecture.md`
- Rewrite: `apps/backend/agent-server/app/agent/params/README.md`
- Create: `apps/backend/agent-server/AGENTS.md`

**Interfaces:**
- Consumes current `langgraph.json`, settings, compiled graph, parameter adapters, tests, skill, and memory.
- Produces the Agent Runtime module source and local coding rules.

- [ ] **Step 1: Reconfirm Agent Server contracts**

Run:

```powershell
rg -n "create_deep_agent|ACTIVE_CREATE_DEEP_AGENT_PARAMS|AgentRuntimeContext" apps/backend/agent-server/app
rg -n "mcpServers|http|sse|command|headers|auth" apps/backend/agent-server/app/agent/params/middleware/runtime_mcp_config.py
rg -n "approve|reject|edit" apps/backend/agent-server/app/agent/params/middleware/approval apps/backend/agent-server/tests/agent
```

Expected: one compiled agent, the actual active parameter/context contract, restricted runtime MCP config, and approve/reject semantics.

- [ ] **Step 2: Rewrite the Agent Server README**

Begin with `Last verified: 2026-08-28`. Use sections `Responsibility`, `Run`, `Configuration`, `Verify`, `Current resources`, and `Further reading`. Name only existing graph/config files, one RFEM skill, and the current memory resource. Do not name nonexistent `skills/agent`, title graph, or standalone eval runner.

- [ ] **Step 3: Rewrite Agent Architecture**

Describe module-load graph assembly, official parameter adapters, runtime-owned checkpointer/store, model selection, optional Tavily web search, loopback MCP discovery, knowledge-graph subagent, and batch approve/reject HITL. Keep exact Runtime Context fields synchronized with `context_schema` source.

- [ ] **Step 4: Rewrite the params README**

Explain that `params/` adapts official `create_deep_agent` parameters and is not a product workflow router. List active, defaulted, and runtime-owned parameter groups using `coverage.py` as the source. Link exact tests for boundaries and export.

- [ ] **Step 5: Write `apps/backend/agent-server/AGENTS.md`**

Keep rules for LangGraph state ownership, official extension points, runtime MCP restrictions, no Provider process management, per-project environment, and Agent test commands. Do not prescribe an unimplemented business API.

- [ ] **Step 6: Run Agent Server verification**

Run:

```powershell
Push-Location apps/backend/agent-server
uv run python -m pytest -q
Pop-Location
git diff --check -- apps/backend/agent-server/AGENTS.md apps/backend/agent-server/docs apps/backend/agent-server/app/agent/params/README.md
```

Expected: `230 passed, 4 skipped` unless the code baseline has legitimately changed; investigate any difference before changing documentation.

- [ ] **Step 7: Commit Agent Server documentation**

```powershell
git add -- apps/backend/agent-server/AGENTS.md apps/backend/agent-server/docs/README.md apps/backend/agent-server/docs/architecture.md apps/backend/agent-server/app/agent/params/README.md
git commit -m "docs: align agent server documentation"
```

### Task 6: Align MCP Provider documentation and scoped instructions

**Files:**
- Rewrite: `apps/backend/mcp-providers/docs/README.md`
- Rewrite: `apps/backend/mcp-providers/docs/architecture.md`
- Rewrite: `apps/backend/mcp-providers/dlubal-rfem/README.md`
- Create: `apps/backend/mcp-providers/AGENTS.md`

**Interfaces:**
- Consumes current FastMCP server, tools, session, lifecycle, worker, visibility route, and tests.
- Produces Provider-wide and RFEM-specific guidance.

- [ ] **Step 1: Reconfirm Provider contracts**

Run:

```powershell
rg -n "TOOL_DEFINITIONS|FastMCP|custom_route|visibility|deadline|stdout|stderr" apps/backend/mcp-providers/dlubal-rfem/dlubal_rfem_mcp
rg -n "TOOL_NAMES|readOnlyHint|destructiveHint|visible_tools" apps/backend/mcp-providers/dlubal-rfem/tests
rg -n "write_mcp|mcp.json" apps/desktop/src-tauri/src/services
```

Expected: three tools, Provider-owned annotations/schema, visibility endpoint, bounded worker behavior, and Tauri-owned config writing.

- [ ] **Step 2: Rewrite the Provider collection README**

Begin with `Last verified: 2026-08-28`. Explain independent Provider packages, per-package environments, how to add a Provider without static Agent tool lists, and verification routing. State that only `dlubal-rfem` currently exists.

- [ ] **Step 3: Rewrite Provider Architecture**

Describe FastMCP composition, schema derivation, lifecycle/session/worker separation, Desktop lifecycle ownership, Agent runtime discovery, visibility control, and error ownership. Correct the old claim that Desktop does not write Agent MCP config.

- [ ] **Step 4: Rewrite the RFEM README**

Begin with `Last verified: 2026-08-28`. Document prerequisites, environment/config, start command, exactly three tools, when to inspect before script execution, visibility behavior, validation commands, and limitations. Explicitly state that AST/input checks and a private worker are guardrails, not an OS sandbox; there is no real RFEM E2E in the automated suite.

- [ ] **Step 5: Write `apps/backend/mcp-providers/AGENTS.md`**

Keep local rules for independent packages, Provider-owned typed schema, no Agent orchestration/business data, genuine external-software errors, lifecycle boundaries, and per-provider tests.

- [ ] **Step 6: Run Provider verification**

Run:

```powershell
Push-Location apps/backend/mcp-providers/dlubal-rfem
uv run --extra test python -m pytest -q
Pop-Location
git diff --check -- apps/backend/mcp-providers/AGENTS.md apps/backend/mcp-providers/docs apps/backend/mcp-providers/dlubal-rfem/README.md
```

Expected: `129 passed` unless the code baseline has legitimately changed.

- [ ] **Step 7: Commit Provider documentation**

```powershell
git add -- apps/backend/mcp-providers/AGENTS.md apps/backend/mcp-providers/docs/README.md apps/backend/mcp-providers/docs/architecture.md apps/backend/mcp-providers/dlubal-rfem/README.md
git commit -m "docs: align MCP provider documentation"
```

### Task 7: Build product, status, roadmap, changelog, and repository entry points

**Files:**
- Create: `README.md`
- Rewrite: `docs/README.md`
- Create: `docs/product.md`
- Create: `docs/status.md`
- Create: `docs/roadmap.md`
- Rewrite: `docs/CHANGELOG.md`

**Interfaces:**
- Consumes all target architecture, development, and module documents from Tasks 2–6.
- Produces the primary human and agent navigation system.

- [ ] **Step 1: Write the technology-neutral Product document**

Use sections `Product statement`, `Who it serves`, `Problems`, `Value`, `Principles`, `Non-goals`, `Vertical-domain validation`, and `Success signals`. Include the approved product sentence verbatim. Keep all framework, directory, provider-tool, and version details out of this file.

- [ ] **Step 2: Write the evidence-backed Status document**

Start with `Last verified: 2026-08-28` and a four-state legend. Include capability rows for Desktop interaction, Desktop/Tauri lifecycle, Agent Runtime, Runtime Context/model selection, MCP discovery, HITL, RFEM Provider, packaging, real RFEM E2E, and business API. Each row must link a current code/config/test path and state a concrete limitation.

Include the audit verification snapshot exactly as recorded in the Spec. Mark the full Tauri suite as not passing; do not convert an environment-loading failure into a diagnosed code defect.

- [ ] **Step 3: Write outcome-based Roadmap**

Use only:

- `Now`: connect and harden the Desktop-managed local runtime; make the RFEM reference vertical verifiable end to end; restore a trustworthy complete verification gate.
- `Next`: prove domain generality with a second engineering vertical; remove development-workspace coupling from Windows distribution; introduce durable engineering context only after its data boundary is specified.
- `Later`: broaden engineering-domain coverage and collaboration/deployment options based on validated needs.

For every item include `Gap` and `Evidence of completion`. Do not prescribe `api-server`, a database stack, UI screens, or implementation task lists.

- [ ] **Step 4: Write the root README**

Keep it short and include product value, current maturity, current runtime units, minimal developer start links, and navigation to Product, Status, Architecture, Setup, and Testing. State that RFEM is the first validation domain and that local runtime integration/distribution remains incomplete.

- [ ] **Step 5: Rewrite the Docs README as the complete map**

Include the question-to-source table, links to every permanent document in the registry, the four status labels, update-trigger table, verification command, and the rule that Git preserves task history. This file must provide direct portable links to module docs and ADRs so the checker can establish discoverability.

- [ ] **Step 6: Rewrite the Changelog**

Use Keep a Changelog headings and an `Unreleased` section. Preserve only verified user-visible historical changes that can be tied to existing Git history; if none can be stated confidently, keep an empty categorized `Unreleased` baseline and link Git history. Do not append the documentation audit or commit-by-commit notes.

- [ ] **Step 7: Validate product/implementation separation and navigation**

Run:

```powershell
rg -n "React|Tauri|LangGraph|LangChain|FastMCP|RFEM [0-9]|apps/" docs/product.md
rg -n "已实现并接通|已实现但未接通|部分实现|未实现" docs/status.md
git diff --check -- README.md docs/README.md docs/product.md docs/status.md docs/roadmap.md docs/CHANGELOG.md
```

Expected: Product has no implementation-specific matches; Status contains all four labels; diff check passes.

- [ ] **Step 8: Commit repository entry documents**

```powershell
git add -- README.md docs/README.md docs/product.md docs/status.md docs/roadmap.md docs/CHANGELOG.md
git commit -m "docs: rebuild product and project entry points"
```

### Task 8: Replace the oversized root AGENTS file with scoped instructions

**Files:**
- Rewrite: `AGENTS.md`
- Verify: `apps/desktop/AGENTS.md`
- Verify: `apps/backend/agent-server/AGENTS.md`
- Verify: `apps/backend/mcp-providers/AGENTS.md`

**Interfaces:**
- Consumes scoped rules from Tasks 4–6 and facts/navigation from Task 7.
- Produces the instruction chain used by coding agents.

- [ ] **Step 1: Rewrite root `AGENTS.md`**

Use only these sections:

```markdown
# OpenDesign repository instructions

## Product baseline
## Fact sources
## Before changing code
## Repository-wide boundaries
## Scoped instructions
## Verification and completion
```

The scoped-instruction table must route Desktop, Agent Server, and Provider work to their local `AGENTS.md`. Remove the predeclared FastAPI Boilerplate, complete target directory tree, framework tutorials, repeated module rules, and historical test guidance. Link Product, Status, Architecture, and Testing instead of copying them.

- [ ] **Step 2: Check instruction chain sizes and content ownership**

Run:

```powershell
$rootBytes = (Get-Item AGENTS.md).Length
$scoped = @(
  'apps/desktop/AGENTS.md',
  'apps/backend/agent-server/AGENTS.md',
  'apps/backend/mcp-providers/AGENTS.md'
)
$scoped | ForEach-Object {
  [pscustomobject]@{ Path = $_; ChainBytes = $rootBytes + (Get-Item $_).Length }
}
```

Expected: every `ChainBytes` value is below `24576`.

Run:

```powershell
rg -n "FastAPI Boilerplate|SQLAdmin|FastCRUD|Testcontainers|目标项目结构|每次提交" AGENTS.md
```

Expected: no matches.

- [ ] **Step 3: Verify root routing from a fresh Codex process when available**

Run from the repository root:

```powershell
codex --ask-for-approval never "List the repository and scoped instruction files that govern Desktop, Agent Server, and MCP Provider changes. Do not modify files."
```

Expected: root `AGENTS.md` is loaded and its routing table identifies all three scoped files. If the local Codex CLI is unavailable, record that limitation and retain the deterministic byte/routing checks from Step 2.

- [ ] **Step 4: Commit scoped instruction governance**

```powershell
git add -- AGENTS.md
git commit -m "docs: scope coding agent instructions"
```

### Task 9: Remove superseded documents and make Graphify reproducible

**Files:**
- Create: `.graphifyignore`
- Modify: `.gitignore`
- Remove: all superseded files listed in the File Responsibility Map
- Untrack and locally rebuild: `graphify-out/`
- Preserve until Task 10 completes: the active Spec and this Plan

**Interfaces:**
- Consumes the complete target documentation set.
- Produces a clean permanent tree and ignored local Graphify cache.

- [ ] **Step 1: Add explicit Graphify ignore policy**

Create `.graphifyignore` with:

```gitignore
.agents/
.codex/
.superpowers/
docs/superpowers/
graphify-out/
node_modules/
dist/
build/
target/
.venv/
.venvs/
.langgraph_api/
.run/
.uv-cache/
coverage/
playwright-report/
storybook-static/
test-results/
```

Append `graphify-out/` under a `# Generated knowledge graph cache` comment in `.gitignore`. Do not ignore `.agents/` globally because repository skills may be intentionally tracked; `.graphifyignore` is the corpus-specific control.

- [ ] **Step 2: Validate every destructive target before removal**

Run:

```powershell
$repositoryRoot = (Resolve-Path '.').Path
$approvedRoots = @(
  'docs/_archive',
  'docs/templates',
  'docs/superpowers/specs',
  'docs/superpowers/plans',
  'graphify-out'
)
$approvedRoots | ForEach-Object {
  $resolved = (Resolve-Path -LiteralPath $_).Path
  if (-not $resolved.StartsWith($repositoryRoot + [System.IO.Path]::DirectorySeparatorChar)) {
    throw "Unsafe removal target: $resolved"
  }
  $resolved
}
```

Expected: every resolved path is beneath the repository root; no broad workspace or user directory appears.

- [ ] **Step 3: Remove explicit superseded root and Desktop documents**

Use `git rm --` with the exact paths in the File Responsibility Map. Then remove tracked files under `docs/_archive` and `docs/templates` with `git rm -r -- docs/_archive docs/templates`.

- [ ] **Step 4: Remove historical task artifacts while preserving the active pair**

Use this validated PowerShell selection:

```powershell
$active = @(
  'docs/superpowers/specs/2026-08-28-documentation-governance-redesign-design.md',
  'docs/superpowers/plans/2026-08-28-documentation-governance-redesign.md'
)
$history = @(
  git ls-files -- 'docs/superpowers/specs/*.md' 'docs/superpowers/plans/*.md' |
    ForEach-Object { $_ -replace '\\', '/' } |
    Where-Object { $active -notcontains $_ }
)
foreach ($path in $history) {
  $resolved = (Resolve-Path -LiteralPath $path).Path
  if (-not $resolved.StartsWith((Resolve-Path 'docs/superpowers').Path)) {
    throw "Unsafe history target: $resolved"
  }
  git rm -- $path
  if ($LASTEXITCODE -ne 0) { throw "git rm failed for $path" }
}
```

Expected: only the active Spec and Plan remain under `docs/superpowers`.

- [ ] **Step 5: Untrack and clear the old Graphify cache safely**

Run:

```powershell
git rm -r --cached -- graphify-out
$graphRoot = (Resolve-Path -LiteralPath 'graphify-out').Path
$repositoryRoot = (Resolve-Path '.').Path
if ($graphRoot -ne (Join-Path $repositoryRoot 'graphify-out')) {
  throw "Unexpected Graphify target: $graphRoot"
}
Remove-Item -Recurse -Force -LiteralPath $graphRoot
```

The tracked version remains recoverable from Git. Do not remove any other directory.

- [ ] **Step 6: Verify the Graphify corpus exclusions before full extraction**

Run the installed Graphify detector through its Python package and inspect only the clean summary/counts:

```powershell
$python = (uv tool run graphifyy python -c "import sys; print(sys.executable)").Trim()
$detectScript = @'
from pathlib import Path
from graphify.detect import detect

root = Path('.').resolve()
result = detect(root)
files = [
    Path(path).resolve()
    for category in result.get('files', {}).values()
    for path in category
]
excluded_parts = {
    '.agents', '.codex', '.superpowers', 'graphify-out', 'node_modules',
    'dist', 'build', 'target', '.venv', '.venvs', '.langgraph_api',
    '.run', '.uv-cache', 'coverage', 'playwright-report',
    'storybook-static', 'test-results',
}
bad = []
for path in files:
    relative = path.relative_to(root)
    if any(part in excluded_parts for part in relative.parts):
        bad.append(relative.as_posix())
    if relative.as_posix().startswith('docs/superpowers/'):
        bad.append(relative.as_posix())

print(f"Corpus: {result.get('total_files', 0)} files, {result.get('total_words', 0)} words")
if bad:
    print("Excluded paths detected:")
    print("\n".join(sorted(set(bad))))
    raise SystemExit(1)
'@
& $python -c $detectScript
```

Expected: exit `0` and only the corpus count summary.

If any excluded prefix appears, correct `.graphifyignore` and repeat detection before extraction.

- [ ] **Step 7: Rebuild the ignored local graph through the Graphify skill**

Invoke `/graphify .` and follow the skill's full-build pipeline. The user has already approved a repository-wide rebuild, but the executor must still surface the detected corpus size, semantic extraction cost, and graph health warnings. Do not add any generated output to Git.

After generation, run:

```powershell
git ls-files -- graphify-out
git check-ignore -v graphify-out/graph.json
```

Expected: the first command has no output; the second identifies the new `.gitignore` rule.

- [ ] **Step 8: Run the documentation gate**

Run:

```powershell
pwsh -NoProfile -File scripts/tests/check-docs.ps1
pwsh -NoProfile -File scripts/check-docs.ps1
```

Expected: both commands exit `0` while the active Spec/Plan remain allowed.

- [ ] **Step 9: Commit the documentation cleanup and Graphify policy**

```powershell
git add -- .gitignore .graphifyignore
git add -u -- docs apps/desktop/docs graphify-out
git commit -m "chore: make documentation and graph cache maintainable"
```

Before committing, inspect `git diff --cached --name-status` and verify that active Spec/Plan are not deleted and no generated Graphify file is staged.

### Task 10: Integrate governance, run full verification, and retire active planning artifacts

**Files:**
- Modify: `scripts/smoke-mainline-local.ps1`
- Possibly correct factual wording only in documents created by Tasks 2–8 if verification differs.
- Remove at the final step: `docs/superpowers/specs/2026-08-28-documentation-governance-redesign-design.md`
- Remove at the final step: `docs/superpowers/plans/2026-08-28-documentation-governance-redesign.md`

**Interfaces:**
- Consumes the final document tree and checker.
- Produces the mainline documentation gate, final verification evidence, and permanent tree with no task-history documents.

- [ ] **Step 1: Add the documentation gate to mainline smoke**

Insert this step before `agent-server` in `scripts/smoke-mainline-local.ps1`:

```powershell
Invoke-Step "documentation governance" {
  pwsh -NoProfile -File (Join-Path $root "scripts\check-docs.ps1") -RepositoryRoot $root
  Assert-LastNativeCommand "documentation governance"
}
```

Do not reorder or alter existing product verification commands.

- [ ] **Step 2: Run documentation and static repository verification**

Run:

```powershell
pwsh -NoProfile -File scripts/tests/check-docs.ps1
pwsh -NoProfile -File scripts/check-docs.ps1
git diff --check
git ls-files -- graphify-out
```

Expected: both documentation commands and diff check pass; Graphify listing is empty.

- [ ] **Step 3: Re-run every previously passing product verification**

Run independently so one failure does not hide later evidence:

```powershell
Push-Location apps/backend/agent-server
uv run python -m pytest -q
Pop-Location

Push-Location apps/backend/mcp-providers/dlubal-rfem
uv run --extra test python -m pytest -q
Pop-Location

Push-Location apps/desktop
npm run typecheck
npm test
npm run build
Pop-Location

Push-Location apps/desktop/src-tauri
cargo check
Pop-Location
```

Expected baseline: Agent `230 passed, 4 skipped`; Provider `129 passed`; Desktop typecheck, 64 tests, and build pass; Cargo check passes. A legitimate code-baseline change must be investigated and reflected in Status rather than silently forcing the old count.

- [ ] **Step 4: Re-run the known failing Tauri suite and report honestly**

Run:

```powershell
Push-Location apps/desktop/src-tauri
cargo test
$tauriExit = $LASTEXITCODE
Pop-Location
$tauriExit
```

If it still exits at `mcp_command_tests` with `0xc0000139`, retain the documented unresolved baseline. If it passes, update Status, Testing, and Troubleshooting with the new verified fact. If it fails differently, stop and diagnose the changed baseline before completing documentation.

- [ ] **Step 5: Run mainline smoke to prove document-gate integration**

Run:

```powershell
pwsh -NoProfile -File scripts/smoke-mainline-local.ps1
```

Expected: `documentation governance` runs first and passes. The overall script may still stop at the known Tauri failure; capture that as current evidence and do not weaken the smoke script.

- [ ] **Step 6: Commit smoke integration and any evidence-only corrections**

```powershell
git add -- scripts/smoke-mainline-local.ps1 README.md AGENTS.md docs apps/desktop/AGENTS.md apps/desktop/docs apps/backend/agent-server/AGENTS.md apps/backend/agent-server/docs apps/backend/agent-server/app/agent/params/README.md apps/backend/mcp-providers/AGENTS.md apps/backend/mcp-providers/docs apps/backend/mcp-providers/dlubal-rfem/README.md
git commit -m "chore: enforce documentation governance in mainline smoke"
```

Inspect the staged diff first; omit unchanged paths, and reject any product source or unrelated user file.

- [ ] **Step 7: Perform the final Spec coverage audit**

Verify all thirteen acceptance criteria in the Spec. Run:

```powershell
rg --files docs apps/desktop/docs apps/backend/agent-server/docs apps/backend/mcp-providers/docs | Sort-Object
rg -n "file:///|[A-Za-z]:\\|apps/desktop-host|apps/agent-server" README.md AGENTS.md docs apps/desktop/docs apps/backend/agent-server/docs apps/backend/mcp-providers/docs
```

Expected: only the approved permanent documents plus the active Spec/Plan are listed; the stale-path scan has no matches outside the active planning artifacts that name rejection rules.

- [ ] **Step 8: Remove the completed active Spec and Plan**

Resolve both exact paths and verify they are under `docs/superpowers` before removal. Then run:

```powershell
git rm -- docs/superpowers/specs/2026-08-28-documentation-governance-redesign-design.md
git rm -- docs/superpowers/plans/2026-08-28-documentation-governance-redesign.md
```

Remove empty `docs/superpowers/specs`, `docs/superpowers/plans`, and `docs/superpowers` directories only if they contain no untracked files. Do not touch root `.superpowers/`.

- [ ] **Step 9: Run the final permanent-tree gates**

Run:

```powershell
pwsh -NoProfile -File scripts/check-docs.ps1
git diff --cached --check
git status --short
```

Expected: documentation checks pass; only the two active artifacts are staged for deletion; any pre-existing user changes remain outside the isolated worktree or unstaged.

- [ ] **Step 10: Commit planning-artifact retirement**

```powershell
git commit -m "docs: retire completed documentation planning artifacts"
```

- [ ] **Step 11: Capture final handoff evidence**

Record in the final response:

- Permanent document count and line count before/after.
- Zero broken local links and zero tracked Graphify files.
- AGENTS chain byte sizes.
- Passing Agent, Provider, Desktop, and Cargo check results.
- Exact remaining Tauri test failure, if unchanged.
- Commit list and confirmation that product behavior was not modified.
