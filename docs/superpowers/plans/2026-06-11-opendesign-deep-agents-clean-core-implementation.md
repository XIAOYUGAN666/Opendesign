# OpenDesign Deep Agents Clean Core Implementation Plan

> Status note (2026-06-14): This plan/spec has been implemented as the current Deep Agents clean core. Current runtime facts live in `docs/architecture/*`, `docs/reference/*`, and `docs/decisions/20260611-022-deep-agents-clean-core.md`.

> Package layout note (2026-06-14): The implemented Deep Agents mainline now
> lives under `backend/app/agent/coordinator`, and shared tool capability code
> lives under `backend/app/capabilities`. Historical references to
> `backend/app/agent/deep` describe the original implementation path.

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 将 OpenDesign 主线 agent 从自研 LangGraph harness 迁移为 Deep Agents Clean Core，并让前端消费官方 event streaming/subagents/todos/HITL 投影。

**Architecture:** 后端保留 LangGraph Agent Server 入口，但 `agent` graph 由 `create_deep_agent` 生成。OpenDesign 业务能力通过 LangChain tools、Deep Agents subagents、Deep Agents skills、LangChain middleware 和 MCP adapter 接入；前端以 `@langchain/react useStream` 的 `messages`、`values.todos`、`subagents`、tool calls、interrupts 为唯一运行态来源。

**Tech Stack:** Python 3.11、Deep Agents 0.6.x、LangChain 1.3.x、LangGraph 1.2.x、LangGraph Agent Server、langchain-mcp-adapters 0.3.x、React 18、@langchain/react v1。

---

## 范围检查

本计划覆盖后端主线 graph、MCP 工具接入、附件 backend、Deep Agents skills、HITL、前端 event stream 状态投影和旧协议清理。它横跨多个文件，但这些改动围绕同一个可测试交付物：一个由 Deep Agents 驱动、可通过现有 LangGraph Agent Server 运行的 OpenDesign 主 assistant。执行时按任务顺序提交，每个任务都应保持可回滚。

执行前注意当前工作区仍可能留有旧 harness 清理的未提交删除和 `backend/app/agent/state.py` 修改。Task 1 会把这些清理作为迁移基线处理；不要用 `git reset --hard` 或还原用户改动。

## 文件结构

### 后端新增文件

- `backend/app/agent/deep/__init__.py`  
  Deep Agents Clean Core 包入口，导出 `build_opendesign_deep_agent`。

- `backend/app/agent/deep/context.py`  
  定义 `OpenDesignRunContext`，把用户、项目、模型、MCP run 级快照、附件引用放进 runtime context。

- `backend/app/agent/deep/state.py`  
  定义继承 `DeepAgentState` 的最小 OpenDesign 状态，只保留必须出现在 `stream.values` 的字段。

- `backend/app/agent/deep/modeling.py`  
  用 LangChain `wrap_model_call` 实现运行时模型选择，替代旧 `nodes.py` 的模型选择路径。

- `backend/app/agent/deep/mcp.py`  
  用 `langchain-mcp-adapters` 和 LangChain middleware 实现 run 级 MCP tools 注册、过滤和执行。

- `backend/app/agent/deep/backends.py`  
  构建 `CompositeBackend`，并提供 `/attachments/` 虚拟文件 backend。

- `backend/app/agent/deep/hitl.py`  
  构建 `interrupt_on` 高风险工具策略。

- `backend/app/agent/deep/subagents.py`  
  定义 `knowledge-researcher`、`rfem-docs-researcher`、`rfem-engineer`、`attachment-analyst`。

- `backend/app/agent/deep/tools.py`  
  汇总 OpenDesign 安全通用工具、知识工具、附件工具和 RFEM/MCP 工具分配。

- `backend/app/agent/deep/tracing.py`  
  构造 LangSmith trace tags/metadata，保持 run config 快照可查。

- `backend/tests/test_deep_agent_factory.py`  
  验证 `create_deep_agent` factory、state/context、subagents 和 checkpointer/store 接线。

- `backend/tests/test_deep_agent_mcp.py`  
  验证 MCP run 级快照、工具加载、工具冻结和高风险 metadata。

- `backend/tests/test_deep_agent_backends.py`  
  验证 `/attachments/` 虚拟路径、权限和大文件 bytes 不进入 state。

- `backend/tests/test_deep_agent_hitl.py`  
  验证 high-risk tools 进入 `interrupt_on`，只读工具不进入审批。

### 后端修改文件

- `backend/requirements.txt`  
  新增 `deepagents`，升级 MCP adapter，收敛 LangGraph runtime rc/dev 依赖到正式版本。

- `package.json`  
  简化 `agent:deps` no-deps workaround，保留 `agent:check` 对 event streaming v2 能力检查。

- `langgraph.json`  
  继续指向 `./backend/app/agent/graph.py:make_graph`，不改 assistant ID。

- `backend/app/agent/graph.py`  
  替换为 Deep Agent graph factory；删除显式 `StateGraph`、旧 knowledge branch、旧 task/team/background wiring。

- `backend/app/agent/state.py`  
  改成兼容导出层，指向 `backend/app/agent/deep/state.py` 的 `OpenDesignDeepAgentState`。

- `backend/app/agent/tools/mcp.py`  
  保留 MCP 配置读取、规范化、canonical tool name；移除旧 state-coupled dynamic ToolNode 路径。

- `backend/app/agent/tools/registry.py`  
  保留工具描述能力；新增 Deep Agents 迁移用的过滤函数，避免注册旧 todo/task/team/load_skill/compact 工具。

- `backend/app/attachments/tools.py`  
  保留现有附件 API 工具；删除/重标 mutation 工具时确保由 Deep Agents HITL 接管。

### 后端淘汰或删除文件

- `backend/app/agent/nodes.py`
- `backend/app/agent/routing.py`
- `backend/app/agent/tools/tasks.py`
- `backend/app/agent/tools/task_system.py`
- `backend/app/agent/tools/team.py`
- `backend/app/agent/tools/todos.py`
- `backend/app/agent/tools/skills.py`
- `backend/app/agent/tools/compact.py`
- `backend/tests/test_task_tool.py`
- `backend/tests/test_task_system_store.py`
- `backend/tests/test_task_system_tools.py`
- `backend/tests/test_team_idle_runner.py`
- `backend/tests/test_team_protocol_runtime.py`
- `backend/tests/test_team_runtime.py`
- `backend/tests/test_team_tools.py`
- `backend/tests/test_teammate_runner.py`
- `backend/tests/test_todo_write_tool.py`
- `backend/tests/test_compact_tool.py`
- `backend/tests/test_skill_loading.py`
- `backend/tests/test_knowledge_orchestrator.py`

删除必须等 Deep Agents 替换测试通过后执行，避免中途断掉现有测试基线。

### Skills 文件

- `backend/skills/rfem-modeling/SKILL.md`
- `backend/skills/rfem-approval-safety/SKILL.md`
- `backend/skills/knowledge-citation/SKILL.md`
- `backend/skills/attachment-analysis/SKILL.md`
- `backend/skills/engineering-reporting/SKILL.md`

### 前端新增文件

- `src/features/chat/lib/deepAgentStream.ts`  
  标准化 `stream.values.todos`、`stream.subagents`、subagent messages/tool calls。

- `src/features/chat/components/SubagentActivityPanel.tsx`  
  展示 Deep Agents subagents，替代旧 team/task 状态。

- `src/test/deep-agent-stream-state.test.ts`
- `src/test/deep-agent-subagents.test.tsx`

### 前端修改文件

- `src/features/chat/types.ts`  
  删除旧 `agent_tasks/background_tasks/team_*` 状态类型，新增 Deep Agent stream 类型。

- `src/features/chat/lib/agentState.ts`  
  收缩为 todo/subagent normalization，或者被 `deepAgentStream.ts` 替代。

- `src/features/chat/ChatLayout.tsx`  
  提交 context 中加入模型、MCP 快照、用户/项目；读取 `stream.values.todos` 和 `stream.subagents`。

- `src/features/chat/components/ConversationPane.tsx`  
  删除旧 team/background/task props，接入 `SubagentActivityPanel`。

- `src/features/chat/components/RunEventsPanel.tsx`  
  删除旧 background/team/protocol 分支，展示 todos、subagents、tool calls、interrupts。

- `src/features/chat/components/TaskBoard.tsx`  
  改为 Deep Agents todo/subagent 运行态面板，或从 `ChatShell` 右侧移除。

---

## Task 1: 完成旧 harness 清理基线

**Files:**
- Delete: `backend/app/agent/harness/__init__.py`
- Delete: `backend/app/agent/harness/errors.py`
- Delete: `backend/app/agent/harness/events.py`
- Delete: `backend/app/agent/harness/middleware.py`
- Delete: `backend/app/agent/harness/planner.py`
- Delete: `backend/app/agent/harness/projection.py`
- Delete: `backend/app/agent/harness/state.py`
- Delete: `backend/tests/test_harness_errors.py`
- Delete: `backend/tests/test_harness_events.py`
- Delete: `backend/tests/test_harness_planner.py`
- Delete: `backend/tests/test_harness_projection.py`
- Delete: `docs/superpowers/plans/2026-06-10-opendesign-harness-kernel.md`
- Delete: `docs/superpowers/specs/2026-06-10-opendesign-harness-kernel-design.md`
- Modify: `backend/app/agent/state.py`

- [ ] **Step 1: Verify the cleanup diff is limited to the old harness plan**

Run:

```powershell
git status --short
```

Expected: the files listed above show as deleted, and `backend/app/agent/state.py` shows as modified. If other unrelated files appear, leave them unstaged and continue only with the files listed in this task.

- [ ] **Step 2: Ensure `AgentState` no longer contains harness-kernel layered fields**

`backend/app/agent/state.py` must not contain these field names:

```text
conversation
runtime
harness
model
tools
extensions
planning
memory
context
knowledge
tasks
ui
```

Run:

```powershell
Select-String -Path "backend/app/agent/state.py" -Pattern "conversation","runtime","harness","extensions","planning","memory","context","tasks","ui" -CaseSensitive
```

Expected: no output for the removed layered-state field names. If `knowledge` appears only as an existing legacy knowledge field, leave it for the later Deep Agents replacement task.

- [ ] **Step 3: Compile the current state module**

Run:

```powershell
backend\.venv\Scripts\python.exe -m py_compile backend\app\agent\state.py
```

Expected: command exits with code 0 and prints no Python syntax error.

