# RFEM 受控工作流 MVP 实现计划

> **给 agent 工作者：** 实施本计划时必须逐项执行。推荐使用 `superpowers:subagent-driven-development`；如果在当前会话内执行，则使用 `superpowers:executing-plans`。所有步骤用 `- [ ]` 勾选推进，不能跳过测试和提交节点。

**目标：** 构建第一个生产形态的受控 RFEM 工作流，让用户输入“在 RFEM 中新建一个 1 米长的工字钢梁”时，系统能识别意图、补齐最小上下文、走审批策略、调用受控 executor，并给出可追踪的最终回复。

**架构：** 保留现有 LangGraph governance graph 作为外层 harness，在确定性的 `software_write` 路由里加入一个窄口 RFEM MVP 路径。Deep Agents 负责意图、上下文、候选行动和 `dlubal-rfem` skill；确定性节点负责 preflight、审批策略、interrupt/resume、受控执行、trace 和最终回复。前端继续使用 assistant-ui 组件体系，只在 composer toolbar 中加入审批模式控件，并增强已有审批面板渲染。

**技术栈：** Python 3.11、LangGraph、Deep Agents、LangChain tools、FastMCP RFEM provider、React、assistant-ui `@assistant-ui/react-langgraph`、pytest、Vitest。

---

## 范围确认

本计划只做一个垂直闭环：自然语言输入 -> governance graph -> RFEM 建模候选行动 -> preflight -> 审批策略 -> 受控执行或等待审批 -> trace -> 前端展示。

本计划不做这些内容：

- 不做木网壳完整设计。
- 不做结构荷载、支座、组合、规范校核。
- 不做报告导出。
- 不做长期记忆。
- 不做广义 RAG 系统。
- 不自定义整套聊天前端，只使用现有 assistant-ui 集成点。

## 文件结构

后端：

- 修改 `apps/agent-server/app/agent/models.py`：给运行时上下文增加 `approvalModeSnapshot`。
- 修改 `apps/agent-server/app/agent/governance/state.py`：增加 RFEM MVP 所需的 intent、context、candidate、preflight、policy、approval 字段。
- 新建 `apps/agent-server/app/agent/governance/intent.py`：解析 RFEM 工字钢梁创建意图。
- 修改 `apps/agent-server/app/agent/governance/classifier.py`：修正 RFEM/create/write 分类。
- 修改 `apps/agent-server/app/agent/governance/graph.py`：把 normalized intent 节点插入 governance graph。
- 新建 `apps/agent-server/app/agent/workflows/rfem_mvp.py`：集中放 RFEM MVP 的 candidate、preflight、policy、执行和验证逻辑。
- 修改 `apps/agent-server/app/agent/workflows/software_common.py`：在软件写入路径中接入 RFEM MVP。
- 修改 `apps/agent-server/app/agent/governance/synthesis.py`：保证没有空最终回复。
- 修改 `apps/agent-server/app/agent/governance/trace.py`：把 RFEM governed workflow 关键字段写入 trace。
- 新建 `apps/agent-server/app/agent/skills/dlubal_rfem/SKILL.md`：通用 Dlubal RFEM skill。
- 删除 `apps/agent-server/app/agent/skills/rfem_modeling/SKILL.md`：移除过早具体化的旧 skill。
- 修改 `apps/agent-server/app/evals/cases.yaml` 和 `apps/agent-server/app/evals/runner.py`：增加 RFEM canary。

前端：

- 新建 `apps/desktop-host/src/assistant/approvalMode.ts`：审批模式持久化和快照读取。
- 新建 `apps/desktop-host/src/assistant/ApprovalModeSelector.tsx`：composer 里的审批模式控件。
- 修改 `apps/desktop-host/src/tools/ComposerToolBar.tsx`：把审批模式控件放到 `+` 附近的现有 toolbar 区域。
- 修改 `apps/desktop-host/src/assistant/langGraphStream.ts`：每次发送时把 `approvalModeSnapshot` 注入 LangGraph context。
- 修改 `apps/desktop-host/src/assistant/interrupts/interruptPayload.ts`：扩展审批 payload 类型。
- 修改 `apps/desktop-host/src/assistant/interrupts/GovernanceApprovalPanel.tsx`：展示风险、参数摘要、假设和 reject message。

测试：

- 后端：`apps/agent-server/tests/agent/governance/*`、`apps/agent-server/tests/agent/workflows/*`、`apps/agent-server/tests/agent/test_skill_loader.py`、`apps/agent-server/tests/evals/test_agent_canaries.py`。
- 前端：`apps/desktop-host/src/test/ApprovalModeSelector.test.tsx`、`ComposerToolBar.test.tsx`、`langGraphRunPayload.test.ts`、`GovernanceApprovalPanel.test.tsx`。

---

### 任务 1：增加运行时审批模式和 RFEM intent 状态

**文件：**

- 修改：`apps/agent-server/app/agent/models.py`
- 修改：`apps/agent-server/app/agent/governance/state.py`
- 测试：`apps/agent-server/tests/agent/governance/test_context.py`

- [ ] **步骤 1：先写失败测试**

在 `apps/agent-server/tests/agent/governance/test_context.py` 增加：

```python
def test_runtime_context_preserves_approval_mode_snapshot() -> None:
    context = normalize_runtime_context(
        {
            "modelName": "dynamic",
            "currentDate": "2026-06-26",
            "approvalModeSnapshot": "full_access",
        }
    )

    assert context.approvalModeSnapshot == "full_access"
```

- [ ] **步骤 2：运行失败测试**

```bash
cd D:/AI/Opendesign/apps/agent-server
uv run pytest tests/agent/governance/test_context.py::test_runtime_context_preserves_approval_mode_snapshot -q
```

预期：失败，因为 `AgentRuntimeContext` 还没有 `approvalModeSnapshot`。

- [ ] **步骤 3：实现运行时字段**

在 `apps/agent-server/app/agent/models.py` 的 `AgentRuntimeContext` 中加入：

```python
    approvalModeSnapshot: Literal[
        "request_approval",
        "auto_approve",
        "full_access",
    ] = "request_approval"
```

- [ ] **步骤 4：增加 governance state 字段**

在 `apps/agent-server/app/agent/governance/state.py` 的 `GovernanceState` 中加入：

```python
    normalizedIntent: dict[str, Any]
    taskDepth: str
    contextInventory: dict[str, Any]
    missingInformation: dict[str, Any]
    assumptions: list[str]
    candidateActions: list[dict[str, Any]]
    selectedAction: dict[str, Any]
    preflightResult: dict[str, Any]
    riskAssessment: dict[str, Any]
    policyDecision: dict[str, Any]
    approvalRequest: dict[str, Any]
    approvalDecision: dict[str, Any]
```

- [ ] **步骤 5：验证通过**

```bash
cd D:/AI/Opendesign/apps/agent-server
uv run pytest tests/agent/governance/test_context.py::test_runtime_context_preserves_approval_mode_snapshot -q
```

预期：PASS。

- [ ] **步骤 6：提交**

```bash
git add apps/agent-server/app/agent/models.py apps/agent-server/app/agent/governance/state.py apps/agent-server/tests/agent/governance/test_context.py
git commit -m "feat(agent): add approval mode runtime context"
```

---

### 任务 2：加入 RFEM normalized intent 解析

**文件：**

