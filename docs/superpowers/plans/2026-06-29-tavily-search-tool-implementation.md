# Tavily 搜索工具 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 实现一个基于 `langchain-tavily` 的官方架构内置 `web_search` 工具，并且只有当前端 assistant-ui 搜索开关发送 `web_search` runtime feature flag 时才暴露给模型。

**Architecture:** Deep Agents 继续作为顶层 harness，通过 `create_deep_agent(**params)` 组装。Tavily 搜索作为预注册 LangChain `@tool` 放入工具全集，再由 LangChain `@wrap_model_call` middleware 根据 `AgentRuntimeContext.feature_flags` 过滤 `request.tools`；assistant-ui 通过现有 `@assistant-ui/react-langchain` run config bridge 把开关状态传到后端 runtime context。

**Tech Stack:** Python 3.11, Deep Agents, LangChain 1.x middleware/tools, `langchain-tavily`, Pydantic v2, pytest, React, assistant-ui, `@assistant-ui/react-langchain`, lucide-react, Vitest, Testing Library.

---

## 文件结构

- 修改 `apps/agent-server/pyproject.toml` 和 `apps/agent-server/uv.lock`：声明并锁定 `langchain-tavily`。
- 修改 `apps/agent-server/app/agent/params/tools/native.py`：移除 `read_context_status` 和 `search_project_knowledge`，只保留 `web_search`，并使用项目自定义 `WebSearchInput` schema 固定 Tavily 参数。
- 新增 `apps/agent-server/app/agent/params/middleware/runtime_context.py`：集中处理 runtime context coercion，供多个 middleware 复用。
- 新增 `apps/agent-server/app/agent/params/middleware/runtime_tools.py`：实现 `web_search` 的动态工具过滤。
- 修改 `apps/agent-server/app/agent/params/middleware/runtime_model.py`：复用 runtime context helper，并修正 middleware 必须调用 `handler(request.override(...))` 的官方链路。
- 修改 `apps/agent-server/app/agent/params/middleware/factory.py`：把 runtime tool selection 插入 middleware 列表。
- 新增 `apps/agent-server/tests/agent/test_native_tools.py`：覆盖 native 工具列表、schema、缺少环境变量和固定 Tavily 参数。
- 新增 `apps/agent-server/tests/agent/test_runtime_tool_selection.py`：覆盖 `feature_flags` 控制，不影响 MCP 和 Deep Agents 工具。
- 修改 `apps/agent-server/tests/agent/test_models.py`：锁定 runtime model middleware 会继续调用 handler。
- 修改 `apps/agent-server/tests/agent/test_params.py`：验证工具和 middleware 的最终组装结果。
- 修改 `apps/desktop-host/src/assistant/modelCatalog.ts`：新增共享 run config helper、`web_search` flag 常量和 thread custom key。
- 修改 `apps/desktop-host/src/assistant/ThreadModelSelector.tsx`：切换模型或 reasoning 时保留搜索 flag。
- 修改 `apps/desktop-host/src/tools/ComposerToolBar.tsx`：渲染搜索开关，并写入合并后的 assistant-ui run config。
- 修改 `apps/desktop-host/src/test/modelSelection.test.ts`：覆盖 run config feature flags 和解析 helper。
- 修改 `apps/desktop-host/src/test/ThreadModelSelector.test.tsx`：覆盖模型切换时保留搜索状态。
- 修改 `apps/desktop-host/src/test/ComposerToolBar.test.tsx`：把空 toolbar 测试替换为搜索开关测试。
- 修改 `apps/desktop-host/src/assistant/langchainReactContextBridge.test.ts`：覆盖 `feature_flags` 通过 bridge 传递。

## 任务

### 任务 1：后端依赖与 native tool 合约

**文件：**
- 修改：`apps/agent-server/pyproject.toml`
- 修改：`apps/agent-server/uv.lock`
- 修改：`apps/agent-server/app/agent/params/tools/native.py`
- 新增：`apps/agent-server/tests/agent/test_native_tools.py`

- [ ] **步骤 1： 先写失败的 native tool 测试**

创建 `apps/agent-server/tests/agent/test_native_tools.py`：

