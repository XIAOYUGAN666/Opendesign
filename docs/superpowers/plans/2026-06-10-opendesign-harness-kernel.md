# OpenDesign Harness Kernel Implementation Plan

> **给 agentic workers：** REQUIRED SUB-SKILL：实现本计划时使用 `superpowers:subagent-driven-development`（推荐）或 `superpowers:executing-plans`。本计划使用 checkbox（`- [ ]`）跟踪执行进度。

**目标：** 在保留现有 LangGraph `StateGraph` 执行链的前提下，实现 OpenDesign Harness Kernel Shadow Mode，先让 Kernel 成为标准事件源和分层状态投影源。

**架构：** 新增 `backend/app/agent/harness/` 包，包含 middleware 生命周期、依赖图 planner、runtime context、HarnessEvent、HarnessError、state projection、shadow kernel、event sink 和 extension capability 抽象。第一阶段不接管模型或工具执行，只观察现有 `nodes.py` 与 `ToolHookRegistry` 的执行结果，并把 `harness` / `ui.run_inspector` projection 写回 LangGraph state 供前端消费。

**Tech Stack：** Python 3.11、LangGraph、LangChain Core、pytest、TypeScript、React、Vitest、`@testing-library/react`。

---

## 范围边界

本计划实现 Phase 1 和 Phase 2 的基础：

- Phase 1：Shadow observe。
- Phase 2：Event/state authority 的最小可用版本。

本计划不实现：

- 把主循环迁移到 LangChain `create_agent()`。
- 让 Kernel 接管 prompt/tool selection。
- 让 Kernel 接管 model/tool lifecycle。
- 让 Kernel 自动 retry 非幂等工具。
- 对 RFEM、Revit、Rhino 等单一 connector 做专项策略。

## 文件结构

新增后端文件：

- `backend/app/agent/harness/__init__.py`：导出 Harness 核心类型。
- `backend/app/agent/harness/context.py`：从 LangGraph runtime/config/state 构造 `HarnessRuntimeContext`。
- `backend/app/agent/harness/events.py`：`HarnessEvent`、事件类型、事件构造、摘要和脱敏。
- `backend/app/agent/harness/errors.py`：`HarnessError`、错误分类、恢复动作。
- `backend/app/agent/harness/middleware.py`：类式 middleware protocol、spec、默认 no-op base。
- `backend/app/agent/harness/planner.py`：middleware 依赖图排序。
- `backend/app/agent/harness/state.py`：分层 state TypedDict 与 state patch 类型。
- `backend/app/agent/harness/projection.py`：legacy state 到 layered state / Run Inspector projection。
- `backend/app/agent/harness/observability.py`：bounded event sink 和 run snapshot。
- `backend/app/agent/harness/extensions.py`：通用 Extension Plugin 与 CapabilityDescriptor 抽象。
- `backend/app/agent/harness/kernel.py`：Shadow Kernel 入口。

修改后端文件：

- `backend/app/agent/state.py`：增加分层 namespace 字段。
- `backend/app/agent/nodes.py`：在模型节点开始、成功、失败和 state update 处调用 shadow kernel。
- `backend/app/agent/graph.py`：构造 `HarnessKernel`、增加 harness snapshot 节点、传入 `ToolHookRegistry`。
- `backend/app/agent/tools/hooks.py`：在工具调用开始、成功、失败处发出 harness event。
- `docs/reference/ai-strategy.md`：补充 Harness Kernel 主线。
- `docs/reference/evaluation-standard.md`：补充 Harness eval 门禁。

新增后端测试：

- `backend/tests/test_harness_events.py`
- `backend/tests/test_harness_errors.py`
- `backend/tests/test_harness_planner.py`
- `backend/tests/test_harness_projection.py`
- `backend/tests/test_harness_kernel.py`
- `backend/tests/test_harness_graph_shadow.py`
- `backend/tests/test_harness_tool_hooks.py`
- `backend/tests/test_harness_extensions.py`

修改前端文件：

- `src/features/chat/types.ts`：增加 HarnessEvent、RunInspectorProjection 类型。
- `src/features/chat/components/RunEventsPanel.tsx`：渲染 Run Inspector v2 的 event timeline 摘要。
- `src/features/chat/components/run-events-panel.css`：增加 Run Inspector v2 样式。

修改前端测试：

- `src/test/run-events.test.tsx`：覆盖 harness event timeline、middleware plan、state projection。

## Task 1：创建 Harness 核心事件模型

**Files:**

- Create: `backend/app/agent/harness/__init__.py`
- Create: `backend/app/agent/harness/events.py`
- Test: `backend/tests/test_harness_events.py`

- [ ] **Step 1：写失败测试**

创建 `backend/tests/test_harness_events.py`：

```python
from __future__ import annotations

from app.agent.harness.events import (
    HARNESS_EVENT_SCHEMA_VERSION,
    HarnessEventBuilder,
    redact_mapping,
    summarize_value,
)


def test_event_builder_assigns_required_fields_and_sequence():
    builder = HarnessEventBuilder(
        thread_id="thread-1",
        run_id="run-1",
        graph_id="agent",
        kernel_mode="shadow",
    )

    first = builder.build(
        "run.started",
        node_name="agent",
        status="started",
        input_summary={"message_count": 1},
    )
    second = builder.build("run.finished", status="success")

    assert first["schema_version"] == HARNESS_EVENT_SCHEMA_VERSION
    assert first["thread_id"] == "thread-1"
    assert first["run_id"] == "run-1"
    assert first["graph_id"] == "agent"
    assert first["event_type"] == "run.started"
    assert first["sequence"] == 1
    assert first["metadata"]["kernel_mode"] == "shadow"
    assert second["sequence"] == 2
    assert second["parent_event_id"] == first["event_id"]


def test_redact_mapping_removes_secret_values():
    redacted = redact_mapping(
        {
            "api_key": "sk-test",
            "token": "secret-token",
            "nested": {"password": "pw", "safe": "visible"},
        }
    )

    assert redacted["api_key"] == "<redacted>"
    assert redacted["token"] == "<redacted>"
    assert redacted["nested"]["password"] == "<redacted>"
    assert redacted["nested"]["safe"] == "visible"


def test_summarize_value_keeps_large_payloads_bounded():
    summary = summarize_value({"text": "A" * 5000})

    assert summary["type"] == "dict"
    assert summary["truncated"] is True
    assert summary["size"] > 1000
    assert "preview" in summary
```

- [ ] **Step 2：运行测试确认失败**

Run:

```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests\test_harness_events.py -q
```

Expected: FAIL，报错包含 `No module named 'app.agent.harness'` 或缺少 `HarnessEventBuilder`。

- [ ] **Step 3：实现事件模型**

创建 `backend/app/agent/harness/__init__.py`：

```python
from app.agent.harness.events import HarnessEvent, HarnessEventBuilder

__all__ = ["HarnessEvent", "HarnessEventBuilder"]
```

创建 `backend/app/agent/harness/events.py`：

```python
from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, Literal, TypedDict
from uuid import uuid4

HARNESS_EVENT_SCHEMA_VERSION = "2026-06-10.v1"
SECRET_KEYS = {"api_key", "apikey", "authorization", "password", "secret", "token"}
MAX_PREVIEW_CHARS = 512

HarnessEventStatus = Literal["started", "success", "error", "skipped"]


class HarnessEvent(TypedDict, total=False):
    event_id: str
    event_type: str
    schema_version: str
    timestamp: str
    thread_id: str
    run_id: str
    graph_id: str
    node_name: str | None
    middleware: str | None
    sequence: int
    parent_event_id: str | None
    status: str
    duration_ms: int | None
    input_summary: dict[str, Any]
    output_summary: dict[str, Any]
    error: dict[str, Any] | None
    recovery: dict[str, Any] | None
    state_diff: dict[str, Any] | None
    metadata: dict[str, Any]


def utc_now_iso() -> str:
    return datetime.now(UTC).isoformat()


def redact_mapping(value: dict[str, Any]) -> dict[str, Any]:
    redacted: dict[str, Any] = {}
    for key, item in value.items():
        key_text = str(key)
        if key_text.lower() in SECRET_KEYS:
            redacted[key_text] = "<redacted>"
        elif isinstance(item, dict):
            redacted[key_text] = redact_mapping(item)
        elif isinstance(item, list):
            redacted[key_text] = [
                redact_mapping(entry) if isinstance(entry, dict) else entry
                for entry in item
            ]
        else:
            redacted[key_text] = item
    return redacted


def summarize_value(value: Any) -> dict[str, Any]:
    if value is None:
        return {"type": "none", "size": 0, "truncated": False}
    text = repr(redact_mapping(value) if isinstance(value, dict) else value)
    truncated = len(text) > MAX_PREVIEW_CHARS
    return {
        "type": type(value).__name__,
        "size": len(text),
        "truncated": truncated,
        "preview": text[:MAX_PREVIEW_CHARS],
    }


class HarnessEventBuilder:
    def __init__(
        self,
        *,
        thread_id: str,
        run_id: str,
        graph_id: str,
        kernel_mode: str,
    ) -> None:
        self._thread_id = thread_id
        self._run_id = run_id
        self._graph_id = graph_id
        self._kernel_mode = kernel_mode
        self._sequence = 0
        self._last_event_id: str | None = None

    def build(
        self,
        event_type: str,
        *,
        node_name: str | None = None,
        middleware: str | None = None,
        status: HarnessEventStatus | str = "success",
        duration_ms: int | None = None,
        input_summary: dict[str, Any] | None = None,
        output_summary: dict[str, Any] | None = None,
        error: dict[str, Any] | None = None,
        recovery: dict[str, Any] | None = None,
        state_diff: dict[str, Any] | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> HarnessEvent:
        self._sequence += 1
        event_id = f"hev_{uuid4().hex}"
        event: HarnessEvent = {
            "event_id": event_id,
            "event_type": event_type,
            "schema_version": HARNESS_EVENT_SCHEMA_VERSION,
            "timestamp": utc_now_iso(),
            "thread_id": self._thread_id,
            "run_id": self._run_id,
            "graph_id": self._graph_id,
            "node_name": node_name,
            "middleware": middleware,
            "sequence": self._sequence,
            "parent_event_id": self._last_event_id,
            "status": str(status),
            "duration_ms": duration_ms,
            "input_summary": redact_mapping(input_summary or {}),
            "output_summary": redact_mapping(output_summary or {}),
            "error": redact_mapping(error) if error else None,
            "recovery": redact_mapping(recovery) if recovery else None,
            "state_diff": redact_mapping(state_diff) if state_diff else None,
            "metadata": {
                "kernel_mode": self._kernel_mode,
                **redact_mapping(metadata or {}),
            },
        }
        self._last_event_id = event_id
        return event
```

