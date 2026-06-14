# 模型选择器 Implementation Plan

> Status note (2026-06-14): This file is a historical Superpowers plan/spec and is not the current implementation reference. Current runtime facts live in `docs/architecture/*`, `docs/reference/*`, and `docs/decisions/20260611-022-deep-agents-clean-core.md`.

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 把 Header 中静态的 `OpenDesign Agent` 替换为真实可用的 OpenAI / DeepSeek 模型选择器，并把选择持久化到 LangGraph thread state。

**Architecture:** 后端新增模型 registry、模型列表 API、模型选择持久化 API，并让 agent 调用路径读取 `model_selection` 生成 `selected_model` 和 `model_trace`。前端通过 `fetchModelCatalog()` 获取可用模型，用 Header 命令面板展示选择器，选择变化立即保存到当前 thread，同时在 `stream.submit` payload 中带上当前选择作为运行时保护。

**Tech Stack:** Python 3.11、FastAPI、LangGraph、langgraph-sdk、React 18、TypeScript、`@langchain/react`、Vitest、pytest。

---

## 实施前约束

- 工作区已有多处未提交改动；执行本计划时只 stage 本任务涉及文件。
- 不引入 AI Elements 包，也不复制它的组件代码。
- 文档和 UI 文案以中文为主；代码标识保持英文。
- 当前实际模型调用路径在 `backend/app/agent/nodes.py` + `backend/app/agent/runtime/modeling.py`，不能只修改 `backend/app/runtime/model_factory.py`。
- 本地 `langgraph_sdk` 已确认 `client.threads.update_state(thread_id, values, as_node=...)` 可用。

## 文件结构

### 后端新增

- `backend/app/runtime/model_registry.py`：默认 catalog、环境覆盖、可用 provider 过滤、selection 校验。
- `backend/app/api/routers/models.py`：`GET /api/models`。
- `backend/app/api/routers/thread_model_selection.py`：`POST /api/threads/{thread_id}/model-selection`。
- `backend/tests/test_model_registry.py`：registry、selection、候选模型测试。
- `backend/tests/test_model_selection_api.py`：辅助 API 测试。

### 后端修改

- `backend/app/api/app.py`：挂载新 router。
- `backend/app/api/deps.py`：增加 LangGraph SDK client factory。
- `backend/app/api/schemas.py`：增加模型选择相关 Pydantic schema。
- `backend/app/agent/state.py`：增加 `model_selection`、`selected_model`、`model_trace`。
- `backend/app/agent/runtime/modeling.py`：增加 model selection route，并保留旧函数兼容测试。
- `backend/app/agent/nodes.py`：在调用模型时记录实际模型和 fallback trace。
- `backend/tests/test_model_factory.py`：补充兼容或替换候选模型断言。
- `backend/tests/test_langgraph_agent.py`：补充 state 输出断言。

### 前端新增

- `src/features/chat/components/model-selector/modelSelectorTypes.ts`：模型 catalog 和 selection 类型。
- `src/features/chat/components/model-selector/ModelSelector.tsx`：选择器容器。
- `src/features/chat/components/model-selector/ModelSelectorTrigger.tsx`：Header pill。
- `src/features/chat/components/model-selector/ModelSelectorDialog.tsx`：命令面板。
- `src/features/chat/components/model-selector/model-selector.css`：选择器样式。

### 前端修改

- `src/features/admin/api.ts`：增加 `fetchModelCatalog()`、`saveThreadModelSelection()`。
- `src/features/chat/types.ts`：扩展 `AgentState`。
- `src/features/chat/ChatLayout.tsx`：加载 catalog、恢复 selection、提交 payload、持久化 selection、禁发。
- `src/features/chat/components/ChatShell.tsx`：把静态 pill 替换成 `modelSelector` slot。
- `src/features/chat/components/Composer.tsx`：增加外部禁发原因。
- `src/features/chat/components/composer.css`：必要的 disabled 样式微调。
- `src/features/chat/chat.css`：移除或复用旧 `.assistant-selector-pill`，添加 Header slot 对齐。
- `src/test/chat-harness.tsx`：mock `/api/models` 和 `/api/threads/thread-a/model-selection`。
- `src/test/chat-layout.test.tsx`：替换旧静态 pill 测试，新增选择器行为测试。

---

## Task 1: 后端模型 Registry 与 `/api/models`

**Files:**
- Create: `backend/app/runtime/model_registry.py`
- Create: `backend/app/api/routers/models.py`
- Create: `backend/tests/test_model_registry.py`
- Modify: `backend/app/api/app.py`
- Modify: `backend/app/api/schemas.py`
- Modify: `backend/tests/test_admin_api.py`

- [ ] **Step 1: 写 registry 失败测试**

在 `backend/tests/test_model_registry.py` 新增：

```python
from __future__ import annotations

import json

from app.runtime.model_registry import (
    available_model_catalog,
    is_model_available,
    normalize_model_selection,
)


def test_available_model_catalog_only_returns_providers_with_keys(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    monkeypatch.delenv("MODEL_CATALOG_JSON", raising=False)

    catalog = available_model_catalog()

    assert [provider["id"] for provider in catalog["providers"]] == ["openai"]
    assert [model["id"] for model in catalog["providers"][0]["models"]] == [
        "openai:gpt-5.5",
        "openai:gpt-5.4-mini",
        "openai:gpt-5.4-nano",
    ]
    assert catalog["defaultSelection"] == {"mode": "auto"}


def test_available_model_catalog_returns_empty_without_provider_keys(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    monkeypatch.delenv("MODEL_CATALOG_JSON", raising=False)

    catalog = available_model_catalog()

    assert catalog == {
        "defaultSelection": None,
        "providers": [],
        "emptyReason": "missing_provider_credentials",
    }


def test_model_catalog_json_can_update_and_disable_models(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    monkeypatch.setenv(
        "MODEL_CATALOG_JSON",
        json.dumps(
            {
                "models": [
                    {
                        "id": "openai:gpt-5.4-mini",
                        "displayName": "GPT-5.4 Mini 自定义",
                        "tags": ["快速", "项目默认"],
                    }
                ],
                "disabled_model_ids": ["openai:gpt-5.4-nano"],
            }
        ),
    )

    catalog = available_model_catalog()
    models = catalog["providers"][0]["models"]

    assert [model["id"] for model in models] == [
        "openai:gpt-5.5",
        "openai:gpt-5.4-mini",
    ]
    assert models[1]["displayName"] == "GPT-5.4 Mini 自定义"
    assert models[1]["tags"] == ["快速", "项目默认"]


def test_model_selection_normalization_and_availability(monkeypatch):
    monkeypatch.setenv("DEEPSEEK_API_KEY", "ds-test")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)

    assert normalize_model_selection(None) == {"mode": "auto"}
    assert normalize_model_selection({"mode": "manual", "model_id": " deepseek:deepseek-v4-pro "}) == {
        "mode": "manual",
        "model_id": "deepseek:deepseek-v4-pro",
    }
    assert is_model_available("deepseek:deepseek-v4-pro")
    assert not is_model_available("openai:gpt-5.5")
```

- [ ] **Step 2: 运行测试，确认失败**

Run:

```powershell
backend\.venv\Scripts\python.exe -m pytest backend/tests/test_model_registry.py -q
```

Expected: FAIL，错误包含 `ModuleNotFoundError: No module named 'app.runtime.model_registry'`。

- [ ] **Step 3: 实现 `model_registry.py`**

创建 `backend/app/runtime/model_registry.py`，核心代码按下面结构实现：