```python
from __future__ import annotations

from typing import Any

import pytest
from pydantic import ValidationError

from app.agent.params.tools import native
from app.settings import MissingSettingsError


def test_native_tools_only_include_web_search() -> None:
    assert [tool.name for tool in native.create_native_tools()] == ["web_search"]


def test_removed_native_tools_are_not_exported() -> None:
    assert not hasattr(native, "read_context_status")
    assert not hasattr(native, "search_project_knowledge")


def test_web_search_schema_only_exposes_query() -> None:
    assert set(native.web_search.args_schema.model_fields) == {"query"}


def test_web_search_schema_rejects_model_controlled_tavily_options() -> None:
    with pytest.raises(ValidationError):
        native.web_search.args_schema.model_validate(
            {
                "query": "langchain tavily",
                "topic": "news",
                "search_depth": "advanced",
                "max_results": 20,
            }
        )


def test_web_search_requires_tavily_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("TAVILY_API_KEY", raising=False)

    with pytest.raises(MissingSettingsError) as exc_info:
        native.web_search.invoke({"query": "opendesign"})

    assert exc_info.value.missing == ("TAVILY_API_KEY",)


def test_web_search_uses_fixed_tavily_options(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict[str, Any] = {}

    class FakeTavilySearch:
        def __init__(self, **kwargs: Any) -> None:
            captured["constructor"] = kwargs

        def invoke(self, payload: dict[str, Any]) -> dict[str, list[Any]]:
            captured["payload"] = payload
            return {"results": []}

    monkeypatch.setenv("TAVILY_API_KEY", "test-key")
    monkeypatch.setattr(native, "TavilySearch", FakeTavilySearch)

    assert native.web_search.invoke({"query": "latest langchain"}) == {"results": []}
    assert captured["constructor"] == {
        "max_results": 5,
        "topic": "general",
        "search_depth": "basic",
    }
    assert captured["payload"] == {"query": "latest langchain"}
```

- [ ] **步骤 2： 运行测试，确认当前实现失败**

运行：

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run pytest tests/agent/test_native_tools.py -q
```

预期： 测试失败，因为当前 `create_native_tools()` 仍包含 `read_context_status` 和 `search_project_knowledge`，并且 `web_search` 仍使用 `TavilySearchInput` 暴露了过多参数。

- [ ] **步骤 3： 用 uv 添加 Tavily 集成依赖**

运行：

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv add langchain-tavily
```

预期： `apps/agent-server/pyproject.toml` 增加 `langchain-tavily`，并更新 `apps/agent-server/uv.lock`。

- [ ] **步骤 4： 替换 native tool 实现**

将 `apps/agent-server/app/agent/params/tools/native.py` 替换为：

```python
from __future__ import annotations

from typing import Any

from langchain_core.tools import tool
from langchain_tavily import TavilySearch
from pydantic import BaseModel, ConfigDict, Field

from app.settings import MissingSettingsError, load_settings


class WebSearchInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    query: str = Field(description="Search query for current external information.")


@tool("web_search", args_schema=WebSearchInput)
def web_search(query: str) -> Any:
    """Search the web for current, external information.

    Args:
        query: Search query for current external information.
    """
    if not load_settings().tavily_api_key:
        raise MissingSettingsError(("TAVILY_API_KEY",))
    return TavilySearch(
        max_results=5,
        topic="general",
        search_depth="basic",
    ).invoke({"query": query})


def create_native_tools() -> list:
    return [web_search]
```

- [ ] **步骤 5： 运行 native tool 测试**

运行：

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run pytest tests/agent/test_native_tools.py -q
```

预期： `test_native_tools.py` 全部通过。

- [ ] **步骤 6： 提交 Task 1**

运行：

```powershell
cd D:\AI\Opendesign
git status --short
git add apps/agent-server/pyproject.toml apps/agent-server/uv.lock apps/agent-server/app/agent/params/tools/native.py apps/agent-server/tests/agent/test_native_tools.py
git commit -m "feat: add tavily native web search tool"
```

预期： 只提交上述四个路径，其他已有脏文件不 stage。

### 任务 2：Runtime Tool Selection Middleware

**文件：**
- 新增：`apps/agent-server/app/agent/params/middleware/runtime_context.py`
- 新增：`apps/agent-server/app/agent/params/middleware/runtime_tools.py`
- 修改：`apps/agent-server/app/agent/params/middleware/runtime_model.py`
- 新增：`apps/agent-server/tests/agent/test_runtime_tool_selection.py`
- 修改：`apps/agent-server/tests/agent/test_models.py`

- [ ] **步骤 1： 先写失败的 middleware 测试**

创建 `apps/agent-server/tests/agent/test_runtime_tool_selection.py`：

```python
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from langchain_core.tools import tool
from langgraph.runtime import Runtime

from app.agent.params.context_schema import AgentRuntimeContext
from app.agent.params.middleware.runtime_tools import (
    create_runtime_tool_selection_middleware,
    select_runtime_tools,
)


@tool
def web_search(query: str) -> str:
    """Search test web."""
    return query


@tool
def read_status() -> str:
    """Read test MCP status."""
    return "ok"