- [ ] **Step 4: Stage and commit the cleanup baseline**

Run:

```powershell
git add -- backend/app/agent/state.py backend/app/agent/harness backend/tests/test_harness_errors.py backend/tests/test_harness_events.py backend/tests/test_harness_planner.py backend/tests/test_harness_projection.py docs/superpowers/plans/2026-06-10-opendesign-harness-kernel.md docs/superpowers/specs/2026-06-10-opendesign-harness-kernel-design.md
git commit -m "chore: remove old harness kernel plan"
```

Expected: one commit that only contains the old harness cleanup baseline.

---

## Task 2: 更新 Deep Agents 依赖和运行脚本

**Files:**
- Modify: `backend/requirements.txt`
- Modify: `package.json`
- Modify: `package-lock.json`

- [ ] **Step 1: Update Python requirements**

Patch `backend/requirements.txt` so the LangChain runtime block includes these exact constraints:

```text
langgraph>=1.2.0,<1.3.0
langgraph-checkpoint-sqlite>=3.1.0,<3.2.0
langgraph-cli==0.4.26
langgraph-api==0.9.0
langgraph-runtime-inmem==0.29.0
langgraph-sdk>=0.4.2,<0.5.0
langchain>=1.3.1,<1.4.0
langchain-core>=1.4.0,<2.0.0
deepagents>=0.6.8,<0.7.0
langsmith>=0.3.0,<0.5.0
langchain-mcp-adapters>=0.3.0,<0.4.0
```

Keep the existing provider packages such as `langchain-openai`, `langchain-deepseek`, `langchain-tavily`, `langchain-chroma`, and `langchain-community`.

- [ ] **Step 2: Simplify `agent:deps` in `package.json`**

Replace the existing `agent:deps` script with:

```json
"agent:deps": "backend\\.venv\\Scripts\\python.exe -m pip install --pre --upgrade -r backend/requirements.txt"
```

Replace `@langchain/react` with:

```json
"@langchain/react": "^1.0.22"
```

Keep `@langchain/core` as:

```json
"@langchain/core": "^1.1.48"
```

- [ ] **Step 3: Refresh dependencies**

Run:

```powershell
npm install
npm run agent:deps
```

Expected: `package-lock.json` updates, and pip installs `deepagents>=0.6.8,<0.7.0`, `langchain-mcp-adapters>=0.3.0,<0.4.0`, `langgraph-api==0.9.0`, and `langgraph-runtime-inmem==0.29.0`.

- [ ] **Step 4: Verify imports**

Run:

```powershell
backend\.venv\Scripts\python.exe - <<'PY'
from deepagents import DeepAgentState, create_deep_agent
from deepagents.backends import CompositeBackend, StateBackend, StoreBackend
from langchain.agents.middleware import wrap_model_call
from langchain_mcp_adapters.client import MultiServerMCPClient
print("deepagents-imports-ok")
PY
```

Expected output:

```text
deepagents-imports-ok
```

- [ ] **Step 5: Commit dependency changes**

Run:

```powershell
git add -- backend/requirements.txt package.json package-lock.json
git commit -m "chore: add Deep Agents runtime dependencies"
```

---

## Task 3: 新增 Deep Agent context、state 和模型 middleware

**Files:**
- Create: `backend/app/agent/deep/__init__.py`
- Create: `backend/app/agent/deep/context.py`
- Create: `backend/app/agent/deep/state.py`
- Create: `backend/app/agent/deep/modeling.py`
- Modify: `backend/app/agent/state.py`
- Test: `backend/tests/test_deep_agent_factory.py`

- [ ] **Step 1: Write failing tests for context and model selection**

Create `backend/tests/test_deep_agent_factory.py` with:

```python
from __future__ import annotations

from types import SimpleNamespace

from app.agent.deep.context import OpenDesignRunContext, context_from_submit
from app.agent.deep.modeling import resolve_model_name
from app.agent.deep.state import OpenDesignDeepAgentState


def test_context_from_submit_uses_runtime_context_before_state() -> None:
    settings = SimpleNamespace(default_model="mock:assistant")
    context = context_from_submit(
        {
            "user_id": "user-a",
            "project_id": "project-a",
            "model": "openai:gpt-5.4-mini",
            "enabled_mcp_servers": ["rfem"],
            "enabled_tool_groups": ["rfem.read"],
        },
        {"model_selection": {"mode": "manual", "model_id": "deepseek:deepseek-v4-pro"}},
        settings,
    )

    assert context == OpenDesignRunContext(
        user_id="user-a",
        project_id="project-a",
        model="openai:gpt-5.4-mini",
        enabled_mcp_servers=("rfem",),
        enabled_tool_groups=("rfem.read",),
        attachment_refs=(),
    )


def test_context_from_submit_falls_back_to_state_model_selection() -> None:
    settings = SimpleNamespace(default_model="mock:assistant")
    context = context_from_submit(
        {},
        {"model_selection": {"mode": "manual", "model_id": "deepseek:deepseek-v4-pro"}},
        settings,
    )

    assert context.model == "deepseek:deepseek-v4-pro"


def test_resolve_model_name_rejects_empty_values() -> None:
    settings = SimpleNamespace(default_model="mock:assistant")
    assert resolve_model_name("", settings) == "mock:assistant"
    assert resolve_model_name(None, settings) == "mock:assistant"
    assert resolve_model_name(" openai:gpt-5.4-mini ", settings) == "openai:gpt-5.4-mini"


def test_deep_agent_state_extends_deep_agent_state() -> None:
    assert "__annotations__" in OpenDesignDeepAgentState.__dict__
    assert "pending_attachments" in OpenDesignDeepAgentState.__annotations__
    assert "mcp_snapshot" in OpenDesignDeepAgentState.__annotations__
```

- [ ] **Step 2: Run the failing test**

Run:

```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests\test_deep_agent_factory.py -q
```

Expected: FAIL with `ModuleNotFoundError: No module named 'app.agent.deep'`.

- [ ] **Step 3: Create Deep Agents package entry**

Create `backend/app/agent/deep/__init__.py`:

```python
from __future__ import annotations

from app.agent.deep.context import OpenDesignRunContext
from app.agent.deep.state import OpenDesignDeepAgentState

__all__ = ["OpenDesignDeepAgentState", "OpenDesignRunContext"]
```

- [ ] **Step 4: Create runtime context module**

Create `backend/app/agent/deep/context.py`:

```python
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class OpenDesignRunContext:
    user_id: str = "local-user"
    project_id: str = "local-project"
    model: str = "mock:assistant"
    enabled_mcp_servers: Sequence[str] = ()
    enabled_tool_groups: Sequence[str] = ()
    attachment_refs: Sequence[str] = ()


def _clean_text(value: Any) -> str:
    return str(value or "").strip()


def _clean_tuple(value: Any) -> Sequence[str]:
    if not isinstance(value, list | tuple):
        return ()
    result: list[str] = []
    for item in value:
        text = _clean_text(item)
        if text and text not in result:
            result.append(text)
    return tuple(result)


def _model_from_state(state: dict[str, Any], default_model: str) -> str:
    selection = state.get("model_selection")
    if not isinstance(selection, dict):
        return default_model
    if selection.get("mode") != "manual":
        return default_model
    model_id = _clean_text(selection.get("model_id"))
    return model_id or default_model


def context_from_submit(
    runtime_context: dict[str, Any] | None,
    state: dict[str, Any] | None,
    settings: Any,
) -> OpenDesignRunContext:
    raw_context = runtime_context or {}
    raw_state = state or {}
    default_model = _clean_text(getattr(settings, "default_model", "")) or "mock:assistant"
    model = _clean_text(raw_context.get("model")) or _model_from_state(raw_state, default_model)
    return OpenDesignRunContext(
        user_id=_clean_text(raw_context.get("user_id")) or "local-user",
        project_id=_clean_text(raw_context.get("project_id")) or "local-project",
        model=model,
        enabled_mcp_servers=_clean_tuple(raw_context.get("enabled_mcp_servers")),
        enabled_tool_groups=_clean_tuple(raw_context.get("enabled_tool_groups")),
        attachment_refs=_clean_tuple(raw_context.get("attachment_refs")),
    )
```

- [ ] **Step 5: Create custom Deep Agent state**

Create `backend/app/agent/deep/state.py`:

```python
from __future__ import annotations

from typing import Any

from deepagents import DeepAgentState


class OpenDesignDeepAgentState(DeepAgentState, total=False):
    web_search_enabled: bool
    dlubal_knowledge_enabled: bool
    pending_attachments: list[dict[str, Any]]
    attachment_refs: list[dict[str, Any]]
    mcp_snapshot: dict[str, Any]
    selected_model: dict[str, Any]
    model_trace: list[dict[str, Any]]
```

- [ ] **Step 6: Re-export the new state from the legacy path**

Replace `backend/app/agent/state.py` with:

```python
from __future__ import annotations

from app.agent.deep.state import OpenDesignDeepAgentState

AgentState = OpenDesignDeepAgentState

__all__ = ["AgentState", "OpenDesignDeepAgentState"]
```

- [ ] **Step 7: Create model middleware**

Create `backend/app/agent/deep/modeling.py`:

```python
from __future__ import annotations

from collections.abc import Callable
from typing import Any

from langchain.agents.middleware import ModelRequest, ModelResponse, wrap_model_call

from app.agent.runtime.modeling import build_model
from app.runtime.config import SETTINGS


def resolve_model_name(value: Any, settings: Any = SETTINGS) -> str:
    requested = str(value or "").strip()
    if requested:
        return requested
    return str(getattr(settings, "default_model", "") or "mock:assistant").strip()


@wrap_model_call
def configurable_model(
    request: ModelRequest,
    handler: Callable[[ModelRequest], ModelResponse],
) -> ModelResponse:
    context = getattr(request.runtime, "context", None)
    model_name = resolve_model_name(getattr(context, "model", None), SETTINGS)
    model = build_model(model_name, SETTINGS)
    return handler(request.override(model=model))
```

- [ ] **Step 8: Run tests**

Run:

```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests\test_deep_agent_factory.py -q
```

Expected: all tests in `test_deep_agent_factory.py` pass.

- [ ] **Step 9: Commit context/state/model middleware**

Run:

```powershell
git add -- backend/app/agent/deep backend/app/agent/state.py backend/tests/test_deep_agent_factory.py
git commit -m "feat: add Deep Agent context and model middleware"
```

---

