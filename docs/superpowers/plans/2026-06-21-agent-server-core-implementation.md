# Agent Server 智能体核心实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 构建可生产演进的 LangGraph Agent Server 核心，包含 Deep Agents 对话 graph、六种模型模式、官方 Tavily 搜索、可降级 MCP 加载和独立标题 graph。

**Architecture:** `agent` 是异步 graph factory，负责校验配置、实例化供应商原生 LangChain chat model、加载 Tavily 与 MCP tools，并把对象实例传给 `create_deep_agent`。LangChain model-call middleware 从 `AgentRuntimeContext` 解析显式模型 ID 或确定性的 Auto 策略。`title` 是独立的小型 LangGraph graph，固定使用 `ChatDeepSeek`，不进入 agent/tool 循环。

**Tech Stack:** Python 3.11+、Deep Agents、LangGraph Agent Server、LangChain、`langchain-openai`、`langchain-deepseek`、`langchain-tavily`、`langchain-mcp-adapters`、Pydantic 2、pytest

---

## 文件边界

- 创建 `apps/agent-server/app/settings.py`：环境变量校验和共享 timeout/retry 设置。
- 创建 `apps/agent-server/app/agent/models.py`：稳定模型 ID、供应商原生 factory 和 runtime context。
- 创建 `apps/agent-server/app/agent/model_routing.py`：Auto 计分和模型 middleware。
- 创建 `apps/agent-server/app/agent/tool_observability.py`：tool 名称、状态和耗时 middleware。
- 修改 `apps/agent-server/app/agent/agent.py`：使用当前 API 的 Deep Agent graph factory。
- 修改 `apps/agent-server/app/agent/tool_loader.py`：合并官方 Tavily 与 MCP tools。
- 修改 `apps/agent-server/app/mcp/client.py`：按 provider 隔离的 MCP 加载和降级结果。
- 创建 `apps/agent-server/app/title/graph.py`：标题 state、规范化、重试、fallback 和 graph factory。
- 创建 `apps/agent-server/app/title/__init__.py`：标题 package 标记。
- 创建 `apps/agent-server/app/observability/logging.py`：本地结构化日志。
- 修改 `apps/agent-server/app/observability/tracing.py`：可选 LangSmith 启用逻辑。
- 修改 `apps/agent-server/langgraph.json`：注册 `agent` 和 `title` graphs。
- 修改 `apps/agent-server/pyproject.toml`：集成依赖。
- 修改 `apps/agent-server/.env.example`：必需 key 字段。
- 修改本地忽略文件 `apps/agent-server/.env`：加入空 key 槽位，不提交该文件。
- 在 `apps/agent-server/tests/settings`、`tests/agent`、`tests/mcp`、`tests/title` 和 `tests/observability` 下添加聚焦测试。

### 任务 1：统一依赖和必需配置

**文件：**
- 修改：`apps/agent-server/pyproject.toml`
- 修改：`apps/agent-server/.env.example`
- 只在本地修改、不要暂存：`apps/agent-server/.env`
- 创建：`apps/agent-server/app/settings.py`
- 创建：`apps/agent-server/tests/settings/test_settings.py`

- [ ] **步骤 1：先写配置校验的失败测试**

保留所有无关的用户修改。只在任务 2 开始时替换未提交草稿 `tests/agent/test_model.py`。先创建以下配置测试：

```python
import pytest

from app.settings import MissingSettingsError, load_settings


REQUIRED = ("DEEPSEEK_API_KEY", "OPENAI_API_KEY", "TAVILY_API_KEY")


def test_load_settings_requires_all_provider_keys(monkeypatch: pytest.MonkeyPatch) -> None:
    for key in REQUIRED:
        monkeypatch.delenv(key, raising=False)

    with pytest.raises(MissingSettingsError) as exc_info:
        load_settings()

    assert exc_info.value.missing == REQUIRED
    assert "DEEPSEEK_API_KEY" in str(exc_info.value)


def test_langsmith_key_is_optional(monkeypatch: pytest.MonkeyPatch) -> None:
    for key in REQUIRED:
        monkeypatch.setenv(key, f"test-{key.lower()}")
    monkeypatch.delenv("LANGSMITH_API_KEY", raising=False)

    settings = load_settings()

    assert settings.langsmith_api_key is None
    assert settings.model_timeout_seconds == 60.0
    assert settings.model_max_retries == 2
```

