# Agent Coordinator Package Layout Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Restructure the backend agent code so the Deep Agents mainline lives in `app.agent.coordinator`, shared LangChain tool capabilities live in `app.capabilities`, and old self-built agent runtime code is removed from the mainline.

**Architecture:** Keep `backend/app/agent/graph.py` as the LangGraph Agent Server entry point. Move the current Deep Agents implementation from `app.agent.deep` to `app.agent.coordinator`, split shared tool catalog/MCP/web policy code into `app.capabilities`, and leave attachments, knowledge, MCP runtime, and integrations in their domain packages.

**Tech Stack:** Python 3.11, Deep Agents, LangChain middleware, LangGraph Agent Server, langchain-mcp-adapters, pytest, PowerShell.

---

## Scope Check

This plan implements the approved design in `docs/superpowers/specs/2026-06-14-agent-coordinator-package-layout-design.md`.

The scope is backend source, backend tests, and backend architecture documentation. Do not intentionally change frontend or e2e files in this plan. If an import scan shows frontend changes are required, stop after documenting the exact dependency and ask for a follow-up scope decision.

Do not keep compatibility shims for `app.agent.deep` or `app.agent.tools`. This is a breaking internal package rename.

## Target File Structure

### Create

- `backend/app/agent/coordinator/__init__.py`
- `backend/app/agent/coordinator/factory.py`
- `backend/app/agent/coordinator/context.py`
- `backend/app/agent/coordinator/state.py`
- `backend/app/agent/coordinator/prompts.py`
- `backend/app/agent/coordinator/subagents.py`
- `backend/app/agent/coordinator/backends.py`
- `backend/app/agent/coordinator/hitl.py`
- `backend/app/agent/coordinator/middleware.py`
- `backend/app/agent/coordinator/modeling.py`
- `backend/app/agent/coordinator/tools.py`
- `backend/app/capabilities/__init__.py`
- `backend/app/capabilities/catalog.py`
- `backend/app/capabilities/factory.py`
- `backend/app/capabilities/mcp.py`
- `backend/app/capabilities/policy.py`
- `backend/app/capabilities/web.py`
- `backend/tests/agent/test_coordinator_factory.py`
- `backend/tests/agent/test_coordinator_context.py`
- `backend/tests/agent/test_coordinator_state.py`
- `backend/tests/agent/test_coordinator_tools.py`
- `backend/tests/agent/test_coordinator_mcp.py`
- `backend/tests/agent/test_coordinator_hitl.py`
- `backend/tests/agent/test_coordinator_backends.py`
- `backend/tests/agent/test_coordinator_streaming.py`
- `backend/tests/capabilities/test_catalog.py`
- `backend/tests/capabilities/test_factory.py`
- `backend/tests/capabilities/test_mcp.py`
- `backend/tests/capabilities/test_policy.py`
- `backend/tests/capabilities/test_web.py`
- `docs/decisions/20260614-023-agent-coordinator-package-layout.md`

### Modify

- `backend/app/agent/graph.py`
- `backend/app/agent/state.py`
- `backend/app/agent/runtime/__init__.py`
- `backend/app/agent/runtime/modeling.py`
- `backend/app/mcp_runtime/tools.py`
- backend tests that currently import `app.agent.deep` or `app.agent.tools`
- `docs/architecture/backend.md`
- `docs/architecture/project-structure.md`
- `docs/reference/api-chat-runtime.md`
- `docs/reference/configuration.md`
- `docs/superpowers/specs/2026-06-11-opendesign-deep-agents-clean-core-design.md`
- `docs/superpowers/plans/2026-06-11-opendesign-deep-agents-clean-core-implementation.md`

### Delete

- `backend/app/agent/deep/`
- `backend/app/agent/context.py`
- `backend/app/agent/prompting.py`
- `backend/app/agent/runtime/memory.py`
- `backend/app/agent/runtime/execution_context.py`
- `backend/app/agent/tools/`
- `backend/tests/test_prompting.py`
- `backend/tests/test_context_compaction.py`
- `backend/tests/test_long_term_memory.py`
- `backend/tests/test_tool_hooks.py`
- `backend/tests/test_tool_policy.py`
- `backend/tests/test_capabilities.py`
- all `__pycache__` directories under `backend/app` and `backend/tests`

---

## Task 1: Rename Deep Agents Mainline To Coordinator

**Files:**
- Move: `backend/app/agent/deep/*` -> `backend/app/agent/coordinator/*`
- Create: `backend/app/agent/coordinator/prompts.py`
- Modify: `backend/app/agent/graph.py`
- Modify: `backend/app/agent/state.py`
- Test: `backend/tests/agent/test_coordinator_factory.py`
- Test: `backend/tests/agent/test_coordinator_context.py`
- Test: `backend/tests/agent/test_coordinator_state.py`

- [ ] **Step 1: Write the coordinator import tests**

Create `backend/tests/agent/test_coordinator_factory.py` with:

```python
from __future__ import annotations

from types import SimpleNamespace

from langchain_core.tools import tool

from app.agent.coordinator import build_opendesign_coordinator
from app.agent.coordinator.context import OpenDesignRunContext
from app.agent.coordinator.factory import COORDINATOR_NAME
from app.agent.coordinator.state import OpenDesignCoordinatorState


@tool
def sample_status_tool() -> str:
    """Return sample status."""
    return "ok"


def test_coordinator_package_exports_main_factory() -> None:
    assert COORDINATOR_NAME == "opendesign-coordinator"
    assert callable(build_opendesign_coordinator)
    assert "__annotations__" in OpenDesignCoordinatorState.__dict__
    assert OpenDesignRunContext().user_id == "local-user"


def test_coordinator_factory_accepts_minimal_inputs(monkeypatch) -> None:
    captured: dict[str, object] = {}

    def fake_create_deep_agent(**kwargs):
        captured.update(kwargs)
        return SimpleNamespace(name=kwargs["name"])

    monkeypatch.setattr("app.agent.coordinator.factory.create_deep_agent", fake_create_deep_agent)
    monkeypatch.setattr(
        "app.agent.coordinator.factory.build_model",
        lambda model_name, settings: f"model:{model_name}",
    )
    monkeypatch.setattr(
        "app.agent.coordinator.factory.mcp_runtime_service",
        lambda: SimpleNamespace(manifests={}, capabilities=lambda _connector_id: {"tools": []}),
    )

    settings = SimpleNamespace(
        default_model="mock:assistant",
        skills_dir="backend/skills",
        attachment_db_path=":memory:",
        attachment_storage_root=".",
    )
    graph = build_opendesign_coordinator(
        settings=settings,
        checkpointer=object(),
        store=object(),
        thread_id="thread-a",
        base_tools=[sample_status_tool],
    )

    assert graph.name == "opendesign-coordinator"
    assert captured["name"] == "opendesign-coordinator"
    assert captured["state_schema"] is OpenDesignCoordinatorState
    assert captured["context_schema"] is OpenDesignRunContext
```