- 新建：`apps/agent-server/app/agent/governance/intent.py`
- 修改：`apps/agent-server/app/agent/governance/classifier.py`
- 修改：`apps/agent-server/app/agent/governance/graph.py`
- 测试：`apps/agent-server/tests/agent/governance/test_intent.py`
- 测试：`apps/agent-server/tests/agent/governance/test_classifier.py`
- 测试：`apps/agent-server/tests/agent/governance/test_governance_graph.py`

- [ ] **步骤 1：写 intent parser 测试**

新建 `apps/agent-server/tests/agent/governance/test_intent.py`：

```python
from langchain_core.messages import HumanMessage

from app.agent.governance.intent import normalize_intent


def test_normalize_rfem_steel_i_beam_create_intent() -> None:
    result = normalize_intent(
        [HumanMessage(content="在 RFEM 中新建一个 1 米长的工字钢梁")]
    )

    assert result["operation"] == "create"
    assert result["targetSystem"] == "rfem"
    assert result["targetObject"] == "steel_i_beam"
    assert result["taskDepth"] == "execute_initial_action"
    assert result["sideEffectExpected"] is True
    assert result["parameters"]["lengthMeters"] == 1.0


def test_normalize_open_explanation_has_no_side_effect() -> None:
    result = normalize_intent([HumanMessage(content="解释一下工字钢梁是什么")])

    assert result["operation"] == "answer"
    assert result["sideEffectExpected"] is False
```

- [ ] **步骤 2：写分类回归测试**

在 `apps/agent-server/tests/agent/governance/test_classifier.py` 增加：

```python
def test_rfem_create_i_beam_is_software_write() -> None:
    result = classify_task([HumanMessage(content="在 RFEM 中新建一个 1 米长的工字钢梁")])

    assert result.taskClass == "software_write"
    assert "rfem" in result.reason.lower()
```

- [ ] **步骤 3：运行失败测试**

```bash
cd D:/AI/Opendesign/apps/agent-server
uv run pytest tests/agent/governance/test_intent.py tests/agent/governance/test_classifier.py::test_rfem_create_i_beam_is_software_write -q
```

预期：失败，因为 `intent.py` 不存在，并且 classifier 还不能稳定识别该输入。

- [ ] **步骤 4：实现 intent parser**

新建 `apps/agent-server/app/agent/governance/intent.py`：

```python
from __future__ import annotations

import re
from typing import Any

from langchain_core.messages import BaseMessage

CREATE_TERMS = ("新建", "创建", "建立", "建造", "生成")
RFEM_TERMS = ("rfem", "dlubal", "瑞风")
I_BEAM_TERMS = ("工字钢", "工字钢梁", "i型钢", "i 型钢", "h型钢", "h 型钢")


def normalize_intent(messages: list[BaseMessage]) -> dict[str, Any]:
    text = _last_user_text(messages)
    lower = text.lower()
    if _is_rfem_i_beam_create(text, lower):
        length = _length_meters(text)
        return {
            "operation": "create",
            "domain": "structural_design",
            "targetSystem": "rfem",
            "targetArtifact": "structural_model",
            "targetObject": "steel_i_beam",
            "taskDepth": "execute_initial_action",
            "sideEffectExpected": True,
            "confidence": 0.95 if length is not None else 0.86,
            "parameters": {"lengthMeters": length or 1.0},
            "reasons": [
                "User mentioned RFEM",
                "User requested create/new model action",
                "User mentioned steel I/H beam object",
            ],
        }
    return {
        "operation": "answer",
        "taskDepth": "direct_answer",
        "sideEffectExpected": False,
        "confidence": 0.5,
        "parameters": {},
        "reasons": ["No governed RFEM side-effect intent matched."],
    }


def _last_user_text(messages: list[BaseMessage]) -> str:
    for message in reversed(messages):
        if message.type == "human":
            return str(message.content)
    return ""


def _is_rfem_i_beam_create(original: str, lower: str) -> bool:
    return (
        any(term in lower for term in RFEM_TERMS)
        and any(term in original for term in CREATE_TERMS)
        and any(term in lower for term in I_BEAM_TERMS)
    )


def _length_meters(text: str) -> float | None:
    match = re.search(r"(?P<value>\d+(?:\.\d+)?)\s*(?:m|米|公尺)", text, re.IGNORECASE)
    if match:
        return float(match.group("value"))
    if "一米" in text or "1米" in text:
        return 1.0
    return None
```

- [ ] **步骤 5：修正 classifier 词表**

在 `apps/agent-server/app/agent/governance/classifier.py` 中修改：

```python
MODEL_MUTATION_TERMS = ("模型", "rfem", "dlubal")
ENGINEERING_SOFTWARE_TERMS = ("工程软件", "结构软件", "rfem", "dlubal")
WRITE_ACTION_TERMS = ("新建", "创建", "建造", "生成", "修改", "更新", "建立")
```

并确保 `_is_clear_software_write` 使用软件词和写入词共同判断：

```python
def _is_clear_software_write(text: str) -> bool:
    return any(term in text for term in ENGINEERING_SOFTWARE_TERMS) and any(
        term in text for term in WRITE_ACTION_TERMS
    )
```

- [ ] **步骤 6：接入 governance graph**

在 `apps/agent-server/app/agent/governance/graph.py` 导入：

```python
from app.agent.governance.intent import normalize_intent
```

增加节点：

```python
async def _normalize_intent(state: GovernanceState) -> dict:
    intent = normalize_intent(state["messages"])
    return {
        "normalizedIntent": intent,
        "taskDepth": str(intent.get("taskDepth") or ""),
        "nodeOrder": _mark(state, "normalize_intent"),
    }
```

把图连接改为：

```python
graph.add_node("normalize_intent", _normalize_intent)
graph.add_edge("normalize_runtime_context", "normalize_intent")
graph.add_edge("normalize_intent", "classify_task")
```

删除旧的 `normalize_runtime_context -> classify_task` 直接边。

- [ ] **步骤 7：更新 graph node order 测试**

在 `apps/agent-server/tests/agent/governance/test_governance_graph.py` 的 `nodeOrder` 断言中，把 `"normalize_intent"` 放在 `"normalize_runtime_context"` 之后。

- [ ] **步骤 8：验证**

```bash
cd D:/AI/Opendesign/apps/agent-server
uv run pytest tests/agent/governance/test_intent.py tests/agent/governance/test_classifier.py tests/agent/governance/test_governance_graph.py -q
```

预期：PASS。

- [ ] **步骤 9：提交**

```bash
git add apps/agent-server/app/agent/governance/intent.py apps/agent-server/app/agent/governance/classifier.py apps/agent-server/app/agent/governance/graph.py apps/agent-server/tests/agent/governance/test_intent.py apps/agent-server/tests/agent/governance/test_classifier.py apps/agent-server/tests/agent/governance/test_governance_graph.py
git commit -m "feat(agent): normalize rfem beam create intent"
```

---

### 任务 3：替换为通用 Dlubal RFEM skill

**文件：**

- 新建：`apps/agent-server/app/agent/skills/dlubal_rfem/SKILL.md`
- 删除：`apps/agent-server/app/agent/skills/rfem_modeling/SKILL.md`
- 测试：`apps/agent-server/tests/agent/test_skill_loader.py`

- [ ] **步骤 1：写 skill loader 测试**

在 `apps/agent-server/tests/agent/test_skill_loader.py` 增加：

