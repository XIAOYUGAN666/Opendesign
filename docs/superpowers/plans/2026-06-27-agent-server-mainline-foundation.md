# Agent Server 主线基础实施计划

> **给 agentic workers：** 必须使用子技能 `superpowers:subagent-driven-development`（推荐）或 `superpowers:executing-plans`，按任务逐项执行本计划。所有步骤使用 checkbox（`- [ ]`）语法方便跟踪。

**目标：** 用通过 `create_deep_agent(...)` 组装的官方 Deep Agents 主线替换当前 `agent` graph entry。

**架构：** `apps/agent-server` 成为一个 LangGraph graph application，它导出的 `agent` 就是 Deep Agents 主线。Opendesign 专属代码只保留为一层很薄的参数组装：model allowlist、runtime context、tools、MCP adapter tools、skills、subagents、backend、`interrupt_on` 和 structured artifacts。

**技术栈：** Python 3.12.10、uv、Deep Agents、LangChain 1.x、LangGraph Agent Server、LangSmith、`langchain-openai`、`langchain-deepseek`、`langchain-mcp-adapters`、Pydantic v2、pytest。

---

## 范围检查

本计划不删除旧 governance/workflow 文件。它先让新的 mainline 成为 `langgraph.json` 的 `agent` 目标，并增加测试证明新目标不再经过 `create_governance_graph`。

删除旧 `software_*`、`workspace_file`、RFEM defaults 和 workflow profile schema 的工作放在 `2026-06-27-mainline-cleanup-eval-acceptance.md`。

## 文件结构

- 新建：`apps/agent-server/.python-version`
- 修改：`apps/agent-server/pyproject.toml`
- 修改：`apps/agent-server/.env.example`
- 修改：`apps/agent-server/langgraph.json`
- 修改：`apps/agent-server/app/settings.py`
- 新建：`apps/agent-server/app/agent/mainline/__init__.py`
- 新建：`apps/agent-server/app/agent/mainline/schemas.py`
- 新建：`apps/agent-server/app/agent/mainline/models.py`
- 新建：`apps/agent-server/app/agent/mainline/permissions.py`
- 新建：`apps/agent-server/app/agent/mainline/mcp.py`
- 新建：`apps/agent-server/app/agent/mainline/tools.py`
- 新建：`apps/agent-server/app/agent/mainline/subagents.py`
- 新建：`apps/agent-server/app/agent/mainline/params.py`
- 新建：`apps/agent-server/app/agent/mainline/agent.py`
- 新建：`apps/agent-server/tests/agent/mainline/test_models.py`
- 新建：`apps/agent-server/tests/agent/mainline/test_permissions.py`
- 新建：`apps/agent-server/tests/agent/mainline/test_mcp.py`
- 新建：`apps/agent-server/tests/agent/mainline/test_params.py`
- 新建：`apps/agent-server/tests/agent/mainline/test_agent_export.py`
- 修改：`apps/agent-server/tests/test_langgraph_config.py`

## 任务 1：锁定 Agent Server 运行时基线

**文件：**
- 新建：`apps/agent-server/.python-version`
- 修改：`apps/agent-server/pyproject.toml`
- 修改：`apps/agent-server/.env.example`

- [ ] **步骤 1：写依赖基线测试**

新建 `apps/agent-server/tests/agent/mainline/test_dependency_baseline.py`：

```python
from pathlib import Path

import tomllib


def test_python_version_is_pinned_to_project_baseline() -> None:
    assert Path(".python-version").read_text(encoding="utf-8").strip() == "3.12.10"


def test_agent_server_dependencies_are_official_mainline_only() -> None:
    data = tomllib.loads(Path("pyproject.toml").read_text(encoding="utf-8"))
    deps = set(data["project"]["dependencies"])
    joined = "\n".join(sorted(deps))

    for required in (
        "deepagents==0.6.10",
        "langchain>=1.0,<2.0",
        "langchain-core>=1.0,<2.0",
        "langgraph-cli[inmem]>=0.4,<0.5",
        "langgraph-sdk",
        "langchain-mcp-adapters>=0.3,<0.4",
        "langsmith>=0.3.0",
        "langchain-deepseek",
        "langchain-openai",
    ):
        assert required in deps

    assert "fastmcp" not in joined.lower()
    assert "dlubal" not in joined.lower()
    assert "langchain-anthropic" not in joined.lower()
    assert "openrouter" not in joined.lower()
    assert "litellm" not in joined.lower()
```

- [ ] **步骤 2：运行基线测试，确认先失败**

运行：

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run pytest tests/agent/mainline/test_dependency_baseline.py -q
```

预期：失败，因为 `.python-version` 不存在，且 `langgraph-sdk` 可能缺失。

- [ ] **步骤 3：增加 `.python-version` 并对齐依赖**

新建 `apps/agent-server/.python-version`：

```txt
3.12.10
```

更新 `apps/agent-server/pyproject.toml` 的 dependencies，确保列表包含：

```toml
dependencies = [
  "deepagents==0.6.10",
  "langchain>=1.0,<2.0",
  "langchain-core>=1.0,<2.0",
  "langchain-deepseek",
  "langchain-openai",
  "langchain-mcp-adapters>=0.3,<0.4",
  "langgraph-cli[inmem]>=0.4,<0.5",
  "langgraph-sdk",
  "langsmith>=0.3.0",
  "pydantic>=2.8.0",
  "PyYAML>=6.0.0",
  "pytest>=8.2.0",
  "pytest-asyncio>=0.23.0",
  "tzdata>=2024.1"
]
```

除非后续任务新增一个带通过测试的 retriever tool 并实际 import `langchain-tavily`，否则本 MVP 依赖集中删除 `langchain-tavily`。

- [ ] **步骤 4：更新本地环境变量示例**

替换 `apps/agent-server/.env.example`：

```env
OPENAI_API_KEY=
DEEPSEEK_API_KEY=

