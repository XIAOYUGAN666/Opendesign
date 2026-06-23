# Agent Harness Governance Platform Foundation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal（目标）：** 建立 OpenDesign Capability-Oriented Workflow Platform 的后端基础闭环，包括 schema contracts、Capability Registry、Tool Runtime State、Harness Policy、Governance Graph、执行期 middleware、Final Interrupt Policy 和 canary eval。

**Architecture（架构）：** `make_agent()` 不再直接返回裸 Deep Agent，而是返回 LangGraph Governance Graph。Governance Graph 负责 runtime context、任务分类、能力检测、policy 解析、工具可见性、路由和 workflow 编排；Deep Agent 作为复杂开放式任务 route，被 Governance Graph 和 middleware 约束。

**Tech Stack（技术栈）：** Python 3.11+、Pydantic v2、LangGraph、LangChain middleware、Deep Agents、jsonschema、pytest、pytest-asyncio、LangSmith-compatible trace fields。

---

## 范围检查

已确认的设计 spec 覆盖多个独立子系统。这个计划只实现第一个可独立验证的后端基础切片：

- 共享 JSON schema contracts。
- Python 后端能力、policy、runtime state 模型。
- Governance Graph 取代裸 Deep Agent 入口。
- `status_query` 和 `current_lookup` 的确定性 route 骨架。
- 受治理的 Deep Agent route。
- policy tool selection、tool budget、tool error policy、final interrupt policy。
- 后端 canary eval。

这些内容单独成后续计划：

- Desktop Host capability manager UI。
- Tauri 侧 Tool Runtime State writer 迁移。
- 知识库 ingestion、embedding、vector store 管理。
- 完整 engineering software workflow profiles。
- 生产级 LangSmith dashboard 和托管 eval 自动化。

## 文件结构

本计划会创建或修改这些文件：

- `packages/tool-contracts/schemas/capability-registry.schema.json`
- `packages/tool-contracts/schemas/tool-runtime-state.schema.json`
- `packages/tool-contracts/schemas/harness-policy.schema.json`
- `packages/tool-contracts/schemas/workflow-profile.schema.json`
- `packages/tool-contracts/schemas/eval-case.schema.json`
- `packages/tool-contracts/examples/capability-registry.example.json`
- `packages/tool-contracts/examples/tool-runtime-state.example.json`
- `packages/tool-contracts/examples/harness-policy.example.json`
- `packages/tool-contracts/examples/workflow-profile.example.json`
- `packages/tool-contracts/examples/eval-case.example.json`
- `packages/tool-contracts/tests/test_schemas.py`
- `apps/agent-server/app/agent/capabilities/models.py`
- `apps/agent-server/app/agent/capabilities/registry.py`
- `apps/agent-server/app/agent/capabilities/defaults.yaml`
- `apps/agent-server/app/agent/policy/models.py`
- `apps/agent-server/app/agent/policy/resolver.py`
- `apps/agent-server/app/agent/policy/defaults.yaml`
- `apps/agent-server/app/agent/policy/interrupt.py`
- `apps/agent-server/app/agent/tools/runtime_state.py`
- `apps/agent-server/app/agent/tools/visibility.py`
- `apps/agent-server/app/agent/governance/state.py`
- `apps/agent-server/app/agent/governance/context.py`
- `apps/agent-server/app/agent/governance/classifier.py`
- `apps/agent-server/app/agent/governance/capability_detection.py`
- `apps/agent-server/app/agent/governance/routing.py`
- `apps/agent-server/app/agent/governance/graph.py`
- `apps/agent-server/app/agent/workflows/provider_status.py`
- `apps/agent-server/app/agent/workflows/current_lookup.py`
- `apps/agent-server/app/agent/workflows/deep_agent_route.py`
- `apps/agent-server/app/agent/middleware/policy_tool_selection.py`
- `apps/agent-server/app/agent/middleware/tool_budget.py`
- `apps/agent-server/app/agent/middleware/tool_error_policy.py`
- `apps/agent-server/app/agent/middleware/observability.py`
- `apps/agent-server/app/agent/agent.py`
- `apps/agent-server/tests/agent/capabilities/test_registry.py`
- `apps/agent-server/tests/agent/policy/test_resolver.py`
- `apps/agent-server/tests/agent/policy/test_interrupt.py`
- `apps/agent-server/tests/agent/governance/test_context.py`
- `apps/agent-server/tests/agent/governance/test_classifier.py`
- `apps/agent-server/tests/agent/governance/test_capability_detection.py`
- `apps/agent-server/tests/agent/governance/test_graph.py`
- `apps/agent-server/tests/agent/test_tool_visibility.py`
- `apps/agent-server/tests/agent/middleware/test_policy_tool_selection.py`
- `apps/agent-server/tests/agent/middleware/test_tool_budget.py`
- `apps/agent-server/tests/agent/middleware/test_tool_error_policy.py`
- `apps/agent-server/tests/evals/test_agent_canaries.py`

---

### Task 1: 共享 Schema Contracts

**文件：**
- 创建：`packages/tool-contracts/schemas/capability-registry.schema.json`
- 创建：`packages/tool-contracts/schemas/tool-runtime-state.schema.json`
- 创建：`packages/tool-contracts/schemas/harness-policy.schema.json`
- 创建：`packages/tool-contracts/schemas/workflow-profile.schema.json`
- 创建：`packages/tool-contracts/schemas/eval-case.schema.json`
- 创建：`packages/tool-contracts/examples/*.example.json`
- 修改：`packages/tool-contracts/tests/test_schemas.py`

- [ ] **Step 1: 先写失败的 schema 测试**

在 `packages/tool-contracts/tests/test_schemas.py` 末尾加入：

```python
def test_capability_registry_matches_schema() -> None:
    validate("capability-registry.schema.json", "capability-registry.example.json")


def test_tool_runtime_state_matches_schema() -> None:
    validate("tool-runtime-state.schema.json", "tool-runtime-state.example.json")


def test_harness_policy_matches_schema() -> None:
    validate("harness-policy.schema.json", "harness-policy.example.json")


def test_workflow_profile_matches_schema() -> None:
    validate("workflow-profile.schema.json", "workflow-profile.example.json")


def test_eval_case_matches_schema() -> None:
    validate("eval-case.schema.json", "eval-case.example.json")
```