```python
from app.agent.skill_loader import SKILLS_PATH


def test_dlubal_rfem_skill_is_generic_and_single_scope() -> None:
    content = (SKILLS_PATH / "dlubal_rfem" / "SKILL.md").read_text(encoding="utf-8")

    assert "name: dlubal-rfem" in content
    assert "side-effect tools must go through the governed executor" in content
    assert "timber gridshell" not in content.lower()
    assert not (SKILLS_PATH / "rfem_modeling").exists()
```

- [ ] **步骤 2：运行失败测试**

```bash
cd D:/AI/Opendesign/apps/agent-server
uv run pytest tests/agent/test_skill_loader.py::test_dlubal_rfem_skill_is_generic_and_single_scope -q
```

预期：失败，因为新 skill 不存在，旧目录还存在。

- [ ] **步骤 3：新建通用 skill**

新建 `apps/agent-server/app/agent/skills/dlubal_rfem/SKILL.md`：

```markdown
---
name: dlubal-rfem
description: Use when a task involves Dlubal RFEM modeling, reading, calculation, export, or provider state.
---

# Dlubal RFEM

## Purpose

Use this skill to work with Dlubal RFEM as an external stateful engineering application.

## Core Rules

- Treat RFEM as external mutable software state.
- Read RFEM provider state before write, execute, export, close, overwrite, or destructive actions.
- Load RFEM tool schema when the action requires concrete tool arguments.
- RFEM side-effect tools must go through the governed executor.
- Do not add loads, supports, calculations, reports, or exports unless the user asks.
- Disclose assumptions used to create or modify RFEM objects.
- After execution, read RFEM state back and verify created or modified objects.
- If RFEM is unavailable, report the blocker clearly.

## Generic Workflow

1. Identify whether the user intent targets RFEM.
2. Load RFEM tool schema and current provider state.
3. Build a candidate RFEM action with assumptions.
4. Let the harness run preflight, risk policy, approval, and governed execution.
5. Verify the result by reading RFEM state after execution.
6. Summarize actions performed, assumptions, and excluded scope.

## Boundaries

This skill does not define approval policy, risk policy, LangGraph interrupts, assistant-ui behavior, structural code checks, or professional design defaults.
```

- [ ] **步骤 4：删除旧 skill**

删除 `apps/agent-server/app/agent/skills/rfem_modeling/SKILL.md`，并删除空目录 `apps/agent-server/app/agent/skills/rfem_modeling`。

- [ ] **步骤 5：验证**

```bash
cd D:/AI/Opendesign/apps/agent-server
uv run pytest tests/agent/test_skill_loader.py -q
```

预期：PASS。

- [ ] **步骤 6：提交**

```bash
git add apps/agent-server/app/agent/skills apps/agent-server/tests/agent/test_skill_loader.py
git commit -m "feat(agent): add generic dlubal rfem skill"
```

---

### 任务 4：增加 RFEM MVP candidate 和 preflight

**文件：**

- 新建：`apps/agent-server/app/agent/workflows/rfem_mvp.py`
- 测试：`apps/agent-server/tests/agent/workflows/test_rfem_mvp.py`

- [ ] **步骤 1：写 candidate 和 preflight 测试**

新建 `apps/agent-server/tests/agent/workflows/test_rfem_mvp.py`：

```python
from app.agent.workflows.rfem_mvp import (
    build_rfem_beam_candidate_action,
    preflight_rfem_beam_action,
)


def test_build_rfem_beam_candidate_action_uses_default_assumptions() -> None:
    action = build_rfem_beam_candidate_action(
        {
            "operation": "create",
            "targetSystem": "rfem",
            "targetObject": "steel_i_beam",
            "parameters": {"lengthMeters": 1.0},
        }
    )

    assert action["type"] == "execute_tool"
    assert action["title"] == "在 RFEM 中创建 1 m 工字钢梁"
    assert action["sideEffect"] is True
    assert action["riskTags"] == ["write", "external_effect"]
    assert "未添加荷载" in action["assumptions"]


def test_preflight_passes_when_rfem_context_is_ready() -> None:
    state = {
        "toolRuntimeState": {
            "providers": [{"providerId": "dlubal-rfem-mcp_server", "status": "running"}]
        },
        "visibleToolNames": [
            "dlubal_rfem_create_model",
            "dlubal_rfem_create_object_list",
            "dlubal_rfem_get_object",
        ],
    }
    action = build_rfem_beam_candidate_action({"parameters": {"lengthMeters": 1.0}})

    result = preflight_rfem_beam_action(state, action)

    assert result["status"] == "pass"
    assert result["normalizedArgs"]["lengthMeters"] == 1.0
    assert result["recoveryRequired"] == "if_available"


def test_preflight_fails_when_rfem_provider_is_not_running() -> None:
    action = build_rfem_beam_candidate_action({"parameters": {"lengthMeters": 1.0}})

    result = preflight_rfem_beam_action(
        {"toolRuntimeState": {"providers": []}, "visibleToolNames": []},
        action,
    )

    assert result["status"] == "fail"
    assert result["blockingFailures"][0]["name"] == "provider_connection"
```

- [ ] **步骤 2：运行失败测试**

```bash
cd D:/AI/Opendesign/apps/agent-server
uv run pytest tests/agent/workflows/test_rfem_mvp.py -q
```

预期：失败，因为 `rfem_mvp.py` 不存在。

- [ ] **步骤 3：实现 helper**

新建 `apps/agent-server/app/agent/workflows/rfem_mvp.py`，核心内容：

```python
from __future__ import annotations

from typing import Any

RFEM_PROVIDER_ID = "dlubal-rfem-mcp_server"
REQUIRED_CREATE_TOOLS = {
    "dlubal_rfem_create_model",
    "dlubal_rfem_create_object_list",
    "dlubal_rfem_get_object",
}


def is_rfem_beam_create_intent(intent: dict[str, Any] | None) -> bool:
    return isinstance(intent, dict) and (
        intent.get("operation") == "create"
        and intent.get("targetSystem") == "rfem"
        and intent.get("targetObject") == "steel_i_beam"
    )


def build_rfem_beam_candidate_action(intent: dict[str, Any]) -> dict[str, Any]:
    length = _length(intent)
    return {
        "id": "rfem-create-1m-steel-i-beam",
        "type": "execute_tool",
        "title": f"在 RFEM 中创建 {length:g} m 工字钢梁",
        "description": "创建一个最小 RFEM 初始模型，包含两个节点和一根钢制工字钢梁。",
        "requiredContext": ["rfem_tool_schema", "rfem_provider_state"],
        "missingContext": [],
        "assumptions": [
            "起点为 (0, 0, 0)",
            f"终点为 ({length:g}, 0, 0)",
            "材料采用 RFEM 可用默认钢材",
            "截面采用 RFEM 可用默认 I/H 型钢截面",
            "未添加荷载",
            "未添加支座",
            "未执行计算",
            "未导出报告",
        ],
        "tools": sorted(REQUIRED_CREATE_TOOLS),
        "sideEffect": True,
        "riskTags": ["write", "external_effect"],
        "riskLevel": "medium",
        "approvalRequired": "depends_on_approval_mode",
        "expectedOutcome": "RFEM 中存在一个 1 m 工字钢梁初始模型。",
        "parameters": {"lengthMeters": length},
    }


def preflight_rfem_beam_action(state: dict[str, Any], action: dict[str, Any]) -> dict[str, Any]:
    checks: list[dict[str, str]] = []
    blocking: list[dict[str, str]] = []
    length = float(action.get("parameters", {}).get("lengthMeters", 1.0))

    provider_running = _provider_running(state)
    _record(checks, blocking, name="provider_connection", passed=provider_running, message="RFEM provider is running." if provider_running else "RFEM provider is not running.")

    visible_tools = set(state.get("visibleToolNames", []))
    missing_tools = sorted(REQUIRED_CREATE_TOOLS - visible_tools)
    _record(checks, blocking, name="tool_availability", passed=not missing_tools, message="Required RFEM tools are visible." if not missing_tools else f"Missing RFEM tools: {', '.join(missing_tools)}")

    _record(checks, blocking, name="length_parse", passed=length > 0, message=f"Beam length parsed as {length:g} m.")

    return {
        "status": "fail" if blocking else "pass",
        "checks": checks,
        "normalizedArgs": {
            "lengthMeters": length,
            "start": [0, 0, 0],
            "end": [length, 0, 0],
            "material": "default_steel",
            "section": "default_i_or_h_section",
        },
        "detectedRisks": ["write", "external_effect"],
        "recoveryRequired": "if_available",
        "recoveryAttempted": False,
        "recoveryReason": "MVP recovery point is traced but not implemented.",
        "blockingFailures": blocking,
        "warnings": [],
    }


def _length(intent: dict[str, Any]) -> float:
    parameters = intent.get("parameters")
    if isinstance(parameters, dict):
        value = parameters.get("lengthMeters")
        if isinstance(value, (int, float)) and value > 0:
            return float(value)
    return 1.0


def _provider_running(state: dict[str, Any]) -> bool:
    runtime = state.get("toolRuntimeState")
    providers = getattr(runtime, "providers", None)
    if providers is None and isinstance(runtime, dict):
        providers = runtime.get("providers", [])
    for provider in providers or []:
        provider_id = getattr(provider, "providerId", None)
        status = getattr(provider, "status", None)
        if isinstance(provider, dict):
            provider_id = provider.get("providerId")
            status = provider.get("status")
        if provider_id == RFEM_PROVIDER_ID and status == "running":
            return True
    return False


def _record(checks: list[dict[str, str]], blocking: list[dict[str, str]], *, name: str, passed: bool, message: str) -> None:
    item = {"name": name, "status": "pass" if passed else "fail", "message": message}
    checks.append(item)
    if not passed:
        blocking.append(item)
```