LANGSMITH_TRACING=true
LANGSMITH_API_KEY=
LANGSMITH_PROJECT=opendesign-mainline-local
LANGSMITH_ENDPOINT=
LANGSMITH_WORKSPACE_ID=

OPENDESIGN_ENABLED_MODEL_IDS=openai:gpt-5.4-mini-2026-03-17,openai:gpt-5.4-nano-2026-03-17
OPENDESIGN_DEFAULT_MODEL_ID=openai:gpt-5.4-mini-2026-03-17
OPENDESIGN_ENABLE_DEEPSEEK=false

OPENDESIGN_MCP_SERVER_CONFIG_PATH=%APPDATA%/OpenDesign/mcp-server-config/current.json
```

- [ ] **步骤 5：同步 lock 并运行基线测试**

运行：

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv lock
uv run pytest tests/agent/mainline/test_dependency_baseline.py -q
```

预期：测试通过，并且只更新本 uv project 的 `uv.lock`。

- [ ] **步骤 6：提交**

运行：

```powershell
git add apps/agent-server/.python-version apps/agent-server/pyproject.toml apps/agent-server/uv.lock apps/agent-server/.env.example apps/agent-server/tests/agent/mainline/test_dependency_baseline.py
git commit -m "chore(agent-server): pin mainline runtime dependencies"
```

## 任务 2：定义 Runtime Context 和 Artifact Schema

**文件：**
- 新建：`apps/agent-server/app/agent/mainline/schemas.py`
- 新建：`apps/agent-server/tests/agent/mainline/test_schemas.py`

- [ ] **步骤 1：写 schema 测试**

新建 `apps/agent-server/tests/agent/mainline/test_schemas.py`：

```python
from pydantic import ValidationError

from app.agent.mainline.schemas import (
    Assumption,
    MainlineArtifact,
    MainlineRuntimeContext,
)


def test_runtime_context_uses_server_default_model_when_missing() -> None:
    context = MainlineRuntimeContext()
    assert context.model is None
    assert context.reasoning_effort is None
    assert context.locale == "zh-CN"


def test_runtime_context_rejects_frontend_tool_decisions() -> None:
    try:
        MainlineRuntimeContext(skills=["rfem"], tools=["delete_object"])  # type: ignore[call-arg]
    except ValidationError as exc:
        assert "extra_forbidden" in str(exc)
    else:
        raise AssertionError("runtime context accepted forbidden frontend decisions")


def test_artifact_requires_auditable_assumptions() -> None:
    artifact = MainlineArtifact(
        known_facts=["thread contains a user request"],
        missing_facts=["project file path"],
        assumptions=[
            Assumption(
                claim="Use engineering_default because no project file is visible.",
                source="engineering_default",
                why_used="The request can safely proceed as a planning artifact.",
                confidence="medium",
                risk="The plan may need adjustment after project files are connected.",
                needs_verification=True,
            )
        ],
        risks=["Context may be incomplete."],
        next_actions=["Connect workspace files before executing side-effect tools."],
    )
    assert artifact.assumptions[0].source == "engineering_default"
```

- [ ] **步骤 2：运行 schema 测试，确认先失败**

运行：

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run pytest tests/agent/mainline/test_schemas.py -q
```

预期：失败，因为 `app.agent.mainline.schemas` 不存在。

- [ ] **步骤 3：实现 schemas**

新建空包标记文件 `apps/agent-server/app/agent/mainline/__init__.py`。

新建 `apps/agent-server/app/agent/mainline/schemas.py`：

```python
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


ModelId = Literal[
    "openai:gpt-5.4-2026-03-05",
    "openai:gpt-5.4-mini-2026-03-17",
    "openai:gpt-5.4-nano-2026-03-17",
    "deepseek:deepseek-v4-flash",
    "deepseek:deepseek-v4-pro",
]

ReasoningEffort = Literal["none", "low", "medium", "high", "xhigh", "max"]


class MainlineRuntimeContext(BaseModel):
    model_config = ConfigDict(extra="forbid")

    model: ModelId | None = None
    reasoning_effort: ReasoningEffort | None = None
    current_date: str | None = None
    timezone: str = "Asia/Shanghai"
    locale: str = "zh-CN"
    user_id: str | None = None
    tenant_id: str | None = None
    project_id: str | None = None
    workspace_id: str | None = None
    thread_id: str | None = None
    user_role: str | None = None
    active_document_id: str | None = None
    selection_summary: str | None = None
    enabled_mcp_servers: tuple[str, ...] = ()
    feature_flags: tuple[str, ...] = ()


class Assumption(BaseModel):
    model_config = ConfigDict(extra="forbid")

    claim: str
    source: Literal[
        "thread_state",
        "skill",
        "file",
        "memory",
        "tool",
        "retriever",
        "engineering_default",
    ]
    why_used: str
    confidence: Literal["low", "medium", "high"]
    risk: str
    needs_verification: bool = True


class Citation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source: str
    locator: str | None = None
    quote: str | None = None
    confidence: Literal["low", "medium", "high"] = "medium"


