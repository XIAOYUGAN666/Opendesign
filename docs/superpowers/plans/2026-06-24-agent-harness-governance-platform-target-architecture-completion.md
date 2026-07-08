# Agent Harness Governance Platform Target Architecture Completion Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal（目标）：** 在不实现 Knowledge / RAG 子系统的前提下，完成 `2026-06-23-agent-harness-governance-platform-design.md` 所定义的 Agent Harness Governance Platform 目标架构，使 Capability Registry、Tool Runtime State、Harness Policy、Workflow Profile、Governance Graph、Deep Agent、middleware、HITL、trace/eval 和动态能力接入形成生产闭环。

**Architecture（架构）：** Desktop Host / assistant-ui 只表达用户意图和展示运行态；Tauri 维护本地 provider 与 Tool Runtime State；LangGraph Governance Graph 是最外层入口，负责上下文、分类、能力检测、policy、工具可见性、workflow 路由、HITL 和 trace；Deep Agent 仅作为复杂开放式任务节点。已知工具采用“预注册 + 运行时过滤”，真正运行时发现的工具采用 `wrap_model_call + wrap_tool_call` 动态注册，并且两类工具都必须经过相同的 budget、error、approval 和 trace 强制层。

**Tech Stack（技术栈）：** Python 3.11+、Pydantic v2、LangChain v1 middleware、LangGraph Agent Server、Deep Agents 0.6.x、LangSmith、pytest、React、TypeScript、assistant-ui、`@assistant-ui/react-langgraph`、Tauri v2、Rust、Vitest、Cargo tests。

---

## 0. 计划边界

### 0.1 本计划包含

本计划将原先剩余的六个后续计划合并为一个主计划：

1. Backend Runtime State Production Integration。
2. Workflow Profile Runtime + Provider-neutral Workflows。
3. Full HITL Runtime + Approval UI。
4. Trace Contract + LangSmith / Eval Automation。
5. Dynamic Capability Onboarding。
6. Legacy Control Plane Cleanup。

### 0.2 本计划明确不包含

以下内容延期到单独的 Knowledge / RAG 计划：

- `apps/agent-server/app/agent/knowledge/`。
- 文档 ingestion、splitting、embedding、vector store、retriever。
- `knowledge_query` 的生产 route。
- `knowledge_grounded_action` / `knowledge_grounded_software_write`。
- knowledge source 管理 UI。
- source metadata、citation policy 和 RAG grounding eval。

保留 `knowledge` domain 和相关 schema 枚举是为了保证未来无兼容债接入，但本计划不得创建假 retriever、demo vector store 或占位知识 workflow。

### 0.3 一个计划不等于一次大提交

这是一份主计划，不是一个不可拆分的大事务。执行必须按六个阶段推进：

```txt
阶段 1：生产数据平面接线
  -> 阶段 2：Governance Graph 与 Workflow Profile 闭环
  -> 阶段 3：完整 HITL
  -> 阶段 4：Trace / Eval
  -> 阶段 5：动态能力接入
  -> 阶段 6：删除旧控制面并收口
```

每个阶段都有独立测试和提交，但不再拆成额外计划文档。

---

## 1. 官方实现约束

本计划以以下官方行为为实现基线：

- LangChain dynamic tool selection：
  - 工具 schema 在启动时已知时，预注册全部工具并在 `wrap_model_call` 中过滤。
  - 工具在运行时才发现时，必须同时使用 `wrap_model_call` 注册和 `wrap_tool_call` 绑定执行。
  - https://docs.langchain.com/oss/python/langchain/tools#dynamic-tool-selection
- LangChain middleware 可以作为 agent 节点嵌入更大的 LangGraph workflow：
  - https://docs.langchain.com/oss/python/langchain/middleware/overview#use-middleware-inside-a-langgraph-workflow
- LangGraph custom workflow 用于混合确定性步骤、路由和 agentic step：
  - https://docs.langchain.com/oss/python/langchain/multi-agent/custom-workflow
- LangGraph interrupt 必须用同一 thread、持久 checkpoint 和 `Command(resume=...)` 恢复：
  - https://docs.langchain.com/oss/python/langgraph/interrupts
- LangGraph Agent Server 自动提供 checkpoint persistence：
  - graph factory 不手动绑定 `InMemorySaver`。
  - 仅在脱离 Agent Server 的单元测试中注入 `InMemorySaver`。
  - https://docs.langchain.com/oss/python/langgraph/checkpointers
- per-thread subgraph 不允许同一实例并行调用，必须使用稳定 namespace 和 tool call limit：
  - https://docs.langchain.com/oss/python/langgraph/use-subgraphs#per-thread
- assistant-ui LangGraph runtime 必须在 `load()` 中恢复 interrupts：
  - `/docs/runtimes/langgraph/interrupts`

---

## 2. 当前实现审计结论

当前两份已完成计划只建立了基础骨架，以下仍是生产阻断项：

1. `apps/agent-server/app/agent/agent.py` 仍读取旧 Tool Registry，并调用旧 `build_interrupt_policy()`、`create_tool_filtering()`。
2. Agent Server 没有读取 `%APPDATA%/OpenDesign/tool-runtime-state/current.json`。
3. `Governance Graph` 只执行 normalize、classify、route，未执行 capability detection、policy、visible tools、workflow selection、synthesis 和 trace。
4. `current_lookup.py` 与 `provider_status.py` 仍返回占位文本。
5. 新的 policy/budget/error middleware 已创建但没有装配进 Deep Agent。
6. `FinalInterruptPolicyResolver` 只返回简单布尔值，没有执行 interrupt、resume 或重新校验。
7. Desktop `loadThread()` 只恢复 messages，没有恢复 interrupts。
8. 审批 UI 只支持 approve/reject，并包含 `dlubal_rfem_start_rfem` 特例。
9. Tauri provider 安装、启动、健康检查和 catalog 仍写死 RFEM。
10. LangSmith 目前只设置环境变量，没有 OpenDesign trace contract 和 trace-based eval。
11. 前端 Capability Manager 仍依赖旧 Tool Registry 补齐展示 metadata。
12. 旧 Tool Registry 仍同时承担安装态、metadata、provider status、enabled 和 interrupt 配置，尚未完成控制面拆分。