- [ ] **Step 4：运行测试确认通过**

Run:

```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests\test_harness_events.py -q
```

Expected: PASS。

- [ ] **Step 5：提交**

```powershell
git add backend/app/agent/harness/__init__.py backend/app/agent/harness/events.py backend/tests/test_harness_events.py
git commit -m "feat: add harness event model"
```

## Task 2：实现 HarnessError 与恢复动作分类

**Files:**

- Create: `backend/app/agent/harness/errors.py`
- Test: `backend/tests/test_harness_errors.py`

- [ ] **Step 1：写失败测试**

创建 `backend/tests/test_harness_errors.py`：

```python
from __future__ import annotations

import TimeoutError

from app.agent.harness.errors import (
    RecoveryAction,
    classify_exception,
    default_recovery_action,
)


def test_classifies_timeout_as_retryable_model_error():
    error = classify_exception(
        TimeoutError("provider timeout"),
        source="model",
        operation="model.invoke",
    )

    assert error["category"] == "model"
    assert error["code"] == "TIMEOUT"
    assert error["retryable"] is True
    assert error["safe_to_repeat"] is True
    assert default_recovery_action(error) == RecoveryAction.RETRY


def test_classifies_validation_error_as_repairable_tool_error():
    error = classify_exception(
        ValueError("missing required field: name"),
        source="tool",
        operation="tool.invoke",
    )

    assert error["category"] == "tool"
    assert error["code"] == "VALIDATION_ERROR"
    assert error["recoverable_by_model"] is True
    assert default_recovery_action(error) == RecoveryAction.REPAIR_AND_RETRY


def test_unknown_tool_error_aborts_without_safe_repeat():
    error = classify_exception(
        RuntimeError("external system exploded"),
        source="tool",
        operation="tool.invoke",
    )

    assert error["category"] == "tool"
    assert error["code"] == "UNKNOWN"
    assert error["retryable"] is False
    assert error["safe_to_repeat"] is False
    assert default_recovery_action(error) == RecoveryAction.ABORT_RUN
```

- [ ] **Step 2：运行测试确认失败**

Run:

```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests\test_harness_errors.py -q
```

Expected: FAIL，报错包含缺少 `errors.py`。

- [ ] **Step 3：实现错误模型**

创建 `backend/app/agent/harness/errors.py`：

```python
from __future__ import annotations

from enum import StrEnum
from typing import Any, Literal, TypedDict
from uuid import uuid4


class RecoveryAction(StrEnum):
    RETRY = "retry"
    FALLBACK = "fallback"
    REPAIR_AND_RETRY = "repair_and_retry"
    CONTINUE_WITH_ERROR_MESSAGE = "continue_with_error_message"
    INTERRUPT_FOR_USER = "interrupt_for_user"
    ABORT_RUN = "abort_run"
    DEAD_LETTER = "dead_letter"


HarnessErrorCategory = Literal[
    "model",
    "tool",
    "runtime",
    "middleware",
    "state",
    "extension",
    "interrupt",
]


class HarnessError(TypedDict):
    error_id: str
    category: HarnessErrorCategory
    code: str
    message: str
    retryable: bool
    recoverable_by_model: bool
    requires_user: bool
    safe_to_repeat: bool
    source: str
    raw_type: str | None
    raw_message: str | None
    metadata: dict[str, Any]


def classify_exception(
    exc: Exception,
    *,
    source: HarnessErrorCategory | str,
    operation: str,
    safe_to_repeat: bool | None = None,
) -> HarnessError:
    raw_type = type(exc).__name__
    raw_message = str(exc)
    category = _normalize_category(source)
    code = _classify_code(raw_type, raw_message)
    retryable = code in {"RATE_LIMIT", "TIMEOUT", "PROVIDER_5XX", "TRANSPORT"}
    recoverable_by_model = code in {"VALIDATION_ERROR", "SCHEMA_ERROR"}
    resolved_safe_to_repeat = (
        retryable if safe_to_repeat is None and category == "model" else bool(safe_to_repeat)
    )
    if safe_to_repeat is None and category != "model":
        resolved_safe_to_repeat = False
    return {
        "error_id": f"herr_{uuid4().hex}",
        "category": category,
        "code": code,
        "message": raw_message or raw_type,
        "retryable": retryable,
        "recoverable_by_model": recoverable_by_model,
        "requires_user": code in {"PERMISSION_DENIED", "AUTH_REQUIRED"},
        "safe_to_repeat": resolved_safe_to_repeat,
        "source": str(source),
        "raw_type": raw_type,
        "raw_message": raw_message,
        "metadata": {"operation": operation},
    }


def default_recovery_action(error: HarnessError) -> RecoveryAction:
    if error["requires_user"]:
        return RecoveryAction.INTERRUPT_FOR_USER
    if error["retryable"] and error["safe_to_repeat"]:
        return RecoveryAction.RETRY
    if error["recoverable_by_model"]:
        return RecoveryAction.REPAIR_AND_RETRY
    return RecoveryAction.ABORT_RUN


def _normalize_category(source: str) -> HarnessErrorCategory:
    if source in {
        "model",
        "tool",
        "runtime",
        "middleware",
        "state",
        "extension",
        "interrupt",
    }:
        return source  # type: ignore[return-value]
    return "runtime"


def _classify_code(raw_type: str, message: str) -> str:
    text = f"{raw_type} {message}".lower()
    if "timeout" in text or raw_type.lower() == "timeouterror":
        return "TIMEOUT"
    if "rate limit" in text or "429" in text:
        return "RATE_LIMIT"
    if "500" in text or "502" in text or "503" in text or "529" in text:
        return "PROVIDER_5XX"
    if "validation" in text or "missing required" in text:
        return "VALIDATION_ERROR"
    if "schema" in text:
        return "SCHEMA_ERROR"
    if "permission" in text or "denied" in text:
        return "PERMISSION_DENIED"
    if "auth" in text or "unauthorized" in text:
        return "AUTH_REQUIRED"
    if "connection" in text or "transport" in text:
        return "TRANSPORT"
    return "UNKNOWN"
```

- [ ] **Step 4：运行测试确认通过**

Run:

```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests\test_harness_errors.py -q
```

Expected: PASS。

- [ ] **Step 5：提交**

```powershell
git add backend/app/agent/harness/errors.py backend/tests/test_harness_errors.py
git commit -m "feat: add harness error classification"
```

## Task 3：实现 Middleware 协议与依赖图排序

**Files:**

- Create: `backend/app/agent/harness/middleware.py`
- Create: `backend/app/agent/harness/planner.py`
- Test: `backend/tests/test_harness_planner.py`

- [ ] **Step 1：写失败测试**

创建 `backend/tests/test_harness_planner.py`：