- [ ] **Step 2: 运行测试并确认失败**

```powershell
cd D:\AI\Opendesign\packages\tool-contracts
uv run python -m pytest tests/test_schemas.py -q
```

预期：失败，因为新 schema 和 example 文件尚不存在。

- [ ] **Step 3: 创建 capability schema 和 example**

创建 `packages/tool-contracts/schemas/capability-registry.schema.json`：

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://opendesign.local/schemas/capability-registry.schema.json",
  "type": "object",
  "required": ["version", "capabilities"],
  "properties": {
    "version": { "type": "integer", "minimum": 1 },
    "capabilities": {
      "type": "array",
      "items": {
        "type": "object",
        "required": ["capabilityId", "providerId", "domain", "resourceType", "actions", "risks", "execution"],
        "properties": {
          "capabilityId": { "type": "string", "minLength": 1 },
          "providerId": { "type": "string", "minLength": 1 },
          "domain": { "enum": ["web", "knowledge", "engineering_software", "workspace", "frontend", "system", "compute", "communication", "database"] },
          "resourceType": { "type": "string", "minLength": 1 },
          "actions": { "type": "array", "items": { "type": "string" }, "minItems": 1 },
          "risks": { "type": "array", "items": { "type": "string" }, "minItems": 1 },
          "execution": { "enum": ["server", "mcp", "client"] },
          "profiles": { "type": "object", "additionalProperties": true }
        },
        "additionalProperties": false
      }
    }
  },
  "additionalProperties": false
}
```

创建 `packages/tool-contracts/examples/capability-registry.example.json`：

```json
{
  "version": 1,
  "capabilities": [
    {
      "capabilityId": "system_status",
      "providerId": "opendesign-system",
      "domain": "system",
      "resourceType": "runtime_status",
      "actions": ["read"],
      "risks": ["read"],
      "execution": "server",
      "profiles": {}
    }
  ]
}
```

- [ ] **Step 4: 创建剩余四个 schema 和 example**

为 `tool-runtime-state`、`harness-policy`、`workflow-profile`、`eval-case` 创建严格 schema，至少覆盖下列 example 字段。

`packages/tool-contracts/examples/tool-runtime-state.example.json`：

```json
{
  "version": 1,
  "revision": 1,
  "providers": [
    { "providerId": "opendesign-system", "status": "running" }
  ],
  "tools": [
    {
      "toolName": "read_system_status",
      "capabilityId": "system_status",
      "providerId": "opendesign-system",
      "enabled": true,
      "execution": "server",
      "ui": { "placement": "hidden" }
    }
  ]
}
```

`packages/tool-contracts/examples/harness-policy.example.json`：

```json
{
  "version": 1,
  "policies": {
    "status_query": {
      "allowedDomains": ["system"],
      "allowedActions": ["read"],
      "allowedRisks": ["read"],
      "toolBudget": { "maxToolCalls": 0, "maxCallsPerTool": {}, "allowQueryRewrite": false },
      "failurePolicy": { "networkError": "stop", "providerStopped": "stop", "validationError": "return_error", "unexpectedError": "return_error" },
      "approvalPolicy": { "requiresApproval": false },
      "routePolicy": { "route": "deterministic", "workflow": "provider_status" }
    }
  }
}
```

`packages/tool-contracts/examples/workflow-profile.example.json`：

```json
{
  "version": 1,
  "workflows": [
    {
      "workflowId": "provider_status",
      "taskClass": "status_query",
      "requiredDomains": ["system"],
      "steps": ["read_tool_runtime_state", "summarize_status"]
    }
  ]
}
```

`packages/tool-contracts/examples/eval-case.example.json`：

```json
{
  "version": 1,
  "cases": [
    {
      "id": "provider_status_no_model_guessing",
      "input": "当前有哪些能力可用",
      "expectedTaskClass": "status_query",
      "expectedRoute": "deterministic",
      "forbiddenToolCalls": ["web_search"]
    }
  ]
}
```

- [ ] **Step 5: 运行 schema 测试并确认通过**

```powershell
cd D:\AI\Opendesign\packages\tool-contracts
uv run python -m pytest tests/test_schemas.py -q
```

预期：通过。

- [ ] **Step 6: 提交**

```powershell
git add packages/tool-contracts/schemas packages/tool-contracts/examples packages/tool-contracts/tests/test_schemas.py
git commit -m "feat: add agent governance contract schemas"
```

---

### Task 2: Capability 与 Harness Policy 后端模型

**文件：**
- 创建：`apps/agent-server/app/agent/capabilities/models.py`
- 创建：`apps/agent-server/app/agent/capabilities/registry.py`
- 创建：`apps/agent-server/app/agent/capabilities/defaults.yaml`
- 创建：`apps/agent-server/app/agent/policy/models.py`
- 创建：`apps/agent-server/app/agent/policy/resolver.py`
- 创建：`apps/agent-server/app/agent/policy/defaults.yaml`
- 修改：`apps/agent-server/pyproject.toml`
- 测试：`apps/agent-server/tests/agent/capabilities/test_registry.py`
- 测试：`apps/agent-server/tests/agent/policy/test_resolver.py`

- [ ] **Step 1: 写失败测试**

创建 `apps/agent-server/tests/agent/capabilities/test_registry.py`：

```python
from app.agent.capabilities.registry import load_builtin_capability_registry


def test_builtin_capabilities_include_system_status() -> None:
    registry = load_builtin_capability_registry()
    capability = registry.by_id("system_status")

    assert capability.domain == "system"
    assert capability.actions == ["read"]
    assert capability.risks == ["read"]
```

创建 `apps/agent-server/tests/agent/policy/test_resolver.py`：

```python
from app.agent.policy.resolver import load_builtin_harness_policy, resolve_policy


def test_resolve_status_query_policy_routes_to_provider_status() -> None:
    policies = load_builtin_harness_policy()
    policy = resolve_policy("status_query", policies)

    assert policy.routePolicy.route == "deterministic"
    assert policy.routePolicy.workflow == "provider_status"
    assert policy.toolBudget.maxToolCalls == 0