```python
from __future__ import annotations

import json
import os
from copy import deepcopy
from typing import Any

PROVIDER_KEY_ENV = {
    "openai": "OPENAI_API_KEY",
    "deepseek": "DEEPSEEK_API_KEY",
}

PROVIDER_NAMES = {
    "openai": "OpenAI",
    "deepseek": "DeepSeek",
}

DEFAULT_MODEL_CATALOG: list[dict[str, Any]] = [
    {
        "id": "openai:gpt-5.5",
        "provider": "openai",
        "model": "gpt-5.5",
        "displayName": "GPT-5.5",
        "tags": ["默认", "推理", "编码", "长上下文"],
        "defaultFor": ["auto-complex"],
    },
    {
        "id": "openai:gpt-5.4-mini",
        "provider": "openai",
        "model": "gpt-5.4-mini",
        "displayName": "GPT-5.4 Mini",
        "tags": ["快速", "均衡"],
        "defaultFor": ["auto-default"],
    },
    {
        "id": "openai:gpt-5.4-nano",
        "provider": "openai",
        "model": "gpt-5.4-nano",
        "displayName": "GPT-5.4 Nano",
        "tags": ["低成本", "快速"],
        "defaultFor": [],
    },
    {
        "id": "deepseek:deepseek-v4-pro",
        "provider": "deepseek",
        "model": "deepseek-v4-pro",
        "displayName": "DeepSeek V4 Pro",
        "tags": ["推理", "编码"],
        "defaultFor": ["auto-complex"],
    },
    {
        "id": "deepseek:deepseek-v4-flash",
        "provider": "deepseek",
        "model": "deepseek-v4-flash",
        "displayName": "DeepSeek V4 Flash",
        "tags": ["快速", "低成本"],
        "defaultFor": ["auto-default"],
    },
]


def _load_catalog_override() -> dict[str, Any]:
    raw = os.getenv("MODEL_CATALOG_JSON", "").strip()
    if not raw:
        return {}
    parsed = json.loads(raw)
    if not isinstance(parsed, dict):
        raise RuntimeError("MODEL_CATALOG_JSON 必须是 JSON 对象")
    return parsed


def _catalog_models() -> list[dict[str, Any]]:
    models = {item["id"]: deepcopy(item) for item in DEFAULT_MODEL_CATALOG}
    override = _load_catalog_override()
    for item in override.get("models", []):
        if not isinstance(item, dict):
            raise RuntimeError("MODEL_CATALOG_JSON.models 必须是对象数组")
        model_id = str(item.get("id") or "").strip()
        if not model_id:
            raise RuntimeError("MODEL_CATALOG_JSON.models[].id 不能为空")
        base = models.get(model_id, {})
        provider, model_name = model_id.split(":", 1)
        models[model_id] = {
            "id": model_id,
            "provider": str(item.get("provider") or base.get("provider") or provider),
            "model": str(item.get("model") or base.get("model") or model_name),
            "displayName": str(item.get("displayName") or base.get("displayName") or model_name),
            "tags": list(item.get("tags") or base.get("tags") or []),
            "defaultFor": list(item.get("defaultFor") or base.get("defaultFor") or []),
        }
    disabled = {str(item).strip() for item in override.get("disabled_model_ids", [])}
    return [model for model_id, model in models.items() if model_id not in disabled]


def is_provider_available(provider: str) -> bool:
    key_name = PROVIDER_KEY_ENV.get(provider)
    return bool(key_name and os.getenv(key_name, "").strip())


def is_model_available(model_id: str) -> bool:
    for provider in available_model_catalog()["providers"]:
        if any(model["id"] == model_id for model in provider["models"]):
            return True
    return False


def available_model_catalog() -> dict[str, Any]:
    grouped: dict[str, list[dict[str, Any]]] = {}
    for model in _catalog_models():
        provider = str(model["provider"])
        if not is_provider_available(provider):
            continue
        grouped.setdefault(provider, []).append(model)
    providers = [
        {"id": provider, "name": PROVIDER_NAMES.get(provider, provider), "models": models}
        for provider, models in grouped.items()
    ]
    if not providers:
        return {
            "defaultSelection": None,
            "providers": [],
            "emptyReason": "missing_provider_credentials",
        }
    return {"defaultSelection": {"mode": "auto"}, "providers": providers}


def normalize_model_selection(value: Any) -> dict[str, str]:
    if not isinstance(value, dict):
        return {"mode": "auto"}
    mode = str(value.get("mode") or "auto").strip().lower()
    if mode != "manual":
        return {"mode": "auto"}
    model_id = str(value.get("model_id") or "").strip()
    if not model_id:
        return {"mode": "auto"}
    return {"mode": "manual", "model_id": model_id}
```

- [ ] **Step 4: 实现 API schema 和 router**

在 `backend/app/api/schemas.py` 增加：

```python
from typing import Literal


class ModelSelectionRequest(BaseModel):
    mode: Literal["auto", "manual"] = "auto"
    model_id: str | None = None
```

创建 `backend/app/api/routers/models.py`：

```python
from __future__ import annotations

from fastapi import APIRouter

from app.runtime.model_registry import available_model_catalog

router = APIRouter()


@router.get("/api/models")
async def get_models():
    return available_model_catalog()
```

在 `backend/app/api/app.py` 挂载：

```python
from app.api.routers import models

app.include_router(models.router)
```

- [ ] **Step 5: 写 API smoke 测试**

在 `backend/tests/test_admin_api.py` 增加：

```python
def test_models_router_returns_only_available_models(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    client = TestClient(app)

    response = client.get("/api/models")

    assert response.status_code == 200
    assert response.json()["providers"][0]["id"] == "openai"
    assert response.json()["providers"][0]["models"][0]["id"] == "openai:gpt-5.5"
```

- [ ] **Step 6: 运行后端 registry/API 测试**

Run:

```powershell
backend\.venv\Scripts\python.exe -m pytest backend/tests/test_model_registry.py backend/tests/test_admin_api.py::test_models_router_returns_only_available_models -q
```

Expected: PASS。

- [ ] **Step 7: 提交后端 catalog/API**

Run:

```powershell
git add backend/app/runtime/model_registry.py backend/app/api/routers/models.py backend/app/api/app.py backend/app/api/schemas.py backend/tests/test_model_registry.py backend/tests/test_admin_api.py
git commit -m "feat: expose available model catalog"
```

Expected: commit 只包含本任务文件。

---

## Task 2: 后端模型选择路由、State 与 Trace

**Files:**
- Modify: `backend/app/agent/state.py`
- Modify: `backend/app/agent/runtime/modeling.py`
- Modify: `backend/app/agent/nodes.py`
- Modify: `backend/tests/test_model_factory.py`
- Modify: `backend/tests/test_langgraph_agent.py`

- [ ] **Step 1: 写模型 route 失败测试**

在 `backend/tests/test_model_factory.py` 增加：