---

## 3. 目标文件结构

完成后，核心结构应收敛为：

```txt
apps/agent-server/app/
  agent/
    agent.py
    governance/
      graph.py
      state.py
      context.py
      classifier.py
      capability_detection.py
      routing.py
      synthesis.py
      trace.py
    capabilities/
      models.py
      registry.py
      defaults.yaml
    policy/
      models.py
      resolver.py
      defaults.yaml
      interrupt.py
    tools/
      runtime_state.py
      runtime_state_reader.py
      inventory.py
      metadata.py
      visibility.py
      dynamic_runtime.py
      executor.py
    workflows/
      models.py
      registry.py
      defaults.yaml
      current_lookup.py
      provider_status.py
      software_read.py
      software_write.py
      software_execute.py
      software_export.py
      workspace_file.py
      deep_agent_route.py
    middleware/
      dynamic_prompt.py
      policy_tool_selection.py
      dynamic_capability_tools.py
      tool_budget.py
      tool_error_policy.py
      final_interrupt.py
      observability.py
    deep_agent/
      factory.py
  capability_runtime/
    reader.py
    schema.py
  tool_runtime/
    reader.py
    schema.py
  evals/
    cases.yaml
    runner.py
    assertions.py

apps/desktop-host/src/
  assistant/
    RuntimeProvider.tsx
    langGraphStream.ts
    langGraphThreads.ts
    interrupts/
      GovernanceApprovalPanel.tsx
      interruptPayload.ts
  capabilities/
    CapabilityManagerProvider.tsx
    CapabilityManagerPanel.tsx
    ProviderConnectionDialog.tsx
  lib/
    capabilityRegistry.ts
    toolRuntimeState.ts
    commands.ts

apps/desktop-host/src-tauri/src/
  commands/
    agent_server.rs
    capabilities.rs
    providers.rs
    tool_runtime_state.rs
  domain/
    capability_registry.rs
    provider_manifest.rs
    tool_runtime_state.rs
  services/
    capability_registry_store.rs
    provider_catalog.rs
    provider_runtime.rs
    provider_runtime_registry.rs
    tool_runtime_state_store.rs

packages/tool-contracts/schemas/
  capability-registry.schema.json
  provider-manifest.schema.json
  tool-runtime-state.schema.json
  harness-policy.schema.json
  workflow-profile.schema.json
  interrupt-payload.schema.json
  trace-contract.schema.json
  eval-case.schema.json
```

在阶段 6 完成后删除：

```txt
apps/agent-server/app/tool_registry/
apps/agent-server/app/agent/permissions.py
apps/agent-server/app/agent/tool_filtering.py
apps/desktop-host/src/lib/toolRegistry.ts
apps/desktop-host/src/tools/ToolRegistryProvider.tsx
apps/desktop-host/src-tauri/src/commands/tool_registry.rs
apps/desktop-host/src-tauri/src/services/tool_registry_store.rs
packages/tool-contracts/schemas/tool-registry.schema.json
```

---

# 阶段 1：生产数据平面接线

## Task 1: 收紧 Capability、Provider Manifest、Runtime State 契约

**Files:**
- Modify: `packages/tool-contracts/schemas/capability-registry.schema.json`
- Create: `packages/tool-contracts/schemas/provider-manifest.schema.json`
- Modify: `packages/tool-contracts/schemas/tool-runtime-state.schema.json`
- Create: `packages/tool-contracts/schemas/interrupt-payload.schema.json`
- Create: `packages/tool-contracts/schemas/trace-contract.schema.json`
- Modify: `packages/tool-contracts/schemas/eval-case.schema.json`
- Modify: `packages/tool-contracts/tests/test_schemas.py`
- Create: `packages/tool-contracts/examples/provider-manifest.example.json`
- Create: `packages/tool-contracts/examples/interrupt-payload.example.json`
- Create: `packages/tool-contracts/examples/trace-contract.example.json`

- [ ] **Step 1: 写失败 schema 测试**

新增测试，要求所有新 example 通过 Draft 2020-12 校验，并增加反例：

```python
def test_provider_manifest_requires_capability_metadata() -> None:
    invalid = load_example("provider-manifest.example.json")
    del invalid["capabilities"][0]["domain"]
    with pytest.raises(ValidationError):
        validate_instance("provider-manifest.schema.json", invalid)


def test_runtime_tool_requires_capability_id() -> None:
    invalid = load_example("tool-runtime-state.example.json")
    del invalid["tools"][0]["capabilityId"]
    with pytest.raises(ValidationError):
        validate_instance("tool-runtime-state.schema.json", invalid)
```

- [ ] **Step 2: 运行测试并确认失败**

```powershell
cd D:\AI\Opendesign\packages\tool-contracts
uv run python -m pytest tests/test_schemas.py -q
```

预期：缺少新 schema/example，测试失败。

- [ ] **Step 3: 定义 provider manifest**

Provider manifest 必须包含：

```json
{
  "id": "dlubal-rfem-mcp_server",
  "name": "Dlubal RFEM",
  "version": "0.2.0",
  "kind": "mcp",
  "execution": "mcp",
  "sessionMode": "stateful",
  "discoveryMode": "manifest",
  "transport": {
    "type": "streamable-http",
    "endpointMode": "managed-local"
  },
  "capabilities": [
    {
      "capabilityId": "rfem_software",
      "domain": "engineering_software",
      "resourceType": "desktop_software",
      "actions": ["read", "create", "update", "execute", "export"],
      "risks": ["read", "write", "external_effect", "expensive"],
      "profiles": {
        "software": "rfem"
      }
    }
  ],
  "tools": [
    {
      "name": "dlubal_rfem_get_active_model_info",
      "capabilityId": "rfem_software",
      "action": "read",
      "risk": "read",
      "description": "Read active model metadata."
    }
  ]
}
```

禁止根据 provider id 猜测 domain、capability id 或风险。

- [ ] **Step 4: 定义 interrupt 与 trace contract**

Interrupt payload 至少包含：

```txt
interruptId
threadId
runId
toolCallId
toolName
capabilityId
providerId
action
risks
policyId
policyVersion
allowedDecisions
requireReason
arguments
runtimeRevision
```