```

- [ ] **Step 2: 运行测试并确认失败**

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest tests/agent/capabilities/test_registry.py tests/agent/policy/test_resolver.py -q
```

预期：失败，因为模块还不存在。

- [ ] **Step 3: 实现 capability models**

创建 `apps/agent-server/app/agent/capabilities/models.py`：

```python
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

CapabilityDomain = Literal[
    "web",
    "knowledge",
    "engineering_software",
    "workspace",
    "frontend",
    "system",
    "compute",
    "communication",
    "database",
]
ExecutionLocation = Literal["server", "mcp", "client"]


class Capability(BaseModel):
    capabilityId: str
    providerId: str
    domain: CapabilityDomain
    resourceType: str
    actions: list[str] = Field(min_length=1)
    risks: list[str] = Field(min_length=1)
    execution: ExecutionLocation
    profiles: dict[str, object] = Field(default_factory=dict)


class CapabilityRegistry(BaseModel):
    version: int = 1
    capabilities: list[Capability]

    def by_id(self, capability_id: str) -> Capability:
        for capability in self.capabilities:
            if capability.capabilityId == capability_id:
                return capability
        raise KeyError(capability_id)
```

- [ ] **Step 4: 实现 policy models**

创建 `apps/agent-server/app/agent/policy/models.py`：

```python
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

TaskClass = Literal[
    "general_chat",
    "current_lookup",
    "status_query",
    "knowledge_query",
    "software_read",
    "software_write",
    "software_execute",
    "software_export",
    "research",
    "workspace_file",
    "composite_workflow",
    "unknown",
]


class ToolBudget(BaseModel):
    maxToolCalls: int = Field(ge=0)
    maxCallsPerTool: dict[str, int] = Field(default_factory=dict)
    allowQueryRewrite: bool = False


class FailurePolicy(BaseModel):
    networkError: Literal["stop", "retry_once", "fallback"] = "stop"
    providerStopped: Literal["stop", "ask_user"] = "stop"
    validationError: Literal["return_error", "ask_user"] = "return_error"
    unexpectedError: Literal["return_error", "raise"] = "return_error"


class ApprovalPolicy(BaseModel):
    requiresApproval: bool


class RoutePolicy(BaseModel):
    route: Literal["deterministic", "deep_agent", "workflow_or_deep_agent", "ask_user"]
    workflow: str | None = None


class HarnessPolicy(BaseModel):
    allowedDomains: list[str]
    allowedActions: list[str]
    allowedRisks: list[str]
    toolBudget: ToolBudget
    failurePolicy: FailurePolicy
    approvalPolicy: ApprovalPolicy
    routePolicy: RoutePolicy


class HarnessPolicySet(BaseModel):
    version: int = 1
    policies: dict[TaskClass, HarnessPolicy]
```

- [ ] **Step 5: 实现 defaults 与 loader**

创建 `apps/agent-server/app/agent/capabilities/defaults.yaml`：

```yaml
version: 1
capabilities:
  - capabilityId: system_status
    providerId: opendesign-system
    domain: system
    resourceType: runtime_status
    actions: [read]
    risks: [read]
    execution: server
    profiles: {}
  - capabilityId: web_search
    providerId: opendesign-agent-native
    domain: web
    resourceType: external_web
    actions: [search]
    risks: [external_effect]
    execution: server
    profiles: {}
```

创建 `apps/agent-server/app/agent/capabilities/registry.py`：

```python
from __future__ import annotations

from pathlib import Path

import yaml

from app.agent.capabilities.models import CapabilityRegistry

DEFAULTS_PATH = Path(__file__).with_name("defaults.yaml")


def load_capability_registry(path: Path) -> CapabilityRegistry:
    return CapabilityRegistry.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))


def load_builtin_capability_registry() -> CapabilityRegistry:
    return load_capability_registry(DEFAULTS_PATH)
```

创建 `apps/agent-server/app/agent/policy/defaults.yaml`：

```yaml
version: 1
policies:
  status_query:
    allowedDomains: [system]
    allowedActions: [read]
    allowedRisks: [read]
    toolBudget:
      maxToolCalls: 0
      maxCallsPerTool: {}
      allowQueryRewrite: false
    failurePolicy:
      networkError: stop
      providerStopped: stop
      validationError: return_error
      unexpectedError: return_error
    approvalPolicy:
      requiresApproval: false
    routePolicy:
      route: deterministic
      workflow: provider_status
  current_lookup:
    allowedDomains: [web, system]
    allowedActions: [search, read]
    allowedRisks: [read, external_effect]
    toolBudget:
      maxToolCalls: 1
      maxCallsPerTool:
        web_search: 1
      allowQueryRewrite: false
    failurePolicy:
      networkError: stop
      providerStopped: stop
      validationError: return_error
      unexpectedError: return_error
    approvalPolicy:
      requiresApproval: false
    routePolicy:
      route: deterministic
      workflow: current_lookup
  unknown:
    allowedDomains: []
    allowedActions: []
    allowedRisks: []
    toolBudget:
      maxToolCalls: 0
      maxCallsPerTool: {}
      allowQueryRewrite: false
    failurePolicy:
      networkError: stop
      providerStopped: stop
      validationError: return_error
      unexpectedError: return_error
    approvalPolicy:
      requiresApproval: false
    routePolicy:
      route: ask_user
      workflow: null
```

创建 `apps/agent-server/app/agent/policy/resolver.py`：

```python
from __future__ import annotations

from pathlib import Path

import yaml

from app.agent.policy.models import HarnessPolicy, HarnessPolicySet, TaskClass

DEFAULTS_PATH = Path(__file__).with_name("defaults.yaml")


def load_harness_policy(path: Path) -> HarnessPolicySet:
    return HarnessPolicySet.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))


def load_builtin_harness_policy() -> HarnessPolicySet:
    return load_harness_policy(DEFAULTS_PATH)


def resolve_policy(task_class: TaskClass, policy_set: HarnessPolicySet) -> HarnessPolicy:
    return policy_set.policies.get(task_class) or policy_set.policies["unknown"]
```