```python
from types import SimpleNamespace

from app.agent.runtime.modeling import candidate_model_route


def test_candidate_model_route_uses_manual_selection_without_complex_upgrade(monkeypatch):
    monkeypatch.setenv("DEEPSEEK_API_KEY", "ds-test")
    settings = SimpleNamespace(
        model_policy={
            "default_model": "openai:gpt-5.4-mini",
            "complex_model": "openai:gpt-5.5",
            "fallback_models": ["deepseek:deepseek-v4-flash"],
            "complexity": {"input_chars_threshold": 10},
        },
        model_auto_fallback=True,
    )

    route = candidate_model_route(
        messages=[_FakeMessage("x" * 100)],
        settings=settings,
        model_selection={"mode": "manual", "model_id": "deepseek:deepseek-v4-pro"},
    )

    assert route.selection == {"mode": "manual", "model_id": "deepseek:deepseek-v4-pro"}
    assert [candidate.model_id for candidate in route.candidates] == [
        "deepseek:deepseek-v4-pro",
        "deepseek:deepseek-v4-flash",
    ]
    assert route.candidates[0].reason == "manual"


def test_candidate_model_route_falls_back_to_auto_when_manual_model_is_unavailable(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    settings = SimpleNamespace(
        model_policy={
            "default_model": "openai:gpt-5.4-mini",
            "complex_model": "openai:gpt-5.5",
            "fallback_models": [],
            "complexity": {"input_chars_threshold": 999},
        },
        model_auto_fallback=False,
    )

    route = candidate_model_route(
        messages=[_FakeMessage("short")],
        settings=settings,
        model_selection={"mode": "manual", "model_id": "deepseek:deepseek-v4-pro"},
    )

    assert route.selection == {"mode": "auto"}
    assert route.candidates[0].model_id == "openai:gpt-5.4-mini"
    assert route.candidates[0].reason == "auto-default"


def test_candidate_model_route_keeps_auto_complex_selection():
    settings = SimpleNamespace(
        model_policy={
            "default_model": "openai:gpt-5.4-mini",
            "complex_model": "openai:gpt-5.5",
            "fallback_models": [],
            "complexity": {"input_chars_threshold": 10},
        },
        model_auto_fallback=False,
    )

    route = candidate_model_route(
        messages=[_FakeMessage("x" * 100)],
        settings=settings,
        model_selection={"mode": "auto"},
    )

    assert route.selection == {"mode": "auto"}
    assert route.candidates[0].model_id == "openai:gpt-5.5"
    assert route.candidates[0].reason == "auto-complex"
```

- [ ] **Step 2: 运行测试，确认失败**

Run:

```powershell
backend\.venv\Scripts\python.exe -m pytest backend/tests/test_model_factory.py::test_candidate_model_route_uses_manual_selection_without_complex_upgrade backend/tests/test_model_factory.py::test_candidate_model_route_falls_back_to_auto_when_manual_model_is_unavailable backend/tests/test_model_factory.py::test_candidate_model_route_keeps_auto_complex_selection -q
```

Expected: FAIL，错误包含 `cannot import name 'candidate_model_route'`。

- [ ] **Step 3: 扩展 `modeling.py`**

在 `backend/app/agent/runtime/modeling.py` 增加：

```python
from dataclasses import dataclass

from app.runtime.model_registry import is_model_available, normalize_model_selection


@dataclass(frozen=True, slots=True)
class ModelCandidate:
    model_id: str
    reason: str


@dataclass(frozen=True, slots=True)
class ModelRoute:
    selection: dict[str, str]
    requested_model_id: str
    candidates: list[ModelCandidate]


def _auto_reason(selected: str, settings: AppSettings) -> str:
    complex_model = str(settings.model_policy.get("complex_model") or "").strip()
    return "auto-complex" if selected == complex_model else "auto-default"


def candidate_model_route(
    messages: Sequence[AnyMessage],
    settings: AppSettings,
    model_selection: Any = None,
) -> ModelRoute:
    selection = normalize_model_selection(model_selection)
    if selection["mode"] == "manual" and is_model_available(selection["model_id"]):
        selected = selection["model_id"]
        first = ModelCandidate(model_id=selected, reason="manual")
    else:
        selection = {"mode": "auto"}
        selected = select_model_for_messages(messages=messages, model_policy=settings.model_policy)
        first = ModelCandidate(model_id=selected, reason=_auto_reason(selected, settings))

    candidates = [first]
    if settings.model_auto_fallback:
        for item in settings.model_policy.get("fallback_models", []):
            model_name = str(item).strip()
            if model_name and model_name not in [candidate.model_id for candidate in candidates]:
                candidates.append(ModelCandidate(model_id=model_name, reason="fallback"))

    return ModelRoute(
        selection=selection,
        requested_model_id=selected,
        candidates=candidates,
    )
```

保留现有 `candidate_model_names()`，改为调用新 route：

```python
def candidate_model_names(messages: Sequence[AnyMessage], settings: AppSettings) -> list[str]:
    route = candidate_model_route(messages, settings)
    return [candidate.model_id for candidate in route.candidates]
```

- [ ] **Step 4: 扩展 AgentState**

在 `backend/app/agent/state.py` 的 `AgentState` 增加：

```python
    model_selection: dict
    selected_model: dict
    model_trace: list[dict]
```

- [ ] **Step 5: 写 graph trace 失败测试**

在 `backend/tests/test_langgraph_agent.py` 增加：

```python
def test_agent_state_records_manual_selected_model(monkeypatch):
    captured_model_names: list[str] = []

    class CapturingRunnable:
        async def ainvoke(self, messages):
            return AIMessage(content="manual answer")

    def fake_build_model(model_name, settings, *, output_token_limit=None):
        captured_model_names.append(model_name)
        return object()

    def fake_bind_tools(model, tools):
        return CapturingRunnable()

    settings = SimpleNamespace(
        default_model="mock:assistant",
        model_policy={
            "default_model": "openai:gpt-5.4-mini",
            "complex_model": "openai:gpt-5.5",
            "fallback_models": [],
            "complexity": {"input_chars_threshold": 10},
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

    monkeypatch.setattr(agent_nodes, "build_model", fake_build_model)
    monkeypatch.setattr(agent_nodes, "bind_tools", fake_bind_tools)
    graph = agent_graph._build_graph([], settings=settings)

    result = asyncio.run(
        graph.ainvoke(
            {
                "messages": [HumanMessage(content="需要强模型")],
                "model_selection": {
                    "mode": "manual",
                    "model_id": "deepseek:deepseek-v4-pro",
                },
            },
            {"configurable": {"thread_id": "manual-model-thread"}},
        )
    )

    assert captured_model_names == ["deepseek:deepseek-v4-pro"]
    assert result["model_selection"] == {
        "mode": "manual",
        "model_id": "deepseek:deepseek-v4-pro",
    }
    assert result["selected_model"] == {
        "provider": "deepseek",
        "model": "deepseek-v4-pro",
        "model_id": "deepseek:deepseek-v4-pro",
        "reason": "manual",
    }
    assert result["model_trace"] == [
        {
            "requested": "deepseek:deepseek-v4-pro",
            "resolved": "deepseek:deepseek-v4-pro",
            "status": "success",
        }
    ]
```

- [ ] **Step 6: 运行 graph trace 测试，确认失败**

Run:

```powershell
backend\.venv\Scripts\python.exe -m pytest backend/tests/test_langgraph_agent.py::test_agent_state_records_manual_selected_model -q
```

Expected: FAIL，断言找不到 `selected_model` 或模型仍走 auto。

- [ ] **Step 7: 修改 `nodes.py` 写入 selected_model/model_trace**

在 `backend/app/agent/nodes.py` 中导入：

```python
from app.agent.runtime.modeling import candidate_model_route
```

在文件中新增一个不校验 provider 白名单的拆分 helper，避免 `mock:assistant` 这类测试模型被 `parse_model_identifier()` 拒绝：

```python
def _model_provider_parts(model_name: str) -> tuple[str, str]:
    if ":" not in model_name:
        return "default", model_name
    provider, bare_model_name = model_name.split(":", 1)
    return provider or "default", bare_model_name
```

在 `call_model()` 中把：

```python
for model_name in candidate_model_names(compacted_state_messages, settings):
```

替换为：

```python
route = candidate_model_route(
    compacted_state_messages,
    settings,
    state.get("model_selection"),
)
model_trace: list[dict[str, Any]] = []

for candidate in route.candidates:
    model_name = candidate.model_id
```

成功返回前加入：

```python
provider, bare_model_name = _model_provider_parts(model_name)
trace_status = "fallback" if candidate.reason == "fallback" else "success"
model_trace.append(
    {
        "requested": route.requested_model_id,
        "resolved": model_name,
        "status": trace_status,
    }
)
return {
    "messages": [response],
    "todo_rounds_since_update": todo_rounds_since_update,
    "model_selection": route.selection,
    "selected_model": {
        "provider": provider,
        "model": bare_model_name,
        "model_id": model_name,
        "reason": candidate.reason,
    },
    "model_trace": model_trace,
}
```