Trace contract 至少包含设计文档第 17.1 节字段，并新增：

```txt
classification_reason
capability_resolution_reason
workflow_selection_reason
tool_events
approval_events
```

- [ ] **Step 5: 扩展 eval case contract**

增加可从 trace 断言的字段：

```txt
expectedWorkflow
expectedVisibleTools
expectedHiddenTools
expectedMaxToolCalls
expectedInterrupt
expectedErrorClass
forbiddenBehaviors
```

- [ ] **Step 6: 运行 schema 测试并提交**

```powershell
cd D:\AI\Opendesign\packages\tool-contracts
uv run python -m pytest -q
git add packages/tool-contracts
git commit -m "feat: complete governance runtime contracts"
```

## Task 2: Tauri 建立 Capability Registry 与通用 Provider Manifest 数据层

**Files:**
- Create: `apps/desktop-host/src-tauri/src/domain/capability_registry.rs`
- Create: `apps/desktop-host/src-tauri/src/domain/provider_manifest.rs`
- Create: `apps/desktop-host/src-tauri/src/services/capability_registry_store.rs`
- Create: `apps/desktop-host/src-tauri/src/services/provider_catalog.rs`
- Modify: `apps/desktop-host/src-tauri/src/services/config_store.rs`
- Modify: `apps/desktop-host/src-tauri/src/domain/mod.rs`
- Modify: `apps/desktop-host/src-tauri/src/services/mod.rs`
- Test: `apps/desktop-host/src-tauri/tests/capability_registry_store_tests.rs`
- Test: `apps/desktop-host/src-tauri/tests/provider_catalog_tests.rs`

- [ ] **Step 1: 写失败测试**

测试必须证明：

- manifest 中 capability metadata 原样进入 Capability Registry。
- 第二个虚拟 engineering provider 可注册，不依赖 RFEM 常量。
- 重复注册幂等。
- 同一 `capabilityId` 的 provider 冲突被拒绝。
- capability 文件损坏时拒绝启动，不静默回退。

- [ ] **Step 2: 运行测试并确认失败**

```powershell
cd D:\AI\Opendesign\apps\desktop-host\src-tauri
cargo test --test capability_registry_store_tests --test provider_catalog_tests
```

- [ ] **Step 3: 实现持久化路径**

在 `config_store.rs` 增加：

```rust
pub fn default_capability_registry_path() -> PathBuf {
    opendesign_data_dir()
        .join("capability-registry")
        .join("current.json")
}
```

- [ ] **Step 4: 实现通用 catalog discovery**

第一方 provider 从：

```txt
packages/mcp-providers/*/manifest.json
```

发现。Catalog 只负责列出和解析 manifest；具体进程启动由 provider runtime adapter 负责。

- [ ] **Step 5: 运行测试并提交**

```powershell
cargo test --test capability_registry_store_tests --test provider_catalog_tests
git add apps/desktop-host/src-tauri
git commit -m "feat: add capability registry and provider catalog"
```

## Task 3: Agent Server 读取生产 Capability Registry 与 Tool Runtime State

**Files:**
- Create: `apps/agent-server/app/capability_runtime/schema.py`
- Create: `apps/agent-server/app/capability_runtime/reader.py`
- Create: `apps/agent-server/app/tool_runtime/schema.py`
- Create: `apps/agent-server/app/tool_runtime/reader.py`
- Modify: `apps/agent-server/app/agent/capabilities/models.py`
- Modify: `apps/agent-server/app/agent/tools/runtime_state.py`
- Modify: `apps/desktop-host/src-tauri/src/commands/agent_server.rs`
- Modify: `apps/desktop-host/src-tauri/src/services/process_supervisor.rs`
- Test: `apps/agent-server/tests/capability_runtime/test_reader.py`
- Test: `apps/agent-server/tests/tool_runtime/test_reader.py`
- Test: `apps/desktop-host/src-tauri/tests/agent_server_command_tests.rs`

- [ ] **Step 1: 写失败测试**

测试路径覆盖：

```txt
OPENDESIGN_CAPABILITY_REGISTRY_PATH
OPENDESIGN_TOOL_RUNTIME_STATE_PATH
APPDATA fallback
missing file
invalid JSON
schema validation failure
```

安全默认：文件缺失或损坏时 Agent Server 启动失败，不把全部工具视为可用。

- [ ] **Step 2: 运行测试并确认失败**

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest tests/capability_runtime tests/tool_runtime -q
```

- [ ] **Step 3: Tauri 启动 Agent Server 时传递两个路径**

启动环境必须包含：

```txt
OPENDESIGN_CAPABILITY_REGISTRY_PATH=<absolute path>
OPENDESIGN_TOOL_RUNTIME_STATE_PATH=<absolute path>
```

不再把 Tool Registry 路径作为治理输入。

- [ ] **Step 4: 运行跨语言测试并提交**

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest tests/capability_runtime tests/tool_runtime -q
cd D:\AI\Opendesign\apps\desktop-host\src-tauri
cargo test --test agent_server_command_tests
git add apps/agent-server apps/desktop-host/src-tauri
git commit -m "feat: connect agent server to governance runtime state"
```

## Task 4: 建立统一 Tool Inventory 与执行绑定

**Files:**
- Create: `apps/agent-server/app/agent/tools/inventory.py`
- Create: `apps/agent-server/app/agent/tools/metadata.py`
- Create: `apps/agent-server/app/agent/tools/executor.py`
- Modify: `apps/agent-server/app/agent/tool_loader.py`
- Modify: `apps/agent-server/app/mcp/session_manager.py`
- Test: `apps/agent-server/tests/agent/tools/test_inventory.py`
- Test: `apps/agent-server/tests/agent/tools/test_executor.py`

- [ ] **Step 1: 写失败测试**

统一 inventory item：

```python
class ToolInventoryItem(BaseModel):
    name: str
    capabilityId: str
    providerId: str
    action: str
    risks: list[str]
    execution: Literal["server", "mcp", "client"]
    schemaKnownAtStartup: bool
    handler: object | None
```

测试必须证明：