- [ ] **Step 6: 增加 PyYAML 依赖**

在 `apps/agent-server/pyproject.toml` dependencies 中加入：

```toml
  "PyYAML>=6.0.0",
```

- [ ] **Step 7: 运行测试并确认通过**

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest tests/agent/capabilities/test_registry.py tests/agent/policy/test_resolver.py -q
```

预期：通过。

- [ ] **Step 8: 提交**

```powershell
git add apps/agent-server/pyproject.toml apps/agent-server/app/agent/capabilities apps/agent-server/app/agent/policy apps/agent-server/tests/agent/capabilities apps/agent-server/tests/agent/policy
git commit -m "feat: add capability and harness policy models"
```

---

### Task 3: Runtime Context、任务分类与能力检测

**文件：**
- 修改：`apps/agent-server/app/agent/models.py`
- 创建：`apps/agent-server/app/agent/governance/context.py`
- 创建：`apps/agent-server/app/agent/governance/classifier.py`
- 创建：`apps/agent-server/app/agent/governance/capability_detection.py`
- 测试：`apps/agent-server/tests/agent/governance/test_context.py`
- 测试：`apps/agent-server/tests/agent/governance/test_classifier.py`
- 测试：`apps/agent-server/tests/agent/governance/test_capability_detection.py`

- [ ] **Step 1: 写失败测试**

创建 `apps/agent-server/tests/agent/governance/test_context.py`：

```python
from app.agent.governance.context import normalize_runtime_context


def test_normalize_runtime_context_injects_current_date() -> None:
    context = normalize_runtime_context({"modelName": "dynamic"})

    assert context.modelName == "dynamic"
    assert context.timezone == "Asia/Shanghai"
    assert context.locale == "zh-CN"
    assert context.currentDate
```

创建 `apps/agent-server/tests/agent/governance/test_classifier.py`：

```python
from langchain_core.messages import HumanMessage

from app.agent.governance.classifier import classify_task


def test_classify_current_lookup() -> None:
    assert classify_task([HumanMessage(content="现在南京是什么天气")]) == "current_lookup"


def test_classify_status_query() -> None:
    assert classify_task([HumanMessage(content="当前有哪些能力可用")]) == "status_query"
```

创建 `apps/agent-server/tests/agent/governance/test_capability_detection.py`：

```python
from app.agent.governance.capability_detection import detect_required_capabilities


def test_current_lookup_requires_web_search() -> None:
    assert detect_required_capabilities("current_lookup") == ["web_search"]


def test_status_query_requires_system_status() -> None:
    assert detect_required_capabilities("status_query") == ["system_status"]
```

- [ ] **Step 2: 运行测试并确认失败**

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest tests/agent/governance/test_context.py tests/agent/governance/test_classifier.py tests/agent/governance/test_capability_detection.py -q
```

预期：失败。

- [ ] **Step 3: 扩展 runtime context**

在 `apps/agent-server/app/agent/models.py` 中将 `AgentRuntimeContext` 改为：

```python
class AgentRuntimeContext(BaseModel):
    modelName: ModelId = "dynamic"
    currentDate: str | None = None
    timezone: str = "Asia/Shanghai"
    locale: str = "zh-CN"
    workspaceId: str | None = None
    threadId: str | None = None
    userLocation: str | None = None
    toolMode: Literal["auto", "off", "search", "all"] = "auto"
    environment: Literal["development", "production"] = "development"
```

如果 `Literal` 已经导入，复用现有导入。

- [ ] **Step 4: 实现 context、classifier、capability detection**

创建 `apps/agent-server/app/agent/governance/context.py`：

```python
from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

from app.agent.models import AgentRuntimeContext


def normalize_runtime_context(raw: object | None) -> AgentRuntimeContext:
    data = raw if isinstance(raw, dict) else {}
    context = AgentRuntimeContext.model_validate(data)
    if context.currentDate:
        return context
    today = datetime.now(ZoneInfo(context.timezone)).date().isoformat()
    return context.model_copy(update={"currentDate": today})
```

创建 `apps/agent-server/app/agent/governance/classifier.py`：

```python
from __future__ import annotations

from langchain_core.messages import BaseMessage

from app.agent.policy.models import TaskClass

CURRENT_LOOKUP_TERMS = ("现在", "当前", "今天", "实时", "最新", "天气", "汇率")
STATUS_TERMS = ("能力", "工具", "provider", "mcp", "状态", "可用", "启用")


def _last_user_text(messages: list[BaseMessage]) -> str:
    for message in reversed(messages):
        if message.type == "human":
            return str(message.content)
    return ""


def classify_task(messages: list[BaseMessage]) -> TaskClass:
    text = _last_user_text(messages).lower()
    if any(term in text for term in CURRENT_LOOKUP_TERMS):
        return "current_lookup"
    if any(term in text for term in STATUS_TERMS):
        return "status_query"
    return "unknown"
```

创建 `apps/agent-server/app/agent/governance/capability_detection.py`：

```python
from __future__ import annotations

from app.agent.policy.models import TaskClass


def detect_required_capabilities(task_class: TaskClass) -> list[str]:
    if task_class == "current_lookup":
        return ["web_search"]
    if task_class == "status_query":
        return ["system_status"]
    return []
```

- [ ] **Step 5: 运行测试并确认通过**

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest tests/agent/governance/test_context.py tests/agent/governance/test_classifier.py tests/agent/governance/test_capability_detection.py -q
```

预期：通过。

- [ ] **Step 6: 提交**

```powershell
git add apps/agent-server/app/agent/models.py apps/agent-server/app/agent/governance apps/agent-server/tests/agent/governance
git commit -m "feat: add governance context and task classification"
```

---

### Task 4: Tool Runtime State 与工具可见性

**文件：**
- 创建：`apps/agent-server/app/agent/tools/runtime_state.py`
- 创建：`apps/agent-server/app/agent/tools/visibility.py`
- 测试：`apps/agent-server/tests/agent/test_tool_visibility.py`

- [ ] **Step 1: 写失败测试**

创建 `apps/agent-server/tests/agent/test_tool_visibility.py`：

```python
from app.agent.capabilities.models import Capability, CapabilityRegistry
from app.agent.policy.models import ApprovalPolicy, FailurePolicy, HarnessPolicy, RoutePolicy, ToolBudget
from app.agent.tools.runtime_state import ProviderRuntime, ToolRuntime, ToolRuntimeState
from app.agent.tools.visibility import resolve_visible_tool_names