## Task 4: 实现 run 级 MCP 工具 middleware

**Files:**
- Create: `backend/app/agent/deep/mcp.py`
- Modify: `backend/app/agent/tools/mcp.py`
- Test: `backend/tests/test_deep_agent_mcp.py`

- [ ] **Step 1: Write failing tests for run-scoped MCP snapshot and filtering**

Create `backend/tests/test_deep_agent_mcp.py` with:

```python
from __future__ import annotations

from types import SimpleNamespace

import pytest
from langchain_core.tools import tool

from app.agent.deep.context import OpenDesignRunContext
from app.agent.deep.mcp import (
    McpToolBundle,
    enabled_mcp_snapshot,
    filter_tools_for_context,
)


@tool
def read_rfem_model() -> str:
    """Read RFEM model."""
    return "model"


@tool
def write_rfem_model() -> str:
    """Write RFEM model."""
    return "written"


def test_enabled_mcp_snapshot_is_stable_and_serializable() -> None:
    context = OpenDesignRunContext(
        user_id="user-a",
        project_id="project-a",
        model="mock:assistant",
        enabled_mcp_servers=("rfem", "knowledge"),
        enabled_tool_groups=("rfem.read",),
    )

    assert enabled_mcp_snapshot(context) == {
        "enabled_mcp_servers": ["rfem", "knowledge"],
        "enabled_tool_groups": ["rfem.read"],
    }


def test_filter_tools_for_context_keeps_allowed_groups() -> None:
    read_rfem_model.metadata = {"mcp_server": "rfem", "tool_group": "rfem.read"}
    write_rfem_model.metadata = {"mcp_server": "rfem", "tool_group": "rfem.write"}
    context = OpenDesignRunContext(
        enabled_mcp_servers=("rfem",),
        enabled_tool_groups=("rfem.read",),
    )

    selected = filter_tools_for_context([read_rfem_model, write_rfem_model], context)

    assert [tool.name for tool in selected] == ["read_rfem_model"]


@pytest.mark.asyncio
async def test_mcp_tool_bundle_indexes_tools_by_name() -> None:
    bundle = McpToolBundle([read_rfem_model])
    assert bundle.tool_names == {"read_rfem_model"}
    assert bundle.tool_by_name("read_rfem_model") is read_rfem_model
```

- [ ] **Step 2: Run the failing test**

Run:

```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests\test_deep_agent_mcp.py -q
```

Expected: FAIL because `app.agent.deep.mcp` does not exist.

- [ ] **Step 3: Implement MCP bundle and filtering**

Create `backend/app/agent/deep/mcp.py`:

```python
from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any

from langchain.agents.middleware import AgentMiddleware, ModelRequest, ToolCallRequest
from langchain_core.tools import BaseTool

from app.agent.deep.context import OpenDesignRunContext
from app.agent.tools.mcp import load_tools_for_connectors
from app.runtime.config import SETTINGS


@dataclass(frozen=True, slots=True)
class McpToolBundle:
    tools: Sequence[BaseTool]

    @property
    def tool_names(self) -> set[str]:
        return {str(tool.name) for tool in self.tools}

    def tool_by_name(self, name: str) -> BaseTool | None:
        for tool in self.tools:
            if str(tool.name) == name:
                return tool
        return None


def enabled_mcp_snapshot(context: OpenDesignRunContext) -> dict[str, list[str]]:
    return {
        "enabled_mcp_servers": list(context.enabled_mcp_servers),
        "enabled_tool_groups": list(context.enabled_tool_groups),
    }


def _tool_group(tool: BaseTool) -> str:
    metadata = getattr(tool, "metadata", None)
    if isinstance(metadata, dict):
        value = metadata.get("tool_group") or metadata.get("opendesign_tool_group")
        if value:
            return str(value)
    return str(getattr(tool, "name", ""))


def _tool_server(tool: BaseTool) -> str:
    metadata = getattr(tool, "metadata", None)
    if isinstance(metadata, dict):
        value = metadata.get("mcp_server") or metadata.get("connector_id")
        if value:
            return str(value)
    return ""


def filter_tools_for_context(
    tools: Sequence[BaseTool],
    context: OpenDesignRunContext,
) -> list[BaseTool]:
    enabled_servers = set(context.enabled_mcp_servers)
    enabled_groups = set(context.enabled_tool_groups)
    selected: list[BaseTool] = []
    for tool in tools:
        server = _tool_server(tool)
        group = _tool_group(tool)
        if enabled_servers and server not in enabled_servers:
            continue
        if enabled_groups and group not in enabled_groups:
            continue
        selected.append(tool)
    return selected


class RunScopedMcpToolsMiddleware(AgentMiddleware):
    def __init__(self) -> None:
        self._cache: dict[str, McpToolBundle] = {}

    async def _bundle_for_context(self, context: OpenDesignRunContext) -> McpToolBundle:
        key = "\n".join(
            (
                "\x1f".join(context.enabled_mcp_servers),
                "\x1f".join(context.enabled_tool_groups),
            )
        )
        cached = self._cache.get(key)
        if cached is not None:
            return cached
        tools = await load_tools_for_connectors(SETTINGS, list(context.enabled_mcp_servers))
        selected = filter_tools_for_context(tools, context)
        bundle = McpToolBundle(selected)
        self._cache[key] = bundle
        return bundle

    async def awrap_model_call(self, request: ModelRequest, handler: Callable[[ModelRequest], Any]) -> Any:
        context = request.runtime.context
        if not isinstance(context, OpenDesignRunContext):
            return await handler(request)
        bundle = await self._bundle_for_context(context)
        if not bundle.tools:
            return await handler(request)
        return await handler(request.override(tools=[*request.tools, *bundle.tools]))

    async def awrap_tool_call(self, request: ToolCallRequest, handler: Callable[[ToolCallRequest], Any]) -> Any:
        context = request.runtime.context
        if not isinstance(context, OpenDesignRunContext):
            return await handler(request)
        bundle = await self._bundle_for_context(context)
        tool_name = str(request.tool_call.get("name") or "")
        tool = bundle.tool_by_name(tool_name)
        if tool is None:
            return await handler(request)
        return await handler(request.override(tool=tool))
```

- [ ] **Step 4: Keep canonical MCP naming in the legacy MCP module**

In `backend/app/agent/tools/mcp.py`, keep these functions unchanged because Deep Agents MCP middleware reuses them:

```python
normalize_mcp_name
build_mcp_tool_name
parse_mcp_tool_name
canonicalize_mcp_tool
load_tools_for_connectors
```

Remove usage of `McpToolProvider.tools_for_state` only when Task 7 replaces the old dynamic `ToolNode`.

- [ ] **Step 5: Run MCP tests**

Run:

```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests\test_deep_agent_mcp.py -q
```

Expected: all tests pass.

- [ ] **Step 6: Commit MCP middleware**

Run:

```powershell
git add -- backend/app/agent/deep/mcp.py backend/app/agent/tools/mcp.py backend/tests/test_deep_agent_mcp.py
git commit -m "feat: add run scoped MCP middleware"
```

---

## Task 5: 实现 Deep Agents CompositeBackend 和附件虚拟文件系统

**Files:**
- Create: `backend/app/agent/deep/backends.py`
- Modify: `backend/app/attachments/tools.py`
- Test: `backend/tests/test_deep_agent_backends.py`

- [ ] **Step 1: Write failing tests for `/attachments/` virtual paths**

Create `backend/tests/test_deep_agent_backends.py` with:

```python
from __future__ import annotations

from pathlib import Path

from app.agent.deep.backends import AttachmentBlobBackend, build_deep_agent_backend
from app.attachments.models import AttachmentRecord
from app.attachments.store import AttachmentStore


def _record(tmp_path: Path) -> AttachmentRecord:
    text_path = tmp_path / "thread-a" / "att-1" / "extracted.txt"
    text_path.parent.mkdir(parents=True)
    text_path.write_text("hello attachment", encoding="utf-8")
    return AttachmentRecord(
        thread_id="thread-a",
        attachment_id="att-1",
        message_id=None,
        original_name="notes.txt",
        display_name="notes.txt",
        kind="text",
        mime_type="text/plain",
        size_bytes=16,
        sha256="abc",
        status="ready",
        storage_path="thread-a/att-1/original.txt",
        thumbnail_path=None,
        extracted_text_path="thread-a/att-1/extracted.txt",
        page_count=None,
        char_count=16,
        model_input_mode="text",
        error_message=None,
        created_at="2026-06-11T00:00:00+00:00",
        updated_at="2026-06-11T00:00:00+00:00",
        deleted_at=None,
    )


def test_attachment_backend_lists_thread_attachments(tmp_path: Path) -> None:
    store = AttachmentStore(tmp_path / "attachments.sqlite")
    store.upsert(_record(tmp_path))
    backend = AttachmentBlobBackend(store=store, storage_root=tmp_path, thread_id="thread-a")

    result = backend.ls("/attachments/")

    assert result.error is None
    assert any(info.path == "/attachments/att-1/notes.txt" for info in result.files)


def test_attachment_backend_reads_extracted_text(tmp_path: Path) -> None:
    store = AttachmentStore(tmp_path / "attachments.sqlite")
    store.upsert(_record(tmp_path))
    backend = AttachmentBlobBackend(store=store, storage_root=tmp_path, thread_id="thread-a")

    result = backend.read("/attachments/att-1/notes.txt")

    assert result.error is None
    assert result.file_data.decode("utf-8") == "hello attachment"


def test_build_deep_agent_backend_returns_composite_backend(tmp_path: Path) -> None:
    store = AttachmentStore(tmp_path / "attachments.sqlite")
    backend = build_deep_agent_backend(
        attachment_store=store,
        attachment_storage_root=tmp_path,
        thread_id="thread-a",
    )

    assert backend.__class__.__name__ == "CompositeBackend"
```

- [ ] **Step 2: Run the failing test**

Run:

```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests\test_deep_agent_backends.py -q
```

Expected: FAIL because `app.agent.deep.backends` does not exist.

- [ ] **Step 3: Implement `AttachmentBlobBackend`**

Create `backend/app/agent/deep/backends.py` with:

```python
from __future__ import annotations

import fnmatch
from pathlib import Path

from deepagents.backends import CompositeBackend, StateBackend, StoreBackend
from deepagents.backends.protocol import BackendProtocol, GlobResult, GrepResult, LsResult, ReadResult
from deepagents.backends.types import FileInfo

from app.attachments.store import AttachmentStore
from app.attachments.storage import AttachmentStorage


class AttachmentBlobBackend(BackendProtocol):
    def __init__(
        self,
        *,
        store: AttachmentStore,
        storage_root: str | Path,
        thread_id: str,
    ) -> None:
        self.store = store
        self.storage = AttachmentStorage(storage_root)
        self.thread_id = thread_id

    def _records(self):
        return self.store.list_thread(self.thread_id)

    def _path_for_record(self, attachment_id: str) -> str | None:
        for record in self._records():
            if record.attachment_id != attachment_id:
                continue
            safe_name = record.display_name.replace("/", "_").replace("\\", "_")
            return f"/attachments/{record.attachment_id}/{safe_name}"
        return None

    def _record_for_path(self, file_path: str):
        clean = file_path.strip()
        parts = [part for part in clean.split("/") if part]
        if len(parts) < 2 or parts[0] != "attachments":
            return None
        attachment_id = parts[1]
        for record in self._records():
            if record.attachment_id == attachment_id:
                return record
        return None

    def ls(self, path: str) -> LsResult:
        if path.rstrip("/") not in {"", "/attachments"}:
            return LsResult(files=[], error=f"Unsupported attachments path: {path}")
        files = []
        for record in self._records():
            virtual_path = self._path_for_record(record.attachment_id)
            if virtual_path is None:
                continue
            files.append(
                FileInfo(
                    path=virtual_path,
                    size=record.char_count or record.size_bytes,
                    modified_at=record.updated_at,
                )
            )
        return LsResult(files=files, error=None)

    def read(self, file_path: str, offset: int = 0, limit: int = 2000) -> ReadResult:
        record = self._record_for_path(file_path)
        if record is None:
            return ReadResult(file_data=b"", error="Attachment not found")
        if record.status == "deleted":
            return ReadResult(file_data=b"", error="Attachment deleted")
        if not record.extracted_text_path:
            return ReadResult(file_data=b"", error="Attachment has no extracted text")
        try:
            text_path = self.storage.safe_relative_path(record.extracted_text_path)
            data = text_path.read_text(encoding="utf-8")
        except FileNotFoundError:
            return ReadResult(file_data=b"", error="Attachment text file missing")
        except ValueError:
            return ReadResult(file_data=b"", error="Attachment path is unsafe")
        sliced = data[offset : offset + limit]
        return ReadResult(file_data=sliced.encode("utf-8"), error=None)

    def glob(self, pattern: str, path: str | None = None) -> GlobResult:
        prefix = path or "/attachments/"
        listed = self.ls(prefix)
        if listed.error:
            return GlobResult(matches=[], error=listed.error)
        matches = [info.path for info in listed.files if fnmatch.fnmatch(info.path, pattern)]
        return GlobResult(matches=matches, error=None)

    def grep(self, pattern: str, path: str | None = None, glob: str | None = None) -> GrepResult:
        listed = self.ls(path or "/attachments/")
        if listed.error:
            return GrepResult(matches=[], error=listed.error)
        matches = []
        for info in listed.files:
            if glob and not fnmatch.fnmatch(info.path, glob):
                continue
            read = self.read(info.path, offset=0, limit=200_000)
            if read.error:
                continue
            text = read.file_data.decode("utf-8", errors="replace")
            for line_no, line in enumerate(text.splitlines(), start=1):
                if pattern in line:
                    matches.append({"path": info.path, "line": line_no, "text": line})
        return GrepResult(matches=matches, error=None)


def build_deep_agent_backend(
    *,
    attachment_store: AttachmentStore,
    attachment_storage_root: str | Path,
    thread_id: str,
) -> CompositeBackend:
    return CompositeBackend(
        default=StateBackend(),
        routes={
            "/memories/": StoreBackend(namespace=lambda rt: (rt.server_info.user.identity, "memories")),
            "/project/": StoreBackend(namespace=lambda rt: (rt.server_info.user.identity, "project")),
            "/attachments/": AttachmentBlobBackend(
                store=attachment_store,
                storage_root=attachment_storage_root,
                thread_id=thread_id,
            ),
        },
    )
```

- [ ] **Step 4: Mark mutation attachment tools as high risk**

In `backend/app/attachments/tools.py`, ensure `rename_attachment` and `delete_attachment` still carry:

```python
tools[2].metadata = _metadata(read_only=False, risk_level="high")
tools[3].metadata = _metadata(read_only=False, risk_level="high")
```

Do not remove the tools yet; they are still useful as explicit high-risk LangChain tools while the filesystem backend exposes read access.

- [ ] **Step 5: Run backend tests**

Run:

```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests\test_deep_agent_backends.py backend\tests\test_attachments_tools.py -q
```

Expected: all selected tests pass.

- [ ] **Step 6: Commit backend adapter**

Run:

```powershell
git add -- backend/app/agent/deep/backends.py backend/app/attachments/tools.py backend/tests/test_deep_agent_backends.py
git commit -m "feat: add Deep Agents attachment backend"
```

---

## Task 6: 定义工具分配、subagents 和 HITL 策略

**Files:**
- Create: `backend/app/agent/deep/tools.py`
- Create: `backend/app/agent/deep/subagents.py`
- Create: `backend/app/agent/deep/hitl.py`
- Test: `backend/tests/test_deep_agent_hitl.py`
- Test: `backend/tests/test_deep_agent_factory.py`

- [ ] **Step 1: Extend factory tests for subagent specs**

Append to `backend/tests/test_deep_agent_factory.py`:

```python
from app.agent.deep.subagents import build_subagents


def test_build_subagents_contains_required_open_design_agents() -> None:
    subagents = build_subagents(
        knowledge_tools=[],
        rfem_tools=[],
        attachment_tools=[],
    )
    names = {subagent["name"] for subagent in subagents}

    assert names == {
        "knowledge-researcher",
        "rfem-docs-researcher",
        "rfem-engineer",
        "attachment-analyst",
    }
```

- [ ] **Step 2: Write HITL tests**

Create `backend/tests/test_deep_agent_hitl.py`:

```python
from __future__ import annotations

from langchain_core.tools import tool

from app.agent.deep.hitl import build_interrupt_policy


@tool
def read_model() -> str:
    """Read model."""
    return "ok"


@tool
def write_model() -> str:
    """Write model."""
    return "ok"


def test_interrupt_policy_includes_high_risk_tools() -> None:
    read_model.metadata = {"risk_level": "read", "read_only": True}
    write_model.metadata = {"risk_level": "high", "read_only": False}

    policy = build_interrupt_policy([read_model, write_model])

    assert "write_model" in policy
    assert "read_model" not in policy
    assert policy["write_model"] == {"allowed_decisions": ["approve", "edit", "reject"]}
```

- [ ] **Step 3: Run failing tests**

Run:

```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests\test_deep_agent_factory.py backend\tests\test_deep_agent_hitl.py -q
```

Expected: FAIL because `app.agent.deep.subagents` and `app.agent.deep.hitl` do not exist.

- [ ] **Step 4: Implement HITL policy**

Create `backend/app/agent/deep/hitl.py`:

```python
from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from langchain_core.tools import BaseTool


def _metadata(tool: BaseTool) -> dict[str, Any]:
    raw = getattr(tool, "metadata", None)
    return dict(raw) if isinstance(raw, dict) else {}


def _is_high_risk(tool: BaseTool) -> bool:
    metadata = _metadata(tool)
    risk = str(metadata.get("risk_level") or "").strip().lower()
    if risk == "high":
        return True
    read_only = metadata.get("read_only")
    if isinstance(read_only, bool):
        return not read_only
    return False


def build_interrupt_policy(tools: Sequence[BaseTool]) -> dict[str, dict[str, list[str]]]:
    policy: dict[str, dict[str, list[str]]] = {}
    for tool in tools:
        if _is_high_risk(tool):
            policy[str(tool.name)] = {"allowed_decisions": ["approve", "edit", "reject"]}
    return policy
```

- [ ] **Step 5: Implement subagent specs**

Create `backend/app/agent/deep/subagents.py`:

```python
from __future__ import annotations

from collections.abc import Sequence

from langchain_core.tools import BaseTool


def build_subagents(
    *,
    knowledge_tools: Sequence[BaseTool],
    rfem_tools: Sequence[BaseTool],
    attachment_tools: Sequence[BaseTool],
) -> list[dict]:
    return [
        {
            "name": "knowledge-researcher",
            "description": "检索 OpenDesign 项目知识、历史决策、附件索引和通用文档。",
            "system_prompt": (
                "你是 OpenDesign 知识研究子代理。优先使用只读检索工具，返回 evidence summary、"
                "来源、置信度和无法确认的内容。不要执行写操作。"
            ),
            "tools": list(knowledge_tools),
        },
        {
            "name": "rfem-docs-researcher",
            "description": "检索 Dlubal/RFEM 官方文档、API、示例和规范资料。",
            "system_prompt": (
                "你是 RFEM 文档研究子代理。回答必须说明依据，区分官方文档、项目知识和推断。"
            ),
            "tools": list(knowledge_tools),
        },
        {
            "name": "rfem-engineer",
            "description": "读取、分析和必要时修改 RFEM 模型；写操作必须经过 HITL。",
            "system_prompt": (
                "你是 RFEM 工程子代理。任何会修改模型、提交计算、保存、覆盖或导出的动作，"
                "必须通过工具审批流执行。先解释目标对象、风险级别和预期影响。"
            ),
            "tools": list(rfem_tools),
        },
        {
            "name": "attachment-analyst",
            "description": "读取附件、摘要附件、提取结构化信息并说明引用路径。",
            "system_prompt": (
                "你是附件分析子代理。通过 /attachments/ 虚拟路径读取附件，避免暴露真实存储路径。"
            ),
            "tools": list(attachment_tools),
        },
    ]
```

- [ ] **Step 6: Implement tool grouping**

Create `backend/app/agent/deep/tools.py`:

```python
from __future__ import annotations

from dataclasses import dataclass

from langchain_core.tools import BaseTool

from app.agent.tools.registry import (
    is_compact_tool,
    is_load_skill_tool,
    is_task_system_tool,
    is_task_tool,
    is_team_tool,
    is_todo_write_tool,
)


@dataclass(frozen=True, slots=True)
class DeepAgentToolGroups:
    coordinator_tools: list[BaseTool]
    knowledge_tools: list[BaseTool]
    rfem_tools: list[BaseTool]
    attachment_tools: list[BaseTool]
    high_risk_tools: list[BaseTool]


def _group(tool: BaseTool) -> str:
    metadata = getattr(tool, "metadata", None)
    if isinstance(metadata, dict):
        return str(metadata.get("opendesign_tool_group") or metadata.get("tool_group") or "")
    return ""


def _risk(tool: BaseTool) -> str:
    metadata = getattr(tool, "metadata", None)
    if isinstance(metadata, dict):
        return str(metadata.get("risk_level") or "").lower()
    return ""


def _is_legacy_harness_tool(tool: BaseTool) -> bool:
    return any(
        predicate(tool)
        for predicate in [
            is_compact_tool,
            is_load_skill_tool,
            is_task_system_tool,
            is_task_tool,
            is_team_tool,
            is_todo_write_tool,
        ]
    )


def group_tools_for_deep_agent(tools: list[BaseTool]) -> DeepAgentToolGroups:
    coordinator: list[BaseTool] = []
    knowledge: list[BaseTool] = []
    rfem: list[BaseTool] = []
    attachments: list[BaseTool] = []
    high_risk: list[BaseTool] = []
    for tool in tools:
        if _is_legacy_harness_tool(tool):
            continue
        group = _group(tool)
        if _risk(tool) == "high":
            high_risk.append(tool)
        if group in {"dlubal_knowledge", "knowledge"}:
            knowledge.append(tool)
        elif group.startswith("rfem"):
            rfem.append(tool)
        elif group == "attachments":
            attachments.append(tool)
        else:
            coordinator.append(tool)
    return DeepAgentToolGroups(
        coordinator_tools=coordinator,
        knowledge_tools=knowledge,
        rfem_tools=rfem,
        attachment_tools=attachments,
        high_risk_tools=high_risk,
    )
```

- [ ] **Step 7: Run tests**

Run:

```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests\test_deep_agent_factory.py backend\tests\test_deep_agent_hitl.py -q
```

Expected: all selected tests pass.

- [ ] **Step 8: Commit tool grouping and subagents**

Run:

```powershell
git add -- backend/app/agent/deep/tools.py backend/app/agent/deep/subagents.py backend/app/agent/deep/hitl.py backend/tests/test_deep_agent_factory.py backend/tests/test_deep_agent_hitl.py
git commit -m "feat: define Deep Agent subagents and approval policy"
```

---

## Task 7: 替换 `graph.py` 为 `create_deep_agent`

**Files:**
- Modify: `backend/app/agent/graph.py`
- Modify: `backend/app/agent/deep/__init__.py`
- Test: `backend/tests/test_deep_agent_factory.py`
- Test: `backend/tests/test_langgraph_agent.py`

- [ ] **Step 1: Add factory test for compiled Deep Agent**

Append to `backend/tests/test_deep_agent_factory.py`:

```python
from app.agent.deep import build_opendesign_deep_agent


def test_build_opendesign_deep_agent_returns_compiled_graph(tmp_path) -> None:
    settings = SimpleNamespace(
        default_model="mock:assistant",
        attachment_db_path=tmp_path / "attachments.sqlite",
        attachment_storage_root=tmp_path / "attachments",
        skills_dir=tmp_path / "skills",
    )
    agent = build_opendesign_deep_agent(
        settings=settings,
        checkpointer=None,
        store=None,
        thread_id="thread-a",
        base_tools=[],
    )

    assert hasattr(agent, "invoke")
    assert hasattr(agent, "ainvoke")
```

- [ ] **Step 2: Run the failing factory test**

Run:

```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests\test_deep_agent_factory.py::test_build_opendesign_deep_agent_returns_compiled_graph -q
```

Expected: FAIL because `build_opendesign_deep_agent` is not exported.

- [ ] **Step 3: Implement `build_opendesign_deep_agent`**

Update `backend/app/agent/deep/__init__.py`:

```python
from __future__ import annotations

from typing import Any

from deepagents import create_deep_agent

from app.agent.deep.backends import build_deep_agent_backend
from app.agent.deep.context import OpenDesignRunContext
from app.agent.deep.hitl import build_interrupt_policy
from app.agent.deep.mcp import RunScopedMcpToolsMiddleware
from app.agent.deep.modeling import configurable_model
from app.agent.deep.state import OpenDesignDeepAgentState
from app.agent.deep.subagents import build_subagents
from app.agent.deep.tools import group_tools_for_deep_agent
from app.attachments.store import AttachmentStore


def build_opendesign_deep_agent(
    *,
    settings: Any,
    checkpointer: Any,
    store: Any,
    thread_id: str,
    base_tools: list,
):
    grouped = group_tools_for_deep_agent(base_tools)
    backend = build_deep_agent_backend(
        attachment_store=AttachmentStore(settings.attachment_db_path),
        attachment_storage_root=settings.attachment_storage_root,
        thread_id=thread_id,
    )
    all_high_risk_tools = [*grouped.high_risk_tools]
    subagents = build_subagents(
        knowledge_tools=grouped.knowledge_tools,
        rfem_tools=grouped.rfem_tools,
        attachment_tools=grouped.attachment_tools,
    )
    return create_deep_agent(
        name="opendesign-coordinator",
        model=settings.default_model,
        system_prompt=(
            "你是 OpenDesign Coordinator。你使用 Deep Agents 内建 todo、filesystem、skills、"
            "subagents 和 HITL。优先把知识检索、RFEM 工程和附件分析委派给对应 subagent。"
        ),
        tools=grouped.coordinator_tools,
        subagents=subagents,
        skills=[str(settings.skills_dir)],
        memory=["/memories/preferences.md"],
        backend=backend,
        middleware=[configurable_model, RunScopedMcpToolsMiddleware()],
        interrupt_on=build_interrupt_policy(all_high_risk_tools),
        state_schema=OpenDesignDeepAgentState,
        context_schema=OpenDesignRunContext,
        checkpointer=checkpointer,
        store=store,
    )


__all__ = [
    "OpenDesignDeepAgentState",
    "OpenDesignRunContext",
    "build_opendesign_deep_agent",
]
```

- [ ] **Step 4: Replace `backend/app/agent/graph.py`**

Replace the old explicit `StateGraph` implementation with:

```python
from __future__ import annotations

import contextlib
from collections.abc import AsyncIterator
from typing import Any

from langgraph_sdk.runtime import ServerRuntime

from app.agent.deep import build_opendesign_deep_agent
from app.agent.runtime.persistence import open_sqlite_checkpointer, open_sqlite_store
from app.agent.tools.registry import build_runtime_tool_registry
from app.runtime.config import SETTINGS


def _thread_id_from_runtime(runtime: ServerRuntime) -> str:
    execution_info = getattr(runtime, "execution_info", None)
    value = getattr(execution_info, "thread_id", None)
    text = str(value or "").strip()
    return text or "draft-thread"


@contextlib.asynccontextmanager
async def make_graph(runtime: ServerRuntime) -> AsyncIterator[Any]:
    async with open_sqlite_checkpointer(SETTINGS) as checkpointer:
        async with open_sqlite_store(SETTINGS) as store:
            registry = await build_runtime_tool_registry(SETTINGS)
            thread_id = _thread_id_from_runtime(runtime)
            graph = build_opendesign_deep_agent(
                settings=SETTINGS,
                checkpointer=checkpointer,
                store=store,
                thread_id=thread_id,
                base_tools=registry.tools,
            )
            yield graph
```

Do not import `context_from_submit` in `graph.py`. The frontend submits run configuration through Agent Server `context`, and `OpenDesignRunContext` is consumed by Deep Agents runtime context.

- [ ] **Step 5: Run focused backend tests**

Run:

```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests\test_deep_agent_factory.py backend\tests\test_deep_agent_hitl.py backend\tests\test_deep_agent_mcp.py backend\tests\test_deep_agent_backends.py -q
```

Expected: all selected Deep Agents tests pass.

- [ ] **Step 6: Update legacy langgraph test expectation**

In `backend/tests/test_langgraph_agent.py`, replace `test_build_graph_invokes_explicit_langgraph_mock_agent` with:

```python
def test_graph_module_exports_langgraph_server_factory() -> None:
    assert callable(agent_graph.make_graph)
```

Remove tests in this file that monkeypatch `app.agent.nodes`, because `nodes.py` is no longer part of the主线 agent loop.

- [ ] **Step 7: Run langgraph tests**

Run:

```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests\test_langgraph_agent.py -q
```

Expected: only tests that still match Deep Agents architecture remain and pass.

- [ ] **Step 8: Commit graph replacement**

Run:

```powershell
git add -- backend/app/agent/graph.py backend/app/agent/deep/__init__.py backend/tests/test_deep_agent_factory.py backend/tests/test_langgraph_agent.py
git commit -m "feat: replace main graph with Deep Agent"
```

---

## Task 8: 迁移 Deep Agents Skills

**Files:**
- Create: `backend/skills/rfem-modeling/SKILL.md`
- Create: `backend/skills/rfem-approval-safety/SKILL.md`
- Create: `backend/skills/knowledge-citation/SKILL.md`
- Create: `backend/skills/attachment-analysis/SKILL.md`
- Create: `backend/skills/engineering-reporting/SKILL.md`
- Modify: `backend/skills/README.md`
- Test: `backend/tests/test_deep_agent_factory.py`

- [ ] **Step 1: Add skill discovery test**

Append to `backend/tests/test_deep_agent_factory.py`:

```python
from pathlib import Path


def test_required_deep_agent_skills_exist() -> None:
    skills_dir = Path("backend/skills")
    required = {
        "rfem-modeling",
        "rfem-approval-safety",
        "knowledge-citation",
        "attachment-analysis",
        "engineering-reporting",
    }
    actual = {
        path.parent.name
        for path in skills_dir.glob("*/SKILL.md")
    }

    assert required.issubset(actual)
```

- [ ] **Step 2: Run failing skill test**

Run:

```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests\test_deep_agent_factory.py::test_required_deep_agent_skills_exist -q
```

Expected: FAIL because the new skill directories do not exist.

- [ ] **Step 3: Create RFEM modeling skill**

Create `backend/skills/rfem-modeling/SKILL.md`:

```markdown
---
name: rfem-modeling
description: Use when analyzing or preparing RFEM model changes, load cases, objects, supports, members, surfaces, or result interpretation.
---

# RFEM Modeling

## Instructions

- Treat RFEM mutation tools as high risk.
- Before proposing a write operation, identify the target object, expected effect, and reversible fallback.
- Prefer read-only inspection tools before mutation tools.
- Summarize model assumptions separately from verified RFEM data.
- If evidence is incomplete, ask for confirmation or delegate to `rfem-docs-researcher`.
```