- [ ] **步骤 2：运行测试并确认因模块缺失而失败**

运行：`cd apps/agent-server; ..\..\.venv\Scripts\python.exe -m pytest tests/settings/test_settings.py -v`

预期：collection 阶段 FAIL，错误为 `ModuleNotFoundError: No module named 'app.settings'`。

- [ ] **步骤 3：添加依赖并实现 settings**

在 `pyproject.toml` 使用以下依赖项，并保留现有核心依赖：

```toml
dependencies = [
  "deepagents==0.6.10",
  "langchain>=1.0,<2.0",
  "langchain-core>=1.0,<2.0",
  "langchain-deepseek",
  "langchain-mcp-adapters>=0.3,<0.4",
  "langchain-openai",
  "langchain-tavily",
  "langgraph-cli[inmem]>=0.4,<0.5",
  "langsmith>=0.3.0",
  "pydantic>=2.8.0",
  "pytest>=8.2.0",
  "pytest-asyncio>=0.23.0"
]
```

实现 `app/settings.py`：

```python
from __future__ import annotations

import os
from dataclasses import dataclass


REQUIRED_API_KEYS = ("DEEPSEEK_API_KEY", "OPENAI_API_KEY", "TAVILY_API_KEY")


class MissingSettingsError(RuntimeError):
    def __init__(self, missing: tuple[str, ...]) -> None:
        self.missing = missing
        super().__init__(f"Missing required environment variables: {', '.join(missing)}")


@dataclass(frozen=True)
class Settings:
    deepseek_api_key: str
    openai_api_key: str
    tavily_api_key: str
    langsmith_api_key: str | None
    model_timeout_seconds: float = 60.0
    model_max_retries: int = 2


def load_settings() -> Settings:
    missing = tuple(key for key in REQUIRED_API_KEYS if not os.getenv(key, "").strip())
    if missing:
        raise MissingSettingsError(missing)
    return Settings(
        deepseek_api_key=os.environ["DEEPSEEK_API_KEY"],
        openai_api_key=os.environ["OPENAI_API_KEY"],
        tavily_api_key=os.environ["TAVILY_API_KEY"],
        langsmith_api_key=os.getenv("LANGSMITH_API_KEY") or None,
    )
```

将 `.env.example` 设为：

```dotenv
DEEPSEEK_API_KEY=
OPENAI_API_KEY=
TAVILY_API_KEY=
LANGSMITH_API_KEY=
OPENDESIGN_TOOL_REGISTRY_PATH=
```

在被忽略的 `.env` 中加入同样四个 key，保留已有非空值和 registry path。任何时候都不要暂存 `.env`。

- [ ] **步骤 4：安装依赖并验证 settings 测试**

运行：`cd apps/agent-server; ..\..\.venv\Scripts\python.exe -m pip install -e .`

预期：安装成功，`langchain_deepseek` 和 `langchain_tavily` 均可导入。

运行：`cd apps/agent-server; ..\..\.venv\Scripts\python.exe -m pytest tests/settings/test_settings.py -v`

预期：2 passed。

- [ ] **步骤 5：提交 settings 和依赖修改**

```powershell
git add apps/agent-server/.env.example apps/agent-server/pyproject.toml apps/agent-server/app/settings.py apps/agent-server/tests/settings/test_settings.py
git commit -m "feat(agent-server): validate provider settings"
```

### 任务 2：添加稳定模型目录和原生 factory

**文件：**
- 删除：`apps/agent-server/app/agent/model.py`
- 创建：`apps/agent-server/app/agent/models.py`
- 替换草稿/创建：`apps/agent-server/tests/agent/test_models.py`
- 若存在则删除草稿：`apps/agent-server/tests/agent/test_model.py`

- [ ] **步骤 1：编写 factory 和 runtime context 测试**