- metadata 来自 Capability Registry / provider manifest，不从工具名猜测。
- runtime disabled 工具仍可预注册 schema，但不可见、不可执行。
- handler 与 metadata 分离。
- provider stopped 时 executor 拒绝执行。

- [ ] **Step 2: 实现 inventory builder 与 executor guard**

执行前必须重新读取最新 runtime revision，并校验：

```txt
provider running
tool enabled
capability exists
policy allows domain/action/risk
budget available
approval decision valid
```

- [ ] **Step 3: 运行测试并提交**

```powershell
uv run python -m pytest tests/agent/tools -q
git add apps/agent-server
git commit -m "feat: add governed tool inventory and executor"
```

### 阶段 1 验收门

必须同时满足：

- Agent Server 不再从旧 Tool Registry 读取 enabled/provider status。
- Capability Registry 与 Tool Runtime State 可以独立损坏、独立校验。
- UI 切换工具后，新 run 的后端可见工具发生变化。
- pending tool call 在执行前关闭工具，会被后端拒绝。

---

# 阶段 2：Governance Graph 与 Workflow Profile 闭环

## Task 5: 扩展 Governance State、分类与能力检测

**Files:**
- Modify: `apps/agent-server/app/agent/governance/state.py`
- Modify: `apps/agent-server/app/agent/governance/classifier.py`
- Modify: `apps/agent-server/app/agent/governance/capability_detection.py`
- Create: `apps/agent-server/app/agent/governance/synthesis.py`
- Test: `apps/agent-server/tests/agent/governance/test_classifier.py`
- Test: `apps/agent-server/tests/agent/governance/test_capability_detection.py`
- Test: `apps/agent-server/tests/agent/governance/test_synthesis.py`

- [ ] **Step 1: 扩展 state**

`GovernanceState` 必须包含：

```txt
messages
runtimeContext
taskClass
classificationReason
requiredCapabilities
policy
visibleToolNames
hiddenToolsWithReasons
workflowProfile
route
toolCallCounts
approvalSummary
errorClass
providerRuntimeRevision
trace
finalResponse
```

- [ ] **Step 2: 实现 rule-first + structured-output fallback classifier**

规则只处理明确、低歧义的 `status_query` 和 `current_lookup`。其他任务使用受约束 structured output classifier，输出必须是 `TaskClass`。

模型分类失败时返回 `unknown`，不得猜测高风险 software action。

- [ ] **Step 3: 能力检测按 domain/action profile 输出**

返回结构从 `list[str]` 升级为：

```python
class RequiredCapability(BaseModel):
    domain: str
    actions: list[str]
    preferredCapabilityIds: list[str] = []
```

- [ ] **Step 4: 运行测试并提交**

```powershell
uv run python -m pytest tests/agent/governance/test_classifier.py tests/agent/governance/test_capability_detection.py tests/agent/governance/test_synthesis.py -q
git add apps/agent-server
git commit -m "feat: complete governance classification state"
```

## Task 6: 实现 Workflow Profile Registry 与选择器

**Files:**
- Create: `apps/agent-server/app/agent/workflows/models.py`
- Create: `apps/agent-server/app/agent/workflows/registry.py`
- Create: `apps/agent-server/app/agent/workflows/defaults.yaml`
- Modify: `apps/agent-server/app/agent/governance/routing.py`
- Test: `apps/agent-server/tests/agent/workflows/test_registry.py`
- Test: `apps/agent-server/tests/agent/governance/test_routing.py`

- [ ] **Step 1: 写失败测试**

本计划内置 profiles：

```txt
provider_status
current_lookup
software_read
software_write
software_execute
software_export
workspace_file
```

不得加入 knowledge profile。

- [ ] **Step 2: 实现 profile loader 与 selector**

选择顺序：

```txt
resolved policy explicit workflow
-> exact task class workflow
-> deep_agent if policy allows
-> ask_user
```

workflow 所需 domain/action 无可用 capability 时，不得进入 Deep Agent 猜测执行，应返回 `capability_unavailable`。

- [ ] **Step 3: 运行测试并提交**

```powershell
uv run python -m pytest tests/agent/workflows/test_registry.py tests/agent/governance/test_routing.py -q
git add apps/agent-server
git commit -m "feat: add workflow profile runtime"
```

## Task 7: 实现确定性 current lookup 与 provider status

**Files:**
- Modify: `apps/agent-server/app/agent/workflows/current_lookup.py`
- Modify: `apps/agent-server/app/agent/workflows/provider_status.py`
- Create: `apps/agent-server/app/agent/workflows/current_lookup_query.py`
- Test: `apps/agent-server/tests/agent/workflows/test_current_lookup.py`
- Test: `apps/agent-server/tests/agent/workflows/test_provider_status.py`

- [ ] **Step 1: 写南京天气失败测试**

断言：

```txt
taskClass = current_lookup
route = current_lookup
exactly one external call
query includes runtime currentDate or explicit "当前/实时"
query never includes model cutoff date
query rewrite count = 0
SSL/network error follows failure policy and stops
```

- [ ] **Step 2: 实现单次查询**

`current_lookup` 直接从 visible inventory 选择一个 `web/search` capability，构造一次规范化查询并通过 governed executor 调用。

不得进入 Deep Agent，不得让模型循环改写 query。

- [ ] **Step 3: 实现 provider status**

直接读取 Capability Registry + Tool Runtime State，输出：

```txt
available
disabled
provider_stopped
provider_error
policy_blocked
```

不得调用模型或 web search。

- [ ] **Step 4: 运行测试并提交**

```powershell
uv run python -m pytest tests/agent/workflows/test_current_lookup.py tests/agent/workflows/test_provider_status.py tests/evals/test_agent_canaries.py -q
git add apps/agent-server
git commit -m "feat: implement deterministic current and status workflows"
```

## Task 8: 实现 provider-neutral software workflows

**Files:**
- Create: `apps/agent-server/app/agent/workflows/software_common.py`
- Create: `apps/agent-server/app/agent/workflows/software_read.py`
- Create: `apps/agent-server/app/agent/workflows/software_write.py`
- Create: `apps/agent-server/app/agent/workflows/software_execute.py`
- Create: `apps/agent-server/app/agent/workflows/software_export.py`
- Test: `apps/agent-server/tests/agent/workflows/test_software_workflows.py`