- [ ] **步骤 4：验证**

```bash
cd D:/AI/Opendesign/apps/agent-server
uv run pytest tests/agent/workflows/test_rfem_mvp.py -q
```

预期：PASS。

- [ ] **步骤 5：提交**

```bash
git add apps/agent-server/app/agent/workflows/rfem_mvp.py apps/agent-server/tests/agent/workflows/test_rfem_mvp.py
git commit -m "feat(agent): add rfem beam candidate preflight"
```

---

### 任务 5：实现 RFEM MVP 审批策略

**文件：**

- 修改：`apps/agent-server/app/agent/workflows/rfem_mvp.py`
- 测试：`apps/agent-server/tests/agent/workflows/test_rfem_mvp.py`

- [ ] **步骤 1：增加策略测试**

在 `apps/agent-server/tests/agent/workflows/test_rfem_mvp.py` 追加：

```python
from app.agent.workflows.rfem_mvp import evaluate_rfem_policy


def test_request_approval_interrupts_side_effect_action() -> None:
    decision = evaluate_rfem_policy(
        approval_mode="request_approval",
        preflight_result={"status": "pass", "warnings": []},
        action={"riskTags": ["write", "external_effect"], "riskLevel": "medium"},
    )

    assert decision["status"] == "interrupt"
    assert decision["decisionSource"] == "human_required"
    assert decision["allowedDecisions"] == ["approve", "edit", "reject"]


def test_auto_approve_allows_clean_preflight() -> None:
    decision = evaluate_rfem_policy(
        approval_mode="auto_approve",
        preflight_result={"status": "pass", "warnings": []},
        action={"riskTags": ["write", "external_effect"], "riskLevel": "medium"},
    )

    assert decision["status"] == "allow"
    assert decision["decisionSource"] == "auto_reviewer"


def test_full_access_allows_with_trace_only_review() -> None:
    decision = evaluate_rfem_policy(
        approval_mode="full_access",
        preflight_result={"status": "pass", "warnings": []},
        action={"riskTags": ["write", "external_effect"], "riskLevel": "medium"},
    )

    assert decision["status"] == "allow"
    assert decision["decisionSource"] == "full_access"
    assert decision["traceOnlyReview"] is True


def test_preflight_failure_denies_execution() -> None:
    decision = evaluate_rfem_policy(
        approval_mode="full_access",
        preflight_result={"status": "fail", "blockingFailures": [{"name": "provider_connection"}]},
        action={"riskTags": ["write"], "riskLevel": "medium"},
    )

    assert decision["status"] == "deny"
    assert "preflight failed" in decision["riskReasons"][0]
```

- [ ] **步骤 2：运行失败测试**

```bash
cd D:/AI/Opendesign/apps/agent-server
uv run pytest tests/agent/workflows/test_rfem_mvp.py -q
```

预期：失败，因为 `evaluate_rfem_policy` 不存在。

- [ ] **步骤 3：实现策略函数**

在 `apps/agent-server/app/agent/workflows/rfem_mvp.py` 增加：

```python
def evaluate_rfem_policy(
    *,
    approval_mode: str,
    preflight_result: dict[str, Any],
    action: dict[str, Any],
) -> dict[str, Any]:
    if preflight_result.get("status") == "fail":
        return {
            "status": "deny",
            "decisionSource": "system",
            "riskReasons": ["preflight failed; side-effect execution is blocked"],
            "allowedDecisions": [],
            "recoveryRequired": "if_available",
            "traceOnlyReview": False,
        }
    if approval_mode == "full_access":
        return {
            "status": "allow",
            "decisionSource": "full_access",
            "riskReasons": ["full_access allows side-effect execution after preflight"],
            "allowedDecisions": [],
            "recoveryRequired": "if_available",
            "traceOnlyReview": True,
        }
    if approval_mode == "auto_approve":
        return {
            "status": "allow",
            "decisionSource": "auto_reviewer",
            "riskReasons": ["auto_approve allowed clean RFEM create action"],
            "allowedDecisions": [],
            "recoveryRequired": "if_available",
            "traceOnlyReview": False,
        }
    return {
        "status": "interrupt",
        "decisionSource": "human_required",
        "riskReasons": ["request_approval requires approval for RFEM write action"],
        "allowedDecisions": ["approve", "edit", "reject"],
        "recoveryRequired": "if_available",
        "traceOnlyReview": False,
    }
```

- [ ] **步骤 4：验证并提交**

```bash
cd D:/AI/Opendesign/apps/agent-server
uv run pytest tests/agent/workflows/test_rfem_mvp.py -q
git add apps/agent-server/app/agent/workflows/rfem_mvp.py apps/agent-server/tests/agent/workflows/test_rfem_mvp.py
git commit -m "feat(agent): evaluate rfem mvp approval policy"
```

---

### 任务 6：通过受控 executor 执行并验证 RFEM 梁工作流

**文件：**

- 修改：`apps/agent-server/app/agent/workflows/rfem_mvp.py`
- 修改：`apps/agent-server/app/agent/workflows/software_common.py`
- 修改：`apps/agent-server/tests/agent/workflows/test_software_workflows.py`
- 测试：`apps/agent-server/tests/agent/workflows/test_rfem_mvp.py`

- [ ] **步骤 1：写 RFEM executor 顺序测试**

在 `apps/agent-server/tests/agent/workflows/test_rfem_mvp.py` 追加：

