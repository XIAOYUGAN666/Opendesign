# Agent System Four-Layer Triage Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 收紧 OpenDesign 本地桌面智能体为四层架构，并在动代码前明确哪些模块保留、删除或延后。

**Architecture:** 保留 assistant-ui + LangGraph + Deep Agents 的主方向，把 Tauri 桌面控制面、LangGraph 治理编排、LangChain/Deep Agents 执行层和 assistant-ui 交互层分开。删除或禁用半接入、自研重复和当前无法支撑桌面执行闭环的模块。

**Tech Stack:** Tauri, React, assistant-ui, @assistant-ui/react-langgraph, LangGraph, LangChain, Deep Agents, MCP, Python, Rust, Vitest, pytest.

---

## Current Baseline

这份清单是讨论稿，不直接删除代码。

2026-06-26 健康检查结果：

- `apps/agent-server`: `uv run pytest -q` -> 179 passed.
- `apps/desktop-host`: `npm test` -> 23 test files / 54 tests passed.
- `packages/mcp-providers/dlubal-rfem`: `uv run pytest -q` -> 56 passed.
- `apps/desktop-host/src-tauri`: `cargo test --lib` -> 0 tests.
- `apps/agent-server/app/agent/agent.py:make_agent()` 能构建 `CompiledStateGraph`。
- 本机 Tool Runtime State 标记 `dlubal-rfem-mcp_server` 为 `running`，但 `127.0.0.1:8765` 当前没有监听；RFEM MCP 执行链路不可用，Agent Server 会降级启动。

关键判断：

- 当前不是没有 LangChain 栈，而是已有 LangGraph + Deep Agents + assistant-ui 骨架。
- 主要问题是控制面、审批、中间件、工具发现和 RFEM 执行 workflow 之间没有统一成一条稳定链路。
- PDF 中 Prompt / Context / Harness / Loop 四支柱在当前桌面产品里应先落 Harness 和 Loop，Context/RAG/长期记忆延后。

## Four-Layer Target

### Layer 1: assistant-ui Conversation Surface

职责：

- 渲染 Thread、Composer、Markdown、工具状态、审批卡片和执行结果。
- 通过 `@assistant-ui/react-langgraph` 连接 LangGraph Agent Server。
- 只负责展示、用户输入和 interrupt resume，不直接决定哪些工具进入模型上下文。

保留主文件：

- `apps/desktop-host/src/assistant/RuntimeProvider.tsx`
- `apps/desktop-host/src/assistant/langGraphStream.ts`
- `apps/desktop-host/src/assistant/ThreadView.tsx`
- `apps/desktop-host/src/assistant/interrupts/GovernanceApprovalPanel.tsx`
- `apps/desktop-host/src/assistant/ComposerToolBar.tsx`
- `apps/desktop-host/src/assistant/SearchToolButton.tsx`

边界：

- 不使用 `@assistant-ui/react-mcp` 的 user-managed MCP 数据流。

### Layer 2: Tauri Desktop Control Plane

职责：

- 管理本地 Agent Server 和 MCP provider 进程。
- 持久化 Capability Registry、Tool Runtime State、工具历史和 provider health。
- 管理本地密钥、endpoint、运行状态、安装状态。
- 向前端提供本地 command API。

保留主文件：

- `apps/desktop-host/src-tauri/src/services/capability_registry_store.rs`
- `apps/desktop-host/src-tauri/src/services/tool_runtime_state_store.rs`
- `apps/desktop-host/src-tauri/src/services/provider_*`
- `apps/desktop-host/src-tauri/src/commands.rs`
- `apps/desktop-host/src/capabilities/CapabilityManagerProvider.tsx`

边界：

- Tauri 是本地运行时事实来源，但 Agent Server 不能假设状态文件一定已经存在或一定准确。
- `read_or_default()` 返回默认值时需要有明确的落盘策略或 Agent Server 侧 fallback。
- provider health 不能只信 runtime state，必须能反映 endpoint 实际可连接性。

### Layer 3: LangGraph Governance Harness

职责：

- 对用户任务做 normalize、classify、capability detection、policy resolution、tool visibility、workflow route、interrupt、trace。
- 持久化 LangGraph thread/checkpoint，以支持 assistant-ui reconnect 和 HITL resume。
- 所有副作用工具调用必须在执行前再次校验 provider running、tool enabled、policy、budget 和 approval decision。

保留主文件：

- `apps/agent-server/app/agent/agent.py`
- `apps/agent-server/app/agent/governance/graph.py`
- `apps/agent-server/app/agent/governance/*`
- `apps/agent-server/app/agent/policy/*`
- `apps/agent-server/app/agent/tools/executor.py`
- `apps/agent-server/app/agent/tools/visibility.py`
- `apps/agent-server/app/observability/*`
- `apps/agent-server/app/evals/*`