Create `backend/tests/agent/test_coordinator_context.py` with:

```python
from __future__ import annotations

from types import SimpleNamespace

from app.agent.coordinator.context import OpenDesignRunContext, context_from_submit


def test_context_from_submit_prefers_runtime_context() -> None:
    settings = SimpleNamespace(default_model="mock:assistant")
    context = context_from_submit(
        {
            "user_id": "user-a",
            "project_id": "project-a",
            "model": "openai:gpt-5.4-mini",
            "web_search_enabled": "true",
            "dlubal_knowledge_enabled": "1",
            "enabled_mcp_servers": ["rfem", "rfem", ""],
            "enabled_tool_groups": ["read_only", "model_editing"],
            "attachment_refs": ["att-1", ""],
        },
        {"model_selection": {"mode": "manual", "model_id": "deepseek:deepseek-v4-pro"}},
        settings,
    )

    assert context == OpenDesignRunContext(
        user_id="user-a",
        project_id="project-a",
        model="openai:gpt-5.4-mini",
        web_search_enabled=True,
        dlubal_knowledge_enabled=True,
        enabled_mcp_servers=("rfem",),
        enabled_tool_groups=("read_only", "model_editing"),
        attachment_refs=("att-1",),
    )


def test_context_from_submit_falls_back_to_state_model() -> None:
    settings = SimpleNamespace(default_model="mock:assistant")
    context = context_from_submit(
        {},
        {"model_selection": {"mode": "manual", "model_id": "deepseek:deepseek-v4-pro"}},
        settings,
    )

    assert context.model == "deepseek:deepseek-v4-pro"
    assert context.user_id == "local-user"
    assert context.project_id == "local-project"
```

Create `backend/tests/agent/test_coordinator_state.py` with:

```python
from __future__ import annotations

from deepagents import DeepAgentState

from app.agent.coordinator.state import OpenDesignCoordinatorState


def test_coordinator_state_extends_deep_agent_state_without_redefining_todos() -> None:
    assert issubclass(OpenDesignCoordinatorState, DeepAgentState)
    annotations = OpenDesignCoordinatorState.__annotations__
    assert "pending_attachments" in annotations
    assert "attachment_refs" in annotations
    assert "mcp_snapshot" in annotations
    assert "selected_model" in annotations
    assert "model_trace" in annotations
    assert "todos" not in annotations
```

- [ ] **Step 2: Run the failing import tests**

Run:

```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests\agent\test_coordinator_factory.py backend\tests\agent\test_coordinator_context.py backend\tests\agent\test_coordinator_state.py -q
```

Expected: fail with `ModuleNotFoundError: No module named 'app.agent.coordinator'`.

- [ ] **Step 3: Move the package**

Run:

```powershell
New-Item -ItemType Directory -Force -Path "backend\app\agent\coordinator"
Move-Item -LiteralPath "backend\app\agent\deep\backends.py" -Destination "backend\app\agent\coordinator\backends.py"
Move-Item -LiteralPath "backend\app\agent\deep\context.py" -Destination "backend\app\agent\coordinator\context.py"
Move-Item -LiteralPath "backend\app\agent\deep\hitl.py" -Destination "backend\app\agent\coordinator\hitl.py"
Move-Item -LiteralPath "backend\app\agent\deep\mcp.py" -Destination "backend\app\agent\coordinator\middleware.py"
Move-Item -LiteralPath "backend\app\agent\deep\modeling.py" -Destination "backend\app\agent\coordinator\modeling.py"
Move-Item -LiteralPath "backend\app\agent\deep\state.py" -Destination "backend\app\agent\coordinator\state.py"
Move-Item -LiteralPath "backend\app\agent\deep\subagents.py" -Destination "backend\app\agent\coordinator\subagents.py"
Move-Item -LiteralPath "backend\app\agent\deep\tools.py" -Destination "backend\app\agent\coordinator\tools.py"
Move-Item -LiteralPath "backend\app\agent\deep\__init__.py" -Destination "backend\app\agent\coordinator\factory.py"
Remove-Item -LiteralPath "backend\app\agent\deep" -Recurse
```

- [ ] **Step 4: Rename coordinator symbols and imports**

Patch `backend/app/agent/coordinator/factory.py` so it begins with these imports and constant:

```python
from __future__ import annotations

from typing import Any

from deepagents import create_deep_agent

from app.agent.coordinator.backends import build_coordinator_backend
from app.agent.coordinator.context import OpenDesignRunContext
from app.agent.coordinator.hitl import (
    build_interrupt_policy,
    build_runtime_mcp_interrupt_policy,
    build_runtime_mcp_tool_policy,
)
from app.agent.coordinator.middleware import RunScopedMcpToolsMiddleware
from app.agent.coordinator.modeling import configurable_model
from app.agent.coordinator.prompts import COORDINATOR_SYSTEM_PROMPT
from app.agent.coordinator.state import OpenDesignCoordinatorState
from app.agent.coordinator.subagents import build_subagents
from app.agent.coordinator.tools import CapabilityScopedToolsMiddleware, group_tools_for_coordinator
from app.agent.runtime.models import build_model
from app.attachments.store import AttachmentStore
from app.mcp_runtime.service import mcp_runtime_service

COORDINATOR_NAME = "opendesign-coordinator"
```

In the same file, rename the factory function and create call to:

```python
def build_opendesign_coordinator(
    *,
    settings: Any,
    checkpointer: Any,
    store: Any,
    thread_id: str,
    base_tools: list,
):
    grouped = group_tools_for_coordinator(base_tools)
    backend = build_coordinator_backend(
        attachment_store=AttachmentStore(settings.attachment_db_path),
        attachment_storage_root=settings.attachment_storage_root,
        thread_id=thread_id,
    )
    runtime_mcp_policy = build_runtime_mcp_tool_policy(mcp_runtime_service())
    static_interrupt_policy = build_interrupt_policy(grouped.high_risk_tools)
    interrupt_on = {
        **static_interrupt_policy,
        **build_runtime_mcp_interrupt_policy(runtime_mcp_policy),
    }
    subagents = build_subagents(
        knowledge_tools=grouped.knowledge_tools,
        rfem_tools=grouped.rfem_tools,
        attachment_tools=grouped.attachment_tools,
        runtime_mcp_policy=runtime_mcp_policy,
        interrupt_on=interrupt_on,
    )
    return create_deep_agent(
        name=COORDINATOR_NAME,
        model=build_model(settings.default_model, settings),
        system_prompt=COORDINATOR_SYSTEM_PROMPT,
        tools=grouped.coordinator_tools,
        subagents=subagents,
        skills=[str(settings.skills_dir)],
        memory=["/memories/preferences.md"],
        backend=backend,
        middleware=[
            configurable_model,
            CapabilityScopedToolsMiddleware(),
            RunScopedMcpToolsMiddleware(allowed_tool_names=()),
        ],
        interrupt_on=interrupt_on,
        state_schema=OpenDesignCoordinatorState,
        context_schema=OpenDesignRunContext,
        checkpointer=checkpointer,
        store=store,
    )
```