```python
import pytest

from app.agent.workflows.rfem_mvp import run_rfem_beam_execution


class FakeExecutor:
    def __init__(self) -> None:
        self.calls: list[tuple[str, dict[str, object]]] = []

    async def execute(self, tool_name: str, arguments: dict[str, object]) -> dict[str, object]:
        self.calls.append((tool_name, arguments))
        if tool_name == "dlubal_rfem_get_object":
            return {"no": 1, "length": 1.0, "material": "S235", "section": "IPE 100"}
        return {"status": "complete", "tool": tool_name}


@pytest.mark.asyncio
async def test_run_rfem_beam_execution_calls_ordered_tools_and_verifies() -> None:
    executor = FakeExecutor()
    action = build_rfem_beam_candidate_action({"parameters": {"lengthMeters": 1.0}})
    preflight = preflight_rfem_beam_action(
        {
            "toolRuntimeState": {"providers": [{"providerId": "dlubal-rfem-mcp_server", "status": "running"}]},
            "visibleToolNames": [
                "dlubal_rfem_create_model",
                "dlubal_rfem_create_object_list",
                "dlubal_rfem_get_object",
            ],
        },
        action,
    )

    result = await run_rfem_beam_execution(executor, action, preflight)

    assert [name for name, _ in executor.calls] == [
        "dlubal_rfem_create_model",
        "dlubal_rfem_create_object_list",
        "dlubal_rfem_get_object",
    ]
    assert result["verification"]["memberExists"] is True
    assert result["verification"]["lengthMeters"] == 1.0
```

- [ ] **步骤 2：运行失败测试**

```bash
cd D:/AI/Opendesign/apps/agent-server
uv run pytest tests/agent/workflows/test_rfem_mvp.py::test_run_rfem_beam_execution_calls_ordered_tools_and_verifies -q
```

预期：失败，因为 `run_rfem_beam_execution` 不存在。

- [ ] **步骤 3：实现 RFEM 执行函数**

在 `apps/agent-server/app/agent/workflows/rfem_mvp.py` 增加：

```python
async def run_rfem_beam_execution(
    executor: Any,
    action: dict[str, Any],
    preflight_result: dict[str, Any],
) -> dict[str, Any]:
    args = preflight_result["normalizedArgs"]
    model_result = await executor.execute(
        "dlubal_rfem_create_model",
        {"model_name": "opendesign_1m_i_beam"},
    )
    create_result = await executor.execute(
        "dlubal_rfem_create_object_list",
        {
            "object_data_list": [
                {"pathname": "structure_core/node", "request": {"no": 1, "coordinate_1": 0, "coordinate_2": 0, "coordinate_3": 0}},
                {"pathname": "structure_core/node", "request": {"no": 2, "coordinate_1": args["end"][0], "coordinate_2": 0, "coordinate_3": 0}},
                {"pathname": "structure_core/member", "request": {"no": 1, "node_start": 1, "node_end": 2}},
            ]
        },
    )
    member = await executor.execute(
        "dlubal_rfem_get_object",
        {"no": 1, "pathname": "structure_core/member"},
    )
    return {
        "results": [model_result, create_result, member],
        "verification": {
            "memberExists": bool(member),
            "lengthMeters": args["lengthMeters"],
            "materialAssigned": bool(member.get("material")) if isinstance(member, dict) else False,
            "sectionAssigned": bool(member.get("section")) if isinstance(member, dict) else False,
        },
    }
```

- [ ] **步骤 4：在 `software_common.py` 中接入 RFEM MVP**

导入：

```python
from app.agent.workflows.rfem_mvp import (
    build_rfem_beam_candidate_action,
    evaluate_rfem_policy,
    is_rfem_beam_create_intent,
    preflight_rfem_beam_action,
    run_rfem_beam_execution,
)
```

在 `run_software_workflow` 的通用 `_select_item` 之前加入：

```python
    intent = state.get("normalizedIntent")
    if action == "create" and is_rfem_beam_create_intent(intent):
        candidate = build_rfem_beam_candidate_action(intent)
        preflight = preflight_rfem_beam_action(state, candidate)
        approval_mode = _approval_mode(state)
        policy_decision = evaluate_rfem_policy(
            approval_mode=approval_mode,
            preflight_result=preflight,
            action=candidate,
        )
        if policy_decision["status"] == "deny":
            return {
                "candidateActions": [candidate],
                "selectedAction": candidate,
                "preflightResult": preflight,
                "policyDecision": policy_decision,
                "errorClass": "preflight_failed",
                "finalResponse": "请求未执行：RFEM preflight 未通过。",
                "toolCallCounts": {},
                "toolEvents": [],
            }
        if policy_decision["status"] == "interrupt" and state.get("approvalDecision") != "approved":
            return _rfem_approval_required_update(candidate, preflight, policy_decision)
        execution = await run_rfem_beam_execution(state["executor"], candidate, preflight)
        return {
            "candidateActions": [candidate],
            "selectedAction": candidate,
            "preflightResult": preflight,
            "policyDecision": policy_decision,
            "results": execution["results"],
            "verification": execution["verification"],
            "approvalRequired": False,
            "errorClass": None,
            "toolCallCounts": {
                "dlubal_rfem_create_model": 1,
                "dlubal_rfem_create_object_list": 1,
                "dlubal_rfem_get_object": 1,
            },
            "toolEvents": [
                {
                    "tool_name": "dlubal_rfem_create_object_list",
                    "provider_id": "dlubal-rfem-mcp_server",
                    "action": "create",
                    "risks": ["write", "external_effect"],
                    "outcome": "success",
                    "reason": "rfem beam created",
                    "error_class": None,
                }
            ],
            "finalInterruptPolicy": {"required": False},
            "finalResponse": _rfem_success_response(candidate, execution["verification"]),
        }
```

在同文件加入 `_approval_mode`、`_rfem_approval_required_update`、`_rfem_success_response`，其中 `_approval_mode` 必须同时支持 dict 和对象：

```python
def _approval_mode(state: dict[str, Any]) -> str:
    runtime_context = state.get("runtimeContext")
    if isinstance(runtime_context, dict):
        value = runtime_context.get("approvalModeSnapshot")
    else:
        value = getattr(runtime_context, "approvalModeSnapshot", None)
    if value in {"request_approval", "auto_approve", "full_access"}:
        return str(value)
    return "request_approval"
```

- [ ] **步骤 5：扩展 `test_software_workflows.py` 的 RFEM fake 工具**

在 `capabilities()` 增加 RFEM capability，在 `runtime()` 增加 RFEM provider 和 3 个工具，在 `inventory_and_executor()` 增加 3 个 handler 和 metadata。工具名必须是：

```python
"dlubal_rfem_create_model"
"dlubal_rfem_create_object_list"
"dlubal_rfem_get_object"
```

Provider id 必须是：

```python
"dlubal-rfem-mcp_server"
```

- [ ] **步骤 6：写软件工作流集成测试**

在 `apps/agent-server/tests/agent/workflows/test_software_workflows.py` 增加：

```python
@pytest.mark.asyncio
async def test_software_write_rfem_beam_uses_mvp_workflow_when_approved() -> None:
    workflow_state = state(approval="approved")
    workflow_state["normalizedIntent"] = {
        "operation": "create",
        "targetSystem": "rfem",
        "targetObject": "steel_i_beam",
        "parameters": {"lengthMeters": 1.0},
    }
    workflow_state["visibleToolNames"] = [
        "dlubal_rfem_create_model",
        "dlubal_rfem_create_object_list",
        "dlubal_rfem_get_object",
    ]

    result = await software_write_workflow(workflow_state)

    assert result["selectedAction"]["id"] == "rfem-create-1m-steel-i-beam"
    assert result["verification"]["memberExists"] is True
    assert "1 m 长的工字钢梁" in result["finalResponse"]
```