```python
from __future__ import annotations

import pytest

from app.agent.harness.middleware import BaseAgentMiddleware, MiddlewareSpec
from app.agent.harness.planner import MiddlewarePlanError, plan_middlewares


class NamedMiddleware(BaseAgentMiddleware):
    def __init__(self, spec: MiddlewareSpec) -> None:
        self.spec = spec
        self.name = spec["name"]


def mw(
    name: str,
    *,
    provides: set[str] | None = None,
    requires: set[str] | None = None,
    before: set[str] | None = None,
    after: set[str] | None = None,
):
    return NamedMiddleware(
        {
            "name": name,
            "provides": provides or set(),
            "requires": requires or set(),
            "optional_requires": set(),
            "before": before or set(),
            "after": after or set(),
            "phases": {"run", "model", "tool"},
        }
    )


def test_planner_sorts_by_requires_provides():
    plan = plan_middlewares(
        [
            mw("prompt", requires={"state.projected"}),
            mw("state", provides={"state.projected"}),
        ]
    )

    assert [item.name for item in plan] == ["state", "prompt"]


def test_planner_sorts_by_before_after_constraints():
    plan = plan_middlewares(
        [
            mw("audit", after={"approval"}),
            mw("approval"),
            mw("trace", before={"approval"}),
        ]
    )

    assert [item.name for item in plan] == ["trace", "approval", "audit"]


def test_planner_rejects_missing_required_capability():
    with pytest.raises(MiddlewarePlanError, match="missing capability"):
        plan_middlewares([mw("prompt", requires={"state.projected"})])


def test_planner_rejects_cycles():
    with pytest.raises(MiddlewarePlanError, match="cycle"):
        plan_middlewares([mw("a", after={"b"}), mw("b", after={"a"})])


def test_planner_rejects_duplicate_names():
    with pytest.raises(MiddlewarePlanError, match="duplicate"):
        plan_middlewares([mw("trace"), mw("trace")])
```

- [ ] **Step 2：运行测试确认失败**

Run:

```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests\test_harness_planner.py -q
```

Expected: FAIL，缺少 `middleware.py` 和 `planner.py`。

- [ ] **Step 3：实现 middleware 协议**

创建 `backend/app/agent/harness/middleware.py`：

```python
from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any, Protocol, TypedDict


class MiddlewareSpec(TypedDict):
    name: str
    provides: set[str]
    requires: set[str]
    optional_requires: set[str]
    before: set[str]
    after: set[str]
    phases: set[str]


class AgentMiddleware(Protocol):
    name: str
    spec: MiddlewareSpec

    async def before_run(self, ctx: Any) -> Any: ...
    async def after_run(self, ctx: Any, result: Any) -> Any: ...
    async def before_model(self, ctx: Any, request: Any) -> Any: ...
    async def wrap_model_call(
        self,
        ctx: Any,
        request: Any,
        call_next: Callable[[Any], Awaitable[Any]],
    ) -> Any: ...
    async def after_model(self, ctx: Any, request: Any, response: Any) -> Any: ...
    async def before_tool(self, ctx: Any, request: Any) -> Any: ...
    async def wrap_tool_call(
        self,
        ctx: Any,
        request: Any,
        call_next: Callable[[Any], Awaitable[Any]],
    ) -> Any: ...
    async def after_tool(self, ctx: Any, request: Any, result: Any) -> Any: ...
    async def on_error(self, ctx: Any, error: Any) -> Any: ...


class BaseAgentMiddleware:
    name = "base"
    spec: MiddlewareSpec = {
        "name": "base",
        "provides": set(),
        "requires": set(),
        "optional_requires": set(),
        "before": set(),
        "after": set(),
        "phases": set(),
    }

    async def before_run(self, ctx: Any) -> None:
        return None

    async def after_run(self, ctx: Any, result: Any) -> None:
        return None

    async def before_model(self, ctx: Any, request: Any) -> None:
        return None

    async def wrap_model_call(
        self,
        ctx: Any,
        request: Any,
        call_next: Callable[[Any], Awaitable[Any]],
    ) -> Any:
        return await call_next(request)

    async def after_model(self, ctx: Any, request: Any, response: Any) -> None:
        return None

    async def before_tool(self, ctx: Any, request: Any) -> None:
        return None

    async def wrap_tool_call(
        self,
        ctx: Any,
        request: Any,
        call_next: Callable[[Any], Awaitable[Any]],
    ) -> Any:
        return await call_next(request)

    async def after_tool(self, ctx: Any, request: Any, result: Any) -> None:
        return None

    async def on_error(self, ctx: Any, error: Any) -> None:
        return None
```

- [ ] **Step 4：实现依赖图排序**

创建 `backend/app/agent/harness/planner.py`：

```python
from __future__ import annotations

from collections import defaultdict, deque

from app.agent.harness.middleware import AgentMiddleware


class MiddlewarePlanError(ValueError):
    pass


def plan_middlewares(middlewares: list[AgentMiddleware]) -> list[AgentMiddleware]:
    by_name: dict[str, AgentMiddleware] = {}
    for middleware in middlewares:
        if middleware.name in by_name:
            raise MiddlewarePlanError(f"duplicate middleware name: {middleware.name}")
        by_name[middleware.name] = middleware

    provided_by: dict[str, str] = {}
    for middleware in middlewares:
        for capability in middleware.spec.get("provides", set()):
            provided_by[capability] = middleware.name

    edges: dict[str, set[str]] = defaultdict(set)
    indegree: dict[str, int] = {middleware.name: 0 for middleware in middlewares}

    def add_edge(before_name: str, after_name: str) -> None:
        if before_name == after_name:
            raise MiddlewarePlanError(f"cycle detected at {before_name}")
        if after_name not in edges[before_name]:
            edges[before_name].add(after_name)
            indegree[after_name] += 1

    for middleware in middlewares:
        spec = middleware.spec
        for capability in spec.get("requires", set()):
            provider = provided_by.get(capability)
            if provider is None:
                raise MiddlewarePlanError(
                    f"missing capability {capability!r} required by {middleware.name}"
                )
            add_edge(provider, middleware.name)
        for capability in spec.get("optional_requires", set()):
            provider = provided_by.get(capability)
            if provider is not None:
                add_edge(provider, middleware.name)
        for before_target in spec.get("before", set()):
            if before_target in by_name:
                add_edge(middleware.name, before_target)
        for after_target in spec.get("after", set()):
            if after_target in by_name:
                add_edge(after_target, middleware.name)

    ready = deque(sorted(name for name, count in indegree.items() if count == 0))
    ordered: list[str] = []
    while ready:
        name = ready.popleft()
        ordered.append(name)
        for next_name in sorted(edges[name]):
            indegree[next_name] -= 1
            if indegree[next_name] == 0:
                ready.append(next_name)
        ready = deque(sorted(ready))

    if len(ordered) != len(middlewares):
        raise MiddlewarePlanError("middleware dependency cycle detected")
    return [by_name[name] for name in ordered]
```

- [ ] **Step 5：运行测试确认通过**

Run:

```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests\test_harness_planner.py -q
```

Expected: PASS。

- [ ] **Step 6：提交**

```powershell
git add backend/app/agent/harness/middleware.py backend/app/agent/harness/planner.py backend/tests/test_harness_planner.py
git commit -m "feat: add harness middleware planner"
```

## Task 4：实现分层 State 类型和 projection

**Files:**

- Create: `backend/app/agent/harness/state.py`
- Create: `backend/app/agent/harness/projection.py`
- Modify: `backend/app/agent/state.py`
- Test: `backend/tests/test_harness_projection.py`

- [ ] **Step 1：写失败测试**

创建 `backend/tests/test_harness_projection.py`：

```python
from __future__ import annotations

from langchain_core.messages import AIMessage, HumanMessage

from app.agent.harness.projection import project_layered_state


def test_project_layered_state_maps_legacy_namespaces():
    state = {
        "messages": [HumanMessage(content="你好"), AIMessage(content="你好，我是 OpenDesign。")],
        "agent_todos": [{"content": "检查 harness", "status": "in_progress"}],
        "background_tasks": [{"id": "bg_1", "summary": "后台检查", "status": "running"}],
        "mcp": {
            "enabled_connectors": ["design"],
            "enabled_tools": ["mcp__design__list"],
            "catalog_revision": "rev-1",
        },
        "selected_model": {"id": "mock:assistant", "provider": "mock", "model": "assistant"},
        "model_trace": [{"id": "mock:assistant", "status": "success"}],
        "context_summary": "旧上下文摘要",
    }

    projection = project_layered_state(state, events=[])

    assert projection["conversation"]["message_count"] == 2
    assert projection["planning"]["todos"][0]["content"] == "检查 harness"
    assert projection["tasks"]["background_tasks"][0]["id"] == "bg_1"
    assert projection["extensions"]["enabled_connectors"] == ["design"]
    assert projection["model"]["selected"]["id"] == "mock:assistant"
    assert projection["context"]["summary"] == "旧上下文摘要"
    assert projection["harness"]["kernel_mode"] == "shadow"
    assert projection["ui"]["run_inspector"]["event_count"] == 0


def test_project_layered_state_exposes_run_inspector_events():
    events = [
        {
            "event_id": "hev_1",
            "event_type": "model.requested",
            "sequence": 1,
            "status": "started",
            "metadata": {"kernel_mode": "shadow"},
        }
    ]

    projection = project_layered_state({"messages": []}, events=events)

    assert projection["ui"]["run_inspector"]["event_count"] == 1
    assert projection["ui"]["run_inspector"]["events"][0]["event_type"] == "model.requested"
```

- [ ] **Step 2：运行测试确认失败**

Run:

```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests\test_harness_projection.py -q
```

Expected: FAIL，缺少 projection。

- [ ] **Step 3：实现分层 state 类型**

创建 `backend/app/agent/harness/state.py`：