Patch the `__all__` at the bottom of `backend/app/agent/coordinator/factory.py` to:

```python
__all__ = [
    "COORDINATOR_NAME",
    "OpenDesignCoordinatorState",
    "OpenDesignRunContext",
    "build_opendesign_coordinator",
]
```

Create `backend/app/agent/coordinator/__init__.py`:

```python
from __future__ import annotations

from app.agent.coordinator.context import OpenDesignRunContext
from app.agent.coordinator.factory import COORDINATOR_NAME, build_opendesign_coordinator
from app.agent.coordinator.state import OpenDesignCoordinatorState

__all__ = [
    "COORDINATOR_NAME",
    "OpenDesignCoordinatorState",
    "OpenDesignRunContext",
    "build_opendesign_coordinator",
]
```

Create `backend/app/agent/coordinator/prompts.py`:

```python
from __future__ import annotations

COORDINATOR_SYSTEM_PROMPT = (
    "你是 OpenDesign Coordinator。你使用 Deep Agents 内建 todo、filesystem、skills、"
    "subagents 和 HITL。优先把知识检索、RFEM 工程和附件分析委派给对应 subagent。"
)
```

Patch `backend/app/agent/coordinator/state.py` so the state class is:

```python
from __future__ import annotations

from typing import Any

from deepagents import DeepAgentState


class OpenDesignCoordinatorState(DeepAgentState, total=False):
    pending_attachments: list[dict[str, Any]]
    attachment_refs: list[dict[str, Any]]
    mcp_snapshot: dict[str, Any]
    selected_model: dict[str, Any]
    model_trace: list[dict[str, Any]]
```

Rename `build_deep_agent_backend` to `build_coordinator_backend` in `backend/app/agent/coordinator/backends.py`:

```python
def build_coordinator_backend(
    *,
    attachment_store: AttachmentStore,
    attachment_storage_root: str | Path,
    thread_id: str,
) -> CompositeBackend:
```

Rename the tool grouping dataclass and function in `backend/app/agent/coordinator/tools.py`:

```python
@dataclass(frozen=True, slots=True)
class CoordinatorToolGroups:
    coordinator_tools: list[BaseTool]
    knowledge_tools: list[BaseTool]
    rfem_tools: list[BaseTool]
    attachment_tools: list[BaseTool]
    high_risk_tools: list[BaseTool]


def group_tools_for_coordinator(tools: list[BaseTool]) -> CoordinatorToolGroups:
```

Update the return constructor in the same function:

```python
return CoordinatorToolGroups(
    coordinator_tools=coordinator,
    knowledge_tools=knowledge,
    rfem_tools=rfem,
    attachment_tools=attachments,
    high_risk_tools=high_risk,
)
```

- [ ] **Step 5: Update imports from `deep` to `coordinator`**

Run this import scan:

```powershell
Get-ChildItem -Path "backend\app","backend\tests" -Recurse -File -Filter "*.py" | Select-String -Pattern "app.agent.deep","OpenDesignDeepAgentState","build_opendesign_deep_agent","build_deep_agent_backend","group_tools_for_deep_agent"
```

Patch every hit as follows:

```text
app.agent.deep -> app.agent.coordinator
OpenDesignDeepAgentState -> OpenDesignCoordinatorState
build_opendesign_deep_agent -> build_opendesign_coordinator
build_deep_agent_backend -> build_coordinator_backend
group_tools_for_deep_agent -> group_tools_for_coordinator
```

Patch `backend/app/agent/graph.py` import and factory call to:

```python
from app.agent.coordinator import build_opendesign_coordinator
```

```python
graph = build_opendesign_coordinator(
    settings=SETTINGS,
    checkpointer=checkpointer,
    store=store,
    thread_id=thread_id,
    base_tools=registry.tools,
)
```

Patch `backend/app/agent/state.py` to:

```python
from __future__ import annotations

from app.agent.coordinator.state import OpenDesignCoordinatorState

AgentState = OpenDesignCoordinatorState

__all__ = ["AgentState", "OpenDesignCoordinatorState"]
```

- [ ] **Step 6: Rename agent runtime modeling file**

Run:

```powershell
Move-Item -LiteralPath "backend\app\agent\runtime\modeling.py" -Destination "backend\app\agent\runtime\models.py"
```

Update imports:

```text
app.agent.runtime.modeling -> app.agent.runtime.models
```

Patch `backend/app/agent/runtime/__init__.py` to:

```python
"""Coordinator runtime support for model construction and LangGraph persistence."""
```

- [ ] **Step 7: Run coordinator tests**

Run:

```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests\agent\test_coordinator_factory.py backend\tests\agent\test_coordinator_context.py backend\tests\agent\test_coordinator_state.py -q
```

Expected: PASS.

- [ ] **Step 8: Verify old deep package is gone**

Run:

```powershell
Test-Path "backend\app\agent\deep"
Get-ChildItem -Path "backend\app","backend\tests" -Recurse -File -Filter "*.py" | Select-String -Pattern "app.agent.deep","OpenDesignDeepAgentState","build_opendesign_deep_agent"
```

Expected:

```text
False
```

and no `Select-String` matches.

- [ ] **Step 9: Commit coordinator rename**

Run:

```powershell
git add -- backend/app/agent backend/tests/agent
git commit -m "refactor: rename deep agent mainline to coordinator"
```

---

## Task 2: Split Shared Tool Capabilities Out Of Agent Package

**Files:**
- Create: `backend/app/capabilities/__init__.py`
- Move: `backend/app/agent/tools/registry.py` -> `backend/app/capabilities/catalog.py`
- Move: `backend/app/agent/tools/mcp.py` -> `backend/app/capabilities/mcp.py`
- Move: `backend/app/agent/tools/web_search.py` -> `backend/app/capabilities/web.py`
- Create: `backend/app/capabilities/factory.py`
- Create: `backend/app/capabilities/policy.py`
- Modify: `backend/app/agent/graph.py`
- Modify: `backend/app/agent/coordinator/middleware.py`
- Modify: `backend/app/agent/coordinator/tools.py`
- Test: `backend/tests/capabilities/test_catalog.py`
- Test: `backend/tests/capabilities/test_factory.py`
- Test: `backend/tests/capabilities/test_mcp.py`
- Test: `backend/tests/capabilities/test_policy.py`
- Test: `backend/tests/capabilities/test_web.py`