def test_visibility_requires_capability_runtime_and_policy() -> None:
    capabilities = CapabilityRegistry(
        capabilities=[
            Capability(
                capabilityId="web_search",
                providerId="native",
                domain="web",
                resourceType="external_web",
                actions=["search"],
                risks=["external_effect"],
                execution="server",
            )
        ]
    )
    runtime = ToolRuntimeState(
        providers=[ProviderRuntime(providerId="native", status="running")],
        tools=[
            ToolRuntime(
                toolName="web_search",
                capabilityId="web_search",
                providerId="native",
                enabled=True,
                execution="server",
            )
        ],
    )
    policy = HarnessPolicy(
        allowedDomains=["web"],
        allowedActions=["search"],
        allowedRisks=["external_effect"],
        toolBudget=ToolBudget(maxToolCalls=1),
        failurePolicy=FailurePolicy(),
        approvalPolicy=ApprovalPolicy(requiresApproval=False),
        routePolicy=RoutePolicy(route="deterministic", workflow="current_lookup"),
    )

    assert resolve_visible_tool_names(capabilities, runtime, policy) == ["web_search"]
```

- [ ] **Step 2: 运行测试并确认失败**

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest tests/agent/test_tool_visibility.py -q
```

预期：失败。

- [ ] **Step 3: 实现 runtime state 和 visibility**

创建 `apps/agent-server/app/agent/tools/runtime_state.py`：

```python
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class ProviderRuntime(BaseModel):
    providerId: str
    status: Literal["running", "stopped", "error"]


class ToolRuntime(BaseModel):
    toolName: str
    capabilityId: str
    providerId: str
    enabled: bool
    execution: Literal["server", "mcp", "client"]
    ui: dict[str, object] = Field(default_factory=dict)


class ToolRuntimeState(BaseModel):
    version: int = 1
    revision: int = 1
    providers: list[ProviderRuntime]
    tools: list[ToolRuntime]

    def running_provider_ids(self) -> set[str]:
        return {provider.providerId for provider in self.providers if provider.status == "running"}
```

创建 `apps/agent-server/app/agent/tools/visibility.py`：

```python
from __future__ import annotations

from app.agent.capabilities.models import CapabilityRegistry
from app.agent.policy.models import HarnessPolicy
from app.agent.tools.runtime_state import ToolRuntimeState


def resolve_visible_tool_names(
    capabilities: CapabilityRegistry,
    runtime: ToolRuntimeState,
    policy: HarnessPolicy,
) -> list[str]:
    running_provider_ids = runtime.running_provider_ids()
    visible: list[str] = []
    for tool in runtime.tools:
        if not tool.enabled or tool.providerId not in running_provider_ids:
            continue
        capability = capabilities.by_id(tool.capabilityId)
        if capability.domain not in policy.allowedDomains:
            continue
        if not set(capability.actions).intersection(policy.allowedActions):
            continue
        if not set(capability.risks).issubset(set(policy.allowedRisks)):
            continue
        visible.append(tool.toolName)
    return visible
```

- [ ] **Step 4: 运行测试并确认通过**

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest tests/agent/test_tool_visibility.py -q
```

预期：通过。

- [ ] **Step 5: 提交**

```powershell
git add apps/agent-server/app/agent/tools apps/agent-server/tests/agent/test_tool_visibility.py
git commit -m "feat: resolve visible tools from capability policy"
```

---

### Task 5: Final Interrupt Policy Resolver

**文件：**
- 创建：`apps/agent-server/app/agent/policy/interrupt.py`
- 测试：`apps/agent-server/tests/agent/policy/test_interrupt.py`

- [ ] **Step 1: 写失败测试**

创建 `apps/agent-server/tests/agent/policy/test_interrupt.py`：

```python
from app.agent.capabilities.models import Capability
from app.agent.policy.interrupt import resolve_final_interrupt_policy
from app.agent.policy.models import ApprovalPolicy, FailurePolicy, HarnessPolicy, RoutePolicy, ToolBudget


def test_write_risk_requires_interrupt_when_policy_requires_approval() -> None:
    capability = Capability(
        capabilityId="software_write",
        providerId="software",
        domain="engineering_software",
        resourceType="desktop_software",
        actions=["update"],
        risks=["write"],
        execution="mcp",
    )
    policy = HarnessPolicy(
        allowedDomains=["engineering_software"],
        allowedActions=["update"],
        allowedRisks=["write"],
        toolBudget=ToolBudget(maxToolCalls=3),
        failurePolicy=FailurePolicy(),
        approvalPolicy=ApprovalPolicy(requiresApproval=True),
        routePolicy=RoutePolicy(route="deep_agent"),
    )

    final = resolve_final_interrupt_policy(capability, policy, "development")

    assert final.interrupt is True
    assert final.allowedDecisions == ["approve", "reject"]
```

- [ ] **Step 2: 运行测试并确认失败**

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest tests/agent/policy/test_interrupt.py -q
```

预期：失败。

- [ ] **Step 3: 实现 resolver**

创建 `apps/agent-server/app/agent/policy/interrupt.py`：

```python
from __future__ import annotations

from pydantic import BaseModel

from app.agent.capabilities.models import Capability
from app.agent.policy.models import HarnessPolicy

WRITE_RISKS = {"write", "destructive", "expensive", "external_effect"}


class FinalInterruptPolicy(BaseModel):
    interrupt: bool
    allowedDecisions: list[str]
    requireReason: bool = False


def resolve_final_interrupt_policy(
    capability: Capability,
    policy: HarnessPolicy,
    environment: str,
) -> FinalInterruptPolicy:
    high_impact = bool(set(capability.risks).intersection(WRITE_RISKS))
    interrupt = policy.approvalPolicy.requiresApproval or high_impact
    require_reason = environment == "production" and "destructive" in capability.risks
    return FinalInterruptPolicy(
        interrupt=interrupt,
        allowedDecisions=["approve", "reject"] if interrupt else [],
        requireReason=require_reason,
    )
```