```python
from langchain_deepseek import ChatDeepSeek
from langchain_openai import ChatOpenAI

from app.agent.models import AgentRuntimeContext, MODEL_IDS, create_model
from app.settings import Settings


SETTINGS = Settings("deepseek", "openai", "tavily", None)


def test_catalog_has_five_concrete_models() -> None:
    assert MODEL_IDS == (
        "openai:gpt-5.4-2026-03-05",
        "openai:gpt-5.4-mini-2026-03-17",
        "openai:gpt-5.4-nano-2026-03-17",
        "deepseek:deepseek-v4-flash",
        "deepseek:deepseek-v4-pro",
    )


def test_runtime_context_defaults_to_dynamic() -> None:
    assert AgentRuntimeContext().modelName == "dynamic"


def test_openai_factory_returns_native_instance() -> None:
    model = create_model("openai:gpt-5.4-2026-03-05", SETTINGS)
    assert isinstance(model, ChatOpenAI)
    assert model.model_name == "gpt-5.4-2026-03-05"


def test_deepseek_factory_returns_native_instance() -> None:
    model = create_model("deepseek:deepseek-v4-pro", SETTINGS)
    assert isinstance(model, ChatDeepSeek)
    assert model.model_name == "deepseek-v4-pro"
```

- [ ] **步骤 2：运行测试并确认因模块缺失而失败**

运行：`cd apps/agent-server; ..\..\.venv\Scripts\python.exe -m pytest tests/agent/test_models.py -v`

预期：FAIL，错误为 `ModuleNotFoundError: No module named 'app.agent.models'`。

- [ ] **步骤 3：实现稳定 ID、context 和供应商原生 factory**

```python
from __future__ import annotations

from typing import Literal, TypeAlias

from langchain_core.language_models import BaseChatModel
from langchain_deepseek import ChatDeepSeek
from langchain_openai import ChatOpenAI
from pydantic import BaseModel

from app.settings import Settings


ConcreteModelId: TypeAlias = Literal[
    "openai:gpt-5.4-2026-03-05",
    "openai:gpt-5.4-mini-2026-03-17",
    "openai:gpt-5.4-nano-2026-03-17",
    "deepseek:deepseek-v4-flash",
    "deepseek:deepseek-v4-pro",
]
ModelId: TypeAlias = ConcreteModelId | Literal["dynamic"]

MODEL_IDS: tuple[ConcreteModelId, ...] = (
    "openai:gpt-5.4-2026-03-05",
    "openai:gpt-5.4-mini-2026-03-17",
    "openai:gpt-5.4-nano-2026-03-17",
    "deepseek:deepseek-v4-flash",
    "deepseek:deepseek-v4-pro",
)
DEFAULT_MODEL_ID: ConcreteModelId = "deepseek:deepseek-v4-flash"


class AgentRuntimeContext(BaseModel):
    modelName: ModelId = "dynamic"


def create_model(model_id: ConcreteModelId, settings: Settings) -> BaseChatModel:
    provider, model_name = model_id.split(":", maxsplit=1)
    common = {
        "model": model_name,
        "timeout": settings.model_timeout_seconds,
        "max_retries": settings.model_max_retries,
    }
    if provider == "openai":
        return ChatOpenAI(api_key=settings.openai_api_key, **common)
    return ChatDeepSeek(api_key=settings.deepseek_api_key, **common)


def create_model_catalog(settings: Settings) -> dict[ConcreteModelId, BaseChatModel]:
    return {model_id: create_model(model_id, settings) for model_id in MODEL_IDS}
```

- [ ] **步骤 4：运行模型测试**

运行：`cd apps/agent-server; ..\..\.venv\Scripts\python.exe -m pytest tests/agent/test_models.py -v`

预期：4 passed。

- [ ] **步骤 5：提交模型目录**

```powershell
git add apps/agent-server/app/agent/model.py apps/agent-server/app/agent/models.py apps/agent-server/tests/agent/test_models.py
git commit -m "feat(agent-server): add native model catalog"
```

### 任务 3：实现并测试 Auto 模型路由

**文件：**
- 创建：`apps/agent-server/app/agent/model_routing.py`
- 创建：`apps/agent-server/tests/agent/test_model_routing.py`

- [ ] **步骤 1：编写边界明确的路由测试**