- [ ] **Step 1: Write capability catalog tests**

Create `backend/tests/capabilities/test_catalog.py` with:

```python
from __future__ import annotations

from langchain_core.tools import tool

from app.capabilities.catalog import (
    CapabilityCatalog,
    describe_tool,
    is_legacy_deep_agent_replaced_tool,
    is_mcp_tool,
)


@tool
def public_status() -> str:
    """Return public status."""
    return "ok"


@tool
def write_todos() -> str:
    """Legacy todo name replaced by Deep Agents."""
    return "not used"


def test_capability_catalog_exposes_registered_tools() -> None:
    catalog = CapabilityCatalog()
    descriptor = catalog.register(
        public_status,
        source="builtin",
        group="status",
        risk_level="read",
        read_only=True,
        enabled_by_default=True,
    )

    assert descriptor.name == "public_status"
    assert descriptor.source == "builtin"
    assert catalog.tools == [public_status]
    assert catalog.descriptors_by_name()["public_status"] == descriptor


def test_legacy_deep_agent_replaced_tool_names_are_filtered_by_name() -> None:
    assert is_legacy_deep_agent_replaced_tool(write_todos)


def test_describe_mcp_tool_from_metadata() -> None:
    public_status.metadata = {
        "connector_id": "rfem",
        "canonical_name": "mcp__rfem__get_model",
        "read_only": True,
    }
    descriptor = describe_tool(public_status)

    assert is_mcp_tool(public_status)
    assert descriptor.source == "mcp"
    assert descriptor.group == "rfem"
    assert descriptor.risk_level == "read"
    assert descriptor.read_only is True
```

Create `backend/tests/capabilities/test_policy.py` with:

```python
from __future__ import annotations

from langchain_core.tools import tool

from app.capabilities.policy import is_high_risk_tool, is_read_only_tool


@tool
def read_model() -> str:
    """Read model."""
    return "model"


@tool
def mutate_model() -> str:
    """Mutate model."""
    return "changed"


def test_policy_reads_standard_metadata() -> None:
    read_model.metadata = {"read_only": True, "risk_level": "read"}
    mutate_model.metadata = {"read_only": False, "risk_level": "high"}

    assert is_read_only_tool(read_model)
    assert not is_high_risk_tool(read_model)
    assert not is_read_only_tool(mutate_model)
    assert is_high_risk_tool(mutate_model)
```

Create `backend/tests/capabilities/test_web.py` with:

```python
from __future__ import annotations

from app.capabilities.web import build_web_search_tools


def test_build_web_search_tools_returns_langchain_tools() -> None:
    tools = build_web_search_tools()
    assert all(hasattr(tool, "name") for tool in tools)
```

Create `backend/tests/capabilities/test_mcp.py` with:

```python
from __future__ import annotations

from app.capabilities.mcp import parse_mcp_tool_name


def test_parse_mcp_tool_name_accepts_canonical_names() -> None:
    assert parse_mcp_tool_name("mcp__rfem__get_model") == ("rfem", "get_model")


def test_parse_mcp_tool_name_rejects_non_mcp_names() -> None:
    assert parse_mcp_tool_name("get_model") is None
```

Create `backend/tests/capabilities/test_factory.py` with:

```python
from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.capabilities.factory import build_capability_catalog


@pytest.mark.asyncio
async def test_build_capability_catalog_registers_builtin_groups(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr("app.capabilities.factory.load_mcp_tools", lambda _settings: [])
    monkeypatch.setattr("app.capabilities.factory.build_web_search_tools", lambda: [])
    monkeypatch.setattr(
        "app.capabilities.factory.build_dlubal_knowledge_tool",
        lambda _settings: [],
    )
    monkeypatch.setattr("app.capabilities.factory.build_attachment_tools", lambda **_kwargs: [])
    monkeypatch.setattr(
        "app.capabilities.factory.mcp_runtime_service",
        lambda: SimpleNamespace(),
    )

    settings = SimpleNamespace(
        attachment_db_path=str(tmp_path / "attachments.sqlite"),
        attachment_storage_root=tmp_path,
    )

    catalog = await build_capability_catalog(settings)

    assert catalog.tools
    names = catalog.descriptors_by_name()
    assert "mcp_list_servers" in names or "mcp_list_connectors" in names
```

- [ ] **Step 2: Run failing capability tests**

Run:

```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests\capabilities -q
```

Expected: fail with `ModuleNotFoundError: No module named 'app.capabilities'`.

- [ ] **Step 3: Move shared tool modules**

Run:

```powershell
New-Item -ItemType Directory -Force -Path "backend\app\capabilities"
Move-Item -LiteralPath "backend\app\agent\tools\registry.py" -Destination "backend\app\capabilities\catalog.py"
Move-Item -LiteralPath "backend\app\agent\tools\mcp.py" -Destination "backend\app\capabilities\mcp.py"
Move-Item -LiteralPath "backend\app\agent\tools\web_search.py" -Destination "backend\app\capabilities\web.py"
```

Create `backend/app/capabilities/__init__.py`:

```python
from __future__ import annotations

from app.capabilities.catalog import CapabilityCatalog, CapabilityDescriptor
from app.capabilities.factory import build_capability_catalog

__all__ = ["CapabilityCatalog", "CapabilityDescriptor", "build_capability_catalog"]
```

- [ ] **Step 4: Rename catalog types**

Patch `backend/app/capabilities/catalog.py`:

```text
ToolDescriptor -> CapabilityDescriptor
ToolRegistry -> CapabilityCatalog
build_tool_registry -> build_capability_catalog_from_tools
build_runtime_tool_registry -> remove from this file
```

The class headers must become:

```python
@dataclass(frozen=True, slots=True)
class CapabilityDescriptor:
```

```python
class CapabilityCatalog:
```

The property and method bodies stay equivalent to the previous `ToolRegistry` behavior, but return `CapabilityDescriptor`.

- [ ] **Step 5: Extract capability factory**

Create `backend/app/capabilities/factory.py`:

```python
from __future__ import annotations

import asyncio
from collections.abc import Sequence
from typing import Any

from langchain_core.tools import BaseTool

from app.attachments.store import AttachmentStore
from app.attachments.tools import build_attachment_tools
from app.capabilities.catalog import CapabilityCatalog
from app.capabilities.mcp import build_mcp_control_tools, load_mcp_tools
from app.capabilities.web import build_web_search_tools
from app.knowledge.tools import build_dlubal_knowledge_tool
from app.runtime.config import AppSettings


def build_capability_catalog_from_tools(
    *,
    mcp_tools: Sequence[BaseTool] = (),
    web_tools: Sequence[BaseTool] = (),
    dlubal_tools: Sequence[BaseTool] = (),
    builtin_tools: Sequence[BaseTool] = (),
    settings: AppSettings | None = None,
    mcp_runtime_service_instance: Any | None = None,
) -> CapabilityCatalog:
    catalog = CapabilityCatalog()
    if settings is not None:
        catalog.register_many(
            build_mcp_control_tools(settings),
            source="builtin",
            group="mcp",
            risk_level="read",
            read_only=True,
            enabled_by_default=True,
        )
        from app.mcp_runtime.service import mcp_runtime_service
        from app.mcp_runtime.tools import build_mcp_runtime_status_tools

        runtime_service = mcp_runtime_service_instance or mcp_runtime_service()
        catalog.register_many(
            build_mcp_runtime_status_tools(runtime_service),
            source="builtin",
            group="mcp",
            risk_level="read",
            read_only=True,
            enabled_by_default=True,
        )
    catalog.register_many(
        builtin_tools,
        source="builtin",
        group="builtin",
        risk_level="read",
        read_only=True,
        enabled_by_default=True,
    )
    catalog.register_many(mcp_tools, source="mcp")
    catalog.register_many(
        web_tools,
        source="web",
        group="web_search",
        requires_flag="web_search_enabled",
        risk_level="read",
        read_only=True,
    )
    catalog.register_many(
        dlubal_tools,
        source="rag",
        group="dlubal_knowledge",
        requires_flag="dlubal_knowledge_enabled",
        risk_level="read",
        read_only=True,
    )
    return catalog


async def build_capability_catalog(settings: AppSettings) -> CapabilityCatalog:
    from app.mcp_runtime.service import mcp_runtime_service

    mcp_tools = await load_mcp_tools(settings)
    runtime_service = await asyncio.to_thread(mcp_runtime_service)
    web_tools = build_web_search_tools()
    dlubal_tool = build_dlubal_knowledge_tool(settings)
    attachment_tools = build_attachment_tools(
        store=AttachmentStore(settings.attachment_db_path),
        storage_root=settings.attachment_storage_root,
    )
    return build_capability_catalog_from_tools(
        mcp_tools=mcp_tools,
        web_tools=web_tools,
        dlubal_tools=[dlubal_tool],
        builtin_tools=attachment_tools,
        settings=settings,
        mcp_runtime_service_instance=runtime_service,
    )
```

- [ ] **Step 6: Create capability policy helpers**

Create `backend/app/capabilities/policy.py`:

```python
from __future__ import annotations

from typing import Any


def _metadata(tool: Any) -> dict[str, Any]:
    raw = getattr(tool, "metadata", None)
    return dict(raw) if isinstance(raw, dict) else {}


def _metadata_bool(metadata: dict[str, Any], *keys: str) -> bool | None:
    for key in keys:
        if key not in metadata:
            continue
        value = metadata[key]
        if isinstance(value, bool):
            return value
        if isinstance(value, str):
            return value.strip().lower() in {"1", "true", "yes", "on"}
        return bool(value)
    return None


def is_read_only_tool(tool: Any) -> bool:
    metadata = _metadata(tool)
    read_only = _metadata_bool(metadata, "read_only", "readOnlyHint", "readOnly", "readonly")
    if read_only is not None:
        return read_only
    destructive = _metadata_bool(metadata, "destructiveHint", "destructive")
    if destructive is not None:
        return not destructive
    risk = str(metadata.get("risk_level") or "").strip().lower()
    return risk == "read"


def is_high_risk_tool(tool: Any) -> bool:
    metadata = _metadata(tool)
    risk = str(metadata.get("risk_level") or "").strip().lower()
    if risk == "high":
        return True
    if risk == "read":
        return False
    read_only = _metadata_bool(metadata, "read_only", "readOnlyHint", "readOnly", "readonly")
    if read_only is not None:
        return not read_only
    destructive = _metadata_bool(metadata, "destructiveHint", "destructive")
    if destructive is not None:
        return destructive
    return False
```

Update `backend/app/agent/coordinator/hitl.py` to import and use `is_high_risk_tool`:

```python
from app.capabilities.policy import is_high_risk_tool
```

Then replace `_is_high_risk(tool)` calls with `is_high_risk_tool(tool)` and remove the local `_metadata` and `_is_high_risk` helpers.

- [ ] **Step 7: Update capability imports**

Run:

```powershell
Get-ChildItem -Path "backend\app","backend\tests" -Recurse -File -Filter "*.py" | Select-String -Pattern "app.agent.tools.registry","app.agent.tools.mcp","app.agent.tools.web_search"
```

Patch every hit:

```text
app.agent.tools.registry -> app.capabilities.catalog
app.agent.tools.mcp -> app.capabilities.mcp
app.agent.tools.web_search -> app.capabilities.web
```

Patch `backend/app/agent/graph.py`:

```python
from app.capabilities.factory import build_capability_catalog
```

and:

```python
registry = await build_capability_catalog(SETTINGS)
```

Patch `backend/app/agent/coordinator/tools.py` imports:

```python
from app.capabilities.catalog import (
    is_compact_tool,
    is_dlubal_knowledge_tool,
    is_load_skill_tool,
    is_mcp_tool,
    is_task_system_tool,
    is_task_tool,
    is_team_tool,
    is_todo_write_tool,
    is_web_search_tool,
)
```

Patch `backend/app/agent/coordinator/middleware.py` imports:

```python
from app.capabilities.catalog import is_mcp_tool
from app.capabilities.mcp import load_tools_for_connectors
```

- [ ] **Step 8: Run capability and coordinator tests**

Run:

```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests\capabilities backend\tests\agent -q
```

Expected: PASS.

- [ ] **Step 9: Commit capability split**

Run:

```powershell
git add -- backend/app/capabilities backend/app/agent backend/tests/agent backend/tests/capabilities
git commit -m "refactor: split shared tool capabilities"
```

---

## Task 3: Delete Old Prompt, Compaction, Memory, Hook, And Tool Runtime Paths

**Files:**
- Delete: `backend/app/agent/context.py`
- Delete: `backend/app/agent/prompting.py`
- Delete: `backend/app/agent/runtime/memory.py`
- Delete: `backend/app/agent/runtime/execution_context.py`
- Delete: remaining files under `backend/app/agent/tools/`
- Delete: `backend/tests/test_prompting.py`
- Delete: `backend/tests/test_context_compaction.py`
- Delete: `backend/tests/test_long_term_memory.py`
- Delete: `backend/tests/test_tool_hooks.py`
- Delete: `backend/tests/test_tool_policy.py`
- Delete: `backend/tests/test_capabilities.py`
- Modify: tests that still import deleted modules