- [ ] **Step 1: 使用 fake providers 写失败测试**

测试中使用 `fake-cad` 与 `fake-analysis` 两个 provider，证明 workflow 只依赖：

```txt
domain
action
risk
resource profile
runtime status
```

不得断言或导入 RFEM 名称。

- [ ] **Step 2: 实现统一阶段**

software workflow 固定阶段：

```txt
resolve_provider
inspect_state (read only)
build_action_plan
approval_gate (write/execute/export)
execute_actions
verify_result
synthesize_response
```

计划结果必须是结构化 action list，实际 tool call 必须逐项经过 governed executor。

- [ ] **Step 3: 限制并发和 stateful subgraph**

同一 stateful provider 的 write/execute workflow 禁止并行 tool call。需要 subgraph 时使用稳定唯一 node name；默认 per-invocation，只有明确需要跨调用记忆时才使用 per-thread。

- [ ] **Step 4: 运行测试并提交**

```powershell
uv run python -m pytest tests/agent/workflows/test_software_workflows.py -q
git add apps/agent-server
git commit -m "feat: add provider neutral software workflows"
```

## Task 9: 装配完整 Governance Graph 与 Deep Agent route

**Files:**
- Modify: `apps/agent-server/app/agent/governance/graph.py`
- Create: `apps/agent-server/app/agent/deep_agent/factory.py`
- Modify: `apps/agent-server/app/agent/workflows/deep_agent_route.py`
- Create: `apps/agent-server/app/agent/middleware/dynamic_prompt.py`
- Modify: `apps/agent-server/app/agent/middleware/policy_tool_selection.py`
- Modify: `apps/agent-server/app/agent/middleware/tool_budget.py`
- Modify: `apps/agent-server/app/agent/middleware/tool_error_policy.py`
- Create: `apps/agent-server/app/agent/middleware/observability.py`
- Modify: `apps/agent-server/app/agent/agent.py`
- Test: `apps/agent-server/tests/agent/governance/test_governance_graph.py`
- Test: `apps/agent-server/tests/agent/test_agent_factory.py`

- [ ] **Step 1: 写完整 graph flow 测试**

节点顺序必须为：

```txt
normalize_runtime_context
classify_task
detect_required_capabilities
resolve_harness_policy
resolve_visible_tools
select_workflow
run_selected_route
synthesize_response
finalize_trace
```

- [ ] **Step 2: Deep Agent factory 接收 resolved run contract**

Deep Agent 只能看到：

```txt
visible tools
resolved dynamic prompt
tool budget
failure policy
final interrupt resolver
optional workflow profile
```

不得再把旧 Tool Registry filtering middleware 或旧 interrupt map 注入。

Deep Agent 必须作为编译后的 agent subgraph 直接挂到 Governance Graph 的稳定命名节点，例如 `deep_agent_route`。不得在普通 node 内部再次调用 `deep_agent.ainvoke()`；这样才能继承 Agent Server 提供的 checkpoint、thread namespace、stream 和 interrupt 语义。

- [ ] **Step 3: ToolBudgetMiddleware 正确累计次数**

计数必须在成功和失败调用后都更新，并同时支持：

```txt
maxToolCalls
maxCallsPerTool
allowQueryRewrite
```

- [ ] **Step 4: ToolErrorPolicyMiddleware 按 policy 执行**

网络、provider stopped、validation、missing settings 和 unexpected error 必须形成稳定 `errorClass`，不得只按错误字符串返回普通文本。

- [ ] **Step 5: 运行测试并提交**

```powershell
uv run python -m pytest tests/agent/governance tests/agent/middleware tests/agent/test_agent_factory.py -q
git add apps/agent-server
git commit -m "feat: complete governance graph and deep agent harness"
```

### 阶段 2 验收门

- 南京天气只调用一次实时能力。
- provider status 不调用模型。
- software write 在执行前进入 approval gate。
- unknown 高风险任务不会自动执行。
- Deep Agent 看不到 policy blocked tools。

---

# 阶段 3：完整 HITL Runtime 与 Approval UI

## Task 10: 实现动态 FinalInterruptPolicyMiddleware

**Files:**
- Modify: `apps/agent-server/app/agent/policy/interrupt.py`
- Create: `apps/agent-server/app/agent/middleware/final_interrupt.py`
- Test: `apps/agent-server/tests/agent/middleware/test_final_interrupt.py`
- Test: `apps/agent-server/tests/agent/policy/test_interrupt.py`

- [ ] **Step 1: 扩展 resolver 输入**

输入必须完整合成：

```txt
provider manifest interrupt config
harness policy
runtime environment
capability action/risk
provider/resource profile
```

- [ ] **Step 2: 在 wrap_tool_call 中 interrupt**

执行序列：

```txt
revalidate runtime/policy/budget
-> resolve final interrupt policy
-> interrupt(payload) when required
-> validate decision
-> validate edited args
-> revalidate runtime/policy/budget again
-> execute or reject/respond
```

- [ ] **Step 3: 覆盖 approve/edit/reject/respond**

规则：

- approve：执行原调用。
- edit：工具名不可更换；参数重新做 schema、policy、budget 校验。
- reject：不执行工具，返回结构化拒绝结果。
- respond：不执行工具，把用户响应交回 agent。

- [ ] **Step 4: 运行测试并提交**

```powershell
uv run python -m pytest tests/agent/middleware/test_final_interrupt.py tests/agent/policy/test_interrupt.py -q
git add apps/agent-server
git commit -m "feat: enforce final interrupt policy at runtime"
```

## Task 11: assistant-ui 恢复 interrupts 并实现通用审批 UI

**Files:**
- Modify: `apps/desktop-host/src/assistant/RuntimeProvider.tsx`
- Modify: `apps/desktop-host/src/assistant/langGraphThreads.ts`
- Create: `apps/desktop-host/src/assistant/interrupts/interruptPayload.ts`
- Create: `apps/desktop-host/src/assistant/interrupts/GovernanceApprovalPanel.tsx`
- Delete: `apps/desktop-host/src/assistant/interrupts/DeepAgentApprovalPanel.tsx`
- Modify: `apps/desktop-host/src/assistant/ThreadView.tsx`
- Test: `apps/desktop-host/src/test/GovernanceApprovalPanel.test.tsx`
- Modify: `apps/desktop-host/src/test/langGraphThreadList.test.ts`