```python
from __future__ import annotations

from typing import Any, TypedDict


class LayeredAgentState(TypedDict, total=False):
    conversation: dict[str, Any]
    runtime: dict[str, Any]
    harness: dict[str, Any]
    model: dict[str, Any]
    tools: dict[str, Any]
    extensions: dict[str, Any]
    planning: dict[str, Any]
    memory: dict[str, Any]
    context: dict[str, Any]
    knowledge: dict[str, Any]
    tasks: dict[str, Any]
    ui: dict[str, Any]


class StatePatch(TypedDict, total=False):
    conversation: dict[str, Any]
    runtime: dict[str, Any]
    harness: dict[str, Any]
    model: dict[str, Any]
    tools: dict[str, Any]
    extensions: dict[str, Any]
    planning: dict[str, Any]
    memory: dict[str, Any]
    context: dict[str, Any]
    knowledge: dict[str, Any]
    tasks: dict[str, Any]
    ui: dict[str, Any]
```

- [ ] **Step 4：实现 projection**

创建 `backend/app/agent/harness/projection.py`：

```python
from __future__ import annotations

from typing import Any

from app.agent.harness.state import LayeredAgentState

MAX_UI_EVENTS = 100


def project_layered_state(
    legacy_state: dict[str, Any],
    *,
    events: list[dict[str, Any]],
    kernel_mode: str = "shadow",
) -> LayeredAgentState:
    messages = list(legacy_state.get("messages") or [])
    recent_events = sorted(
        events[-MAX_UI_EVENTS:],
        key=lambda event: int(event.get("sequence") or 0),
    )
    projection: LayeredAgentState = {
        "conversation": {
            "message_count": len(messages),
            "latest_message_type": type(messages[-1]).__name__ if messages else None,
        },
        "runtime": {},
        "harness": {
            "kernel_mode": kernel_mode,
            "state_version": "2026-06-10.v1",
            "event_cursor": recent_events[-1]["sequence"] if recent_events else 0,
        },
        "model": {
            "selected": legacy_state.get("selected_model"),
            "trace": list(legacy_state.get("model_trace") or []),
            "selection": legacy_state.get("model_selection"),
        },
        "tools": {
            "pending_approval": legacy_state.get("pending_tool_approval"),
        },
        "extensions": {
            **(legacy_state.get("mcp") if isinstance(legacy_state.get("mcp"), dict) else {}),
        },
        "planning": {
            "todos": list(legacy_state.get("agent_todos") or []),
            "todo_rounds_since_update": legacy_state.get("todo_rounds_since_update", 0),
        },
        "memory": {},
        "context": {
            "summary": legacy_state.get("context_summary"),
        },
        "knowledge": {
            "selected_source_ids": list(legacy_state.get("knowledge_selected_source_ids") or []),
            "query": legacy_state.get("knowledge_query"),
            "status": legacy_state.get("knowledge_status"),
            "error": legacy_state.get("knowledge_error"),
            "result_count": len(legacy_state.get("knowledge_results") or []),
        },
        "tasks": {
            "agent_tasks": list(legacy_state.get("agent_tasks") or []),
            "background_tasks": list(legacy_state.get("background_tasks") or []),
            "team_members": list(legacy_state.get("team_members") or []),
            "team_messages": list(legacy_state.get("team_messages") or []),
            "team_protocols": list(legacy_state.get("team_protocols") or []),
        },
        "ui": {
            "run_inspector": {
                "event_count": len(events),
                "events": recent_events,
                "middleware_plan": _middleware_plan_from_events(recent_events),
                "latest_status": _latest_status(recent_events),
            }
        },
    }
    return projection


def _middleware_plan_from_events(events: list[dict[str, Any]]) -> list[str]:
    for event in events:
        if event.get("event_type") == "middleware.plan.created":
            names = event.get("output_summary", {}).get("middleware_names")
            if isinstance(names, list):
                return [str(name) for name in names]
    return []


def _latest_status(events: list[dict[str, Any]]) -> str:
    if not events:
        return "idle"
    last = events[-1]
    if last.get("event_type") == "run.failed":
        return "failed"
    if last.get("event_type") == "run.finished":
        return "finished"
    return "running"
```

- [ ] **Step 5：扩展 AgentState**

修改 `backend/app/agent/state.py`，在 `AgentState` 中追加分层字段：

```python
    conversation: dict
    runtime: dict
    harness: dict
    model: dict
    tools: dict
    extensions: dict
    planning: dict
    memory: dict
    context: dict
    knowledge: dict
    tasks: dict
    ui: dict
```

保留所有 legacy 顶层字段，不删除任何现有字段。

- [ ] **Step 6：运行测试确认通过**

Run:

```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests\test_harness_projection.py -q
```

Expected: PASS。

- [ ] **Step 7：提交**

```powershell
git add backend/app/agent/harness/state.py backend/app/agent/harness/projection.py backend/app/agent/state.py backend/tests/test_harness_projection.py
git commit -m "feat: add layered harness state projection"
```

## Task 5：实现 bounded event sink

**Files:**

- Create: `backend/app/agent/harness/observability.py`
- Test: `backend/tests/test_harness_observability.py`

- [ ] **Step 1：写失败测试**

创建 `backend/tests/test_harness_observability.py`：

```python
from __future__ import annotations

from app.agent.harness.observability import BoundedHarnessEventSink


def test_event_sink_keeps_events_by_thread_and_run():
    sink = BoundedHarnessEventSink(max_events_per_run=3)

    sink.append("thread-1", "run-1", {"event_id": "1", "sequence": 1})
    sink.append("thread-1", "run-1", {"event_id": "2", "sequence": 2})
    sink.append("thread-1", "run-2", {"event_id": "3", "sequence": 1})

    assert [event["event_id"] for event in sink.snapshot("thread-1", "run-1")] == ["1", "2"]
    assert [event["event_id"] for event in sink.snapshot("thread-1", "run-2")] == ["3"]


def test_event_sink_bounds_per_run():
    sink = BoundedHarnessEventSink(max_events_per_run=2)

    sink.append("thread-1", "run-1", {"event_id": "1", "sequence": 1})
    sink.append("thread-1", "run-1", {"event_id": "2", "sequence": 2})
    sink.append("thread-1", "run-1", {"event_id": "3", "sequence": 3})

    assert [event["event_id"] for event in sink.snapshot("thread-1", "run-1")] == ["2", "3"]
```

- [ ] **Step 2：运行测试确认失败**

Run:

```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests\test_harness_observability.py -q
```

Expected: FAIL，缺少 event sink。

- [ ] **Step 3：实现 event sink**

创建 `backend/app/agent/harness/observability.py`：

```python
from __future__ import annotations

import threading
from collections import defaultdict, deque
from typing import Any


class BoundedHarnessEventSink:
    def __init__(self, *, max_events_per_run: int = 500) -> None:
        self._max_events_per_run = max_events_per_run
        self._lock = threading.Lock()
        self._events: dict[tuple[str, str], deque[dict[str, Any]]] = defaultdict(
            lambda: deque(maxlen=max_events_per_run)
        )

    def append(self, thread_id: str, run_id: str, event: dict[str, Any]) -> None:
        with self._lock:
            self._events[(thread_id, run_id)].append(dict(event))

    def snapshot(self, thread_id: str, run_id: str | None = None) -> list[dict[str, Any]]:
        with self._lock:
            if run_id is not None:
                return list(self._events.get((thread_id, run_id), ()))
            events: list[dict[str, Any]] = []
            for (event_thread_id, _), run_events in self._events.items():
                if event_thread_id == thread_id:
                    events.extend(dict(event) for event in run_events)
            return sorted(events, key=lambda event: int(event.get("sequence") or 0))
```

- [ ] **Step 4：运行测试确认通过**

Run:

```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests\test_harness_observability.py -q
```

Expected: PASS。

- [ ] **Step 5：提交**

```powershell
git add backend/app/agent/harness/observability.py backend/tests/test_harness_observability.py
git commit -m "feat: add harness event sink"
```

## Task 6：实现 Runtime Context 和 Shadow Kernel

**Files:**

- Create: `backend/app/agent/harness/context.py`
- Create: `backend/app/agent/harness/kernel.py`
- Modify: `backend/app/agent/harness/__init__.py`
- Test: `backend/tests/test_harness_kernel.py`

- [ ] **Step 1：写失败测试**

创建 `backend/tests/test_harness_kernel.py`：

```python
from __future__ import annotations

from types import SimpleNamespace

from langchain_core.messages import HumanMessage

from app.agent.harness.kernel import HarnessKernel
from app.agent.harness.observability import BoundedHarnessEventSink


def test_shadow_kernel_records_run_events_and_projection():
    sink = BoundedHarnessEventSink()
    kernel = HarnessKernel(event_sink=sink)
    runtime = SimpleNamespace(
        config={"configurable": {"thread_id": "thread-1", "run_id": "run-1"}}
    )
    state = {"messages": [HumanMessage(content="你好")]}

    ctx = kernel.context_from_runtime(runtime, state=state, node_name="agent")
    kernel.observe_run_start(ctx)
    projection = kernel.project_state(ctx, state)
    kernel.observe_run_end(ctx, result={"ok": True})

    events = sink.snapshot("thread-1", "run-1")
    assert [event["event_type"] for event in events] == [
        "middleware.plan.created",
        "run.started",
        "run.finished",
    ]
    assert projection["harness"]["kernel_mode"] == "shadow"
    assert projection["conversation"]["message_count"] == 1


def test_shadow_kernel_uses_runtime_metadata_thread_id_fallback():
    sink = BoundedHarnessEventSink()
    kernel = HarnessKernel(event_sink=sink)
    runtime = SimpleNamespace(config={"metadata": {"thread_id": "thread-meta"}})

    ctx = kernel.context_from_runtime(runtime, state={}, node_name="agent")

    assert ctx["thread_id"] == "thread-meta"
    assert ctx["run_id"].startswith("run_")
```