普通异常分支设置 `last_error = exc` 前追加：

```python
model_trace.append(
    {
        "requested": route.requested_model_id,
        "resolved": model_name,
        "status": "error",
        "error": str(exc),
    }
)
```

上下文长度 reactive compaction 分支不追加 trace，因为它仍在同一个候选模型内重试输入压缩。

- [ ] **Step 8: 运行后端模型路由测试**

Run:

```powershell
backend\.venv\Scripts\python.exe -m pytest backend/tests/test_model_factory.py backend/tests/test_langgraph_agent.py::test_agent_state_records_manual_selected_model -q
```

Expected: PASS。

- [ ] **Step 9: 提交模型 route/state/trace**

Run:

```powershell
git add backend/app/agent/state.py backend/app/agent/runtime/modeling.py backend/app/agent/nodes.py backend/tests/test_model_factory.py backend/tests/test_langgraph_agent.py
git commit -m "feat: route agent runs by model selection"
```

Expected: commit 只包含本任务文件。

---

## Task 3: 模型选择持久化 API

**Files:**
- Create: `backend/app/api/routers/thread_model_selection.py`
- Create: `backend/tests/test_model_selection_api.py`
- Modify: `backend/app/api/app.py`
- Modify: `backend/app/api/deps.py`
- Modify: `backend/app/api/schemas.py`

- [ ] **Step 1: 写持久化 API 失败测试**

创建 `backend/tests/test_model_selection_api.py`：

```python
from __future__ import annotations

from fastapi.testclient import TestClient

from backend.main import app

import app.api.deps as api_deps


class FakeThreadsClient:
    def __init__(self) -> None:
        self.calls: list[tuple[str, dict, str | None]] = []

    async def update_state(self, thread_id: str, values: dict, *, as_node: str | None = None):
        self.calls.append((thread_id, values, as_node))
        return {"checkpoint": {"thread_id": thread_id}}


class FakeLangGraphClient:
    def __init__(self) -> None:
        self.threads = FakeThreadsClient()


def test_save_thread_model_selection_updates_langgraph_state(monkeypatch):
    fake_client = FakeLangGraphClient()
    monkeypatch.setenv("DEEPSEEK_API_KEY", "ds-test")
    monkeypatch.setattr(api_deps, "langgraph_client", lambda: fake_client)
    client = TestClient(app)

    response = client.post(
        "/api/threads/thread-a/model-selection",
        json={"mode": "manual", "model_id": "deepseek:deepseek-v4-pro"},
    )

    assert response.status_code == 200
    assert response.json() == {
        "thread_id": "thread-a",
        "model_selection": {
            "mode": "manual",
            "model_id": "deepseek:deepseek-v4-pro",
        },
    }
    assert fake_client.threads.calls == [
        (
            "thread-a",
            {
                "model_selection": {
                    "mode": "manual",
                    "model_id": "deepseek:deepseek-v4-pro",
                }
            },
            "agent",
        )
    ]


def test_save_thread_model_selection_rejects_unavailable_manual_model(monkeypatch):
    fake_client = FakeLangGraphClient()
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    monkeypatch.setattr(api_deps, "langgraph_client", lambda: fake_client)
    client = TestClient(app)

    response = client.post(
        "/api/threads/thread-a/model-selection",
        json={"mode": "manual", "model_id": "openai:gpt-5.5"},
    )

    assert response.status_code == 400
    assert fake_client.threads.calls == []
```

- [ ] **Step 2: 运行测试，确认失败**

Run:

```powershell
backend\.venv\Scripts\python.exe -m pytest backend/tests/test_model_selection_api.py -q
```

Expected: FAIL，状态码是 404 或 router 不存在。

- [ ] **Step 3: 增加 LangGraph client dependency**

在 `backend/app/api/deps.py` 增加：

```python
from langgraph_sdk import get_client


def langgraph_client():
    url = os.getenv("LANGGRAPH_API_URL", "http://127.0.0.1:2024").rstrip("/")
    return get_client(url=url)
```

- [ ] **Step 4: 实现持久化 router**

创建 `backend/app/api/routers/thread_model_selection.py`：

```python
from __future__ import annotations

from fastapi import APIRouter, HTTPException

import app.api.deps as deps
from app.api.schemas import ModelSelectionRequest
from app.runtime.model_registry import is_model_available, normalize_model_selection

router = APIRouter()


@router.post("/api/threads/{thread_id}/model-selection")
async def set_thread_model_selection(thread_id: str, request: ModelSelectionRequest):
    selection = normalize_model_selection(request.model_dump())
    if selection["mode"] == "manual" and not is_model_available(selection["model_id"]):
        raise HTTPException(status_code=400, detail="所选模型当前不可用")

    client = deps.langgraph_client()
    await client.threads.update_state(
        thread_id,
        {"model_selection": selection},
        as_node="agent",
    )
    return {"thread_id": thread_id, "model_selection": selection}
```

在 `backend/app/api/app.py` 挂载：

```python
from app.api.routers import thread_model_selection

app.include_router(thread_model_selection.router)
```

- [ ] **Step 5: 运行持久化 API 测试**

Run:

```powershell
backend\.venv\Scripts\python.exe -m pytest backend/tests/test_model_selection_api.py -q
```

Expected: PASS。

- [ ] **Step 6: 提交持久化 API**

Run:

```powershell
git add backend/app/api/routers/thread_model_selection.py backend/app/api/app.py backend/app/api/deps.py backend/app/api/schemas.py backend/tests/test_model_selection_api.py
git commit -m "feat: persist thread model selection"
```

Expected: commit 只包含本任务文件。

---

## Task 4: 前端 API 类型与测试 Harness

**Files:**
- Create: `src/features/chat/components/model-selector/modelSelectorTypes.ts`
- Modify: `src/features/admin/api.ts`
- Modify: `src/features/chat/types.ts`
- Modify: `src/test/chat-harness.tsx`

- [ ] **Step 1: 写前端 API 类型**

创建 `src/features/chat/components/model-selector/modelSelectorTypes.ts`：

```ts
export type ModelSelection =
  | { mode: "auto" }
  | { mode: "manual"; model_id: string };

export type SelectedModel = {
  provider: string;
  model: string;
  model_id: string;
  reason: "auto-default" | "auto-complex" | "manual" | "fallback";
};

export type ModelTraceItem = {
  requested: string;
  resolved: string;
  status: "success" | "fallback" | "error";
  error?: string;
};

export type ModelCatalogItem = {
  id: string;
  provider: string;
  model: string;
  displayName: string;
  tags: string[];
  defaultFor?: string[];
};

export type ModelProviderGroup = {
  id: string;
  name: string;
  models: ModelCatalogItem[];
};

export type ModelCatalogResponse = {
  defaultSelection: ModelSelection | null;
  providers: ModelProviderGroup[];
  emptyReason?: string;
};

export function normalizeModelSelection(value: unknown): ModelSelection {
  if (!value || typeof value !== "object") {
    return { mode: "auto" };
  }
  const raw = value as { mode?: unknown; model_id?: unknown };
  if (raw.mode !== "manual") {
    return { mode: "auto" };
  }
  const modelId = typeof raw.model_id === "string" ? raw.model_id.trim() : "";
  return modelId ? { mode: "manual", model_id: modelId } : { mode: "auto" };
}
```

- [ ] **Step 2: 扩展 `AgentState`**

在 `src/features/chat/types.ts` 中 import 类型并扩展：