class MainlineArtifact(BaseModel):
    model_config = ConfigDict(extra="forbid")

    known_facts: list[str] = Field(default_factory=list)
    missing_facts: list[str] = Field(default_factory=list)
    assumptions: list[Assumption] = Field(default_factory=list)
    citations: list[Citation] = Field(default_factory=list)
    plan: list[str] = Field(default_factory=list)
    risks: list[str] = Field(default_factory=list)
    approval_required_actions: list[str] = Field(default_factory=list)
    next_actions: list[str] = Field(default_factory=list)
```

- [ ] **步骤 4：运行 schema 测试**

运行：

```powershell
uv run pytest tests/agent/mainline/test_schemas.py -q
```

预期：3 个测试通过。

- [ ] **步骤 5：提交**

运行：

```powershell
git add apps/agent-server/app/agent/mainline/__init__.py apps/agent-server/app/agent/mainline/schemas.py apps/agent-server/tests/agent/mainline/test_schemas.py
git commit -m "feat(agent-server): add mainline runtime schemas"
```

## 任务 3：实现模型 allowlist 和 reasoning 校验

**文件：**
- 新建：`apps/agent-server/app/agent/mainline/models.py`
- 修改：`apps/agent-server/app/settings.py`
- 新建：`apps/agent-server/tests/agent/mainline/test_models.py`

- [ ] **步骤 1：写模型 allowlist 测试**

新建 `apps/agent-server/tests/agent/mainline/test_models.py`：

```python
import logging

import pytest

from app.agent.mainline.models import (
    DEFAULT_MODEL_ID,
    MODEL_IDS,
    ModelSelection,
    create_enabled_model_catalog,
    resolve_model_selection,
)
from app.agent.mainline.schemas import MainlineRuntimeContext
from app.settings import Settings


SETTINGS = Settings(
    deepseek_api_key="deepseek",
    openai_api_key="openai",
    langsmith_api_key=None,
    langsmith_project="opendesign-mainline-local",
    langsmith_endpoint=None,
    langsmith_workspace_id=None,
    enabled_model_ids=("openai:gpt-5.4-mini-2026-03-17",),
    default_model_id="openai:gpt-5.4-mini-2026-03-17",
)


def test_model_ids_match_spec_order() -> None:
    assert MODEL_IDS == (
        "openai:gpt-5.4-2026-03-05",
        "openai:gpt-5.4-mini-2026-03-17",
        "openai:gpt-5.4-nano-2026-03-17",
        "deepseek:deepseek-v4-flash",
        "deepseek:deepseek-v4-pro",
    )
    assert DEFAULT_MODEL_ID == "openai:gpt-5.4-mini-2026-03-17"


def test_enabled_catalog_uses_server_enabled_subset() -> None:
    catalog = create_enabled_model_catalog(SETTINGS)
    assert tuple(catalog) == ("openai:gpt-5.4-mini-2026-03-17",)


def test_missing_selection_uses_server_default() -> None:
    selection = resolve_model_selection(MainlineRuntimeContext(), SETTINGS, logging.getLogger("test"))
    assert selection == ModelSelection(model="openai:gpt-5.4-mini-2026-03-17", reasoning_effort=None)


def test_disabled_model_falls_back_to_default_and_records_metadata(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO)
    selection = resolve_model_selection(
        MainlineRuntimeContext(model="deepseek:deepseek-v4-pro"),
        SETTINGS,
        logging.getLogger("test"),
    )
    assert selection.model == "openai:gpt-5.4-mini-2026-03-17"
    assert "model_selection_fallback" in caplog.text


def test_openai_reasoning_effort_is_validated() -> None:
    selection = resolve_model_selection(
        MainlineRuntimeContext(
            model="openai:gpt-5.4-nano-2026-03-17",
            reasoning_effort="xhigh",
        ),
        Settings(
            **{
                **SETTINGS.__dict__,
                "enabled_model_ids": ("openai:gpt-5.4-nano-2026-03-17",),
                "default_model_id": "openai:gpt-5.4-nano-2026-03-17",
            }
        ),
        logging.getLogger("test"),
    )
    assert selection.reasoning_effort is None
```

- [ ] **步骤 2：运行测试，确认先失败**

运行：

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run pytest tests/agent/mainline/test_models.py -q
```

预期：失败，因为 `mainline.models` 和新的 `Settings` 字段不存在。

- [ ] **步骤 3：扩展 settings**

更新 `apps/agent-server/app/settings.py`，让 `Settings` 包含：

```python
@dataclass(frozen=True)
class Settings:
    deepseek_api_key: str
    openai_api_key: str
    tavily_api_key: str | None = None
    langsmith_api_key: str | None = None
    langsmith_project: str = "opendesign-mainline-local"
    langsmith_endpoint: str | None = None
    langsmith_workspace_id: str | None = None
    enabled_model_ids: tuple[str, ...] = ("openai:gpt-5.4-mini-2026-03-17",)
    default_model_id: str = "openai:gpt-5.4-mini-2026-03-17"
    model_timeout_seconds: float = 60.0
    model_max_retries: int = 2
```

在 `load_settings()` 中，把 `OPENDESIGN_ENABLED_MODEL_IDS` 解析为逗号分隔的 tuple，把 `OPENDESIGN_DEFAULT_MODEL_ID` 解析为字符串。继续要求 `OPENAI_API_KEY`；只有当 `OPENDESIGN_ENABLE_DEEPSEEK=true` 时才要求 `DEEPSEEK_API_KEY`。

- [ ] **步骤 4：实现 `mainline.models`**

新建 `apps/agent-server/app/agent/mainline/models.py`，包含这些公开函数：