@tool
def write_todos() -> str:
    """Represent a Deep Agents built-in tool name in tests."""
    return "ok"


def names(tools: list[Any]) -> list[str]:
    return [tool.name for tool in tools]


def test_select_runtime_tools_hides_web_search_by_default() -> None:
    selected = select_runtime_tools(
        [web_search, read_status, write_todos],
        AgentRuntimeContext(),
    )

    assert names(selected) == ["read_status", "write_todos"]


def test_select_runtime_tools_keeps_web_search_when_feature_flag_enabled() -> None:
    selected = select_runtime_tools(
        [web_search, read_status, write_todos],
        AgentRuntimeContext(feature_flags=("web_search",)),
    )

    assert names(selected) == ["web_search", "read_status", "write_todos"]


def test_select_runtime_tools_accepts_dict_runtime_context() -> None:
    selected = select_runtime_tools(
        [web_search, read_status],
        {"feature_flags": ["web_search"]},
    )

    assert names(selected) == ["web_search", "read_status"]


def test_runtime_tool_selection_middleware_calls_handler_with_filtered_tools() -> None:
    @dataclass
    class FakeRequest:
        runtime: Runtime
        tools: list[Any]

        def override(self, **kwargs: Any) -> "FakeRequest":
            return FakeRequest(
                runtime=kwargs.get("runtime", self.runtime),
                tools=kwargs.get("tools", self.tools),
            )

    middleware = create_runtime_tool_selection_middleware()
    request = FakeRequest(
        runtime=Runtime(context=AgentRuntimeContext()),
        tools=[web_search, read_status],
    )

    def handler(updated_request: FakeRequest) -> list[str]:
        return names(updated_request.tools)

    assert middleware.wrap_model_call(request, handler) == ["read_status"]
```

- [ ] **步骤 2： 给 runtime model middleware 增加 handler 回归测试**

在 `apps/agent-server/tests/agent/test_models.py` 的两个 middleware 测试里，将 handler 改为确认被调用：

```python
    handler_called = False

    def handler(request):
        nonlocal handler_called
        handler_called = True
        return request

    result = middleware.wrap_model_call(FakeRequest(), handler)

    assert handler_called is True
```

需要修改这两个测试：

- `test_runtime_model_middleware_records_selection_in_runnable_metadata`
- `test_runtime_model_middleware_binds_deepseek_reasoning_effort`

- [ ] **步骤 3： 运行测试，确认当前实现失败**

运行：

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run pytest tests/agent/test_runtime_tool_selection.py tests/agent/test_models.py::test_runtime_model_middleware_records_selection_in_runnable_metadata tests/agent/test_models.py::test_runtime_model_middleware_binds_deepseek_reasoning_effort -q
```

预期： `test_runtime_tool_selection.py` 因 `runtime_tools.py` 不存在失败；runtime model handler 断言也会失败，直到 `runtime_model.py` 调用 `handler(...)`。

- [ ] **步骤 4： 创建共享 runtime context coercion**

创建 `apps/agent-server/app/agent/params/middleware/runtime_context.py`：

```python
from __future__ import annotations

from app.agent.params.context_schema.schema import AgentRuntimeContext


def coerce_runtime_context(value: object) -> object:
    if isinstance(value, AgentRuntimeContext):
        return value
    if value is None or isinstance(value, dict):
        return AgentRuntimeContext.model_validate(value or {})
    return value
```

- [ ] **步骤 5： 创建 runtime tool selection middleware**

创建 `apps/agent-server/app/agent/params/middleware/runtime_tools.py`：

```python
from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import TypeVar

from langchain.agents.middleware import ModelRequest, ModelResponse, wrap_model_call

from app.agent.params.middleware.runtime_context import coerce_runtime_context

WEB_SEARCH_FEATURE_FLAG = "web_search"
OPTIONAL_NATIVE_TOOL_NAMES = frozenset({WEB_SEARCH_FEATURE_FLAG})

ToolT = TypeVar("ToolT")


def _tool_name(tool: object) -> str:
    return str(getattr(tool, "name", ""))


def _feature_flags(runtime_context: object) -> set[str]:
    coerced = coerce_runtime_context(runtime_context)
    flags = getattr(coerced, "feature_flags", ())
    return {str(flag) for flag in (flags or ())}


def select_runtime_tools(
    tools: Sequence[ToolT],
    runtime_context: object,
) -> list[ToolT]:
    if WEB_SEARCH_FEATURE_FLAG in _feature_flags(runtime_context):
        return list(tools)
    return [
        tool
        for tool in tools
        if _tool_name(tool) not in OPTIONAL_NATIVE_TOOL_NAMES
    ]


def create_runtime_tool_selection_middleware():
    @wrap_model_call
    def runtime_tool_selector(
        request: ModelRequest,
        handler: Callable[[ModelRequest], ModelResponse],
    ) -> ModelResponse:
        filtered_tools = select_runtime_tools(
            request.tools,
            request.runtime.context,
        )
        return handler(request.override(tools=filtered_tools))

    return runtime_tool_selector
```