```python
from langchain_core.messages import HumanMessage

from app.agent.model_routing import route_dynamic_model, score_conversation


def test_short_plain_prompt_uses_flash() -> None:
    score = score_conversation([HumanMessage(content="解释这个截面")])
    assert score.total == 0
    assert route_dynamic_model(score) == "deepseek:deepseek-v4-flash"


def test_601_char_prompt_adds_one_point() -> None:
    score = score_conversation([HumanMessage(content="x" * 601)])
    assert score.total == 1


def test_code_is_sufficient_for_pro() -> None:
    score = score_conversation([HumanMessage(content="```python\nprint('x')\n```")])
    assert score.total == 2
    assert route_dynamic_model(score) == "deepseek:deepseek-v4-pro"


def test_eight_user_turns_and_complex_keyword_use_pro() -> None:
    messages = [HumanMessage(content=f"message {index}") for index in range(7)]
    messages.append(HumanMessage(content="请做完整实现"))
    score = score_conversation(messages)
    assert score.total == 2
    assert score.reasons == ("complex_keyword", "eight_user_turns")
```

- [ ] **步骤 2：运行并确认 routing 模块缺失失败**

运行：`cd apps/agent-server; ..\..\.venv\Scripts\python.exe -m pytest tests/agent/test_model_routing.py -v`

预期：collection 阶段 FAIL，因为 `app.agent.model_routing` 尚不存在。

- [ ] **步骤 3：实现确定性计分和 middleware**

```python
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from langchain.agents.middleware import ModelRequest, wrap_model_call
from langchain_core.messages import BaseMessage, HumanMessage

from app.agent.models import AgentRuntimeContext, ConcreteModelId


LONG_PROMPT = 600
VERY_LONG_PROMPT = 1500
ADVANCED_SCORE = 2
COMPLEX_KEYWORDS = ("架构", "重构", "详细分析", "规划", "推理", "比较", "完整实现")
CODE_PATTERN = re.compile(r"```|\b(def|class|function|import|SELECT|CREATE TABLE)\b|[{};]{2,}", re.I)


@dataclass(frozen=True)
class RouteScore:
    total: int
    reasons: tuple[str, ...]


def score_conversation(messages: list[BaseMessage]) -> RouteScore:
    users = [message for message in messages if isinstance(message, HumanMessage)]
    text = str(users[-1].content) if users else ""
    points = 0
    reasons: list[str] = []
    if len(text) > LONG_PROMPT:
        points += 1
        reasons.append("over_600_chars")
    if len(text) > VERY_LONG_PROMPT:
        points += 1
        reasons.append("over_1500_chars")
    if CODE_PATTERN.search(text):
        points += 2
        reasons.append("code")
    if any(keyword in text for keyword in COMPLEX_KEYWORDS):
        points += 1
        reasons.append("complex_keyword")
    if len(users) >= 8:
        points += 1
        reasons.append("eight_user_turns")
    return RouteScore(points, tuple(reasons))


def route_dynamic_model(score: RouteScore) -> ConcreteModelId:
    return "deepseek:deepseek-v4-pro" if score.total >= ADVANCED_SCORE else "deepseek:deepseek-v4-flash"


def create_model_router(models: dict[ConcreteModelId, Any], logger: Any):
    @wrap_model_call
    def route_model(request: ModelRequest, handler: Any):
        context = request.runtime.context
        requested = context.modelName if isinstance(context, AgentRuntimeContext) else "dynamic"
        score = score_conversation(list(request.messages))
        resolved = route_dynamic_model(score) if requested == "dynamic" else requested
        request.runtime.config.setdefault("metadata", {})["resolved_model"] = resolved
        logger.info(
            "model_routed",
            extra={"requested_model": requested, "resolved_model": resolved, "score": score.total, "reasons": score.reasons},
        )
        return handler(request.override(model=models[resolved]))
    return route_model
```

- [ ] **步骤 4：添加显式模型绕过 Auto 的 middleware 测试**

追加一个使用 `MagicMock` request 的测试，令 `runtime.context` 为 `AgentRuntimeContext(modelName="openai:gpt-5.4-mini-2026-03-17")`；断言 `override` 收到目录中的对应模型对象，metadata 收到 `resolved_model`。测试不得调用真实供应商。

- [ ] **步骤 5：运行路由测试并提交**

运行：`cd apps/agent-server; ..\..\.venv\Scripts\python.exe -m pytest tests/agent/test_model_routing.py -v`

预期：所有路由测试通过。

```powershell
git add apps/agent-server/app/agent/model_routing.py apps/agent-server/tests/agent/test_model_routing.py
git commit -m "feat(agent-server): route dynamic models"
```

### 任务 4：加载官方 Tavily 并让 MCP provider 独立降级

**文件：**
- 修改：`apps/agent-server/app/mcp/client.py`
- 修改：`apps/agent-server/app/agent/tool_loader.py`
- 替换草稿：`apps/agent-server/tests/agent/test_tool_loader.py`
- 创建：`apps/agent-server/tests/mcp/test_client.py`

- [ ] **步骤 1：为 Tavily 零参数构造和 MCP 部分失败编写失败测试**

```python
from unittest.mock import AsyncMock, patch