```ts
import type {
  ModelSelection,
  ModelTraceItem,
  SelectedModel,
} from "./components/model-selector/modelSelectorTypes";
```

在 `AgentState` 增加：

```ts
  model_selection?: ModelSelection;
  selected_model?: SelectedModel;
  model_trace?: ModelTraceItem[];
```

- [ ] **Step 3: 增加 admin API 方法**

在 `src/features/admin/api.ts` import 类型：

```ts
import type {
  ModelCatalogResponse,
  ModelSelection,
} from "../chat/components/model-selector/modelSelectorTypes";
```

增加：

```ts
export async function fetchModelCatalog(): Promise<ModelCatalogResponse> {
  return requestJson<ModelCatalogResponse>("/api/models", { method: "GET" });
}

export async function saveThreadModelSelection(
  threadId: string,
  modelSelection: ModelSelection,
): Promise<ModelSelection> {
  const data = await requestJson<{ thread_id: string; model_selection: ModelSelection }>(
    `/api/threads/${threadId}/model-selection`,
    {
      method: "POST",
      body: JSON.stringify(modelSelection),
    },
  );
  return data.model_selection;
}
```

- [ ] **Step 4: 更新测试 harness mock**

在 `src/test/chat-harness.tsx` 中扩展 `MockStreamValues`：

```ts
  model_selection?: { mode: "auto" } | { mode: "manual"; model_id: string };
  selected_model?: {
    provider: string;
    model: string;
    model_id: string;
    reason: string;
  };
  model_trace?: unknown[];
```

在 `mockAdminFetch()` 中添加默认 catalog，并把它作为第三个参数传入：

```ts
const defaultModelCatalog = {
  defaultSelection: { mode: "auto" },
  providers: [
    {
      id: "openai",
      name: "OpenAI",
      models: [
        {
          id: "openai:gpt-5.5",
          provider: "openai",
          model: "gpt-5.5",
          displayName: "GPT-5.5",
          tags: ["默认", "推理"],
          defaultFor: ["auto-complex"],
        },
      ],
    },
    {
      id: "deepseek",
      name: "DeepSeek",
      models: [
        {
          id: "deepseek:deepseek-v4-pro",
          provider: "deepseek",
          model: "deepseek-v4-pro",
          displayName: "DeepSeek V4 Pro",
          tags: ["推理", "编码"],
          defaultFor: ["auto-complex"],
        },
      ],
    },
  ],
};

function mockAdminFetch(
  knowledgeStatus: Record<string, unknown> | Record<string, unknown>[] = readyKnowledgeStatus,
  threadCapabilities = {
    web_search_enabled: false,
    dlubal_knowledge_enabled: false,
  },
  modelCatalog = defaultModelCatalog,
) {
  // 保留现有实现主体，只在 /api/models 分支返回 modelCatalog。
}
```

在 fetch mock 分支中加入：

```ts
if (url.endsWith("/api/models") && method === "GET") {
  return jsonResponse(modelCatalog);
}

if (url.endsWith("/api/threads/thread-a/model-selection") && method === "POST") {
  return jsonResponse({
    thread_id: "thread-a",
    model_selection: JSON.parse(String(init?.body ?? '{"mode":"auto"}')),
  });
}
```

- [ ] **Step 5: 运行类型检查测试，确认现有测试仍过**

Run:

```powershell
npm test -- src/test/chat-layout.test.tsx
```

Expected: 可能 FAIL，因为旧测试仍期待 `OpenDesign Agent` 静态 pill；这个失败会在下一任务修复。

---

## Task 5: 前端 ModelSelector 组件

**Files:**
- Create: `src/features/chat/components/model-selector/ModelSelector.tsx`
- Create: `src/features/chat/components/model-selector/ModelSelectorTrigger.tsx`
- Create: `src/features/chat/components/model-selector/ModelSelectorDialog.tsx`
- Create: `src/features/chat/components/model-selector/model-selector.css`
- Modify: `src/test/chat-layout.test.tsx`

- [ ] **Step 1: 替换旧静态 pill 测试并新增选择器测试**

在 `src/test/chat-layout.test.tsx` 中删除旧测试：

```ts
it("renders a non-interactive assistant selector pill without fake model options", async () => {
  render(<ChatLayout />);

  const selector = await screen.findByTestId("assistant-selector-pill");
  expect(selector).toHaveTextContent("OpenDesign Agent");
  expect(selector).toHaveAttribute("aria-disabled", "true");
  expect(screen.queryByRole("option")).not.toBeInTheDocument();
});
```

替换为：

```ts
it("renders the available model selector from the backend catalog", async () => {
  render(<ChatLayout />);

  const trigger = await screen.findByRole("button", { name: /模型选择/ });
  expect(trigger).toHaveTextContent("自动路由");

  fireEvent.click(trigger);

  const dialog = await screen.findByRole("dialog", { name: "选择模型" });
  const openaiGroup = within(dialog).getByRole("group", { name: "OpenAI" });
  const deepseekGroup = within(dialog).getByRole("group", { name: "DeepSeek" });
  expect(within(openaiGroup).getByRole("option", { name: /GPT-5.5/ })).toBeInTheDocument();
  expect(within(deepseekGroup).getByRole("option", { name: /DeepSeek V4 Pro/ })).toBeInTheDocument();
});


it("filters models in the model selector command panel", async () => {
  render(<ChatLayout />);

  fireEvent.click(await screen.findByRole("button", { name: /模型选择/ }));
  const dialog = await screen.findByRole("dialog", { name: "选择模型" });
  fireEvent.change(within(dialog).getByRole("searchbox", { name: "搜索模型" }), {
    target: { value: "deepseek" },
  });

  expect(within(dialog).queryByRole("option", { name: /GPT-5.5/ })).not.toBeInTheDocument();
  expect(within(dialog).getByRole("option", { name: /DeepSeek V4 Pro/ })).toBeInTheDocument();
});
```

- [ ] **Step 2: 运行测试，确认失败**

Run:

```powershell
npm test -- src/test/chat-layout.test.tsx
```

Expected: FAIL，找不到 `模型选择` button。

- [ ] **Step 3: 实现 Trigger**

创建 `ModelSelectorTrigger.tsx`：

```tsx
import { Bot, ChevronDown, Loader2 } from "lucide-react";

import type { ModelCatalogItem, ModelSelection, SelectedModel } from "./modelSelectorTypes";

export type ModelSelectorTriggerProps = {
  disabled: boolean;
  isLoading: boolean;
  modelsById: Map<string, ModelCatalogItem>;
  onClick: () => void;
  selection: ModelSelection;
  selectedModel?: SelectedModel;
  statusLabel?: string;
};

export function ModelSelectorTrigger({
  disabled,
  isLoading,
  modelsById,
  onClick,
  selection,
  selectedModel,
  statusLabel,
}: ModelSelectorTriggerProps) {
  const manualModel =
    selection.mode === "manual" ? modelsById.get(selection.model_id) : undefined;
  const label = statusLabel ?? manualModel?.displayName ?? "自动路由";
  const subtitle =
    selection.mode === "auto" && selectedModel ? selectedModel.model : manualModel?.provider;

  return (
    <button
      type="button"
      className="assistant-selector-pill"
      data-testid="assistant-selector-pill"
      aria-label={`模型选择：${label}`}
      disabled={disabled}
      onClick={onClick}
    >
      {isLoading ? <Loader2 size={16} className="assistant-spin" /> : <Bot size={16} />}
      <span>{label}</span>
      {subtitle ? <strong>{subtitle}</strong> : null}
      <ChevronDown size={14} />
    </button>
  );
}
```

- [ ] **Step 4: 实现 Dialog**

创建 `ModelSelectorDialog.tsx`：