- [ ] **步骤 6： 修正 runtime model middleware，保证官方 middleware 链继续执行**

在 `apps/agent-server/app/agent/params/middleware/runtime_model.py` 中添加 import：

```python
from app.agent.params.middleware.runtime_context import coerce_runtime_context
```

删除本地 `_coerce_runtime_context` 函数，将调用点改为：

```python
        runtime_context = coerce_runtime_context(request.runtime.context)
```

将 return 改为：

```python
        return handler(request.override(model=model))
```

- [ ] **步骤 7： 运行 middleware 测试**

运行：

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run pytest tests/agent/test_runtime_tool_selection.py tests/agent/test_models.py -q
```

预期： runtime tool selection 测试通过，现有 model selection 测试继续通过。

- [ ] **步骤 8： 提交 Task 2**

运行：

```powershell
cd D:\AI\Opendesign
git add apps/agent-server/app/agent/params/middleware/runtime_context.py apps/agent-server/app/agent/params/middleware/runtime_tools.py apps/agent-server/app/agent/params/middleware/runtime_model.py apps/agent-server/tests/agent/test_runtime_tool_selection.py apps/agent-server/tests/agent/test_models.py
git commit -m "feat: filter web search tools by runtime context"
```

预期： 只提交上述五个路径。

### 任务 3：后端组装与合约验证

**文件：**
- 修改：`apps/agent-server/app/agent/params/middleware/factory.py`
- 修改：`apps/agent-server/tests/agent/test_params.py`

- [ ] **步骤 1： 增加失败的组装断言**

在 `apps/agent-server/tests/agent/test_params.py` 的 `test_params_include_official_deep_agent_kwargs` 中，紧跟 `assert params["model"] is not None` 添加：

```python
    tool_names = [tool.name for tool in params["tools"]]
    assert tool_names == ["web_search", "read_status"]
    assert "read_context_status" not in tool_names
    assert "search_project_knowledge" not in tool_names
```

在 missing MCP middleware 断言块之后添加：

```python
    middleware_names = [
        getattr(item.wrap_model_call, "__name__", "")
        for item in params["middleware"]
        if hasattr(item, "wrap_model_call")
    ]
    assert middleware_names == ["runtime_tool_selector", "dynamic_model_switcher"]
```

- [ ] **步骤 2： 运行组装测试，确认失败**

运行：

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run pytest tests/agent/test_params.py::test_params_include_official_deep_agent_kwargs -q
```

预期： 失败，因为 `create_middleware_param()` 尚未插入 `runtime_tool_selector`。

- [ ] **步骤 3： 在官方参数 factory 中插入 runtime tool middleware**

修改 `apps/agent-server/app/agent/params/middleware/factory.py`，添加 import：

```python
from app.agent.params.middleware.runtime_tools import (
    create_runtime_tool_selection_middleware,
)
```

返回顺序改为：

```python
    return [
        MissingMcpServerConfigMiddleware(configured_mcp_servers),
        create_runtime_tool_selection_middleware(),
        create_runtime_model_middleware(model_environment, logger),
    ]
```

- [ ] **步骤 4： 运行后端 focused tests**