- [ ] **Step 1: `loadThread()` 恢复 interrupts**

返回：

```ts
return {
  messages: messagesFromThreadState(state),
  interrupts: interruptsFromThreadState(state),
};
```

- [ ] **Step 2: 实现 contract parser**

前端只接受符合 `interrupt-payload.schema.json` 的 payload。无效 payload 显示错误，不发送 resume。

- [ ] **Step 3: 实现四类决定 UI**

UI 根据 `allowedDecisions` 渲染 approve/edit/reject/respond。不得：

- 按 RFEM 工具名写特例。
- 默认允许后端未声明的决定。
- 在前端认为审批已通过后直接执行工具。

- [ ] **Step 4: 发送标准 resume command**

```ts
await sendCommand({
  resume: {
    decisions: orderedDecisions,
    runtimeRevision: interrupt.runtimeRevision,
  },
});
```

- [ ] **Step 5: 运行测试并提交**

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- src/test/GovernanceApprovalPanel.test.tsx src/test/langGraphThreadList.test.ts
git add apps/desktop-host/src
git commit -m "feat: add governed approval and interrupt restore"
```

## Task 12: HITL 集成与重连测试

**Files:**
- Create: `apps/agent-server/tests/integration/test_hitl_resume.py`
- Create: `apps/desktop-host/src/test/hitlReconnect.test.ts`
- Modify: `scripts/smoke-core-loop.ps1`

- [ ] **Step 1: 后端集成测试**

覆盖：

```txt
interrupt
same thread resume
different thread reject
runtime revision changed before resume
provider stopped before resume
tool disabled before resume
edited args invalid
```

- [ ] **Step 2: 前端重连测试**

切换线程或刷新后 pending interrupt 必须重新显示，提交后从 thread state 消失。

- [ ] **Step 3: 运行测试并提交**

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest tests/integration/test_hitl_resume.py -q
cd D:\AI\Opendesign\apps\desktop-host
npm test -- src/test/hitlReconnect.test.ts
git add apps/agent-server apps/desktop-host scripts/smoke-core-loop.ps1
git commit -m "test: cover durable governed hitl"
```

### 阶段 3 验收门

- Agent Server thread 刷新后 interrupt 可恢复。
- edit 后参数重新校验。
- resume 前 runtime/policy/budget 全部重新计算。
- 前端不能绕过 allowed decisions。

---

# 阶段 4：Trace Contract、LangSmith 与 Eval

## Task 13: 实现 OpenDesign Trace Contract

**Files:**
- Create: `apps/agent-server/app/agent/governance/trace.py`
- Modify: `apps/agent-server/app/agent/middleware/observability.py`
- Modify: `apps/agent-server/app/observability/tracing.py`
- Test: `apps/agent-server/tests/agent/governance/test_trace.py`
- Modify: `apps/agent-server/tests/observability/test_tracing.py`

- [ ] **Step 1: 写 trace 字段测试**

每次 run 必须形成可序列化 trace record，并在 LangSmith run metadata/tags 中暴露稳定索引字段：

```txt
task_class
route
workflow_profile
policy_id
policy_version
provider_runtime_revision
error_class
```

- [ ] **Step 2: 记录决策原因**

trace 必须能回答：

```txt
为什么分类
为什么选择 capability
为什么工具可见/不可见
为什么选择 workflow/Deep Agent
为什么需要审批
为什么错误后停止/重试/fallback
```

- [ ] **Step 3: 运行测试并提交**

```powershell
uv run python -m pytest tests/agent/governance/test_trace.py tests/observability/test_tracing.py -q
git add apps/agent-server
git commit -m "feat: implement governance trace contract"
```

## Task 14: 建立 trace-based eval runner

**Files:**
- Create: `apps/agent-server/app/evals/cases.yaml`
- Create: `apps/agent-server/app/evals/runner.py`
- Create: `apps/agent-server/app/evals/assertions.py`
- Create: `apps/agent-server/tests/evals/test_eval_runner.py`
- Modify: `apps/agent-server/tests/evals/test_agent_canaries.py`

- [ ] **Step 1: 将 canary 数据化**

至少包含：

```txt
current_weather_nanjing
provider_status_no_model_guessing
disabled_web_search
provider_stopped
software_write_requires_approval
software_read_does_not_require_write_approval
unknown_high_risk_asks_user
dynamic_provider_tool_hidden_without_metadata
```

不加入 RAG case。

- [ ] **Step 2: runner 断言 trace，不只比对文本**

断言器支持：

```txt
classification
route
workflow
visible/hidden tools
tool count
interrupt
error class
forbidden behavior
```

- [ ] **Step 3: 可选 LangSmith dataset adapter**

当设置 LangSmith 环境变量时上传/运行 dataset；未设置时本地 runner 仍可完整执行。

- [ ] **Step 4: 运行测试并提交**

```powershell
uv run python -m pytest tests/evals -q
git add apps/agent-server
git commit -m "test: add trace based governance evals"
```

### 阶段 4 验收门

- 任一 canary 失败可指出具体行为字段。
- 南京天气回归可检测 query 重写和多次工具调用。
- policy、route、approval 的原因可从 trace 重建。

---

# 阶段 5：动态能力接入标准

## Task 15: 通用 Provider Runtime Adapter

**Files:**
- Create: `apps/desktop-host/src-tauri/src/services/provider_runtime.rs`
- Create: `apps/desktop-host/src-tauri/src/services/provider_runtime_registry.rs`
- Create: `apps/desktop-host/src-tauri/src/commands/providers.rs`
- Modify: `apps/desktop-host/src-tauri/src/commands/mcp_servers.rs`
- Modify: `apps/desktop-host/src-tauri/src/services/process_supervisor.rs`
- Modify: `apps/desktop-host/src-tauri/src/lib.rs`
- Test: `apps/desktop-host/src-tauri/tests/provider_runtime_tests.rs`