```tsx
import { KeyboardEvent, useMemo, useState } from "react";
import { Check, Search, X } from "lucide-react";

import type {
  ModelCatalogItem,
  ModelProviderGroup,
  ModelSelection,
} from "./modelSelectorTypes";

export type ModelSelectorDialogProps = {
  emptyReason?: string;
  isOpen: boolean;
  onClose: () => void;
  onSelect: (selection: ModelSelection) => void;
  providers: ModelProviderGroup[];
  selection: ModelSelection;
};

type Option =
  | { kind: "auto"; id: "auto"; label: string; tags: string[] }
  | {
      kind: "model";
      id: string;
      label: string;
      providerId: string;
      providerName: string;
      model: ModelCatalogItem;
    };

export function ModelSelectorDialog({
  emptyReason,
  isOpen,
  onClose,
  onSelect,
  providers,
  selection,
}: ModelSelectorDialogProps) {
  const [query, setQuery] = useState("");
  const [activeIndex, setActiveIndex] = useState(0);
  const cleanQuery = query.trim().toLowerCase();
  const options = useMemo<Option[]>(() => {
    const autoOption: Option = {
      kind: "auto",
      id: "auto",
      label: "自动路由",
      tags: ["默认", "自动", "按复杂度"],
    };
    const modelOptions = providers.flatMap((provider) =>
      provider.models
        .filter((model) =>
          [model.displayName, model.id, model.provider, ...model.tags]
            .join(" ")
            .toLowerCase()
            .includes(cleanQuery),
        )
        .map<Option>((model) => ({
          kind: "model",
          id: model.id,
          label: model.displayName,
          providerId: provider.id,
          providerName: provider.name,
          model,
        })),
    );
    if (!cleanQuery || "自动路由".toLowerCase().includes(cleanQuery)) {
      return [autoOption, ...modelOptions];
    }
    return modelOptions;
  }, [cleanQuery, providers]);

  if (!isOpen) {
    return null;
  }

  function choose(option: Option): void {
    onSelect(option.kind === "auto" ? { mode: "auto" } : { mode: "manual", model_id: option.id });
    onClose();
  }

  function onKeyDown(event: KeyboardEvent<HTMLDivElement>): void {
    if (event.key === "Escape") {
      event.preventDefault();
      onClose();
    }
    if (event.key === "ArrowDown") {
      event.preventDefault();
      setActiveIndex((index) => Math.min(index + 1, Math.max(options.length - 1, 0)));
    }
    if (event.key === "ArrowUp") {
      event.preventDefault();
      setActiveIndex((index) => Math.max(index - 1, 0));
    }
    if (event.key === "Enter" && options[activeIndex]) {
      event.preventDefault();
      choose(options[activeIndex]);
    }
  }

  function renderOption(option: Option, index: number) {
    const checked =
      option.kind === "auto"
        ? selection.mode === "auto"
        : selection.mode === "manual" && selection.model_id === option.id;
    return (
      <button
        key={option.id}
        type="button"
        role="option"
        aria-selected={checked}
        className={`model-selector-option ${index === activeIndex ? "is-active" : ""}`}
        onMouseEnter={() => setActiveIndex(index)}
        onClick={() => choose(option)}
      >
        <span>
          <strong>{option.label}</strong>
          {option.kind === "model" ? <small>{option.providerName}</small> : null}
        </span>
        <span className="model-selector-tags">
          {(option.kind === "auto" ? option.tags : option.model.tags).map((tag) => (
            <em key={tag}>{tag}</em>
          ))}
        </span>
        {checked ? <Check size={16} /> : null}
      </button>
    );
  }

  const autoOption = options.find((option) => option.kind === "auto");
  const modelOptions = options.filter(
    (option): option is Extract<Option, { kind: "model" }> => option.kind === "model",
  );

  return (
    <div className="model-selector-backdrop" onMouseDown={onClose}>
      <div
        className="model-selector-dialog"
        role="dialog"
        aria-label="选择模型"
        onKeyDown={onKeyDown}
        onMouseDown={(event) => event.stopPropagation()}
      >
        <div className="model-selector-search">
          <Search size={16} />
          <input
            autoFocus
            aria-label="搜索模型"
            role="searchbox"
            value={query}
            onChange={(event) => {
              setQuery(event.target.value);
              setActiveIndex(0);
            }}
            placeholder="搜索模型"
          />
          <button type="button" aria-label="关闭模型选择" onClick={onClose}>
            <X size={16} />
          </button>
        </div>
        {providers.length === 0 ? (
          <div className="model-selector-empty" role="status">
            未检测到可用模型，请配置 OPENAI_API_KEY 或 DEEPSEEK_API_KEY。
            {emptyReason ? <span>{emptyReason}</span> : null}
          </div>
        ) : options.length === 0 ? (
          <div className="model-selector-empty" role="status">没有匹配的模型</div>
        ) : (
          <div className="model-selector-list" role="listbox" aria-label="可选模型">
            {autoOption ? renderOption(autoOption, options.indexOf(autoOption)) : null}
            {providers.map((provider) => {
              const providerOptions = modelOptions.filter(
                (option) => option.providerId === provider.id,
              );
              if (providerOptions.length === 0) {
                return null;
              }
              return (
                <div
                  key={provider.id}
                  className="model-selector-group"
                  role="group"
                  aria-label={provider.name}
                >
                  <div className="model-selector-group-label">{provider.name}</div>
                  {providerOptions.map((option) => renderOption(option, options.indexOf(option)))}
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
}
```

- [ ] **Step 5: 实现容器与样式**

创建 `ModelSelector.tsx`：

```tsx
import { useMemo, useState } from "react";

import { ModelSelectorDialog } from "./ModelSelectorDialog";
import { ModelSelectorTrigger } from "./ModelSelectorTrigger";
import type {
  ModelCatalogResponse,
  ModelSelection,
  SelectedModel,
} from "./modelSelectorTypes";
import "./model-selector.css";

export type ModelSelectorProps = {
  catalog: ModelCatalogResponse | null;
  disabled: boolean;
  isLoading: boolean;
  onSelect: (selection: ModelSelection) => void;
  selection: ModelSelection;
  selectedModel?: SelectedModel;
  statusLabel?: string;
};

export function ModelSelector({
  catalog,
  disabled,
  isLoading,
  onSelect,
  selection,
  selectedModel,
  statusLabel,
}: ModelSelectorProps) {
  const [isOpen, setIsOpen] = useState(false);
  const providers = catalog?.providers ?? [];
  const modelsById = useMemo(
    () => new Map(providers.flatMap((provider) => provider.models).map((model) => [model.id, model])),
    [providers],
  );

  return (
    <>
      <ModelSelectorTrigger
        disabled={disabled}
        isLoading={isLoading}
        modelsById={modelsById}
        onClick={() => setIsOpen(true)}
        selection={selection}
        selectedModel={selectedModel}
        statusLabel={statusLabel}
      />
      <ModelSelectorDialog
        emptyReason={catalog?.emptyReason}
        isOpen={isOpen}
        onClose={() => setIsOpen(false)}
        onSelect={onSelect}
        providers={providers}
        selection={selection}
      />
    </>
  );
}
```

创建 `model-selector.css`，复用现有白底、细边框、8px 以内半径风格：