运行：

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run pytest tests/agent/test_native_tools.py tests/agent/test_runtime_tool_selection.py tests/agent/test_models.py tests/agent/test_params.py -q
```

预期： 所选后端测试全部通过。

- [ ] **步骤 5： 提交 Task 3**

运行：

```powershell
cd D:\AI\Opendesign
git add apps/agent-server/app/agent/params/middleware/factory.py apps/agent-server/tests/agent/test_params.py
git commit -m "test: verify web search tool assembly"
```

预期： 只提交上述两个路径。

### 任务 4：前端共享 Run Config Helpers

**文件：**
- 修改：`apps/desktop-host/src/assistant/modelCatalog.ts`
- 修改：`apps/desktop-host/src/test/modelSelection.test.ts`

- [ ] **步骤 1： 先写失败的 helper 测试**

在 `apps/desktop-host/src/test/modelSelection.test.ts` 中更新 import：

```ts
import {
  INITIAL_MODEL_ID,
  MODEL_OPTIONS,
  THREAD_MODEL_KEY,
  THREAD_WEB_SEARCH_KEY,
  WEB_SEARCH_FEATURE_FLAG,
  agentRunConfig,
  agentRuntimeContextFromRunConfig,
  modelFromThreadCustom,
  modelRunConfig,
  webSearchEnabledFromRunConfig,
  webSearchEnabledFromThreadCustom,
} from "../assistant/modelCatalog";
```

在 `describe("model catalog", () => { ... })` 内追加：

```ts
  it("adds web search as a runtime feature flag only when enabled", () => {
    expect(
      agentRunConfig({
        model: "openai:gpt-5.4-mini-2026-03-17",
        reasoning_effort: "medium",
        webSearchEnabled: true,
      }),
    ).toEqual({
      context: {
        model: "openai:gpt-5.4-mini-2026-03-17",
        reasoning_effort: "medium",
        feature_flags: [WEB_SEARCH_FEATURE_FLAG],
      },
    });

    expect(
      agentRunConfig({
        model: "openai:gpt-5.4-mini-2026-03-17",
        reasoning_effort: "medium",
        webSearchEnabled: false,
      }),
    ).toEqual({
      context: {
        model: "openai:gpt-5.4-mini-2026-03-17",
        reasoning_effort: "medium",
      },
    });
  });

  it("extracts model, reasoning, and search state from assistant-ui run config", () => {
    const config = modelRunConfig(
      "openai:gpt-5.4-2026-03-05",
      "high",
      true,
    );

    expect(agentRuntimeContextFromRunConfig(config)).toEqual({
      model: "openai:gpt-5.4-2026-03-05",
      reasoning_effort: "high",
      feature_flags: [WEB_SEARCH_FEATURE_FLAG],
    });
    expect(webSearchEnabledFromRunConfig(config)).toBe(true);
  });

  it("reads thread custom keys for model and search persistence", () => {
    const custom = {
      [THREAD_MODEL_KEY]: "deepseek:deepseek-v4-pro",
      [THREAD_WEB_SEARCH_KEY]: true,
    };

    expect(modelFromThreadCustom(custom)).toBe("deepseek:deepseek-v4-pro");
    expect(webSearchEnabledFromThreadCustom(custom)).toBe(true);
  });
```

- [ ] **步骤 2： 运行 helper 测试，确认失败**

运行：

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- src/test/modelSelection.test.ts
```

预期： 失败，因为 `agentRunConfig`、常量和解析 helper 还不存在。

- [ ] **步骤 3： 扩展 `modelCatalog.ts`**

在 `apps/desktop-host/src/assistant/modelCatalog.ts` 中保留现有 `MODEL_OPTIONS`，将 `export type ModelId` 到文件末尾替换为：

```ts
export type ModelId = (typeof MODEL_OPTIONS)[number]["id"];
export type ReasoningEffort = "none" | "low" | "medium" | "high" | "xhigh" | "max";
export const INITIAL_MODEL_ID: ModelId = "deepseek:deepseek-v4-flash";
export const THREAD_MODEL_KEY = "last_model";
export const THREAD_WEB_SEARCH_KEY = "web_search_enabled";
export const WEB_SEARCH_FEATURE_FLAG = "web_search";

const REASONING_EFFORTS = ["none", "low", "medium", "high", "xhigh", "max"] as const;

export type AgentRunConfigInput = {
  model: ModelId;
  reasoning_effort?: ReasoningEffort;
  webSearchEnabled?: boolean;
};

export type AgentRuntimeContextConfig = {
  model?: ModelId;
  reasoning_effort?: ReasoningEffort;
  feature_flags?: string[];
};

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function isReasoningEffort(value: unknown): value is ReasoningEffort {
  return typeof value === "string" && REASONING_EFFORTS.some((effort) => effort === value);
}

export function isModelId(value: unknown): value is ModelId {
  return MODEL_OPTIONS.some((model) => model.id === value);
}

export function modelFromThreadCustom(custom: Record<string, unknown> | undefined): ModelId {
  const value = custom?.[THREAD_MODEL_KEY];
  return isModelId(value) ? value : INITIAL_MODEL_ID;
}

export function webSearchEnabledFromThreadCustom(
  custom: Record<string, unknown> | undefined,
): boolean {
  return custom?.[THREAD_WEB_SEARCH_KEY] === true;
}

export function agentRunConfig({
  model,
  reasoning_effort,
  webSearchEnabled = false,
}: AgentRunConfigInput) {
  const context = {
    model,
    ...(reasoning_effort ? { reasoning_effort } : {}),
    ...(webSearchEnabled ? { feature_flags: [WEB_SEARCH_FEATURE_FLAG] } : {}),
  };
  const config = {
    context: {
      ...context,
    },
  };
  Object.defineProperty(config, "custom", {
    enumerable: false,
    value: { context },
  });
  return config;
}

export function modelRunConfig(
  model: ModelId,
  reasoning_effort?: ReasoningEffort,
  webSearchEnabled = false,
) {
  return agentRunConfig({ model, reasoning_effort, webSearchEnabled });
}

export function agentRuntimeContextFromRunConfig(
  runConfig: unknown,
): AgentRuntimeContextConfig {
  if (!isRecord(runConfig)) return {};

  const customContext = isRecord(runConfig.custom) && isRecord(runConfig.custom.context)
    ? runConfig.custom.context
    : undefined;
  const directContext = isRecord(runConfig.context) ? runConfig.context : undefined;
  const context = customContext ?? directContext;
  if (!context) return {};

  const featureFlags = Array.isArray(context.feature_flags)
    ? context.feature_flags.filter((flag): flag is string => typeof flag === "string")
    : undefined;

  return {
    ...(isModelId(context.model) ? { model: context.model } : {}),
    ...(isReasoningEffort(context.reasoning_effort)
      ? { reasoning_effort: context.reasoning_effort }
      : {}),
    ...(featureFlags ? { feature_flags: featureFlags } : {}),
  };
}

export function webSearchEnabledFromRunConfig(runConfig: unknown): boolean {
  return (
    agentRuntimeContextFromRunConfig(runConfig).feature_flags?.includes(
      WEB_SEARCH_FEATURE_FLAG,
    ) ?? false
  );
}
```