- [ ] **Step 2：运行测试确认失败**

Run:

```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests\test_harness_kernel.py -q
```

Expected: FAIL，缺少 `HarnessKernel`。

- [ ] **Step 3：实现 runtime context**

创建 `backend/app/agent/harness/context.py`：

```python
from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, TypedDict
from uuid import uuid4


class HarnessRuntimeContext(TypedDict, total=False):
    thread_id: str
    run_id: str
    user_id: str | None
    graph_id: str
    node_name: str | None
    execution_cwd: str | None
    started_at: str
    config: dict[str, Any]
    state: dict[str, Any]
    layered_state: dict[str, Any]
    capabilities: dict[str, Any]


def context_from_runtime(
    runtime: Any,
    *,
    state: dict[str, Any],
    node_name: str | None,
    graph_id: str = "agent",
) -> HarnessRuntimeContext:
    config = getattr(runtime, "config", None)
    config_dict = dict(config) if isinstance(config, dict) else {}
    configurable = config_dict.get("configurable") if isinstance(config_dict.get("configurable"), dict) else {}
    metadata = config_dict.get("metadata") if isinstance(config_dict.get("metadata"), dict) else {}
    thread_id = (
        configurable.get("thread_id")
        or metadata.get("thread_id")
        or getattr(getattr(runtime, "execution_info", None), "thread_id", None)
        or "unknown-thread"
    )
    run_id = configurable.get("run_id") or metadata.get("run_id") or f"run_{uuid4().hex}"
    return {
        "thread_id": str(thread_id),
        "run_id": str(run_id),
        "user_id": str(metadata.get("user_id")) if metadata.get("user_id") else None,
        "graph_id": graph_id,
        "node_name": node_name,
        "execution_cwd": str(state.get("execution_cwd")) if state.get("execution_cwd") else None,
        "started_at": datetime.now(UTC).isoformat(),
        "config": config_dict,
        "state": state,
        "layered_state": {},
        "capabilities": {},
    }
```

- [ ] **Step 4：实现 Shadow Kernel**

创建 `backend/app/agent/harness/kernel.py`：

```python
from __future__ import annotations

from typing import Any

from app.agent.harness.context import HarnessRuntimeContext, context_from_runtime
from app.agent.harness.events import HarnessEventBuilder, summarize_value
from app.agent.harness.middleware import AgentMiddleware
from app.agent.harness.observability import BoundedHarnessEventSink
from app.agent.harness.planner import plan_middlewares
from app.agent.harness.projection import project_layered_state


class HarnessKernel:
    def __init__(
        self,
        *,
        event_sink: BoundedHarnessEventSink | None = None,
        middlewares: list[AgentMiddleware] | None = None,
        kernel_mode: str = "shadow",
    ) -> None:
        self.event_sink = event_sink or BoundedHarnessEventSink()
        self.middlewares = list(middlewares or [])
        self.kernel_mode = kernel_mode
        self._builders: dict[tuple[str, str], HarnessEventBuilder] = {}
        self._planned_names = [middleware.name for middleware in plan_middlewares(self.middlewares)]

    def context_from_runtime(
        self,
        runtime: Any,
        *,
        state: dict[str, Any],
        node_name: str | None,
    ) -> HarnessRuntimeContext:
        return context_from_runtime(runtime, state=state, node_name=node_name)

    def observe_run_start(self, ctx: HarnessRuntimeContext) -> None:
        self._emit(
            ctx,
            "middleware.plan.created",
            status="success",
            output_summary={"middleware_names": self._planned_names},
        )
        self._emit(
            ctx,
            "run.started",
            status="started",
            input_summary={"state": summarize_value(ctx.get("state", {}))},
        )

    def observe_run_end(
        self,
        ctx: HarnessRuntimeContext,
        *,
        result: Any | None = None,
        error: dict[str, Any] | None = None,
    ) -> None:
        self._emit(
            ctx,
            "run.failed" if error else "run.finished",
            status="error" if error else "success",
            output_summary={"result": summarize_value(result)},
            error=error,
        )

    def observe_model_call(
        self,
        ctx: HarnessRuntimeContext,
        *,
        request: Any,
        response: Any | None = None,
        error: dict[str, Any] | None = None,
    ) -> None:
        self._emit(
            ctx,
            "model.error" if error else "model.responded",
            status="error" if error else "success",
            input_summary={"request": summarize_value(request)},
            output_summary={"response": summarize_value(response)},
            error=error,
        )

    def observe_tool_call(
        self,
        ctx: HarnessRuntimeContext,
        *,
        tool_name: str,
        args: dict[str, Any],
        result: Any | None = None,
        error: dict[str, Any] | None = None,
    ) -> None:
        self._emit(
            ctx,
            "tool.error" if error else "tool.responded",
            status="error" if error else "success",
            input_summary={"tool_name": tool_name, "args": summarize_value(args)},
            output_summary={"result": summarize_value(result)},
            error=error,
        )

    def project_state(
        self,
        ctx: HarnessRuntimeContext,
        legacy_state: dict[str, Any],
    ) -> dict[str, Any]:
        events = self.event_sink.snapshot(ctx["thread_id"], ctx["run_id"])
        projection = project_layered_state(legacy_state, events=events, kernel_mode=self.kernel_mode)
        self._emit(
            ctx,
            "state.projected",
            status="success",
            output_summary={"namespaces": list(projection.keys())},
        )
        return projection

    def _emit(
        self,
        ctx: HarnessRuntimeContext,
        event_type: str,
        *,
        status: str,
        input_summary: dict[str, Any] | None = None,
        output_summary: dict[str, Any] | None = None,
        error: dict[str, Any] | None = None,
        recovery: dict[str, Any] | None = None,
        state_diff: dict[str, Any] | None = None,
    ) -> None:
        builder = self._builder(ctx)
        event = builder.build(
            event_type,
            node_name=ctx.get("node_name"),
            status=status,
            input_summary=input_summary,
            output_summary=output_summary,
            error=error,
            recovery=recovery,
            state_diff=state_diff,
        )
        self.event_sink.append(ctx["thread_id"], ctx["run_id"], event)

    def _builder(self, ctx: HarnessRuntimeContext) -> HarnessEventBuilder:
        key = (ctx["thread_id"], ctx["run_id"])
        if key not in self._builders:
            self._builders[key] = HarnessEventBuilder(
                thread_id=ctx["thread_id"],
                run_id=ctx["run_id"],
                graph_id=ctx["graph_id"],
                kernel_mode=self.kernel_mode,
            )
        return self._builders[key]
```

修改 `backend/app/agent/harness/__init__.py`：

```python
from app.agent.harness.events import HarnessEvent, HarnessEventBuilder
from app.agent.harness.kernel import HarnessKernel

__all__ = ["HarnessEvent", "HarnessEventBuilder", "HarnessKernel"]
```

- [ ] **Step 5：运行测试确认通过**

Run:

```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests\test_harness_kernel.py -q
```

Expected: PASS。

- [ ] **Step 6：提交**

```powershell
git add backend/app/agent/harness/context.py backend/app/agent/harness/kernel.py backend/app/agent/harness/__init__.py backend/tests/test_harness_kernel.py
git commit -m "feat: add shadow harness kernel"
```

## Task 7：把 Shadow Kernel 接入模型节点

**Files:**

- Modify: `backend/app/agent/nodes.py`
- Modify: `backend/app/agent/graph.py`
- Test: `backend/tests/test_harness_graph_shadow.py`

- [ ] **Step 1：写失败测试**

创建 `backend/tests/test_harness_graph_shadow.py`：

```python
from __future__ import annotations

import asyncio
from types import SimpleNamespace

from langchain_core.messages import HumanMessage

from app.agent import graph as agent_graph
from app.agent.harness.kernel import HarnessKernel
from app.agent.harness.observability import BoundedHarnessEventSink


def test_graph_shadow_kernel_projects_harness_state(monkeypatch):
    settings = SimpleNamespace(
        default_model="mock:assistant",
        model_policy={
            "default_model": "mock:assistant",
            "complex_model": "mock:assistant",
            "fallback_models": [],
            "complexity": {"input_chars_threshold": 120},
        },
        model_retry_policy={
            "max_retries": 0,
            "initial_delay": 0,
            "backoff_factor": 1,
            "max_delay": 0,
        },
        model_auto_fallback=False,
        context_policy={},
    )
    sink = BoundedHarnessEventSink()
    kernel = HarnessKernel(event_sink=sink)
    graph = agent_graph._build_graph([], settings=settings, harness_kernel=kernel)

    result = asyncio.run(
        graph.ainvoke(
            {"messages": [HumanMessage(content="你好")]},
            {"configurable": {"thread_id": "harness-thread", "run_id": "harness-run"}},
        )
    )

    assert result["harness"]["kernel_mode"] == "shadow"
    assert result["conversation"]["message_count"] >= 1
    assert result["ui"]["run_inspector"]["event_count"] >= 3
    event_types = [event["event_type"] for event in result["ui"]["run_inspector"]["events"]]
    assert "run.started" in event_types
    assert "model.responded" in event_types
    assert "state.projected" in event_types
```