```css
.model-selector-backdrop {
  position: fixed;
  inset: 0;
  z-index: 60;
  background: rgba(17, 24, 39, 0.38);
  display: flex;
  align-items: flex-start;
  justify-content: center;
  padding: 88px 16px 16px;
}

.model-selector-dialog {
  width: min(520px, 100%);
  max-height: min(560px, calc(100vh - 120px));
  overflow: hidden;
  border: 1px solid #e4e4e7;
  border-radius: 8px;
  background: #fff;
  box-shadow: 0 18px 44px rgba(15, 23, 42, 0.18);
}

.model-selector-search {
  display: flex;
  align-items: center;
  gap: 8px;
  border-bottom: 1px solid #e4e4e7;
  padding: 10px 12px;
  color: #71717a;
}

.model-selector-search input {
  min-width: 0;
  flex: 1;
  border: 0;
  outline: 0;
  font: inherit;
  color: #18181b;
}

.model-selector-search button {
  width: 28px;
  height: 28px;
  border: 0;
  border-radius: 6px;
  background: transparent;
  color: #71717a;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
}

.model-selector-list {
  max-height: 480px;
  overflow-y: auto;
  padding: 6px;
}

.model-selector-group + .model-selector-group {
  margin-top: 6px;
}

.model-selector-group-label {
  padding: 8px 10px 4px;
  color: #71717a;
  font-size: 12px;
  font-weight: 700;
}

.model-selector-option {
  width: 100%;
  min-height: 44px;
  border: 0;
  border-radius: 6px;
  background: transparent;
  color: #18181b;
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto 18px;
  align-items: center;
  gap: 10px;
  padding: 8px 10px;
  text-align: left;
  cursor: pointer;
}

.model-selector-option.is-active,
.model-selector-option:hover {
  background: #f4f4f5;
}

.model-selector-option strong,
.model-selector-option small {
  display: block;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.model-selector-option strong {
  font-size: 14px;
  font-weight: 650;
}

.model-selector-option small {
  margin-top: 2px;
  color: #71717a;
  font-size: 12px;
}

.model-selector-tags {
  display: inline-flex;
  gap: 4px;
  flex-wrap: wrap;
  justify-content: flex-end;
}

.model-selector-tags em {
  border: 1px solid #e4e4e7;
  border-radius: 999px;
  padding: 2px 6px;
  color: #52525b;
  font-size: 11px;
  font-style: normal;
  line-height: 1.2;
}

.model-selector-empty {
  padding: 28px 18px;
  color: #52525b;
  font-size: 14px;
  line-height: 1.6;
}
```

- [ ] **Step 6: 运行组件测试**

Run:

```powershell
npm test -- src/test/chat-layout.test.tsx
```

Expected: 仍可能 FAIL，因为 `ChatLayout` 尚未集成组件；下一任务修复。

---

## Task 6: 集成 ChatLayout、ChatShell 与 Composer 禁发

**Files:**
- Modify: `src/features/chat/ChatLayout.tsx`
- Modify: `src/features/chat/components/ChatShell.tsx`
- Modify: `src/features/chat/components/Composer.tsx`
- Modify: `src/features/chat/components/composer.css`
- Modify: `src/features/chat/chat.css`
- Modify: `src/test/chat-layout.test.tsx`

- [ ] **Step 1: 写集成测试**

在 `src/test/chat-layout.test.tsx` 增加：

```ts
it("submits the selected model with the message payload", async () => {
  render(<ChatLayout />);

  fireEvent.click(await screen.findByRole("button", { name: /模型选择/ }));
  const dialog = await screen.findByRole("dialog", { name: "选择模型" });
  fireEvent.click(within(dialog).getByRole("option", { name: /DeepSeek V4 Pro/ }));

  await waitFor(() => {
    expect(screen.getByRole("button", { name: /模型选择/ })).toHaveTextContent("DeepSeek V4 Pro");
  });

  fireEvent.change(screen.getByTestId("conversation-input"), {
    target: { value: "使用手动模型回答" },
  });
  fireEvent.click(screen.getByTestId("conversation-send"));

  await waitFor(() => {
    expect(submitMock).toHaveBeenCalledWith(
      expect.objectContaining({
        messages: [{ type: "human", content: "使用手动模型回答" }],
        model_selection: {
          mode: "manual",
          model_id: "deepseek:deepseek-v4-pro",
        },
      }),
      expect.any(Object),
    );
  });
});


it("persists model selection immediately for the active thread", async () => {
  const fetchMock = mockAdminFetch();
  render(<ChatLayout />);

  fireEvent.click(await screen.findByRole("button", { name: /模型选择/ }));
  const dialog = await screen.findByRole("dialog", { name: "选择模型" });
  fireEvent.click(within(dialog).getByRole("option", { name: /DeepSeek V4 Pro/ }));

  await waitFor(() => {
    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining("/api/threads/thread-a/model-selection"),
      expect.objectContaining({
        method: "POST",
        body: JSON.stringify({
          mode: "manual",
          model_id: "deepseek:deepseek-v4-pro",
        }),
      }),
    );
  });
});


it("disables model selector while streaming", async () => {
  streamMocks.stream.isLoading = true;

  render(<ChatLayout />);

  expect(await screen.findByRole("button", { name: /模型选择/ })).toBeDisabled();
});


it("disables sending when no provider model is available", async () => {
  mockAdminFetch(
    readyKnowledgeStatus,
    {
      web_search_enabled: false,
      dlubal_knowledge_enabled: false,
    },
    {
      defaultSelection: null,
      providers: [],
      emptyReason: "missing_provider_credentials",
    },
  );

  render(<ChatLayout />);

  expect(await screen.findByRole("button", { name: /模型选择/ })).toHaveTextContent("未配置模型");
  fireEvent.change(screen.getByTestId("conversation-input"), {
    target: { value: "这条消息不应该发送" },
  });
  expect(screen.getByTestId("conversation-send")).toBeDisabled();
});
```

- [ ] **Step 2: 运行测试，确认失败**

Run:

```powershell
npm test -- src/test/chat-layout.test.tsx
```

Expected: FAIL，payload 没有 `model_selection`，无模型时 send 仍可用。

- [ ] **Step 3: 修改 ChatShell 接收 modelSelector slot**

在 `ChatShellProps` 增加：

```ts
  modelSelector: ReactNode;
```

函数参数增加 `modelSelector`，并替换旧静态 pill：

```tsx
{modelSelector}
```

同时移除 `Bot` import。

- [ ] **Step 4: 修改 Composer 支持外部禁发**

在 `ComposerProps` 增加：

```ts
  isSendDisabled?: boolean;
  sendDisabledReason?: string;
```

在组件中计算：

```ts
const isExternallyDisabled = Boolean(isSendDisabled && !isStopAction);
const finalSubmitLabel = isExternallyDisabled ? sendDisabledReason || "无法发送" : submitLabel;
```

修改 send button：

```tsx
disabled={isStopping || isExternallyDisabled || (!isStopAction && !hasDraft)}
aria-label={finalSubmitLabel}
title={finalSubmitLabel}
```

按钮内容保持原有图标逻辑。

- [ ] **Step 5: 修改 ChatLayout 加载 catalog 与持久化 selection**

在 `ChatLayout.tsx` import：

```ts
  fetchModelCatalog,
  saveThreadModelSelection,
```

import selector：

```ts
import { ModelSelector } from "./components/model-selector/ModelSelector";
import type {
  ModelCatalogResponse,
  ModelSelection,
} from "./components/model-selector/modelSelectorTypes";
import { normalizeModelSelection } from "./components/model-selector/modelSelectorTypes";
```

新增 state/ref：

```ts
const [modelCatalog, setModelCatalog] = useState<ModelCatalogResponse | null>(null);
const [isModelCatalogLoading, setIsModelCatalogLoading] = useState(true);
const [modelCatalogError, setModelCatalogError] = useState("");
const [modelSelection, setModelSelection] = useState<ModelSelection>({ mode: "auto" });
const modelSelectionRef = useRef<ModelSelection>({ mode: "auto" });
```

新增 helper：