import pytest
from langchain_tavily import TavilySearch

from app.agent.tool_loader import load_enabled_tools


@pytest.mark.asyncio
async def test_tool_loader_constructs_official_tavily_without_options(registry) -> None:
    with patch("app.agent.tool_loader.TavilySearch", autospec=True) as tavily_type:
        tavily = tavily_type.return_value
        with patch("app.agent.tool_loader.load_mcp_tools", new=AsyncMock(return_value=([], []))):
            tools = await load_enabled_tools(registry)
    tavily_type.assert_called_once_with()
    assert tools == [tavily]


def test_real_tavily_schema_exposes_dynamic_search_options(monkeypatch) -> None:
    monkeypatch.setenv("TAVILY_API_KEY", "test-key")
    schema = TavilySearch().args_schema.model_json_schema()["properties"]
    assert {"query", "max_results", "topic", "include_answer", "search_depth"} <= schema.keys()
```

在 `tests/mcp/test_client.py` patch `MultiServerMCPClient`，让 provider `bad` 抛错、provider `good` 返回一个 tool；断言结果保留 good tool，并包含一条 provider ID 为 `bad` 的失败记录。

- [ ] **步骤 2：运行聚焦测试并确认失败**

运行：`cd apps/agent-server; ..\..\.venv\Scripts\python.exe -m pytest tests/agent/test_tool_loader.py tests/mcp/test_client.py -v`

预期：FAIL，因为当前 loader 只返回 MCP tools，且 MCP 加载是全有或全无。

- [ ] **步骤 3：实现按 provider 隔离的 MCP 加载**

```python
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class McpProviderFailure:
    provider_id: str
    error: str


async def load_mcp_tools(
    server_config: Mapping[str, Mapping[str, Any]],
) -> tuple[list[Any], list[McpProviderFailure]]:
    from langchain_mcp_adapters.client import MultiServerMCPClient

    tools: list[Any] = []
    failures: list[McpProviderFailure] = []
    for provider_id, config in server_config.items():
        try:
            async with MultiServerMCPClient({provider_id: dict(config)}) as client:
                tools.extend(await client.get_tools())
        except Exception as exc:
            failures.append(McpProviderFailure(provider_id, str(exc)))
    return tools, failures
```

更新 `load_enabled_tools`：必须精确实例化 `TavilySearch()`，加载 MCP providers，记录每个 `McpProviderFailure`，返回 `[tavily_search, *mcp_tools]`。不得向 Tavily constructor 传 `max_results`、`topic`、`include_answer`、`search_depth` 或自定义 `args_schema`。

- [ ] **步骤 4：运行 tool、permission 和 registry 测试**

运行：`cd apps/agent-server; ..\..\.venv\Scripts\python.exe -m pytest tests/agent/test_tool_loader.py tests/agent/test_permissions.py tests/mcp/test_client.py tests/tool_registry/test_reader.py -v`

预期：全部测试通过；interrupt policy 只由 registry tool snapshots 生成，因此不包含 Tavily。

- [ ] **步骤 5：提交工具加载行为**

```powershell
git add apps/agent-server/app/mcp/client.py apps/agent-server/app/agent/tool_loader.py apps/agent-server/tests/agent/test_tool_loader.py apps/agent-server/tests/mcp/test_client.py
git commit -m "feat(agent-server): add Tavily and resilient MCP tools"
```

### 任务 5：使用当前 API 构建 Deep Agent graph

**文件：**
- 修改：`apps/agent-server/app/agent/agent.py`
- 替换草稿：`apps/agent-server/tests/agent/test_agent_factory.py`

- [ ] **步骤 1：编写 factory 契约测试**

Patch `load_settings`、`create_model_catalog`、`load_enabled_tools`、`read_tool_registry`、`create_model_router` 和 `create_deep_agent`。断言调用结构精确如下：

```python
create_deep_agent.assert_called_once_with(
    model=models["deepseek:deepseek-v4-flash"],
    tools=tools,
    system_prompt="system prompt",
    middleware=[router],
    context_schema=AgentRuntimeContext,
    interrupt_on=interrupt_policy,
)
```

同时断言 settings 校验先于 Tavily/MCP tool 加载。

- [ ] **步骤 2：运行并确认旧 `instructions` 实现失败**

运行：`cd apps/agent-server; ..\..\.venv\Scripts\python.exe -m pytest tests/agent/test_agent_factory.py -v`

预期：FAIL，因为当前 factory 传入模型字符串、使用 `instructions`，并缺少 middleware/context。

- [ ] **步骤 3：围绕原生实例重建 `make_agent`**

在 `agent.py` 添加 `import logging`，并从前序任务导入 `DEFAULT_MODEL_ID`、`AgentRuntimeContext`、`create_model_catalog`、`create_model_router` 和 `load_settings`。函数实现为：

```python
async def make_agent(config: dict[str, Any] | None = None) -> Any:
    settings = load_settings()
    configure_tracing()
    models = create_model_catalog(settings)
    registry = read_tool_registry()
    tools = await load_enabled_tools(registry)
    interrupt_on = build_interrupt_policy(registry.enabled_tools())
    router = create_model_router(models, logging.getLogger("agent.model_routing"))
    return create_deep_agent(
        model=models[DEFAULT_MODEL_ID],
        tools=tools,
        system_prompt=load_system_prompt(),
        middleware=[router],
        context_schema=AgentRuntimeContext,
        interrupt_on=interrupt_on,
    )