- [ ] **步骤 4： 运行 helper 测试**

运行：

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- src/test/modelSelection.test.ts
```

预期： `modelSelection.test.ts` 通过。

- [ ] **步骤 5： 提交 Task 4**

运行：

```powershell
cd D:\AI\Opendesign
git add apps/desktop-host/src/assistant/modelCatalog.ts apps/desktop-host/src/test/modelSelection.test.ts
git commit -m "feat: add agent run config helpers"
```

预期： 只提交上述两个路径。

### 任务 5：assistant-ui 搜索开关与模型选择保留

**文件：**
- 修改：`apps/desktop-host/src/tools/ComposerToolBar.tsx`
- 修改：`apps/desktop-host/src/assistant/ThreadModelSelector.tsx`
- 修改：`apps/desktop-host/src/test/ComposerToolBar.test.tsx`
- 修改：`apps/desktop-host/src/test/ThreadModelSelector.test.tsx`

- [ ] **步骤 1： 写失败的 toolbar 测试**

将 `apps/desktop-host/src/test/ComposerToolBar.test.tsx` 替换为搜索开关测试。测试必须覆盖：

```tsx
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { modelRunConfig } from "@/assistant/modelCatalog";
import { ComposerToolBarView } from "@/tools/ComposerToolBar";
```

测试断言必须包含：

```tsx
expect(screen.getByRole("button", { name: "搜索" })).toHaveAttribute(
  "aria-pressed",
  "false",
);
```

开启搜索后必须断言：

```tsx
expect(setRunConfig).toHaveBeenLastCalledWith(
  modelRunConfig("openai:gpt-5.4-mini-2026-03-17", "medium", true),
);
expect(updateCustom).toHaveBeenCalledWith({
  color: "blue",
  web_search_enabled: true,
});
```

关闭新线程搜索时必须断言：

```tsx
expect(setRunConfig).toHaveBeenLastCalledWith(
  modelRunConfig("deepseek:deepseek-v4-flash"),
);
expect(updateCustom).not.toHaveBeenCalled();
```

- [ ] **步骤 2： 写失败的模型选择保留测试**

在 `apps/desktop-host/src/test/ThreadModelSelector.test.tsx` 中给每个 `ThreadModelSelectorView` render 增加 `currentRunConfig`：

```tsx
currentRunConfig={modelRunConfig("deepseek:deepseek-v4-flash")}
```

追加模型切换时保留搜索 flag 的测试：

```tsx
  it("preserves enabled web search when model changes", async () => {
    const user = userEvent.setup();
    const oldModelId = ["dyna", "mic"].join("");
    const { api, setRunConfig } = createSelectorApi({
      custom: { color: "blue", last_model: oldModelId, web_search_enabled: true },
    });

    render(
      <ThreadModelSelectorView
        api={api}
        currentRunConfig={modelRunConfig("deepseek:deepseek-v4-flash", undefined, true)}
        threadCustom={{
          color: "blue",
          last_model: oldModelId,
          web_search_enabled: true,
        }}
        threadId="thread-5"
        threadStatus="regular"
      />,
    );

    await user.selectOptions(
      screen.getByLabelText("Model"),
      "openai:gpt-5.4-2026-03-05",
    );

    expect(setRunConfig).toHaveBeenLastCalledWith(
      modelRunConfig("openai:gpt-5.4-2026-03-05", "medium", true),
    );
  });