- [ ] **Step 1: Scan for old imports**

Run:

```powershell
Get-ChildItem -Path "backend\app","backend\tests" -Recurse -File -Filter "*.py" | Select-String -Pattern "app.agent.context","app.agent.prompting","app.agent.runtime.memory","app.agent.runtime.execution_context","app.agent.tools"
```

Expected: output identifies all remaining imports that must be removed or migrated before deletion.

- [ ] **Step 2: Delete tests for removed mainline code**

Run:

```powershell
Remove-Item -LiteralPath "backend\tests\test_prompting.py"
Remove-Item -LiteralPath "backend\tests\test_context_compaction.py"
Remove-Item -LiteralPath "backend\tests\test_long_term_memory.py"
Remove-Item -LiteralPath "backend\tests\test_tool_hooks.py"
Remove-Item -LiteralPath "backend\tests\test_tool_policy.py"
Remove-Item -LiteralPath "backend\tests\test_capabilities.py"
```

- [ ] **Step 3: Delete removed mainline modules**

Run:

```powershell
Remove-Item -LiteralPath "backend\app\agent\context.py"
Remove-Item -LiteralPath "backend\app\agent\prompting.py"
Remove-Item -LiteralPath "backend\app\agent\runtime\memory.py"
Remove-Item -LiteralPath "backend\app\agent\runtime\execution_context.py"
Remove-Item -LiteralPath "backend\app\agent\tools" -Recurse
```

- [ ] **Step 4: Rescan for deleted imports**

Run:

```powershell
Get-ChildItem -Path "backend\app","backend\tests" -Recurse -File -Filter "*.py" | Select-String -Pattern "app.agent.context","app.agent.prompting","app.agent.runtime.memory","app.agent.runtime.execution_context","app.agent.tools"
```

Expected: no output.

- [ ] **Step 5: Compile backend source**

Run:

```powershell
backend\.venv\Scripts\python.exe -m compileall -q backend\app
```

Expected: exit code 0.

- [ ] **Step 6: Run focused backend tests**

Run:

```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests\agent backend\tests\capabilities backend\tests\test_model_factory.py backend\tests\test_model_recovery.py -q
```

Expected: PASS.

- [ ] **Step 7: Commit old runtime deletion**

Run:

```powershell
git add -- backend/app/agent backend/tests
git commit -m "refactor: remove old self-built agent runtime paths"
```

---

## Task 4: Reorganize Remaining Backend Tests By Domain

**Files:**
- Move: existing flat `backend/tests/test_*.py` files into semantic directories
- Modify: pytest import paths if any tests rely on relative paths
- Test: `backend/tests/agent/*`
- Test: `backend/tests/capabilities/*`
- Test: `backend/tests/attachments/*`
- Test: `backend/tests/knowledge/*`
- Test: `backend/tests/mcp_runtime/*`
- Test: `backend/tests/integrations/*`
- Test: `backend/tests/runtime/*`
- Test: `backend/tests/api/*`

- [ ] **Step 1: Create test directories**

Run:

```powershell
New-Item -ItemType Directory -Force -Path "backend\tests\agent"
New-Item -ItemType Directory -Force -Path "backend\tests\capabilities"
New-Item -ItemType Directory -Force -Path "backend\tests\attachments"
New-Item -ItemType Directory -Force -Path "backend\tests\knowledge"
New-Item -ItemType Directory -Force -Path "backend\tests\mcp_runtime"
New-Item -ItemType Directory -Force -Path "backend\tests\integrations"
New-Item -ItemType Directory -Force -Path "backend\tests\runtime"
New-Item -ItemType Directory -Force -Path "backend\tests\api"
```

- [ ] **Step 2: Move existing coordinator tests**

Run:

```powershell
Move-Item -LiteralPath "backend\tests\test_deep_agent_factory.py" -Destination "backend\tests\agent\test_coordinator_factory_existing.py" -ErrorAction SilentlyContinue
Move-Item -LiteralPath "backend\tests\test_deep_agent_backends.py" -Destination "backend\tests\agent\test_coordinator_backends.py" -ErrorAction SilentlyContinue
Move-Item -LiteralPath "backend\tests\test_deep_agent_hitl.py" -Destination "backend\tests\agent\test_coordinator_hitl.py" -ErrorAction SilentlyContinue
Move-Item -LiteralPath "backend\tests\test_deep_agent_mcp.py" -Destination "backend\tests\agent\test_coordinator_mcp.py" -ErrorAction SilentlyContinue
Move-Item -LiteralPath "backend\tests\test_event_streaming.py" -Destination "backend\tests\agent\test_coordinator_streaming.py" -ErrorAction SilentlyContinue
Move-Item -LiteralPath "backend\tests\test_langgraph_agent.py" -Destination "backend\tests\agent\test_graph_factory.py" -ErrorAction SilentlyContinue
```

After moving, patch imports in those files:

```text
app.agent.deep -> app.agent.coordinator
OpenDesignDeepAgentState -> OpenDesignCoordinatorState
build_opendesign_deep_agent -> build_opendesign_coordinator
```

- [ ] **Step 3: Move attachment tests**

Run:

```powershell
Move-Item -LiteralPath "backend\tests\test_attachments_agent_adapter.py" -Destination "backend\tests\attachments\test_agent_adapter.py" -ErrorAction SilentlyContinue
Move-Item -LiteralPath "backend\tests\test_attachments_api.py" -Destination "backend\tests\attachments\test_api.py" -ErrorAction SilentlyContinue
Move-Item -LiteralPath "backend\tests\test_attachments_converters.py" -Destination "backend\tests\attachments\test_converters.py" -ErrorAction SilentlyContinue
Move-Item -LiteralPath "backend\tests\test_attachments_store.py" -Destination "backend\tests\attachments\test_store.py" -ErrorAction SilentlyContinue
Move-Item -LiteralPath "backend\tests\test_attachments_tools.py" -Destination "backend\tests\attachments\test_tools.py" -ErrorAction SilentlyContinue
```

- [ ] **Step 4: Move knowledge tests**

Run:

```powershell
Move-Item -LiteralPath "backend\tests\test_dlubal_knowledge_tool.py" -Destination "backend\tests\knowledge\test_dlubal_knowledge_tool.py" -ErrorAction SilentlyContinue
Move-Item -LiteralPath "backend\tests\test_dlubal_rag.py" -Destination "backend\tests\knowledge\test_dlubal_rag.py" -ErrorAction SilentlyContinue
Move-Item -LiteralPath "backend\tests\test_knowledge_sources.py" -Destination "backend\tests\knowledge\test_sources.py" -ErrorAction SilentlyContinue
```