```python
from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

from langchain.agents.middleware import AgentMiddleware, ModelRequest
from langchain.chat_models import init_chat_model

from app.agent.mainline.schemas import MainlineRuntimeContext, ModelId, ReasoningEffort
from app.settings import Settings


MODEL_IDS: tuple[ModelId, ...] = (
    "openai:gpt-5.4-2026-03-05",
    "openai:gpt-5.4-mini-2026-03-17",
    "openai:gpt-5.4-nano-2026-03-17",
    "deepseek:deepseek-v4-flash",
    "deepseek:deepseek-v4-pro",
)
DEFAULT_MODEL_ID: ModelId = "openai:gpt-5.4-mini-2026-03-17"

OPENAI_EFFORTS: dict[ModelId, set[ReasoningEffort]] = {
    "openai:gpt-5.4-2026-03-05": {"none", "low", "medium", "high", "xhigh"},
    "openai:gpt-5.4-mini-2026-03-17": {"none", "low", "medium", "high", "xhigh"},
    "openai:gpt-5.4-nano-2026-03-17": {"none", "low", "medium", "high"},
    "deepseek:deepseek-v4-flash": set(),
    "deepseek:deepseek-v4-pro": set(),
}


@dataclass(frozen=True)
class ModelSelection:
    model: ModelId
    reasoning_effort: ReasoningEffort | None


def create_enabled_model_catalog(settings: Settings) -> dict[ModelId, Any]:
    return {
        model_id: create_model(model_id, settings)
        for model_id in MODEL_IDS
        if model_id in settings.enabled_model_ids
    }


def create_model(model_id: ModelId, settings: Settings) -> Any:
    provider, model_name = model_id.split(":", maxsplit=1)
    kwargs: dict[str, Any] = {
        "model": model_name,
        "timeout": settings.model_timeout_seconds,
        "max_retries": settings.model_max_retries,
    }
    if provider == "openai":
        kwargs["api_key"] = settings.openai_api_key
    if provider == "deepseek":
        kwargs["api_key"] = settings.deepseek_api_key
    return init_chat_model(f"{provider}:{model_name}", **kwargs)


def resolve_model_selection(
    context: MainlineRuntimeContext,
    settings: Settings,
    logger: logging.Logger,
) -> ModelSelection:
    enabled = tuple(model for model in MODEL_IDS if model in settings.enabled_model_ids)
    default = settings.default_model_id if settings.default_model_id in enabled else DEFAULT_MODEL_ID
    requested = context.model
    model = requested if requested in enabled else default
    if requested is not None and requested != model:
        logger.info(
            "model_selection_fallback",
            extra={"requested_model": requested, "resolved_model": model},
        )
    effort = context.reasoning_effort
    allowed_efforts = OPENAI_EFFORTS.get(model, set())
    if effort not in allowed_efforts:
        effort = None
    return ModelSelection(model=model, reasoning_effort=effort)


class RuntimeModelMiddleware(AgentMiddleware):
    tools = ()

    def __init__(self, models: dict[ModelId, Any], settings: Settings, logger: logging.Logger) -> None:
        self.models = models
        self.settings = settings
        self.logger = logger

    def _override_request(self, request: ModelRequest) -> ModelRequest:
        context = request.runtime.context
        runtime_context = context if isinstance(context, MainlineRuntimeContext) else MainlineRuntimeContext()
        selection = resolve_model_selection(runtime_context, self.settings, self.logger)
        model = self.models[selection.model]
        request.runtime.config.setdefault("metadata", {})["context.model"] = selection.model
        if selection.reasoning_effort is not None:
            request.runtime.config.setdefault("metadata", {})["context.reasoning_effort"] = selection.reasoning_effort
        return request.override(model=model)

    def wrap_model_call(self, request: ModelRequest, handler: Any) -> Any:
        return handler(self._override_request(request))

    async def awrap_model_call(self, request: ModelRequest, handler: Any) -> Any:
        return await handler(self._override_request(request))
```

- [ ] **步骤 5：运行模型测试**

运行：

```powershell
uv run pytest tests/agent/mainline/test_models.py -q
```

预期：5 个测试通过。

- [ ] **步骤 6：提交**

运行：

```powershell
git add apps/agent-server/app/settings.py apps/agent-server/app/agent/mainline/models.py apps/agent-server/tests/agent/mainline/test_models.py
git commit -m "feat(agent-server): add allowlisted runtime model selection"
```

## 任务 4：定义权限和 HITL 策略

**文件：**
- 新建：`apps/agent-server/app/agent/mainline/permissions.py`
- 新建：`apps/agent-server/tests/agent/mainline/test_permissions.py`

- [ ] **步骤 1：写权限测试**

新建 `apps/agent-server/tests/agent/mainline/test_permissions.py`：

```python
from app.agent.mainline.permissions import SIDE_EFFECT_TOOL_PREFIXES, create_interrupt_on


def test_side_effect_tools_require_official_decisions() -> None:
    interrupt_on = create_interrupt_on(
        [
            "read_workspace_file",
            "dlubal_rfem_get_active_model_info",
            "dlubal_rfem_update_object",
            "dlubal_rfem_delete_object",
            "write_file",
        ]
    )

    assert "read_workspace_file" not in interrupt_on
    assert "dlubal_rfem_get_active_model_info" not in interrupt_on
    assert interrupt_on["dlubal_rfem_update_object"]["allowed_decisions"] == [
        "approve",
        "edit",
        "reject",
    ]
    assert interrupt_on["dlubal_rfem_delete_object"]["allowed_decisions"] == [
        "approve",
        "reject",
    ]
    assert interrupt_on["write_file"] is True


def test_side_effect_prefixes_are_explicit() -> None:
    assert "dlubal_rfem_update_" in SIDE_EFFECT_TOOL_PREFIXES
    assert "dlubal_rfem_delete_" in SIDE_EFFECT_TOOL_PREFIXES
    assert "dlubal_rfem_run_" in SIDE_EFFECT_TOOL_PREFIXES
```