```

移除 `get_model_name` 的所有 import 和调用。由于 MCP 加载是异步的，保留 async factory。

- [ ] **步骤 4：运行全部 agent 测试**

运行：`cd apps/agent-server; ..\..\.venv\Scripts\python.exe -m pytest tests/agent -v`

预期：所有 agent 测试通过，且没有网络调用。

- [ ] **步骤 5：提交 agent graph factory**

```powershell
git add apps/agent-server/app/agent/agent.py apps/agent-server/tests/agent/test_agent_factory.py
git commit -m "feat(agent-server): build configurable Deep Agent graph"
```

### 任务 6：添加独立 Title Graph

**文件：**
- 创建：`apps/agent-server/app/title/__init__.py`
- 创建：`apps/agent-server/app/title/graph.py`
- 创建：`apps/agent-server/tests/title/test_graph.py`

- [ ] **步骤 1：编写标题规范化、成功和 fallback 测试**

```python
import pytest
from langchain_core.messages import AIMessage, HumanMessage

from app.title.graph import generate_title, normalize_title


def test_normalize_title_removes_quotes_whitespace_and_caps_unicode() -> None:
    raw = '  "结构   分析 ' + "测" * 80 + '"  '
    title = normalize_title(raw)
    assert not title.startswith('"')
    assert "  " not in title
    assert len(title) == 60


@pytest.mark.asyncio
async def test_generate_title_uses_model_output(fake_model) -> None:
    fake_model.responses = [AIMessage(content='"RFEM 截面分析"')]
    assert await generate_title(fake_model, "分析 RFEM 截面") == "RFEM 截面分析"


@pytest.mark.asyncio
async def test_generate_title_retries_then_falls_back(fake_model) -> None:
    fake_model.responses = [RuntimeError("one"), RuntimeError("two")]
    source = "  请   帮我分析这个结构模型并给出详细建议  " + "长" * 40
    assert await generate_title(fake_model, source) == "请 帮我分析这个结构模型并给出详细建议 " + "长" * 20
    assert fake_model.call_count == 2