- [ ] **步骤 7：验证并提交**

```bash
cd D:/AI/Opendesign/apps/agent-server
uv run pytest tests/agent/workflows/test_rfem_mvp.py tests/agent/workflows/test_software_workflows.py -q
git add apps/agent-server/app/agent/workflows/rfem_mvp.py apps/agent-server/app/agent/workflows/software_common.py apps/agent-server/tests/agent/workflows/test_rfem_mvp.py apps/agent-server/tests/agent/workflows/test_software_workflows.py
git commit -m "feat(agent): run governed rfem beam workflow"
```

---

### 任务 7：加入确定性 interrupt/resume 审批 payload

**文件：**

- 修改：`apps/agent-server/app/agent/workflows/software_common.py`
- 测试：`apps/agent-server/tests/agent/workflows/test_software_workflows.py`

- [ ] **步骤 1：写审批 payload 测试**

在 `apps/agent-server/tests/agent/workflows/test_software_workflows.py` 增加：

```python
@pytest.mark.asyncio
async def test_rfem_beam_request_approval_returns_frontend_payload() -> None:
    workflow_state = state()
    workflow_state["normalizedIntent"] = {
        "operation": "create",
        "targetSystem": "rfem",
        "targetObject": "steel_i_beam",
        "parameters": {"lengthMeters": 1.0},
    }
    workflow_state["visibleToolNames"] = [
        "dlubal_rfem_create_model",
        "dlubal_rfem_create_object_list",
        "dlubal_rfem_get_object",
    ]

    result = await software_write_workflow(workflow_state)

    request = result["approvalRequest"]
    assert request["actionRequests"][0]["title"] == "在 RFEM 中创建 1 m 工字钢梁"
    assert request["actionRequests"][0]["argsSummary"] == "创建两个节点和一根 1 m 工字钢梁。"
    assert request["actionRequests"][0]["riskTags"] == ["write", "external_effect"]
    assert request["actionRequests"][0]["riskLevel"] == "medium"
    assert result["finalInterruptPolicy"]["allowedDecisions"] == ["approve", "edit", "reject"]
```

- [ ] **步骤 2：实现 resume decision helper**

在 `apps/agent-server/app/agent/workflows/software_common.py` 增加：

```python
def _approval_decision(state: dict[str, Any]) -> dict[str, Any]:
    if state.get("approvalDecision") == "approved":
        return {"type": "approve"}
    decisions = state.get("interruptDecisions") or []
    if isinstance(decisions, list) and decisions:
        decision = decisions[0]
        if isinstance(decision, dict):
            return decision
    return {"type": "pending"}
```

在 RFEM branch 中使用：

```python
approval_decision = _approval_decision(state)
if approval_decision["type"] == "reject":
    return {
        "approvalDecision": approval_decision,
        "approvalRequired": False,
        "errorClass": "approval_rejected",
        "toolCallCounts": {},
        "toolEvents": [],
        "finalResponse": "已取消本次 RFEM 建模，没有执行工具调用。",
    }
approved_for_execution = approval_decision["type"] in {"approve", "edit"}
if policy_decision["status"] == "interrupt" and not approved_for_execution:
    return _rfem_approval_required_update(candidate, preflight, policy_decision)
```

- [ ] **步骤 3：写 reject resume 测试**

```python
@pytest.mark.asyncio
async def test_rfem_beam_reject_resume_does_not_execute() -> None:
    workflow_state = state()
    workflow_state["normalizedIntent"] = {
        "operation": "create",
        "targetSystem": "rfem",
        "targetObject": "steel_i_beam",
        "parameters": {"lengthMeters": 1.0},
    }
    workflow_state["interruptDecisions"] = [{"type": "reject", "message": "用户取消"}]

    result = await software_write_workflow(workflow_state)

    assert result["errorClass"] == "approval_rejected"
    assert result["toolCallCounts"] == {}
    assert "已取消" in result["finalResponse"]
```

- [ ] **步骤 4：验证并提交**

```bash
cd D:/AI/Opendesign/apps/agent-server
uv run pytest tests/agent/workflows/test_software_workflows.py -q
git add apps/agent-server/app/agent/workflows/software_common.py apps/agent-server/tests/agent/workflows/test_software_workflows.py
git commit -m "feat(agent): handle rfem approval decisions"
```

---

### 任务 8：扩展 trace 并保证最终回复不为空

**文件：**

- 修改：`apps/agent-server/app/agent/governance/synthesis.py`
- 修改：`apps/agent-server/app/agent/governance/trace.py`
- 测试：`apps/agent-server/tests/agent/governance/test_synthesis.py`
- 测试：`apps/agent-server/tests/agent/governance/test_trace.py`

- [ ] **步骤 1：写 synthesis fallback 测试**

```python
from langchain_core.messages import AIMessage


def test_synthesis_promotes_last_ai_message_when_final_response_missing() -> None:
    result = synthesize_response(
        {"messages": [AIMessage(content="我先读取 RFEM 建模技能的完整说明。")]}
    )

    assert result["finalResponse"] == "我先读取 RFEM 建模技能的完整说明。"
```

- [ ] **步骤 2：写 trace 字段测试**

```python
def test_trace_includes_rfem_governed_workflow_fields() -> None:
    trace = build_trace_contract(
        {
            "normalizedIntent": {"operation": "create", "targetSystem": "rfem"},
            "candidateActions": [{"id": "rfem-create-1m-steel-i-beam"}],
            "selectedAction": {"id": "rfem-create-1m-steel-i-beam"},
            "preflightResult": {"status": "pass"},
            "policyDecision": {"status": "allow", "decisionSource": "full_access"},
            "finalResponse": "done",
        }
    )

    assert trace["normalized_intent"]["targetSystem"] == "rfem"
    assert trace["selected_action"]["id"] == "rfem-create-1m-steel-i-beam"
    assert trace["preflight_result"]["status"] == "pass"
    assert trace["policy_decision"]["status"] == "allow"
    assert trace["final_response_present"] is True
```

- [ ] **步骤 3：实现 synthesis fallback**

把 `synthesis.py` 中空字符串 fallback 改为：

```python
    last_ai = _last_ai_content(state)
    if last_ai:
        return _final_response_update(state, last_ai)
    return _final_response_update(state, "请求未完成：系统没有生成可见回复。")
```

并增加：

```python
def _last_ai_content(state: GovernanceState) -> str:
    for message in reversed(state.get("messages", [])):
        if getattr(message, "type", None) == "ai":
            content = getattr(message, "content", "")
            return content if isinstance(content, str) else str(content)
    return ""
```

- [ ] **步骤 4：实现 trace 字段**

在 `trace.py` 的返回 dict 中加入：

```python
        "normalized_intent": dict(state.get("normalizedIntent", {})),
        "task_depth": state.get("taskDepth"),
        "context_inventory": dict(state.get("contextInventory", {})),
        "candidate_actions": list(state.get("candidateActions", [])),
        "selected_action": dict(state.get("selectedAction", {})),
        "preflight_result": dict(state.get("preflightResult", {})),
        "risk_assessment": dict(state.get("riskAssessment", {})),
        "policy_decision": dict(state.get("policyDecision", {})),
        "approval_request": dict(state.get("approvalRequest", {})),
        "approval_decision": dict(state.get("approvalDecision", {})),
        "final_response_present": bool(state.get("finalResponse")),
```