- [ ] **Step 4: Create RFEM approval safety skill**

Create `backend/skills/rfem-approval-safety/SKILL.md`:

```markdown
---
name: rfem-approval-safety
description: Use before RFEM write operations, calculations, exports, saves, or destructive MCP tools.
---

# RFEM Approval Safety

## Approval Checklist

- State the exact tool name and arguments.
- State whether the action writes, deletes, overwrites, exports, or submits calculation.
- State the affected RFEM object IDs or file paths.
- State the expected engineering impact.
- State what will remain unchanged.
- Continue only through the official HITL approval flow.
```

- [ ] **Step 5: Create knowledge citation skill**

Create `backend/skills/knowledge-citation/SKILL.md`:

```markdown
---
name: knowledge-citation
description: Use when answering from project knowledge, Dlubal/RFEM docs, standards, attachments, or retrieved documents.
---

# Knowledge Citation

## Instructions

- Return evidence summaries with source title, source type, and confidence.
- Separate direct evidence from inference.
- For RFEM/API answers, prefer official Dlubal/RFEM docs over general project notes.
- If sources conflict, report the conflict instead of hiding it.
- If no source supports a claim, say that the answer is not verified.
```

- [ ] **Step 6: Create attachment analysis skill**

Create `backend/skills/attachment-analysis/SKILL.md`:

```markdown
---
name: attachment-analysis
description: Use when reading user-uploaded attachments through /attachments/ virtual paths.
---

# Attachment Analysis

## Instructions

- Use `/attachments/` paths instead of real storage paths.
- Summarize attachment identity before analysis: display name, type, and available extracted text.
- Do not expose backend storage roots.
- Mention when an attachment lacks extracted text or requires manual review.
- Use quotes sparingly; prefer concise summaries with attachment path references.
```

- [ ] **Step 7: Create engineering reporting skill**

Create `backend/skills/engineering-reporting/SKILL.md`:

```markdown
---
name: engineering-reporting
description: Use when producing structural engineering summaries, RFEM reports, or project decision notes.
---

# Engineering Reporting

## Report Shape

- Start with the engineering conclusion.
- List assumptions and verified inputs separately.
- List RFEM actions performed or proposed.
- Include evidence references for non-obvious claims.
- End with open risks or checks that still need a human engineer.
```

- [ ] **Step 8: Update skills README**

Append to `backend/skills/README.md`:

```markdown

## Deep Agents Clean Core Skills

The Deep Agents runtime loads this directory through `create_deep_agent(skills=[str(settings.skills_dir)])`.
Skills contain procedural guidance only. Runtime state belongs in LangGraph state,
runtime context, Deep Agents backend files, or LangGraph store.
```

- [ ] **Step 9: Run skill tests and commit**

Run:

```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests\test_deep_agent_factory.py::test_required_deep_agent_skills_exist -q
```

Expected: PASS.

Commit:

```powershell
git add -- backend/skills backend/tests/test_deep_agent_factory.py
git commit -m "feat: add OpenDesign Deep Agents skills"
```

---

## Task 9: 前端改为 Deep Agents stream 状态模型

**Files:**
- Create: `src/features/chat/lib/deepAgentStream.ts`
- Modify: `src/features/chat/types.ts`
- Modify: `src/features/chat/lib/agentState.ts`
- Test: `src/test/deep-agent-stream-state.test.ts`

- [ ] **Step 1: Write failing frontend selector tests**

Create `src/test/deep-agent-stream-state.test.ts`:

```typescript
import { describe, expect, it } from "vitest";

import {
  normalizeDeepAgentTodos,
  normalizeMcpRunSnapshot,
  subagentListFromStream,
} from "../features/chat/lib/deepAgentStream";

describe("deep agent stream selectors", () => {
  it("normalizes Deep Agents todos from stream.values.todos", () => {
    expect(
      normalizeDeepAgentTodos([
        { content: "检索 RFEM 文档", status: "completed" },
        { content: "检查模型", status: "in_progress" },
        { content: "", status: "pending" },
        { content: "bad", status: "unknown" },
      ]),
    ).toEqual([
      { content: "检索 RFEM 文档", status: "completed" },
      { content: "检查模型", status: "in_progress" },
    ]);
  });

  it("normalizes MCP run snapshot", () => {
    expect(
      normalizeMcpRunSnapshot({
        enabled_mcp_servers: ["rfem"],
        enabled_tool_groups: ["rfem.read"],
      }),
    ).toEqual({
      enabledMcpServers: ["rfem"],
      enabledToolGroups: ["rfem.read"],
    });
  });

  it("turns stream.subagents map into stable cards", () => {
    const stream = {
      subagents: new Map([
        ["call-2", { id: "call-2", name: "rfem-engineer", status: "completed" }],
        ["call-1", { id: "call-1", name: "knowledge-researcher", status: "started" }],
      ]),
    };

    expect(subagentListFromStream(stream).map((item) => item.id)).toEqual(["call-1", "call-2"]);
  });
});
```

- [ ] **Step 2: Run failing frontend tests**

Run:

```powershell
npm test -- src/test/deep-agent-stream-state.test.ts
```

Expected: FAIL because `deepAgentStream.ts` does not exist.

- [ ] **Step 3: Add Deep Agent stream selectors**

Create `src/features/chat/lib/deepAgentStream.ts`:

```typescript
import { isRecord, stringValue } from "./values";

export type DeepAgentTodo = {
  content: string;
  status: "pending" | "in_progress" | "completed";
};

export type McpRunSnapshot = {
  enabledMcpServers: string[];
  enabledToolGroups: string[];
};

export type SubagentCard = {
  id: string;
  name: string;
  status: string;
};

function stringArray(value: unknown): string[] {
  if (!Array.isArray(value)) {
    return [];
  }
  return value.map((item) => String(item ?? "").trim()).filter(Boolean);
}

export function normalizeDeepAgentTodos(value: unknown): DeepAgentTodo[] {
  if (!Array.isArray(value)) {
    return [];
  }
  return value
    .filter(isRecord)
    .map((item) => {
      const content = stringValue(item.content);
      const status = stringValue(item.status);
      if (!content || !["pending", "in_progress", "completed"].includes(status ?? "")) {
        return null;
      }
      return { content, status: status as DeepAgentTodo["status"] };
    })
    .filter((item): item is DeepAgentTodo => Boolean(item));
}

export function normalizeMcpRunSnapshot(value: unknown): McpRunSnapshot {
  if (!isRecord(value)) {
    return { enabledMcpServers: [], enabledToolGroups: [] };
  }
  return {
    enabledMcpServers: stringArray(value.enabled_mcp_servers),
    enabledToolGroups: stringArray(value.enabled_tool_groups),
  };
}

export function subagentListFromStream(stream: unknown): SubagentCard[] {
  if (!isRecord(stream) || !(stream.subagents instanceof Map)) {
    return [];
  }
  return Array.from(stream.subagents.values())
    .filter(isRecord)
    .map((item) => ({
      id: stringValue(item.id) ?? "",
      name: stringValue(item.name) ?? "subagent",
      status: stringValue(item.status) ?? "started",
    }))
    .filter((item) => item.id)
    .sort((left, right) => left.id.localeCompare(right.id));
}
```

- [ ] **Step 4: Update frontend types**

In `src/features/chat/types.ts`, replace the old `AgentState` shape with:

```typescript
export type AgentState = {
  messages: unknown[];
  todos?: unknown[];
  pending_attachments?: unknown[];
  attachment_refs?: unknown[];
  mcp_snapshot?: unknown;
  selected_model?: SelectedModel;
  model_trace?: ModelTraceItem[];
};
```

Remove `agent_tasks`, `background_tasks`, `team_members`, `team_messages`, and `team_protocols` from `AgentState`.

- [ ] **Step 5: Keep legacy todo labels available**

In `src/features/chat/lib/agentState.ts`, keep `todoStatusLabel` and `normalizeAgentTodos`, but make `normalizeAgentTodos` delegate to `normalizeDeepAgentTodos`:

```typescript
import { normalizeDeepAgentTodos, type DeepAgentTodo } from "./deepAgentStream";

export type AgentTodo = DeepAgentTodo;

export function normalizeAgentTodos(value: unknown): AgentTodo[] {
  return normalizeDeepAgentTodos(value);
}
```

Remove exports for legacy persistent tasks, background tasks, team members, team messages, and team protocols after `ConversationPane`, `RunEventsPanel`, and `TaskBoard` no longer import them.

- [ ] **Step 6: Run selector tests**

Run:

```powershell
npm test -- src/test/deep-agent-stream-state.test.ts
```

Expected: PASS.

- [ ] **Step 7: Commit stream selectors**

Run:

```powershell
git add -- src/features/chat/lib/deepAgentStream.ts src/features/chat/types.ts src/features/chat/lib/agentState.ts src/test/deep-agent-stream-state.test.ts
git commit -m "feat: add Deep Agents stream selectors"
```

---

## Task 10: 前端提交 run context 并读取 `stream.values.todos`

**Files:**
- Modify: `src/features/chat/ChatLayout.tsx`
- Test: `src/test/chat-state.test.ts`
- Test: `src/test/deep-agent-stream-state.test.ts`

- [ ] **Step 1: Add helpers in `ChatLayout.tsx`**

Add these helper functions near `mcpSnapshotFromSettings`:

```typescript
function enabledMcpServersFromSettings(settings: ThreadMcpSettings | null): string[] {
  if (!settings) {
    return [];
  }
  return Object.entries(settings.connectors)
    .filter(([, value]) => value.enabled)
    .map(([connectorId]) => connectorId);
}

function enabledToolGroupsFromSettings(settings: ThreadMcpSettings | null): string[] {
  if (!settings) {
    return [];
  }
  return Object.values(settings.connectors).flatMap((connector) =>
    connector.enabled ? connector.enabled_tools : [],
  );
}

function modelIdForContext(selection: ModelSelection): string | undefined {
  return selection.mode === "manual" ? selection.model_id : undefined;
}
```

- [ ] **Step 2: Replace todo and legacy state reads**

In `ChatLayout.tsx`, replace:

```typescript
const agentTodos = normalizeAgentTodos(streamValues.agent_todos);
const agentTasks = normalizeAgentTasks(streamValues.agent_tasks);
const backgroundTasks = normalizeBackgroundTasks(streamValues.background_tasks);
const teamMembers = normalizeTeamMembers(streamValues.team_members);
const teamMessages = normalizeTeamMessages(streamValues.team_messages);
const teamProtocols = normalizeTeamProtocols(streamValues.team_protocols);
```

with:

```typescript
const agentTodos = normalizeAgentTodos(streamValues.todos);
const subagents = subagentListFromStream(stream);
const mcpRunSnapshot = normalizeMcpRunSnapshot(streamValues.mcp_snapshot);
```

Import the new selectors:

```typescript
import {
  normalizeMcpRunSnapshot,
  subagentListFromStream,
} from "./lib/deepAgentStream";
```

Remove imports for `normalizeAgentTasks`, `normalizeBackgroundTasks`, `normalizeTeamMembers`, `normalizeTeamMessages`, and `normalizeTeamProtocols`.

- [ ] **Step 3: Submit run config through `context`**

In `submitMessage`, add `const runtimeModel = modelIdForContext(modelSelectionRef.current);` immediately before `stream.submit`, then replace the `stream.submit` call values/options with:

```typescript
const runtimeModel = modelIdForContext(modelSelectionRef.current);
const runtimeContext: Record<string, unknown> = {
  user_id: LANGGRAPH_USER_ID,
  project_id: "local-project",
  enabled_mcp_servers: enabledMcpServersFromSettings(threadMcpSettingsRef.current),
  enabled_tool_groups: enabledToolGroupsFromSettings(threadMcpSettingsRef.current),
  attachment_refs: pendingAttachments
    .map((attachment) =>
      attachment && typeof attachment === "object" && "attachment_id" in attachment
        ? String((attachment as { attachment_id?: unknown }).attachment_id ?? "")
        : "",
    )
    .filter(Boolean),
};

if (runtimeModel) {
  runtimeContext.model = runtimeModel;
}

await (stream.submit as (values: unknown, options?: unknown) => Promise<void>)(
  {
    messages: [{ type: "human", content }],
    pending_attachments: pendingAttachments,
  },
  {
    multitaskStrategy: "enqueue",
    context: runtimeContext,
  },
);
```

Do not send `mcp`, `web_search_enabled`, `dlubal_knowledge_enabled`, or `model_selection` in graph state after this change; those are run context concerns.

- [ ] **Step 4: Update `hasRunActivity`**

Replace references to `agentTasks`, `backgroundTasks`, `teamMembers`, `teamMessages`, and `teamProtocols` in `hasRunActivity` with:

```typescript
subagents.length > 0
```

- [ ] **Step 5: Update props passed to `ConversationPane` and `TaskBoard`**

Pass:

```tsx
subagents={subagents}
mcpRunSnapshot={mcpRunSnapshot}
```

Remove:

```tsx
backgroundTasks={backgroundTasks}
teamMembers={teamMembers}
teamMessages={teamMessages}
teamProtocols={teamProtocols}
```

For `TaskBoard`, temporarily pass `tasks={[]}` until Task 11 rewrites it. This keeps compilation focused.

- [ ] **Step 6: Run frontend tests**

Run:

```powershell
npm test -- src/test/deep-agent-stream-state.test.ts src/test/chat-state.test.ts
```

Expected: PASS after updating tests that expected legacy `agent_tasks` or `team_*` state.

- [ ] **Step 7: Commit ChatLayout context migration**

Run:

```powershell
git add -- src/features/chat/ChatLayout.tsx src/test/chat-state.test.ts
git commit -m "feat: submit Deep Agent runtime context"
```

---

## Task 11: 用 subagent/todo 面板替换旧 team/task UI

**Files:**
- Create: `src/features/chat/components/SubagentActivityPanel.tsx`
- Modify: `src/features/chat/components/ConversationPane.tsx`
- Modify: `src/features/chat/components/RunEventsPanel.tsx`
- Modify: `src/features/chat/components/TaskBoard.tsx`
- Modify: `src/features/chat/components/task-board.css`
- Test: `src/test/deep-agent-subagents.test.tsx`
- Test: `src/test/run-events.test.tsx`
- Test: `src/test/task-board.test.tsx`

- [ ] **Step 1: Write subagent UI test**

Create `src/test/deep-agent-subagents.test.tsx`:

```typescript
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { SubagentActivityPanel } from "../features/chat/components/SubagentActivityPanel";

describe("SubagentActivityPanel", () => {
  it("renders Deep Agents subagent cards", () => {
    render(
      <SubagentActivityPanel
        subagents={[
          { id: "call-1", name: "knowledge-researcher", status: "started" },
          { id: "call-2", name: "rfem-engineer", status: "completed" },
        ]}
      />,
    );

    expect(screen.getByText("knowledge-researcher")).toBeInTheDocument();
    expect(screen.getByText("rfem-engineer")).toBeInTheDocument();
    expect(screen.getByText("运行中")).toBeInTheDocument();
    expect(screen.getByText("已完成")).toBeInTheDocument();
  });
});
```

- [ ] **Step 2: Run failing UI test**

Run:

```powershell
npm test -- src/test/deep-agent-subagents.test.tsx
```

Expected: FAIL because `SubagentActivityPanel` does not exist.

- [ ] **Step 3: Create SubagentActivityPanel**

Create `src/features/chat/components/SubagentActivityPanel.tsx`:

```tsx
import { CheckCircle2, Loader2, UserRoundCheck, XCircle } from "lucide-react";

import type { SubagentCard } from "../lib/deepAgentStream";

function statusLabel(status: string): string {
  if (status === "completed") {
    return "已完成";
  }
  if (status === "failed") {
    return "失败";
  }
  if (status === "interrupted") {
    return "等待确认";
  }
  return "运行中";
}

function StatusIcon({ status }: { status: string }) {
  if (status === "completed") {
    return <CheckCircle2 size={14} />;
  }
  if (status === "failed") {
    return <XCircle size={14} />;
  }
  return <Loader2 size={14} className="assistant-spin" />;
}

export function SubagentActivityPanel({ subagents }: { subagents: SubagentCard[] }) {
  if (subagents.length === 0) {
    return null;
  }
  return (
    <section className="agent-todo-list team-member-list" data-testid="subagent-activity-panel">
      <header className="agent-todo-header">
        <div>
          <span>Subagents</span>
          <strong>专业子代理</strong>
        </div>
        <span className="status-badge is-muted">{subagents.length} 个</span>
      </header>
      <ol>
        {subagents.map((subagent) => (
          <li key={subagent.id} className={`is-${subagent.status}`}>
            <span className="agent-todo-marker" aria-hidden="true">
              <UserRoundCheck size={12} />
            </span>
            <span className="agent-todo-content">
              <strong>{subagent.name}</strong>
              <span>{subagent.id}</span>
            </span>
            <span className={`status-badge is-${subagent.status}`}>
              <StatusIcon status={subagent.status} />
              {statusLabel(subagent.status)}
            </span>
          </li>
        ))}
      </ol>
    </section>
  );
}
```

- [ ] **Step 4: Update ConversationPane props**

In `ConversationPane.tsx`, remove these props and imports:

```typescript
BackgroundTask
TeamMember
TeamMessage
TeamProtocol
backgroundTasks
teamMembers
teamMessages
teamProtocols
```

Add:

```typescript
import type { McpRunSnapshot, SubagentCard } from "../lib/deepAgentStream";
```

Add props:

```typescript
subagents: SubagentCard[];
mcpRunSnapshot: McpRunSnapshot;
```

Pass those to `RunEventsPanel`.

- [ ] **Step 5: Update RunEventsPanel**

In `RunEventsPanel.tsx`, import:

```typescript
import type { McpRunSnapshot, SubagentCard } from "../lib/deepAgentStream";
import { SubagentActivityPanel } from "./SubagentActivityPanel";
```

Remove all rendering branches for `backgroundTasks`, `teamMembers`, `teamMessages`, and `teamProtocols`.

Add MCP snapshot and subagents to the detailed activity conditions:

```typescript
subagents.length > 0 ||
mcpRunSnapshot.enabledMcpServers.length > 0 ||
mcpRunSnapshot.enabledToolGroups.length > 0
```

Render:

```tsx
<SubagentActivityPanel subagents={subagents} />
{mcpRunSnapshot.enabledMcpServers.length > 0 ? (
  <section className="agent-todo-list" data-testid="mcp-run-snapshot">
    <header className="agent-todo-header">
      <div>
        <span>MCP</span>
        <strong>本次运行快照</strong>
      </div>
      <span className="status-badge is-muted">
        {mcpRunSnapshot.enabledMcpServers.length} 个 server
      </span>
    </header>
    <ol>
      {mcpRunSnapshot.enabledMcpServers.map((server) => (
        <li key={server} className="is-completed">
          <span className="agent-todo-marker" aria-hidden="true" />
          <span className="agent-todo-content">{server}</span>
          <span className="status-badge is-muted">run 级冻结</span>
        </li>
      ))}
    </ol>
  </section>
) : null}
```

- [ ] **Step 6: Rewrite TaskBoard as todo panel or remove it from ChatShell**

Preferred first implementation: keep the right panel but pass `todos={agentTodos}` instead of old persistent tasks. Rename visible text from “持久任务” to “当前计划”.

Change `TaskBoard` signature:

```typescript
export function TaskBoard({ todos }: { todos: AgentTodo[] }) {
```

Replace old task cards with todo rows using `todoStatusLabel(todo.status)`. Remove search/filter logic because Deep Agents todo is short and current-run scoped.

- [ ] **Step 7: Run frontend UI tests**

Run:

```powershell
npm test -- src/test/deep-agent-subagents.test.tsx src/test/run-events.test.tsx src/test/task-board.test.tsx
```

Expected: PASS after updating assertions from old team/task terms to Deep Agents subagents/todos.

- [ ] **Step 8: Commit frontend stream UI migration**

Run:

```powershell
git add -- src/features/chat/components/SubagentActivityPanel.tsx src/features/chat/components/ConversationPane.tsx src/features/chat/components/RunEventsPanel.tsx src/features/chat/components/TaskBoard.tsx src/features/chat/components/task-board.css src/test/deep-agent-subagents.test.tsx src/test/run-events.test.tsx src/test/task-board.test.tsx
git commit -m "feat: render Deep Agents todos and subagents"
```

---

## Task 12: 删除旧 agent loop、team/task/skill/todo/compact 模块和测试