- [ ] **Step 2：运行测试确认失败**

Run:

```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests\test_harness_graph_shadow.py -q
```

Expected: FAIL，`_build_graph()` 不接受 `harness_kernel` 或 result 没有 `harness`。

- [ ] **Step 3：扩展模型节点参数**

修改 `backend/app/agent/nodes.py`：

1. 在 imports 中加入：

```python
from app.agent.harness.errors import classify_exception
from app.agent.harness.kernel import HarnessKernel
```

2. 修改 `build_call_model_node` 签名：

```python
def build_call_model_node(
    tools: Sequence[BaseTool],
    settings: AppSettings,
    mcp_tool_provider: Any | None = None,
    harness_kernel: HarnessKernel | None = None,
):
```

3. 在 `call_model` 开头构造 ctx 并记录 run start：

```python
        harness_ctx = None
        if harness_kernel is not None:
            harness_ctx = harness_kernel.context_from_runtime(
                runtime,
                state=dict(state),
                node_name="agent",
            )
            harness_kernel.observe_run_start(harness_ctx)
```

4. 在模型成功后，返回 result 前追加：

```python
                    if harness_kernel is not None and harness_ctx is not None:
                        harness_kernel.observe_model_call(
                            harness_ctx,
                            request={"model": candidate.model_id, "tool_count": len(relevant_tools)},
                            response=response,
                        )
                        harness_kernel.observe_run_end(harness_ctx, result=result)
                        projection = harness_kernel.project_state(
                            harness_ctx,
                            {**dict(state), **result},
                        )
                        result.update(projection)
```

5. 在最终 `raise last_error` 前追加错误事件：

```python
        if harness_kernel is not None and harness_ctx is not None and last_error is not None:
            harness_error = classify_exception(
                last_error,
                source="model",
                operation="model.invoke",
                safe_to_repeat=True,
            )
            harness_kernel.observe_model_call(
                harness_ctx,
                request={"candidate_count": len(route.candidates)},
                error=harness_error,
            )
            harness_kernel.observe_run_end(harness_ctx, error=harness_error)
```

- [ ] **Step 4：扩展 graph wiring**

修改 `backend/app/agent/graph.py`：

1. imports 增加：

```python
from app.agent.harness.kernel import HarnessKernel
from app.agent.harness.observability import BoundedHarnessEventSink
```

2. 修改 `_build_graph` 参数：

```python
    harness_kernel: HarnessKernel | None = None,
```

3. 调用 `build_call_model_node` 时传入：

```python
        harness_kernel=harness_kernel,
```

4. 在 `make_graph()` 中构造一次 sink/kernel：

```python
                    harness_kernel = HarnessKernel(
                        event_sink=BoundedHarnessEventSink(),
                    )
```

5. `_build_graph(...)` 调用中传入 `harness_kernel=harness_kernel`。

- [ ] **Step 5：运行测试确认通过**

Run:

```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests\test_harness_graph_shadow.py backend\tests\test_langgraph_agent.py -q
```

Expected: PASS。

- [ ] **Step 6：提交**

```powershell
git add backend/app/agent/nodes.py backend/app/agent/graph.py backend/tests/test_harness_graph_shadow.py
git commit -m "feat: project harness state from model node"
```

## Task 8：把 Shadow Kernel 接入工具调用 hook

**Files:**

- Modify: `backend/app/agent/tools/hooks.py`
- Modify: `backend/app/agent/graph.py`
- Test: `backend/tests/test_harness_tool_hooks.py`

- [ ] **Step 1：写失败测试**

创建 `backend/tests/test_harness_tool_hooks.py`：

```python
from __future__ import annotations

import asyncio
from types import SimpleNamespace

from langchain_core.tools import tool
from langgraph.prebuilt.tool_node import ToolCallRequest

from app.agent.harness.kernel import HarnessKernel
from app.agent.harness.observability import BoundedHarnessEventSink
from app.agent.tools.hooks import ToolHookRegistry


@tool
def echo_tool(value: str) -> str:
    """Echo a value."""
    return value


def make_request():
    return ToolCallRequest(
        tool_call={"name": "echo_tool", "args": {"value": "hello"}, "id": "call-1", "type": "tool_call"},
        tool=echo_tool,
        state={"messages": []},
        runtime=SimpleNamespace(
            config={"configurable": {"thread_id": "thread-1", "run_id": "run-1"}}
        ),
    )


def test_tool_hook_registry_emits_harness_tool_event():
    sink = BoundedHarnessEventSink()
    kernel = HarnessKernel(event_sink=sink)
    hooks = ToolHookRegistry(harness_kernel=kernel)

    async def execute(request):
        return "hello"

    result = asyncio.run(hooks.awrap_tool_call(make_request(), execute))

    assert result == "hello"
    events = sink.snapshot("thread-1", "run-1")
    assert [event["event_type"] for event in events] == ["tool.responded"]
    assert events[0]["input_summary"]["tool_name"] == "echo_tool"
```

- [ ] **Step 2：运行测试确认失败**

Run:

```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests\test_harness_tool_hooks.py -q
```

Expected: FAIL，`ToolHookRegistry` 不接受 `harness_kernel`。

- [ ] **Step 3：修改 ToolHookRegistry**

修改 `backend/app/agent/tools/hooks.py`：

1. imports 增加：

```python
from app.agent.harness.errors import classify_exception
from app.agent.harness.kernel import HarnessKernel
```

2. 修改 `ToolHookRegistry.__init__`：

```python
        harness_kernel: HarnessKernel | None = None,
```

并保存：

```python
        self._harness_kernel = harness_kernel
```

3. 在 `awrap_tool_call` 创建 `context` 后创建 harness ctx：

```python
        harness_ctx = None
        if self._harness_kernel is not None:
            harness_ctx = self._harness_kernel.context_from_runtime(
                context.runtime,
                state=dict(context.state) if isinstance(context.state, Mapping) else {},
                node_name="tools",
            )
```

4. 在 `execute_with_post_hooks` 成功后、返回前追加：

```python
                if self._harness_kernel is not None and harness_ctx is not None:
                    self._harness_kernel.observe_tool_call(
                        harness_ctx,
                        tool_name=context.tool_name,
                        args=context.args,
                        result=output,
                    )
```

5. 在 `except Exception as exc:` 中追加：

```python
                if self._harness_kernel is not None and harness_ctx is not None:
                    harness_error = classify_exception(
                        exc,
                        source="tool",
                        operation="tool.invoke",
                        safe_to_repeat=False,
                    )
                    self._harness_kernel.observe_tool_call(
                        harness_ctx,
                        tool_name=context.tool_name,
                        args=context.args,
                        error=harness_error,
                    )
```

- [ ] **Step 4：从 graph 传入 kernel**

修改 `backend/app/agent/graph.py`：

1. 修改 `build_runtime_tool_hook_registry` 签名：

```python
    harness_kernel: HarnessKernel | None = None,
```

2. 构造 `ToolHookRegistry` 时传入：

```python
        harness_kernel=harness_kernel,
```

3. 在 `make_graph()` 调用 `build_runtime_tool_hook_registry(...)` 时传入同一个 `harness_kernel`。

- [ ] **Step 5：运行测试确认通过**

Run:

```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests\test_harness_tool_hooks.py backend\tests\test_tool_hooks.py -q
```

Expected: PASS。

- [ ] **Step 6：提交**

```powershell
git add backend/app/agent/tools/hooks.py backend/app/agent/graph.py backend/tests/test_harness_tool_hooks.py
git commit -m "feat: emit harness tool events from hooks"
```

## Task 9：实现通用 Extension Plugin API 抽象

**Files:**

- Create: `backend/app/agent/harness/extensions.py`
- Test: `backend/tests/test_harness_extensions.py`

- [ ] **Step 1：写失败测试**

创建 `backend/tests/test_harness_extensions.py`：

```python
from __future__ import annotations

from app.agent.harness.extensions import normalize_capability_descriptor


def test_normalize_capability_defaults_unknown_tool_to_external_high_risk():
    descriptor = normalize_capability_descriptor(
        {
            "type": "tool",
            "plugin_id": "design",
            "name": "create_beam",
            "description": "Create a beam",
        }
    )

    assert descriptor["canonical_name"] == "plugin__design__create_beam"
    assert descriptor["risk_level"] == "external"
    assert descriptor["requires_confirmation"] is True
    assert descriptor["enabled_by_default"] is False
    assert descriptor["idempotent"] is False


def test_normalize_capability_preserves_read_only_policy():
    descriptor = normalize_capability_descriptor(
        {
            "type": "tool",
            "plugin_id": "design",
            "name": "list_objects",
            "read_only": True,
            "risk_level": "read",
        }
    )

    assert descriptor["risk_level"] == "read"
    assert descriptor["requires_confirmation"] is False
    assert descriptor["read_only"] is True
```