```

- [ ] **步骤 2：运行并确认 title 模块缺失**

运行：`cd apps/agent-server; ..\..\.venv\Scripts\python.exe -m pytest tests/title/test_graph.py -v`

预期：collection 阶段 FAIL，因为 `app.title.graph` 尚不存在。

- [ ] **步骤 3：实现无工具的 title StateGraph**

定义含 `messages: list[BaseMessage]`、`title: str` 和 `title_generated: bool` 的 `TitleState`。`generate_title` 总共尝试两次；`normalize_title` 压缩空白、去引号并限制 60 个字符；fallback 使用规范化后的首条用户消息并限制 40 个字符。

```python
async def make_title_graph(config: dict[str, Any] | None = None):
    settings = load_settings()
    model = ChatDeepSeek(
        model="deepseek-v4-flash",
        api_key=settings.deepseek_api_key,
        timeout=settings.model_timeout_seconds,
        max_retries=settings.model_max_retries,
    )

    async def title_node(state: TitleState) -> dict[str, object]:
        first_user = next(
            str(message.content) for message in state["messages"] if isinstance(message, HumanMessage)
        )
        return {
            "title": await generate_title(model, first_user),
            "title_generated": True,
        }

    builder = StateGraph(TitleState)
    builder.add_node("generate_title", title_node)
    builder.add_edge(START, "generate_title")
    builder.add_edge("generate_title", END)
    return builder.compile()
```

prompt 必须只要求标题文本、保持用户语言，并限制在 60 个 Unicode 字符内。该 graph 不得使用 `create_deep_agent`、tools 或 memory。

- [ ] **步骤 4：运行 title 测试**

运行：`cd apps/agent-server; ..\..\.venv\Scripts\python.exe -m pytest tests/title/test_graph.py -v`

预期：所有 title 测试通过。

- [ ] **步骤 5：提交 title graph**

```powershell
git add apps/agent-server/app/title apps/agent-server/tests/title
git commit -m "feat(agent-server): add thread title graph"
```

### 任务 7：启用结构化日志和可选 LangSmith

**文件：**
- 创建：`apps/agent-server/app/observability/logging.py`
- 修改：`apps/agent-server/app/observability/tracing.py`
- 创建：`apps/agent-server/app/agent/tool_observability.py`
- 修改：`apps/agent-server/app/agent/agent.py`
- 修改：`apps/agent-server/tests/agent/test_agent_factory.py`
- 创建：`apps/agent-server/tests/agent/test_tool_observability.py`
- 创建：`apps/agent-server/tests/observability/test_tracing.py`

- [ ] **步骤 1：为始终启用的日志和按需 tracing 编写测试**

测试 `configure_observability(settings_without_langsmith)` 只安装一个 JSON stream handler，且不设置 `LANGSMITH_TRACING`；含 key 的 settings 必须设置 `LANGSMITH_TRACING=true`、`LANGSMITH_API_KEY` 和 `LANGSMITH_PROJECT=opendesign-agent-server`。捕获一条 `logger.info("thread_updated", extra={"thread_id": "abc"})`，断言 JSON 包含 `event`、`thread_id`、`level` 和 `timestamp`，但不包含 API key 值。另用 async fake handler 测试 tool middleware：成功时依次记录 running/complete，异常时记录 running/error，两类结束记录都包含非负 `duration_ms` 和 `tool_name`。

- [ ] **步骤 2：运行并确认 observability 测试失败**

运行：`cd apps/agent-server; ..\..\.venv\Scripts\python.exe -m pytest tests/observability/test_tracing.py -v`

预期：FAIL，因为结构化日志尚不存在，tracing 仍是 no-op。

- [ ] **步骤 3：实现幂等 JSON logging 和 tracing 配置**

使用 `logging.Formatter` 把 record message 序列化为 `event`，保留允许的 extra fields，输出 ISO-8601 UTC timestamp，并明确过滤名称含 `key`、`token`、`authorization` 或 `header` 的字段。把 `configure_tracing()` 替换为 `configure_observability(settings)`，并同步修改 `agent.py` 的调用；该函数必须幂等，避免 LangGraph dev hot reload 重复添加 handler。只有 `settings.langsmith_api_key` 非空时才设置 LangSmith 环境变量。

- [ ] **步骤 4：实现 tool 调用日志 middleware**

```python
from __future__ import annotations

import logging
from time import perf_counter
from typing import Any

from langchain.agents.middleware import wrap_tool_call


def create_tool_observability(logger: logging.Logger):
    @wrap_tool_call
    async def log_tool_call(request: Any, handler: Any):
        tool_name = request.tool_call["name"]
        started = perf_counter()
        logger.info("tool_call", extra={"tool_name": tool_name, "tool_status": "running"})
        try:
            result = await handler(request)
        except Exception:
            logger.exception(
                "tool_call",
                extra={
                    "tool_name": tool_name,
                    "tool_status": "error",
                    "duration_ms": round((perf_counter() - started) * 1000, 2),
                },
            )
            raise
        logger.info(
            "tool_call",
            extra={
                "tool_name": tool_name,
                "tool_status": "complete",
                "duration_ms": round((perf_counter() - started) * 1000, 2),
            },
        )
        return result
    return log_tool_call