```ts
function catalogModels(catalog: ModelCatalogResponse | null) {
  return catalog?.providers.flatMap((provider) => provider.models) ?? [];
}

function selectionIsAvailable(selection: ModelSelection, catalog: ModelCatalogResponse | null): boolean {
  if (selection.mode === "auto") {
    return true;
  }
  return catalogModels(catalog).some((model) => model.id === selection.model_id);
}

function canSendWithModels(catalog: ModelCatalogResponse | null, error: string): boolean {
  return !error && catalogModels(catalog).length > 0;
}
```

新增 catalog effect：

```ts
useEffect(() => {
  let cancelled = false;
  setIsModelCatalogLoading(true);
  setModelCatalogError("");
  void fetchModelCatalog()
    .then((catalog) => {
      if (cancelled) {
        return;
      }
      setModelCatalog(catalog);
      if (!selectionIsAvailable(modelSelectionRef.current, catalog)) {
        modelSelectionRef.current = { mode: "auto" };
        setModelSelection({ mode: "auto" });
      }
    })
    .catch((error) => {
      if (!cancelled) {
        setModelCatalogError(error instanceof Error ? error.message : "模型加载失败");
      }
    })
    .finally(() => {
      if (!cancelled) {
        setIsModelCatalogLoading(false);
      }
    });
  return () => {
    cancelled = true;
  };
}, []);
```

新增从 stream state 恢复 effect：

```ts
useEffect(() => {
  const next = normalizeModelSelection(streamValues.model_selection);
  if (!selectionIsAvailable(next, modelCatalog)) {
    modelSelectionRef.current = { mode: "auto" };
    setModelSelection({ mode: "auto" });
    return;
  }
  modelSelectionRef.current = next;
  setModelSelection(next);
}, [streamValues.model_selection, modelCatalog]);
```

新增提交选择函数：

```ts
async function updateModelSelection(next: ModelSelection): Promise<void> {
  setSubmitError("");
  modelSelectionRef.current = next;
  setModelSelection(next);

  const currentThreadId = activeThreadIdRef.current;
  if (!currentThreadId) {
    return;
  }

  try {
    const persisted = await saveThreadModelSelection(currentThreadId, next);
    modelSelectionRef.current = persisted;
    setModelSelection(persisted);
  } catch (error) {
    const message = error instanceof Error ? error.message : "保存模型选择失败";
    setSubmitError(message);
    modelSelectionRef.current = { mode: "auto" };
    setModelSelection({ mode: "auto" });
  }
}
```

在 `stream.submit` payload 增加：

```ts
model_selection: modelSelectionRef.current,
```

在 `onThreadId` 中，保存 capabilities 后增加：

```ts
void saveThreadModelSelection(nextThreadId, modelSelectionRef.current).catch((error) => {
  const message = error instanceof Error ? error.message : "保存模型选择失败";
  setSubmitError(message);
});
```

在 `startNewThread()` 和 `deleteThread()` 当前线程清空分支中重置：

```ts
modelSelectionRef.current = { mode: "auto" };
setModelSelection({ mode: "auto" });
```

在 `switchThread()` 中先设 auto，随后由 `stream.values.model_selection` 恢复：

```ts
modelSelectionRef.current = { mode: "auto" };
setModelSelection({ mode: "auto" });
```

渲染 `ChatShell` 时传：

```tsx
modelSelector={
  <ModelSelector
    catalog={modelCatalog}
    disabled={stream.isLoading}
    isLoading={isModelCatalogLoading}
    onSelect={(next) => void updateModelSelection(next)}
    selection={modelSelection}
    selectedModel={streamValues.selected_model}
    statusLabel={
      modelCatalogError
        ? "模型加载失败"
        : !canSendWithModels(modelCatalog, modelCatalogError) && !isModelCatalogLoading
          ? "未配置模型"
          : undefined
    }
  />
}
```

传给 `Composer`：

```tsx
isSendDisabled={!canSendWithModels(modelCatalog, modelCatalogError)}
sendDisabledReason={modelCatalogError ? "模型加载失败" : "未配置模型"}
```

- [ ] **Step 6: 调整 CSS**

在 `chat.css` 中让 `.assistant-selector-pill` 支持 button：

```css
.assistant-selector-pill {
  cursor: pointer;
}

.assistant-selector-pill:disabled {
  cursor: not-allowed;
  opacity: 0.65;
}

.assistant-selector-pill strong {
  color: #71717a;
  font-size: 12px;
  font-weight: 600;
}
```

在 `composer.css` 中如果没有已有 disabled 样式，增加：

```css
.assistant-send-button:disabled {
  cursor: not-allowed;
  opacity: 0.55;
}
```

- [ ] **Step 7: 运行前端测试**

Run:

```powershell
npm test -- src/test/chat-layout.test.tsx
```

Expected: PASS。

- [ ] **Step 8: 提交前端集成**

Run:

```powershell
git add src/features/admin/api.ts src/features/chat/types.ts src/features/chat/ChatLayout.tsx src/features/chat/components/ChatShell.tsx src/features/chat/components/Composer.tsx src/features/chat/components/composer.css src/features/chat/chat.css src/features/chat/components/model-selector src/test/chat-harness.tsx src/test/chat-layout.test.tsx
git commit -m "feat: add thread model selector UI"
```

Expected: commit 只包含模型选择器相关前端文件。

---

## Task 7: 全量验证与浏览器验收

**Files:**
- 仅验证；除非测试暴露缺陷，否则不改代码。

- [ ] **Step 1: 跑后端相关测试**

Run:

```powershell
backend\.venv\Scripts\python.exe -m pytest backend/tests/test_model_registry.py backend/tests/test_model_selection_api.py backend/tests/test_model_factory.py backend/tests/test_langgraph_agent.py -q
```

Expected: PASS。

- [ ] **Step 2: 跑前端相关测试**

Run:

```powershell
npm test -- src/test/chat-layout.test.tsx
```

Expected: PASS。

- [ ] **Step 3: 跑构建**

Run:

```powershell
npm run build
```

Expected: PASS，TypeScript 无错误，Vite build 完成。

- [ ] **Step 4: 启动本地服务**

如果没有正在运行的服务：

```powershell
npm run agent:dev
```

另一个终端：

```powershell
npm run dev
```

Expected:

- LangGraph server 在 `http://127.0.0.1:2024`。
- Vite frontend 在 `http://127.0.0.1:1420`。

- [ ] **Step 5: 手工验收**

在浏览器打开 `http://127.0.0.1:1420`，检查：

- Header 不再显示 `OpenDesign Agent`。
- 有可用 key 时只显示对应 provider。
- 两个 key 都有时按 OpenAI / DeepSeek 分组。
- 没有 key 时 Header 显示 `未配置模型`，发送按钮 disabled。
- 搜索 `deepseek` 只显示 DeepSeek 模型。
- run 进行中 selector disabled。
- 手动选择模型后，提交 payload 带 `model_selection`。
- 同一 thread 切回来后，选择从 `stream.values.model_selection` 恢复。
- 自动路由完成后，前端能读到 `stream.values.selected_model`。

- [ ] **Step 6: 最终提交或修复**

如果 Task 7 没有代码改动，不提交。  
如果验证发现小缺陷并修复：

```powershell
git add <修复过的文件>
git commit -m "fix: stabilize model selector integration"
```

Expected: commit 只包含验证修复。

---

## 自审清单

- Spec 覆盖：已覆盖后端 registry、只显示可用 provider/model、Header selector、LangGraph state、立即持久化、manual 固定、fallback trace、无模型禁发、running disabled、搜索和键盘交互。
- Scope 控制：本计划不做价格、API key 管理、多租户、收藏模型，也不新增大型 inspector 页面。
- 类型一致性：Python state 使用 `model_selection`、`selected_model`、`model_trace`；TypeScript `AgentState` 使用同名字段；提交 payload 使用 `model_selection`。
- 测试路径：后端 pytest 和前端 Vitest 都有针对性命令；最终用 `npm run build` 做类型和构建验证。