- [ ] **Step 1: 定义 adapter trait**

```rust
pub trait ProviderRuntimeAdapter {
    fn provider_id(&self) -> &str;
    fn install(&self) -> Result<ProviderInstallResult>;
    fn launch_spec(&self) -> Result<ProviderLaunchSpec>;
    fn health_spec(&self) -> Result<ProviderHealthSpec>;
}
```

- [ ] **Step 2: RFEM 变为第一个 adapter**

RFEM 专用路径、preflight 和 env 逻辑保留在 RFEM adapter 内，不再出现在通用 commands、catalog 或 governance。

- [ ] **Step 3: 使用 fake provider 验证可扩展性**

测试注册第二个 adapter 后，通用 install/start/stop/health command 无需新增 `if provider_id == ...`。

- [ ] **Step 4: 运行测试并提交**

```powershell
cargo test --test provider_runtime_tests
git add apps/desktop-host/src-tauri
git commit -m "feat: generalize provider runtime adapters"
```

## Task 16: 运行时发现工具的 Mode B middleware

**Files:**
- Create: `apps/agent-server/app/agent/tools/dynamic_runtime.py`
- Create: `apps/agent-server/app/agent/middleware/dynamic_capability_tools.py`
- Modify: `apps/agent-server/app/mcp/session_manager.py`
- Test: `apps/agent-server/tests/agent/middleware/test_dynamic_capability_tools.py`

- [ ] **Step 1: 写失败测试**

覆盖：

```txt
new runtime tool appears without graph rebuild
tool has capability metadata -> visible when policy allows
tool missing capability metadata -> hidden
wrap_tool_call binds discovered handler
provider revision change invalidates cache
dynamic tool still obeys budget/HITL/error policy
```

- [ ] **Step 2: 实现 runtime discovery cache**

缓存键：

```txt
providerId + endpoint + runtimeRevision
```

provider 停止、endpoint 变化或 revision 变化必须关闭旧 session 并失效缓存。

- [ ] **Step 3: 防止 stateful provider 并行冲突**

同一 stateful provider 同一 thread 的动态工具调用串行化；per-thread specialist subgraph 必须配置 run limit。

- [ ] **Step 4: 运行测试并提交**

```powershell
uv run python -m pytest tests/agent/middleware/test_dynamic_capability_tools.py -q
git add apps/agent-server
git commit -m "feat: add runtime discovered governed tools"
```

## Task 17: Capability Manager 接入通用 provider

**Files:**
- Create: `apps/desktop-host/src/lib/capabilityRegistry.ts`
- Modify: `apps/desktop-host/src/lib/commands.ts`
- Modify: `apps/desktop-host/src/capabilities/CapabilityManagerProvider.tsx`
- Modify: `apps/desktop-host/src/capabilities/CapabilityManagerPanel.tsx`
- Create: `apps/desktop-host/src/capabilities/ProviderConnectionDialog.tsx`
- Test: `apps/desktop-host/src/test/ProviderConnectionDialog.test.tsx`
- Modify: `apps/desktop-host/src/test/CapabilityManagerProvider.test.tsx`

- [ ] **Step 1: 前端直接读取 Capability Registry + Runtime State**

Capability Manager 不再从 Tool Registry 推导 domain/action/risk/approval。

- [ ] **Step 2: 支持通用连接记录**

第一阶段支持：

```txt
first-party managed local provider
remote MCP endpoint without auth
remote MCP endpoint with secret reference
```

secret 只保存在 Tauri secret store，前端和 registry 只持有 reference id。

- [ ] **Step 3: 不使用 react-mcp 自动前端工具注册**

`@assistant-ui/react-mcp` 可复用连接 UI 交互模式，但不得让连接工具直接进入 frontend model context；所有工具必须由 Agent Server 发现并经过后端治理。

- [ ] **Step 4: 运行测试并提交**

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- src/test/ProviderConnectionDialog.test.tsx src/test/CapabilityManagerProvider.test.tsx
npm run build
git add apps/desktop-host/src
git commit -m "feat: manage generic governed providers"
```

### 阶段 5 验收门

- 新增第二个 provider 不修改 Governance Graph。
- 新增 runtime-discovered tool 不 rebuild graph。
- 动态工具缺少 capability metadata 时不可见。
- 前端连接 provider 后不能绕过后端 policy。

---

# 阶段 6：删除旧控制面并完成架构收口

## Task 18: 删除 Tool Registry 最高控制面和旧 interrupt 逻辑

**Files:**
- Delete: `apps/agent-server/app/tool_registry/`
- Delete: `apps/agent-server/app/agent/permissions.py`
- Delete: `apps/agent-server/app/agent/tool_filtering.py`
- Delete: `apps/desktop-host/src/lib/toolRegistry.ts`
- Delete: `apps/desktop-host/src/tools/ToolRegistryProvider.tsx`
- Delete: `apps/desktop-host/src-tauri/src/commands/tool_registry.rs`
- Delete: `apps/desktop-host/src-tauri/src/services/tool_registry_store.rs`
- Delete: `packages/tool-contracts/schemas/tool-registry.schema.json`
- Delete: `packages/tool-contracts/examples/tool-registry.current.json`
- Modify: all imports and tests that reference these files

- [ ] **Step 1: 搜索旧控制面引用**

```powershell
Get-ChildItem -Path D:\AI\Opendesign -Recurse -File |
  Select-String -Pattern 'ToolRegistry|tool_registry|build_interrupt_policy|create_tool_filtering|set_tool_enabled'
```

预期：先得到待迁移引用列表。

- [ ] **Step 2: 删除兼容 facade**

不保留：

```txt
ToolRegistryProvider facade
set_tool_enabled alias
registry.enabled 状态
registry provider status
旧 Deep Agents interrupt_on map
RFEM start tool approval特例
```

- [ ] **Step 3: 更新 schema 和跨语言类型**

最终 source of truth：

```txt
Capability Registry = metadata / installed capabilities
Tool Runtime State = enabled / provider status / endpoint / revision
Harness Policy = run behavior
Workflow Profile = deterministic composition
```

- [ ] **Step 4: 运行定向测试并提交**

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest -q
cd D:\AI\Opendesign\apps\desktop-host
npm test
npm run build
cd D:\AI\Opendesign\apps\desktop-host\src-tauri
cargo test
git add -A
git commit -m "refactor: remove legacy tool registry control plane"
```