```

在 `agent.py` 创建 `tool_observability = create_tool_observability(logging.getLogger("agent.tools"))`，将 middleware 改为 `[router, tool_observability]`。同步更新 factory test 的精确断言。

- [ ] **步骤 5：运行 observability、tool 和 routing 测试**

运行：`cd apps/agent-server; ..\..\.venv\Scripts\python.exe -m pytest tests/observability/test_tracing.py tests/agent/test_tool_observability.py tests/agent/test_model_routing.py tests/agent/test_agent_factory.py -v`

预期：全部测试通过，model routing 日志保持结构化。

- [ ] **步骤 6：提交 observability**

```powershell
git add apps/agent-server/app/observability apps/agent-server/tests/observability apps/agent-server/app/agent/agent.py apps/agent-server/app/agent/tool_observability.py apps/agent-server/app/agent/tool_loader.py apps/agent-server/tests/agent/test_agent_factory.py apps/agent-server/tests/agent/test_tool_observability.py
git commit -m "feat(agent-server): add local and LangSmith observability"
```

### 任务 8：注册两个 Graph 并验证 Server 契约

**文件：**
- 修改：`apps/agent-server/langgraph.json`
- 创建：`apps/agent-server/tests/test_langgraph_config.py`

- [ ] **步骤 1：编写 config 契约测试**

```python
import json
from pathlib import Path


def test_langgraph_config_registers_agent_and_title() -> None:
    config = json.loads(Path("langgraph.json").read_text(encoding="utf-8"))
    assert config["graphs"] == {
        "agent": "./app/agent/agent.py:make_agent",
        "title": "./app/title/graph.py:make_title_graph",
    }
    assert config["env"] == ".env"
```

- [ ] **步骤 2：运行并确认单 graph 配置失败**

运行：`cd apps/agent-server; ..\..\.venv\Scripts\python.exe -m pytest tests/test_langgraph_config.py -v`

预期：FAIL，因为缺少 `title`。

- [ ] **步骤 3：注册两个 graph factory**

```json
{
  "dependencies": ["."],
  "graphs": {
    "agent": "./app/agent/agent.py:make_agent",
    "title": "./app/title/graph.py:make_title_graph"
  },
  "env": ".env"
}
```

- [ ] **步骤 4：运行完整后端测试**

运行：`cd apps/agent-server; ..\..\.venv\Scripts\python.exe -m pytest -v`

预期：全部测试通过；没有测试执行真实 OpenAI、DeepSeek、Tavily 或 MCP 网络调用。

- [ ] **步骤 5：执行真实 key 的 server smoke check**

仅在被忽略的 `.env` 中填入三个必需 key 后运行：`cd apps/agent-server; ..\..\.venv\Scripts\langgraph.exe dev --host 127.0.0.1 --port 2024`

预期 30 秒内：`GET http://127.0.0.1:2024/ok` 返回 HTTP 200，并通过 `/assistants/agent` 与 `/assistants/title` 确认两个 graph。检查后停止进程。若 key 仍有意保持为空，将该 smoke 步骤记录为受凭据阻塞，不得放宽启动校验。`/info` 只用于确认 LangGraph server 版本，不用于列举 graphs。

- [ ] **步骤 6：提交 graph 注册**

```powershell
git add apps/agent-server/langgraph.json apps/agent-server/tests/test_langgraph_config.py
git commit -m "feat(agent-server): register agent and title graphs"
```

## 后端完成门禁

- [ ] 从 `apps/agent-server` 运行 `python -m pytest -v` 全部通过。
- [ ] `python -m pip check` 不报告依赖损坏。
- [ ] `git diff --check` 不报告空白错误。
- [ ] `.env` 未被暂存，Git 中没有 secret。
- [ ] `TavilySearch` 使用零 constructor 参数实例化。
- [ ] `create_deep_agent` 收到 chat model 实例和 `system_prompt`，绝不接收 DeepSeek provider 字符串或 `instructions`。
- [ ] 提供真实 key 时，server 暴露 `agent` 和 `title` 两个 graphs。