- [ ] **Step 2：运行测试确认失败**

Run:

```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests\test_harness_extensions.py -q
```

Expected: FAIL，缺少 extensions。

- [ ] **Step 3：实现 Extension 类型和 normalization**

创建 `backend/app/agent/harness/extensions.py`：

```python
from __future__ import annotations

from typing import Any, Literal, Protocol, TypedDict


CapabilityType = Literal["tool", "resource", "prompt", "renderer"]
RiskLevel = Literal["read", "write", "destructive", "external"]


class CapabilityDescriptor(TypedDict):
    type: CapabilityType
    plugin_id: str
    name: str
    canonical_name: str
    description: str
    input_schema: dict[str, Any] | None
    output_schema: dict[str, Any] | None
    risk_level: RiskLevel
    requires_confirmation: bool
    enabled_by_default: bool
    read_only: bool
    idempotent: bool
    renderer_key: str | None
    policy_tags: list[str]


class ExtensionPlugin(Protocol):
    id: str
    manifest: dict[str, Any]

    async def discover(self) -> list[CapabilityDescriptor]: ...
    async def health(self) -> dict[str, Any]: ...
    async def start(self) -> dict[str, Any]: ...
    async def stop(self) -> dict[str, Any]: ...
    async def auth_status(self) -> dict[str, Any]: ...


def normalize_capability_descriptor(raw: dict[str, Any]) -> CapabilityDescriptor:
    plugin_id = str(raw["plugin_id"])
    name = str(raw["name"])
    capability_type = str(raw.get("type") or "tool")
    canonical_name = str(raw.get("canonical_name") or f"plugin__{plugin_id}__{name}")
    read_only = bool(raw.get("read_only", False))
    risk_level = str(raw.get("risk_level") or ("read" if read_only else "external"))
    requires_confirmation = bool(
        raw.get("requires_confirmation", False if risk_level == "read" else True)
    )
    return {
        "type": capability_type,  # type: ignore[typeddict-item]
        "plugin_id": plugin_id,
        "name": name,
        "canonical_name": canonical_name,
        "description": str(raw.get("description") or ""),
        "input_schema": raw.get("input_schema") if isinstance(raw.get("input_schema"), dict) else None,
        "output_schema": raw.get("output_schema") if isinstance(raw.get("output_schema"), dict) else None,
        "risk_level": risk_level,  # type: ignore[typeddict-item]
        "requires_confirmation": requires_confirmation,
        "enabled_by_default": bool(raw.get("enabled_by_default", False)),
        "read_only": read_only,
        "idempotent": bool(raw.get("idempotent", False)),
        "renderer_key": str(raw["renderer_key"]) if raw.get("renderer_key") else None,
        "policy_tags": [str(tag) for tag in raw.get("policy_tags") or []],
    }
```

- [ ] **Step 4：运行测试确认通过**

Run:

```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests\test_harness_extensions.py -q
```

Expected: PASS。

- [ ] **Step 5：提交**

```powershell
git add backend/app/agent/harness/extensions.py backend/tests/test_harness_extensions.py
git commit -m "feat: add harness extension capability types"
```

## Task 10：前端接入 Run Inspector v2 projection

**Files:**

- Modify: `src/features/chat/types.ts`
- Modify: `src/features/chat/ChatLayout.tsx`
- Modify: `src/features/chat/components/ConversationPane.tsx`
- Modify: `src/features/chat/components/RunEventsPanel.tsx`
- Modify: `src/features/chat/components/run-events-panel.css`
- Test: `src/test/run-events.test.tsx`

- [ ] **Step 1：写失败测试**

在 `src/test/run-events.test.tsx` 增加测试：

```tsx
it("shows harness run inspector v2 events from layered ui projection", async () => {
  streamMocks.stream.values = {
    messages: [],
    ui: {
      run_inspector: {
        event_count: 3,
        latest_status: "running",
        middleware_plan: ["state", "trace"],
        events: [
          {
            event_id: "hev_1",
            event_type: "run.started",
            sequence: 1,
            status: "started",
            metadata: { kernel_mode: "shadow" },
          },
          {
            event_id: "hev_2",
            event_type: "model.responded",
            sequence: 2,
            status: "success",
            metadata: { kernel_mode: "shadow" },
          },
          {
            event_id: "hev_3",
            event_type: "state.projected",
            sequence: 3,
            status: "success",
            metadata: { kernel_mode: "shadow" },
          },
        ],
      },
    },
  } as never;

  render(<ChatLayout />);

  const conversation = await screen.findByTestId("conversation-message-list");
  const inspector = within(conversation).getByTestId("harness-run-inspector");
  expect(within(inspector).getByText("Harness")).toBeInTheDocument();
  expect(within(inspector).getByText("shadow")).toBeInTheDocument();
  expect(within(inspector).getByText("state, trace")).toBeInTheDocument();
  expect(within(inspector).getByText("run.started")).toBeInTheDocument();
  expect(within(inspector).getByText("model.responded")).toBeInTheDocument();
  expect(within(inspector).getByText("state.projected")).toBeInTheDocument();
});
```

- [ ] **Step 2：运行测试确认失败**

Run:

```powershell
npm test -- src/test/run-events.test.tsx
```

Expected: FAIL，找不到 `harness-run-inspector`。

- [ ] **Step 3：扩展前端类型**

修改 `src/features/chat/types.ts`：

```ts
export type HarnessEvent = {
  event_id: string;
  event_type: string;
  sequence: number;
  status: string;
  middleware?: string | null;
  node_name?: string | null;
  duration_ms?: number | null;
  metadata?: Record<string, unknown>;
};

export type RunInspectorProjection = {
  event_count: number;
  latest_status: string;
  middleware_plan: string[];
  events: HarnessEvent[];
};
```

在 `AgentState` 中追加：

```ts
  ui?: {
    run_inspector?: RunInspectorProjection;
  };
```

- [ ] **Step 4：把 projection 从 ChatLayout 传入 ConversationPane**

修改 `src/features/chat/components/ConversationPane.tsx`：

1. type import 改为：

```ts
import type { InterruptView, RunInspectorProjection, ToolCallView } from "../types";
```

2. `ConversationPaneProps` 增加：

```ts
  runInspector?: RunInspectorProjection;
```

3. 函数参数解构增加：

```ts
  runInspector,
```

4. `<RunEventsPanel ... />` 增加：

```tsx
                runInspector={runInspector}
```

修改 `src/features/chat/ChatLayout.tsx`：

1. 在 `const teamProtocols = normalizeTeamProtocols(streamValues.team_protocols);` 后增加：

```ts
  const runInspector = streamValues.ui?.run_inspector;
```

2. `<ConversationPane ... />` 增加：

```tsx
          runInspector={runInspector}
```

- [ ] **Step 5：渲染 Run Inspector v2**

修改 `src/features/chat/components/RunEventsPanel.tsx`：

1. imports 增加：

```ts
import type { RunInspectorProjection } from "../types";
```

2. `RunEventsPanelProps` 增加：

```ts
  runInspector?: RunInspectorProjection;
```

3. 函数参数解构增加 `runInspector`。

4. `hasDetailedRunActivity` 和 `shouldRender` 增加：

```ts
    Boolean(runInspector?.event_count) ||
```

5. 在 `run-events-stack` 中追加：

```tsx
          {runInspector && runInspector.event_count > 0 ? (
            <section className="harness-run-inspector" data-testid="harness-run-inspector">
              <header className="agent-todo-header">
                <div>
                  <span>Harness</span>
                  <strong>{runInspector.latest_status}</strong>
                </div>
                <span className="status-badge is-muted">
                  {runInspector.events[0]?.metadata?.kernel_mode === "shadow" ? "shadow" : "active"}
                </span>
              </header>
              {runInspector.middleware_plan.length > 0 ? (
                <p className="harness-middleware-plan">
                  {runInspector.middleware_plan.join(", ")}
                </p>
              ) : null}
              <ol className="harness-event-list">
                {runInspector.events.slice(-8).map((event) => (
                  <li key={event.event_id}>
                    <span className="harness-event-sequence">{event.sequence}</span>
                    <span className="harness-event-type">{event.event_type}</span>
                    <span className={`status-badge is-${event.status}`}>{event.status}</span>
                  </li>
                ))}
              </ol>
            </section>
          ) : null}
```

- [ ] **Step 6：增加 CSS**

修改 `src/features/chat/components/run-events-panel.css`：

```css
.harness-run-inspector {
  border: 1px solid #dbe4ef;
  border-radius: 8px;
  padding: 10px;
  background: #fff;
}

.harness-middleware-plan {
  margin: 8px 0;
  color: #64748b;
  font-size: 12px;
  line-height: 1.4;
}

.harness-event-list {
  display: grid;
  gap: 6px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.harness-event-list li {
  display: grid;
  grid-template-columns: 32px minmax(0, 1fr) auto;
  align-items: center;
  gap: 8px;
  min-height: 28px;
}

.harness-event-sequence {
  color: #64748b;
  font-variant-numeric: tabular-nums;
  font-size: 12px;
}

.harness-event-type {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 12px;
}
```

- [ ] **Step 7：运行前端测试**