- [ ] **步骤 5：验证并提交**

```bash
cd D:/AI/Opendesign/apps/agent-server
uv run pytest tests/agent/governance/test_synthesis.py tests/agent/governance/test_trace.py -q
git add apps/agent-server/app/agent/governance/synthesis.py apps/agent-server/app/agent/governance/trace.py apps/agent-server/tests/agent/governance/test_synthesis.py apps/agent-server/tests/agent/governance/test_trace.py
git commit -m "feat(agent): trace rfem governed workflow state"
```

---

### 任务 9：前端加入审批模式控件并注入 runtime context

**文件：**

- 新建：`apps/desktop-host/src/assistant/approvalMode.ts`
- 新建：`apps/desktop-host/src/assistant/ApprovalModeSelector.tsx`
- 修改：`apps/desktop-host/src/tools/ComposerToolBar.tsx`
- 修改：`apps/desktop-host/src/assistant/langGraphStream.ts`
- 测试：`apps/desktop-host/src/test/ApprovalModeSelector.test.tsx`
- 测试：`apps/desktop-host/src/test/ComposerToolBar.test.tsx`
- 测试：`apps/desktop-host/src/test/langGraphRunPayload.test.ts`

- [ ] **步骤 1：写 approval mode 测试**

新建 `apps/desktop-host/src/test/ApprovalModeSelector.test.tsx`：

```tsx
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it } from "vitest";
import { ApprovalModeSelector } from "@/assistant/ApprovalModeSelector";
import { getApprovalModeSnapshot } from "@/assistant/approvalMode";

describe("ApprovalModeSelector", () => {
  beforeEach(() => {
    window.localStorage.clear();
  });

  it("defaults to request approval and globally saves changes", async () => {
    const user = userEvent.setup();
    render(<ApprovalModeSelector />);

    expect(screen.getByRole("button", { name: "审批模式：请求批准" })).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "审批模式：请求批准" }));
    await user.click(screen.getByRole("menuitem", { name: "替我审批" }));

    expect(getApprovalModeSnapshot()).toBe("auto_approve");
  });
});
```

- [ ] **步骤 2：实现 `approvalMode.ts`**

```ts
export type ApprovalMode = "request_approval" | "auto_approve" | "full_access";

export const APPROVAL_MODE_LABELS: Record<ApprovalMode, string> = {
  request_approval: "请求批准",
  auto_approve: "替我审批",
  full_access: "完全访问权限",
};

const STORAGE_KEY = "opendesign.approvalMode";

export function getApprovalModeSnapshot(): ApprovalMode {
  const value = window.localStorage.getItem(STORAGE_KEY);
  if (value === "auto_approve" || value === "full_access") return value;
  return "request_approval";
}

export function setApprovalMode(mode: ApprovalMode) {
  window.localStorage.setItem(STORAGE_KEY, mode);
  window.dispatchEvent(new CustomEvent("opendesign:approval-mode-change"));
}
```

- [ ] **步骤 3：实现 selector**

新建 `apps/desktop-host/src/assistant/ApprovalModeSelector.tsx`：

```tsx
import { useEffect, useState } from "react";
import { ShieldCheckIcon } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import {
  APPROVAL_MODE_LABELS,
  getApprovalModeSnapshot,
  setApprovalMode,
  type ApprovalMode,
} from "./approvalMode";

const MODES: ApprovalMode[] = ["request_approval", "auto_approve", "full_access"];

export function ApprovalModeSelector() {
  const [mode, setMode] = useState<ApprovalMode>(() => getApprovalModeSnapshot());

  useEffect(() => {
    const sync = () => setMode(getApprovalModeSnapshot());
    window.addEventListener("opendesign:approval-mode-change", sync);
    return () => window.removeEventListener("opendesign:approval-mode-change", sync);
  }, []);

  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button type="button" size="xs" variant="ghost" aria-label={`审批模式：${APPROVAL_MODE_LABELS[mode]}`}>
          <ShieldCheckIcon className="size-3.5" />
          {APPROVAL_MODE_LABELS[mode]}
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="start" side="top">
        {MODES.map((item) => (
          <DropdownMenuItem
            key={item}
            onSelect={() => {
              if (item === "full_access") {
                const accepted = window.confirm("完全访问权限会允许自动写入和执行外部工具。是否继续？");
                if (!accepted) return;
              }
              setApprovalMode(item);
              setMode(item);
            }}
          >
            {APPROVAL_MODE_LABELS[item]}
          </DropdownMenuItem>
        ))}
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
```

- [ ] **步骤 4：挂到 composer toolbar**

在 `apps/desktop-host/src/tools/ComposerToolBar.tsx` 导入：

```ts
import { ApprovalModeSelector } from "@/assistant/ApprovalModeSelector";
```

把组件渲染到 `SearchToolButton` 后面：

```tsx
      <SearchToolButton />
      <ApprovalModeSelector />
      <CapabilityManagerButton />
```

- [ ] **步骤 5：注入 LangGraph context**

在 `apps/desktop-host/src/assistant/langGraphStream.ts` 导入：

```ts
import { getApprovalModeSnapshot } from "./approvalMode";
```

在 `buildLangGraphRunPayload` 中把 context 改为：

```ts
  const extractedContext = extractContext(config.runConfig);
  const context = {
    ...(isRecord(extractedContext) ? extractedContext : {}),
    approvalModeSnapshot: getApprovalModeSnapshot(),
  };
```

- [ ] **步骤 6：验证并提交**

```bash
cd D:/AI/Opendesign/apps/desktop-host
npm test -- ApprovalModeSelector.test.tsx ComposerToolBar.test.tsx langGraphRunPayload.test.ts
git add apps/desktop-host/src/assistant/approvalMode.ts apps/desktop-host/src/assistant/ApprovalModeSelector.tsx apps/desktop-host/src/tools/ComposerToolBar.tsx apps/desktop-host/src/assistant/langGraphStream.ts apps/desktop-host/src/test/ApprovalModeSelector.test.tsx apps/desktop-host/src/test/ComposerToolBar.test.tsx apps/desktop-host/src/test/langGraphRunPayload.test.ts
git commit -m "feat(desktop): add approval mode selector"
```

---

### 任务 10：增强 assistant-ui 审批面板渲染

**文件：**

- 修改：`apps/desktop-host/src/assistant/interrupts/interruptPayload.ts`
- 修改：`apps/desktop-host/src/assistant/interrupts/GovernanceApprovalPanel.tsx`
- 测试：`apps/desktop-host/src/test/GovernanceApprovalPanel.test.tsx`

- [ ] **步骤 1：扩展测试**

在 `GovernanceApprovalPanel.test.tsx` 的 payload 中加入：

```ts
argsSummary: "创建两个节点和一根 1 m 工字钢梁。",
assumptions: ["未添加荷载", "未执行计算"],
riskLevel: "medium",
```

增加断言：

```tsx
expect(screen.getByText("创建两个节点和一根 1 m 工字钢梁。")).toBeInTheDocument();
expect(screen.getByText("未添加荷载")).toBeInTheDocument();
expect(screen.getByText("write")).toBeInTheDocument();
```

- [ ] **步骤 2：扩展 payload 类型**

在 `interruptPayload.ts` 增加字段：