- [ ] **步骤 2：运行测试，确认先失败**

运行：

```powershell
uv run pytest tests/agent/mainline/test_permissions.py -q
```

预期：失败，因为 `permissions.py` 不存在。

- [ ] **步骤 3：实现权限映射**

新建 `apps/agent-server/app/agent/mainline/permissions.py`：

```python
from __future__ import annotations

from typing import Any


SIDE_EFFECT_TOOL_PREFIXES = (
    "dlubal_rfem_create_",
    "dlubal_rfem_update_",
    "dlubal_rfem_delete_",
    "dlubal_rfem_run_",
    "dlubal_rfem_close_",
    "write_",
    "edit_",
)

DESTRUCTIVE_TOOL_PREFIXES = (
    "dlubal_rfem_delete_",
    "dlubal_rfem_close_",
)


def create_interrupt_on(tool_names: list[str]) -> dict[str, Any]:
    interrupt_on: dict[str, Any] = {}
    for name in tool_names:
        if name in {"write_file", "edit_file"}:
            interrupt_on[name] = True
            continue
        if any(name.startswith(prefix) for prefix in DESTRUCTIVE_TOOL_PREFIXES):
            interrupt_on[name] = {"allowed_decisions": ["approve", "reject"]}
            continue
        if any(name.startswith(prefix) for prefix in SIDE_EFFECT_TOOL_PREFIXES):
            interrupt_on[name] = {"allowed_decisions": ["approve", "edit", "reject"]}
    return interrupt_on
```

- [ ] **步骤 4：运行权限测试**

运行：

```powershell
uv run pytest tests/agent/mainline/test_permissions.py -q
```

预期：2 个测试通过。

- [ ] **步骤 5：提交**

运行：

```powershell
git add apps/agent-server/app/agent/mainline/permissions.py apps/agent-server/tests/agent/mainline/test_permissions.py
git commit -m "feat(agent-server): map side effect tools to hitl policy"
```

## 任务 5：只从官方 Server Config 加载 MCP Tools

**文件：**
- 新建：`apps/agent-server/app/agent/mainline/mcp.py`
- 新建：`apps/agent-server/tests/agent/mainline/test_mcp.py`

- [ ] **步骤 1：写 MCP 边界测试**

新建 `apps/agent-server/tests/agent/mainline/test_mcp.py`：

```python
import json
from pathlib import Path

import pytest

from app.agent.mainline.mcp import McpServerConfigError, read_mcp_server_config


def test_reads_only_official_http_config(tmp_path: Path) -> None:
    path = tmp_path / "mcp.json"
    path.write_text(
        json.dumps(
            {
                "servers": {
                    "dlubal-rfem": {
                        "transport": "http",
                        "url": "http://127.0.0.1:8765/mcp",
                        "enabled": True,
                        "tools": ["dlubal_rfem_health_check"],
                    }
                }
            }
        ),
        encoding="utf-8",
    )

    config = read_mcp_server_config(path)

    assert config == {
        "dlubal-rfem": {
            "transport": "http",
            "url": "http://127.0.0.1:8765/mcp",
        }
    }


def test_rejects_process_fields(tmp_path: Path) -> None:
    path = tmp_path / "mcp.json"
    path.write_text(
        json.dumps(
            {
                "servers": {
                    "bad": {
                        "transport": "http",
                        "url": "http://127.0.0.1:8765/mcp",
                        "command": "uv",
                    }
                }
            }
        ),
        encoding="utf-8",
    )

    with pytest.raises(McpServerConfigError, match="forbidden"):
        read_mcp_server_config(path)


def test_missing_config_returns_empty_mapping(tmp_path: Path) -> None:
    assert read_mcp_server_config(tmp_path / "missing.json") == {}
```

- [ ] **步骤 2：运行测试，确认先失败**

运行：

```powershell
uv run pytest tests/agent/mainline/test_mcp.py -q
```

预期：失败，因为 `mainline.mcp` 不存在。

- [ ] **步骤 3：实现官方 config reader**

新建 `apps/agent-server/app/agent/mainline/mcp.py`：

```python
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from langchain_mcp_adapters.client import MultiServerMCPClient


FORBIDDEN_SERVER_FIELDS = {"command", "cwd", "env", "port", "process", "endpointRegistry"}


class McpServerConfigError(ValueError):
    pass


def read_mcp_server_config(path: Path) -> dict[str, dict[str, str]]:
    if not path.exists():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    servers = data.get("servers", {})
    if not isinstance(servers, dict):
        raise McpServerConfigError("servers must be an object")

    config: dict[str, dict[str, str]] = {}
    for name, raw in servers.items():
        if not isinstance(raw, dict):
            raise McpServerConfigError(f"{name} config must be an object")
        forbidden = FORBIDDEN_SERVER_FIELDS.intersection(raw)
        if forbidden:
            raise McpServerConfigError(f"{name} contains forbidden process fields: {sorted(forbidden)}")
        if raw.get("enabled") is False:
            continue
        transport = raw.get("transport")
        url = raw.get("url")
        if transport != "http" or not isinstance(url, str) or not url.endswith("/mcp"):
            raise McpServerConfigError(f"{name} must provide official http /mcp config")
        config[str(name)] = {"transport": "http", "url": url}
    return config


async def load_mcp_tools(server_config: dict[str, dict[str, str]]) -> list[Any]:
    if not server_config:
        return []
    client = MultiServerMCPClient(server_config)
    return list(await client.get_tools())
```