Run:

```powershell
npm test -- src/test/run-events.test.tsx
```

Expected: PASS。

- [ ] **Step 8：提交**

```powershell
git add src/features/chat/types.ts src/features/chat/ChatLayout.tsx src/features/chat/components/ConversationPane.tsx src/features/chat/components/RunEventsPanel.tsx src/features/chat/components/run-events-panel.css src/test/run-events.test.tsx
git commit -m "feat: show harness run inspector events"
```

## Task 11：增加 Harness Shadow baseline 集成测试

**Files:**

- Create: `backend/tests/test_harness_shadow_baseline.py`
- Modify: `docs/reference/evaluation-standard.md`

- [ ] **Step 1：写 baseline 测试**

创建 `backend/tests/test_harness_shadow_baseline.py`：

```python
from __future__ import annotations

import asyncio
from types import SimpleNamespace

from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.tools import tool

from app.agent import graph as agent_graph
from app.agent import nodes as agent_nodes
from app.agent.harness.kernel import HarnessKernel
from app.agent.harness.observability import BoundedHarnessEventSink


def settings():
    return SimpleNamespace(
        default_model="mock:assistant",
        model_policy={
            "default_model": "mock:assistant",
            "complex_model": "mock:assistant",
            "fallback_models": ["mock:assistant"],
            "complexity": {"input_chars_threshold": 120},
        },
        model_retry_policy={
            "max_retries": 0,
            "initial_delay": 0,
            "backoff_factor": 1,
            "max_delay": 0,
        },
        model_auto_fallback=False,
        context_policy={},
    )


@tool
def sample_read_tool(query: str) -> str:
    """Read-only sample tool."""
    return f"result:{query}"


def test_shadow_baseline_simple_answer():
    kernel = HarnessKernel(event_sink=BoundedHarnessEventSink())
    graph = agent_graph._build_graph([], settings=settings(), harness_kernel=kernel)

    result = asyncio.run(
        graph.ainvoke(
            {"messages": [HumanMessage(content="你好")]},
            {"configurable": {"thread_id": "baseline-simple", "run_id": "run-simple"}},
        )
    )

    assert result["messages"][-1].content
    assert result["ui"]["run_inspector"]["event_count"] >= 3
    assert result["harness"]["kernel_mode"] == "shadow"


def test_shadow_baseline_model_error_records_failed_event(monkeypatch):
    class FailingRunnable:
        async def ainvoke(self, messages):
            raise TimeoutError("provider timeout")

    monkeypatch.setattr(agent_nodes, "bind_tools", lambda model, tools: FailingRunnable())
    kernel = HarnessKernel(event_sink=BoundedHarnessEventSink())
    graph = agent_graph._build_graph([], settings=settings(), harness_kernel=kernel)

    try:
        asyncio.run(
            graph.ainvoke(
                {"messages": [HumanMessage(content="fail model")]},
                {"configurable": {"thread_id": "baseline-error", "run_id": "run-error"}},
            )
        )
    except TimeoutError:
        pass

    events = kernel.event_sink.snapshot("baseline-error", "run-error")
    assert "model.error" in [event["event_type"] for event in events]
    assert "run.failed" in [event["event_type"] for event in events]
```

- [ ] **Step 2：运行测试**

Run:

```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests\test_harness_shadow_baseline.py -q
```

Expected: PASS。

- [ ] **Step 3：更新评测标准**

修改 `docs/reference/evaluation-standard.md`，在 “Failure Cases” 后新增：

```markdown
7. Harness Shadow Mode 路径

- 普通对话必须产生 `run.started`、`model.responded`、`state.projected`、`run.finished`。
- 模型错误必须产生 `model.error` 和 `run.failed`。
- 工具调用必须产生 `tool.responded` 或 `tool.error`。
- `ui.run_inspector.event_count` 必须大于 0。
- Shadow Mode 不得改变 legacy `messages` 的最终回答。
```

在指标定义中新增：

```markdown
- Harness event completeness：包含 run/model/tool/state 必需事件的 run 数 / 总 run 数。
- Harness state projection match rate：分层 state projection 可从 legacy state 解释的字段数 / 已投影字段数。
```

- [ ] **Step 4：提交**

```powershell
git add backend/tests/test_harness_shadow_baseline.py docs/reference/evaluation-standard.md
git commit -m "test: add harness shadow baseline"
```

## Task 12：更新 AI 策略文档

**Files:**

- Modify: `docs/reference/ai-strategy.md`

- [ ] **Step 1：更新当前运行形态**

在 `docs/reference/ai-strategy.md` 的 “当前运行形态” 中补充：

```markdown
- Harness Kernel：OpenDesign 自研 `StateGraph` Harness Kernel，第一阶段以 Shadow Mode 记录标准 `HarnessEvent` 并生成分层 state projection。
- Harness Event：`run/model/tool/state/extension/interrupt` 事件作为 Run Inspector v2、eval 和后续 observability adapter 的统一事实来源。
- 分层 State：新增 `conversation/runtime/harness/model/tools/extensions/planning/memory/context/knowledge/tasks/ui` 命名空间；legacy 顶层字段保留兼容。
```

- [ ] **Step 2：新增 Harness 治理章节**

在工具治理章节之后新增：

```markdown
### Harness Kernel

OpenDesign 保留显式 LangGraph `StateGraph`，但把 agent loop 生命周期标准化为 Harness Kernel。

第一阶段 Kernel 使用 Shadow Mode：

- 不改变现有模型调用和工具执行。
- 记录 `HarnessEvent`。
- 生成分层 state projection。
- 将 `ui.run_inspector` 提供给前端运行状态面板。
- 通过 eval baseline 判断何时进入后续接管阶段。

后续接管顺序为：事件和状态投影、prompt/tool selection、model/tool lifecycle、error recovery/interrupt、legacy cleanup。
```

- [ ] **Step 3：提交**

```powershell
git add docs/reference/ai-strategy.md
git commit -m "docs: document harness kernel runtime strategy"
```

## Task 13：全量验证

**Files:**

- 本任务只运行验证命令；发现本计划引入的失败时，在对应前序任务文件中修复。

- [ ] **Step 1：运行后端 Harness 测试**

Run:

```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests\test_harness_events.py backend\tests\test_harness_errors.py backend\tests\test_harness_planner.py backend\tests\test_harness_projection.py backend\tests\test_harness_observability.py backend\tests\test_harness_kernel.py backend\tests\test_harness_graph_shadow.py backend\tests\test_harness_tool_hooks.py backend\tests\test_harness_extensions.py backend\tests\test_harness_shadow_baseline.py -q
```

Expected: PASS。

- [ ] **Step 2：运行现有关键后端回归**

Run:

```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests\test_langgraph_agent.py backend\tests\test_model_recovery.py backend\tests\test_tool_hooks.py backend\tests\test_tool_policy.py backend\tests\test_mcp_runtime_langgraph.py backend\tests\test_event_streaming.py -q
```

Expected: PASS。若失败，修复本计划引入的回归；不要修复无关 RFEM/MCP 专项失败。

- [ ] **Step 3：运行前端 Run Events 测试**

Run:

```powershell
npm test -- src/test/run-events.test.tsx
```

Expected: PASS。

- [ ] **Step 4：运行类型和构建检查**

Run:

```powershell
npm run build
backend\.venv\Scripts\langgraph.exe validate --config langgraph.json
```

Expected: PASS。

- [ ] **Step 5：检查工作区只包含计划内文件**

Run:

```powershell
git status --short
```

Expected: 只出现本计划涉及的 harness、agent integration、Run Inspector、测试和文档文件。若存在用户已有的无关改动，不要回滚。

## Task 14：完成分支收尾

**Files:**

- 本任务只做收尾确认，不修改源代码。

- [ ] **Step 1：生成最终变更摘要**

记录：

```text
- 新增 Harness Kernel Shadow Mode。
- 新增 HarnessEvent / HarnessError / middleware planner / layered state projection。
- 模型节点和工具 hook 开始发出 shadow harness events。
- 前端 Run Inspector v2 可读取 `ui.run_inspector`。
- 新增 harness shadow baseline 测试。
```

- [ ] **Step 2：确认未完成阶段**

明确后续 phase：

```text
- Phase 3：Kernel 接管 prompt/tool selection。
- Phase 4：Kernel 接管 model/tool lifecycle。
- Phase 5：Kernel 接管 recovery/interrupt authority。
- Phase 6：legacy cleanup。
```

- [ ] **Step 3：最终提交**

如前面每个 task 已单独提交，此步骤只做状态确认：

```powershell
git status --short
```

Expected: 没有本计划未提交文件；允许存在开始前已经存在的用户无关修改。

## 自检清单

- 本计划保留 LangGraph `StateGraph`，没有迁移到 `create_agent()`。
- 本计划只实现 Shadow Mode 和事件/状态投影权威，不接管模型/工具执行。
- 本计划没有安排 RFEM 专项修改。
- 本计划所有新增 capability 都放在通用 Harness 或 Extension 抽象中。
- 本计划覆盖后端核心、前端 Run Inspector、eval baseline 和文档。
- 本计划每个实现任务都有失败测试、实现步骤、验证命令和提交命令。