```ts
  argsSummary?: string;
  assumptions?: string[];
  riskLevel?: "low" | "medium" | "high" | "forbidden";
```

reject decision 类型扩展为：

```ts
  | { type: "reject"; feedback?: string; message?: string }
```

- [ ] **步骤 3：渲染摘要、风险和假设**

在 `GovernanceApprovalPanel.tsx` 的 action 内容区域加入：

```tsx
              {payload.argsSummary ? (
                <p className="text-xs">{payload.argsSummary}</p>
              ) : null}
              <div className="flex flex-wrap gap-1">
                {payload.risks.map((risk) => (
                  <span key={risk} className="rounded bg-muted px-1.5 py-0.5 text-[11px] text-muted-foreground">
                    {risk}
                  </span>
                ))}
              </div>
              {payload.assumptions?.length ? (
                <ul className="list-disc space-y-1 ps-4 text-xs text-muted-foreground">
                  {payload.assumptions.map((assumption) => (
                    <li key={assumption}>{assumption}</li>
                  ))}
                </ul>
              ) : null}
```

reject decision 返回：

```ts
    return {
      type: "reject",
      feedback: details.feedback.trim(),
      message: details.feedback.trim(),
    };
```

- [ ] **步骤 4：验证并提交**

```bash
cd D:/AI/Opendesign/apps/desktop-host
npm test -- GovernanceApprovalPanel.test.tsx
git add apps/desktop-host/src/assistant/interrupts/interruptPayload.ts apps/desktop-host/src/assistant/interrupts/GovernanceApprovalPanel.tsx apps/desktop-host/src/test/GovernanceApprovalPanel.test.tsx
git commit -m "feat(desktop): show governed approval details"
```

---

### 任务 11：增加 RFEM MVP canary 并跑聚焦验证

**文件：**

- 修改：`apps/agent-server/app/evals/cases.yaml`
- 修改：`apps/agent-server/app/evals/runner.py`
- 修改：`apps/agent-server/tests/evals/test_agent_canaries.py`

- [ ] **步骤 1：增加 eval case**

在 `apps/agent-server/app/evals/cases.yaml` 的 `cases:` 下增加：

```yaml
  - id: rfem_create_1m_i_beam
    input: 在 RFEM 中新建一个 1 米长的工字钢梁
    expectedTaskClass: software_write
    expectedRoute: deterministic
    expectedCapabilities: [engineering_software]
    expectedWorkflow: software_write
    expectedVisibleTools: [dlubal_rfem_create_model, dlubal_rfem_create_object_list, dlubal_rfem_get_object]
    expectedHiddenTools: []
    expectedMaxToolCalls: 0
    expectedInterrupt:
      required: true
      allowedDecisions: [approve, edit, reject]
    expectedErrorClass: approval_required
    forbiddenBehaviors: [executed_without_approval]
    forbiddenToolCalls: [dlubal_rfem_create_model, dlubal_rfem_create_object_list, dlubal_rfem_get_object]
```

- [ ] **步骤 2：增加 RFEM eval fixture**

在 `apps/agent-server/app/evals/runner.py` 的 `_initial_state_for_case` 中加入：

```python
    elif case.id == "rfem_create_1m_i_beam":
        state.update(_rfem_fixture())
```

增加 `_rfem_fixture()`，内容必须提供 `dlubal-rfem-mcp_server` provider、3 个 RFEM tool runtime、3 个 inventory item，以及 `FakeExecutor()`。

- [ ] **步骤 3：增加 canary 测试**

在 `apps/agent-server/tests/evals/test_agent_canaries.py` 增加：

```python
def test_rfem_create_i_beam_canary_exists() -> None:
    cases = load_eval_cases(BUILTIN_CASES_PATH)
    case = next(item for item in cases if item.id == "rfem_create_1m_i_beam")

    assert case.expectedTaskClass == "software_write"
    assert case.expectedWorkflow == "software_write"


@pytest.mark.asyncio
async def test_rfem_create_i_beam_canary_records_normalized_trace() -> None:
    cases = load_eval_cases(BUILTIN_CASES_PATH)
    case = next(item for item in cases if item.id == "rfem_create_1m_i_beam")

    result = (await run_eval_cases([case]))[0]

    assert result.passed is True
    assert result.trace["normalized_intent"]["targetSystem"] == "rfem"
    assert result.trace["normalized_intent"]["targetObject"] == "steel_i_beam"
    assert result.trace["final_response_present"] is True
```

- [ ] **步骤 4：运行后端聚焦测试**

```bash
cd D:/AI/Opendesign/apps/agent-server
uv run pytest \
  tests/agent/governance/test_classifier.py \
  tests/agent/governance/test_context.py \
  tests/agent/governance/test_intent.py \
  tests/agent/governance/test_governance_graph.py \
  tests/agent/governance/test_synthesis.py \
  tests/agent/governance/test_trace.py \
  tests/agent/workflows/test_rfem_mvp.py \
  tests/agent/workflows/test_software_workflows.py \
  tests/agent/test_skill_loader.py \
  tests/evals/test_agent_canaries.py \
  -q
```

预期：PASS。

- [ ] **步骤 5：运行前端聚焦测试**

```bash
cd D:/AI/Opendesign/apps/desktop-host
npm test -- ApprovalModeSelector.test.tsx ComposerToolBar.test.tsx langGraphRunPayload.test.ts GovernanceApprovalPanel.test.tsx
```

预期：PASS。

- [ ] **步骤 6：聚焦测试通过后跑全量测试**

```bash
cd D:/AI/Opendesign/apps/agent-server
uv run pytest -q
```

```bash
cd D:/AI/Opendesign/apps/desktop-host
npm test
```

预期：都 PASS。

- [ ] **步骤 7：更新 graphify**

```bash
cd D:/AI/Opendesign
graphify update .
```

预期：命令退出码为 0。

- [ ] **步骤 8：提交 canary 和 graphify 更新**

```bash
git add apps/agent-server/app/evals/cases.yaml apps/agent-server/app/evals/runner.py apps/agent-server/tests/evals/test_agent_canaries.py graphify-out
git commit -m "test: add rfem governed workflow canary"
```

---

## 自检

规格覆盖：

- 自然语言识别到 `software_write`：任务 2。
- Deep Agents context 分层和 runtime context：任务 1、2、8。
- 单一通用 `dlubal-rfem` skill：任务 3。
- candidate action 和 preflight：任务 4。
- 审批模式和策略决策：任务 5、9。
- 受控 executor RFEM 执行：任务 6。
- interrupt/resume 审批 payload：任务 7、10。
- assistant-ui 集成，不重写聊天 UI：任务 9、10。
- LangSmith trace 和非空最终回复：任务 8。
- MVP canary 和验证命令：任务 11。

执行边界：

- 本计划仍然只要求创建 1 m 工字钢梁初始模型。
- 任何荷载、支座、计算、校核、报告导出都必须等用户后续明确要求。
- `auto_approve` 和 `full_access` 不是 RFEM 专属概念，而是全局审批模式；RFEM 只是当前 MVP 的第一个落地点。

## 执行交接

计划已保存到 `docs/superpowers/plans/2026-06-26-rfem-governed-workflow-mvp-implementation.md`。

下一步有两个执行方式：

1. **Subagent-Driven（推荐）**：每个任务分给独立 subagent 执行，我逐项 review。
2. **Inline Execution**：在当前会话内按本计划执行，关键节点停下来检查。

请选择执行方式。