## Task 19: 更新架构文档和 Harness Contract

**Files:**
- Modify: `docs/architecture/agent-server-architecture.md`
- Modify: `docs/architecture/desktop-host-frontend-architecture.md`
- Modify: `docs/architecture/desktop-host-tauri-architecture.md`
- Modify: `docs/architecture/windows-desktop-agent-core-loop.md`
- Create: `docs/architecture/agent-harness-contract.md`
- Modify: `docs/superpowers/specs/2026-06-23-agent-harness-governance-platform-design.md`

- [ ] **Step 1: 记录实际 source of truth**

Harness Contract 必须维护：

```txt
runtime context contract
task classes
capability domains/actions/risks
policy resolution precedence
workflow selection precedence
visible tool formula
budget semantics
error classes
interrupt payload/resume semantics
trace fields
versioning rules
```

- [ ] **Step 2: 修正 checkpointer 表述**

明确：

- LangGraph Agent Server 环境由 server 自动提供 persistence。
- 直接 Python invoke 测试注入 `InMemorySaver`。
- 自托管非 Agent Server runtime 才需要显式生产 checkpointer。

- [ ] **Step 3: 标记 Knowledge/RAG 延期**

设计文档第 15 节保留目标设计，但标记为独立后续计划，不得宣称本主计划已实现。

- [ ] **Step 4: 提交**

```powershell
git add docs
git commit -m "docs: document governed agent harness contract"
```

## Task 20: 全量验收

**Files:**
- Modify: `scripts/smoke-core-loop.ps1`
- Create: `scripts/smoke-governance-platform.ps1`

- [ ] **Step 1: contracts**

```powershell
cd D:\AI\Opendesign\packages\tool-contracts
uv run python -m pytest -q
```

- [ ] **Step 2: Agent Server**

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest -q
```

- [ ] **Step 3: Desktop React**

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test
npm run build
```

- [ ] **Step 4: Tauri**

```powershell
cd D:\AI\Opendesign\apps\desktop-host\src-tauri
cargo test
cargo check
```

- [ ] **Step 5: 端到端 smoke**

`smoke-governance-platform.ps1` 必须验证：

```txt
current weather -> exactly one current lookup call
provider status -> deterministic no-model route
disable web search -> backend hides and rejects it
stop provider -> backend reports provider_stopped
software write -> interrupt -> approve -> execute
software write -> interrupt -> stop provider -> resume rejected
install second fake provider -> capability appears without governance code change
runtime-discovered tool -> visible only with metadata and policy
trace contains required fields
```

- [ ] **Step 6: 旧语义扫描**

```powershell
Get-ChildItem -Path D:\AI\Opendesign -Recurse -File |
  Select-String -Pattern 'Tool Registry as highest control|build_interrupt_policy|ToolRegistryFilteringMiddleware|set_tool_enabled'
```

预期：源代码无命中；历史 plan/spec 中的背景描述可保留。

- [ ] **Step 7: 最终提交**

```powershell
git add scripts
git commit -m "test: add governance platform acceptance smoke"
```

---

## 4. 最终架构验收矩阵

| 设计目标 | 实施任务 |
|---|---|
| Capability Registry 是能力资产目录 | Task 1-4、15、17、18 |
| Tool Runtime State 是唯一运行态 | Task 1、3、4、17、18 |
| Harness Policy 控制行为 | Task 5、6、9、10 |
| Workflow Profile 控制确定性组合 | Task 6-9 |
| Governance Graph 是顶层入口 | Task 5-9 |
| Deep Agent 只处理复杂开放任务 | Task 9 |
| Middleware 强制 prompt/tool/budget/error/HITL | Task 9-10、16 |
| Final Interrupt Policy 动态合成 | Task 10-12 |
| Agent Server persistence 支持 resume | Task 11-12、19 |
| 动态能力 Mode A / Mode B | Task 4、9、15-17 |
| Trace contract 与 trace-based eval | Task 13-14 |
| 删除旧 Tool Registry 控制面 | Task 18 |
| Provider-neutral，不写死 RFEM | Task 2、8、15-18 |
| Knowledge/RAG 延期且不伪实现 | 计划边界、Task 19 |

---

## 5. 执行策略

建议使用 `superpowers:subagent-driven-development`，但子 agent 必须按阶段顺序工作。允许并行的范围仅限同一阶段内没有共享文件的测试/文档任务；以下任务不得并行：

```txt
Task 1 -> Task 2/3 -> Task 4
Task 5 -> Task 6 -> Task 7/8 -> Task 9
Task 9 -> Task 10 -> Task 11 -> Task 12
Task 13 -> Task 14
Task 15 -> Task 16 -> Task 17
Task 18 -> Task 19 -> Task 20
```

每完成一个阶段必须运行该阶段验收门，失败时不得进入下一阶段。

---

## 6. 自审

### Spec coverage

已覆盖设计文档第 5-14、16-18 节。第 15 节 Knowledge / RAG 明确延期，不计为本计划缺口。

### 官方约束检查

- 使用 LangGraph Governance Graph 混合确定性 workflow 与 agent node。
- 使用 LangChain middleware 做 tool selection、dynamic registration、budget、error 和 HITL。
- 运行于 Agent Server 时不手动绑定内存 checkpointer。
- assistant-ui 恢复 thread interrupts 并通过 command resume。
- per-thread stateful subgraph 禁止并行冲突。

### 迁移策略检查

本计划不保留旧 Tool Registry 控制面兼容层。阶段 1-5 允许旧文件暂时存在作为迁移来源，但阶段 6 必须删除旧 reader、writer、facade、filtering 和 interrupt resolver。

### Provider-neutral 检查

Governance、policy、workflow、trace 和 UI contract 不得引用 `rfem`。RFEM 只允许存在于：

```txt
provider manifest
RFEM provider runtime adapter
RFEM 专用 skill
RFEM provider tests/fixtures
```