- [ ] **步骤 4：运行 MCP 测试**

运行：

```powershell
uv run pytest tests/agent/mainline/test_mcp.py -q
```

预期：3 个测试通过。

- [ ] **步骤 5：提交**

运行：

```powershell
git add apps/agent-server/app/agent/mainline/mcp.py apps/agent-server/tests/agent/mainline/test_mcp.py
git commit -m "feat(agent-server): load mcp tools from official config"
```

## 任务 6：组装 Deep Agents 参数

**文件：**
- 新建：`apps/agent-server/app/agent/mainline/tools.py`
- 新建：`apps/agent-server/app/agent/mainline/subagents.py`
- 新建：`apps/agent-server/app/agent/mainline/params.py`
- 新建：`apps/agent-server/tests/agent/mainline/test_params.py`

- [ ] **步骤 1：写参数组装测试**

新建 `apps/agent-server/tests/agent/mainline/test_params.py`：

```python
import logging

import pytest
from langchain_core.tools import tool

from app.agent.mainline.params import assemble_mainline_params
from app.settings import Settings


@tool
def read_status() -> str:
    """Read local test status."""
    return "ok"


SETTINGS = Settings(
    deepseek_api_key="deepseek",
    openai_api_key="openai",
    langsmith_api_key=None,
    langsmith_project="opendesign-mainline-local",
    langsmith_endpoint=None,
    langsmith_workspace_id=None,
    enabled_model_ids=("openai:gpt-5.4-mini-2026-03-17",),
    default_model_id="openai:gpt-5.4-mini-2026-03-17",
)


@pytest.mark.asyncio
async def test_params_include_official_deep_agent_kwargs(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_load_mcp_tools(_config):
        return [read_status]

    monkeypatch.setattr("app.agent.mainline.params.load_mcp_tools", fake_load_mcp_tools)

    params = await assemble_mainline_params(
        settings=SETTINGS,
        mcp_server_config={"test": {"transport": "http", "url": "http://127.0.0.1:8765/mcp"}},
        logger=logging.getLogger("test"),
    )

    assert params["model"] is not None
    assert read_status in params["tools"]
    assert params["context_schema"].__name__ == "MainlineRuntimeContext"
    assert "response_format" in params
    assert "interrupt_on" in params
    assert "skills" in params
    assert "backend" in params
```

- [ ] **步骤 2：运行测试，确认先失败**

运行：

```powershell
uv run pytest tests/agent/mainline/test_params.py -q
```

预期：失败，因为 `params.py` 不存在。

- [ ] **步骤 3：创建 native tools**

新建 `apps/agent-server/app/agent/mainline/tools.py`：

```python
from __future__ import annotations

from langchain_core.tools import tool


@tool
def read_context_status() -> str:
    """Read the current mainline context acquisition status."""
    return "Context acquisition is available through thread state, skills, files, memory, read-only tools, MCP read tools, and retriever tools when configured."


@tool
def search_project_knowledge(query: str) -> str:
    """Search configured project knowledge sources for relevant context.

    Args:
        query: A concise search query for project or specification knowledge.
    """
    return "No retriever index is configured in this local MVP. Continue with auditable assumptions and cite this tool result."


def create_native_tools() -> list:
    return [read_context_status, search_project_knowledge]
```

- [ ] **步骤 4：创建 subagent 声明**

新建 `apps/agent-server/app/agent/mainline/subagents.py`：

```python
from __future__ import annotations


def create_subagents() -> list[dict]:
    return [
        {
            "name": "context-researcher",
            "description": "Inspect available context sources and return a concise evidence summary.",
            "system_prompt": "Use only available context sources. Return known facts, missing facts, assumptions, citations, and risks.",
        }
    ]
```

- [ ] **步骤 5：创建 params assembler**

新建 `apps/agent-server/app/agent/mainline/params.py`：

```python
from __future__ import annotations

import logging
from typing import Any

from deepagents.backends import StateBackend

from app.agent.mainline.mcp import load_mcp_tools
from app.agent.mainline.models import RuntimeModelMiddleware, create_enabled_model_catalog
from app.agent.mainline.permissions import create_interrupt_on
from app.agent.mainline.schemas import MainlineArtifact, MainlineRuntimeContext
from app.agent.mainline.subagents import create_subagents
from app.agent.mainline.tools import create_native_tools
from app.settings import Settings


SYSTEM_PROMPT = """You are the Opendesign production mainline agent.
Use Deep Agents planning, skills, files, subagents, tools, and HITL.
Prefer context acquisition before interrupting the user.
Only interrupt for user-owned decisions, missing MCP server availability, authorization, or side-effect approval.
Return structured artifacts with known facts, missing facts, assumptions, citations, risks, approval-required actions, and next actions."""


async def assemble_mainline_params(
    *,
    settings: Settings,
    mcp_server_config: dict[str, dict[str, str]],
    logger: logging.Logger,
) -> dict[str, Any]:
    models = create_enabled_model_catalog(settings)
    native_tools = create_native_tools()
    mcp_tools = await load_mcp_tools(mcp_server_config)
    tools = [*native_tools, *mcp_tools]
    tool_names = [str(getattr(tool, "name", "")) for tool in tools]

    return {
        "model": models[settings.default_model_id],
        "tools": tools,
        "system_prompt": SYSTEM_PROMPT,
        "middleware": [RuntimeModelMiddleware(models, settings, logger)],
        "subagents": create_subagents(),
        "backend": lambda runtime: StateBackend(runtime),
        "skills": ["./app/agent/skills"],
        "interrupt_on": create_interrupt_on(tool_names),
        "response_format": MainlineArtifact,
        "context_schema": MainlineRuntimeContext,
    }
```