**Files:**
- Delete: `backend/app/agent/nodes.py`
- Delete: `backend/app/agent/routing.py`
- Delete: `backend/app/agent/tools/tasks.py`
- Delete: `backend/app/agent/tools/task_system.py`
- Delete: `backend/app/agent/tools/team.py`
- Delete: `backend/app/agent/tools/todos.py`
- Delete: `backend/app/agent/tools/skills.py`
- Delete: `backend/app/agent/tools/compact.py`
- Delete: legacy tests listed in the file structure section
- Modify: imports in `backend/app/agent/tools/registry.py`
- Modify: tests that import deleted modules

- [ ] **Step 1: Find remaining imports of deleted modules**

Run:

```powershell
Select-String -Path "backend/app/**/*.py","backend/tests/**/*.py" -Pattern "app.agent.nodes","app.agent.routing","tools.tasks","tools.task_system","tools.team","tools.todos","tools.skills","tools.compact"
```

Expected: output identifies all remaining import sites. Do not delete files until import sites are removed or migrated.

- [ ] **Step 2: Remove deleted-tool predicates from registry**

In `backend/app/agent/tools/registry.py`, replace imports from deleted modules with name-based constants:

```python
LEGACY_DEEP_AGENT_REPLACED_TOOL_NAMES = {
    "compact_context",
    "load_skill",
    "task",
    "task_create",
    "task_update",
    "task_list",
    "task_get",
    "team_send_message",
    "team_check_inbox",
    "write_todos",
}
```

Replace predicate bodies to check names against this set. Keep `ToolDescriptor`, MCP descriptors, attachment descriptors, Dlubal knowledge descriptors, and web search descriptors.

- [ ] **Step 3: Delete old modules**

Run:

```powershell
Remove-Item -LiteralPath "backend/app/agent/nodes.py"
Remove-Item -LiteralPath "backend/app/agent/routing.py"
Remove-Item -LiteralPath "backend/app/agent/tools/tasks.py"
Remove-Item -LiteralPath "backend/app/agent/tools/task_system.py"
Remove-Item -LiteralPath "backend/app/agent/tools/team.py"
Remove-Item -LiteralPath "backend/app/agent/tools/todos.py"
Remove-Item -LiteralPath "backend/app/agent/tools/skills.py"
Remove-Item -LiteralPath "backend/app/agent/tools/compact.py"
```

- [ ] **Step 4: Delete legacy tests**

Run:

```powershell
Remove-Item -LiteralPath "backend/tests/test_task_tool.py"
Remove-Item -LiteralPath "backend/tests/test_task_system_store.py"
Remove-Item -LiteralPath "backend/tests/test_task_system_tools.py"
Remove-Item -LiteralPath "backend/tests/test_team_idle_runner.py"
Remove-Item -LiteralPath "backend/tests/test_team_protocol_runtime.py"
Remove-Item -LiteralPath "backend/tests/test_team_runtime.py"
Remove-Item -LiteralPath "backend/tests/test_team_tools.py"
Remove-Item -LiteralPath "backend/tests/test_teammate_runner.py"
Remove-Item -LiteralPath "backend/tests/test_todo_write_tool.py"
Remove-Item -LiteralPath "backend/tests/test_compact_tool.py"
Remove-Item -LiteralPath "backend/tests/test_skill_loading.py"
Remove-Item -LiteralPath "backend/tests/test_knowledge_orchestrator.py"
```

- [ ] **Step 5: Run import scan again**

Run:

```powershell
Select-String -Path "backend/app/**/*.py","backend/tests/**/*.py" -Pattern "app.agent.nodes","app.agent.routing","tools.tasks","tools.task_system","tools.team","tools.todos","tools.skills","tools.compact"
```

Expected: no output.

- [ ] **Step 6: Compile backend agent package**

Run:

```powershell
backend\.venv\Scripts\python.exe -m compileall -q backend\app\agent
```

Expected: exit code 0.

- [ ] **Step 7: Commit legacy deletion**

Run:

```powershell
git add -- backend/app/agent backend/tests
git commit -m "refactor: remove legacy agent loop modules"
```

---

## Task 13: 端到端验证 Agent Server 与 event streaming

**Files:**
- Modify: `backend/tests/test_event_streaming.py`
- Modify: `src/test/chat-layout.test.tsx`
- Modify: `e2e/chat-runtime-e2e.spec.ts`

- [ ] **Step 1: Update backend event streaming test expectations**

In `backend/tests/test_event_streaming.py`, remove assumptions about old custom run events. Add an assertion that event streaming is official LangGraph/Deep Agents compatible:

```python
def test_event_streaming_uses_official_deep_agent_state_shape() -> None:
    from app.agent.deep.state import OpenDesignDeepAgentState

    annotations = OpenDesignDeepAgentState.__annotations__
    assert "todos" not in annotations
    assert "mcp_snapshot" in annotations
```

The `todos` state is provided by Deep Agents middleware, so it must not be redefined by OpenDesign state.

- [ ] **Step 2: Run backend verification**

Run:

```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests\test_deep_agent_factory.py backend\tests\test_deep_agent_mcp.py backend\tests\test_deep_agent_backends.py backend\tests\test_deep_agent_hitl.py backend\tests\test_event_streaming.py -q
npm run agent:check
```

Expected: pytest passes and `agent:check` exits 0.

- [ ] **Step 3: Run frontend verification**

Run:

```powershell
npm test -- src/test/deep-agent-stream-state.test.ts src/test/deep-agent-subagents.test.tsx src/test/chat-layout.test.tsx src/test/run-events.test.tsx src/test/task-board.test.tsx
npm run build
```

Expected: all selected frontend tests pass and `vite build` succeeds.

- [ ] **Step 4: Run Agent Server smoke test**

Start server in one terminal:

```powershell
npm run agent:dev
```

In another terminal, run:

```powershell
backend\.venv\Scripts\python.exe - <<'PY'
from langgraph_sdk import get_client
import asyncio

async def main():
    client = get_client(url="http://127.0.0.1:2024")
    thread = await client.threads.create(metadata={"user_id": "smoke-user"})
    stream = client.runs.stream(
        thread["thread_id"],
        "agent",
        input={"messages": [{"role": "user", "content": "只回复 smoke ok"}]},
        stream_mode=["messages", "values"],
        context={
            "user_id": "smoke-user",
            "project_id": "smoke-project",
            "model": "mock:assistant",
            "enabled_mcp_servers": [],
            "enabled_tool_groups": [],
        },
    )
    seen = False
    async for event in stream:
        if event.event:
            seen = True
            break
    print("event-stream-ok" if seen else "event-stream-empty")

asyncio.run(main())
PY
```

Expected output:

```text
event-stream-ok
```

- [ ] **Step 5: Commit verification updates**

Run:

```powershell
git add -- backend/tests/test_event_streaming.py src/test/chat-layout.test.tsx e2e/chat-runtime-e2e.spec.ts
git commit -m "test: verify Deep Agents event streaming path"
```

---

## Task 14: 文档和最终清理

**Files:**
- Modify: `docs/superpowers/specs/2026-06-11-opendesign-deep-agents-clean-core-design.md`
- Modify: `docs/superpowers/plans/2026-06-11-opendesign-deep-agents-clean-core-implementation.md`
- Modify: `backend/skills/README.md`
- Modify: `src/features/chat/README.md`

- [x] **Step 1: Update chat README**

Append to `src/features/chat/README.md`:

```markdown

## Deep Agents Event Streaming

The chat UI consumes official LangGraph/Deep Agents event streaming through
`@langchain/react useStream`.

- Coordinator messages come from `stream.messages`.
- Todo state comes from `stream.values.todos`.
- Subtasks and team-style activity come from `stream.subagents`.
- Tool activity comes from root and subagent tool calls.
- Approval UI is based on official interrupt/resume state.

The old OpenDesign custom run-events/team/task protocol is not a compatibility target.
```

- [x] **Step 2: Update spec status**

In `docs/superpowers/specs/2026-06-11-opendesign-deep-agents-clean-core-design.md`, change:

```text
状态：已确认设计，等待用户审阅
```

to:

```text
状态：已确认设计，已有实施计划
```

- [x] **Step 3: Run final full verification**

Run:

```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests -q
npm test
npm run build
npm run agent:check
```

Expected: all commands exit 0. If legacy tests still fail because they assert deleted behavior, delete or rewrite those tests in the same task before committing.

- [x] **Step 4: Inspect git status**

Run:

```powershell
git status --short
```

Expected: only intended Deep Agents migration files are modified, created, or deleted.

- [x] **Step 5: Commit docs and final cleanup**

Run:

```powershell
git add -- docs/superpowers/specs/2026-06-11-opendesign-deep-agents-clean-core-design.md docs/superpowers/plans/2026-06-11-opendesign-deep-agents-clean-core-implementation.md backend/skills/README.md src/features/chat/README.md
git commit -m "docs: document Deep Agents clean core implementation"
```

---

## 交付验收

完成全部任务后，必须满足：

- `langgraph.json` 仍暴露 assistant `agent`。
- `backend/app/agent/graph.py:make_graph` 返回由 `create_deep_agent` 生成的 compiled graph。
- Deep Agents 内建 `write_todos` 输出可以在前端 `stream.values.todos` 中显示。
- Deep Agents subagents 可以在前端 `stream.subagents` 中显示。
- MCP 开关只通过 submit context 影响下一次 run。
- RFEM/附件/MCP mutation 工具进入 `interrupt_on`。
- `/attachments/{attachment_id}/{filename}` 是 agent 读取附件的唯一虚拟文件入口。
- 旧 OpenDesign team/task/background/custom streaming 协议不再是兼容目标。
- LangSmith trace metadata 可以关联 `user_id`、`project_id`、模型选择、MCP run 快照和附件引用。

## 已使用官方资料

- Deep Agents `create_deep_agent` signature：`/oss/python/deepagents/customization`
- Deep Agents runtime model selection：`/oss/python/deepagents/models`
- Deep Agents event streaming：`/oss/python/deepagents/event-streaming`
- Deep Agents frontend overview：`/oss/python/deepagents/frontend/overview`
- Deep Agents backends：`/oss/python/deepagents/backends`
- Deep Agents HITL：`/oss/python/deepagents/human-in-the-loop`
- LangChain MCP adapter：`/oss/python/langchain/mcp`
- LangChain dynamic tools/model middleware：`/oss/python/langchain/tools` 和 `/oss/python/langchain/models`