```

- [ ] **步骤 3： 运行测试，确认失败**

运行：

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- src/test/ComposerToolBar.test.tsx src/test/ThreadModelSelector.test.tsx
```

预期： 失败，因为 `ComposerToolBarView` 不存在，`ThreadModelSelectorView` 还不接受 `currentRunConfig`。

- [ ] **步骤 4： 实现搜索 toolbar**

在 `apps/desktop-host/src/tools/ComposerToolBar.tsx` 中实现：

```tsx
import { useCallback, useEffect, useMemo, useState } from "react";
import { useAui, useAuiState } from "@assistant-ui/react";
import { SearchIcon } from "lucide-react";
import {
  INITIAL_MODEL_ID,
  THREAD_WEB_SEARCH_KEY,
  agentRuntimeContextFromRunConfig,
  modelFromThreadCustom,
  modelRunConfig,
  webSearchEnabledFromRunConfig,
  webSearchEnabledFromThreadCustom,
} from "@/assistant/modelCatalog";
import type { AssistantClient } from "@assistant-ui/react";
import { cn } from "@/lib/utils";
```

核心行为必须是：

```tsx
const currentRunConfig = useAuiState((state) => state.composer.runConfig);
```

点击按钮时必须从当前 run config 读取现有模型和 reasoning，再写回搜索 flag：

```tsx
const context = agentRuntimeContextFromRunConfig(currentRunConfig);
const model = context.model ?? modelFromThreadCustom(threadCustom) ?? INITIAL_MODEL_ID;
api
  .thread()
  .composer()
  .setRunConfig(
    toAssistantRunConfig(
      modelRunConfig(model, context.reasoning_effort, nextEnabled),
    ),
  );
```

按钮必须使用 lucide 图标和状态语义：

```tsx
<button
  aria-label={enabled ? "关闭搜索" : "搜索"}
  aria-pressed={enabled}
  title={enabled ? "关闭搜索" : "搜索"}
  type="button"
>
  <SearchIcon className="size-4" aria-hidden="true" />
</button>
```

线程持久化规则必须保持：

```tsx
if (state.status === "new" || state.status === "deleted") return;
void item.updateCustom({ ...current, [THREAD_WEB_SEARCH_KEY]: enabled });
```

- [ ] **步骤 5： 让模型选择器保留搜索 flag**

在 `apps/desktop-host/src/assistant/ThreadModelSelector.tsx` 中从 `modelCatalog` 引入：

```tsx
  THREAD_MODEL_KEY,
  agentRuntimeContextFromRunConfig,
  modelFromThreadCustom,
  modelRunConfig,
  webSearchEnabledFromRunConfig,
  webSearchEnabledFromThreadCustom,
```

删除本地 `THREAD_MODEL_KEY` 和本地 `modelFromThreadCustom`。

给 `ThreadModelSelectorView` props 增加：

```tsx
currentRunConfig: unknown;
```

在 `ThreadModelSelector` 中读取并传入：

```tsx
const currentRunConfig = useAuiState((state) => state.composer.runConfig);
```

所有 `modelRunConfig(...)` 调用都必须把搜索状态作为第三个参数：

```tsx
modelRunConfig(next, supportedReasoningEffort(next, reasoningEffort), searchEnabled())
```

其中 `searchEnabled()` 必须由当前 run config 和 thread custom 合并得出：

```tsx
const searchEnabled = useCallback(
  () =>
    webSearchEnabledFromRunConfig(currentRunConfig) ||
    webSearchEnabledFromThreadCustom(threadCustom),
  [currentRunConfig, threadCustom],
);
```

- [ ] **步骤 6： 运行 toolbar 和 selector 测试**

运行：

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- src/test/ComposerToolBar.test.tsx src/test/ThreadModelSelector.test.tsx
```

预期： 所选前端组件测试通过。

- [ ] **步骤 7： 提交 Task 5**

运行：

```powershell
cd D:\AI\Opendesign
git add apps/desktop-host/src/tools/ComposerToolBar.tsx apps/desktop-host/src/assistant/ThreadModelSelector.tsx apps/desktop-host/src/test/ComposerToolBar.test.tsx apps/desktop-host/src/test/ThreadModelSelector.test.tsx
git commit -m "feat: add composer web search toggle"
```

预期： 只提交上述四个路径。

### 任务 6：Bridge 覆盖与完整验证

**文件：**
- 修改：`apps/desktop-host/src/assistant/langchainReactContextBridge.test.ts`
- 生产代码不需要修改，除非新增测试暴露出 bridge 缺陷

- [ ] **步骤 1： 增加 feature flags 的 bridge 测试**

在 `apps/desktop-host/src/assistant/langchainReactContextBridge.test.ts` 中追加：

```ts
  it("promotes feature flags for runtime tool selection", () => {
    expect(
      promoteRuntimeContextSubmitOptions({
        config: {
          configurable: {
            context: {
              model: "openai:gpt-5.4-2026-03-05",
              feature_flags: ["web_search"],
            },
          },
        },
      }),
    ).toEqual({
      context: {
        model: "openai:gpt-5.4-2026-03-05",
        feature_flags: ["web_search"],
      },
    });
  });