边界：

- Governance Graph 是外层 harness。
- Deep Agent 是一个 route，不是全系统唯一执行入口。
- 审批系统只能有一条主路径：LangGraph interrupt + assistant-ui resume。

### Layer 4: LangChain / Deep Agents Execution And Capability Substrate

职责：

- 使用 LangChain tools、MCP tools、Deep Agents skills 和可测试 workflow 执行任务。
- MCP provider 负责外部软件能力，例如 RFEM。
- Deep Agents 用于开放式规划、复杂任务分解和技能调用；确定性工程软件副作用优先走 typed workflow。

保留主文件：

- `apps/agent-server/app/agent/deep_agent/factory.py`
- `apps/agent-server/app/agent/skills/dlubal_rfem/SKILL.md`
- `apps/agent-server/app/mcp/session_manager.py`
- `apps/agent-server/app/agent/tool_loader.py`
- `apps/agent-server/app/tools/native/*`
- `packages/mcp-providers/dlubal-rfem/*` typed tools
- `packages/tool-contracts/*`

边界：

- 不把 RAG、长期记忆、子智能体和自动化循环塞进第一轮清理。
- 不默认暴露通用脚本执行工具。
- RFEM MVP workflow 和业务流程暂不保留，避免污染重构后的通用执行架构。

## Keep

| Area | Decision | Reason | Required Tightening |
| --- | --- | --- | --- |
| assistant-ui LangGraph runtime | 保留 | 已使用 `@assistant-ui/react-langgraph`，方向正确 | 保证 interrupt load/resume、stream modes、thread lifecycle 和错误态一致 |
| Governance Graph | 保留 | 已覆盖 classify、policy、visibility、route、trace | 收敛审批和工具加载路径 |
| Capability Registry + Tool Runtime State | 保留 | 符合桌面控制面需求 | 明确默认状态落盘、runtime revision、provider health 语义 |
| `GovernedToolExecutor` | 保留 | 执行前 revalidate 是 Harness 核心 | 加强 provider 实际可用性检查和错误恢复 |
| MCP session manager | 保留 | stateful MCP provider 是 RFEM 等软件接入基础 | 和 runtime state 的 provider health 对齐 |
| Deep Agents factory | 保留 | 已接入 `create_deep_agent()`，适合复杂开放式任务 | 只作为 route 使用，副作用工具需经过统一治理 |
| `dlubal_rfem` skill | 保留 | 比旧 `rfem_modeling` 更通用 | 继续保持工程软件通用描述，不写死 1m 梁 |
| RFEM typed MCP tools | 保留 | 结构化工具比脚本执行更适合可审计桌面执行 | 默认禁用高风险工具，只开放 typed create/read/export |
| eval runner and cases | 保留 | 当前已有治理回归入口 | 增加首启、provider offline、审批 resume、RFEM unavailable 场景 |
| tool contracts | 保留 | 跨 Tauri/Agent/frontend 的 schema 边界有价值 | 删除旧 Tool Registry 术语，统一 Capability/Runtime/Policy/Trace |

## Delete Or Disable First

| Candidate | Action | Evidence | Replacement |
| --- | --- | --- | --- |
| `@assistant-ui/react-mcp` dependency | 删除依赖 | 源码未使用，文档也禁止 user-managed MCP 直连模型上下文 | 固定 provider 管理继续走 Tauri + Agent Server governance |
| Stale `docs/current-architecture.md` Tool Registry wording | 重写或归档 | 当前主架构已改为 Capability Registry + Tool Runtime State | 以 `docs/architecture/agent-server-architecture.md` 为准 |
| `DynamicCapabilityToolsMiddleware` and `DynamicToolRuntime` | 删除或先从主路径移除 | 当前主路径已在 graph creation 用 `load_tool_inventory()`；runtime state 没有稳定注入 `dynamicProviders` | request/run scoped tool inventory refresh，由 Governance Graph 明确触发 |
| `FinalInterruptPolicyMiddleware` | 删除或不再作为主审批方案 | factory 支持 optional，但 `make_agent()` 未传入；已有 workflow interrupt + assistant-ui approval | LangGraph interrupt + assistant-ui GovernanceApprovalPanel；Deep Agents 用官方 `interrupt_on` 规则 |
| `dlubal_rfem_run_rfem_script` default exposure | 默认禁用，后续再决定是否删除 | 通用脚本执行是高风险自研沙箱，和 typed workflow 目标冲突 | typed MCP tools + governed executor |
| RFEM MVP workflow and business workflow hooks | 删除 | `rfem_mvp.py` 写死 `steel_i_beam`、固定工具序列，recovery 标记未实现；业务流程会污染通用执行架构 | Phase 1 不保留业务 workflow；未来从干净 typed workflow 规格重新设计 |
| Old provider ids in docs and prompts | 统一替换 | 文档仍有 `opendesign-agent-native/web_search` 和旧 Tool Registry 表述 | `opendesign-system/web_search` + Capability Registry / Runtime State |
| Default-enabled `web_search` mismatch | 统一为一个产品决策 | docs 说默认禁用，Tauri default state 当前启用 | 建议默认禁用，由 Composer 搜索按钮显式开启 |