- [ ] **Step 5: Move MCP runtime tests**

Run:

```powershell
Move-Item -LiteralPath "backend\tests\test_mcp_plugin.py" -Destination "backend\tests\mcp_runtime\test_plugin.py" -ErrorAction SilentlyContinue
Move-Item -LiteralPath "backend\tests\test_mcp_runtime_adapters.py" -Destination "backend\tests\mcp_runtime\test_adapters.py" -ErrorAction SilentlyContinue
Move-Item -LiteralPath "backend\tests\test_mcp_runtime_api.py" -Destination "backend\tests\mcp_runtime\test_api.py" -ErrorAction SilentlyContinue
Move-Item -LiteralPath "backend\tests\test_mcp_runtime_langgraph.py" -Destination "backend\tests\mcp_runtime\test_langgraph.py" -ErrorAction SilentlyContinue
Move-Item -LiteralPath "backend\tests\test_mcp_runtime_manifest.py" -Destination "backend\tests\mcp_runtime\test_manifest.py" -ErrorAction SilentlyContinue
Move-Item -LiteralPath "backend\tests\test_mcp_runtime_stores.py" -Destination "backend\tests\mcp_runtime\test_stores.py" -ErrorAction SilentlyContinue
```

Patch imports in moved MCP tests:

```text
app.agent.tools.mcp -> app.capabilities.mcp
app.agent.tools.registry -> app.capabilities.catalog
app.agent.prompting -> remove the prompt-assembly assertions
```

For assertions that previously depended on `assemble_system_prompt`, replace them with checks against `app.agent.coordinator.prompts.COORDINATOR_SYSTEM_PROMPT` only when the test is about current coordinator behavior. Delete assertions that validate old prompt assembly sections.

- [ ] **Step 6: Move integration/runtime/api tests**

Run:

```powershell
Move-Item -LiteralPath "backend\tests\test_rfem_mcp_server.py" -Destination "backend\tests\integrations\test_rfem_mcp_server.py" -ErrorAction SilentlyContinue
Move-Item -LiteralPath "backend\tests\test_rfem_mcp_server_runtime.py" -Destination "backend\tests\integrations\test_rfem_mcp_server_runtime.py" -ErrorAction SilentlyContinue
Move-Item -LiteralPath "backend\tests\test_model_factory.py" -Destination "backend\tests\runtime\test_model_factory.py" -ErrorAction SilentlyContinue
Move-Item -LiteralPath "backend\tests\test_model_recovery.py" -Destination "backend\tests\runtime\test_model_recovery.py" -ErrorAction SilentlyContinue
Move-Item -LiteralPath "backend\tests\test_model_registry.py" -Destination "backend\tests\runtime\test_model_registry.py" -ErrorAction SilentlyContinue
Move-Item -LiteralPath "backend\tests\test_runtime_config.py" -Destination "backend\tests\runtime\test_config.py" -ErrorAction SilentlyContinue
Move-Item -LiteralPath "backend\tests\test_admin_api.py" -Destination "backend\tests\api\test_admin.py" -ErrorAction SilentlyContinue
Move-Item -LiteralPath "backend\tests\test_model_selection_api.py" -Destination "backend\tests\api\test_model_selection.py" -ErrorAction SilentlyContinue
```

Patch moved runtime tests:

```text
app.agent.runtime.modeling -> app.agent.runtime.models
```

- [ ] **Step 7: Move remaining active flat tests deliberately**

Run:

```powershell
Move-Item -LiteralPath "backend\tests\test_tool_registry.py" -Destination "backend\tests\capabilities\test_catalog_existing.py" -ErrorAction SilentlyContinue
Move-Item -LiteralPath "backend\tests\test_web_search.py" -Destination "backend\tests\capabilities\test_web_existing.py" -ErrorAction SilentlyContinue
```

Patch moved capability tests:

```text
app.agent.tools.registry -> app.capabilities.catalog
app.agent.tools.web_search -> app.capabilities.web
ToolRegistry -> CapabilityCatalog
ToolDescriptor -> CapabilityDescriptor
build_tool_registry -> build_capability_catalog_from_tools
```

Then run:

```powershell
Get-ChildItem -Path "backend\tests" -File -Filter "test_*.py" | Select-Object -ExpandProperty Name
```

Expected: no output. `backend/tests/conftest.py` remains at the root and is not matched by this command.

- [ ] **Step 8: Run the reorganized test suite**

Run:

```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests -q
```

Expected: PASS.

- [ ] **Step 9: Commit test reorganization**

Run:

```powershell
git add -- backend/tests
git commit -m "test: organize backend tests by domain"
```

---

## Task 5: Update Architecture Docs And ADR

**Files:**
- Create: `docs/decisions/20260614-023-agent-coordinator-package-layout.md`
- Modify: `docs/architecture/backend.md`
- Modify: `docs/architecture/project-structure.md`
- Modify: `docs/reference/api-chat-runtime.md`
- Modify: `docs/reference/configuration.md`
- Modify: `docs/superpowers/specs/2026-06-11-opendesign-deep-agents-clean-core-design.md`
- Modify: `docs/superpowers/plans/2026-06-11-opendesign-deep-agents-clean-core-implementation.md`

- [ ] **Step 1: Create ADR 023**

Create `docs/decisions/20260614-023-agent-coordinator-package-layout.md` with:

```markdown
# ADR-023: Agent Coordinator Package Layout

Owner: OpenDesign Team
Status: Accepted
Last Updated: 2026-06-14
Review Due: 2026-06-28
Scope: backend

## 背景

ADR-022 将 OpenDesign agent 主线切换到 Deep Agents clean core。实现完成后，源码仍保留 `app.agent.deep` 和 `app.agent.tools` 等旧语义路径，容易把当前主线误解为旁路能力，也让工具 catalog、MCP 加载、工具过滤、旧 harness 过滤和 coordinator middleware 混在一起。

## 决策

后端 agent 主线采用 `app.agent.coordinator` 包。

- `backend/app/agent/graph.py` 仍是 LangGraph Agent Server graph factory。
- `app.agent.coordinator` 负责 Deep Agents coordinator factory、runtime context、state schema、subagents、CompositeBackend、HITL、model middleware 和 run-scoped MCP middleware。
- `app.capabilities` 负责公共 LangChain tool catalog、MCP tool loading、web tools 和通用 risk/read-only policy。
- `app.attachments`、`app.knowledge`、`app.mcp_runtime`、`app.integrations` 继续作为领域能力包存在。

不保留 `app.agent.deep` 或 `app.agent.tools` 兼容导出。

## 取代内容

以下模块不再是当前主线：

- `app.agent.deep`
- `app.agent.tools`
- `app.agent.context`
- `app.agent.prompting`
- `app.agent.runtime.memory`
- `app.agent.runtime.execution_context`
- 旧 tool hook/policy 执行体系

Deep Agents 官方 todo、filesystem、subagents、skills、summarization 和 HITL 是基础能力。

## 后果

收益：

- 主线包名表达产品角色，而不是底层框架细节。
- tools/capabilities 成为可复用公共层，不和 coordinator 编排耦合。
- 旧自研 prompt、compaction、memory 和 hook/policy 不再干扰主线。
- 后端测试可以围绕 coordinator、capabilities 和领域包组织。

代价：

- 这是内部破坏式改名，所有后端 import 和测试必须同步更新。
- 历史文档中的 `app.agent.deep` 只能作为历史路径出现，不能作为当前实现说明。

## 验证

```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests -q
npm run agent:check
```

## 回滚

不建议恢复 `app.agent.deep` 作为主线包名。如果迁移出现问题，应回退本次包布局提交，修正 import 或测试缺口后重新迁移。
```