```

- [ ] **步骤 2： 运行前端 focused tests**

运行：

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- src/test/modelSelection.test.ts src/test/ComposerToolBar.test.tsx src/test/ThreadModelSelector.test.tsx src/assistant/langchainReactContextBridge.test.ts
```

预期： 所选前端测试全部通过。

- [ ] **步骤 3： 运行后端 focused tests**

运行：

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run pytest tests/agent/test_native_tools.py tests/agent/test_runtime_tool_selection.py tests/agent/test_models.py tests/agent/test_params.py -q
```

预期： 所选后端测试全部通过。

- [ ] **步骤 4： 运行包级验证**

运行：

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run pytest -q
```

预期： agent-server pytest suite 通过。

运行：

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test
npm run build
```

预期： Vitest 和 TypeScript/Vite build 通过。

- [ ] **步骤 5： 更新 graphify**

运行：

```powershell
cd D:\AI\Opendesign
git status --short graphify-out
graphify update .
git status --short graphify-out
```

预期： graph update 完成。若 `graphify-out` 在更新前已经是 dirty，只报告这些变化，不要把已有 graph 变化混入实现提交。

- [ ] **步骤 6： 提交 bridge 测试**

运行：

```powershell
cd D:\AI\Opendesign
git add apps/desktop-host/src/assistant/langchainReactContextBridge.test.ts
git commit -m "test: cover web search runtime bridge"
```

预期： 只提交 `apps/desktop-host/src/assistant/langchainReactContextBridge.test.ts`。若 `graphify-out` 仍有变化，在实现总结中说明。

- [ ] **步骤 7： 手动 smoke 搜索开关**

自动化验证通过后再运行：

```powershell
cd D:\AI\Opendesign
git status --short
```

预期： 没有本计划产生的未暂存实现文件；已有无关脏文件可以继续存在。

分别启动后端和前端：

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run langgraph dev
```

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm run dev
```

预期：

- 搜索按钮关闭时，请求没有 `feature_flags` 或为空，后端模型请求的 tool list 不含 `web_search`。
- 搜索按钮开启时，请求包含 `feature_flags: ["web_search"]`，后端模型请求的 tool list 包含 `web_search`。
- MCP fake tools 或已配置 MCP tools 仍保留。
- Deep Agents 内置工具仍由 Deep Agents harness 管理，不出现在 `create_native_tools()` 中。

### 任务 7：最终 Review

**文件：**
- 只读检查；除非验证发现缺陷，否则不改生产代码

- [ ] **步骤 1： 检查最终 diff**

运行：

```powershell
cd D:\AI\Opendesign
git log --oneline -6
git diff --check HEAD~6..HEAD
git status --short
```

预期：

- 最近提交是本计划产生的六个提交。
- `git diff --check HEAD~6..HEAD` 不输出 whitespace 错误。
- `git status --short` 没有本计划产生的未暂存实现文件；已有无关脏文件和 graphify 输出变化可以继续存在。

- [ ] **步骤 2： 确认验收标准落到代码里**

运行：

```powershell
cd D:\AI\Opendesign
git grep -n "read_context_status\|search_project_knowledge" -- apps/agent-server/app apps/agent-server/tests
git grep -n "TavilySearchInput" -- apps/agent-server/app apps/agent-server/tests
git grep -n "web_search" -- apps/agent-server/app/agent/params apps/desktop-host/src
```

预期：

- 第一条命令没有输出。
- 第二条命令没有输出。
- 第三条命令只在 native tool、runtime tool middleware、测试、前端 run-config/search-toggle 路径中出现。

- [ ] **步骤 3： 在最终实现回复中记录验证结果**

最终回复必须包含：

```text
Backend tests run:
- uv run pytest -q

Frontend tests run:
- npm test
- npm run build

Manual smoke:
- Search off: web_search absent from request.tools
- Search on: web_search present in request.tools
```

如果因为环境中没有 `TAVILY_API_KEY` 而没有运行手动 smoke，直接说明未运行，并报告自动化测试已经覆盖固定 Tavily constructor 参数和缺 key 行为。
