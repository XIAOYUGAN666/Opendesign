# OpenDesign Workbench MVP Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 交付 OpenDesign Workbench 的首个可运行纵向切片：Figma 中有可审查的整体方案，Desktop 能自动启动本地 Agent Server，用户能新建、切换和恢复线程，发送普通文本并看到真实流式回答，右侧保留可收起和 resize 的空 ArtifactPane 框架。

**Architecture:** 以一个端到端 Workbench Route 为交付单位，按权威 owner 顺序实施：先通过独立 Figma migration 门禁并完成 Workbench 设计，再证明 Agent Server 的 thread/message 跨进程持久化，随后由 Tauri Core 提供 typed lifecycle/readiness contract，最后由 React AppShell、Conversation Feature 和 assistant-ui LangChain React Runtime 进行组合。Frontend 通过 LangGraph SDK/HTTP 直连 Agent Server；Tauri 只管理自己拥有的本地进程，不代理 chat；ArtifactPane 本阶段没有数据 contract。

**Tech Stack:** Figma Design 与 Figma Plugin API、Tauri v2/Rust/Tokio、React 19、TypeScript 6、Vite 8、React Router 7、Tailwind CSS v4、shadcn/Base UI、assistant-ui、`@assistant-ui/react-langchain`、`@langchain/react`、LangGraph SDK、LangGraph Agent Server、Vitest/Testing Library/MSW、Playwright、pytest。

**Spec:** `docs/superpowers/specs/2026-08-29-opendesign-workbench-mvp-design.md`