- [ ] **Step 2: Update backend architecture document**

Patch `docs/architecture/backend.md`:

```text
backend/app/agent/deep/__init__.py -> backend/app/agent/coordinator/factory.py
build_opendesign_deep_agent -> build_opendesign_coordinator
OpenDesignDeepAgentState -> OpenDesignCoordinatorState
app.agent.tools.registry -> app.capabilities.factory / app.capabilities.catalog
```

Add this paragraph under the graph build flow:

```markdown
`make_graph` does not own tool classification or Deep Agents wiring. It opens
LangGraph persistence, builds the shared `CapabilityCatalog`, and delegates
the assistant construction to `app.agent.coordinator.factory`.
```

- [ ] **Step 3: Update project structure docs**

Patch `docs/architecture/project-structure.md` so the backend app section includes:

```markdown
- `backend/app/agent/coordinator/` - current Deep Agents coordinator mainline.
- `backend/app/agent/runtime/` - coordinator model construction and LangGraph persistence glue.
- `backend/app/capabilities/` - shared LangChain tool catalog, MCP loading, web tools, and tool risk policy.
```

Remove current-mainline descriptions for `backend/app/agent/deep/` and `backend/app/agent/tools/`.

- [ ] **Step 4: Update reference docs**

Patch `docs/reference/api-chat-runtime.md` and `docs/reference/configuration.md`:

```text
app.agent.deep -> app.agent.coordinator
DeepAgentState -> CoordinatorState only when referring to OpenDesign custom state
agent tools registry -> capabilities catalog
```

Keep references to official Deep Agents framework terminology unchanged.

- [ ] **Step 5: Update old superpowers design and plan status notes**

Patch the top status notes of:

- `docs/superpowers/specs/2026-06-11-opendesign-deep-agents-clean-core-design.md`
- `docs/superpowers/plans/2026-06-11-opendesign-deep-agents-clean-core-implementation.md`

Add:

```markdown
> Package layout note (2026-06-14): The implemented Deep Agents mainline now
> lives under `backend/app/agent/coordinator`, and shared tool capability code
> lives under `backend/app/capabilities`. Historical references to
> `backend/app/agent/deep` describe the original implementation path.
```

- [ ] **Step 6: Verify docs do not advertise old paths as current**

Run:

```powershell
Select-String -Path "docs\**\*.md" -Pattern "backend/app/agent/deep","app.agent.deep","backend/app/agent/tools","app.agent.tools"
```

Expected: any remaining matches are explicitly labeled as historical, replaced, deleted, or original implementation path.

- [ ] **Step 7: Commit docs**

Run:

```powershell
git add -- docs
git commit -m "docs: record coordinator package layout"
```

---

## Task 6: Final Cleanup And Verification

**Files:**
- Delete: all `__pycache__` directories under `backend/app` and `backend/tests`
- Verify: backend source and tests

- [ ] **Step 1: Remove Python bytecode caches**

Run:

```powershell
Get-ChildItem -Path "backend\app","backend\tests" -Recurse -Directory -Filter "__pycache__" | Remove-Item -Recurse -Force
```

- [ ] **Step 2: Verify no old package imports remain**

Run:

```powershell
Get-ChildItem -Path "backend\app","backend\tests" -Recurse -File -Filter "*.py" | Select-String -Pattern "app.agent.deep","app.agent.tools","app.agent.prompting","app.agent.context","app.agent.runtime.memory","app.agent.runtime.execution_context","OpenDesignDeepAgentState","build_opendesign_deep_agent","group_tools_for_deep_agent"
```

Expected: no output.

- [ ] **Step 3: Verify no old source directories remain**

Run:

```powershell
Test-Path "backend\app\agent\deep"
Test-Path "backend\app\agent\tools"
Test-Path "backend\app\agent\context.py"
Test-Path "backend\app\agent\prompting.py"
Test-Path "backend\app\agent\runtime\memory.py"
Test-Path "backend\app\agent\runtime\execution_context.py"
```

Expected:

```text
False
False
False
False
False
False
```

- [ ] **Step 4: Compile backend**

Run:

```powershell
backend\.venv\Scripts\python.exe -m compileall -q backend\app
```

Expected: exit code 0.

- [ ] **Step 5: Run backend tests**

Run:

```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests -q
```

Expected: PASS.

- [ ] **Step 6: Run Agent Server compatibility check**

Run:

```powershell
npm run agent:check
```

Expected: exit code 0.

- [ ] **Step 7: Inspect git status**

Run:

```powershell
git status --short
```

Expected: only intended package layout, test layout, docs, and bytecode cache deletions appear.

- [ ] **Step 8: Commit cleanup**

Run:

```powershell
git add -- backend docs
git commit -m "chore: finalize coordinator package cleanup"
```

## Self-Review Checklist

- [ ] Every code path that builds the agent imports `app.agent.coordinator`.
- [ ] No backend source or test imports `app.agent.deep`.
- [ ] No backend source or test imports `app.agent.tools`.
- [ ] `app.capabilities` does not import `app.agent.coordinator`.
- [ ] `app.agent.coordinator` may import `app.capabilities`.
- [ ] `OpenDesignCoordinatorState` does not define `todos`.
- [ ] `OpenDesignRunContext` contains user/project/model/capability flags/MCP snapshot inputs.
- [ ] MCP loading and MCP run-scoped enablement remain separate.
- [ ] HITL is still implemented through official `interrupt_on`.
- [ ] Docs state that old `deep` and `tools` paths are historical.
- [ ] `backend\.venv\Scripts\python.exe -m pytest backend\tests -q` passes.
- [ ] `npm run agent:check` passes.