## Defer

| Area | Decision | Reason | Re-entry Condition |
| --- | --- | --- | --- |
| Knowledge / RAG | 延后 | 现有架构文档明确未实现，第一轮清理不需要 | 四层链路稳定后，再通过 Capability Registry 接入 retriever/vector store |
| Long-term memory | 延后 | 桌面 MVP 先需要可审计执行闭环 | Deep Agents skills + checkpoint 稳定后再加入 StoreBackend |
| Subagents | 延后 | 当前问题是单链路不稳，不是缺并发代理 | 有明确独立任务类型、隔离状态和 eval 后再启用 |
| Automation / recurring loops | 延后 | 当前还没有可靠执行和恢复链路 | 手动 Loop 通过后再做定时/监控/后台任务 |
| User-managed MCP servers | 延后 | 产品当前是固定 provider + Tauri 管理 | 需要插件市场和安全模型后再开放 |
| Broad model router UI | 延后 | 当前 settings 强依赖 DeepSeek + OpenAI，先解决启动和默认模型 | 单模型/双模型启动策略稳定后再开放 UI |
| General script execution | 延后 | 桌面工程软件副作用风险高，审计难 | 有独立沙箱、权限、trace、replay 和用户场景后再评估 |
| Full RAG over project files | 延后 | graphify 已能辅助代码库导航，生产 RAG 不应先上 | 明确数据边界、索引更新策略和用户可见引用后再做 |

## Execution Order After Approval

### Task 1: Freeze Four-Layer Docs

**Files:**

- Modify: `docs/architecture/agent-server-architecture.md`
- Modify: `docs/architecture/desktop-host-frontend-architecture.md`
- Modify: `docs/architecture/desktop-host-tauri-architecture.md`
- Modify: `docs/current-architecture.md`

- [ ] Rewrite active architecture docs so the four layers are named consistently.
- [ ] Remove old `Tool Registry` as highest-control-plane wording from active docs.
- [ ] Replace old provider ids with `opendesign-system` and `dlubal-rfem-mcp_server`.
- [ ] Keep historical plan files unchanged unless a link marks them as historical.
- [ ] Run: `git diff -- docs/current-architecture.md docs/architecture`
- [ ] Commit: `docs: define four-layer agent architecture`

### Task 2: Make Runtime State Startup Deterministic

**Files:**

- Modify: `apps/desktop-host/src-tauri/src/services/tool_runtime_state_store.rs`
- Modify: `apps/desktop-host/src-tauri/src/services/capability_registry_store.rs`
- Modify: `apps/agent-server/app/tool_runtime/reader.py`
- Modify: `apps/agent-server/app/capability_runtime/reader.py`
- Test: Tauri store tests and Agent Server reader tests

- [ ] Add tests that prove first launch creates or safely reads default Capability Registry and Tool Runtime State.
- [ ] Make `web_search` default enabled/disabled match the product decision.
- [ ] Make Agent Server fail clearly or fallback safely when state files are missing.
- [ ] Run: `cargo test --lib`
- [ ] Run: `cd apps/agent-server && uv run pytest tests -q`
- [ ] Commit: `fix: make desktop tool runtime state deterministic`

### Task 3: Collapse Approval To One Path

**Files:**

- Modify: `apps/agent-server/app/agent/deep_agent/factory.py`
- Modify or delete: `apps/agent-server/app/agent/middleware/final_interrupt.py`
- Modify: `apps/agent-server/app/agent/workflows/software_common.py`
- Modify: `apps/desktop-host/src/assistant/interrupts/GovernanceApprovalPanel.tsx`
- Test: approval, reconnect, resume, reject, edit args

- [ ] Choose LangGraph interrupt + assistant-ui resume as the primary approval path.
- [ ] If Deep Agent direct tool execution remains enabled, map policy to official Deep Agents `interrupt_on`.
- [ ] Remove unused custom final interrupt middleware from the main path.
- [ ] Run: `cd apps/agent-server && uv run pytest tests/agent/middleware tests/agent/governance -q`
- [ ] Run: `cd apps/desktop-host && npm test -- GovernanceApprovalPanel`
- [ ] Commit: `refactor: unify agent approval path`

### Task 4: Remove Duplicate Dynamic Tool Loading

**Files:**

