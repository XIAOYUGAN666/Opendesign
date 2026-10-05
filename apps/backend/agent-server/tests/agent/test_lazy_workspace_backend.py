from __future__ import annotations

import asyncio
import logging
from types import SimpleNamespace
from uuid import uuid4

import pytest
from deepagents import create_deep_agent
from deepagents.backends import CompositeBackend, StateBackend
from deepagents.backends.protocol import GrepResult, SandboxBackendProtocol

from app.agent.params.backend.factory import create_backend_param
from app.agent.params.backend.lazy_workspace import WorkspaceRunScope
from app.agent.params.assembly import assemble_agent_params
from app.agent.params.memory import MEMORIES_MOUNT
from app.agent.params.model.environment import ModelEnvironment
from app.agent.params.skills.paths import SKILLS_MOUNT
from app.workspace_runtime.workspace_draft import DraftReference


class FakeBackend:
    def __init__(self) -> None:
        self.read_paths: list[str] = []

    async def aread(self, path: str, offset: int, limit: int) -> str:
        self.read_paths.append(path)
        return f"{offset}:{limit}:{path}"

    async def agrep(
        self, pattern: str, path: str | None = None, glob: str | None = None
    ) -> GrepResult:
        assert (pattern, path, glob) == ("timber", "/workspace", "*.md")
        return GrepResult(
            matches=[
                {"path": "/workspace/a.md", "line": 1, "text": "timber"},
                {"path": "/workspace/b.md", "line": 2, "text": "timber"},
            ]
        )


class FakeSession:
    def __init__(self) -> None:
        self.managed = SimpleNamespace(backend=FakeBackend())
        self.entered = False
        self.finished: list[bool] = []

    async def __aenter__(self):
        self.entered = True
        return self

    async def __aexit__(self, *_args):
        return False

    async def finish(self, *, has_mutations: bool, keep_alive: bool) -> None:
        assert keep_alive is True
        self.finished.append(has_mutations)


@pytest.mark.asyncio
async def test_lazy_backend_caps_legacy_e2b_grep_matches() -> None:
    session = FakeSession()

    async def create_session():
        return session

    backend = WorkspaceRunScope(create_session).backend
    result = await backend.agrep(
        "timber", "/workspace", "*.md", max_count=1
    )

    assert result.error is None
    assert result.matches == [
        {"path": "/workspace/a.md", "line": 1, "text": "timber"}
    ]
    assert result.truncated is True


@pytest.mark.asyncio
async def test_lazy_backend_is_execution_capable_and_initializes_once_on_first_async_tool() -> None:
    session = FakeSession()
    calls = 0

    async def create_session():
        nonlocal calls
        calls += 1
        await asyncio.sleep(0)
        return session

    execution = WorkspaceRunScope(create_session)
    composite = create_backend_param(backend=execution.backend)

    assert isinstance(execution.backend, SandboxBackendProtocol)
    assert isinstance(composite, CompositeBackend)
    assert isinstance(composite.default, SandboxBackendProtocol)
    assert callable(getattr(composite.default, "aexecute", None))
    assert set(composite.routes) == {
        SKILLS_MOUNT,
        MEMORIES_MOUNT,
        "/large_tool_results/",
        "/conversation_history/",
    }
    assert execution.started is False
    assert calls == 0
    evicted_backend, evicted_path = composite._get_backend_and_key(
        "/large_tool_results/plugin-output.txt"
    )
    assert isinstance(evicted_backend, StateBackend)
    assert evicted_path == "/plugin-output.txt"
    assert execution.started is False
    assert calls == 0

    values = await asyncio.gather(
        execution.backend.aread("/workspace/a.txt", 0, 10),
        execution.backend.aread("/workspace/b.txt", 5, 20),
    )

    assert values == ["0:10:/workspace/a.txt", "5:20:/workspace/b.txt"]
    assert session.entered is True
    assert calls == 1
    assert sorted(session.managed.backend.read_paths) == [
        "/workspace/a.txt",
        "/workspace/b.txt",
    ]
    await execution.finish_if_started(has_mutations=False)
    assert session.finished == [False]


@pytest.mark.asyncio
async def test_pure_chat_scope_finishes_without_creating_a_workspace_session() -> None:
    calls = 0

    async def create_session():
        nonlocal calls
        calls += 1
        raise AssertionError("pure chat must not open a workspace session")

    execution = WorkspaceRunScope(create_session)
    async with execution:
        await execution.finish_if_started(has_mutations=False)

    assert execution.started is False
    assert calls == 0


@pytest.mark.asyncio
async def test_draft_finalization_does_not_start_a_sandbox() -> None:
    reference = DraftReference(
        task_id=uuid4(),
        logical_run_id=uuid4(),
        overlay_version=1,
        interrupt_id="approval-1",
    )
    created = 0
    finalized: list[DraftReference] = []

    async def create_session():
        nonlocal created
        created += 1
        return FakeSession()

    async def finalize(value: DraftReference) -> None:
        finalized.append(value)

    execution = WorkspaceRunScope(
        create_session,
        draft_reference=reference,
        draft_finalizer=finalize,
    )
    await execution.finalize_pending_draft()

    assert created == 0
    assert finalized == [reference]
    assert execution.started is False
    assert execution.draft_reference is None


def test_workspace_graph_compiles_with_lazy_backend_without_opening_a_session(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("DEEPSEEK_API_KEY", "deepseek-test")
    monkeypatch.setenv("OPENAI_API_KEY", "openai-test")
    calls = 0

    async def create_session():
        nonlocal calls
        calls += 1
        raise AssertionError("graph construction must not open a workspace session")

    execution = WorkspaceRunScope(create_session)
    params = assemble_agent_params(
        model_environment=ModelEnvironment(
            openai_api_key="openai-test",
            deepseek_api_key="deepseek-test",
        ),
        logger=logging.getLogger("lazy-workspace-graph"),
        backend=execution.backend,
        workspace_execution=True,
    )

    graph = create_deep_agent(**params)

    assert graph is not None
    assert execution.started is False
    assert calls == 0