- [ ] **步骤 6：运行 params 测试**

运行：

```powershell
uv run pytest tests/agent/mainline/test_params.py -q
```

预期：1 个测试通过。

- [ ] **步骤 7：提交**

运行：

```powershell
git add apps/agent-server/app/agent/mainline/tools.py apps/agent-server/app/agent/mainline/subagents.py apps/agent-server/app/agent/mainline/params.py apps/agent-server/tests/agent/mainline/test_params.py
git commit -m "feat(agent-server): assemble create_deep_agent parameters"
```

## 任务 7：导出官方 Agent Graph

**文件：**
- 新建：`apps/agent-server/app/agent/mainline/agent.py`
- 修改：`apps/agent-server/langgraph.json`
- 修改：`apps/agent-server/tests/test_langgraph_config.py`
- 新建：`apps/agent-server/tests/agent/mainline/test_agent_export.py`

- [ ] **步骤 1：写导出测试**

新建 `apps/agent-server/tests/agent/mainline/test_agent_export.py`：

```python
import inspect

from app.agent.mainline.agent import make_agent


def test_make_agent_is_async_factory() -> None:
    assert inspect.iscoroutinefunction(make_agent)
```

替换 `apps/agent-server/tests/test_langgraph_config.py`：

```python
import json
from pathlib import Path


def test_langgraph_config_registers_mainline_agent_and_title() -> None:
    config = json.loads(Path("langgraph.json").read_text(encoding="utf-8"))
    assert config["graphs"] == {
        "agent": "./app/agent/mainline/agent.py:make_agent",
        "title": "./app/title/graph.py:make_title_graph",
    }
    assert config["env"] == ".env"
```

- [ ] **步骤 2：运行测试，确认先失败**

运行：

```powershell
uv run pytest tests/agent/mainline/test_agent_export.py tests/test_langgraph_config.py -q
```

预期：失败，因为 `mainline/agent.py` 和 `langgraph.json` target 还没有更新。

- [ ] **步骤 3：实现 mainline agent factory**

新建 `apps/agent-server/app/agent/mainline/agent.py`：

```python
from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from deepagents import create_deep_agent

from app.agent.mainline.mcp import read_mcp_server_config
from app.agent.mainline.params import assemble_mainline_params
from app.observability.tracing import configure_observability
from app.settings import load_settings


async def make_agent(config: dict[str, Any] | None = None) -> Any:
    settings = load_settings()
    configure_observability(settings)
    config_path = Path(config.get("mcp_server_config_path")) if config and config.get("mcp_server_config_path") else Path.cwd() / "mcp-server-config.json"
    mcp_server_config = read_mcp_server_config(config_path)
    params = await assemble_mainline_params(
        settings=settings,
        mcp_server_config=mcp_server_config,
        logger=logging.getLogger("agent.mainline"),
    )
    return create_deep_agent(**params)
```

- [ ] **步骤 4：更新 `langgraph.json`**

把 `apps/agent-server/langgraph.json` 设置为：

```json
{
  "dependencies": ["."],
  "graphs": {
    "agent": "./app/agent/mainline/agent.py:make_agent",
    "title": "./app/title/graph.py:make_title_graph"
  },
  "env": ".env"
}
```

- [ ] **步骤 5：运行导出测试**

运行：

```powershell
uv run pytest tests/agent/mainline/test_agent_export.py tests/test_langgraph_config.py -q
```

预期：2 个测试通过。

- [ ] **步骤 6：运行全部 mainline 测试**

运行：

```powershell
uv run pytest tests/agent/mainline tests/test_langgraph_config.py -q
```

预期：所有测试通过。

- [ ] **步骤 7：验证 LangGraph dev 启动**

运行：

```powershell
uv run langgraph dev --no-browser
```

预期：本地 Agent Server 打印 API URL、docs URL 和 Studio URL，地址为 `http://localhost:2024`。确认启动后用 `Ctrl+C` 停止。

- [ ] **步骤 8：提交**

运行：

```powershell
git add apps/agent-server/app/agent/mainline/agent.py apps/agent-server/langgraph.json apps/agent-server/tests/test_langgraph_config.py apps/agent-server/tests/agent/mainline/test_agent_export.py
git commit -m "feat(agent-server): export deep agents mainline graph"
```

## 任务 8：Mainline Smoke Canary

**文件：**
- 新建：`apps/agent-server/tests/agent/mainline/test_mainline_canary.py`

- [ ] **步骤 1：写不触发 provider 网络调用的 canary 测试**

新建 `apps/agent-server/tests/agent/mainline/test_mainline_canary.py`：