- [ ] **Step 4: 运行测试并确认通过**

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest tests/agent/policy/test_interrupt.py -q
```

预期：通过。

- [ ] **Step 5: 提交**

```powershell
git add apps/agent-server/app/agent/policy/interrupt.py apps/agent-server/tests/agent/policy/test_interrupt.py
git commit -m "feat: resolve final interrupt policy"
```

---

### Task 6: Governance Graph 骨架

**文件：**
- 创建：`apps/agent-server/app/agent/governance/state.py`
- 创建：`apps/agent-server/app/agent/governance/routing.py`
- 创建：`apps/agent-server/app/agent/governance/graph.py`
- 创建：`apps/agent-server/app/agent/workflows/provider_status.py`
- 创建：`apps/agent-server/app/agent/workflows/current_lookup.py`
- 创建：`apps/agent-server/app/agent/workflows/deep_agent_route.py`
- 测试：`apps/agent-server/tests/agent/governance/test_graph.py`

- [ ] **Step 1: 写失败测试**

创建 `apps/agent-server/tests/agent/governance/test_graph.py`：

```python
import pytest
from langchain_core.messages import HumanMessage

from app.agent.governance.graph import create_governance_graph


@pytest.mark.asyncio
async def test_governance_graph_routes_status_query_without_tool_calls() -> None:
    graph = create_governance_graph(deep_agent=None)
    result = await graph.ainvoke(
        {"messages": [HumanMessage(content="当前有哪些能力可用")]},
        context={"modelName": "dynamic", "currentDate": "2026-06-23"},
    )

    assert result["taskClass"] == "status_query"
    assert result["route"] == "provider_status"
```

- [ ] **Step 2: 运行测试并确认失败**

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest tests/agent/governance/test_graph.py -q
```

预期：失败。

- [ ] **Step 3: 实现 state 和 routing**

创建 `apps/agent-server/app/agent/governance/state.py`：

```python
from __future__ import annotations

from typing import Annotated, Any, TypedDict

from langgraph.graph.message import add_messages


class GovernanceState(TypedDict, total=False):
    messages: Annotated[list[Any], add_messages]
    runtimeContext: object
    taskClass: str
    requiredCapabilities: list[str]
    route: str
    finalResponse: str
```

创建 `apps/agent-server/app/agent/governance/routing.py`：

```python
from __future__ import annotations


def select_route(task_class: str) -> str:
    if task_class == "status_query":
        return "provider_status"
    if task_class == "current_lookup":
        return "current_lookup"
    return "deep_agent"
```

- [ ] **Step 4: 实现 workflows 和 graph**

创建 `apps/agent-server/app/agent/workflows/provider_status.py`：

```python
from __future__ import annotations


async def provider_status_workflow(state: dict) -> dict:
    return {"finalResponse": "当前能力状态由 Tool Runtime State 决定。"}
```

创建 `apps/agent-server/app/agent/workflows/current_lookup.py`：

```python
from __future__ import annotations


async def current_lookup_workflow(state: dict) -> dict:
    return {"finalResponse": "当前查询需要实时数据源；本阶段只验证路由和预算。"}
```

创建 `apps/agent-server/app/agent/workflows/deep_agent_route.py`：

```python
from __future__ import annotations


async def deep_agent_route(state: dict, deep_agent: object | None) -> dict:
    if deep_agent is None:
        return {"finalResponse": "该任务需要 Deep Agent route，但当前测试未装配 Deep Agent。"}
    result = await deep_agent.ainvoke({"messages": state["messages"]})
    return {"messages": result.get("messages", state["messages"])}
```

创建 `apps/agent-server/app/agent/governance/graph.py`：

```python
from __future__ import annotations

from typing import Any

from langgraph.graph import END, START, StateGraph

from app.agent.governance.capability_detection import detect_required_capabilities
from app.agent.governance.classifier import classify_task
from app.agent.governance.context import normalize_runtime_context
from app.agent.governance.routing import select_route
from app.agent.governance.state import GovernanceState
from app.agent.workflows.current_lookup import current_lookup_workflow
from app.agent.workflows.deep_agent_route import deep_agent_route
from app.agent.workflows.provider_status import provider_status_workflow


async def _normalize(state: GovernanceState, runtime: Any) -> dict:
    raw_context = getattr(runtime, "context", None)
    return {"runtimeContext": normalize_runtime_context(raw_context)}


async def _classify(state: GovernanceState) -> dict:
    task_class = classify_task(state["messages"])
    return {
        "taskClass": task_class,
        "requiredCapabilities": detect_required_capabilities(task_class),
    }


async def _route(state: GovernanceState) -> dict:
    return {"route": select_route(state["taskClass"])}


def create_governance_graph(deep_agent: object | None) -> Any:
    async def run_deep_agent(state: GovernanceState) -> dict:
        return await deep_agent_route(state, deep_agent)

    def route_edge(state: GovernanceState) -> str:
        return state["route"]

    graph = StateGraph(GovernanceState)
    graph.add_node("normalize_runtime_context", _normalize)
    graph.add_node("classify_task", _classify)
    graph.add_node("select_route", _route)
    graph.add_node("provider_status", provider_status_workflow)
    graph.add_node("current_lookup", current_lookup_workflow)
    graph.add_node("deep_agent", run_deep_agent)
    graph.add_edge(START, "normalize_runtime_context")
    graph.add_edge("normalize_runtime_context", "classify_task")
    graph.add_edge("classify_task", "select_route")
    graph.add_conditional_edges(
        "select_route",
        route_edge,
        {
            "provider_status": "provider_status",
            "current_lookup": "current_lookup",
            "deep_agent": "deep_agent",
        },
    )
    graph.add_edge("provider_status", END)
    graph.add_edge("current_lookup", END)
    graph.add_edge("deep_agent", END)
    return graph.compile()
```