- Modify: `apps/agent-server/app/agent/agent.py`
- Modify or delete: `apps/agent-server/app/agent/middleware/dynamic_capability_tools.py`
- Modify or delete: `apps/agent-server/app/agent/tools/dynamic_runtime.py`
- Modify: `apps/agent-server/app/agent/tool_loader.py`
- Test: tool inventory, MCP offline, provider revision changes

- [ ] Remove dynamic provider middleware from Deep Agent construction unless a real state injection path exists.
- [ ] Keep one Tool Inventory source for a run: Capability Registry + Tool Runtime State + MCP session manager.
- [ ] Add a test where runtime state says provider running but endpoint is unavailable.
- [ ] Run: `cd apps/agent-server && uv run pytest tests/agent/test_tool_loader.py tests/agent/middleware -q`
- [ ] Commit: `refactor: simplify governed tool loading`

### Task 5: Disable High-Risk RFEM Script Execution

**Files:**

- Modify: `packages/mcp-providers/dlubal-rfem/manifest.json`
- Modify: `apps/agent-server/app/agent/policy/defaults.yaml`
- Modify: `apps/agent-server/app/evals/cases.yaml`
- Test: RFEM MCP manifest and Agent Server tool visibility

- [ ] Set `dlubal_rfem_run_rfem_script` to disabled by default or remove it from normal runtime state registration.
- [ ] Keep typed RFEM create/read/update/export tools available according to risk policy.
- [ ] Add eval coverage that script execution is hidden in normal modes.
- [ ] Run: `cd packages/mcp-providers/dlubal-rfem && uv run pytest -q`
- [ ] Run: `cd apps/agent-server && uv run pytest tests/agent/test_tool_loader.py tests/agent/test_tool_visibility.py -q`
- [ ] Commit: `chore: disable default RFEM script execution`

### Task 6: Delete RFEM MVP And Business Workflow Hooks

**Files:**

- Modify: `apps/agent-server/app/agent/workflows/software_common.py`
- Delete: `apps/agent-server/app/agent/workflows/rfem_mvp.py`
- Modify: `apps/agent-server/app/agent/workflows/software_write.py`
- Modify: `apps/agent-server/app/agent/workflows/software_execute.py`
- Modify: `apps/agent-server/app/evals/cases.yaml`
- Modify: `apps/agent-server/app/evals/runner.py`
- Test: governance routing, workflow deletion, RFEM unavailable handling

- [ ] Remove imports and branches that call `is_rfem_beam_create_intent`, `build_rfem_beam_candidate_action`, `preflight_rfem_beam_action`, `evaluate_rfem_policy` and `run_rfem_beam_execution`.
- [ ] Delete `rfem_mvp.py`; do not replace it with a typed business workflow in Phase 1.
- [ ] Keep generic governance, tool visibility, approval and executor infrastructure available for future clean workflows.
- [ ] Remove or rewrite RFEM 1m beam eval cases so they no longer assert business workflow behavior.
- [ ] Run: `cd apps/agent-server && uv run pytest tests/agent/governance tests/agent/workflows app/evals -q`
- [ ] Commit: `refactor: remove RFEM MVP business workflow`

### Task 7: Add End-To-End Regression Gates

**Files:**

- Modify: `apps/agent-server/app/evals/cases.yaml`
- Modify: `apps/agent-server/app/evals/runner.py`
- Modify: `apps/desktop-host/src/test/*`
- Add Tauri tests for state stores if missing

- [ ] Add eval case for provider offline while runtime state says running.
- [ ] Add eval case for web search disabled by default.
- [ ] Add eval case for approval edit/reject.
- [ ] Run: `cd apps/agent-server && uv run pytest -q`
- [ ] Run: `cd apps/desktop-host && npm test`
- [ ] Run: `cd apps/desktop-host/src-tauri && cargo test --lib`
- [ ] Commit: `test: add four-layer agent regression gates`

## Cleanup Acceptance Criteria

- Active docs describe exactly four layers and do not use stale Tool Registry terminology as the current source of truth.
- Agent Server starts predictably when state files exist, and fails or falls back predictably when they do not.
- Runtime state and actual provider health cannot silently disagree without surfacing a warning/error to UI or trace.
- There is one approval path for side-effect tools.
- There is one tool inventory source per run.
- RFEM script execution is not available by default.
- RFEM MVP workflow and hard-coded business workflow hooks are removed from Phase 1.
- RAG, long-term memory, subagents, automations, user-managed MCP and general script execution are explicitly out of Phase 1.

## Recommended Phase 1 Scope

Phase 1 should implement Tasks 1-6. Task 7 should be added alongside each implementation task, not only at the end.

Do not start RAG, memory, subagents or automations until Phase 1 passes all regression gates.