**Official implementation references:** [assistant-ui LangChain React Runtime](https://www.assistant-ui.com/docs/runtimes/langchain), [assistant-ui custom thread adapter](https://www.assistant-ui.com/docs/runtimes/langgraph/threads), [assistant-ui Thread registry element](https://www.assistant-ui.com/elements/thread), [assistant-ui Streaming Text registry element](https://www.assistant-ui.com/elements/streaming-text), [LangGraph local server](https://docs.langchain.com/oss/python/langgraph/local-server), and [LangGraph storage and privacy](https://docs.langchain.com/langsmith/data-storage-and-privacy). Registry manifests, locked package source and executable tests decide any version-sensitive detail at implementation time.

## Global Constraints

- 本 Plan 是独立的 Workbench MVP Plan，不修改也不替代 `docs/superpowers/plans/2026-08-29-opendesign-figma-design-system-migration.md`。
- Figma Workbench 写入的硬门禁是目标文件已经通过独立 migration Plan 的验收：恰好七个目标 Page、七个目标 Variable Collection、572 个 Variable、22 个 Text Style、10 个 Effect Style。任一断言不满足时停止本 Plan，先完成 migration Plan；不得在本 Plan 内重做或绕过迁移。
- 每次调用 Figma `use_figma` 前都要先加载当前 `figma-use` Skill；每次写入后用返回的 node ID 做只读验证与 screenshot QA，不以调用成功代替结构和视觉验收。
- 当前工作树中的以下改动是受保护输入，实施者必须逐文件审阅并保留其意图，不得 reset、checkout、覆盖或顺手提交：
  - `apps/desktop/package.json`
  - `apps/desktop/package-lock.json`
  - `apps/desktop/src/app/routes/app/root.tsx`
  - `apps/desktop/src/components/assistant-ui/thread.tsx`
  - `apps/desktop/src/features/chat/components/chat-composer.tsx`
- 当前 `npm run typecheck` 的已知红基线是旧入口仍 import 已删除的 `components/layouts/*`。Task 8 必须用目标 AppShell/Route 结构修复该基线；禁止恢复旧 layout 文件来掩盖问题。
- 依赖方向固定为 `app -> features -> shared`。Feature 不 import app 或另一 Feature；Conversation 与 Artifacts 由 Workbench Route 组合，不互相 import。
- 只使用 `@assistant-ui/react-langchain` 的 `useStreamRuntime`；不得改用 `useLangGraphRuntime`，不得引入 Assistant Cloud，亦不得编写平行的 stream/create/load protocol。
- `unstable_threadListAdapter` 只能出现在 `features/conversation/runtime` 或 `features/conversation/api` 的单一兼容层，并有 contract test。
- assistant-ui UI source 只能通过官方 shadcn registry 命令获取。每次 `add` 前先运行 `view`；manifest、`components.json` alias 和实际 CLI diff 是文件路径的权威来源。不得手动复制文档代码、手工伪造同名 registry 文件或移动 CLI 生成文件。
- OpenDesign 是唯一视觉系统。Registry source 可以由项目维护，但只能包含 assistant-ui primitive composition、slot 和视觉适配；AppShell、Workbench Route 与产品状态组合必须留在 app/feature 层。
- Frontend 不维护第二份 messages、selected thread、run、checkpoint 或 interrupt state；不以 localStorage、Zustand 或 Tauri state 代替 Agent Server 权威状态。
- MVP 不显示 Settings、Plugins、Projects、Archived、Search、附件、语音、模型选择器、reasoning、tool approval、结果摘要或真实 artifact preview。未来入口不得以无效按钮出现。
- 实际返回 tool call、reasoning-only payload、interrupt、file/image/data part 等本阶段不支持的 Agent state 时，必须显示 `UnsupportedAgentState`，不得返回 `null` 静默隐藏。
- Agent Server model/provider credential 继续由 `apps/backend/agent-server/.env` 拥有；Desktop 不读取、不转发、不展示这些 secret。Tauri launcher 的非 secret 本地设置由 `apps/desktop/src-tauri/.env` 拥有；Frontend 不再依赖 `VITE_LANGGRAPH_*` 作为生产连接事实源。
- 所有 IPC/network payload 在 owner boundary 做 runtime validation。UI error 与 diagnostic 分离，不泄露 raw command、cwd、environment value、credential、control token 或不必要本地路径。
- 自动恢复只允许重新探测 lifecycle 和重新 hydrate thread state；不得自动重交最后一条用户消息。
- production bundle、sidecar packaging、installer、update 和 runtime migration 仍不在本 Plan 范围内。
- 每个 Git task 在提交前运行 `git status --short` 和目标 diff，只 stage 该任务明确列出的文件。Figma-only task 使用 Version History/Undo checkpoint，不创建空 Git commit。
- 文档任务必须运行 `pwsh -NoProfile -File scripts/tests/check-docs.ps1`、`pwsh -NoProfile -File scripts/check-docs.ps1` 和 `git diff --check`。

## File and State Map

### Figma 与需求事实

| 对象 | 职责 |
| --- | --- |
| Figma file `OCCCTRlop7gBwbAsobYIen` | OpenDesign 唯一 UI/UX 文件；本 Plan 只新增 Workbench 内容 |
| `docs/superpowers/specs/2026-08-29-opendesign-workbench-mvp-design.md` | 本次范围、状态、错误与验收事实源 |
| `docs/superpowers/plans/2026-08-29-opendesign-figma-design-system-migration.md` | 七 Page 与基础设计系统迁移的独立前置计划 |
| `apps/desktop/docs/frontend-target-architecture.md` | 长期 AppShell、Route、Feature 与增长边界 |

### Agent Server

| Path | Planned action | Responsibility |
| --- | --- | --- |
| `apps/backend/agent-server/langgraph.json` | Verify; no change expected | Production graph id `agent`; restart persistence is proved by the real-process test, not inferred from config |
| `apps/backend/agent-server/tests/fixtures/workbench_deterministic_agent.py` | Create | No-secret deterministic streaming graph for contract/E2E |
| `apps/backend/agent-server/tests/fixtures/workbench.langgraph.json` | Create | Test-only Agent Server configuration |
| `apps/backend/agent-server/tests/integration/test_workbench_persistence.py` | Create | Real Agent Server process restart contract |
| `apps/backend/agent-server/tests/test_langgraph_config.py` | Modify | Assert production graph identity and message-state contract; do not assert unsupported config keys |

### Tauri Core

| Path | Planned action | Responsibility |
| --- | --- | --- |
| `apps/desktop/src-tauri/.env.example` | Create | Non-secret local launcher settings; actual `.env` remains ignored |
| `apps/desktop/src-tauri/src/domain/agent_server.rs` | Create | Validated launcher values, lifecycle state and safe error categories |
| `apps/desktop/src-tauri/src/domain/mod.rs` | Modify | Export Agent Server domain module |
| `apps/desktop/src-tauri/src/infrastructure/agent_server_launcher_config.rs` | Create | Read local `.env` and pass untrusted strings into domain validation |
| `apps/desktop/src-tauri/src/infrastructure/mod.rs` | Create | Export Tauri infrastructure adapters |
| `apps/desktop/src-tauri/src/services/agent_server_lifecycle.rs` | Create | Spawn/readiness/ownership/exit/stop orchestration |
| `apps/desktop/src-tauri/src/services/process_supervisor.rs` | Modify | Remove legacy static Agent Server child path; keep reusable/MCP process support |
| `apps/desktop/src-tauri/src/services/mod.rs` | Modify | Export lifecycle service |
| `apps/desktop/src-tauri/src/commands/agent_server.rs` | Replace | Thin typed start/status/stop IPC adapters and safe event emission |
| `apps/desktop/src-tauri/src/lib.rs` | Modify | Manage lifecycle state, register commands and clean owned process on exit |
| `apps/desktop/src-tauri/tests/agent_server_config_tests.rs` | Create | Launcher validation and safe DTO/error tests |
| `apps/desktop/src-tauri/tests/agent_server_lifecycle_tests.rs` | Create | Readiness, timeout, exit and ownership tests |
| `apps/desktop/src-tauri/tests/agent_server_command_tests.rs` | Modify | Command registration/safe boundary contract |
| `apps/desktop/src-tauri/tests/agent_server_supervisor_tests.rs` | Delete after all cases move | Legacy Agent Server command/readiness tests superseded by config/lifecycle contracts |

### Desktop Frontend

| Area | Planned files | Responsibility |
| --- | --- | --- |
| Bootstrap | `src/app/bootstrap/agent-server-control-plane.ts`, `desktop-bootstrap-context.ts`, `desktop-bootstrap-provider.tsx`, nearest `__tests__/` | Runtime-validated Tauri IPC/event projection and retry |
| Provider composition | `src/app/providers/conversation-runtime-provider.tsx` | Map app bootstrap state into the Conversation Feature without reverse imports |
| Router | `src/app/router/app-router.tsx`, `routes.ts`; remove legacy `src/app/router.tsx` | Hash-based application routes and route identity |
| Shell | `src/app/shell/app-shell.tsx`, `title-bar.tsx`, `primary-sidebar/*`, nearest `__tests__/` | Stable TitleBar, PrimarySidebar and RouteViewport |
| Workbench Route | `src/app/routes/workbench/workbench-route.tsx`, `workbench-page.tsx`, `workbench-header.tsx`, nearest `__tests__/` | Conversation + optional ArtifactPane composition |
| Conversation API | `src/features/conversation/api/agent-server-client.ts`, `agent-server-thread-list-adapter.ts`, `thread-metadata.ts` | LangGraph SDK and isolated thread adapter |
| Conversation runtime | `src/features/conversation/runtime/conversation-runtime-boundary.tsx`, `conversation-error.ts`, nearest `__tests__/` | `useStreamRuntime`, availability, error/unsupported detection |
| Conversation UI | `src/features/conversation/ui/conversation-surface.tsx`, `thread-history-section.tsx`, `new-conversation-button.tsx`, `assistant-text-part.tsx`, `conversation-status-alert.tsx`, nearest `__tests__/` | Product composition without a second runtime state machine |
| Artifacts | `src/features/artifacts/ui/artifact-pane.tsx`, nearest `__tests__/` | Empty, collapsible, resizable pane only |
| Registry source | CLI-resolved files under `src/components/assistant-ui/elements/` and optional `utils/` | assistant-ui AUI/Elements source installed by registry |
| Shared UI | Existing CLI-resolved files under `src/components/ui/` | OpenDesign/shadcn/Base UI controls |
| E2E | `playwright.config.ts`, `tests/e2e/workbench-mvp.spec.ts`; remove `task-catalog.spec.ts` | Browser vertical path against deterministic Agent Server |

### Long-lived documentation

After implementation evidence exists, update only current facts in:

- `apps/desktop/docs/architecture.md`
- `apps/desktop/docs/design-system.md`
- `apps/backend/agent-server/docs/architecture.md`
- `docs/status.md`
- `docs/development/setup.md`
- `docs/development/testing.md`
- `docs/CHANGELOG.md`

## Dependency Order

```text
Figma migration gate
  -> Workbench Patterns / Flows / Screens
  -> Agent Server persistence contract
  -> Tauri launcher + lifecycle + typed IPC
  -> AppShell / Workbench Route / empty ArtifactPane
  -> Frontend bootstrap + assistant-ui runtime
  -> Conversation UI + thread history + recovery
  -> deterministic E2E + real-model smoke
  -> current-state documentation
```

---

### Task 1: Lock Preconditions, Protected Changes and Baselines

**Files:**

- Read: `docs/superpowers/specs/2026-08-29-opendesign-workbench-mvp-design.md`
- Read: `docs/superpowers/plans/2026-08-29-opendesign-figma-design-system-migration.md`
- Read: all protected dirty files listed in Global Constraints
- Test: Git state, Figma migration gate, current Frontend/Agent/Tauri baselines

**Interfaces:**

- Consumes: approved Spec, current working tree and current Figma file.
- Produces: an execution note containing protected diff fingerprints, baseline command results and the Figma gate result. It changes no source or Figma content.

- [ ] **Step 1: Confirm the approved requirement and architecture boundaries**

Run from repository root:

```powershell
Get-Content -Raw docs\superpowers\specs\2026-08-29-opendesign-workbench-mvp-design.md
Get-Content -Raw apps\desktop\docs\frontend-target-architecture.md
Get-Content -Raw apps\desktop\AGENTS.md
Get-Content -Raw apps\desktop\src\AGENTS.md
Get-Content -Raw apps\desktop\src-tauri\AGENTS.md
Get-Content -Raw apps\backend\agent-server\AGENTS.md
```

Expected: Workbench MVP is approved; the owner boundaries and `app -> features -> shared` dependency direction match this Plan.

- [ ] **Step 2: Record protected worktree changes without modifying them**

```powershell
git status --short
git diff -- apps/desktop/package.json apps/desktop/package-lock.json apps/desktop/src/app/routes/app/root.tsx apps/desktop/src/components/assistant-ui/thread.tsx apps/desktop/src/features/chat/components/chat-composer.tsx
```

Expected: record the exact diff in the execution note. If additional unrelated dirty files appear, add them to the protected list before proceeding.

- [ ] **Step 3: Run the read-only Figma migration gate**

Before calling `use_figma`, load the `figma-use` Skill required by the Figma plugin. Execute one read-only inventory against file key `OCCCTRlop7gBwbAsobYIen`:

```javascript
const pageNames = figma.root.children.map((page) => page.name);
const expectedPages = [
  "01 · Cover",
  "02 · Documentation",
  "03 · Foundations",
  "04 · Components",
  "05 · Patterns",
  "06 · UX Flows",
  "07 · Screens",
];
const collections = await figma.variables.getLocalVariableCollectionsAsync();
const variables = await figma.variables.getLocalVariablesAsync();
const textStyles = await figma.getLocalTextStylesAsync();
const effectStyles = await figma.getLocalEffectStylesAsync();
return {
  pass:
    JSON.stringify(pageNames) === JSON.stringify(expectedPages) &&
    collections.length === 7 &&
    variables.length === 572 &&
    textStyles.length === 22 &&
    effectStyles.length === 10,
  pageNames,
  collections: collections.map((item) => item.name),
  counts: {
    variables: variables.length,
    textStyles: textStyles.length,
    effectStyles: effectStyles.length,
  },
};
```

Expected: `pass: true`. If false, stop this Plan and execute `2026-08-29-opendesign-figma-design-system-migration.md`; do not mutate Workbench pages yet.

- [ ] **Step 4: Capture current verification baselines**

```powershell
cd apps\desktop
npm run typecheck
npm test
cd ..\backend\agent-server
uv run python -m pytest -q tests/agent tests/test_langgraph_config.py tests/settings
cd ..\..\desktop\src-tauri
cargo check
cargo test --test agent_server_supervisor_tests --test agent_server_command_tests
```

Expected:

- `npm run typecheck` fails only on the known deleted `components/layouts/*` imports; record every diagnostic.
- Other commands are recorded exactly as they run. Any unrelated failure becomes a blocker to the task that owns it, not a reason to broaden scope silently.

- [ ] **Step 5: Inspect the official registry manifests without installing**

```powershell
cd apps\desktop
npx shadcn@latest view "@assistant-ui/thread"
npx shadcn@latest view "@assistant-ui/elements-streaming-text"
```

Expected at Plan authoring time:

- Thread primary file: `components/assistant-ui/elements/thread.aui.tsx` plus manifest-declared AUI dependencies.
- StreamingText primary file: `components/assistant-ui/elements/streaming-text.tsx` plus `components/assistant-ui/utils/range.ts`.

If the live manifest differs, record the new manifest and update Task 11's exact file list before any `add`; never hand-create the expected old paths.

---

### Task 2: Design the Workbench Patterns in Figma

**Files:**

- Modify: Figma `03 · Foundations`, `04 · Components`, `05 · Patterns`
- Verify: Figma Variables, component properties, Auto Layout, variants and screenshots

**Interfaces:**

- Consumes: migrated OpenDesign design system and the dimensions below.
- Produces: reusable Workbench Patterns and a named Version History checkpoint; no runtime capability claim.

**Locked desktop layout dimensions:**

| Element | Value |
| --- | ---: |
| Primary viewport | `1440 × 900` |
| Minimum viewport | `1024 × 720` |
| TitleBar height | `40 px` |
| PrimarySidebar expanded/collapsed | `248 px / 56 px` |
| WorkbenchHeader height | `48 px` |
| Conversation readable minimum | `560 px` |
| Conversation content maximum | `768 px` |
| ArtifactPane default/min/max | `360 px / 280 px / 560 px` |
| Resize visual/hit target | `1 px / 8 px` |
| ArtifactPane default below `1200 px` | collapsed |

- [ ] **Step 1: Create a pre-Workbench Figma Version History checkpoint**

```javascript
return await figma.saveVersionHistoryAsync(
  "Before OpenDesign Workbench MVP design",
  "Seven-page OpenDesign design-system baseline before adding Workbench patterns, flows, and screens.",
);
```

Expected: record the returned Version History identifier.

- [ ] **Step 2: Run a code/Figma gap inventory before adding assets**

Use one read-only `use_figma` call to return:

- semantic Variables used for background, foreground, muted, border, accent, destructive, focus ring and sidebar surfaces;
- existing Button, IconButton, Tooltip, Separator, ScrollArea, Textarea/Input, Skeleton, Empty, Resizable and Sidebar components;
- any existing Message, Composer or streaming pattern;
- component IDs, component property definitions and Variable bindings.

Expected: a gap table with `reuse`, `extend`, or `create` for every Workbench dependency. Do not duplicate an existing component because its source name differs.

- [ ] **Step 3: Add only missing Foundations/Components**

For each item marked `extend` or `create`:

1. resolve the exact OpenDesign Variable ID;
2. bind fill/stroke/text/effect properties to Variables;
3. use Auto Layout and named component properties;
4. add keyboard focus, disabled, loading and destructive states only where the Workbench actually uses them;
5. call `figma.commitUndo()` once for the completed batch.

Expected: no new parallel color/spacing/type collection; no hard-coded second visual system; existing source components remain the master when reusable.

- [ ] **Step 4: Build these exact component/pattern sets**

Create or extend the following assets with exact names:

```text
Workbench / AppShell
  Sidebar = Expanded | Collapsed
  Agent = Booting | Ready | Error

Workbench / PrimarySidebar
  State = Expanded | Collapsed

Conversation / ThreadHistoryItem
  State = Default | Hover | Active | Loading | Focus

Workbench / Header
  ArtifactPane = Open | Closed

Conversation / UserMessage
  State = Complete

Conversation / AssistantMessage
  State = Streaming | Complete | Stopped | Error | Unsupported

Conversation / Composer
  State = Empty | Focus | Filled | Running | Disabled | Error

Conversation / StreamingText
  State = Idle | Streaming | Complete
  Motion = Full | Reduced

Artifacts / PaneShell
  State = Open | Empty | Resizing
```

Pattern composition must express:

```text
Workbench / AppShell
├── TitleBar
├── Workbench / PrimarySidebar
└── RouteViewport
    └── Workbench Split View
        ├── ConversationSurface
        └── Artifacts / PaneShell
```

Expected: component variants and boolean/text properties represent state; no detached copies are used as master patterns.

- [ ] **Step 5: Validate Pattern structure and capture screenshots**

Run a read-only assertion that every exact asset above exists once, is a Component or Component Set, uses Auto Layout where applicable, and has no unresolved font or missing Variable binding on semantic fill/text/stroke fields. Capture readable screenshots of each Pattern set.

Expected: all assertions pass; human QA confirms the visual language is OpenDesign, not assistant-ui's default blue styling.

- [ ] **Step 6: Commit the Figma undo checkpoint**

Call `figma.commitUndo()` after the verified Pattern batch. Do not create a Git commit for this Figma-only task.

---

### Task 3: Design UX Flows and Acceptance Screens in Figma

**Files:**

- Modify: Figma `06 · UX Flows`, `07 · Screens`
- Verify: flow topology, screen dimensions, component instances and screenshots

**Interfaces:**

- Consumes: Task 2 Patterns.
- Produces: the product design baseline used by Tasks 8, 9 and 12.

- [ ] **Step 1: Build six exact UX Flow sections**

Create these Sections using component instances, connector labels and explicit failure branches:

```text
Workbench Flow / Cold Start
  App Open -> StartingAgentServer -> WaitingForReadiness -> Ready
  StartingAgentServer -> InvalidLauncherConfig | SpawnFailed
  WaitingForReadiness -> ReadinessTimeout | ServerExited

Workbench Flow / First Answer
  New Conversation -> Compose Text -> Submit -> Streaming -> Complete

Workbench Flow / Switch History
  Load Thread List -> Select Thread -> Hydrate Messages -> Continue

Workbench Flow / Stop Generation
  Streaming -> Stop -> Stopped -> Continue With New Message

Workbench Flow / Connection Recovery
  ConnectionLost -> Preserve Visible Content -> Disable Composer -> Explicit Retry -> Rehydrate

Workbench Flow / Unsupported Agent State
  Tool Call or Interrupt -> Unsupported Alert -> No Silent Drop -> No Automatic Resume
```

Expected: task status/tool approval/result summary remain in the middle-flow vocabulary only as future notes; they do not appear in ArtifactPane.

- [ ] **Step 2: Build these exact Screen frames**

```text
Workbench / 1440 / Booting
Workbench / 1440 / Empty Conversation
Workbench / 1440 / Streaming Answer
Workbench / 1440 / History Restored
Workbench / 1440 / Connection Lost
Workbench / 1440 / Unsupported Agent State
Workbench / 1440 / ArtifactPane Open
Workbench / 1024 / Empty Conversation
```

Screen rules:

- use `1440 × 900` or `1024 × 720` exactly;
- use instances from Task 2 rather than detached copies;
- at 1440, Sidebar is expanded and ArtifactPane is visible except where a state intentionally demonstrates it closed;
- at 1024, ArtifactPane is collapsed by default and Conversation remains at least 560 px readable width;
- Composer stays in the center region bottom; message viewport scrolls independently;
- no Settings/Plugins/Projects/attachment/model/tool approval UI is visible;
- ArtifactPane shows only a title, close control, resize affordance and an explicit empty state.

- [ ] **Step 3: Wire a minimal prototype path**

Create interactions only for:

- Sidebar expand/collapse;
- new conversation to empty screen;
- thread item to history-restored screen;
- ArtifactPane toggle;
- connection error retry back to booting/ready.

Expected: no prototype claims a real backend call; flow labels distinguish designed state from implemented state.

- [ ] **Step 4: Run structural and visual acceptance**

Read-only checks must assert:

- six required Flow Sections and eight required Screen Frames exist once;
- every Screen has exact dimensions;
- top-level content uses instances of Task 2 pattern masters;
- no banned future label (`设置`, `插件`, `项目`, `模型`, `附件`, `审批`) is present in Screen navigation/actions;
- ArtifactPane contains no file row, editor, Diff or fake artifact data.

Capture screenshots for all eight Screens at readable scale and inspect overflow, alignment, focus state, empty/error clarity and the 1024 layout.

- [ ] **Step 5: Save the accepted Workbench design version**

```javascript
return await figma.saveVersionHistoryAsync(
  "OpenDesign Workbench MVP design accepted",
  "Workbench patterns, six UX flows, and eight desktop acceptance screens using the OpenDesign design system.",
);
```

Expected: record the final Version History identifier and screenshot target IDs for implementation comparison.

---

### Task 4: Prove Agent Server Message Persistence Across Process Restarts

**Files:**

- Modify: `apps/backend/agent-server/pyproject.toml`
- Modify: `apps/backend/agent-server/uv.lock`
- Verify: `apps/backend/agent-server/langgraph.json`
- Create: `apps/backend/agent-server/tests/fixtures/workbench_deterministic_agent.py`
- Create: `apps/backend/agent-server/tests/fixtures/workbench.langgraph.json`
- Create: `apps/backend/agent-server/tests/integration/test_workbench_persistence.py`
- Modify: `apps/backend/agent-server/tests/test_langgraph_config.py`

**Interfaces:**

- Consumes: LangGraph Agent Server's official thread/run/checkpoint API.
- Produces: a deterministic `agent` graph and an executable proof that thread IDs and `values.messages` survive a full server-process stop/start using the same local persistence directory.

- [ ] **Step 1: Write the production graph-identity assertion**

Add tests to `tests/test_langgraph_config.py`:

```python
def test_workbench_graph_uses_the_stable_agent_id():
    config = json.loads((PROJECT_ROOT / "langgraph.json").read_text(encoding="utf-8"))

    assert config["graphs"] == {"agent": "./app/agent/agent.py:agent"}
```

Run:

```powershell
cd apps\backend\agent-server
uv run python -m pytest -q tests/test_langgraph_config.py
```

Expected: the graph-identity assertion passes. Do not add or test a `disable_persistence` JSON key: the locked CLI's config validator does not preserve that key. Persistence is an executable runtime contract proved in Step 3, not a configuration inference.

- [ ] **Step 2: Add the deterministic streaming graph fixture**

Create `tests/fixtures/workbench_deterministic_agent.py`:

```python
from langchain.agents import create_agent
from langchain_core.language_models.fake_chat_models import FakeListChatModel


model = FakeListChatModel(
    responses=[
        "OpenDesign deterministic streamed answer for Workbench verification."
    ],
    sleep=0.02,
)

agent = create_agent(model=model, tools=[])
```

Create `tests/fixtures/workbench.langgraph.json`:

```json
{
  "dependencies": ["../.."],
  "graphs": {
    "agent": "./workbench_deterministic_agent.py:agent"
  },
  "env": {}
}
```

Run:

```powershell
uv run langgraph validate --config tests/fixtures/workbench.langgraph.json
```

Expected: one valid graph named `agent`, with no credential requirement.

- [ ] **Step 3: Write the failing real-process restart test**

In `tests/integration/test_workbench_persistence.py`, implement helpers that:

1. copy the fixture graph and a generated `langgraph.json` with `dependencies: ["."]` into `tmp_path`;
2. reserve a loopback port;
3. start `uv run --project <agent-server-root> langgraph dev --config langgraph.json --no-browser --no-reload --host 127.0.0.1 --port <port>` with `cwd=tmp_path`;
4. poll `/ok` with a 30-second deadline and include bounded child output on failure;
5. stop the entire test-owned process tree in `finally`;
6. reuse the same `tmp_path/.langgraph_api` directory for the second process.

The acceptance test must contain this contract:

```python
def test_thread_and_messages_survive_agent_server_process_restart(tmp_path):
    first = start_test_server(tmp_path)
    client = get_sync_client(url=first.url)
    created = client.threads.create(metadata={"opendesign_title": "持久化测试"})
    thread_id = created["thread_id"]

    client.runs.wait(
        thread_id,
        "agent",
        input={"messages": [{"role": "user", "content": "保留这条消息"}]},
    )
    first.stop()

    second = start_test_server(tmp_path)
    restored = get_sync_client(url=second.url)
    rows = restored.threads.search(ids=[thread_id])
    state = restored.threads.get_state(thread_id)

    assert [row["thread_id"] for row in rows] == [thread_id]
    assert state["values"]["messages"][-2]["content"] == "保留这条消息"
    assert "deterministic streamed answer" in state["values"]["messages"][-1]["content"]
```

Run:

```powershell
uv run python -m pytest -q tests/integration/test_workbench_persistence.py
```

Expected before the harness/pinning work is complete: FAIL with a concrete startup, persistence-path or restoration diagnostic; never weaken the test to same-process reload.

- [ ] **Step 4: Pin the proven local Agent Server contract**

Change only these direct dependencies in `pyproject.toml`:

```toml
"langgraph-cli[inmem]==0.4.30",
"langgraph-sdk==0.4.2",
```

Then run:

```powershell
uv lock
uv sync --locked
uv run python -m pytest -q tests/integration/test_workbench_persistence.py tests/test_langgraph_config.py
```

Expected: PASS. The test must observe an on-disk `.langgraph_api` directory inside `tmp_path`; it must not use Docker, Postgres, Assistant Cloud, a frontend cache or a manually supplied graph checkpointer.

- [ ] **Step 5: Run the Agent Server focused and full suites**

```powershell
uv run python -m pytest -q tests/agent tests/test_langgraph_config.py tests/settings tests/integration/test_workbench_persistence.py
uv run python -m pytest -q
```

Expected: PASS, with existing credential-dependent tests skipped only according to their declared markers.

- [ ] **Step 6: Commit the persistence contract**

```powershell
git add apps/backend/agent-server/pyproject.toml apps/backend/agent-server/uv.lock apps/backend/agent-server/tests/fixtures/workbench_deterministic_agent.py apps/backend/agent-server/tests/fixtures/workbench.langgraph.json apps/backend/agent-server/tests/integration/test_workbench_persistence.py apps/backend/agent-server/tests/test_langgraph_config.py
git commit -m "test: prove Workbench thread persistence"
```

---

### Task 5: Define the Tauri Launcher Configuration and Safe Lifecycle Types

**Files:**

- Create: `apps/desktop/src-tauri/.env.example`
- Create: `apps/desktop/src-tauri/src/domain/agent_server.rs`
- Modify: `apps/desktop/src-tauri/src/domain/mod.rs`
- Create: `apps/desktop/src-tauri/src/infrastructure/agent_server_launcher_config.rs`
- Create: `apps/desktop/src-tauri/src/infrastructure/mod.rs`
- Create: `apps/desktop/src-tauri/tests/agent_server_config_tests.rs`

**Interfaces:**

- Consumes: non-secret local launcher values.
- Produces: validated domain types that cannot contain a remote endpoint, executable/argument override, invalid assistant id or unbounded timeout; safe serialized DTOs never include program/cwd/env.

- [ ] **Step 1: Write failing launcher validation tests**

Create tests covering:

```rust
#[test]
fn accepts_the_supported_loopback_launcher_shape() {
    let config = AgentServerLauncherConfig::try_from_values(
        "127.0.0.1",
        "2024",
        "agent",
        "30000",
    )
    .expect("valid config");

    assert_eq!(config.connection().agent_server_url, "http://127.0.0.1:2024");
    assert_eq!(config.connection().assistant_id, "agent");
}

#[test]
fn rejects_remote_hosts_invalid_ports_ids_and_timeouts() {
    assert_category(values_with_host("0.0.0.0"), InvalidLauncherConfig);
    assert_category(values_with_host("example.com"), InvalidLauncherConfig);
    assert_category(values_with_port("0"), InvalidLauncherConfig);
    assert_category(values_with_assistant_id("../agent"), InvalidLauncherConfig);
    assert_category(values_with_timeout("0"), InvalidLauncherConfig);
    assert_category(values_with_timeout("120001"), InvalidLauncherConfig);
}

#[test]
fn public_errors_and_snapshots_do_not_serialize_launcher_internals() {
    let json = serde_json::to_string(&fixture_public_error()).expect("serialize");
    assert!(!json.contains("uv"));
    assert!(!json.contains("workingDirectory"));
    assert!(!json.contains("environment"));
    assert!(!json.contains("controlToken"));
}
```

Run:

```powershell
cd apps\desktop\src-tauri
cargo test --test agent_server_config_tests
```

Expected: FAIL because the domain module does not exist.

- [ ] **Step 2: Add the local launcher example**

Create `.env.example`:

```dotenv
OPENDESIGN_AGENT_SERVER_HOST=127.0.0.1
OPENDESIGN_AGENT_SERVER_PORT=2024
OPENDESIGN_AGENT_SERVER_ASSISTANT_ID=agent
OPENDESIGN_AGENT_SERVER_READINESS_TIMEOUT_MS=30000
```

The actual `.env` is already ignored by the repository's `.env*` rule. It contains no model/provider secret; those remain in `apps/backend/agent-server/.env`.

- [ ] **Step 3: Implement the domain contract**

In `domain/agent_server.rs`, implement:

```rust
#[derive(Debug, Clone, Serialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase")]
pub struct AgentServerConnection {
    pub agent_server_url: String,
    pub assistant_id: String,
}

#[derive(Debug, Clone, Copy, Serialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase")]
pub enum AgentServerErrorCategory {
    InvalidLauncherConfig,
    SpawnFailed,
    ReadinessTimeout,
    ServerExited,
}

#[derive(Debug, Clone, Serialize, PartialEq, Eq)]
#[serde(tag = "phase", rename_all = "camelCase")]
pub enum AgentServerLifecycleSnapshot {
    Stopped,
    Starting,
    WaitingForReadiness,
    Ready { connection: AgentServerConnection },
    Failed { error: AgentServerPublicError },
}

#[derive(Debug, Clone, Serialize, thiserror::Error, PartialEq, Eq)]
#[serde(rename_all = "camelCase")]
#[error("{message}")]
pub struct AgentServerPublicError {
    pub category: AgentServerErrorCategory,
    pub message: String,
    pub retryable: bool,
}
```

`AgentServerLauncherConfig` keeps host/port/timeout private, accepts only `127.0.0.1` or `localhost`, restricts assistant id to `[A-Za-z0-9_-]{1,128}`, and restricts timeout to `1000..=120000` ms. It has no program or arbitrary-args field. It is a pure domain value and performs no environment or filesystem access.

`infrastructure/agent_server_launcher_config.rs` loads `CARGO_MANIFEST_DIR/.env` with `dotenvy`, reads the four launcher keys, and passes those untrusted strings to `AgentServerLauncherConfig::try_from_values`. The production process adapter owns the fixed `uv run langgraph dev` command shape. No config value is serialized or returned to Frontend except the derived safe connection.

Run the test again. Expected: PASS.

- [ ] **Step 4: Verify formatting and commit**

```powershell
cargo fmt --check
cargo test --test agent_server_config_tests
git add apps/desktop/src-tauri/.env.example apps/desktop/src-tauri/src/domain/agent_server.rs apps/desktop/src-tauri/src/domain/mod.rs apps/desktop/src-tauri/src/infrastructure/agent_server_launcher_config.rs apps/desktop/src-tauri/src/infrastructure/mod.rs apps/desktop/src-tauri/tests/agent_server_config_tests.rs
git commit -m "feat: define Agent Server launcher contract"
```

---

### Task 6: Implement Owned Agent Server Spawn, Readiness and Shutdown

**Files:**

- Create: `apps/desktop/src-tauri/src/services/agent_server_lifecycle.rs`
- Modify: `apps/desktop/src-tauri/src/services/process_supervisor.rs`
- Modify: `apps/desktop/src-tauri/src/services/mod.rs`
- Create: `apps/desktop/src-tauri/tests/agent_server_lifecycle_tests.rs`
- Delete after coverage moves: `apps/desktop/src-tauri/tests/agent_server_supervisor_tests.rs`

**Interfaces:**

- Consumes: `AgentServerLauncherConfig` and OS process/readiness ports.
- Produces: one concurrency-safe lifecycle owner with explicit phase transitions, a process-tree guard for owned children, external-server non-ownership and deterministic cleanup.

- [ ] **Step 1: Write failing lifecycle state-machine tests**

Cover these exact cases with fake process and health ports or a test-owned helper server:

```text
Stopped -> Starting -> WaitingForReadiness -> Ready
healthy external server -> Ready without owned child
spawn error -> Failed(SpawnFailed)
deadline -> owned child killed and Failed(ReadinessTimeout)
child exits before readiness -> Failed(ServerExited)
ready owned child exits later -> Failed(ServerExited)
stop owned child -> Stopped and process tree reaped
stop external server -> Stopped locally without killing external process
concurrent start calls -> one spawn and one shared final snapshot
```

Run:

```powershell
cargo test --test agent_server_lifecycle_tests
```

Expected: FAIL because the lifecycle service does not exist.

- [ ] **Step 2: Define testable process and readiness ports**

Keep the ports crate-private and narrow:

```rust
pub(crate) trait AgentServerProcessPort: Send + Sync {
    type Child: AgentServerChild;
    async fn spawn(
        &self,
        config: &AgentServerLauncherConfig,
    ) -> Result<Self::Child, AgentServerDiagnosticError>;
}

pub(crate) trait AgentServerHealthPort: Send + Sync {
    async fn is_ready(&self, address: SocketAddr) -> bool;
}
```

The production process adapter must:

- run the fixed `uv run langgraph dev --config langgraph.json --no-browser --no-reload --host <loopback> --port <port>` command; neither executable nor argument overrides come from `.env`;
- use only `default_agent_server_cwd()` as cwd in this development MVP;
- inherit the Agent Server's own `.env` handling rather than copying model secrets into Tauri;
- attach `ProcessTreeGuard` immediately after spawn;
- keep stdout/stderr bounded and diagnostic-only; never forward raw lines to Frontend in this MVP.

- [ ] **Step 3: Implement the lifecycle service**

`AgentServerLifecycleState` uses `tokio::sync::Mutex`, never holds a standard mutex guard across `await`, and exposes:

```rust
pub async fn start(&self, app: Option<&tauri::AppHandle>)
    -> Result<AgentServerConnection, AgentServerPublicError>;

pub async fn snapshot(&self) -> AgentServerLifecycleSnapshot;

pub async fn stop_owned(&self) -> Result<(), AgentServerPublicError>;
```

Readiness algorithm:

1. if the configured `/ok` already responds with HTTP 200 and `{"ok":true}`, record Ready as external and do not store a child;
2. otherwise spawn once and attach the process-tree guard;
3. emit/store `WaitingForReadiness`;
4. poll every 100 ms until the configured deadline;
5. before each probe call `try_wait`; an exited child maps to `ServerExited`;
6. on timeout, kill/wait the owned child tree and map to `ReadinessTimeout`;
7. on ready, retain the child/guard and start a 250 ms exit monitor tied to the same generation;
8. a stale monitor must not overwrite a newer generation's state.

- [ ] **Step 4: Remove the legacy static Agent Server child path**

Delete from `process_supervisor.rs` only the legacy Agent Server globals/functions superseded by the new service:

- `AGENT_SERVER_CHILD`;
- `spawn_agent_server`;
- `agent_server_child`;
- `tracked_agent_server_is_running`;
- hard-coded port/command assembly that moved to the domain/service.

Keep MCP process supervision and reusable health/process-tree helpers intact. Move the existing default-command assertion into the launcher/process adapter tests and both health-decision cases into the new lifecycle tests, then delete `agent_server_supervisor_tests.rs`; do not leave two Agent Server owners or an obsolete Cargo test target.

- [ ] **Step 5: Run focused lifecycle verification**

```powershell
cargo fmt --check
cargo clippy --all-targets -- -D warnings
cargo test --test agent_server_config_tests --test agent_server_lifecycle_tests
```

Expected: PASS; every helper child and listener is cleaned in `Drop`/`finally` paths.

- [ ] **Step 6: Commit**

```powershell
git add apps/desktop/src-tauri/src/services/agent_server_lifecycle.rs apps/desktop/src-tauri/src/services/process_supervisor.rs apps/desktop/src-tauri/src/services/mod.rs apps/desktop/src-tauri/tests/agent_server_lifecycle_tests.rs apps/desktop/src-tauri/tests/agent_server_supervisor_tests.rs
git commit -m "feat: supervise the local Agent Server"
```

---

### Task 7: Expose Typed Tauri Lifecycle IPC and Exit Cleanup

**Files:**

- Replace: `apps/desktop/src-tauri/src/commands/agent_server.rs`
- Modify: `apps/desktop/src-tauri/src/lib.rs`
- Modify: `apps/desktop/src-tauri/tests/agent_server_command_tests.rs`

**Interfaces:**

- Consumes: `AgentServerLifecycleState`.
- Produces: three narrow commands and one safe lifecycle notification; no general process execution and no chat proxy.

- [ ] **Step 1: Write failing command-boundary tests**

Assert that the composition root registers exactly these Agent Server commands:

```text
start_agent_server
get_agent_server_status
stop_agent_server
```

Assert serialized success/error/event values use camelCase and contain only:

```ts
type AgentServerConnection = {
  agentServerUrl: string;
  assistantId: string;
};

type AgentServerPublicError = {
  category:
    | "invalidLauncherConfig"
    | "spawnFailed"
    | "readinessTimeout"
    | "serverExited";
  message: string;
  retryable: boolean;
};
```

Run:

```powershell
cargo test --test agent_server_command_tests
```

Expected: FAIL because the current command returns `Result<(), String>` and only one command is registered.

- [ ] **Step 2: Implement thin typed commands**

Use Tauri managed state:

```rust
#[tauri::command]
pub async fn start_agent_server(
    app: tauri::AppHandle,
    state: tauri::State<'_, AgentServerLifecycleState>,
) -> Result<AgentServerConnection, AgentServerPublicError> {
    state.start(Some(&app)).await
}

#[tauri::command]
pub async fn get_agent_server_status(
    state: tauri::State<'_, AgentServerLifecycleState>,
) -> AgentServerLifecycleSnapshot {
    state.snapshot().await
}

#[tauri::command]
pub async fn stop_agent_server(
    state: tauri::State<'_, AgentServerLifecycleState>,
) -> Result<(), AgentServerPublicError> {
    state.stop_owned().await
}
```

Every transition emits `opendesign://agent-server-lifecycle` with `AgentServerLifecycleSnapshot`. The command module performs no config parsing, spawn logic, readiness loop or error stringification.

The legacy command's unconditional `bootstrap_first_party_connector` / `sync_agent_mcp_config_for_app` coupling is intentionally removed from Agent Server startup: a plain-text Workbench must not fail because RFEM is unavailable. Existing Provider catalog/lifecycle/config commands and services remain intact, and an already valid `.mcp.json` continues to be consumed by Agent Server at runtime.

- [ ] **Step 3: Manage state and clean only owned processes on exit**

Refactor `lib.rs` to build the application, manage one `AgentServerLifecycleState`, register the three commands in the single `generate_handler!`, and on `RunEvent::Exit` synchronously await `stop_owned()` through Tauri's async runtime before returning.

Do not stop a healthy process that the lifecycle classified as external. Do not add a Frontend-supplied PID, path, command or ownership token.

- [ ] **Step 4: Run focused and complete Tauri verification**

```powershell
cargo fmt --check
cargo clippy --all-targets -- -D warnings
cargo test --test agent_server_config_tests --test agent_server_lifecycle_tests --test agent_server_command_tests
cargo check
cargo test
```

Expected: focused Agent tests and `cargo check` pass. If the existing `mcp_command_tests` binary still exits with `0xc0000139 STATUS_ENTRYPOINT_NOT_FOUND`, record it exactly and do not claim the complete suite passed.

- [ ] **Step 5: Commit**

```powershell
git add apps/desktop/src-tauri/src/commands/agent_server.rs apps/desktop/src-tauri/src/lib.rs apps/desktop/src-tauri/tests/agent_server_command_tests.rs
git commit -m "feat: expose Agent Server lifecycle IPC"
```

---

### Task 8: Replace the Broken Legacy Layout Imports with the Target AppShell and Router

**Files:**

- Modify: `apps/desktop/package.json`
- Modify: `apps/desktop/package-lock.json`
- Create: `apps/desktop/src/app/router/app-router.tsx`
- Create: `apps/desktop/src/app/router/routes.ts`
- Create: `apps/desktop/src/app/shell/app-shell.tsx`
- Create: `apps/desktop/src/app/shell/title-bar.tsx`
- Create: `apps/desktop/src/app/shell/primary-sidebar/primary-sidebar.tsx`
- Create: `apps/desktop/src/app/shell/primary-sidebar/sidebar-header.tsx`
- Create: `apps/desktop/src/app/shell/primary-sidebar/sidebar-unavailable-state.tsx`
- Create: nearest `__tests__/` files for Router/Shell/Sidebar/TitleBar
- Delete after protected-diff reconciliation: `apps/desktop/src/app/router.tsx`
- Delete after protected-diff reconciliation: `apps/desktop/src/app/routes/app/root.tsx`
- Delete: `apps/desktop/src/app/routes/app/workspace.tsx`
- Delete/migrate: legacy tests under `apps/desktop/src/app/routes/app/__tests__/`

**Interfaces:**

- Consumes: target Frontend architecture and the protected root diff from Task 1.
- Produces: a real hash Router, stable AppShell, extensible PrimarySidebar regions and a compilable RouteViewport. It does not yet connect conversation behavior.

- [ ] **Step 1: Intentionally reconcile the protected dependency diff**

Confirm the protected `package.json` diff still contains only the already requested assistant-ui upgrades:

```text
@assistant-ui/react ^0.15.17
@assistant-ui/react-devtools ^1.2.16
@assistant-ui/react-langchain ^0.0.28
@assistant-ui/react-markdown ^0.14.13
assistant-stream ^0.3.40
```

Then add the application Router without discarding those changes:

```powershell
cd apps\desktop
npm install --save-exact react-router-dom@7.18.3
npm ls react react-dom react-router-dom @assistant-ui/react @assistant-ui/react-langchain @langchain/react @langchain/langgraph-sdk
```

Expected: one coherent React 19 dependency tree; no duplicate React; the lockfile retains the protected assistant-ui upgrades plus React Router.

- [ ] **Step 2: Write failing Router and Shell tests**

Tests must assert:

```tsx
expect(screen.getByRole("banner", { name: "窗口标题栏" })).toBeVisible();
expect(screen.getByRole("navigation", { name: "主导航" })).toBeVisible();
expect(screen.getByRole("main", { name: "工作台" })).toBeVisible();
expect(screen.queryByRole("button", { name: "插件" })).toBeNull();
expect(screen.queryByRole("button", { name: "设置" })).toBeNull();
```

Also verify:

- `/` redirects to `/workbench` inside a memory router;
- Sidebar collapse is local UI state and changes width/accessible label;
- `SidebarHeader`, optional navigation/content/footer slots render in stable order;
- TitleBar controls call only the narrow `getCurrentWindow().minimize/maximize/toggleMaximize/close` APIs after user clicks.

Run:

```powershell
npm test -- src/app/router src/app/shell
```

Expected: FAIL because target modules do not exist.

- [ ] **Step 3: Implement the application route model**

`app/router/routes.ts`:

```ts
export const APP_ROUTES = {
  workbench: {
    id: "workbench",
    path: "/workbench",
    label: "工作台",
  },
} as const;

export type AppRouteId = keyof typeof APP_ROUTES;
```

`app/router/app-router.tsx` exports both a production hash router and a testable route factory:

```tsx
export function createAppRoutes() {
  return [
    {
      element: <AppShell />,
      children: [
        { index: true, element: <Navigate replace to={APP_ROUTES.workbench.path} /> },
        { path: APP_ROUTES.workbench.path, element: <WorkbenchRoute /> },
      ],
    },
  ] satisfies RouteObject[];
}

const router = createHashRouter(createAppRoutes());

export function AppRouter() {
  return <RouterProvider router={router} />;
}
```

Do not add route entries for future pages.

- [ ] **Step 4: Implement AppShell and PrimarySidebar as stable regions**

`AppShell` renders:

```text
TitleBar
body
├── PrimarySidebar
└── RouteViewport -> Outlet
```

`PrimarySidebar` accepts explicit `header`, `navigation`, `content` and optional `footer` slots. In this task the actual content is:

- header: OpenDesign identity and collapse control;
- navigation: disabled New Conversation row labeled `正在连接…`;
- content: `SidebarUnavailableState` labeled `对话历史将在 Agent Server 就绪后显示`;
- footer: omitted; no inactive Settings entry is rendered.

Use 248 px expanded and 56 px collapsed widths from Task 2. The collapse button remains keyboard reachable with visible focus.

- [ ] **Step 5: Reconcile and remove the protected legacy root**

Before deletion, confirm its only uncommitted behavioral change is the current assistant-ui client call:

```ts
aui.threads.switchToNewThread();
```

Record that exact API in Task 12's `NewConversationButton` test. Then remove the old root/workspace and their obsolete tests; do not restore `components/layouts/*`.

- [ ] **Step 6: Restore the TypeScript baseline**

```powershell
npm run typecheck
npm test -- src/app/router src/app/shell
npm run build
```

Expected: PASS. No import of `@/components/layouts/` remains:

```powershell
rg -n "components/layouts" src
```

Expected: no matches.

- [ ] **Step 7: Commit**

```powershell
git add apps/desktop/package.json apps/desktop/package-lock.json apps/desktop/src/app/router apps/desktop/src/app/shell apps/desktop/src/app/router.tsx apps/desktop/src/app/routes/app
git commit -m "feat: establish the Desktop AppShell"
```

---

### Task 9: Implement the Workbench Route and Empty ArtifactPane Split View

**Files:**

- Create: `apps/desktop/src/app/routes/workbench/workbench-route.tsx`
- Create: `apps/desktop/src/app/routes/workbench/workbench-page.tsx`
- Create: `apps/desktop/src/app/routes/workbench/workbench-header.tsx`
- Create: `apps/desktop/src/app/routes/workbench/workbench-responsive-state.ts`
- Create: `apps/desktop/src/app/routes/workbench/__tests__/workbench-page.test.tsx`
- Create: `apps/desktop/src/features/artifacts/ui/artifact-pane.tsx`
- Create: `apps/desktop/src/features/artifacts/__tests__/artifact-pane.test.tsx`
- Modify: `apps/desktop/src/app/router/app-router.tsx`

**Interfaces:**

- Consumes: AppShell RouteViewport and Task 3 Screen dimensions.
- Produces: Workbench page-level composition with a center conversation slot and optional right empty pane. Conversation and Artifacts do not import each other.

- [ ] **Step 1: Write failing Workbench/Artifact behavior tests**

Tests must cover:

- WorkbenchHeader displays current title fallback `新对话` and an ArtifactPane toggle;
- ArtifactPane is open by default at a mocked 1440 px viewport and closed by default at 1024 px;
- opening, closing and keyboard resizing work;
- pane constraints are 280–560 px; center panel has a 560 px minimum;
- the 8 px separator has `role="separator"` and a 1 px visible rule;
- closing/reopening during the same mount remembers the latest width;
- remount does not read or write localStorage;
- ArtifactPane contains an empty-state label and no artifact data/file/tool/approval labels.

Run:

```powershell
npm test -- src/app/routes/workbench src/features/artifacts
```

Expected: FAIL because the modules do not exist.

- [ ] **Step 2: Implement the Artifacts Feature shell**

`ArtifactPane` is a presentational feature component:

```tsx
type ArtifactPaneProps = {
  readonly onClose: () => void;
};

export function ArtifactPane({ onClose }: ArtifactPaneProps) {
  return (
    <aside aria-label="产物区域" className="flex h-full min-w-0 flex-col">
      <header>{/* title + close button */}</header>
      <div className="grid flex-1 place-items-center">
        <p>相关产物将在这里打开</p>
      </div>
    </aside>
  );
}
```

It receives no thread/runtime/Graph state and defines no artifact type.

- [ ] **Step 3: Implement Workbench Split View with the installed panel library**

Use `Group`, `Panel`, `Separator` and `usePanelRef` from `react-resizable-panels@4.12.2`:

```tsx
<Group orientation="horizontal" id="workbench-split">
  <Panel id="conversation" minSize="560px">
    {conversation}
  </Panel>
  {artifactPaneOpen && (
    <>
      <Separator className="w-2 ... before:w-px" />
      <Panel
        id="artifacts"
        defaultSize="360px"
        minSize="280px"
        maxSize="560px"
        groupResizeBehavior="preserve-pixel-size"
      >
        <ArtifactPane onClose={closeArtifactPane} />
      </Panel>
    </>
  )}
</Group>
```

`workbench-responsive-state.ts` owns one `matchMedia("(max-width: 1199px)")` helper. It determines only the initial open state; it must not force-close a pane after the user explicitly opens it during the session.

- [ ] **Step 4: Keep page composition in app**

`WorkbenchRoute` passes an explicit, tested `ConversationUnavailableSurface` into `WorkbenchPage` until Task 12 replaces that slot with `ConversationSurface`. The page owns pane open/width state and imports `ArtifactPane`; the Artifacts Feature never imports Conversation.

- [ ] **Step 5: Verify responsive layout**

```powershell
npm run typecheck
npm test -- src/app/routes/workbench src/features/artifacts
npm run build-storybook
```

Expected: PASS. Render/capture the Workbench story or test harness at 1440×900 and 1024×720; confirm no horizontal overflow or unreadable center width.

- [ ] **Step 6: Commit**

```powershell
git add apps/desktop/src/app/routes/workbench apps/desktop/src/features/artifacts apps/desktop/src/app/router/app-router.tsx
git commit -m "feat: add the Workbench split view"
```

---

### Task 10: Project Tauri Lifecycle into a Frontend Bootstrap Boundary

**Files:**

- Create: `apps/desktop/src/app/bootstrap/agent-server-control-plane.ts`
- Create: `apps/desktop/src/app/bootstrap/desktop-bootstrap-context.ts`
- Create: `apps/desktop/src/app/bootstrap/desktop-bootstrap-provider.tsx`
- Create: `apps/desktop/src/app/bootstrap/__tests__/agent-server-control-plane.test.ts`
- Create: `apps/desktop/src/app/bootstrap/__tests__/desktop-bootstrap-provider.test.tsx`
- Modify: `apps/desktop/src/app/app.tsx`
- Modify: `apps/desktop/src/app/providers/app-providers.tsx`
- Modify: `apps/desktop/src/main.tsx`
- Delete: `apps/desktop/src/config/env.ts`
- Delete: `apps/desktop/src/config/__tests__/env.test.ts`
- Delete: `apps/desktop/.env.example`

**Interfaces:**

- Consumes: the three Tauri commands and `opendesign://agent-server-lifecycle` event from Task 7.
- Produces: a runtime-validated, injectable bootstrap state used by Shell and Conversation runtime. It exposes only safe URL/id/status/error values.

- [ ] **Step 1: Write failing runtime-validation tests**

Tests must reject:

- unknown lifecycle phase;
- non-loopback or non-HTTP `agentServerUrl`;
- empty/invalid `assistantId`;
- unknown error category;
- error values containing unexpected nested launcher data;
- malformed Tauri event payload even if TypeScript says it is valid.

Tests must accept only the exact union:

```ts
type AgentServerLifecycleSnapshot =
  | { phase: "stopped" }
  | { phase: "starting" }
  | { phase: "waitingForReadiness" }
  | { phase: "ready"; connection: AgentServerConnection }
  | { phase: "failed"; error: AgentServerPublicError };
```

Run:

```powershell
npm test -- src/app/bootstrap
```

Expected: FAIL because the parser/control-plane does not exist.

- [ ] **Step 2: Implement one centralized control-plane adapter**

`AgentServerControlPlane` exposes:

```ts
export type AgentServerControlPlane = {
  start(): Promise<AgentServerConnection>;
  getStatus(): Promise<AgentServerLifecycleSnapshot>;
  stop(): Promise<void>;
  subscribe(
    listener: (snapshot: AgentServerLifecycleSnapshot) => void,
  ): Promise<() => void>;
};
```

The production implementation is the only Frontend module that imports `invoke`/`listen` from `@tauri-apps/api`. Every response/event passes a handwritten narrow runtime parser before it reaches React. Component files never call raw `invoke`.

- [ ] **Step 3: Write failing provider transition/retry tests**

Using an injected fake control plane, assert:

```text
mount -> booting -> startingAgentServer -> waitingForReadiness -> ready
invalid config -> failed(invalidLauncherConfig)
spawn failure -> failed(spawnFailed)
readiness timeout -> failed(readinessTimeout)
server exit event -> failed(serverExited)
retry first queries current status, then starts only when not already ready
unmount unsubscribes event listener
```

The ready state contains only the safe connection. Retry must not submit or replay a conversation message.

- [ ] **Step 4: Implement DesktopBootstrapProvider**

Expose this app-owned union:

```ts
export type DesktopBootstrapState =
  | { phase: "booting" }
  | { phase: "startingAgentServer" }
  | { phase: "waitingForReadiness" }
  | { phase: "ready"; connection: AgentServerConnection }
  | { phase: "failed"; error: DesktopBootstrapError };

export type DesktopBootstrapContextValue = {
  readonly state: DesktopBootstrapState;
  readonly lastReadyConnection?: AgentServerConnection;
  readonly retry: () => Promise<void>;
};
```

The provider updates `state` and `lastReadyConnection` atomically whenever a validated Ready snapshot arrives. It retains only this safe URL/id projection across a later failure; it does not retain messages or Agent state. `retry()` implements query-before-start and is a context operation, not a lifecycle-state field. The provider does not call `stop()` on React unmount; Tauri owns application-exit cleanup, and React StrictMode remounts must not kill/restart the server.

- [ ] **Step 5: Replace Vite connection configuration**

Refactor composition to:

```tsx
<ThemeProvider>
  <DesktopBootstrapProvider controlPlane={controlPlane}>
    {children}
  </DesktopBootstrapProvider>
</ThemeProvider>
```

`App` accepts an optional injected control plane for tests and otherwise uses the production Tauri adapter. Remove `readAppConfig`, `VITE_LANGGRAPH_API_URL`, `VITE_LANGGRAPH_ASSISTANT_ID` and their `.env.example`; model/backend configuration remains in local Tauri/Agent Server files.

- [ ] **Step 6: Verify**

```powershell
npm run typecheck
npm test -- src/app/bootstrap src/app/__tests__/app.test.tsx
npm run build
rg -n "VITE_LANGGRAPH|invoke\(" src --glob '!src/app/bootstrap/agent-server-control-plane.ts'
```

Expected: PASS and no matches for `VITE_LANGGRAPH`; no raw `invoke` outside the centralized adapter.

- [ ] **Step 7: Commit**

```powershell
git add apps/desktop/src/app/bootstrap apps/desktop/src/app/app.tsx apps/desktop/src/app/providers/app-providers.tsx apps/desktop/src/main.tsx apps/desktop/src/config apps/desktop/.env.example
git commit -m "feat: bootstrap the Desktop Agent Server"
```

---

### Task 11: Install Official assistant-ui Sources and Build the Conversation Runtime Compatibility Layer

**Files:**

- Modify: `apps/desktop/package.json` and `package-lock.json` only if the registry CLI declares a dependency change
- Create/modify only through CLI first: manifest-resolved files under `apps/desktop/src/components/assistant-ui/elements/` and `utils/`
- Create: `apps/desktop/src/features/conversation/api/agent-server-client.ts`
- Create: `apps/desktop/src/features/conversation/api/agent-server-thread-list-adapter.ts`
- Create: `apps/desktop/src/features/conversation/api/thread-metadata.ts`
- Create: `apps/desktop/src/features/conversation/runtime/conversation-runtime-boundary.tsx`
- Create: `apps/desktop/src/features/conversation/runtime/conversation-availability.ts`
- Create: corresponding `apps/desktop/src/features/conversation/__tests__/` contract tests
- Create: `apps/desktop/src/app/providers/conversation-runtime-provider.tsx`
- Modify: `apps/desktop/src/app/providers/app-providers.tsx`

**Interfaces:**

- Consumes: ready `AgentServerConnection`, LangGraph SDK thread API and official assistant-ui runtime.
- Produces: one ready-only `AssistantRuntimeProvider`, one isolated `RemoteThreadListAdapter`, deterministic titles and registry-installed Thread/StreamingText source.

- [ ] **Step 1: Re-run manifest inspection and install exactly what the CLI resolves**

```powershell
cd apps\desktop
npx shadcn@latest view "@assistant-ui/thread"
npx shadcn@latest view "@assistant-ui/elements-streaming-text"
npx shadcn@latest add "@assistant-ui/thread"
npx shadcn@latest add "@assistant-ui/elements-streaming-text"
git status --short
git diff -- src/components/assistant-ui src/components/ui package.json package-lock.json
```

Expected from the verified manifest at Plan authoring time:

```text
src/components/assistant-ui/elements/
├── attachment.aui.tsx
├── file.tsx
├── follow-up-suggestions.aui.tsx
├── image.tsx
├── markdown-text.tsx
├── reasoning.aui.tsx
├── streaming-text.tsx
├── thread.aui.tsx
├── tool-fallback.aui.tsx
├── tool-group.aui.tsx
└── tooltip-icon-button.tsx
src/components/assistant-ui/utils/
└── range.ts
```

Execution update (2026-08-30): the live `shadcn@4.19.0 view` still declares
the nested paths above, but the exact `npx shadcn@latest add
"@assistant-ui/thread"` command resolved the dependency files into
`src/components/*.tsx`, two dependency hooks into `src/hooks/`, and the
registry CSS additions into `src/index.css`. This live add result is the path
authority for this task. Preserve both the view manifest and add output as
evidence; do not move or recreate those registry files. Application/Feature
imports and composition must adapt to the installed locations. The exact final
file list is recorded in the Task 11 report after both required add commands.
The second exact add command resolved `streaming-text.tsx` to
`src/components/streaming-text.tsx` and its range helper to `src/lib/range.ts`.

The actual `git diff` is authoritative. If files land elsewhere or the manifest changes, stop, update this task and re-review; do not move or recreate them manually. Existing `components/ui` files may be reused or CLI-updated only when the manifest says so.

- [ ] **Step 2: Write failing deterministic-title tests**

Tests for `titleFromMessages` must cover:

- first user text wins;
- whitespace becomes one single-line separator;
- empty/no user text returns `新对话`;
- exactly 48 Unicode graphemes has no ellipsis;
- 49 graphemes returns first 48 plus `…`;
- a family emoji/combining mark is never split.

Implementation contract:

```ts
const GRAPHEME_SEGMENTER = new Intl.Segmenter("zh-Hans", {
  granularity: "grapheme",
});

function truncateTitle(value: string) {
  const graphemes = Array.from(
    GRAPHEME_SEGMENTER.segment(value),
    ({ segment }) => segment,
  );
  return graphemes.length <= 48
    ? value
    : `${graphemes.slice(0, 48).join("")}…`;
}
```

- [ ] **Step 3: Migrate and narrow the Agent Server thread adapter**

Move the proven logic from `features/chat/api` into `features/conversation/api`, preserving:

```text
list       -> threads.search(sortBy updated_at, desc, cursor pagination)
initialize -> threads.create; remoteId === externalId === thread_id
fetch      -> threads.get
generateTitle -> deterministic local title, metadata update, assistant stream result
```

The adapter may implement interface-required rename/archive/unarchive/delete methods, but product UI must not expose them. Metadata updates preserve unknown fields. Invalid remote IDs and external payloads are rejected with safe errors.

Contract tests must prove no request targets Assistant Cloud and that the adapter object remains referentially stable when the SDK client is unchanged.

- [ ] **Step 4: Write failing runtime-boundary tests**

Mock `useStreamRuntime` and assert:

- unavailable bootstrap renders children without `AssistantRuntimeProvider` and reports disabled Conversation capability;
- ready bootstrap calls `useStreamRuntime` with only `apiUrl`, `assistantId`, `unstable_threadListAdapter` and `unstable_allowCancellation: true`;
- after the first ready state, a later bootstrap failure keeps the same runtime mounted, reports degraded capability and preserves already-rendered messages;
- `cloud`, attachment adapters, custom `stream`, custom `create`, custom `load` and custom message store are absent;
- Sidebar and Workbench children are under the same provider instance;
- a changed connection remounts/recreates the runtime once; unrelated app UI does not.

- [ ] **Step 5: Implement the capability-scoped runtime boundary**

The Feature boundary accepts a narrow feature-owned config and availability prop; it does not import `app/bootstrap`:

```ts
export type ConversationRuntimeConfig = {
  readonly apiUrl: string;
  readonly assistantId: string;
};

export type ConversationAvailability =
  | { status: "unavailable"; retry?: () => void }
  | { status: "ready" }
  | { status: "degraded"; retry: () => void };
```

Use an app-owned wrapper and a split Feature component so hooks are never conditional:

```tsx
export function AppConversationRuntimeProvider({ children }: PropsWithChildren) {
  const {
    state: bootstrap,
    lastReadyConnection,
    retry,
  } = useDesktopBootstrap();
  const connection =
    bootstrap.phase === "ready" ? bootstrap.connection : lastReadyConnection;

  if (!connection) {
    return (
      <ConversationRuntimeBoundary
        availability={{ status: "unavailable", retry }}
      >
        {children}
      </ConversationRuntimeBoundary>
    );
  }

  return (
    <ConversationRuntimeBoundary
      runtimeConfig={{
        apiUrl: connection.agentServerUrl,
        assistantId: connection.assistantId,
      }}
      availability={
        bootstrap.phase === "ready"
          ? { status: "ready" }
          : { status: "degraded", retry }
      }
    >
      {children}
    </ConversationRuntimeBoundary>
  );
}

export function ConversationRuntimeBoundary({
  runtimeConfig,
  availability,
  children,
}: ConversationRuntimeBoundaryProps) {
  if (!runtimeConfig) {
    return (
      <ConversationAvailabilityProvider value={availability}>
        {children}
      </ConversationAvailabilityProvider>
    );
  }

  return (
    <ReadyConversationRuntime
      key={`${runtimeConfig.apiUrl}|${runtimeConfig.assistantId}`}
      runtimeConfig={runtimeConfig}
      availability={availability}
    >
      {children}
    </ReadyConversationRuntime>
  );
}

function ReadyConversationRuntime({
  runtimeConfig,
  availability,
  children,
}: ReadyProps) {
  const client = useMemo(
    () => createAgentServerClient(runtimeConfig.apiUrl),
    [runtimeConfig.apiUrl],
  );
  const adapter = useMemo(
    () => createAgentServerThreadListAdapter(client.threads),
    [client],
  );
  const runtime = useStreamRuntime({
    apiUrl: runtimeConfig.apiUrl,
    assistantId: runtimeConfig.assistantId,
    unstable_threadListAdapter: adapter,
    unstable_allowCancellation: true,
  });

  return (
    <ConversationAvailabilityProvider value={availability}>
      <AssistantRuntimeProvider runtime={runtime}>{children}</AssistantRuntimeProvider>
    </ConversationAvailabilityProvider>
  );
}
```

Compose providers as:

```text
ThemeProvider
└── DesktopBootstrapProvider
    └── AppConversationRuntimeProvider
        └── ConversationRuntimeBoundary
            └── AppRouter / AppShell
```

Add an import-boundary assertion: nothing under `src/features/conversation/**` may import `@/app/**`.

- [ ] **Step 6: Verify runtime and adapter contracts**

```powershell
npm run typecheck
npm test -- src/features/conversation
npm run build
```

Expected: PASS; no `assistant-cloud` package/request; no attachment adapter; no second selected-thread/message store.

- [ ] **Step 7: Commit registry and runtime files**

Use `git status --short` to stage the exact manifest output plus this task's feature/provider files. Do not stage unrelated protected files.

```powershell
git add apps/desktop/package.json apps/desktop/package-lock.json apps/desktop/src/components/assistant-ui/elements apps/desktop/src/components/assistant-ui/utils apps/desktop/src/components/ui apps/desktop/src/features/conversation apps/desktop/src/app/providers/app-providers.tsx apps/desktop/src/app/providers/conversation-runtime-provider.tsx
git commit -m "feat: connect the assistant-ui LangChain runtime"
```

---

### Task 12: Compose the MVP Conversation Surface and Sidebar Thread History

**Files:**

- Modify: CLI-installed `apps/desktop/src/components/thread.aui.tsx` only through reviewed project-owned slot changes (live shadcn 4.19.0 output; do not move/recreate)
- Modify: CLI-installed `apps/desktop/src/components/streaming-text.tsx` only for the OpenDesign semantic accent token and reduced-motion classes (live shadcn 4.19.0 output; do not move/recreate)
- Create: `apps/desktop/src/features/conversation/ui/new-conversation-button.tsx`
- Create: `apps/desktop/src/features/conversation/ui/thread-history-section.tsx`
- Create: `apps/desktop/src/features/conversation/ui/conversation-surface.tsx`
- Create: `apps/desktop/src/features/conversation/ui/conversation-message.tsx`
- Create: `apps/desktop/src/features/conversation/ui/conversation-composer.tsx`
- Create: `apps/desktop/src/features/conversation/ui/assistant-text-part.tsx`
- Create: `apps/desktop/src/features/conversation/ui/conversation-status-alert.tsx`
- Create: `apps/desktop/src/features/conversation/runtime/conversation-error.ts`
- Create/modify: nearest Conversation component tests
- Modify: `apps/desktop/src/app/router/app-router.tsx`
- Modify: `apps/desktop/src/app/shell/app-shell.tsx`
- Modify: `apps/desktop/src/app/routes/workbench/workbench-route.tsx`
- Modify: `apps/desktop/src/app/routes/workbench/workbench-header.tsx`

**Interfaces:**

- Consumes: one assistant-ui Runtime, registry Thread/StreamingText and Workbench slots.
- Produces: New Conversation + active Thread History in the global Sidebar; title, timeline and bottom Composer in the center; no extra product modes or hidden Agent state.

- [ ] **Step 1: Write failing product-scope tests before adapting the registry Thread**

Render the ready Workbench with an assistant-ui test runtime and assert:

```tsx
expect(screen.getByRole("button", { name: "新对话" })).toBeEnabled();
expect(screen.getByRole("navigation", { name: "对话历史" })).toBeVisible();
expect(screen.getByRole("region", { name: "当前对话" })).toBeVisible();
expect(screen.getByRole("textbox", { name: "发送消息" })).toBeEnabled();

for (const name of [
  "添加附件",
  "语音输入",
  "选择模型",
  "编辑消息",
  "重新生成",
  "归档",
  "删除",
  "搜索对话",
]) {
  expect(screen.queryByRole("button", { name })).toBeNull();
}
```

Also assert no `插件` or `设置` navigation item and no `已归档` section.

Run:

```powershell
npm test -- src/features/conversation src/app/shell src/app/routes/workbench
```

Expected: FAIL because product composition is not wired and the stock Thread exposes broader controls.

- [ ] **Step 2: Add narrow product slots to the project-owned registry Thread**

Do not rewrite the installed source from memory. Starting from the CLI file, extend `ThreadComponents` with:

```ts
export type ThreadComponents = {
  AssistantMessage?: ComponentType | undefined;
  UserMessage?: ComponentType | undefined;
  Composer?: ComponentType<{ autoFocus: boolean }> | undefined;
  Welcome?: ComponentType | undefined;
  ToolFallback?: ToolCallMessagePartComponent | undefined;
  ToolGroup?: ComponentType<PropsWithChildren<{ group: ThreadGroupPart }>> | undefined;
  ReasoningGroup?: ComponentType<PropsWithChildren<{ group: ThreadGroupPart }>> | undefined;
};
```

Use these slots at the existing message/composer dispatch points. Do not add Workbench imports, bootstrap logic, thread-list logic or ArtifactPane logic to the registry file. Add a component test proving the default Thread still renders and every supplied slot replaces exactly one section.

- [ ] **Step 3: Implement the product-owned message and Composer components**

`ConversationMessage` components use assistant-ui primitives directly:

- User: text parts only, no attachments, edit action or branch picker.
- Assistant: text parts, copy action and message error; every non-text part routes to `UnsupportedMessagePart`.
- Composer: `ComposerPrimitive.Input`, Send and Cancel only; Cancel remains the official runtime cancellation path, which `useStreamRuntime` maps to `useStream().stop()`.
- Welcome: one OpenDesign empty-state heading with no suggestion chips.

`AssistantTextPart` uses the registry Element while running and Markdown after completion:

```tsx
export const AssistantTextPart: TextMessagePartComponent = ({ text, status }) => {
  const segments = useMemo(() => [{ text }], [text]);
  const count = useMemo(
    () => Math.max(0, text.trim().split(/\s+/u).filter(Boolean).length),
    [text],
  );

  if (status.type === "running") {
    return (
      <StreamingText
        segments={segments}
        count={count}
        streaming
        className="min-h-0 max-w-none text-base text-foreground"
      />
    );
  }

  return <MarkdownText />;
};
```

Restyle StreamingText's tint/caret from hard-coded blue to the OpenDesign accent token in the project-owned registry file. Preserve `motion-reduce:animate-none` and `motion-reduce:transition-none`. Do not create a second Markdown renderer or enable raw HTML.

- [ ] **Step 4: Implement the custom Thread History without future actions**

Use `ThreadListPrimitive.Root`, `ThreadListPrimitive.Items`, `ThreadListItemPrimitive.Root/Trigger/Title` and `ThreadListPrimitive.LoadMore`. Do not mount the registry `ThreadList`, because its built-in search/rename/archive/delete UI exceeds this MVP.

Each active row uses `aria-current`, keyboard focus and `ThreadListItemPrimitive.Title fallback="新对话"`. The section remains flat in adapter-provided updated order. `LoadMore` appears only when the runtime reports another page.

`NewConversationButton` uses the protected current client API:

```tsx
const aui = useAui();

return (
  <Button onClick={() => aui.threads.switchToNewThread()}>
    新对话
  </Button>
);
```

The unavailable variant is a disabled button and never calls `useAui` outside a runtime provider.

- [ ] **Step 5: Implement title and Product composition at app level**

`WorkbenchHeader` reads the current title only inside a ready/degraded runtime consumer:

```ts
const title = useAuiState((state) =>
  state.threads.threadItems.find(
    (item) => item.id === state.threads.mainThreadId,
  )?.title ?? "新对话",
);
```

Update app composition so:

- AppShell's Sidebar slots receive `NewConversationButton` and `ThreadHistorySection`;
- WorkbenchRoute passes `ConversationSurface` into WorkbenchPage;
- WorkbenchHeader receives the runtime-backed title and ArtifactPane toggle;
- unavailable bootstrap renders the same shell with disabled conversation consumers.

- [ ] **Step 6: Normalize error and unsupported state without leaking diagnostics**

`conversation-error.ts` defines:

```ts
export type ConversationFailure =
  | { category: "connectionLost"; retryable: true }
  | { category: "runFailed"; retryable: true }
  | { category: "unsupportedAgentState"; retryable: false };
```

Safely narrow `useLangChainError(): unknown`; never show `String(error)` directly. `useLangChainInterrupts()` or `useLangChainToolCalls()` returning a non-empty collection produces `unsupportedAgentState`. The assistant part dispatcher also renders an accessible unsupported alert for reasoning, tool, data, file or image parts.

Wrap the Thread in a disabled `fieldset` while bootstrap is degraded, a connection/run error is active, or unsupported state is pending. Already-rendered messages remain visible because Task 11 keeps the last ready runtime mounted; no message copy/store is created.

- [ ] **Step 7: Run UI and accessibility tests**

Tests must prove:

- New Conversation does not create a remote thread until the first send;
- active Thread History switches runtime thread;
- title fallback and metadata title display correctly;
- composer stays at the center bottom and message viewport is independently scrollable;
- user scrolling away from bottom is not forcibly reset by a later chunk;
- Stop invokes runtime cancellation;
- `prefers-reduced-motion` disables animation but not streamed text;
- unsupported tool/interrupt/part produces `role="alert"` and disables Composer;
- booting/failure state remains keyboard readable.

Run:

```powershell
npm run typecheck
npm test -- src/features/conversation src/app/shell src/app/routes/workbench
npm run build-storybook
```

Expected: PASS.

- [ ] **Step 8: Commit**

```powershell
git add apps/desktop/src/components/thread.aui.tsx apps/desktop/src/components/streaming-text.tsx apps/desktop/src/features/conversation apps/desktop/src/app/router/app-router.tsx apps/desktop/src/app/shell apps/desktop/src/app/routes/workbench
git commit -m "feat: compose the Workbench conversation UI"
```

---

### Task 13: Verify Runtime Hydration, Recovery and Remove Superseded Chat Sources

**Files:**

- Create/modify: `apps/desktop/src/features/conversation/__tests__/conversation-runtime-integration.test.tsx`
- Create/modify: `apps/desktop/src/features/conversation/__tests__/conversation-recovery.test.tsx`
- Delete after import/protected-diff audit: `apps/desktop/src/features/chat/**`
- Delete after import/protected-diff audit: superseded root files/tests/stories directly under `apps/desktop/src/components/assistant-ui/`
- Modify: any remaining import sites found by the deletion audit

**Interfaces:**

- Consumes: real `useStreamRuntime` with an MSW LangGraph API fixture.
- Produces: component-level vertical proof for create/switch/continue/hydrate/stop/failure/retry and a single unambiguous assistant-ui source layout.

- [ ] **Step 1: Build an MSW Agent Server fixture with authoritative thread state**

The fixture owns:

- `POST /threads/search`;
- `POST /threads`;
- `GET /threads/:threadId`;
- `GET /threads/:threadId/state`;
- `POST /threads/:threadId/history`;
- runtime stream/command endpoints used by the locked SDK;
- per-thread `values.messages`, metadata and updated timestamps;
- a controllable SSE stream and abort path.

Do not mock assistant-ui state. The tests must render the real `ConversationRuntimeBoundary` and official runtime.

- [ ] **Step 2: Write and pass the thread lifecycle integration cases**

Cover:

```text
new local thread shell -> first send creates exactly one Agent Server thread
Enter and Send racing -> still one initialization/run
second thread -> switch in Sidebar -> independent messages
existing thread -> state hydration -> continue without replacement
metadata title absent -> deterministic first-message title update
provider remount/page reload -> thread list and messages rehydrate from server fixture
no request contains assistant-cloud
```

Run:

```powershell
npm test -- src/features/conversation/__tests__/conversation-runtime-integration.test.tsx
```

Expected: PASS.

- [ ] **Step 3: Write and pass stop/loss/retry cases**

Cover:

- a long SSE answer becomes visible incrementally;
- Stop aborts the active stream and renders a stopped state;
- a simulated transport loss retains received content and disables Composer;
- explicit Retry calls `aui.threads.reload()` and `aui.threads.reloadMainThread()` after connectivity is restored;
- Retry never invokes append/startRun for the last user message;
- a Tauri `serverExited` event moves bootstrap to degraded while the same runtime/messages stay mounted;
- a new Ready event re-enables consumers after authoritative hydration.

Run:

```powershell
npm test -- src/features/conversation/__tests__/conversation-recovery.test.tsx
```

Expected: PASS.

- [ ] **Step 4: Audit protected legacy diffs before deletion**

```powershell
git diff -- apps/desktop/src/components/assistant-ui/thread.tsx apps/desktop/src/features/chat/components/chat-composer.tsx
rg -n "features/chat|components/assistant-ui/(thread|thread-list|markdown-text|attachment|model-selector|reasoning|tool-)" apps/desktop/src --glob '!components/assistant-ui/elements/**'
```

Map every protected change to its replacement:

| Protected change | Replacement evidence |
| --- | --- |
| `aui.threads.switchToNewThread()` | `new-conversation-button.tsx` test |
| current composer first-send/error retention behavior | runtime integration and recovery tests |
| current assistant-ui API/type upgrades in old Thread | CLI-installed `thread.aui.tsx` typecheck |

If a protected behavior has no replacement evidence, add the evidence before deleting anything.

- [ ] **Step 5: Remove only superseded, unreferenced sources**

Delete `features/chat/**` after all imports have moved. Delete old root-level assistant-ui source/tests/stories only when each active import points to the CLI-installed `elements/` source or a Conversation product component. Keep any genuinely reused independent component, but move nothing into `elements/` manually.

Expected directory boundary:

```text
src/components/assistant-ui/
├── elements/
└── utils/        # only because the registry generated it
```

- [ ] **Step 6: Run the complete Frontend suite and source-boundary audit**

```powershell
npm run typecheck
npm test
npm run lint
npm run format:check
npm run build
rg -n "features/chat|VITE_LANGGRAPH|assistant-cloud|components/layouts" src
```

Expected: all commands pass and the final `rg` has no matches. If format check reports pre-existing unrelated files, format only task-owned files and report the remainder; do not bulk-format the repository.

- [ ] **Step 7: Commit**

```powershell
git add apps/desktop/src/features/conversation apps/desktop/src/features/chat apps/desktop/src/components/assistant-ui apps/desktop/src/app
git commit -m "refactor: retire the legacy chat surface"
```

---

### Task 14: Add the Deterministic Workbench E2E and Run the Real Desktop Smoke Test

**Files:**

- Modify: `apps/desktop/package.json`
- Modify: `apps/desktop/package-lock.json` only if scripts/dependencies change it
- Modify: `apps/desktop/playwright.config.ts`
- Create: `apps/desktop/tests/e2e/workbench-mvp.spec.ts`
- Delete: `apps/desktop/tests/e2e/task-catalog.spec.ts`
- Create: `apps/desktop/src/app/bootstrap/e2e-agent-server-control-plane.ts`
- Modify: `apps/desktop/src/main.tsx`
- Create/modify: tests for the E2E-only control-plane gate

**Interfaces:**

- Consumes: deterministic graph from Task 4 and production Frontend runtime/UI.
- Produces: repeatable browser vertical coverage plus a separately recorded real Tauri/model smoke result. The E2E substitutes only the Tauri control-plane boundary; Rust lifecycle is already covered by Tasks 6–7.

- [ ] **Step 1: Add an explicit E2E-only control-plane seam**

`e2e-agent-server-control-plane.ts` returns a ready connection from `VITE_E2E_AGENT_SERVER_URL` only when `import.meta.env.MODE === "e2e"`. In any other mode it throws and cannot replace Tauri.

`main.tsx` selects:

```ts
const controlPlane =
  import.meta.env.MODE === "e2e"
    ? createE2eAgentServerControlPlane(import.meta.env.VITE_E2E_AGENT_SERVER_URL)
    : createTauriAgentServerControlPlane();
```

Add `dev:e2e: "vite --mode e2e --port 1420 --strictPort"`. Unit tests must prove production/default mode never reads the E2E URL.

- [ ] **Step 2: Configure two Playwright web servers**

Use Playwright's array form:

```ts
webServer: [
  {
    command:
      "uv run --project ../.. langgraph dev --config workbench.langgraph.json --no-browser --no-reload --host 127.0.0.1 --port 8123",
    cwd: "../backend/agent-server/tests/fixtures",
    url: "http://127.0.0.1:8123/ok",
    reuseExistingServer: false,
    env: { ...process.env, LANGSMITH_TRACING: "false" },
  },
  {
    command: "npm run dev:e2e",
    cwd: ".",
    url: "http://127.0.0.1:1420",
    reuseExistingServer: false,
    env: {
      ...process.env,
      VITE_E2E_AGENT_SERVER_URL: "http://127.0.0.1:8123",
    },
  },
],
```

The deterministic server writes only ignored local test persistence. Playwright must terminate both process groups after the suite.

- [ ] **Step 3: Write the failing product-path E2E**

`workbench-mvp.spec.ts` must verify in one isolated test context:

1. page opens in Ready state without a Settings step;
2. empty Workbench has New Conversation, Thread History, center Composer and empty ArtifactPane;
3. first text receives visible incremental deterministic output;
4. a second thread can be created, and switching restores each thread's messages;
5. page reload restores the two threads and current history from Agent Server;
6. a long answer can be stopped;
7. ArtifactPane opens, closes and keyboard-resizes;
8. at 1024×720 ArtifactPane starts closed and center remains usable;
9. aborting the stream request produces retained text + disabled Composer; removing the route fault and pressing Retry rehydrates without a duplicate user message;
10. no Settings/Plugins/Projects/model/attachment/tool approval control is visible.

Run:

```powershell
npm run test:e2e
```

Expected before implementation is complete: FAIL on missing product behavior; after Tasks 4–13: PASS.

- [ ] **Step 4: Run the real Tauri/model smoke separately**

Prepare local files without overwriting existing secret/config:

```powershell
cd apps\backend\agent-server
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
cd ..\..\desktop\src-tauri
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
cd ..
npm run tauri dev
```

With valid local model credentials, manually verify:

1. no Agent Server terminal is started by the user;
2. app shows Starting/Waiting then Ready;
3. ask a plain text question that does not request tools and observe a real streamed answer;
4. create a second thread, switch and continue both;
5. close the Desktop app, confirm the Tauri-owned Agent Server exits, reopen the app and confirm both threads/messages restore;
6. stop one real response;
7. open/close/resize the empty ArtifactPane.

Record date, model id from Agent Server's own safe configuration label, pass/fail for every step, and any limitation. Never include API keys, environment values, raw command paths or prompt content containing sensitive data.

- [ ] **Step 5: Commit automated E2E changes**

```powershell
git add apps/desktop/package.json apps/desktop/package-lock.json apps/desktop/playwright.config.ts apps/desktop/tests/e2e apps/desktop/src/app/bootstrap/e2e-agent-server-control-plane.ts apps/desktop/src/main.tsx
git commit -m "test: cover the Workbench MVP path"
```

The manual smoke result is evidence for the final report, not a source file unless an existing maintained status/testing document requires the current verified fact in Task 15.

---

### Task 15: Reconcile Figma, Update Current Documentation and Run Completion Verification

**Files:**

- Modify: `apps/desktop/docs/architecture.md`
- Modify: `apps/desktop/docs/design-system.md`
- Modify: `apps/backend/agent-server/docs/architecture.md`
- Modify: `docs/status.md`
- Modify: `docs/development/setup.md`
- Modify: `docs/development/testing.md`
- Modify: `docs/CHANGELOG.md`
- Verify only: `apps/desktop/docs/frontend-target-architecture.md`
- Verify only: Workbench Spec and this Plan

**Interfaces:**

- Consumes: implemented source, fresh command output, Figma Version IDs/screenshots and real smoke evidence.
- Produces: maintained current-state documentation and a final evidence report that distinguishes implemented, designed and still-missing capability.

- [ ] **Step 1: Compare implementation screenshots with Figma Screens**

Capture Desktop implementation at:

```text
1440 × 900: Booting, Empty, Streaming, History Restored, Connection Lost,
Unsupported Agent State, ArtifactPane Open
1024 × 720: Empty Conversation
```

Compare side by side against Task 3 screenshots. Record only material differences in token use, region geometry, overflow, state language, focus and accessibility. Fix implementation or Figma at the owning source; do not silently accept drift.

Expected: all eight states match the approved architecture and OpenDesign visual semantics. Pixel-perfect animation frames are not required.

- [ ] **Step 2: Update current architecture/status facts from code and tests**

Document only evidence-backed current behavior:

- React now calls typed lifecycle IPC and receives a safe connection;
- Tauri starts, waits for and cleans its owned Agent Server in development;
- Frontend directly uses `useStreamRuntime` and LangGraph SDK/HTTP;
- thread/message restoration uses Agent Server persistence, not Frontend storage;
- Workbench is the only complete Route; Sidebar shows only New Conversation/Thread History;
- ArtifactPane is only an empty layout shell;
- Settings/Plugins/Projects, tool/approval UI, real artifacts and production packaging remain missing.

Do not copy the full implementation plan into long-lived docs. Keep target architecture as target; update `apps/desktop/docs/architecture.md` and `docs/status.md` with current code/test links.

- [ ] **Step 3: Update setup/testing instructions**

`docs/development/setup.md` must remove the old requirement to manually start Agent Server before `npm run tauri dev`, explain the two local `.env` owners, and retain a separate manual Agent Server command only as a diagnostic path.

`docs/development/testing.md` must add:

- Agent Server restart-persistence test;
- focused Tauri lifecycle tests;
- `npm run test:e2e` deterministic Workbench path;
- the real model/Tauri smoke as manual evidence;
- the known `mcp_command_tests` limitation if still reproducible.

- [ ] **Step 4: Run all owner verification commands**

Agent Server:

```powershell
cd apps\backend\agent-server
uv run python -m pytest -q
```

Desktop Frontend:

```powershell
cd apps\desktop
npm run typecheck
npm test
npm run lint
npm run format:check
npm run build
npm run build-storybook
npm run test:e2e
```

Tauri Core:

```powershell
cd apps\desktop\src-tauri
cargo fmt --check
cargo clippy --all-targets -- -D warnings
cargo test
cargo check
```

Repository documentation:

```powershell
cd (git rev-parse --show-toplevel)
pwsh -NoProfile -File scripts/tests/check-docs.ps1
pwsh -NoProfile -File scripts/check-docs.ps1
git diff --check
```

Expected: all commands pass except any explicitly reproduced external/machine limitation. Do not replace a failed full command with a narrower passing command in the report.

- [ ] **Step 5: Run source and scope audits**

```powershell
rg -n "features/chat|components/layouts|VITE_LANGGRAPH|assistant-cloud|useLangGraphRuntime" apps/desktop/src
rg -n "插件|设置|项目|附件|模型选择|审批" apps/desktop/src/app apps/desktop/src/features/conversation
rg -n "artifact|Artifact" apps/desktop/src/features/conversation
rg -n "useAui|useStreamRuntime|langgraph" apps/desktop/src/features/artifacts
git status --short
git diff --stat
```

Expected:

- first query has no matches;
- future labels are absent from rendered product code except explicit negative tests/documentation strings;
- Conversation does not import/open Artifact data;
- Artifacts has no Conversation/Agent runtime dependency;
- worktree contains only intended documentation changes plus any explicitly protected user changes not adopted earlier.

- [ ] **Step 6: Commit current documentation**

```powershell
git add apps/desktop/docs/architecture.md apps/desktop/docs/design-system.md apps/backend/agent-server/docs/architecture.md docs/status.md docs/development/setup.md docs/development/testing.md docs/CHANGELOG.md
git commit -m "docs: record the Workbench MVP state"
```

- [ ] **Step 7: Deliver the final evidence report**

The report must include:

- Figma pre/post Workbench Version History IDs and eight screenshots reviewed;
- Git commits per task;
- exact command/result table;
- real Tauri/model smoke result;
- current capabilities vs still-missing scope;
- known Tauri test limitation if reproduced;
- confirmation that protected user changes were adopted, superseded with test evidence, or left untouched;
- explicit statement that production installer/bundle and real Artifact preview remain unimplemented.

---

## Plan Self-Review Checklist

- [x] Every Workbench Spec acceptance criterion maps to at least one Task and one verification step.
- [x] Figma migration remains an independent prerequisite; this Plan does not duplicate it.
- [x] All four runtime owners have an explicit protocol, state owner, error owner and focused verification command.
- [x] The current deleted-layout red baseline is repaired by target architecture rather than legacy restoration.
- [x] Registry paths are manifest-driven and no manual installation/move is prescribed.
- [x] `useStreamRuntime`, `unstable_threadListAdapter`, Stop, Markdown and StreamingText have explicit contract tests.
- [x] Thread/message persistence is proved across an actual Agent Server process restart.
- [x] Failure recovery never auto-resubmits a user message and does not create a second message store.
- [x] Unsupported Agent state cannot be silently dropped.
- [x] Sidebar is application-owned and shows no unrealized navigation item.
- [x] ArtifactPane has layout behavior but no artifact contract/runtime dependency.
- [x] 1440×900, 1024×720, keyboard, focus and reduced-motion verification are explicit.
- [x] Protected working-tree changes are reconciled before any overlapping delete/commit.
- [x] No unresolved marker, vague implementation step, fake capability or production packaging claim remains in this Plan.