- [ ] **Step 5: 运行测试并确认通过**

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest tests/agent/governance/test_graph.py -q
```

预期：通过。

- [ ] **Step 6: 提交**

```powershell
git add apps/agent-server/app/agent/governance apps/agent-server/app/agent/workflows apps/agent-server/tests/agent/governance/test_graph.py
git commit -m "feat: add governance graph skeleton"
```

---

### Task 7: 执行期 Middleware

**文件：**
- 创建：`apps/agent-server/app/agent/middleware/policy_tool_selection.py`
- 创建：`apps/agent-server/app/agent/middleware/tool_budget.py`
- 创建：`apps/agent-server/app/agent/middleware/tool_error_policy.py`
- 测试：`apps/agent-server/tests/agent/middleware/test_policy_tool_selection.py`
- 测试：`apps/agent-server/tests/agent/middleware/test_tool_budget.py`
- 测试：`apps/agent-server/tests/agent/middleware/test_tool_error_policy.py`

- [ ] **Step 1: 写 tool budget 失败测试**

创建 `apps/agent-server/tests/agent/middleware/test_tool_budget.py`：

```python
from langchain.agents.middleware.types import ToolCallRequest

from app.agent.middleware.tool_budget import ToolBudgetMiddleware


def test_tool_budget_rejects_call_after_limit() -> None:
    middleware = ToolBudgetMiddleware(max_tool_calls=0)
    request = ToolCallRequest(
        tool_call={"id": "call_1", "name": "web_search", "args": {}},
        tool=None,
        state={"toolCallCounts": {}},
        runtime=None,
    )

    rejected = middleware.guard(request)

    assert rejected is not None
    assert rejected.status == "error"
```

- [ ] **Step 2: 运行测试并确认失败**

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest tests/agent/middleware/test_tool_budget.py -q
```

预期：失败。

- [ ] **Step 3: 实现 ToolBudgetMiddleware**

创建 `apps/agent-server/app/agent/middleware/tool_budget.py`：

```python
from __future__ import annotations

from typing import Any

from langchain.agents.middleware import AgentMiddleware
from langchain.agents.middleware.types import ToolCallRequest
from langchain_core.messages import ToolMessage


class ToolBudgetMiddleware(AgentMiddleware):
    tools = ()

    def __init__(self, max_tool_calls: int) -> None:
        self.max_tool_calls = max_tool_calls

    def guard(self, request: ToolCallRequest) -> ToolMessage | None:
        counts = request.state.get("toolCallCounts", {})
        total = sum(int(value) for value in counts.values())
        if total < self.max_tool_calls:
            return None
        name = request.tool_call["name"]
        return ToolMessage(
            content=f"Tool budget exhausted before calling {name}.",
            tool_call_id=request.tool_call["id"],
            name=name,
            status="error",
        )

    def wrap_tool_call(self, request: ToolCallRequest, handler: Any) -> Any:
        rejected = self.guard(request)
        if rejected is not None:
            return rejected
        return handler(request)
```

- [ ] **Step 4: 写其余 middleware 测试**

创建 `apps/agent-server/tests/agent/middleware/test_policy_tool_selection.py`：

```python
from types import SimpleNamespace

from langchain.agents.middleware import ModelRequest

from app.agent.middleware.policy_tool_selection import PolicyToolSelectionMiddleware


def test_policy_tool_selection_filters_by_visible_names() -> None:
    middleware = PolicyToolSelectionMiddleware(lambda state: {"allowed_tool"})
    request = ModelRequest(
        model=object(),
        messages=[],
        tools=[SimpleNamespace(name="allowed_tool"), SimpleNamespace(name="blocked_tool")],
        state={},
    )
    captured = {}

    def handler(next_request: ModelRequest):
        captured["tools"] = next_request.tools
        return "ok"

    assert middleware.wrap_model_call(request, handler) == "ok"
    assert [tool.name for tool in captured["tools"]] == ["allowed_tool"]
```

创建 `apps/agent-server/tests/agent/middleware/test_tool_error_policy.py`：

```python
from app.agent.middleware.tool_error_policy import classify_tool_error


def test_classify_ssl_error_as_network_error() -> None:
    error = RuntimeError("SSL: UNEXPECTED_EOF_WHILE_READING")

    assert classify_tool_error(error) == "network_error"
```

- [ ] **Step 5: 实现 policy tool selection 和 error policy**

创建 `apps/agent-server/app/agent/middleware/policy_tool_selection.py`：

```python
from __future__ import annotations

from collections.abc import Callable
from typing import Any

from langchain.agents.middleware import AgentMiddleware, ModelRequest


class PolicyToolSelectionMiddleware(AgentMiddleware):
    tools = ()

    def __init__(self, visible_names: Callable[[dict], set[str]]) -> None:
        self.visible_names = visible_names

    def wrap_model_call(self, request: ModelRequest, handler: Any) -> Any:
        allowed = self.visible_names(request.state)
        filtered = [tool for tool in request.tools if getattr(tool, "name", None) in allowed]
        return handler(request.override(tools=filtered))
```

创建 `apps/agent-server/app/agent/middleware/tool_error_policy.py`：

```python
from __future__ import annotations


def classify_tool_error(error: BaseException) -> str:
    text = str(error).lower()
    if "ssl" in text or "connection" in text or "network" in text:
        return "network_error"
    if "missing" in text or "settings" in text:
        return "missing_settings"
    if "validation" in text:
        return "validation_error"
    return "unexpected_error"
```