```python
import logging

import pytest
from langchain_core.tools import tool

from app.agent.mainline.params import assemble_mainline_params
from app.agent.mainline.schemas import MainlineArtifact
from app.settings import Settings


@tool
def read_workspace_summary() -> str:
    """Read a deterministic workspace summary for canary tests."""
    return "known fact: no project files are connected"


@pytest.mark.asyncio
async def test_canary_params_preserve_context_first_contract(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_load_mcp_tools(_config):
        return [read_workspace_summary]

    monkeypatch.setattr("app.agent.mainline.params.load_mcp_tools", fake_load_mcp_tools)
    params = await assemble_mainline_params(
        settings=Settings(
            deepseek_api_key="deepseek",
            openai_api_key="openai",
            langsmith_api_key=None,
            langsmith_project="opendesign-mainline-local",
            langsmith_endpoint=None,
            langsmith_workspace_id=None,
            enabled_model_ids=("openai:gpt-5.4-mini-2026-03-17",),
            default_model_id="openai:gpt-5.4-mini-2026-03-17",
        ),
        mcp_server_config={},
        logger=logging.getLogger("test"),
    )

    assert params["response_format"] is MainlineArtifact
    assert any(getattr(tool, "name", "") == "read_workspace_summary" for tool in params["tools"])
    assert "context acquisition before interrupting" in params["system_prompt"].lower()
```

- [ ] **步骤 2：运行 canary 测试**

运行：

```powershell
uv run pytest tests/agent/mainline/test_mainline_canary.py -q
```

预期：1 个测试通过。

- [ ] **步骤 3：提交**

运行：

```powershell
git add apps/agent-server/tests/agent/mainline/test_mainline_canary.py
git commit -m "test(agent-server): add mainline context canary"
```

## 任务 9：更新 Agent Server 当前态文档

**文件：**
- 读取：`docs/DOCS_UPDATE_PLAYBOOK.md`
- 读取：`docs/DOCS_GOVERNANCE.md`
- 修改：`docs/architecture/windows-desktop-agent-core-loop.md`
- 修改：`docs/CHANGELOG.md`

- [ ] **步骤 1：读取文档治理规则**

运行：

```powershell
cd D:\AI\Opendesign
Get-Content -Raw docs/DOCS_UPDATE_PLAYBOOK.md
Get-Content -Raw docs/DOCS_GOVERNANCE.md
```

预期：确认当前态文档事实来源是 `docs/architecture/windows-desktop-agent-core-loop.md`，`docs/superpowers/specs` 和 `docs/superpowers/plans` 只是历史/执行记录，不能替代当前态文档。

- [ ] **步骤 2：更新 Agent Server 架构说明**

在 `docs/architecture/windows-desktop-agent-core-loop.md` 中更新 Agent Server 相关段落，确保当前态明确包含这些事实：

```markdown
### Agent Server 主线

- `apps/agent-server/langgraph.json` 是本地 LangGraph Agent Server graph 配置，`agent` 指向 `./app/agent/mainline/agent.py:make_agent`。
- `apps/agent-server/app/agent/mainline/` 是 LangChain OSS 主线的薄组装层，负责把 model allowlist、runtime context、LangChain tools、MCP adapter tools、Deep Agents skills、subagents、backend、`interrupt_on` 和 structured artifact schema 传给 `create_deep_agent(...)`。
- Agent Server 只消费官方 MCP server config，不安装、启动、停止或管理本地 MCP server 进程。
- 旧 `create_governance_graph`、`software_*`、`workspace_file` 和 RFEM 默认入口不是当前主线事实来源。
```

如果文档已有同名内容，更新现有段落，不重复新增同义段落。

- [ ] **步骤 3：更新 changelog**

在 `docs/CHANGELOG.md` 的 `[未发布]` 区追加：

```markdown
### 修改

- Agent Server 主入口迁到 LangGraph Agent Server + Deep Agents 主线，`langgraph.json` 的 `agent` 指向 `app/agent/mainline/agent.py:make_agent`。
- Agent Server 模型选择、runtime context、MCP tools、HITL policy 和 structured artifact 通过 `create_deep_agent(...)` 官方参数组装。
```

如果 `[未发布]` 下已经有 `### 修改`，把 bullet 加到已有小节，不新增第二个同名小节。

- [ ] **步骤 4：扫描当前态文档中的旧主线描述**

运行：

```powershell
Select-String -Path docs/architecture/windows-desktop-agent-core-loop.md -Pattern 'create_governance_graph','software_','workspace_file','RFEM 默认'
```

预期：没有把这些旧入口描述为当前主线。允许出现“不是当前主线事实来源”这类明确否定说明。

- [ ] **步骤 5：提交文档更新**

运行：

```powershell
git add docs/architecture/windows-desktop-agent-core-loop.md docs/CHANGELOG.md
git commit -m "docs(agent-server): document deep agents mainline"
```

## 最终验证

运行：

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run pytest tests/agent/mainline tests/test_langgraph_config.py -q
uv run pytest -q
```

预期：

- Mainline tests 全部通过。
- 现有完整 pytest 只允许因为旧 workflow 测试仍断言 legacy 行为而失败；这些失败会在清理计划中处理。进入下一份计划前，记录失败测试名称。

## 自检

- spec line 242 的模型 allowlist 和默认模型由任务 3 覆盖。
- `create_deep_agent(...)` 官方参数组装由任务 6 覆盖。
- MCP 只作为官方 config 消费由任务 5 覆盖。
- `context_schema`、`response_format`、`interrupt_on`、`skills`、`backend`、`subagents` 和 tools 由任务 6 覆盖。
- `langgraph.json` 的官方 graph application entry 由任务 7 覆盖。
- 完成后的当前态文档更新由任务 9 覆盖，并引用 `docs/DOCS_UPDATE_PLAYBOOK.md` / `docs/DOCS_GOVERNANCE.md`。
- 本计划不实现前端 Model Selector、Streamdown、todo list UI、desktop MCP process manager 或旧 workflow 删除；这些由其他计划文件覆盖。