- [ ] **Step 6: 运行 middleware 测试并确认通过**

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest tests/agent/middleware -q
```

预期：通过。

- [ ] **Step 7: 提交**

```powershell
git add apps/agent-server/app/agent/middleware apps/agent-server/tests/agent/middleware
git commit -m "feat: add governance enforcement middleware"
```

---

### Task 8: Agent Factory 改为 Governance Graph 入口

**文件：**
- 修改：`apps/agent-server/app/agent/agent.py`
- 修改：`apps/agent-server/tests/agent/test_agent_factory.py`

- [ ] **Step 1: 改写 factory 测试预期**

在 `apps/agent-server/tests/agent/test_agent_factory.py` 增加或替换核心测试为：

```python
@pytest.mark.asyncio
async def test_make_agent_wraps_deep_agent_in_governance_graph(monkeypatch: pytest.MonkeyPatch) -> None:
    deep_agent = object()
    governance_graph = object()

    monkeypatch.setattr("app.agent.agent.load_settings", lambda: object())
    monkeypatch.setattr("app.agent.agent.configure_observability", lambda settings: None)
    monkeypatch.setattr("app.agent.agent.create_model_catalog", lambda settings: {DEFAULT_MODEL_ID: object()})
    monkeypatch.setattr("app.agent.agent.load_tool_inventory", AsyncMock(return_value=[]))
    monkeypatch.setattr("app.agent.agent.create_skills_backend", lambda: (object(), ["/skills/"]))
    monkeypatch.setattr("app.agent.agent.load_system_prompt", lambda: "system prompt")
    monkeypatch.setattr("app.agent.agent.create_deep_agent", MagicMock(return_value=deep_agent))
    create_governance_graph = MagicMock(return_value=governance_graph)
    monkeypatch.setattr("app.agent.agent.create_governance_graph", create_governance_graph)

    result = await make_agent({})

    assert result is governance_graph
    create_governance_graph.assert_called_once_with(deep_agent=deep_agent)
```

- [ ] **Step 2: 运行测试并确认失败**

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest tests/agent/test_agent_factory.py -q
```

预期：失败，因为 `agent.py` 仍未调用 `create_governance_graph`。

- [ ] **Step 3: 修改 `agent.py`**

在 `apps/agent-server/app/agent/agent.py` 加入导入：

```python
from app.agent.governance.graph import create_governance_graph
```

将当前的返回语句：

```python
return create_deep_agent(
    model=models[DEFAULT_MODEL_ID],
    tools=tools,
    system_prompt=load_system_prompt(),
    middleware=[router, tool_filtering, tool_observability],
    backend=skills_backend,
    skills=skills,
    context_schema=AgentRuntimeContext,
    interrupt_on=interrupt_on,
)
```

改为：

```python
deep_agent = create_deep_agent(
    model=models[DEFAULT_MODEL_ID],
    tools=tools,
    system_prompt=load_system_prompt(),
    middleware=[router, tool_filtering, tool_observability],
    backend=skills_backend,
    skills=skills,
    context_schema=AgentRuntimeContext,
    interrupt_on=interrupt_on,
)
return create_governance_graph(deep_agent=deep_agent)
```

- [ ] **Step 4: 运行 factory 测试并确认通过**

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest tests/agent/test_agent_factory.py -q
```

预期：通过。

- [ ] **Step 5: 提交**

```powershell
git add apps/agent-server/app/agent/agent.py apps/agent-server/tests/agent/test_agent_factory.py
git commit -m "feat: wrap deep agent in governance graph"
```

---

### Task 9: 后端 Canary Eval

**文件：**
- 创建：`apps/agent-server/tests/evals/test_agent_canaries.py`

- [ ] **Step 1: 写 canary 测试**

创建 `apps/agent-server/tests/evals/test_agent_canaries.py`：

```python
from langchain_core.messages import HumanMessage

from app.agent.governance.capability_detection import detect_required_capabilities
from app.agent.governance.classifier import classify_task
from app.agent.governance.routing import select_route


def test_current_weather_canary_classifies_as_current_lookup() -> None:
    task_class = classify_task([HumanMessage(content="现在南京是什么天气")])

    assert task_class == "current_lookup"
    assert detect_required_capabilities(task_class) == ["web_search"]
    assert select_route(task_class) == "current_lookup"


def test_provider_status_canary_is_deterministic() -> None:
    task_class = classify_task([HumanMessage(content="当前有哪些能力可用")])

    assert task_class == "status_query"
    assert detect_required_capabilities(task_class) == ["system_status"]
    assert select_route(task_class) == "provider_status"
```

- [ ] **Step 2: 运行 canary 测试**

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest tests/evals/test_agent_canaries.py -q
```

预期：通过。

- [ ] **Step 3: 提交**

```powershell
git add apps/agent-server/tests/evals/test_agent_canaries.py
git commit -m "test: add agent governance canaries"
```

---

### Task 10: 全量验证

**文件：**
- 只验证已有变更。

- [ ] **Step 1: 运行 tool contracts 测试**

```powershell
cd D:\AI\Opendesign\packages\tool-contracts
uv run python -m pytest -q
```

预期：通过。

- [ ] **Step 2: 运行 agent-server 测试**

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest -q
```

预期：通过。

- [ ] **Step 3: 验证 LangGraph 配置**

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest tests/test_langgraph_config.py -q
```

预期：通过，`agent` graph 仍然解析自 `app/agent/agent.py:make_agent`。

- [ ] **Step 4: 如有架构文档更新则提交**

如果实现过程中更新了 `docs/architecture/agent-server-architecture.md`：

```powershell
git add docs/architecture/agent-server-architecture.md
git commit -m "docs: describe governance graph entrypoint"
```

如果没有文档变化，跳过这个提交。

---

## 自审

Spec 覆盖：

- Capability Registry：Task 1、Task 2。
- Tool Runtime State：Task 1、Task 4。
- Harness Policy：Task 1、Task 2、Task 4。
- Governance Graph：Task 6、Task 8。
- Deep Agent route：Task 6、Task 8。
- Middleware enforcement：Task 7。
- Final Interrupt Policy：Task 5。
- Eval/canary：Task 9。

本计划未覆盖但已明确拆分到后续计划：

- Trace contract 的完整 LangSmith/等价实现。
- Desktop Host capability manager UI。
- 完整知识库 ingestion 和 vector store。
- 完整 engineering software workflow。

一致性检查：

- `Capability.capabilityId`、`ToolRuntime.capabilityId`、`HarnessPolicy.allowedDomains/allowedActions/allowedRisks` 命名一致。
- `TaskClass` 值在 classifier、policy defaults、routing、eval canary 中一致。
- HITL 第一阶段只实现 resolver，真正接入 LangGraph interrupt/checkpointer 在后续 enforcement 深化任务中完成。
